"""Configuration: environment variables + a tiny .env loader (no extra dependency)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: str | Path | None = None) -> None:
    p = Path(path) if path else ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.split(" #")[0].strip()  # allow trailing comments
        os.environ.setdefault(k.strip(), v.strip('"').strip("'"))


load_dotenv()


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_path(name: str, default: str) -> Path:
    """A path from the environment; relative paths are resolved against the project root."""
    p = Path(env(name, default) or default)
    return p if p.is_absolute() else ROOT / p


def _int(name: str, default: int, minimum: int = 0) -> int:
    try:
        v = int(env(name, str(default)) or default)
    except ValueError:
        v = default
    return v if v >= minimum else default


@dataclass
class Settings:
    llm: str = "mock"  # "adk" (Google ADK + real model) | "mock" (offline, plumbing only)
    model: str = "gemini-3.5-flash-lite"  # Gemini id, or a LiteLLM id with "/" (openai/..., ollama_chat/...)
    models: list[str] = field(default_factory=list)
    max_llm_calls: int = 3  # ADK RunConfig.max_llm_calls per user turn
    retrieval_k: int = 3  # LightMem-style fixed retrieval budget K
    mtm_capacity: int = 50  # capacity bound B on stored memory items per user
    temperature: float = 0.1
    max_output_tokens: int = 512
    today: str = "2026-03-02"  # simulated "today" (a Monday) so dates are reproducible

    @classmethod
    def from_env(cls) -> Settings:
        has_key = bool(env("GOOGLE_API_KEY") or env("GOOGLE_GENAI_USE_VERTEXAI"))
        model = env("LP_MODEL", "gemini-3.5-flash-lite")
        models = [model] + [m.strip() for m in env("LP_MODELS").split(",") if m.strip() and m.strip() != model]
        return cls(
            llm=env("LP_LLM", "adk" if has_key else "mock"),
            model=model,
            models=models,
            max_llm_calls=_int("LP_MAX_LLM_CALLS", 3, 1),
            retrieval_k=_int("LP_RETRIEVAL_K", 3, 1),
            mtm_capacity=_int("LP_MEMORY_CAPACITY", 50, 5),
            today=env("LP_TODAY", "2026-03-02"),
        )
