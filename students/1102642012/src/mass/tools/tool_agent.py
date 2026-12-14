"""ADK custom agent that runs deterministic Python tools and writes the result into session state."""
from typing import AsyncGenerator

from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

from .feedback_tools import build_evidence


class ToolAgent(BaseAgent):
    """Reads state['feedback'] -> writes state['evidence']. Costs no LLM call (it is 1 'agent' for budget purposes)."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        evidence = build_evidence(ctx.session.state.get("feedback", ""))
        yield Event(author=self.name, content=types.Content(role="model", parts=[types.Part(text=evidence)]),
                    actions=EventActions(state_delta={"evidence": evidence}))
