"""MassSearch: the 3-stage MASS procedure (paper Algorithm 1) orchestrating the sub-packages."""
from __future__ import annotations

import asyncio
import random
from dataclasses import asdict
from pathlib import Path
from typing import Awaitable, Callable

from .blocks import build_workflow
from .config import BLOCK_ROLE, Config, DIMS, SOFTMAX_T
from .llm import Runtime
from .memory import EvalCache, RunMemory
from .optimization import Evaluator, PromptOptimizer, keep_probs, sample_configs
from .prompts import ROLE_DEFAULTS, TUNABLE
from .telemetry import Telemetry
from .verification import Judge, verify_brief
from .verification.verifier import format_checks

Emit = Callable[[dict], Awaitable[None]]
MIN_BLOCKS = {"summarize": Config(summarize=1), "tools": Config(tools=1), "reflect": Config(reflect=1),
              "debate": Config(debate=1), "aggregate": Config(aggregate=3)}


class MassSearch:
    def __init__(self, emit: Emit, val: list[dict], test: dict, mode: str = "mock", n_topologies: int = 4,
                 model_name: str | None = None, memory_dir: Path | None = None, use_cache: bool = True,
                 warm_start: bool = False, max_calls: int | None = None, seed: int = 7, lite: bool = False):
        self.emit, self.val, self.test, self.N = emit, val, test, n_topologies
        self.lite = lite
        if lite:
            self.val = val[:1]                      # 1 validation item keeps every evaluation at (LLM agents + 1 judge) requests
        self.rt = Runtime(mode, model_name, max_calls)
        self.judge = Judge(self.rt)
        cache_file = memory_dir / f"eval_cache_{self.rt.model_name}.json" if memory_dir else None
        self.cache = EvalCache(cache_file, enabled=use_cache and memory_dir is not None)
        self.ev = Evaluator(self.rt, self.judge, self.cache, self.val)
        self.opt = PromptOptimizer(self.rt, self.ev, emit)
        self.memory = RunMemory(memory_dir) if memory_dir else None
        self.tel, self.rng = Telemetry(), random.Random(seed)
        self.prompts = dict(ROLE_DEFAULTS)
        self.warm = False
        if warm_start and self.memory and (p := self.memory.latest_prompts(self.rt.model_name)):
            self.prompts.update(p)
            self.warm = True
        self.start_prompts = dict(self.prompts)
        self.scores: dict[str, float] = {}

    async def _calls(self):
        await self.emit({"type": "calls", "n": self.rt.calls})

    # ---------------- LITE mode: whole MASS flow in ~8-12 LLM requests (1 val item, no prompt tuning)
    # request cost of E(cfg) = LLM agents in cfg + 1 judge:  base 2, +tools 2, +summarize 3, combined/reflect <= 4  => <= 11
    async def lite_search(self):
        item, scores = self.val[0], {}

        async def E(c):
            scores[c.id] = scores.get(c.id) if c.id in scores else await self.ev.E(c, self.prompts)
            return scores[c.id]
        await self.emit({"type": "stage", "stage": 1, "title": "Block influence (lite: 2 cheap probes, no prompt tuning)"})
        e0 = await E(Config())
        self.scores.update(base=e0, a0=e0)
        await self.emit({"type": "score", "key": "base", "label": "Single agent (default prompt)", "score": e0})
        await self.emit({"type": "score", "key": "a0", "label": "Single agent", "score": e0})
        probes = {"tools": Config(tools=1), "summarize": Config(summarize=1)}
        res = dict(zip(probes, await asyncio.gather(*[E(c) for c in probes.values()])))
        infl = {d: round(res[d] / e0, 4) if d in res and e0 > 0 else 1.0 for d in DIMS}     # unprobed dims: neutral prior 1.0
        for d in DIMS:
            await self.emit({"type": "influence", "dim": d, "score": res.get(d, e0), "influence": infl[d], "a0": e0})
        self.infl = infl
        await self.emit({"type": "probs", "probs": keep_probs(infl), "influence": infl, "t": SOFTMAX_T})
        await self._calls()

        await self.emit({"type": "stage", "stage": 2, "title": "Workflow topology optimization (lite: 1 combined topology)"})
        good = {k: 1 for k in probes if infl[k] >= 1.0 and res[k] > 0}
        combo = Config(**good) if len(good) > 1 else Config(reflect=1)        # combine helpful blocks, else try one reflect round
        cfgs = [Config(), *probes.values(), combo]
        out = []
        for c in dict((c.id, c) for c in cfgs).values():
            s = await E(c)
            _, _, graph = build_workflow(c, self.prompts, self.rt.model, self.rt.gen_config())
            r = {"id": c.id, "label": c.label, "config": asdict(c), "n_agents": c.n_agents, "score": s, "graph": graph}
            await self.emit({"type": "candidate", **r})
            out.append(r)
        best = max(out, key=lambda r: (r["score"], -r["n_agents"]))
        self.best_cfg, self.best_score = Config(**best["config"]), best["score"]
        await self.emit({"type": "selected", "id": best["id"], "label": best["label"], "score": best["score"], "graph": best["graph"]})
        await self.emit({"type": "stage", "stage": 3, "title": "Workflow prompt optimization (skipped in lite mode)"})
        self.scores["final"] = best["score"]
        await self.emit({"type": "score", "key": "final", "label": "MASS workflow", "score": best["score"]})
        await self._calls()
        return item

    async def run_lite(self):
        await self.emit({"type": "start", "model": self.rt.model_name, "mode": self.rt.mode, "val": [v["id"] for v in self.val],
                         "topologies": 4, "warm_start": False, "cache": self.cache.stats(), "lite": True})
        with self.tel.stage("lite", self.rt):
            item = await self.lite_search()
        await self.emit({"type": "stage", "stage": 4, "title": "Result (reused from the evaluation runs, 0 extra requests)"})
        out = self.ev.outputs.get((self.best_cfg.id, item["id"]), "")
        base_out = self.ev.outputs.get((Config().id, item["id"]), "")
        graph = build_workflow(self.best_cfg, self.prompts, self.rt.model, self.rt.gen_config())[2]
        verification = {"format": format_checks(out), "grounded_ratio": None, "unsupported": [],
                        "passed": all(v for k, v in format_checks(out).items() if k != "numbered_items")}
        await self.emit({"type": "final", "answer": out, "baseline": base_out, "graph": graph, "label": self.best_cfg.label,
                         "config": asdict(self.best_cfg), "test": {"mass": self.best_score, "baseline": self.scores["base"]},
                         "calls": self.rt.calls, "prompts": {k: self.prompts[k] for k in TUNABLE}, "verification": verification,
                         "telemetry": self.tel.snapshot(self.rt, self.cache.stats()), "history": [], "lite": True,
                         "input_feedback": item["feedback"]})

    # ---------------- Stage 1: block-level prompt optimization + incremental influence
    async def stage1(self):
        await self.emit({"type": "stage", "stage": 1, "title": "Block-level prompt optimization (1PO)"})
        p0, e_def, e0 = await self.opt.optimize_role("predictor", Config(), self.prompts, "1po")
        self.prompts["predictor"] = p0
        self.scores.update(base=e_def, a0=e0)
        await self.emit({"type": "score", "key": "base", "label": "Single agent (default prompt)", "score": e_def})
        await self.emit({"type": "score", "key": "a0", "label": "Single agent + 1PO", "score": e0})
        base = dict(self.prompts)          # every block is tuned conditioned on a0*, in parallel

        async def block(dim):
            role = BLOCK_ROLE[dim]
            if role is None:               # deterministic block: nothing to tune, just measure
                return dim, role, None, await self.ev.E(MIN_BLOCKS[dim], base)
            p, _, e = await self.opt.optimize_role(role, MIN_BLOCKS[dim], base, "1po")
            return dim, role, p, e
        infl = {}
        for dim, role, p, e in await asyncio.gather(*[block(d) for d in DIMS]):
            if p:
                self.prompts[role] = p
            infl[dim] = round(e / e0, 4) if e0 > 0 else 1.0
            await self.emit({"type": "influence", "dim": dim, "score": e, "influence": infl[dim], "a0": e0})
        self.infl = infl
        await self.emit({"type": "probs", "probs": keep_probs(infl), "influence": infl, "t": SOFTMAX_T})
        await self._calls()

    # ---------------- Stage 2: influence-pruned topology search
    async def stage2(self):
        await self.emit({"type": "stage", "stage": 2, "title": "Workflow topology optimization (2TO)"})
        cfgs = [Config()] + sample_configs(keep_probs(self.infl), self.N, self.rng)

        async def one(c):
            s = await self.ev.E(c, self.prompts)
            _, _, graph = build_workflow(c, self.prompts, self.rt.model, self.rt.gen_config())
            r = {"id": c.id, "label": c.label, "config": asdict(c), "n_agents": c.n_agents, "score": s, "graph": graph}
            await self.emit({"type": "candidate", **r})
            return r
        res = await asyncio.gather(*[one(c) for c in cfgs])
        best = max(res, key=lambda r: (r["score"], -r["n_agents"]))        # ties -> fewer agents
        self.best_cfg, self.best_score = Config(**best["config"]), best["score"]
        await self.emit({"type": "selected", "id": best["id"], "label": best["label"], "score": best["score"], "graph": best["graph"]})
        await self._calls()

    # ---------------- Stage 3: workflow-level prompt optimization
    async def stage3(self):
        await self.emit({"type": "stage", "stage": 3, "title": "Workflow-level prompt optimization (3PO)"})
        cfg, cur = self.best_cfg, self.best_score
        order = ["aggregator", "predictor", "debator", "critic", "summarizer"]
        roles = [r for r in order if r in cfg.roles_used and r in TUNABLE][:2]
        ctx = f"Workflow: {cfg.label}. Your outputs feed / are fed by neighbouring agents; make your instruction fit that interplay."
        for role in roles:
            cand = await self.opt.propose(role, self.prompts[role], ctx)
            s = await self.ev.E(cfg, {**self.prompts, role: cand})
            ok = s > cur
            await self.emit({"type": "prompt", "stage": "3po", "role": role, "chosen": "proposed" if ok else "default",
                             "candidates": [{"name": "default", "prompt": self.prompts[role], "score": cur},
                                            {"name": "proposed", "prompt": cand, "score": s}]})
            if ok:
                self.prompts[role], cur = cand, s
        self.scores["final"] = cur
        await self.emit({"type": "score", "key": "final", "label": "MASS workflow (after 3PO)", "score": cur})
        await self._calls()

    # ---------------- end to end
    async def run(self, feedback: str):
        if self.lite:
            return await self.run_lite()
        await self.emit({"type": "start", "model": self.rt.model_name, "mode": self.rt.mode, "val": [v["id"] for v in self.val],
                         "topologies": self.N, "warm_start": self.warm, "cache": self.cache.stats()})
        for name, fn in (("1PO", self.stage1), ("2TO", self.stage2), ("3PO", self.stage3)):
            with self.tel.stage(name, self.rt):
                await fn()
            self.cache.flush()

        await self.emit({"type": "stage", "stage": 4, "title": "Run + verify selected workflow"})

        async def trace(author, text):
            await self.emit({"type": "trace", "agent": author, "text": text[:700]})
        with self.tel.stage("final", self.rt):
            (out, graph), (base_out, _) = await asyncio.gather(
                self.ev.run_one(self.best_cfg, self.prompts, feedback, trace),
                self.ev.run_one(Config(), ROLE_DEFAULTS, feedback))
            verification, t_mass, t_base = await asyncio.gather(
                verify_brief(self.rt, feedback, out),
                self.ev.score_item(self.best_cfg, self.prompts, self.test),
                self.ev.score_item(Config(), ROLE_DEFAULTS, self.test))
        self.cache.flush()
        tuned = {k: self.prompts[k] for k in TUNABLE}
        if self.memory:
            self.memory.save({"mode": self.rt.mode, "model": self.rt.model_name, "label": self.best_cfg.label,
                              "config": asdict(self.best_cfg), "prompts": tuned, "val_score": self.scores.get("final"),
                              "base_score": self.scores.get("base"), "test": {"mass": t_mass, "baseline": t_base}})
        await self.emit({"type": "final", "answer": out, "baseline": base_out, "graph": graph, "label": self.best_cfg.label,
                         "config": asdict(self.best_cfg), "test": {"mass": t_mass, "baseline": t_base},
                         "calls": self.rt.calls, "prompts": tuned, "verification": verification,
                         "telemetry": self.tel.snapshot(self.rt, self.cache.stats()),
                         "history": self.memory.history() if self.memory else []})
