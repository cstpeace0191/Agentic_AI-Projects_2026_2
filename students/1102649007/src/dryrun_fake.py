"""Run the workflow on a fake model that records every request. No API calls.

Shows exactly what text and settings each model call would receive, so the
prompts can be checked against the paper before any quota is spent.

Usage: .venv/bin/python dryrun_fake.py
"""

import signal
# Let "| head" end this script quietly instead of with a BrokenPipeError.
signal.signal(signal.SIGPIPE, signal.SIG_DFL)

import asyncio
from typing import AsyncGenerator

from google.adk import Runner
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.sessions import InMemorySessionService
from google.genai import types

from pas import agent

REQUESTS: list[LlmRequest] = []
FIRST_REPLY = {"text": ""}


class FakeLlm(BaseLlm):
    """Replies with reasoning on the first call and an answer on the second."""
    model: str = "fake"

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False
                                     ) -> AsyncGenerator[LlmResponse, None]:
        REQUESTS.append(llm_request)
        text = "".join(p.text or "" for c in llm_request.contents for p in c.parts)
        reply = " 9" if text.endswith(agent.ANSWER_TRIGGER) else FIRST_REPLY["text"]
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=reply)]))


async def run_one(question: str, state: dict, first_reply: str):
    REQUESTS.clear()
    FIRST_REPLY["text"] = first_reply
    config = types.GenerateContentConfig(temperature=0, max_output_tokens=256)
    workflow = agent.build(FakeLlm(), config, config)
    sessions = InMemorySessionService()
    runner = Runner(agent=workflow, app_name="dryrun", session_service=sessions)
    session = await sessions.create_session(app_name="dryrun", user_id="u", state=state)
    message = types.Content(role="user", parts=[types.Part(text=question)])
    async for event in runner.run_async(user_id="u", session_id=session.id, new_message=message):
        if event.content and event.content.parts and event.author == "plan_and_solve":
            print("  final event:", event.content.parts[0].text)
    session = await sessions.get_session(app_name="dryrun", user_id="u", session_id=session.id)
    for i, req in enumerate(REQUESTS, 1):
        print(f"  --- model call {i}: system instruction = {req.config.system_instruction!r}")
        print(f"      temperature={req.config.temperature} max_output_tokens={req.config.max_output_tokens}")
        for c in req.contents:
            print(f"      [{c.role}] {''.join(p.text or '' for p in c.parts)!r}")
    print("  state:", {k: session.state.get(k) for k in ("answer_path", "pred")})


async def main():
    q = "Janet's ducks lay 16 eggs per day. She eats three and bakes with four. She sells the rest at $2. How much does she make?"
    print("Case 1: GSM8K, plan trigger, reasoning without 'The answer is' -> two calls")
    await run_one(q, {"trigger_id": "201", "dataset": "gsm8k"},
                  "\nStep 1: 16 - 3 - 4 = 9 eggs.\nStep 2: 9 x $2 = $18.")
    print("\nCase 2: GSM8K, step-by-step trigger, reasoning states 'The answer is' -> one call")
    await run_one(q, {"trigger_id": "101", "dataset": "gsm8k"}, " 16 - 3 - 4 = 9. 9 x 2 = 18. The answer is $18.")
    print("\nCase 3: AQuA, detailed plan trigger, answer read as a letter")
    await run_one("A man rows 4 kmph in still water and 2 kmph against the current. His rate along the current is: "
                  "Answer Choices: (A) 15 kmph (B) 6 kmph (C) 12 kmph (D) 14 kmph (E) 8 kmph",
                  {"trigger_id": "305", "dataset": "aqua"}, " Current = 2 kmph, so along = 6. The answer is (B) 6 kmph.")


if __name__ == "__main__":
    asyncio.run(main())
