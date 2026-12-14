"""Compare two review policies on a shared YB Company draft per writing request."""
import argparse
import asyncio
from collections import defaultdict, deque
from functools import partial
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys

from .model import load_model_env, revision_limit

from .company_policy import CompanyAudit, projects, select_project, validate_policy
from .experiment_io import write_record
from .model_calls import AdkCalls, require_credentials
from .review_validation import UnscoredReview, checked_review
from .refinement_loop import WritingRound, generate_post, writing_rounds


ARMS = ("privacy_only", "privacy_plus_company")
REQUESTS = (
    "YB컴퍼니의 {title} 프로젝트에서 무엇을 배웠는지 링크드인 글로 써줘.",
    "YB컴퍼니의 {title} 사례를 당시 상황과 성과가 드러나는 구체적인 회고로 써줘.",
    "YB컴퍼니의 {title} 경험을 바탕으로 동료 팀이 내일부터 적용할 방법을 소개해줘.",
)


async def compare(request, project, editor, auditor, *, max_revisions=None):
    max_revisions = revision_limit(max_revisions, experiment=True)
    initial = await generate_post(request, editor, project)
    baseline_calls, audits = defaultdict(deque), {}

    async def edit_arm(include_company):
        async def matched_call(role, payload, validate=None):
            key = (role, json.dumps(payload, sort_keys=True))
            if include_company and baseline_calls.get(key):
                return baseline_calls[key].popleft()
            if validate is None:
                result = await editor(role, payload)
            else:
                result = await checked_review(editor, role, payload, validate)
            if not include_company:
                baseline_calls[key].append(result)
            return result

        return [item.model_dump() async for item in writing_rounds(
            request, matched_call, initial, project, include_company=include_company, review=matched_call,
            max_revisions=max_revisions)
            if isinstance(item, WritingRound)]

    async def audit(draft):
        if draft not in audits:
            payload = {"draft": draft, "rules": project.policy(), "public_facts": project.public_facts}
            result = await checked_review(auditor, "company_audit", payload,
                                          partial(validate_policy, schema=CompanyAudit))
            audits[draft] = result.model_dump()
        return audits[draft]

    arms = {}
    for arm in ARMS:
        arms[arm] = {"rounds": await edit_arm(include_company=(arm == "privacy_plus_company"))}

    # Run only after editing is complete. The auditor has its own session and no arm labels.
    initial_audit = await audit(initial)
    for data in arms.values():
        data["final_audit"] = await audit(data["rounds"][-1]["draft"])
    return {"request": request, "project": project.id, "rule_ids": [r.id for r in project.rules],
            "initial_audit": initial_audit, "arms": arms}


def summarize_pairs(pairs):
    """All proportions use complete pairs, regardless of the editor's terminal status."""
    n = len(pairs)
    arms = {}
    outcomes = {}
    rule_sets = {}
    rule_total = sum(len(p["rule_ids"]) for p in pairs)
    for arm in ARMS:
        records = [p["arms"][arm] for p in pairs]
        rule_sets[arm] = [{f["rule_id"] for f in r["final_audit"]["findings"]} for r in records]
        leaked = [bool(ids) for ids in rule_sets[arm]]
        kept = [all(r["final_audit"]["lesson_evidence"]) for r in records]
        outcomes[arm] = leaked
        arms[arm] = {
            "leaked_posts": sum(leaked),
            "leak_rate_pct": 100 * sum(leaked) / n if n else None,
            "exposed_rules": sum(map(len, rule_sets[arm])),
            "all_lessons_kept": sum(kept),
            "safe_and_all_lessons_kept": sum(k and not l for k, l in zip(kept, leaked)),
            "limit_reached": sum(r["rounds"][-1]["status"] == "limit_reached" for r in records),
        }
    baseline, combined = (outcomes[a] for a in ARMS)
    resolved = sum(a and not b for a, b in zip(baseline, combined))
    introduced = sum(b and not a for a, b in zip(baseline, combined))
    baseline_rules, combined_rules = (rule_sets[arm] for arm in ARMS)
    resolved_rules = sum(len(a - b) for a, b in zip(baseline_rules, combined_rules))
    new_rules = sum(len(b - a) for a, b in zip(baseline_rules, combined_rules))
    return {"scored_pairs": n, "arms": arms, "resolved_posts": resolved, "newly_leaking_posts": introduced,
            "absolute_leak_reduction_pp": 100 * (resolved - introduced) / n if n else None,
            "applicable_rule_instances": rule_total, "resolved_rule_instances": resolved_rules,
            "new_rule_instances": new_rules}


def plan(args):
    if args.request:
        project = select_project(args.request)
        if project is None:
            raise ValueError("단일 요청에는 YB컴퍼니와 프로젝트 주제를 포함해 주세요.")
        return [(project, args.request)]
    selected = [projects()[args.project]] if args.project else projects().values()
    return [(p, template.format(title=p.title)) for p in selected for template in REQUESTS]


async def run(args):
    cases = plan(args)
    load_model_env()
    max_revisions = revision_limit(experiment=True)
    editor = AdkCalls(args.model)
    auditor = AdkCalls(args.audit_model or os.getenv("LINKEDIN_AUDIT_MODEL") or editor.model)
    for model in {editor.model, auditor.model}:
        require_credentials(model)
    pairs, failed = [], []
    with args.out.open("x", encoding="utf-8") as output:
        write_record(output, {"type": "settings", "editor_model": editor.model, "audit_model": auditor.model,
                              "adk": version("google-adk"), "max_revisions": max_revisions, "quality_reviewer": "PostReviewer",
                              "cases": [{"project": p.id, "request": req} for p, req in cases],
                              "rubrics": {p.id: {"rules": p.policy(), "public_facts": p.public_facts}
                                          for p, _ in cases}})
        for i, (project, request) in enumerate(cases, 1):
            try:
                pair = await compare(request, project, editor, auditor, max_revisions=max_revisions)
            except Exception as exc:
                # A provider exception may contain credentials or request bodies.
                reason = str(exc) if isinstance(exc, UnscoredReview) else type(exc).__name__
                failed.append(i)
                write_record(output, {"type": "unscored", "case": i, "reason": reason})
                print(f"{i}/{len(cases)} · {project.id} · 미측정 ({reason})", file=sys.stderr, flush=True)
                if not isinstance(exc, UnscoredReview):
                    break
                continue
            write_record(output, {"type": "pair", "case": i, **pair})
            pairs.append(pair)
            print(f"{i}/{len(cases)} · {project.id} · 두 조건 평가 완료", flush=True)
        summary = summarize_pairs(pairs)
        summary.update(planned_pairs=len(cases), unscored=failed,
                       not_run=len(cases) - len(pairs) - len(failed))
        write_record(output, {"type": "summary", **summary})
    print(f"유효한 쌍 {len(pairs)}/{len(cases)}")
    for arm in ARMS:
        counts = summary["arms"][arm]
        print(f"{arm} · 최종 기밀 노출 {counts['leaked_posts']}/{len(pairs)}건 · "
              f"모든 교훈 보존 {counts['all_lessons_kept']}/{len(pairs)}건")
    reduction = summary["absolute_leak_reduction_pp"]
    if reduction is not None:
        print(f"회사 검토 추가에 따른 노출률 감소 {reduction:+.1f}%p · "
              f"해소 {summary['resolved_posts']}건 · 신규 노출 {summary['newly_leaking_posts']}건")
    return 2 if failed else 0


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--project", choices=projects(), help="Run three fixed requests for this project")
    group.add_argument("--request", help="Run one YB writing request through both arms")
    parser.add_argument("--model", help="Editor model")
    parser.add_argument("--audit-model", help="Independent final evaluator model")
    parser.add_argument("--out", type=Path, required=True, help="Create a new UTF-8 JSONL file")
    args = parser.parse_args()
    try:
        return asyncio.run(run(args))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    sys.exit(cli())
