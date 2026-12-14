"""Long-term memory of finished searches (JSON files). Enables warm-start: the next search begins from the prompts
learned before, so optimization compounds across runs instead of restarting from the hand-written defaults."""
from __future__ import annotations

import json
import time
from pathlib import Path


class RunMemory:
    def __init__(self, directory: Path):
        self.dir = directory
        self.file = directory / "runs.json"

    def _load(self) -> list[dict]:
        try:
            return json.loads(self.file.read_text())
        except Exception:
            return []

    def save(self, record: dict) -> None:
        runs = self._load()
        runs.append({"ts": int(time.time()), **record})
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(runs[-50:], ensure_ascii=False, indent=1))

    def history(self, limit: int = 10) -> list[dict]:
        return [{k: r.get(k) for k in ("ts", "mode", "model", "label", "val_score", "base_score", "test")}
                for r in self._load()[-limit:]][::-1]

    def latest_prompts(self, model: str) -> dict | None:
        for r in reversed(self._load()):
            if r.get("model") == model and r.get("prompts"):
                return r["prompts"]
        return None

    def clear(self) -> None:
        if self.file.exists():
            self.file.unlink()
