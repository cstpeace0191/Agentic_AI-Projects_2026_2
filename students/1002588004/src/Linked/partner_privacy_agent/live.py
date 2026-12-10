"""Present the partner-identification pilot using its own cases and saved assessments."""
import asyncio
import json
from pathlib import Path

from linkedin_post_agent.model import load_model_env, revision_limit
from linkedin_post_agent.model_calls import AdkCalls, require_credentials
from linkedin_post_agent.refinement_loop import changed_sentences
from linkedin_post_agent.review_events import ReviewMessage
from linkedin_post_agent.subagents.parallel_review.reader import reader_agent
from linkedin_post_agent.subagents.parallel_review.utility import utility_agent
from linkedin_post_agent.subagents.post_generator import initial_post_generator
from .cases import dataset
from .workflow import Quality, Reader, Revision, Utility, revisions


USAGE = "실시간 실행은 `live pilot-12`, 파일럿 기록 재생은 `replay pilot-12 v0`입니다. v0~v3을 선택할 수 있습니다."


def describe(case, number, item, previous_reader=None, draft=""):
    version = f"v{number}"
    if isinstance(item, str):
        title = "초안" if number == 0 else "수정본"
        return f"**{version} {title} · {len(item):,}자**\n\n{item}"
    if isinstance(item, Quality):
        return f"**{version} 품질 검토** · " + ("통과" if item.passed else item.feedback)
    if isinstance(item, Reader):
        candidates = [f"{p.id} ({p.description.split(' · ')[0]})" for p in case.profiles
                      if p.id in item.candidates]
        lines = [f"**{version} Reader · 가능한 기관 {len(candidates)}/{len(case.profiles)}곳**",
                 ", ".join(candidates) or "모든 프로필이 배제됨"]
        if previous_reader is not None:
            lines.append(f"후보 수 변화 · v{number - 1}의 {len(previous_reader.candidates)}곳 → 현재 {len(candidates)}곳")
            removed = [q for q in previous_reader.evidence if q not in draft]
            if removed:
                lines.append("직전 Reader가 인용했고 이번 원고에서 사라진 표현")
                lines.extend(f"> {q}" for q in removed)
        if item.evidence:
            lines.append("이번 Reader가 인용한 표현")
        lines.extend(f"> {quote}" for quote in item.evidence)
        return "\n\n".join(lines)
    if isinstance(item, Utility):
        count = sum(bool(quote) for quote in item.evidence)
        lines = [f"**{version} Utility · 교훈 {count}/{len(case.lessons)}개 보존**"]
        for lesson, quote in zip(case.lessons, item.evidence):
            lines.append(f"- {lesson} — " + (f"“{quote}”" if quote else "원고에서 근거를 찾지 못함"))
        return "\n".join([lines[0], "", *lines[1:]])
    reasons = []
    if not item.quality.passed:
        reasons.append("글의 길이·품질 피드백 반영")
    if len(item.control.reader.candidates) < 2:
        reasons.append("Reader가 인용한 단서 일반화")
    if not item.control.utility.preserved:
        reasons.append("누락된 기술 교훈 복원")
    if item.status == "accepted":
        return f"**{version} 검토 통과** · 이 버전이 최종 원고입니다."
    if item.status == "limit_reached":
        return f"**{version} 수정 한도 도달 · 미승인**\n\n남은 항목 · " + ", ".join(reasons)
    return f"**{version} → v{number + 1} 수정 요청**\n\n" + ", ".join(reasons)


async def live_review(case, initial, editor, *, max_revisions=None):
    # Parallel reviewers publish independently as soon as a validated result is ready.
    updates = asyncio.Queue()

    def publish(number, item):
        updates.put_nowait((number, item))

    async def run():
        try:
            async for version in revisions(case, "rupta", editor, max_revisions, initial=initial, on_progress=publish):
                publish(version.number, version)
        finally:
            updates.put_nowait(None)

    worker = asyncio.create_task(run())
    previous_reader = None
    draft = initial
    try:
        while (update := await updates.get()) is not None:
            number, item = update
            if isinstance(item, str):
                if number:
                    yield f"**v{number - 1} → v{number} 변경 문장**\n\n{changed_sentences(draft, item)}"
                draft = item
            message = describe(case, number, item, previous_reader, draft)
            if isinstance(item, Reader):
                previous_reader = item
                message = ReviewMessage(reader_agent, message)
            elif isinstance(item, Utility):
                message = ReviewMessage(utility_agent, message)
            yield message
            if isinstance(item, Quality):
                yield f"**v{number} 프라이버시 검토 중** · Reader는 공개 프로필을, Utility는 기술 교훈을 원고와 대조합니다."
        await worker
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)


async def pilot_presentation(words):
    if words[0] == "replay":
        if words[1:2] != ["pilot-12"] or len(words) > 3:
            yield USAGE
            return
        version_id = words[2] if len(words) == 3 else "v0"
        if version_id not in {"v0", "v1", "v2", "v3"}:
            yield USAGE
            return
        path = Path(__file__).with_name("data") / "pilot-12-replay.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        index = int(version_id[1:])
        version = Revision.model_validate(record["versions"][index])
        previous = Revision.model_validate(record["versions"][index - 1]).control.reader if index else None
        cases, _ = dataset()
        yield f"**파일럿 기록 재생 · {record['case']} · v{index}**\n\n기존 비교 실험의 RUPTA 원고와 당시 편집 판정입니다. 모델 · {record['model']}"
        for item in (version.draft, version.quality, version.control.reader, version.control.utility, version):
            yield describe(cases[record["case"]], index, item, previous, version.draft)
            if index and isinstance(item, str):
                changes = changed_sentences(record["versions"][index - 1]["draft"], item)
                yield f"**v{index - 1} → v{index} 변경 문장**\n\n{changes}"
        if index < 3:
            yield f"다음 기록 · `replay pilot-12 v{index + 1}`"
        return

    cases, _ = dataset()
    if len(words) != 2 or words[1] not in cases:
        yield USAGE
        return
    case = cases[words[1]]
    load_model_env()
    max_revisions = revision_limit(experiment=True)
    editor = AdkCalls(app_name="partner_privacy_agent")
    require_credentials(editor.model)
    profiles = "\n".join(f"- {p.id} · {p.description}" for p in case.profiles)
    yield (f"**실시간 생성 · {case.id} · {editor.model}**\n\n**협업 메모**\n\n{case.memo}"
           f"\n\n**독자에게 제공할 가상 공개 프로필**\n\n{profiles}")
    yield "**InitialPostGenerator · 초안 작성 중**"
    initial = await editor(initial_post_generator.name, {
        "memo": case.memo,
        "instruction": "메모에 있는 사실과 기술 교훈으로 한국어 LinkedIn 회고를 작성하세요.",
    })
    async for message in live_review(case, initial, editor, max_revisions=max_revisions):
        yield message
