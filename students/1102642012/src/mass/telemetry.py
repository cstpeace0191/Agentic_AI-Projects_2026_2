"""Cheap observability: per-stage wall time + counters (calls, tokens, cache)."""
import time
from contextlib import contextmanager


class Telemetry:
    def __init__(self):
        self.stage_seconds: dict[str, float] = {}
        self.stage_calls: dict[str, int] = {}
        self.tokens_in = 0
        self.tokens_out = 0
        self.t0 = time.time()

    @contextmanager
    def stage(self, name: str, runtime):
        t, c = time.time(), runtime.calls
        try:
            yield
        finally:
            self.stage_seconds[name] = round(time.time() - t, 1)
            self.stage_calls[name] = runtime.calls - c

    def snapshot(self, runtime, cache_stats: dict) -> dict:
        return {"seconds_total": round(time.time() - self.t0, 1), "stage_seconds": self.stage_seconds,
                "stage_calls": self.stage_calls, "calls": runtime.calls,
                "tokens_in": runtime.tokens_in, "tokens_out": runtime.tokens_out, "cache": cache_stats}
