"""가람대학교 학사 상담 에이전트 (Google ADK).

build_agent(playbook)로 플레이북(ACE가 쌓은 교훈)을 넣은 에이전트를 만든다.
`adk web` 에서는 플레이북 없는 기본 에이전트(root_agent)가 뜬다.
"""
import os
import threading
import time

from dotenv import load_dotenv

from google.adk.agents import LlmAgent

from .tools import analyze_courses, calculate, get_rules, get_student_record

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

MODEL = os.getenv("MODEL") or "gemini-3.5-flash-lite"

BASE_INSTRUCTION = """당신은 가람대학교 학사 상담 에이전트입니다.
학생의 질문에 답하려면 get_student_record로 학생 기록을, get_rules로 관련 규정을 확인하세요.
계산이 필요하면 calculate 도구를 쓸 수 있습니다.
답변 마지막 줄은 반드시 다음 형식으로 끝내세요:
정답: <값>
(<값>은 숫자 하나, 또는 '예'/'아니오' 하나만 씁니다.)"""


def instruction_with(playbook: list[str]) -> str:
    if not playbook:
        return BASE_INSTRUCTION
    items = "\n".join(f"- {p}" for p in playbook)
    return BASE_INSTRUCTION + "\n\n## 플레이북 (이전 실수에서 배운 교훈)\n" + items


# --- 요청 한도를 넘지 않도록 모델 호출 간격을 조절 ---
_lock = threading.Lock()
_last = [0.0]
STATS = {"llm_calls": 0}


def throttle(*_args, **_kwargs):
    rpm = float(os.getenv("RPM") or "25")
    gap = 60.0 / rpm
    with _lock:
        wait = _last[0] + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        STATS["llm_calls"] += 1
    return None


CODE_TOOL_NOTE = "\n\n수강 기록으로 계산할 때는 analyze_courses 도구로 파이썬 코드를 실행해 기록을 직접 처리할 수 있습니다."


def build_agent(playbook: list[str] | None = None, code_tool: bool = False) -> LlmAgent:
    """code_tool=True면 수강 기록을 코드로 처리하는 analyze_courses 도구를 추가한다 (추가 실험)."""
    tools = [get_student_record, get_rules, calculate] + ([analyze_courses] if code_tool else [])
    text = instruction_with(playbook or []) + (CODE_TOOL_NOTE if code_tool else "")
    # 함수로 주면 ADK가 교훈 속의 {이름}을 변수로 바꾸려 하지 않고 글자 그대로 보낸다
    return LlmAgent(
        name="academic_advisor",
        model=MODEL,
        instruction=lambda _ctx: text,
        tools=tools,
        before_model_callback=throttle,
    )


root_agent = build_agent()
