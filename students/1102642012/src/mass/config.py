"""Search space + global hyper-parameters (paper values noted)."""
from __future__ import annotations

import os
from dataclasses import dataclass

PROVIDER = os.getenv("PROVIDER", "gemini").lower()            # "gemini" | "opencode" (OpenCode Go, OpenAI-compatible)
OPENCODE_BASE_URL = os.getenv("OPENCODE_BASE_URL", "https://opencode.ai/zen/go/v1")
DEFAULT_MODEL = os.getenv("OPENCODE_MODEL", "deepseek-v4.1-flash") if PROVIDER == "opencode" else os.getenv("MODEL", "gemini-3.5-flash")


def live_key() -> str | None:
    """API key of the configured live provider (None if missing)."""
    if PROVIDER == "opencode":
        return os.getenv("OPENCODE_API_KEY") or os.getenv("DEEP_SEEK_KEY")
    return os.getenv("GOOGLE_API_KEY") or os.getenv("API_KEY")
MAX_AGENTS = 10          # budget B (paper: max 10 agents)
SOFTMAX_T = 0.05         # paper: t = 0.05
KEEP_FLOOR = 0.35        # demo-scale deviation: floor on keep-probability (see optimization/influence.py)
LLM_CONCURRENCY = 6

# search dimension -> (options, inactive value). Order of application is fixed, as in the paper.
DIMS: dict[str, tuple[list[int], int]] = {
    "summarize": ([0, 1], 0),
    "tools": ([0, 1], 0),
    "reflect": ([0, 1, 2], 0),
    "debate": ([0, 1, 2], 0),
    "aggregate": ([1, 3], 1),
}
# which agent role's prompt a block owns (None = deterministic block with no prompt)
BLOCK_ROLE = {"summarize": "summarizer", "tools": None, "reflect": "critic", "debate": "debator", "aggregate": "aggregator"}


@dataclass(frozen=True)
class Config:
    """One point of the topology search space."""
    summarize: int = 0   # N_s  summarizer in front
    tools: int = 0       # N_T  deterministic tool agent (paper's Execute/Tool-use block)
    reflect: int = 0     # N_r  critic->refiner rounds
    debate: int = 0      # N_d  debate rounds
    aggregate: int = 1   # N_a  parallel predictors merged by an aggregator

    @property
    def width(self) -> int:
        return 3 if (self.debate > 0 or self.aggregate > 1) else 1

    @property
    def n_agents(self) -> int:
        w = self.width
        return self.summarize + self.tools + w + self.reflect * 2 * w + self.debate * w + (1 if w > 1 else 0)

    @property
    def id(self) -> str:  # canonical: debate implies width 3, so aggregate=1/3 collapse
        return f"s{self.summarize}t{self.tools}r{self.reflect}d{self.debate}w{self.width}"

    @property
    def label(self) -> str:
        p = []
        if self.summarize: p.append("Summarize")
        if self.tools: p.append("Tools")
        p.append(f"Predict×{self.width}" if self.width > 1 else "Predict")
        if self.reflect: p.append(f"Reflect×{self.reflect}")
        if self.debate: p.append(f"Debate×{self.debate}")
        if self.width > 1: p.append("Aggregate")
        return " → ".join(p)

    @property
    def roles_used(self) -> list[str]:
        r = ["predictor"]
        if self.summarize: r.append("summarizer")
        if self.reflect: r += ["critic", "refiner"]
        if self.debate: r.append("debator")
        if self.width > 1: r.append("aggregator")
        return r
