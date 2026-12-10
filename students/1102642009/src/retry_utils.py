"""Shared rate-limit handling for the Gemini free tier.

The Gemini API free tier caps requests per minute (commonly 15 RPM for
small models). Both the ADK-driven MAS (``mas/pipeline.py``) and the
direct ``google-genai`` calls the optimizer makes (``maspo/llm.py``) can
burst well past that when running ``eval`` or ``optimize`` over several
questions, so every model call goes through the same flat throttle plus
backoff-retry here.
"""

from __future__ import annotations

import asyncio
import os
import random
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")

CALL_DELAY_SECONDS = float(os.environ.get("MAS_CALL_DELAY_SECONDS", "4.5"))


async def throttle() -> None:
    if CALL_DELAY_SECONDS > 0:
        await asyncio.sleep(CALL_DELAY_SECONDS)


def is_rate_limit_error(exc: BaseException) -> bool:
    msg = str(exc)
    return "RESOURCE_EXHAUSTED" in msg or "429" in msg


def is_transient_error(exc: BaseException) -> bool:
    """Rate limits plus Gemini's own transient server errors (503/500),
    which happen periodically under load and are unrelated to our quota
    but are just as safe to retry."""
    msg = str(exc)
    return (
        is_rate_limit_error(exc)
        or "UNAVAILABLE" in msg
        or "503" in msg
        or "500" in msg
        or "INTERNAL" in msg
    )


async def with_retry(
    fn: Callable[[], Awaitable[T]],
    max_retries: int = 6,
    base_delay: float = 10.0,
    max_delay: float = 60.0,
) -> T:
    attempt = 0
    while True:
        try:
            return await fn()
        except Exception as exc:  # noqa: BLE001 - only transient errors are retried
            attempt += 1
            if not is_transient_error(exc) or attempt > max_retries:
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1))) + random.uniform(0, 2)
            print(f"[retry] rate-limited, waiting {delay:.1f}s (attempt {attempt}/{max_retries})...")
            await asyncio.sleep(delay)
