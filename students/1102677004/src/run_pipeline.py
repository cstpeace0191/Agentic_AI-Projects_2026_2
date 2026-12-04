"""CLI: python run_pipeline.py papers/2412.17481.pdf --minutes 10 --style dark-tech

Prints progress and writes results to runs/<run name>/. When the design sample is ready the run
pauses and asks the human (Enter = approve, any text = change request).
"""
import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from paper_agent import runlog
from paper_agent.agent import root_agent
from paper_agent.config import RUNS_DIR

APP = "paper_presentation_agent"
REQUEST_INPUT = "adk_request_input"
ANSWER_FILE = "human_answer.json"


async def run(pdf_path: str, minutes: int, on_event=None, run_dir: str = "",
              style_preset: str = "", style_text: str = "", answer=None) -> dict:
    """Run the workflow once and return the final state; at each RequestInput pause, get the reply from `answer` and resume."""
    run_dir = run_dir or str(RUNS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}_{Path(pdf_path).stem}")
    Path(run_dir).mkdir(parents=True, exist_ok=True)
    answer = answer or auto_approve
    sessions = InMemorySessionService()
    runner = Runner(agent=root_agent, app_name=APP, session_service=sessions)
    session = await sessions.create_session(app_name=APP, user_id="user")
    message = types.Content(role="user", parts=[types.Part(text=json.dumps({
        "pdf_path": pdf_path, "minutes": minutes, "run_dir": run_dir,
        "style_preset": style_preset, "style_text": style_text}))])
    invocation_id = None
    try:
        while True:
            pending = None
            async for event in runner.run_async(user_id="user", session_id=session.id, new_message=message,
                                                invocation_id=invocation_id):
                pending = _request_of(event) or pending
                _log_tool_calls(run_dir, event)
                if on_event:
                    on_event(event)
            if pending is None:
                break
            call_id, invocation_id, question = pending
            reply = await answer(question)
            message = types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
                id=call_id, name=REQUEST_INPUT, response=reply))])
    except Exception as e:
        runlog.log(run_dir, "error", message=f"{type(e).__name__}: {e}"[:600])
        raise
    session = await sessions.get_session(app_name=APP, user_id="user", session_id=session.id)
    return dict(session.state)


async def auto_approve(question: dict) -> dict:
    """Answer without asking: approve the design, stop a stage that keeps failing."""
    kind = (question.get("payload") or {}).get("kind")
    return {"approve": kind == "design", "comment": ""}


async def ask_in_terminal(question: dict) -> dict:
    payload = question.get("payload") or {}
    if payload.get("kind") == "failed_stage":
        print(f"\n🙋 Stage '{payload['stage']}' still fails verification:")
        for issue in payload.get("issues", []):
            print(f"   - [{issue.get('target', '')}] {issue.get('problem', '')}")
        text = (await asyncio.to_thread(input, "Continue with the current result anyway? [y / N] ")).strip()
        return {"approve": text.lower() in ("y", "yes"), "comment": ""}
    print("\n🙋 Design proposal:", json.dumps(payload.get("design", {}), ensure_ascii=False))
    for image in payload.get("images", []):
        print("   sample:", image)
    text = (await asyncio.to_thread(input, "Approve this design? [Enter = yes / type what to change] ")).strip()
    return {"approve": text.lower() in ("", "y", "yes"), "comment": text}


def wait_for_file(run_dir: str):
    """Wait for the answer file written by the Streamlit UI."""
    async def answer(question: dict) -> dict:
        path = Path(run_dir) / ANSWER_FILE
        while not path.exists():
            await asyncio.sleep(0.5)
        reply = json.loads(path.read_text(encoding="utf-8"))
        path.unlink()
        return {"approve": bool(reply.get("approve")), "comment": str(reply.get("comment") or "")}
    return answer


def _calls(event):
    return [p.function_call for p in (event.content.parts if event.content and event.content.parts else [])
            if p.function_call]


def _request_of(event):
    """If the event is a human-input request, return (call id, invocation id, payload)."""
    for call in _calls(event):
        if call.name == REQUEST_INPUT:
            return call.id, event.invocation_id, dict(call.args or {})
    return None


def _log_tool_calls(run_dir: str, event) -> None:
    """Log tool calls the agents make on their own (e.g. loading a skill)."""
    for call in _calls(event):
        if call.name not in (REQUEST_INPUT, "set_model_response"):
            runlog.log(run_dir, "tool", "design" if event.author == "designer" else "",
                       agent=event.author, name=call.name, args=dict(call.args or {}))


def print_event(event) -> None:
    """Print the node name and user-facing messages only."""
    path = event.node_info.path if event.node_info and event.node_info.path else ""
    node = path.rsplit("/", 1)[-1]
    route = getattr(event.actions, "route", None) if event.actions else None
    calls = [c for c in _calls(event) if c.name not in (REQUEST_INPUT, "set_model_response")]
    if calls:
        for call in calls:
            print(f"  [{event.author}] 🧩 {call.name}({', '.join(str(v) for v in (call.args or {}).values())})")
    elif event.author in ("designer", "organizer", "slide_planner", "script_writer", "verifier"):
        if event.output is not None:
            print(f"  [{node}] response received")
    elif event.content and event.content.parts and event.content.parts[0].text:
        print(event.content.parts[0].text)
    elif node and route:
        print(f"  [{node}] → {route}")
    elif node and not event.content:
        print(f"  [{node}]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="논문 PDF → 발표 슬라이드 + 대본")
    parser.add_argument("pdf_path")
    parser.add_argument("--minutes", type=int, default=10)
    parser.add_argument("--style", default="", help="스타일 스킬 이름 (예: academic-classic, dark-tech)")
    parser.add_argument("--style-text", default="", help="자유롭게 적는 스타일 요청")
    parser.add_argument("--auto-approve", action="store_true", help="디자인을 묻지 않고 승인")
    args = parser.parse_args()
    state = asyncio.run(run(args.pdf_path, args.minutes, print_event, style_preset=args.style,
                            style_text=args.style_text,
                            answer=auto_approve if args.auto_approve else ask_in_terminal))
    print(f"\n실행 폴더: {state.get('run_dir')}")
