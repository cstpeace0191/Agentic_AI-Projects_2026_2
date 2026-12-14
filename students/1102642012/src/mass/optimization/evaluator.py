"""E(W): run workflow on each validation item, judge it, average. Uses the persistent eval cache."""
from __future__ import annotations

import asyncio

from ..blocks import build_workflow
from ..config import Config
from ..llm import Runtime
from ..memory import EvalCache
from ..verification import Judge


class Evaluator:
    def __init__(self, rt: Runtime, judge: Judge, cache: EvalCache, val: list[dict]):
        self.rt, self.judge, self.cache, self.val = rt, judge, cache, val
        self.outputs: dict[tuple[str, str], str] = {}     # (cfg.id, item id) -> last brief (lets lite mode reuse runs)

    async def run_one(self, cfg: Config, prompts: dict, feedback: str, on_event=None):
        root, key, graph = build_workflow(cfg, prompts, self.rt.model, self.rt.gen_config())
        st = await self.rt.run(root, {"feedback": feedback}, on_event)
        return st.get(key, ""), graph

    async def score_item(self, cfg: Config, prompts: dict, item: dict) -> float:
        k = EvalCache.key(self.rt.model_name, cfg.id, prompts, cfg.roles_used, item["id"])
        hit = self.cache.get(k)
        if hit is not None:
            return hit
        out, _ = await self.run_one(cfg, prompts, item["feedback"])
        self.outputs[(cfg.id, item["id"])] = out
        s = await self.judge.score(item, out)
        self.cache.put(k, s)
        return s

    async def E(self, cfg: Config, prompts: dict, items: list[dict] | None = None) -> float:
        items = items or self.val
        scores = await asyncio.gather(*[self.score_item(cfg, prompts, it) for it in items])
        return round(sum(scores) / len(scores), 4)
