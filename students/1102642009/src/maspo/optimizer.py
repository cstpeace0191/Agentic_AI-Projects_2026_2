"""Trace-Guided Generation: the Optimizer Model M_opt (Sec. 3.1, Eq. 4).

Adapted from the paper's Appendix A "Math" meta-optimizer prompt.
Candidates are grounded in real execution traces, with mined
Misalignment Cases (Sec. 3.2) preferentially injected as hard negatives
so the optimizer is pushed to repair specific local-global breakdowns
rather than mutate blindly.
"""

from __future__ import annotations

import re
from typing import List, Sequence

from mas.topology import Topology

from .llm import generate
from .reward import MisalignmentCase

_META_OPTIMIZER_TEMPLATE = """\
You are optimizing a prompt for a specific agent in a multi-agent
mathematical reasoning system.
CRITICAL: The agent's core role and responsibilities MUST be preserved
in the optimized prompt.

Agent Type: {agent_type}

Sample Execution Traces (Question + Context + Agent Output):
```
{samples}
```

Requirements:
```
{requirements}
```

Reference prompt:
```
{prompt}
```

Provide your analysis, optimization points, and the complete optimized
prompt using the following XML format:
<analyse>Analyse what drawbacks exist in the results produced by the
reference prompt and how to improve them.</analyse>
<modification>One sentence summary of the key improvement</modification>
<prompt>Provide the complete optimized prompt</prompt>"""

_TAG_RE = re.compile(r"<prompt>(.*?)</prompt>", re.DOTALL | re.IGNORECASE)


def _render_samples(traces: Sequence[dict], limit: int = 3) -> str:
    lines = []
    for i, t in enumerate(traces[:limit], start=1):
        lines.append(
            f"Example {i}\n"
            f"Question: {t['question']}\n"
            f"Context (incoming): {t.get('context', '')}\n"
            f"Agent Output: {t['output']}\n"
        )
    return "\n".join(lines) if lines else "(no traces available)"


def _render_misalignment(cases: Sequence[MisalignmentCase], limit: int) -> str:
    lines = []
    for i, c in enumerate(cases[:limit], start=1):
        lines.append(
            f"Misalignment Case {i} (locally fine, but hurt the system "
            f"downstream)\n"
            f"Question: {c.question}\n"
            f"This agent's output: {c.candidate_output}\n"
        )
    return "\n".join(lines)


def _extract_prompt(response: str, fallback: str) -> str:
    match = _TAG_RE.search(response)
    if match:
        return match.group(1).strip()
    return fallback


async def propose_candidates(
    topology: Topology,
    agent_key: str,
    parent_prompt: str,
    traces: Sequence[dict],
    misaligned: Sequence[MisalignmentCase],
    model: str,
    k_sub: int = 2,
    k_mis: int = 2,
) -> List[str]:
    """Generates up to k_sub validated candidate prompts for agent_key."""
    placeholders = topology.required_placeholders(agent_key)
    requirements = (
        "The prompt MUST keep exactly these template placeholders, "
        f"verbatim, so the pipeline keeps working: {', '.join(placeholders)}. "
        "Do not rename, remove, or reformat them. Keep the prompt focused "
        "on grade-school/competition math reasoning. Keep it under 250 "
        "words."
    )

    mis_text = _render_misalignment(misaligned, limit=k_mis)
    samples_text = _render_samples(traces)
    if mis_text:
        samples_text = f"{samples_text}\n\n{mis_text}"

    candidates: List[str] = []
    for _ in range(k_sub):
        prompt = _META_OPTIMIZER_TEMPLATE.format(
            agent_type=agent_key,
            samples=samples_text,
            requirements=requirements,
            prompt=parent_prompt,
        )
        response = await generate(prompt, model, temperature=0.7)
        candidate = _extract_prompt(response, fallback=parent_prompt)
        if all(ph in candidate for ph in placeholders) and candidate != parent_prompt:
            candidates.append(candidate)
    return candidates
