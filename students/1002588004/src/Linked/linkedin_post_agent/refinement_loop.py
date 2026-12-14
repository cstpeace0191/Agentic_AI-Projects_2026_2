"""Write from the current user's text, review the draft, and show its actual edits."""
import asyncio
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import partial
import re

from .model import revision_limit

from .review_events import ReviewMessage
from .subagents.parallel_review.company_review import company_review_agent
from .subagents.parallel_review.reader import reader_agent
from .subagents.parallel_review.utility import utility_agent
from .subagents.post_generator import initial_post_generator
from .subagents.post_reviewer import post_reviewer
from .subagents.post_reviewer.tools import length_feedback
from .company_policy import CompanyReview, ProjectSelectionError, select_project, validate_policy
from .review_validation import (
    DraftPrivacy, Quality, Record, ReviewError, checked_review, parse_review, validate_quality,
    validate_utility,
)


@dataclass(frozen=True)
class PostDraft:
    number: int
    text: str
    chart: dict | None = None

    def display(self):
        title = "초안" if self.number == 0 else "수정본"
        return f"**v{self.number} {title} · {len(self.text):,}자**\n\n{self.text}"


def validate_privacy(raw, payload):
    review = parse_review(raw, DraftPrivacy)
    for item in review.findings:
        if not item.quote.strip() or item.quote not in payload["draft"]:
            raise ReviewError("Copy each quote exactly from the current draft.")
        if not item.reason.strip():
            raise ReviewError("Explain how each quoted excerpt could disclose private information.")
    return review


def changed_sentences(before, after):
    def sentences(text):
        return [s for s in re.split(r"(?<=[.!?。！？])\s+|[\r\n]+", text.strip()) if s]

    old, new = sentences(before), sentences(after)
    lines = []
    for kind, i, j, k, end in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if kind == "equal":
            continue
        if i < j:
            lines.append("**수정 전**\n\n" + "\n\n".join("> " + s for s in old[i:j]))
        if k < end:
            lines.append("**수정 후**\n\n" + "\n\n".join("> " + s for s in new[k:end]))
    return "\n\n".join(lines) or ("줄바꿈이나 공백만 바뀌었습니다." if before != after else "변경된 문장이 없습니다.")


class PublicFactReview(Quality):
    # Previously saved rounds have only the verdict and feedback.
    evidence: list[str] | None = None


class WritingRound(Record):
    number: int
    draft: str
    quality: Quality
    privacy: DraftPrivacy
    utility: PublicFactReview | None
    company: CompanyReview | None
    status: str


async def generate_post(request, editor, project):
    payload = {"writing_request": request}
    if project:
        payload["internal_memo"] = project.internal_memo
    return await editor(initial_post_generator.name, payload)


async def writing_rounds(request, editor, draft, project=None, *, include_company=True, review=None,
                         max_revisions=None):
    max_revisions = revision_limit(max_revisions)
    review = review or partial(checked_review, editor)
    public_facts = project.public_facts if project else []
    public_context = {"public_facts": public_facts} if public_facts else {}
    previous = None
    for number in range(max_revisions + 1):
        if not draft.strip():
            raise ReviewError("모델이 빈 원고를 반환했습니다.")
        if previous is not None:
            yield f"**v{number - 1} → v{number} 변경 문장**\n\n{changed_sentences(previous, draft)}"
        yield PostDraft(number, draft, {"version": number, "phase": "draft",
                                        "project": project.title if project else "",
                                        "ruleCount": len(project.rules) if project and include_company else 0,
                                        "factCount": len(public_facts)})
        yield ReviewMessage(post_reviewer, f"**v{number} PostReviewer · 글자 수와 글쓰기 품질 검토 중**")
        quality = await review(post_reviewer.name, {"draft": draft, "writing_request": request}, validate_quality)
        length = length_feedback(draft)
        if quality.passed and length["result"] == "fail":
            quality = Quality(passed=False, feedback=length["message"])
        quality_label = "통과" if quality.passed else "수정 필요"
        yield ReviewMessage(post_reviewer, f"**v{number} PostReviewer · 품질 {quality_label}** · "
                            f"{length['char_count']:,}자\n\n{quality.feedback}",
                            state_delta={"review_status": length["result"], "review_feedback": quality.feedback})
        policy_review = bool(project and include_company)
        status = "Reader가 원고의 식별 단서를 확인합니다."
        if public_facts:
            status += " Utility는 지정된 공개 사실별로 원고에서 근거를 찾습니다."
        if policy_review:
            status += " Company Review는 같은 원고를 YB컴퍼니 공개 규정과 대조합니다."
        stage = "병렬 검토" if public_facts or policy_review else "프라이버시 검토"
        yield f"**v{number} {stage} 중** · {status}"
        tasks = [asyncio.create_task(review("privacy_review", {"draft": draft}, validate_privacy))]
        if public_facts:
            tasks.append(asyncio.create_task(review("topic_review", {
                "draft": draft, "criteria": public_facts}, validate_utility)))
        if policy_review:
            tasks.append(asyncio.create_task(review("company_review", {
                "draft": draft, "rules": project.policy()}, validate_policy)))
        feedback = {} if quality.passed else {"quality": quality.feedback}
        utility = company = None
        try:
            for task in asyncio.as_completed(tasks):
                result = await task
                if isinstance(result, DraftPrivacy):
                    privacy = result
                    if result.findings:
                        feedback["privacy"] = [f.model_dump() for f in result.findings]
                        excerpts = "\n\n".join(f"> {f.quote}\n\n{f.reason}" for f in result.findings)
                        message = f"**v{number} Reader · 식별 위험 {len(result.findings)}건**\n\n{excerpts}"
                    else:
                        message = f"**v{number} Reader** · 이 원고에서 식별 위험 구절을 찾지 못했습니다."
                    yield ReviewMessage(reader_agent, message, chart={
                        "version": number, "reader": len(result.findings)})
                elif isinstance(result, CompanyReview):
                    company = result
                    lines = [f"**v{number} Company Review · 회사 기밀 노출 {len(result.findings)}건**"]
                    if result.findings:
                        feedback["confidentiality"] = [f.model_dump() for f in result.findings]
                    for f in result.findings:
                        lines.append(f"**{f.rule_id}** · {f.reason}")
                        lines.extend(f"> {q}" for q in f.quotes)
                    yield ReviewMessage(company_review_agent, "\n\n".join(lines), chart={
                        "version": number, "rules": [f.rule_id for f in result.findings]})
                else:
                    missing = [fact for fact, quote in zip(public_facts, result.evidence) if not quote]
                    if missing:
                        feedback["missing_public_facts"] = missing
                    label = f"공개 사실 {len(public_facts) - len(missing)}/{len(public_facts)}개 보존"
                    utility = PublicFactReview(passed=result.preserved, feedback=label, evidence=result.evidence)
                    lines = [f"**v{number} Utility · {label}**"]
                    for fact, quote in zip(public_facts, result.evidence):
                        lines.append(f"- {fact}\n  근거: “{quote}”" if quote else f"- {fact}\n  근거 없음 · 보완 필요")
                    yield ReviewMessage(utility_agent, "\n\n".join(lines), chart={
                        "version": number, "facts": len(public_facts) - len(missing)})
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

        status = "accepted" if not feedback else "limit_reached" if number == max_revisions else "revise"
        yield WritingRound(number=number, draft=draft, quality=quality, privacy=privacy, utility=utility,
                           company=company, status=status)
        if status == "accepted":
            yield ReviewMessage(None, f"**최종 게시글 · v{number} 검토 통과**\n\n{draft}",
                                chart={"version": number, "phase": status})
            return
        if status == "limit_reached":
            yield ReviewMessage(None, f"**수정 한도 도달 · 검토 미통과**\n\nv{number} 원고에 미해결 항목이 남았습니다.",
                                chart={"version": number, "phase": status})
            return
        yield f"**Refiner · v{number} 검토를 반영해 수정 중**"
        previous = draft
        draft = await editor("refiner", {"writing_request": request, "draft": previous,
                                          "feedback": feedback, **public_context})


def review_comparison(initial, current, project):
    rounds = [initial] if current.number == 0 else [initial, current]
    columns = ["초안 v0"] + ([f"수정본 v{current.number}"] if current.number else [])
    rows = [
        ["검토 항목", *columns],
        ["---"] * (1 + len(columns)),
        ["Reader · 식별 위험 구절", *(f"{len(r.privacy.findings)}건" for r in rounds)],
        ["CompanyReview · 위반 규정", *(
            ", ".join(f.rule_id for f in r.company.findings) or "발견 없음" for r in rounds)],
        ["Utility · 보존된 공개 사실", *(
            f"{sum(bool(q) for q in r.utility.evidence)}/{len(project.public_facts)}개" for r in rounds)],
    ]
    table = "\n".join("| " + " | ".join(row) + " |" for row in rows)
    return f"**이번 글의 검토 결과 · {project.title}**\n\n{table}"


async def write_post(request, editor):
    try:
        project = select_project(request)
    except ProjectSelectionError as exc:
        yield str(exc)
        return
    max_revisions = revision_limit()
    if project:
        yield f"**YB컴퍼니 · 가상 사내 메모 선택**\n\n{project.title} ({project.date})"
    yield "**InitialPostGenerator · 요청한 주제로 초안 작성 중**"
    draft = await generate_post(request, editor, project)
    initial_round = None
    async for event in writing_rounds(request, editor, draft, project, max_revisions=max_revisions):
        if isinstance(event, WritingRound):
            if project:
                if initial_round is None:
                    initial_round = event
                yield review_comparison(initial_round, event, project)
        else:
            yield event
