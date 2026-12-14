"""Run-time configuration, read from environment variables.

No API key is stored here: google-genai reads GOOGLE_API_KEY (or GEMINI_API_KEY)
from the environment. Prices default to 0 so that cost is reported in tokens and
image calls; fill the PRICE_* variables from the current Gemini pricing page to
also get a dollar estimate.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _f(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


def _i(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


@dataclass
class Config:
    # Models. Defaults follow the course notes (gemini-3.5-flash-lite) and the
    # Gemini API image model names; override with environment variables.
    text_model: str = field(default_factory=lambda: os.environ.get("T2I_TEXT_MODEL", "gemini-3.5-flash-lite"))
    judge_model: str = field(default_factory=lambda: os.environ.get("T2I_JUDGE_MODEL", "gemini-3.5-flash-lite"))
    image_model: str = field(default_factory=lambda: os.environ.get("T2I_IMAGE_MODEL", "gemini-3.1-flash-image"))

    # Refinement loop (paper: regenerate while the evaluator score is below a threshold).
    score_threshold: float = field(default_factory=lambda: _f("T2I_SCORE_THRESHOLD", 8.0))  # 0-10 scale
    max_rounds: int = field(default_factory=lambda: _i("T2I_MAX_ROUNDS", 3))

    # Cost-aware stop rule (extension C6, from week 4 "complexity-aware acceptance").
    noise_delta: float = field(default_factory=lambda: _f("T2I_NOISE_DELTA", 0.3))
    beta0: float = field(default_factory=lambda: _f("T2I_BETA0", 0.5))
    beta1: float = field(default_factory=lambda: _f("T2I_BETA1", 0.5))

    # Optional prices (USD) for a dollar estimate; 0 = report tokens/calls only.
    price_text_in_per_mtok: float = field(default_factory=lambda: _f("PRICE_TEXT_IN_PER_MTOK", 0.0))
    price_text_out_per_mtok: float = field(default_factory=lambda: _f("PRICE_TEXT_OUT_PER_MTOK", 0.0))
    price_per_image: float = field(default_factory=lambda: _f("PRICE_PER_IMAGE", 0.0))

    seed: int = field(default_factory=lambda: _i("T2I_SEED", 1234))
