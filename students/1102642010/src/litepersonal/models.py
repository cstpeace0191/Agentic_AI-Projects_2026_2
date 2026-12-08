"""Model backends for the ADK agent.

"gemini-..."            Gemini through ADK's built-in Google model (needs GOOGLE_API_KEY)
"openai/gpt-4o-mini"    any LiteLLM id ("/" in the name) through ADK's LiteLlm wrapper
"ollama_chat/qwen3:4b"  local model through Ollama (LP_GPU=0 forces CPU, LP_NUM_CTX sets the context window)
LP_LLM=mock             offline rule-based stand-in (litepersonal/mock_llm.py), plumbing tests only
"""

from __future__ import annotations

import re
import threading
import time

from .config import env


class RateLimiter:
    """Process-wide requests-per-minute limiter (Gemini free tier allows about 15 RPM)."""

    def __init__(self, rpm: float) -> None:
        self.interval = 60.0 / rpm if rpm > 0 else 0.0
        self.lock, self.next = threading.Lock(), 0.0

    def wait(self) -> None:
        if not self.interval:
            return
        with self.lock:
            now = time.monotonic()
            delay = max(0.0, self.next - now)
            self.next = max(now, self.next) + self.interval
        if delay:
            time.sleep(delay)


LIMITER = RateLimiter(float(env("LP_RPM", "12") or 0))


def resolve_model(name: str, llm: str = "adk"):
    """Return what ADK's Agent(model=...) expects for this backend."""
    if llm == "mock":
        from .mock_llm import MockLlm

        return MockLlm()
    if "/" in name:
        try:
            from google.adk.models.lite_llm import LiteLlm
        except ImportError as e:  # pragma: no cover - depends on optional extras
            raise RuntimeError('Non-Gemini models need ADK extensions: pip install "google-adk[extensions]"') from e
        extra: dict = {}
        if name.startswith("ollama"):
            extra["num_ctx"] = int(env("LP_NUM_CTX", "8192") or 8192)
            if env("LP_GPU", "1").strip().lower() in ("0", "false", "no"):
                extra["num_gpu"] = 0
        return LiteLlm(model=name, **extra)
    return name


class FatalModelError(RuntimeError):
    """An error that retrying cannot fix (auth, missing model, no credits, daily quota)."""


def classify_error(e: BaseException) -> tuple[str, float]:
    """-> ("fatal" | "retry" | "other", wait_seconds). Raises nothing."""
    msg = f"{type(e).__name__}: {e}"
    low = msg.lower()
    if "litellm support requires" in low:
        return 'fatal:Non-Gemini models need ADK extensions: pip install "google-adk[extensions]"', 0
    if "api key" in low or "permission_denied" in low or "authentication" in low:
        return "fatal:Authentication failed - check GOOGLE_API_KEY / OPENAI_API_KEY in .env", 0
    if "not_found" in low or " 404" in low:
        return "fatal:Model not available for this key - set LP_MODEL in .env", 0
    if (
        "insufficient_quota" in low
        or "no credits remaining" in low
        or "prepayment" in low
        or "credits are depleted" in low
        or " 402" in low
    ):
        return "fatal:No API credits left on this account (billing) - top up or switch model", 0
    if "resource_exhausted" in low or "429" in low or "ratelimit" in low or "rate limit" in low:
        if "perday" in low or "per day" in low:
            return "fatal:Daily quota exhausted - wait for the reset or lower --cases", 0
        m = re.search(r"retry in ([\d.]+)s", msg)
        return "retry", (float(m.group(1)) + 2) if m else 30.0
    if "connection" in low or "timeout" in low or "unavailable" in low or "503" in low or "500" in low:
        return "retry", 10.0
    return "other", 0
