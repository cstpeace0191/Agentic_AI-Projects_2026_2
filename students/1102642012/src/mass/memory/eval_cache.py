"""Persistent evaluation cache: E(workflow, prompts, item) is expensive (many LLM calls) and re-evaluating the same
(config, prompts, item) is common across stages/runs. Key = hash(model, config, prompts of roles actually used, item)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


class EvalCache:
    def __init__(self, path: Path | None = None, enabled: bool = True):
        self.path, self.enabled = path, enabled
        self.data: dict[str, float] = {}
        self.hits = self.misses = 0
        if enabled and path and path.exists():
            try:
                self.data = json.loads(path.read_text())
            except Exception:
                self.data = {}

    @staticmethod
    def key(model: str, cfg_id: str, prompts: dict, roles: list[str], item_id: str) -> str:
        payload = json.dumps([model, cfg_id, {r: prompts[r] for r in sorted(roles)}, item_id], sort_keys=True)
        return hashlib.sha1(payload.encode()).hexdigest()

    def get(self, k: str):
        if self.enabled and k in self.data:
            self.hits += 1
            return self.data[k]
        self.misses += 1
        return None

    def put(self, k: str, score: float):
        if self.enabled:
            self.data[k] = score

    def flush(self):
        if self.enabled and self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data))

    def stats(self) -> dict:
        return {"enabled": self.enabled, "hits": self.hits, "misses": self.misses, "entries": len(self.data)}
