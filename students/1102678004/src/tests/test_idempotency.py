"""reserve_room keys the hold by ADK's invocation_id (slide 9)."""
import sys
import unittest
from collections.abc import AsyncGenerator
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

from agent import DemoModel, create_booking_agent  # noqa: E402
from google.adk.models.llm_request import LlmRequest  # noqa: E402
from google.adk.models.llm_response import LlmResponse  # noqa: E402
from google.genai import types  # noqa: E402
from harness import APP_NAME, USER_ID, InMemoryRunner, run_turn  # noqa: E402


class CallsTwiceModel(DemoModel):
    """Calls reserve_room twice inside one request before answering."""

    calls: int = 0

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False
                                     ) -> AsyncGenerator[LlmResponse, None]:
        self.calls += 1
        if self.calls <= 2:
            part = types.Part.from_function_call(name="reserve_room", args={})
        else:
            part = types.Part.from_text(text="done")
        yield LlmResponse(
            content=types.Content(role="model", parts=[part]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=0, candidates_token_count=0, total_token_count=0),
        )


class Idempotency(unittest.IsolatedAsyncioTestCase):
    async def _session(self, bookings, model):
        runner = InMemoryRunner(agent=create_booking_agent(bookings, model), app_name=APP_NAME)
        session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
        return runner, session

    async def test_two_calls_in_one_request_make_one_hold(self):
        bookings, model = {}, CallsTwiceModel()
        runner, session = await self._session(bookings, model)
        async with runner:
            booking_id = await run_turn(runner, USER_ID, session.id)
        self.assertEqual(model.calls, 3)  # two tool calls, then the answer
        self.assertEqual(list(bookings), [booking_id])

    async def test_each_new_request_gets_a_new_id_and_hold(self):
        bookings = {}
        runner, session = await self._session(bookings, DemoModel())
        async with runner:
            first = await run_turn(runner, USER_ID, session.id)
            second = await run_turn(runner, USER_ID, session.id)
        self.assertNotEqual(first, second)
        self.assertEqual(set(bookings), {first, second})

    async def test_tool_declares_no_parameters(self):
        # The LLM cannot choose the booking id: tool_context is hidden from the declaration.
        bookings = {}
        agent = create_booking_agent(bookings, DemoModel())
        tools = await agent.canonical_tools()
        decl = tools[0]._get_declaration()
        self.assertEqual(decl.name, "reserve_room")
        props = decl.parameters.properties if decl.parameters else None
        self.assertFalse(props)


if __name__ == "__main__":
    unittest.main()
