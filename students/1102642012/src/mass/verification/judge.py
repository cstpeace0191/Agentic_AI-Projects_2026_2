"""E(.) metric: LLM judge against gold themes (validation / test). Output is schema-validated; bad JSON is retried once."""
from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field, ValidationError

from ..llm import Runtime


class JudgeResult(BaseModel):
    covered: list[int]
    prioritized: float = Field(ge=0, le=1)
    specific: float = Field(ge=0, le=1)


class Judge:
    def __init__(self, rt: Runtime):
        self.rt = rt

    def _prompt(self, item: dict, brief: str) -> str:
        themes = "\n".join(f"THEME {i + 1}: {t}" for i, t in enumerate(item["themes"]))
        return ("ROLE: judge\nYou are a STRICT grader of a product improvement brief. Only mark a theme 1 if the brief names it "
                "explicitly AND proposes a concrete fix. For each gold THEME output 1 if satisfied else 0. Also grade "
                "'prioritized' (0-1: sensible impact ranking, praise not treated as a problem) and 'specific' (0-1: concrete "
                'actionable recommendations, no fluff). Reply with JSON only: {"covered":[0/1,...],"prioritized":0.0,"specific":0.0}'
                f"\n\n### Input\n{themes}\n\nBRIEF:\n{brief}")

    async def score(self, item: dict, brief: str) -> float:
        for _ in range(2):
            raw = await self.rt.ask("judge", self._prompt(item, brief))
            m = re.search(r"\{.*\}", raw, re.S)
            try:
                r = JudgeResult(**json.loads(m.group(0)))
                cov = sum(1 for x in r.covered[: len(item["themes"])] if x) / max(1, len(item["themes"]))
                return round(0.6 * cov + 0.2 * r.prioritized + 0.2 * r.specific, 4)
            except (ValueError, ValidationError, AttributeError):
                continue
        return 0.0
