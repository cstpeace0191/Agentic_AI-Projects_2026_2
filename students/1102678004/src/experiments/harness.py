"""Shared helpers for the keyless evidence scripts and the tests.

Everything here runs the project's own code (agent.py, main.py) with the scripted
DemoModel, so no API key or network is needed. Faults are injected at run time by
patching names inside the imported `main` module; the files on disk are never changed.
"""
from __future__ import annotations

import contextlib
import functools
import io
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import main  # noqa: E402  (the project's main.py)
from agent import BOOKING_REQUEST, DemoModel, create_booking_agent  # noqa: E402
from google.adk.events._rewind_events import get_active_events  # noqa: E402  (ADK's own "live events" filter)
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

APP_NAME, USER_ID = main.APP_NAME, main.USER_ID


class InjectedFault(RuntimeError):
    """Raised by a step that a script made fail on purpose."""


@contextlib.contextmanager
def quiet():
    """Hide main.py's printout and ADK's error logs (expected when a fault is injected)."""
    adk_logger = logging.getLogger("google_adk")
    old_level = adk_logger.level
    adk_logger.setLevel(logging.CRITICAL)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            yield
    finally:
        adk_logger.setLevel(old_level)


async def run_turn(runner: InMemoryRunner, user_id: str, session_id: str, text: str = BOOKING_REQUEST) -> str | None:
    """Send one user message; return the invocation id whose reserve_room call returned (like main.py does)."""
    message = types.Content(role="user", parts=[types.Part.from_text(text=text)])
    booking_id = None
    async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=message):
        for part in (event.content.parts if event.content else None) or []:
            if part.function_response and part.function_response.name == "reserve_room":
                booking_id = event.invocation_id
    return booking_id


@dataclass
class Observation:
    """What a run left behind in the session (inside ADK) and in the ledger (outside ADK)."""

    session_booking_id: str  # "X" = the request's id, "None" = key kept with value None, "absent" = no key
    ledger: list[str]  # status of every hold, e.g. ["held"]
    events_stored: int
    events_live: int  # after ADK's rewind filter, i.e. what later prompts are built from
    error: str | None = None
    calls: list[str] = field(default_factory=list)

    @property
    def holds(self) -> int:
        return len(self.ledger)


def observe(session: Any, bookings: dict, request_id: str | None, error: BaseException | None = None,
            calls: list[str] | None = None) -> Observation:
    state = session.state
    if "booking_id" not in state:
        sid = "absent"
    elif state["booking_id"] is None:
        sid = "None"
    elif request_id is not None and state["booking_id"] == request_id:
        sid = "X"
    else:
        sid = "other"
    return Observation(
        session_booking_id=sid,
        ledger=[b["status"] for b in bookings.values()],
        events_stored=len(session.events),
        events_live=len(get_active_events(list(session.events))),
        error=None if error is None else type(error).__name__,
        calls=list(calls or []),
    )


async def only_session(runner: InMemoryRunner) -> Any:
    listed = await runner.session_service.list_sessions(app_name=APP_NAME, user_id=USER_ID)
    assert len(listed.sessions) == 1, len(listed.sessions)
    return await runner.session_service.get_session(app_name=APP_NAME, user_id=USER_ID,
                                                    session_id=listed.sessions[0].id)


async def run_main_scenario(*, confirm_ok: bool, compensate: bool, cancel_raises: bool = False,
                            rewind_raises: bool = False, tool_times_out: bool = False) -> Observation:
    """Run the real main.run_scenario once, optionally with one injected fault, and observe the result."""
    captured: dict[str, Any] = {"calls": []}
    orig_create, orig_runner, orig_cancel = main.create_booking_agent, main.InMemoryRunner, main.cancel_booking

    def create(bookings, model):
        captured["ledger"] = bookings
        agent = orig_create(bookings, model)
        if tool_times_out:
            tool = agent.tools[0]

            @functools.wraps(tool)
            def reserve_room(tool_context):
                tool(tool_context)  # the hold is written to the ledger ...
                raise TimeoutError("booking API timed out after the write")  # ... but the call never returns

            agent.tools[0] = reserve_room
        return agent

    class CapturingRunner(orig_runner):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            captured["runner"] = self

        async def rewind_async(self, **kwargs):
            captured["calls"].append("rewind")
            if rewind_raises:
                raise InjectedFault("rewind_async failed")
            return await super().rewind_async(**kwargs)

    def cancel(bookings, booking_id):
        captured["calls"].append("cancel")
        if cancel_raises:
            raise InjectedFault("cancel_booking failed")
        return orig_cancel(bookings, booking_id)

    main.create_booking_agent, main.InMemoryRunner, main.cancel_booking = create, CapturingRunner, cancel
    error = None
    try:
        with quiet():
            await main.run_scenario("evidence", model=DemoModel(), confirm_ok=confirm_ok, compensate=compensate)
    except Exception as exc:  # the fault (or its consequence) is part of the observation
        error = exc
    finally:
        main.create_booking_agent, main.InMemoryRunner, main.cancel_booking = orig_create, orig_runner, orig_cancel
    session = await only_session(captured["runner"])
    request_id = session.events[0].invocation_id if session.events else None
    return observe(session, captured["ledger"], request_id, error, captured["calls"])


def markdown_table(header: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


def versions_line() -> str:
    from importlib import metadata
    return (f"google-adk {metadata.version('google-adk')} · google-genai {metadata.version('google-genai')} "
            f"· Python {sys.version.split()[0]} · model: DemoModel (scripted, no API key)")


def write_report(name: str, text: str) -> Path:
    out = ROOT / "experiments" / "results" / f"{name}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out


__all__ = ["ROOT", "APP_NAME", "USER_ID", "BOOKING_REQUEST", "DemoModel", "InMemoryRunner", "InjectedFault",
           "Observation", "create_booking_agent", "markdown_table", "observe", "quiet", "run_main_scenario",
           "run_turn", "versions_line", "write_report"]
