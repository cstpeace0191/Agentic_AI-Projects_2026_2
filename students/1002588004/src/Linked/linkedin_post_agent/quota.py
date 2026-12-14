"""Pace Gemini calls and share provider-requested cooldowns across roles."""
from asyncio import sleep
from functools import lru_cache
import math
import re
from threading import Lock
from time import monotonic


class MinuteQuota:
    def __init__(self):
        self.next_request = 0.0
        self.lock = Lock()

    async def acquire(self):
        while True:
            with self.lock:
                now = monotonic()
                wait = self.next_request - now
                if wait <= 0:
                    # Twelve starts per minute leaves margin below this project's 15 RPM.
                    self.next_request = now + 5
                    return
            # Another role may have extended the shared cooldown while we slept.
            await sleep(wait)

    def defer(self, seconds):
        with self.lock:
            self.next_request = max(self.next_request, monotonic() + seconds)


@lru_cache(maxsize=None)
def model_quota(model):
    return MinuteQuota()


class ModelFailure(RuntimeError):
    pass


def advised_delay(details):
    # SDK exceptions contain RetryInfo; ADK events can carry the same hint as text.
    delays = re.findall(
        r"(?:retry\s+in\s+|retryDelay['\"]\s*:\s*['\"])(\d+(?:\.\d+)?)s",
        str(details), re.IGNORECASE,
    )
    return max((math.ceil(float(delay)) for delay in delays), default=0)


class ServiceUnavailable(ModelFailure):
    def __init__(self, role, model, details):
        super().__init__(f"{role} ({model}): Gemini 서비스 일시 중단 (503 UNAVAILABLE)")
        self.advised_delay = advised_delay(details)


class RateLimited(ModelFailure):
    def __init__(self, role, model, details):
        super().__init__(f"{role} ({model}): Gemini 요청 한도 초과 (429)")
        # The SDK can raise a structured APIError or ADK can deliver its text as an event.
        message = str(details)
        self.hard_limit = bool(re.search(
            r"per[ _-]?day|daily (?:quota|limit)|limit:\s*0\b|quotaValue['\"]\s*:\s*['\"]0['\"]",
            message, re.IGNORECASE,
        ))
        self.advised_delay = advised_delay(message)
