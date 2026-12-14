"""User-facing entry point for ADK Web."""

from google.adk.agents import BaseAgent
from google.adk.events import Event
from google.genai import types
from pydantic import ValidationError

from .cases import Case, dataset
from .demo import replay
from linkedin_post_agent.model import load_model_env
from linkedin_post_agent.model_calls import AdkCalls, ModelFailure, require_credentials
from .workflow import MODES, ReviewError, revisions


HELP = """파트너 식별 위험과 기술 교훈 보존을 검토합니다.

- `replay` — API 키 없이 준비된 합성 원고 3개를 비교합니다.
- `demo` — 설정한 모델로 cal-01 사례를 작성하고 RUPTA 방식으로 검토합니다.
- `demo pilot-03 generic` — 사례와 조건을 지정합니다. 조건은 quality, generic, rupta입니다.
- 직접 만든 합성 사례는 id, memo, profiles, target, lessons 필드를 갖는 JSON으로 입력합니다.
"""


class PartnerPrivacyAgent(BaseAgent):
    async def _run_async_impl(self, ctx):
        def show(text):
            return Event(invocation_id=ctx.invocation_id, author=self.name,
                         content=types.Content(role="model", parts=[types.Part(text=text)]))

        parts = ctx.user_content.parts if ctx.user_content else []
        request = "".join(part.text or "" for part in parts or []).strip()
        if request.lower() == "replay":
            yield show(replay())
            return
        mode = "rupta"
        if request.startswith("{"):
            try:
                case = Case.model_validate_json(request)
            except ValidationError:
                yield show("합성 사례 JSON을 확인해 주세요.\n\n" + HELP)
                return
        elif request.split()[:1] == ["demo"]:
            args = request.split()[1:]
            cases, _ = dataset()
            case = cases.get(args[0] if args else "cal-01")
            mode = args[1] if len(args) >= 2 else mode
            if case is None or mode not in MODES or len(args) > 2:
                yield show(HELP)
                return
        else:
            yield show(HELP)
            return

        try:
            load_model_env(pilot=True)
            editor = AdkCalls(app_name="partner_privacy_agent")
            require_credentials(editor.model)
            async for version in revisions(case, mode, editor):
                checks = [f"글자 수 {len(version.draft)}", f"품질 {'통과' if version.quality.passed else '수정 필요'}"]
                if version.control:
                    candidates = version.control.reader.candidates
                    preserved = sum(bool(q) for q in version.control.utility.evidence)
                    checks.extend([f"가능 후보 {len(candidates)}곳", f"교훈 {preserved}/{len(case.lessons)}개"])
                line = f"v{version.number} · " + " · ".join(checks)
                if version.control:
                    clues = " / ".join(version.control.reader.evidence)
                    if clues:
                        line += "\n\n독자가 사용한 원고 단서 · " + clues
                if version.status == "accepted":
                    yield show(f"{line}\n\n**{mode} 조건 검토 통과**\n\n{version.draft}")
                elif version.status == "limit_reached":
                    yield show(line + "\n\n수정 한도에 도달했고 검토 기준을 충족하지 못했습니다.")
                else:
                    yield show(line + " · 수정 중")
        except (ReviewError, ModelFailure) as exc:
            yield show(f"검토를 완료할 수 없습니다. {exc}")


root_agent = PartnerPrivacyAgent(name="PartnerPrivacyAgent", description="LinkedIn 파트너 프라이버시 검토")

