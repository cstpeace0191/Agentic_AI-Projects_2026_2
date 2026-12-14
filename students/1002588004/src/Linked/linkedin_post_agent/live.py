"""Route ADK chat requests to company writing, saved replay or the partner pilot."""
import asyncio
import json
from pathlib import Path

from google.genai import types

from .company_policy import projects
from .model import load_model_env
from .model_calls import AdkCalls, ModelFailure, require_credentials
from .refinement_loop import PostDraft, changed_sentences, write_post
from .review_events import ReviewMessage
from .review_validation import ReviewError
from .subagents.parallel_review.agent import REVIEW_AGENTS


async def presentation(request):
    words = request.split()
    if not words:
        yield "게시글에 담고 싶은 주제나 메모를 채팅에 입력해 주세요."
        return
    if words == ["replay", "company-review"]:
        yield "**저장 기록 재생 · YB컴퍼니 저온 물류**\n\n한국어 실행 1건의 초안과 수정본을 당시 검토 순서로 표시합니다. 재생 간격은 시연용입니다."
        path = Path(__file__).with_name("data") / "yb-cold-chain-review-replay.json"
        versions = json.loads(path.read_text(encoding="utf-8"))
        project = projects()["cold-chain"]
        agents = {agent.name: agent for agent in REVIEW_AGENTS.values()}
        for number, version in enumerate(versions):
            if number:
                yield changed_sentences(versions[number - 1]["draft"], version["draft"])
            yield PostDraft(number, version["draft"], {"version": number, "phase": "draft",
                            "project": project.title, "ruleCount": len(project.rules),
                            "factCount": len(project.public_facts), "utilityMode": "verdict", "recorded": True})
            for review in version["reviews"]:
                await asyncio.sleep(1)
                yield ReviewMessage(agents[review["author"]], review["message"],
                                    chart={"version": number, **review["metric"]})
        yield ReviewMessage(None, "**저장 기록 재생 완료 · v1 검토 통과**",
                            chart={"version": len(versions) - 1, "phase": "accepted"})
        return
    if words == ["replay", "company-review", "image"]:
        yield ("**실행 기록 재생 · YB컴퍼니 저온 물류 초안 3건**\n\n"
               "같은 초안에서 Reader는 협력사 실명 3/3건을 지적했고, "
               "CompanyReview는 미공개 감소율도 3/3건 지적했습니다.")
        chart = Path(__file__).with_name("data") / "company-review-detection.png"
        yield types.Part.from_bytes(data=chart.read_bytes(), mime_type="image/png")
        yield ("**수정 전** · “오경보가 37% 감소했습니다”\n\n"
               "**수정 후** · “오경보가 의미 있게 감소했습니다”\n\n"
               "두 번째 실행의 원문입니다. 세 최종본 모두 협력사 실명과 수치를 지우고 "
               "공개 가능한 기술 교훈 2개를 보존했습니다. 회사 검토를 끈 최종본과의 비교는 미측정입니다.")
        return
    is_demo = (words[0] in {"live", "replay"} and
               (len(words) == 1 or words[1].startswith(("cal-", "pilot-"))))
    try:
        if is_demo:
            from partner_privacy_agent.live import pilot_presentation

            async for message in pilot_presentation(words):
                yield message
            return
        load_model_env()
        editor = AdkCalls()
        require_credentials(editor.model)
        async for message in write_post(request, editor):
            yield message
    except (ReviewError, ModelFailure) as exc:
        yield f"**실시간 검토 중단** · {exc}"
    except Exception as exc:
        # Provider errors may include request bodies. Only show the exception type.
        yield f"**실시간 실행 오류 · {type(exc).__name__}**\n\n모델 연결과 API 설정을 확인해 주세요."
