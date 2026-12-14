"""Multi-Granularity Joint Reward and Misalignment Mining (Eqs. 5-6).

Generalized over any ``Topology``: Lookahead Potential averages over
however many immediate successors ``N_out(v_i)`` an agent actually has
(one in both topologies shipped here, but the formula doesn't assume
that), and the set of agents to re-simulate for a candidate is exactly
``{agent_key} union downstream_of(agent_key)`` -- everything else
(including sibling specialists in the same parallel layer) is pinned to
its baseline trace.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from mas.topology import Topology

from . import judge
from .sim import simulate


@dataclass
class MisalignmentCase:
    question: str
    agent_key: str
    parent_output: str
    candidate_output: str


@dataclass
class RewardResult:
    score: float  # R(p', pparent; B), averaged over the batch
    misaligned: List[MisalignmentCase] = field(default_factory=list)
    samples: int = 0


async def evaluate_candidate(
    topology: Topology,
    agent_key: str,
    candidate_prompt: str,
    prompts: Dict[str, str],
    batch: List[str],
    model: str,
    alpha: float,
    beta: float,
    theta: float,
    baseline_cache: Optional[Dict[str, Dict[str, str]]] = None,
) -> RewardResult:
    """Computes R(candidate, current-prompt-at-agent_key; batch) (Eq. 5).

    ``baseline_cache`` maps question -> full baseline run with the
    *current* (parent) prompts, so repeated candidates in the same round
    don't re-run the unchanged baseline for every candidate.
    """
    successors = topology.successors(agent_key)
    downstream = topology.downstream_of(agent_key)
    final_agent = topology.final_agent

    candidate_prompts = dict(prompts)
    candidate_prompts[agent_key] = candidate_prompt

    total = 0.0
    misaligned: List[MisalignmentCase] = []

    for question in batch:
        if baseline_cache is not None and question in baseline_cache:
            baseline = baseline_cache[question]
        else:
            baseline = await simulate(topology, question, prompts, model)
            if baseline_cache is not None:
                baseline_cache[question] = baseline

        pinned = {
            key: baseline[key]
            for key in topology.agent_order
            if key != agent_key and key not in downstream
        }
        candidate_run = await simulate(
            topology, question, candidate_prompts, model, pinned=pinned
        )

        local = await judge.compare_local_or_lookahead(
            question, candidate_run[agent_key], baseline[agent_key], model
        )
        if successors:
            scores = [
                await judge.compare_local_or_lookahead(
                    question, candidate_run[succ], baseline[succ], model
                )
                for succ in successors
            ]
            lookahead = sum(scores) / len(scores)
        else:
            # No downstream peer (e.g. the final agent): Lookahead
            # collapses into Local Validity, as in the paper's treatment
            # of terminal agents.
            lookahead = local

        glob = await judge.compare_global(
            question, candidate_run[final_agent], baseline[final_agent], model
        )

        total += alpha * local + beta * lookahead + theta * glob

        if local == 1 and (lookahead < 1 or glob == 0):
            misaligned.append(
                MisalignmentCase(
                    question=question,
                    agent_key=agent_key,
                    parent_output=baseline[agent_key],
                    candidate_output=candidate_run[agent_key],
                )
            )

    n = max(len(batch), 1)
    return RewardResult(score=total / n, misaligned=misaligned, samples=len(batch))
