from collections.abc import AsyncGenerator

from google.adk.agents import Agent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.tool_context import ToolContext
from google.genai import types

ROOM = "회의실 A"
TIME_SLOT = "15:00"
BOOKING_REQUEST = f"{ROOM}를 {TIME_SLOT}에 예약하고 최종 확정해줘."


class DemoModel(BaseLlm):
    """Request the same ADK tool call every time without a model API."""

    model: str = "room-booking-demo"

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        latest_parts = llm_request.contents[-1].parts or []
        if any(part.function_response for part in latest_parts):
            part = types.Part.from_text(text="회의실 가예약을 만들었습니다.")
        else:
            part = types.Part.from_function_call(name="reserve_room", args={})

        yield LlmResponse(
            content=types.Content(role="model", parts=[part]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=0, candidates_token_count=0, total_token_count=0
            ),
        )


def create_booking_agent(
    bookings: dict[str, dict[str, str]], model: BaseLlm | str
) -> Agent:
    def reserve_room(tool_context: ToolContext) -> dict[str, str]:
        """Hold room A at 15:00 so the app can confirm the reservation."""
        booking_id = tool_context.invocation_id
        booking = bookings.setdefault(
            booking_id, {"room": ROOM, "time": TIME_SLOT, "status": "held"}
        )
        tool_context.state["booking_id"] = booking_id
        return {"booking_id": booking_id, **booking}

    return Agent(
        name="room_booking_agent",
        model=model,
        instruction=(
            f"{ROOM}를 {TIME_SLOT}에 예약하려는 요청에는 reserve_room을 한 번 호출하세요. "
            "도구가 반환하면 가예약 결과를 한국어로 안내하세요. "
            "예약의 최종 확정은 앱이 처리합니다."
        ),
        tools=[reserve_room],
    )
