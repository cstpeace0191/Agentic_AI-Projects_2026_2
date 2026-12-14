"""LLM-as-judge pairwise comparisons (Sec. 3.2 of the MASPO paper).

Adapted from the paper's Appendix B "Math" evaluator prompts. Each
comparison returns 1 if the candidate ("A") is judged better than the
baseline ("B"), else 0 -- these are the per-sample indicator functions
I(o'_i >- o_i) etc. used inside Eq. (5).
"""

from __future__ import annotations

from .llm import generate

_LOCAL_LOOKAHEAD_TEMPLATE = """\
You are comparing two intermediate outputs from an agent in a multi-agent
mathematical reasoning system.
Your task is to decide which output is more likely to help the system
eventually produce the CORRECT FINAL ANSWER.

Prefer the output that:
- Contains mathematically accurate reasoning (no factual/logical errors)
- Clearly states intermediate results or assumptions
- Avoids misleading statements or ambiguous conclusions
- Provides enough detail for downstream agents to verify or build upon

Problem: {question}
Output A:
{output_a}
Output B:
{output_b}

Which output is more conducive to obtaining the correct final answer?
Respond ONLY with "A" or "B"."""

_GLOBAL_TEMPLATE = """\
You are comparing two FINAL answers to a math problem.
Your SOLE task is to determine which answer is more likely to be
mathematically correct.
Do NOT favor longer, more detailed, or better-formatted responses unless
they are also correct. If one answer is clearly correct and the other is
wrong, choose the correct one, even if its reasoning is minimal. If both
seem plausible, prefer the one with clearer, error-free reasoning.

Problem: {question}
Answer A:
{output_a}
Answer B:
{output_b}

Respond with only "A" or "B"."""


def _parse_verdict(text: str) -> int:
    """Returns 1 if 'A' (the candidate) won, else 0."""
    upper = (text or "").strip().upper()
    if upper.startswith("A"):
        return 1
    if upper.startswith("B"):
        return 0
    # Fallback: look for the first standalone A/B token.
    for token in upper.split():
        if token.strip(".,:;\"'()") in ("A", "B"):
            return 1 if token.startswith("A") else 0
    return 0


async def compare_local_or_lookahead(
    question: str, candidate_output: str, baseline_output: str, model: str
) -> int:
    prompt = _LOCAL_LOOKAHEAD_TEMPLATE.format(
        question=question, output_a=candidate_output, output_b=baseline_output
    )
    verdict = await generate(prompt, model, temperature=0.0)
    return _parse_verdict(verdict)


async def compare_global(
    question: str, candidate_output: str, baseline_output: str, model: str
) -> int:
    prompt = _GLOBAL_TEMPLATE.format(
        question=question, output_a=candidate_output, output_b=baseline_output
    )
    verdict = await generate(prompt, model, temperature=0.0)
    return _parse_verdict(verdict)
