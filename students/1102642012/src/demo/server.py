"""MASS demo, one scenario walked through the paper's 3 stages. Every button press = a small, costed batch of LLM requests.

  Stage 1  prompt optimization of one agent  : propose -> run -> judge -> accept/reject -> save
  Stage 2  topology design                   : pick agents -> see the workflow -> run + judge -> compare -> select
  Stage 3  workflow-level prompt optimization: tune one agent's prompt *inside* the selected workflow
State is kept per mode in demo/.state/<mode>.json (so the saved prompts are real, inspectable files).
Run via ./run.sh
"""
import asyncio
import datetime
import json
import os
import re
import sys
from dataclasses import asdict
from pathlib import Path

DEMO = Path(__file__).parent
ROOT = DEMO.parent
sys.path.insert(0, str(ROOT))                      # ROOT = src/  (contains the `mass` package)
sys.path.insert(0, str(DEMO))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
if os.getenv("API_KEY") and not os.getenv("GOOGLE_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["API_KEY"]
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "FALSE")

from fastapi import FastAPI  # noqa: E402
from fastapi.responses import FileResponse, StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from data.scenario import MOCK_SCENARIO as SC  # noqa: E402
from mass.blocks import build_workflow  # noqa: E402
from mass.config import DEFAULT_MODEL, PROVIDER, Config, live_key  # noqa: E402
from mass.llm import MockLlm, Runtime  # noqa: E402
from mass.prompts import ROLE_DEFAULTS, TASK  # noqa: E402
from mass.verification import Judge  # noqa: E402
from mass.verification.judge import JudgeResult  # noqa: E402

STATE_DIR = DEMO / ".state"
DAILY_LIMIT = int(os.getenv("LLM_DAILY_LIMIT", "0"))
MAX_S1_ROUNDS = 3                                   # round 0 = baseline, then up to 3 proposals
CLEAN_THEMES = [re.sub(r"\s*\[kw: \w+\]", "", t) for t in SC["themes"]]

app = FastAPI(title="MASS demo")
app.mount("/static", StaticFiles(directory=DEMO / "static"), name="static")


# ------------------------------------------------------------------ state
def fresh() -> dict:
    return {"prompts": dict(ROLE_DEFAULTS), "s1": {"rounds": [], "versions": [], "best": None},
            "s2": {"candidates": [], "selected": None}, "s3": None, "usage": {}}


STATES: dict[str, dict] = {}


def state(mode: str) -> dict:
    if mode not in STATES:
        f = STATE_DIR / f"{mode}.json"
        try:
            STATES[mode] = {**fresh(), **json.loads(f.read_text())} if f.exists() else fresh()
        except ValueError:                                   # corrupted file: start clean instead of crashing
            STATES[mode] = fresh()
    return STATES[mode]


def save(mode: str):
    STATE_DIR.mkdir(exist_ok=True)
    f = STATE_DIR / f"{mode}.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(STATES[mode], ensure_ascii=False, indent=1))
    tmp.replace(f)                                           # atomic: a crash/Ctrl-C never leaves a half-written file


def usage_key() -> str:
    return f"{DEFAULT_MODEL}|{datetime.date.today()}"          # free-tier quota is per MODEL per day


def used_today(st: dict) -> int:
    return st["usage"].get(usage_key(), 0)


def role_of(agent_id: str) -> str:
    m = re.match(r"(summarizer|feedback_tools|predictor|critic|refiner|debator|aggregator|input)", agent_id)
    return {"feedback_tools": "tools"}.get(m.group(1), m.group(1)) if m else agent_id


def n_llm(cfg: Config) -> int:
    return cfg.n_agents - cfg.tools


# ------------------------------------------------------------------ LLM steps (each helper = real requests, each emits 'call' events)
async def run_workflow(rt: Runtime, cfg: Config, prompts: dict, emit):
    root, key, graph = build_workflow(cfg, prompts, rt.model, rt.gen_config())

    async def on_event(author, text):
        await emit({"type": "call", "kind": "tool" if author == "feedback_tools" else "llm", "who": author,
                    "role": role_of(author), "text": text})
    st = await rt.run(root, {"feedback": SC["feedback"]}, on_event)
    return st.get(key, ""), graph


def strict_prompt(themes: list[str], brief: str) -> str:
    """Harsher rubric for a real LLM judge (a lenient judge gives 1.0 to everything and leaves nothing to optimize)."""
    th = "\n".join(f"THEME {i + 1}: {t}" for i, t in enumerate(themes))
    return ("ROLE: judge\nYou are a HARSH grader of a product improvement brief. The gold THEMES are listed from most urgent (1) to least urgent.\n"
            "- covered[i] = 1 only if the brief names theme i explicitly AND proposes a concrete fix for it; otherwise 0.\n"
            "- prioritized (0-1): 1.0 only if the brief's order closely follows the theme urgency order AND the data leak (theme 1) is ranked first. "
            "Subtract about 0.1 per misplaced item; praise or low-value items placed high are misplacements.\n"
            "- specific (0-1): the fraction of brief items that name an owner/team AND a measurable target (a metric, SLA or deadline). "
            "Vague actions such as 'investigate' or 'improve' count 0.\nScores above 0.8 are rare. "
            'Reply with JSON only: {"covered":[0/1,...],"prioritized":0.0,"specific":0.0}'
            f"\n\n### Input\n{th}\n\nBRIEF:\n{brief}")


async def judge_detail(rt: Runtime, mode: str, brief: str, emit) -> dict:
    themes = SC["themes"] if mode == "mock" else CLEAN_THEMES        # the mock judge reads the [kw: ..] tags
    prompt = Judge(rt)._prompt({"themes": themes}, brief) if mode == "mock" else strict_prompt(themes, brief)
    raw = await rt.ask("judge", prompt)
    d = {"covered": [0] * len(themes), "prioritized": 0.0, "specific": 0.0, "score": 0.0, "raw": raw[:400]}
    try:
        r = JudgeResult(**json.loads(re.search(r"\{.*\}", raw, re.S).group(0)))
        cov = [1 if x else 0 for x in r.covered[: len(themes)]]
        cov += [0] * (len(themes) - len(cov))
        d.update(covered=cov, prioritized=r.prioritized, specific=r.specific,
                 score=round(0.6 * sum(cov) / len(themes) + 0.2 * r.prioritized + 0.2 * r.specific, 4))
    except Exception:
        d["error"] = "judge returned invalid JSON"
    await emit({"type": "call", "kind": "llm", "who": "judge", "role": "judge", "text": raw})
    return d


async def propose(rt: Runtime, role: str, current: str, attempt: int, hint: str, emit) -> str:
    text = ("ROLE: proposer\nYou are a prompt engineer optimizing one agent in a multi-agent system. Task: "
            f"{TASK} The agent's role is '{role}'. Write an improved instruction for it: more precise, evidence-based, "
            "avoids hallucination and merges duplicates. Output ONLY the new instruction text.\n\n### Input\n"
            f"ATTEMPT: {attempt}\nEXAMPLE FEEDBACK:\n{SC['feedback']}\n{hint}\nCURRENT INSTRUCTION:\n{current}\n###")
    out = (await rt.ask("proposer", text, temperature=1.0)).strip()
    out = out if len(out) > 20 else current
    await emit({"type": "call", "kind": "llm", "who": "proposer", "role": "proposer", "text": out})
    return out


def weakness(j: dict | None) -> str:
    if not j:
        return ""
    return (f"METRIC FEEDBACK: covered {sum(j['covered'])}/{len(j['covered'])} gold issues, "
            f"prioritization {j['prioritized']}, specificity {j['specific']}.")


async def s1_step(rt, mode, st, emit):
    s1, r = st["s1"], len(st["s1"]["rounds"])
    cur = s1["best"]["prompt"] if s1["best"] else ROLE_DEFAULTS["predictor"]
    if r == 0:
        cand = cur
    else:
        cand = await propose(rt, "predictor", cur, r, weakness(s1["best"]["judge"]), emit)
    brief, _ = await run_workflow(rt, Config(), {**st["prompts"], "predictor": cand}, emit)
    j = await judge_detail(rt, mode, brief, emit)
    prev = s1["best"]["score"] if s1["best"] else None
    accepted = r == 0 or j["score"] > prev
    if accepted:
        s1["best"] = {"prompt": cand, "score": j["score"], "round": r, "judge": j}
        st["prompts"]["predictor"] = cand                                    # <- the saved prompt later stages use
    rec = {"round": r, "kind": "baseline" if r == 0 else "proposal", "parent_prompt": cur, "prompt": cand, "brief": brief,
           "judge": j, "score": j["score"], "accepted": accepted, "prev_best": prev}
    s1["rounds"].append(rec)
    s1["versions"].append({"v": len(s1["versions"]), "round": r, "score": j["score"], "accepted": accepted, "prompt": cand})
    return rec


async def s2_run(rt, mode, st, cfg: Config, emit):
    prompts = dict(st["prompts"])
    brief, graph = await run_workflow(rt, cfg, prompts, emit)
    j = await judge_detail(rt, mode, brief, emit)
    cand = {"id": cfg.id, "label": cfg.label, "config": asdict(cfg), "n_agents": cfg.n_agents, "n_llm": n_llm(cfg),
            "requests": n_llm(cfg) + 1, "score": j["score"], "judge": j, "brief": brief, "graph": graph, "prompts": prompts}
    c = st["s2"]["candidates"]
    c[:] = [x for x in c if x["id"] != cand["id"]] + [cand]
    return cand


def neighbours(graph: dict, role: str) -> str:
    ids = {n["id"]: role_of(n["id"]) for n in graph["nodes"]}
    me = [i for i, r in ids.items() if r == role]
    pre = sorted({ids[e["from"]] for e in graph["edges"] if e["to"] in me})
    post = sorted({ids[e["to"]] for e in graph["edges"] if e["from"] in me})
    return f"it reads from: {', '.join(pre) or '-'}; its output goes to: {', '.join(post) or 'final answer'}"


async def s3_step(rt, mode, st, role, emit):
    s3 = st["s3"]
    cfg = Config(**s3["cfg"])
    graph = next(c for c in st["s2"]["candidates"] if c["id"] == s3["id"])["graph"]
    tries = sum(1 for x in s3["rounds"] if x["role"] == role)
    hint = (f"WORKFLOW CONTEXT: {cfg.label}. This agent ({role}): {neighbours(graph, role)}. "
            f"Make the instruction fit that interplay. {weakness(s3['judge'])}")
    cand = await propose(rt, role, s3["prompts"][role], tries + 1, hint, emit)
    brief, _ = await run_workflow(rt, cfg, {**s3["prompts"], role: cand}, emit)
    j = await judge_detail(rt, mode, brief, emit)
    accepted = j["score"] > s3["score"]
    rec = {"role": role, "parent_prompt": s3["prompts"][role], "prompt": cand, "brief": brief, "judge": j, "score": j["score"],
           "before": s3["score"], "accepted": accepted, "context": hint}
    if accepted:
        s3["prompts"][role], s3["score"], s3["brief"], s3["judge"] = cand, j["score"], brief, j
    s3["rounds"].append(rec)
    return rec


# ------------------------------------------------------------------ job streaming
LOCK = asyncio.Lock()


def friendly(e: Exception) -> str:
    m = f"{type(e).__name__}: {e}"
    if "RESOURCE_EXHAUSTED" in m or "429" in m:
        if PROVIDER != "gemini":
            return f"{PROVIDER} rate/usage limit reached (429): {m[:160]}"
        wait = re.search(r"retry in ([0-9hms.]+)", m)
        return (f"Gemini quota exhausted (429) for {DEFAULT_MODEL}" + (f", retry in ~{wait.group(1).split('.')[0]}" if wait else "") +
                ". Free-tier quota is per model: set MODEL in .env to another model (e.g. gemini-3.1-flash-lite) or use Mock.")
    if "403" in m or "PERMISSION_DENIED" in m or "401" in m:
        return f"{PROVIDER} rejected the API key ({m[:120]}). Check the key in .env or use Mock."
    return m


def job(mode: str, cost: int, work):
    """Run `work(rt, emit)` and stream NDJSON. `cost` = requests it will make; refused up-front if it would blow the daily limit."""
    async def gen():
        def line(o):
            return json.dumps(o, ensure_ascii=False) + "\n"
        if LOCK.locked():
            yield line({"type": "error", "message": "Another step is still running."})
            return
        async with LOCK:
            st = state(mode)
            if mode == "live":
                if not live_key():
                    yield line({"type": "error", "message": f"API key for provider '{PROVIDER}' is missing in .env"})
                    return
                if DAILY_LIMIT and used_today(st) + cost > DAILY_LIMIT:
                    yield line({"type": "error", "message": f"Needs {cost} requests but only {DAILY_LIMIT - used_today(st)} left "
                                                            f"of today's local limit ({DAILY_LIMIT}). Nothing was sent."})
                    return
            rt = Runtime(mode, DEFAULT_MODEL, max_calls=cost + 1)            # hard cap on real requests
            q: asyncio.Queue = asyncio.Queue()
            n = {"v": 0}

            async def emit(ev):
                if ev.get("kind") == "llm":
                    n["v"] += 1
                    ev["n"] = n["v"]
                await q.put(ev)

            async def run():
                try:
                    res = await work(rt, emit)
                    save(mode)
                    await q.put({"type": "result", "data": res, "requests": n["v"]})
                except Exception as e:
                    await q.put({"type": "error", "message": friendly(e)})
                await q.put(None)
            t = asyncio.create_task(run())
            try:
                while (ev := await q.get()) is not None:
                    yield line(ev)
                await t
            finally:
                if rt.gate and rt.gate.requests:
                    st["usage"][usage_key()] = used_today(st) + rt.gate.requests
                    save(mode)
                if not t.done():
                    t.cancel()
    return StreamingResponse(gen(), media_type="application/x-ndjson")


# ------------------------------------------------------------------ API
class Req(BaseModel):
    mode: str = "mock"


class CfgReq(Req):
    summarize: int = 0
    tools: int = 0
    reflect: int = 0
    debate: int = 0
    width: int = 1

    def cfg(self) -> Config:
        return Config(summarize=int(bool(self.summarize)), tools=int(bool(self.tools)), reflect=min(self.reflect, 1),
                      debate=min(self.debate, 1), aggregate=3 if (self.width > 1 or self.debate) else 1)


class RoleReq(Req):
    role: str


class SelReq(Req):
    id: str


class ResetReq(Req):
    stage: int = 1


@app.get("/")
def index():
    return FileResponse(DEMO / "static" / "index.html")


@app.get("/api/state")
def get_state(mode: str = "mock"):
    st = state(mode)
    return {"mode": mode, "model": DEFAULT_MODEL, "has_key": bool(live_key()), "provider": PROVIDER, "daily_limit": DAILY_LIMIT,
            "used_today": used_today(st), "state_file": f"demo/.state/{mode}.json", "defaults": ROLE_DEFAULTS,
            "scenario": {"title": SC["title"], "feedback": SC["feedback"], "themes": CLEAN_THEMES},
            "max_s1_rounds": MAX_S1_ROUNDS, "state": st}


@app.post("/api/reset")
def reset(r: ResetReq):
    st = state(r.mode)
    if r.stage <= 1:
        STATES[r.mode] = {**fresh(), "usage": st["usage"]}
    elif r.stage == 2:
        st["s2"], st["s3"] = {"candidates": [], "selected": None}, None
    else:
        st["s3"] = None
        if st["s2"]["selected"]:
            select(SelReq(mode=r.mode, id=st["s2"]["selected"]))
    save(r.mode)
    return {"ok": True}


@app.post("/api/stage1/step")
async def stage1_step(r: Req):
    st = state(r.mode)
    k = len(st["s1"]["rounds"])
    if k > MAX_S1_ROUNDS:
        return job(r.mode, 0, lambda rt, emit: _err("Stage 1 already finished (reset to redo)."))
    return job(r.mode, 2 if k == 0 else 3, lambda rt, emit: s1_step(rt, r.mode, st, emit))


async def _err(msg):
    raise RuntimeError(msg)


@app.post("/api/stage2/preview")
def preview(r: CfgReq):
    cfg = r.cfg()
    _, _, graph = build_workflow(cfg, ROLE_DEFAULTS, MockLlm(), Runtime("mock").gen_config())
    agents = []
    for n in graph["nodes"]:
        if n["id"] != "input":
            agents.append({"id": n["id"], "label": n["label"], "role": role_of(n["id"]), "group": n["group"], "block": n["block"],
                           "from": [role_of(e["from"]) + ("" if e["from"] == "input" else "") for e in graph["edges"] if e["to"] == n["id"]]
                           or ["input"]})
    return {"id": cfg.id, "label": cfg.label, "config": asdict(cfg), "graph": graph, "agents": agents,
            "n_agents": cfg.n_agents, "n_llm": n_llm(cfg), "requests": n_llm(cfg) + 1}


@app.post("/api/stage2/run")
async def stage2_run(r: CfgReq):
    cfg, st = r.cfg(), state(r.mode)
    if any(c["id"] == cfg.id for c in st["s2"]["candidates"]):
        return job(r.mode, 0, lambda rt, emit: _err("This topology was already evaluated (see the table)."))
    return job(r.mode, n_llm(cfg) + 1, lambda rt, emit: s2_run(rt, r.mode, st, cfg, emit))


@app.post("/api/stage2/select")
def select(r: SelReq):
    st = state(r.mode)
    c = next(x for x in st["s2"]["candidates"] if x["id"] == r.id)
    st["s2"]["selected"] = r.id
    st["s3"] = {"id": c["id"], "cfg": c["config"], "label": c["label"], "prompts": dict(c["prompts"]), "score": c["score"],
                "base_score": c["score"], "brief": c["brief"], "judge": c["judge"], "rounds": []}
    save(r.mode)
    return {"ok": True}


@app.post("/api/stage3/step")
async def stage3_step(r: RoleReq):
    st = state(r.mode)
    if not st["s3"]:
        return job(r.mode, 0, lambda rt, emit: _err("Select a workflow in Stage 2 first."))
    cfg = Config(**st["s3"]["cfg"])
    if r.role not in cfg.roles_used:
        return job(r.mode, 0, lambda rt, emit: _err(f"'{r.role}' is not part of this workflow."))
    return job(r.mode, n_llm(cfg) + 2, lambda rt, emit: s3_step(rt, r.mode, st, r.role, emit))
