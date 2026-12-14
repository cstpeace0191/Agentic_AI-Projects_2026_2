"""gorilla_framework(): add Gorilla's two lessons to any ADK LlmAgent.

1. read the API docs when answering  -> the search_k8s_apis tool
2. do not answer with an API you cannot show exists -> check_api_call, plus
   CheckedAgent, which checks the final answer, allows one retry with the
   checker's feedback, and otherwise answers NO_MATCHING_API.
"""
import json
from typing import Any, AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events.event import Event
from google.adk.events.event_actions import EventActions
from google.adk.utils.context_utils import Aclosing
from google.genai import types
from pydantic import Field, ValidationError

from gorilla_adk.catalog import Catalog, load_registry
from gorilla_adk.checker import Verdict, check_call
from gorilla_adk.rules import CHECK_RULES, SEARCH_RULES, feedback_message
from gorilla_adk.schema import ApiCallAnswer
from gorilla_adk.tools import make_tools, seen_operations

STATE_ANSWER = "gorilla_answer"   # the inner agent's answer (its output_key)
STATE_FINAL = "gorilla_final"     # CheckedAgent's final answer
STATE_CHECKS = "gorilla_checks"   # one entry per checked attempt
FAILSAFE = {"status": "no_matching_api", "call": "", "operation_id": "",
            "rationale": "fail-safe: no answer passed the checker"}


class CheckedAgent(BaseAgent):
    """Runs its one sub-agent, checks the answer, retries with feedback, then fails safe."""

    catalog: Any = None
    registry: dict = Field(default_factory=dict)
    max_retries: int = 1

    def _verdict(self, answer, state, invocation_id: str) -> Verdict:
        if not answer:
            return Verdict(False, ["no answer in the required format"])
        try:
            a = ApiCallAnswer.model_validate(answer)
        except ValidationError:
            return Verdict(False, ["the answer does not match the required format"])
        if a.status == "no_matching_api":
            return Verdict(True)
        return check_call(a.call, seen_operations(state, invocation_id), self.catalog, self.registry)

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        inner = self.sub_agents[0]
        yield self._save(ctx, {STATE_CHECKS: []})   # forget the checks of an earlier request in this session
        checks, final = [], None
        for attempt in range(self.max_retries + 1):
            # forget an earlier answer: from an earlier request in this session, or from the last attempt
            yield self._save(ctx, {STATE_ANSWER: None})
            try:
                async with Aclosing(inner.run_async(ctx)) as events:
                    async for event in events:
                        yield event
            except ValidationError:
                pass   # the final text did not fit the answer schema: no answer, so the check fails
            answer = ctx.session.state.get(STATE_ANSWER)
            verdict = self._verdict(answer, ctx.session.state, ctx.invocation_id)
            checks.append({"attempt": attempt + 1, "answer": answer,
                           "passed": verdict.passed, "problems": verdict.problems})
            yield self._save(ctx, {STATE_CHECKS: list(checks)})   # kept even if a later attempt fails
            if verdict.passed:
                final = answer
                break
            if attempt < self.max_retries:
                yield Event(author="user", invocation_id=ctx.invocation_id,
                            content=types.Content(role="user", parts=[
                                types.Part(text=feedback_message(verdict.problems))]))
        if final is None:
            final = dict(FAILSAFE)
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    content=types.Content(role="model", parts=[types.Part(text=json.dumps(final))]),
                    actions=EventActions(state_delta={STATE_FINAL: final, STATE_CHECKS: checks}))

    def _save(self, ctx: InvocationContext, delta: dict) -> Event:
        """An event that only changes session state."""
        return Event(author=self.name, invocation_id=ctx.invocation_id,
                     actions=EventActions(state_delta=delta))


def gorilla_framework(agent: LlmAgent, catalog: Catalog, registry: dict | None = None, *,
                      check: bool = True, max_searches: int = 5, max_retries: int = 1,
                      top_k: int = 3) -> BaseAgent:
    """Return a copy of `agent` with the search tool; with check=True also the
    check tool and the answer rule (CheckedAgent)."""
    if not isinstance(agent.instruction, str):
        raise TypeError("gorilla_framework needs an agent whose instruction is a string")
    registry = registry if registry is not None else load_registry()
    tools = make_tools(catalog, registry, with_check=check, max_searches=max_searches, top_k=top_k)
    instruction = agent.instruction + SEARCH_RULES + (CHECK_RULES if check else "")
    inner = agent.clone(update={"tools": [*agent.tools, *tools], "instruction": instruction})
    if not check:
        return inner
    return CheckedAgent(name=f"{agent.name}_checked", sub_agents=[inner],
                        catalog=catalog, registry=registry, max_retries=max_retries)
