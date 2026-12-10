"""The actual Google-ADK multi-agent system (MAS) being optimized.

Builds a real ADK agent graph (``SequentialAgent`` of ``ParallelAgent``
layers) from a ``Topology`` description (``mas/topology.py``,
``mas/topologies.py``). Each agent's output is stored under its own
``output_key`` in session state, and a downstream agent's instruction
template reads its predecessors' keys as incoming context (``C_i`` in
Eq. 1 of the MASPO paper) -- this is ADK's built-in instruction/state
templating, not custom plumbing.
"""

from __future__ import annotations

import asyncio
import os
import re
import uuid
from dataclasses import dataclass, field
from typing import AsyncIterator, Dict, TypedDict

from google.adk.agents import Agent, BaseAgent, ParallelAgent, SequentialAgent
from google.adk.runners import InMemoryRunner
from google.genai import types

from retry_utils import throttle, with_retry

from .topology import Topology, output_key

APP_NAME = "maspo_demo"
DEFAULT_MODEL = os.environ.get("MAS_MODEL", "gemini-3.5-flash-lite")

_ANSWER_RE = re.compile(r"<answer>(.*?)</answer>", re.DOTALL | re.IGNORECASE)


def extract_answer(text: str) -> str:
    """Pulls the content of the final <answer> tag, or returns the raw text."""
    if not text:
        return ""
    matches = _ANSWER_RE.findall(text)
    if matches:
        return matches[-1].strip()
    return text.strip()


async def _throttle_before_model_call(context, llm_request) -> None:
    # Flat per-call delay so concurrent/sequential model calls (ADK's and
    # maspo/llm.py's) stay under the Gemini free-tier RPM cap.
    await throttle()
    return None


def build_agent(agent_key: str, prompts: Dict[str, str], model: str) -> Agent:
    return Agent(
        name=agent_key,
        model=model,
        instruction=prompts[agent_key],
        output_key=output_key(agent_key),
        before_model_callback=_throttle_before_model_call,
    )


def build_pipeline(topology: Topology, prompts: Dict[str, str], model: str = DEFAULT_MODEL) -> BaseAgent:
    """Builds the ADK agent graph: a SequentialAgent over the topology's
    layers, each layer a ParallelAgent when it has more than one agent."""
    layers = []
    for group in topology.parallel_groups:
        members = [build_agent(key, prompts, model) for key in group]
        if len(members) == 1:
            layers.append(members[0])
        else:
            layers.append(ParallelAgent(name=f"{topology.name}_{'_'.join(group)}", sub_agents=members))
    return SequentialAgent(name=f"{topology.name}_mas", sub_agents=layers)


@dataclass
class MASResult:
    question: str
    outputs: Dict[str, str] = field(default_factory=dict)
    final_answer: str = ""

    def output_for(self, agent_key: str) -> str:
        return self.outputs.get(output_key(agent_key), "")


class StepEvent(TypedDict):
    agent: str  # one of topology.agent_order, or "final"
    output: str


async def _run_single_agent(
    agent_key: str,
    state: Dict[str, str],
    prompts: Dict[str, str],
    model: str,
) -> str:
    """Runs one ADK agent turn with ``state`` as the session's initial state.

    Builds its own ``InMemoryRunner`` per call (cheap, in-memory) rather
    than sharing one across callers, since parallel-layer agents are run
    concurrently via ``asyncio.gather`` and a shared runner's ``.agent``
    would race between them.
    """
    agent = build_agent(agent_key, prompts, model)
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    user_id = "maspo_user"

    async def _execute():
        session_id = str(uuid.uuid4())
        await runner.session_service.create_session(
            app_name=APP_NAME, user_id=user_id, session_id=session_id, state=state,
        )
        new_message = types.Content(role="user", parts=[types.Part(text="Begin.")])
        async for _event in runner.run_async(
            user_id=user_id, session_id=session_id, new_message=new_message,
        ):
            pass  # We only need the final session state, not intermediate events.
        return await runner.session_service.get_session(
            app_name=APP_NAME, user_id=user_id, session_id=session_id
        )

    # Retries re-run this single turn (a fresh session) rather than the
    # whole pipeline, since a 429 can surface after ADK's own internal
    # retry budget is already spent.
    session = await with_retry(_execute)
    return session.state.get(output_key(agent_key), "")


async def run_pipeline_stream(
    topology: Topology,
    question: str,
    prompts: Dict[str, str],
    model: str = DEFAULT_MODEL,
) -> AsyncIterator[StepEvent]:
    """Runs the MAS one layer at a time, yielding each agent's output.

    Each agent still runs as a real ADK ``Agent``/``Runner`` turn; state is
    threaded between layers explicitly (mirroring what
    ``SequentialAgent``/``ParallelAgent`` do internally) so callers -- e.g.
    the web UI -- can show progress as it happens instead of waiting for
    the whole graph to finish. Agents within one parallel layer genuinely
    run concurrently via ``asyncio.gather``.
    """
    state: Dict[str, str] = {"question": question}
    for group in topology.parallel_groups:
        outputs = await asyncio.gather(
            *[_run_single_agent(key, state, prompts, model) for key in group]
        )
        for key, text in zip(group, outputs):
            state[output_key(key)] = text
            yield {"agent": key, "output": text}
    final_text = state.get(output_key(topology.final_agent), "")
    yield {"agent": "final", "output": extract_answer(final_text)}


async def run_pipeline(
    topology: Topology,
    question: str,
    prompts: Dict[str, str],
    model: str = DEFAULT_MODEL,
) -> MASResult:
    """Runs the full MAS once on a single question."""
    outputs: Dict[str, str] = {}
    final_answer = ""
    async for event in run_pipeline_stream(topology, question, prompts, model):
        if event["agent"] == "final":
            final_answer = event["output"]
        else:
            outputs[output_key(event["agent"])] = event["output"]
    return MASResult(question=question, outputs=outputs, final_answer=final_answer)
