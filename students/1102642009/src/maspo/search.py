"""MASPO-lite: Evolutionary Beam Search with Adaptive Dynamics (Algorithm 1).

Scaled down from the paper for a small demo:
  - Small beam size / round counts by default, all configurable.
  - The Optimizer and Evaluator models are the same Gemini model used by
    the MAS itself, selected via MAS_MODEL / --model.

Still implements the paper's structure faithfully -- and now over any
``Topology`` (sequential chain or fan-out/fan-in hierarchical graph):
topological coordinate ascent over agents (Sec. 3.1), trace-guided +
misalignment-guided candidate generation (Eq. 4), the multi-granularity
joint reward (Eq. 5) with misalignment mining (Eq. 6), cumulative beam
scoring (Eq. 7), and epoch-boundary Beam Refresh via centered win-rate
(Eq. 8).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from mas.topology import Topology

from .optimizer import propose_candidates
from .reward import MisalignmentCase, evaluate_candidate
from .sim import simulate


@dataclass
class SearchConfig:
    beam_size: int = 2
    k_sub: int = 2
    k_mis: int = 2
    rounds: int = 1
    epochs: int = 1
    batch_size: int = 3
    alpha: float = 0.4
    beta: float = 0.4
    theta: float = 0.2
    seed: int = 0


Logger = Callable[[str], None]


def _topk(candidates: List[Tuple[str, float]], k: int) -> List[Tuple[str, float]]:
    unique: Dict[str, float] = {}
    for prompt, score in candidates:
        if prompt not in unique or score > unique[prompt]:
            unique[prompt] = score
    ranked = sorted(unique.items(), key=lambda kv: kv[1], reverse=True)
    return ranked[:k]


async def _baseline(
    topology: Topology,
    question: str,
    prompts: Dict[str, str],
    model: str,
    cache: Dict[str, Dict[str, str]],
) -> Dict[str, str]:
    if question not in cache:
        cache[question] = await simulate(topology, question, prompts, model)
    return cache[question]


async def optimize(
    topology: Topology,
    questions: List[str],
    model: str,
    initial_prompts: Dict[str, str],
    config: Optional[SearchConfig] = None,
    log: Logger = print,
) -> Dict[str, str]:
    cfg = config or SearchConfig()
    rng = random.Random(cfg.seed)

    global_best: Dict[str, str] = dict(initial_prompts)
    beams: Dict[str, List[Tuple[str, float]]] = {
        key: [(initial_prompts[key], 0.0)] for key in topology.agent_order
    }
    mis_buffer: Dict[str, List[MisalignmentCase]] = {
        key: [] for key in topology.agent_order
    }

    def sample_batch() -> List[str]:
        size = min(cfg.batch_size, len(questions))
        return rng.sample(questions, size)

    for epoch in range(cfg.epochs):
        for agent_key in topology.agent_order:
            # --- Phase 1: Beam Refresh (handles non-stationarity) ---
            if epoch > 0 and beams[agent_key]:
                val_batch = sample_batch()
                baseline_cache: Dict[str, Dict[str, str]] = {}
                refreshed: List[Tuple[str, float]] = []
                for prompt, _old_score in beams[agent_key]:
                    result = await evaluate_candidate(
                        topology, agent_key, prompt, global_best, val_batch, model,
                        cfg.alpha, cfg.beta, cfg.theta, baseline_cache,
                    )
                    refreshed.append((prompt, result.score - 0.5))
                refreshed.sort(key=lambda kv: kv[1], reverse=True)
                beams[agent_key] = refreshed
                if refreshed[0][1] > 0:
                    global_best[agent_key] = refreshed[0][0]
                    log(
                        f"[epoch {epoch}] {agent_key}: beam-refresh promoted a "
                        f"new global-best prompt (win-rate {refreshed[0][1] + 0.5:.2f})"
                    )

            # --- Phase 2: Misalignment-Guided Evolutionary Search ---
            for round_i in range(cfg.rounds):
                batch = sample_batch()
                baseline_cache = {}

                trace_pool = []
                for q in batch:
                    base = await _baseline(topology, q, global_best, model, baseline_cache)
                    predecessors = topology.predecessors[agent_key]
                    context = "\n".join(f"{p}: {base[p]}" for p in predecessors)
                    trace_pool.append(
                        {"question": q, "context": context, "output": base[agent_key]}
                    )

                new_candidates: List[Tuple[str, float]] = []
                for parent_prompt, parent_score in beams[agent_key]:
                    candidates = await propose_candidates(
                        topology,
                        agent_key,
                        parent_prompt,
                        trace_pool,
                        mis_buffer[agent_key][-cfg.k_mis :],
                        model,
                        k_sub=cfg.k_sub,
                        k_mis=cfg.k_mis,
                    )
                    for candidate in candidates:
                        result = await evaluate_candidate(
                            topology, agent_key, candidate, global_best, batch, model,
                            cfg.alpha, cfg.beta, cfg.theta, baseline_cache,
                        )
                        mis_buffer[agent_key].extend(result.misaligned)
                        new_candidates.append((candidate, parent_score + result.score))

                beams[agent_key] = _topk(beams[agent_key] + new_candidates, cfg.beam_size)
                best_prompt, best_score = beams[agent_key][0]
                current_best_score = next(
                    (s for p, s in beams[agent_key] if p == global_best[agent_key]),
                    float("-inf"),
                )
                if best_score > current_best_score:
                    global_best[agent_key] = best_prompt
                log(
                    f"[epoch {epoch} round {round_i}] {agent_key}: "
                    f"beam size {len(beams[agent_key])}, best cumulative "
                    f"score {best_score:.2f}, misaligned cases mined so far "
                    f"{len(mis_buffer[agent_key])}"
                )

    return global_best
