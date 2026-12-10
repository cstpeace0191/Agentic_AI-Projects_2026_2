"""Lightweight, direct-Gemini re-simulation of the MAS pipeline.

The live demo (``mas/pipeline.py``) runs the agents through Google ADK.
The optimizer needs to re-run the pipeline *many* times per search round
with different candidate prompts plugged in at one agent and the rest
held fixed (to compute Lookahead/Global reward terms), and to splice in
an already-generated upstream trace without regenerating it. Spinning up
an ADK ``Runner``/session for each of those is unnecessary overhead, so
this module replicates just the state-threading behaviour ADK's
instruction templating gives us (``{question}``, ``{<agent>_output}``)
with plain ``str.format_map`` and direct Gemini calls -- generalized
over any ``Topology``, including parallel layers.
"""

from __future__ import annotations

import asyncio
from typing import Dict, Optional

from mas.topology import Topology, output_key

from .llm import generate


class _SafeDict(dict):
    def __missing__(self, key):
        return ""


def format_prompt(template: str, state: Dict[str, str]) -> str:
    return template.format_map(_SafeDict(state))


async def simulate(
    topology: Topology,
    question: str,
    prompts: Dict[str, str],
    model: str,
    pinned: Optional[Dict[str, str]] = None,
    temperature: float = 0.3,
) -> Dict[str, str]:
    """Runs the topology layer by layer, returning {agent_key: output_text}.

    ``pinned`` lets outputs collected in an earlier, unrelated call be
    reused verbatim instead of being resampled -- used both for upstream
    agents (true predecessors) and for sibling agents in the same
    parallel layer that don't actually depend on the one being changed.
    """
    pinned = pinned or {}
    state: Dict[str, str] = {"question": question}
    results: Dict[str, str] = {}

    async def _resolve(key: str) -> str:
        if key in pinned:
            return pinned[key]
        rendered = format_prompt(prompts[key], state)
        return await generate(rendered, model, temperature=temperature)

    for group in topology.parallel_groups:
        outputs = await asyncio.gather(*[_resolve(key) for key in group])
        for key, out in zip(group, outputs):
            state[output_key(key)] = out
            results[key] = out
    return results
