"""Short, isolated ADK agent turns backed by the OpenAI Responses API."""
from __future__ import annotations

import asyncio
import json

from google.adk.agents import LlmAgent
from google.adk.integrations.openai import OpenAIResponsesLlm
from google.adk.runners import InMemoryRunner
from google.genai import types
from openai import AsyncOpenAI

from .role_skills import skill_instructions


def openai_client():
    return AsyncOpenAI(timeout=30.0, max_retries=0)


async def _turn(model, name, instruction, context, schema, usage, *, common, agent=None, skill_role=None):
    # Fresh sessions isolate independent analysts and separate the two rounds.
    if agent is None:
        agent = LlmAgent(name=name, model=model, include_contents="none")
    if skill_role is not None:
        instruction = f"{skill_instructions(skill_role)}\n\n{instruction}"
    agent.instruction = f"{common}\n\n{instruction}"
    agent.output_schema = schema
    async with InMemoryRunner(agent=agent, app_name="paper_trader") as runner:
        session = await runner.session_service.create_session(app_name="paper_trader", user_id="paper")
        content = types.Content(role="user", parts=[types.Part(text=json.dumps(context, ensure_ascii=False))])
        answer = None
        async for event in runner.run_async(user_id="paper", session_id=session.id, new_message=content):
            if event.is_final_response() and event.content and event.author == name:
                text = "".join(part.text or "" for part in (event.content.parts or []) if not part.thought)
                if text.strip():
                    answer = schema.model_validate_json(text).model_dump()
                    usage.append(event.usage_metadata)
        if answer is not None:
            return answer
    raise RuntimeError("에이전트가 유효한 최종 응답을 반환하지 않았습니다.")


async def _parallel(turns):
    # A failed branch cancels sibling requests before closing the shared HTTP client.
    tasks = [asyncio.create_task(turn) for turn in turns]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def _usage_totals(records):
    def total(field):
        counts = [getattr(record, field, None) for record in records]
        return sum(counts) if all(count is not None for count in counts) else None

    return dict(calls=len(records), input_tokens=total("prompt_token_count"),
                output_tokens=total("candidates_token_count"))
