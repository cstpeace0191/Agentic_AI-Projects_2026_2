"""ADK agent for the saga version: lookup, hold and notify, each logged for compensation.

Differences from the project's agent.py (which is left unchanged):
  - the room, time and number of attendees come from the request (two rooms, with capacities)
  - check_availability lets the model look before it books (read-only, nothing to undo)
  - notify_attendees is a second external effect, so undo has an order to get right
  - every effect is logged as intent -> done | failed in the store's oplog before/after it happens
  - the model gets no cancel tool: undo is the application's job, not the model's judgement
booking_id is still the ADK invocation id, so one request makes at most one hold.
"""
from __future__ import annotations

import re
from collections.abc import AsyncGenerator
from typing import Any

from google.adk.agents import Agent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from .coordinator import Coordinator
from .store import SlotTaken, Store

ROOMS = {"회의실 A": 4, "회의실 B": 8}  # name -> capacity
BUSINESS_HOURS = ("09:00", "18:00")


def booking_request(room: str = "회의실 A", time_slot: str = "15:00", attendees: int = 3) -> str:
    return f"{room}를 {time_slot}에 {attendees}명으로 예약하고 참석자에게 알린 뒤 최종 확정해줘."


SAGA_REQUEST = booking_request()

INSTRUCTION = (
    "회의실 예약 요청에서 회의실, 시간(HH:MM), 참석 인원을 읽으세요. "
    "필요하면 check_availability로 먼저 비어 있는지 확인할 수 있습니다. "
    "reserve_room은 요청 하나에 한 번만 호출하세요. "
    "가예약이 되면(status가 held) notify_attendees를 호출해 참석자에게 알리세요. "
    "예약할 수 없다는 결과가 오면 다른 회의실이나 시간으로 임의로 바꾸지 말고 그 사실을 사용자에게 알리세요. "
    "결과는 한국어로 짧게 안내하세요. 예약의 최종 확정은 앱이 처리합니다."
)


def normalize_room(value: str) -> str | None:
    compact = re.sub(r"\s+", "", value or "")
    for name in ROOMS:
        if compact in (name.replace(" ", ""), name[-1], name[-1].lower()):
            return name
    m = re.search(r"([A-Za-z])$", compact)
    if m and f"회의실 {m.group(1).upper()}" in ROOMS:
        return f"회의실 {m.group(1).upper()}"
    return None


def normalize_time(value: str) -> str | None:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", value or "")
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def create_saga_agent(store: Store, coord: Coordinator, model: BaseLlm | str, *,
                      with_lookup: bool = True) -> Agent:
    def check_availability(room: str, time: str) -> dict[str, Any]:
        """Look up whether a meeting room is free at a time (HH:MM). Read-only."""
        name, slot = normalize_room(room), normalize_time(time)
        if name is None or slot is None:
            return {"status": "invalid", "rooms": list(ROOMS), "time_format": "HH:MM"}
        taken = store.active(name, slot)
        return {"status": "ok", "room": name, "time": slot, "capacity": ROOMS[name],
                "available": not taken, "active_bookings": len(taken)}

    def reserve_room(room: str, time: str, attendees: int, tool_context: ToolContext) -> dict[str, Any]:
        """Hold a meeting room at a time (HH:MM) for a number of attendees. One hold per user request."""
        name, slot = normalize_room(room), normalize_time(time)
        if name is None or slot is None:
            return {"status": "invalid", "rooms": list(ROOMS), "time_format": "HH:MM"}
        booking_id = tool_context.invocation_id
        coord.begin(booking_id, "reserve_room", {"room": name, "time": slot, "attendees": attendees})
        try:
            booking = store.hold(booking_id, name, slot, int(attendees), session_id=tool_context.session.id)
        except SlotTaken:
            coord.failed(booking_id, "reserve_room", "slot taken")
            return {"status": "unavailable", "room": name, "time": slot,
                    "reason": "이미 다른 예약이 있는 시간입니다."}
        coord.done(booking_id, "reserve_room")
        tool_context.state["booking_id"] = booking_id
        return {"status": booking["status"], "booking_id": booking_id, "room": booking["room"],
                "time": booking["time"], "attendees": booking["attendees"]}

    def notify_attendees(tool_context: ToolContext) -> dict[str, Any]:
        """Send the attendees a notice about the hold made in this request. Call after reserve_room."""
        booking_id = tool_context.invocation_id
        booking = store.booking(booking_id)
        if not booking or booking["status"] not in ("held", "confirmed"):
            return {"status": "skipped", "reason": "이 요청에서 만든 가예약이 없습니다."}
        coord.begin(booking_id, "notify_attendees")
        store.send_notice(booking_id)
        coord.done(booking_id, "notify_attendees")
        tool_context.state["notice_sent"] = True
        return {"status": "sent", "booking_id": booking_id}

    tools = [check_availability, reserve_room, notify_attendees] if with_lookup else [reserve_room, notify_attendees]
    return Agent(name="saga_booking_agent", model=model, instruction=INSTRUCTION, tools=tools)


REQUEST_RE = re.compile(r"(회의실\s*[A-Z])\S*\s+(\d{1,2}:\d{2})\S*\s+(\d+)\s*명")


class SagaDemoModel(BaseLlm):
    """Scripted stand-in for an LLM: reserve -> notify -> reply, with no API key."""

    model: str = "saga-booking-demo"

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False
                                     ) -> AsyncGenerator[LlmResponse, None]:
        contents = llm_request.contents
        # function responses are also role "user", so the request is the last user content with text
        start = max(i for i, c in enumerate(contents)
                    if c.role == "user" and any(p.text for p in c.parts or []))
        text = " ".join(p.text for p in contents[start].parts if p.text)
        responses = {p.function_response.name: p.function_response.response or {}
                     for c in contents[start + 1:] for p in c.parts or [] if p.function_response}
        reserve = responses.get("reserve_room")
        if reserve is None:
            m = REQUEST_RE.search(text)
            part = (types.Part.from_function_call(name="reserve_room", args={
                        "room": m.group(1), "time": m.group(2), "attendees": int(m.group(3))})
                    if m else types.Part.from_text(text="회의실, 시간, 인원을 알려 주세요."))
        elif reserve.get("status") != "held":
            part = types.Part.from_text(text="요청한 회의실은 그 시간에 예약할 수 없습니다.")
        elif "notify_attendees" not in responses:
            part = types.Part.from_function_call(name="notify_attendees", args={})
        else:
            part = types.Part.from_text(text="가예약을 만들고 참석자에게 알렸습니다. 최종 확정은 앱이 처리합니다.")
        yield LlmResponse(
            content=types.Content(role="model", parts=[part]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=0, candidates_token_count=0, total_token_count=0))
