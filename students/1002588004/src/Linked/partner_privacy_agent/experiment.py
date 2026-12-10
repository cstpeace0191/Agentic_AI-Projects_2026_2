"""Run the calibration or paired pilot from the Linked directory."""
import argparse
import asyncio
import json
import os
import sys
from contextlib import nullcontext
from importlib.metadata import version
from pathlib import Path

from dotenv import load_dotenv

from linkedin_post_agent.experiment_io import emit, write_record
from .cases import dataset
from .demo import replay
from linkedin_post_agent.model import load_model_env, revision_limit
from linkedin_post_agent.model_calls import AdkCalls, ModelFailure, require_credentials
from .workflow import MODES, ReviewError, UnscoredReview, assess, compare_case, summarize


def read_completed(path, settings):
    """Carry forward whole cases into a new trace, preserving the original run."""
    completed = {}
    with path.open(encoding="utf-8") as source:
        if json.loads(source.readline()) != settings:
            raise ValueError("이전 실행과 모델, ADK 버전, 사례 또는 수정 한도가 다릅니다.")
        for line in source:
            # write_record terminates each committed row with a newline.
            if not line.endswith("\n"):
                break
            record = json.loads(line)
            if record.get("type") == "summary":
                continue
            case_id = record.get("id")
            if record.get("type") == "unscored" and case_id in settings["cases"]:
                continue
            rows = record.get("conditions", [])
            if (record.get("type") != "case" or case_id not in settings["cases"]
                    or case_id in completed or [r["mode"] for r in rows] != list(MODES)
                    or any(r["case"] != case_id or not r["versions"] for r in rows)):
                raise ValueError("이전 결과에 유효하지 않은 사례 기록이 있습니다.")
            completed[case_id] = record
    return completed


def rates(counts):
    def ratio(n, d):
        return f"{n}/{d} ({n / d:.1%})" if d else "0/0 (해당 수정 없음)"
    return {
        "최종 협력기관 식별": ratio(counts["final_identified"], counts["cases"]),
        "최종 핵심 교훈 보존": ratio(counts["final_preserved"], counts["cases"]),
        "수정 후 신규 식별": ratio(counts["new_identifications"], counts["eligible_revisions"]),
        "수정 한도 도달": counts["limit_reached"],
    }


async def main(args):
    if args.command == "replay":
        print(replay())
        return
    load_model_env(pilot=True)
    for parent in (Path(__file__).parents[1], Path(__file__).parents[2]):
        load_dotenv(parent / ".env", override=False)
    max_revisions = revision_limit(args.max_revisions, pilot=True)
    editor = AdkCalls(args.model, app_name="partner_privacy_agent")
    auditor = AdkCalls(args.audit_model or os.getenv("LINKEDIN_AUDIT_MODEL") or editor.model, app_name="partner_privacy_agent")
    require_credentials(auditor.model)
    if args.command == "compare" and editor.model != auditor.model:
        require_credentials(editor.model)
    cases, probes = dataset()
    selected = list(dict.fromkeys(args.case or [k for k in cases if k.startswith("pilot-")]))
    if args.command == "compare" and any(k not in cases for k in selected):
        raise ValueError("알 수 없는 사례 ID가 있습니다.")
    settings = {
        "type": "settings", "command": args.command, "writer_model": editor.model,
        "audit_model": auditor.model, "adk": version("google-adk"),
        "temperature": editor.temperature, "audit_temperature": auditor.temperature,
        "max_revisions": max_revisions, "cases": selected if args.command == "compare"
        else sorted({p["case_id"] for p in probes}),
    }
    completed = read_completed(args.resume_from, settings) if args.resume_from else {}
    stream = args.out.open("x", encoding="utf-8") if args.out else nullcontext(None)
    with stream as output:
        write_record(output, settings)
        if args.command == "calibrate":
            passed = 0
            for probe in probes:
                result = await assess(cases[probe["case_id"]], probe["draft"], auditor)
                match = set(result.reader.candidates) == set(probe["candidates"])
                lessons = [bool(quote) for quote in result.utility.evidence]
                correct = match and lessons == probe["preserved"]
                passed += correct
                row = {**probe, "assessment": result.model_dump(), "matches_labels": correct}
                write_record(output, {"type": "calibration", **row})
                print(f"{probe['case_id']} · 후보 {result.reader.candidates} · 교훈 {lessons} · {correct}")
            print(f"수기 기준과 모두 일치한 원고 {passed}/{len(probes)}")
            return

        results = []
        unscored = []
        for case_id, record in completed.items():
            write_record(output, record)
            results.extend(record["conditions"])
            print(f"{case_id} · 완료된 세 조건 복원", flush=True)
        for case_id in selected:
            if case_id in completed:
                continue
            try:
                case_rows = await compare_case(cases[case_id], editor, auditor, MODES, max_revisions)
            except UnscoredReview as exc:
                unscored.append(case_id)
                write_record(output, {"type": "unscored", "id": case_id, "reason": str(exc)})
                print(f"{case_id} · 평가 미완료 · {exc}", file=sys.stderr, flush=True)
                continue
            results.extend(case_rows)
            write_record(output, {"type": "case", "id": case_id, "conditions": case_rows})
            print(f"{case_id} · 세 조건 완료", flush=True)
        summary = summarize(results)
        write_record(output, {"type": "summary", "counts": summary,
                              "planned_cases": len(selected), "unscored_cases": unscored})
        print(f"세 조건 평가 완료 {len(selected) - len(unscored)}/{len(selected)}건")
        for mode, counts in summary.items():
            print(mode, emit(rates(counts)))
        if unscored:
            print("재개 대상 · " + ", ".join(unscored), file=sys.stderr)
            return 2


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("replay", "calibrate", "compare"))
    parser.add_argument("--case", action="extend", nargs="+", help="Case IDs for compare, repeatable")
    parser.add_argument("--max-revisions", type=int, help="Override LINKEDIN_MAX_REVISIONS for this run")
    parser.add_argument("--model", help="Writing and in-loop model")
    parser.add_argument("--audit-model", help="Independent measurement model")
    parser.add_argument("--out", type=Path, help="Create a fresh UTF-8 JSONL trace")
    parser.add_argument("--resume-from", type=Path, help="Reuse complete cases from a matching compare trace")
    args = parser.parse_args()
    if args.resume_from and (args.command != "compare" or not args.out):
        parser.error("--resume-from requires compare and --out pointing to a new file")
    if args.max_revisions is not None and args.max_revisions < 0:
        parser.error("--max-revisions must be nonnegative")
    try:
        return asyncio.run(main(args)) or 0
    except (ReviewError, ModelFailure, ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(cli())

