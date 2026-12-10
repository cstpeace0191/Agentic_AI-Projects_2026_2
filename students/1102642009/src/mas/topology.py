"""Generic description of a MAS agent graph.

Generalizes the original strictly-sequential 4-agent chain to any DAG
built from "layers" that run concurrently (``parallel_groups``), so the
same execution engine (``mas/pipeline.py``) and optimizer
(``maspo/``) work for both the paper's Sequential MAS and its
Hierarchical MAS (Appendix D) -- a fan-out of independent specialists
into a fan-in aggregator.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Set


def output_key(agent: str) -> str:
    return f"{agent}_output"


@dataclass(frozen=True)
class AgentRole:
    icon: str
    title: str
    description: str


@dataclass(frozen=True)
class Topology:
    name: str
    agent_order: List[str]  # a valid topological order over the whole graph
    predecessors: Dict[str, List[str]]  # N_in(v_i)
    parallel_groups: List[List[str]]  # run concurrently; groups run in sequence
    final_agent: str
    default_prompts: Dict[str, str]
    roles: Dict[str, AgentRole]

    def successors(self, agent: str) -> List[str]:
        """N_out(v_i): agents whose predecessor set includes ``agent``."""
        return [k for k in self.agent_order if agent in self.predecessors.get(k, [])]

    def downstream_of(self, agent: str) -> Set[str]:
        """Transitive closure of ``successors`` -- everything that can change
        if ``agent``'s prompt (and therefore output) changes."""
        seen: Set[str] = set()
        frontier = [agent]
        while frontier:
            current = frontier.pop()
            for succ in self.successors(current):
                if succ not in seen:
                    seen.add(succ)
                    frontier.append(succ)
        return seen

    def required_placeholders(self, agent: str) -> List[str]:
        placeholders = ["{question}"]
        for pred in self.predecessors.get(agent, []):
            placeholders.append("{" + output_key(pred) + "}")
        return placeholders


DEFAULT_OPTIMIZED_PATH = Path(__file__).resolve().parent.parent / "optimized_prompts.json"


def load_prompts(topology: Topology, path: Path = DEFAULT_OPTIMIZED_PATH) -> Dict[str, str]:
    """Loads this topology's prompts, falling back to defaults per-agent.

    The file is keyed by topology name, e.g. ``{"sequential": {...},
    "hierarchical": {...}}``, so optimizing one topology never clobbers
    the other's saved prompts.
    """
    prompts = dict(topology.default_prompts)
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        topo_saved = saved.get(topology.name, {})
        prompts.update(topo_saved)
    return prompts


def save_prompts(topology: Topology, prompts: Dict[str, str], path: Path = DEFAULT_OPTIMIZED_PATH) -> None:
    data: Dict[str, Dict[str, str]] = {}
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    data[topology.name] = prompts
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def has_optimized_prompts(topology: Topology, path: Path = DEFAULT_OPTIMIZED_PATH) -> bool:
    if not path.exists():
        return False
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return bool(data.get(topology.name))
