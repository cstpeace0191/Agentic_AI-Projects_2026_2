"""Prompt optimizer O_D (MIPRO-lite): an ADK proposer agent writes a candidate instruction; keep the better one on D."""
from __future__ import annotations

import asyncio

from ..config import Config
from ..llm import Runtime
from ..prompts import TASK
from .evaluator import Evaluator


class PromptOptimizer:
    def __init__(self, rt: Runtime, ev: Evaluator, emit):
        self.rt, self.ev, self.emit = rt, ev, emit

    async def propose(self, role: str, current: str, extra: str = "") -> str:
        val = self.ev.val
        summary = "; ".join(f"{it['id']} ({len(it['themes'])} gold issues)" for it in val)
        text = ("ROLE: proposer\nYou are a prompt engineer optimizing one agent in a multi-agent system. Task: "
                f"{TASK} The agent's role is '{role}'. Write an improved instruction for it: more precise, evidence-based, "
                "avoids hallucination and merges duplicates. Output ONLY the new instruction text.\n\n### Input\n"
                f"DATA SUMMARY: {summary}\nEXAMPLE FEEDBACK:\n{val[0]['feedback']}\n{extra}\n"
                f"CURRENT INSTRUCTION:\n{current}\n###")
        out = (await self.rt.ask("proposer", text, temperature=1.0)).strip()
        return out if len(out) > 20 else current

    async def optimize_role(self, role: str, cfg: Config, prompts: dict, stage: str, extra: str = ""):
        """Return (best_prompt, E_default, E_best). Ties keep the default prompt."""
        cand = await self.propose(role, prompts[role], extra)
        trials = [("default", prompts[role]), ("proposed", cand)]
        scores = await asyncio.gather(*[self.ev.E(cfg, {**prompts, role: p}) for _, p in trials])
        res = [{"name": n, "prompt": p, "score": s} for (n, p), s in zip(trials, scores)]
        best = max(res, key=lambda r: (r["score"], r["name"] == "default"))
        await self.emit({"type": "prompt", "stage": stage, "role": role, "candidates": res, "chosen": best["name"]})
        return best["prompt"], res[0]["score"], best["score"]
