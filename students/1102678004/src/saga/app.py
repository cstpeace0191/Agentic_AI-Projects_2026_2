"""The application around the saga agent: ask, then confirm or roll back.

    app = SagaApp(Store("bookings.db"), SagaDemoModel())
    sid = await app.new_session()
    turn = await app.ask(sid, SAGA_REQUEST)
    outcome = await app.finish(sid, turn)      # validate -> confirm, or compensate in reverse -> rewind

Compared with main.run_scenario: the ledger survives the process, the database refuses a second
active hold on a slot, undo covers every live request from the target on (not one booking id),
the notice is retracted before its booking is cancelled, and nothing is rewound until every
compensation has succeeded.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from google.adk.models.base_llm import BaseLlm
from google.adk.runners import InMemoryRunner
from google.genai import types

from .agent import BUSINESS_HOURS, ROOMS, create_saga_agent
from .coordinator import Coordinator, RollbackReport
from .store import Store

APP_NAME, USER_ID = "room_booking_saga", "demo_user"


@dataclass
class Turn:
    invocation_id: str | None
    calls: list[str] = field(default_factory=list)  # tool calls in order, e.g. ["reserve_room", "notify_attendees"]
    responses: dict[str, Any] = field(default_factory=dict)  # last response per tool
    final_text: str = ""
    error: str | None = None


@dataclass
class Outcome:
    confirmed: bool
    problems: list[str]
    rollback: RollbackReport | None = None


class SagaApp:
    def __init__(self, store: Store, model: BaseLlm | str, *, with_lookup: bool = True) -> None:
        self.store = store
        self.coord = Coordinator(store, ROOMS, BUSINESS_HOURS)
        self.agent = create_saga_agent(store, self.coord, model, with_lookup=with_lookup)
        self.runner = InMemoryRunner(agent=self.agent, app_name=APP_NAME)

    async def __aenter__(self) -> "SagaApp":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.runner.close()
        self.store.close()  # closing twice is harmless

    async def new_session(self) -> str:
        session = await self.runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
        return session.id

    async def session(self, session_id: str) -> Any:
        return await self.runner.session_service.get_session(app_name=APP_NAME, user_id=USER_ID,
                                                             session_id=session_id)

    async def ask(self, session_id: str, text: str) -> Turn:
        message = types.Content(role="user", parts=[types.Part.from_text(text=text)])
        turn = Turn(invocation_id=None)
        try:
            async for event in self.runner.run_async(user_id=USER_ID, session_id=session_id, new_message=message):
                turn.invocation_id = turn.invocation_id or event.invocation_id
                for part in (event.content.parts if event.content else None) or []:
                    if part.function_call:
                        turn.calls.append(part.function_call.name)
                    if part.function_response:
                        turn.responses[part.function_response.name] = part.function_response.response
                    if part.text and event.author != "user" and not getattr(part, "thought", False):
                        turn.final_text = part.text
        except Exception as exc:  # e.g. a tool that wrote and then timed out
            turn.error = f"{type(exc).__name__}: {exc}"
            if turn.invocation_id is None:  # the user event is stored first, so the id is recoverable
                events = (await self.session(session_id)).events
                turn.invocation_id = events[-1].invocation_id if events else None
        return turn

    async def rollback(self, session_id: str, before_invocation_id: str) -> RollbackReport:
        return await self.coord.rollback(self.runner, app_name=APP_NAME, user_id=USER_ID,
                                         session_id=session_id, before_invocation_id=before_invocation_id)

    async def finish(self, session_id: str, turn: Turn, *, external_ok: bool = True) -> Outcome:
        """Confirm the request's booking if the turn ended cleanly and passes validation, otherwise
        undo the request. A turn that raised (a tool that wrote, then timed out) is never confirmed."""
        if turn.invocation_id is None:
            return Outcome(confirmed=False, problems=[turn.error or "the request never reached the agent"])
        problems = self.coord.confirm(turn.invocation_id, external_ok=external_ok, turn_error=turn.error)
        if not problems:
            return Outcome(confirmed=True, problems=[])
        return Outcome(confirmed=False, problems=problems,
                       rollback=await self.rollback(session_id, turn.invocation_id))
