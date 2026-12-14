"""Web app: live agent with a step-by-step view of what happens inside a turn, plus an experiment viewer.

  GET  /api/info                         backend, models, methods
  GET  /api/live/state                   calendar, tasks, memory of a live user
  POST /api/live/chat                    run one turn; streams NDJSON events (retrieval, model calls, tool calls...)
  POST /api/live/reset                   wipe a live user's data
  GET  /api/runs                         evaluation runs
  GET  /api/runs/{run}                   meta + summary + case list
  GET  /api/runs/{run}/case              one case's full transcript for one method

The live agent only touches a simulated calendar/to-do list stored in SQLite under data/live/.
Set LP_TOKEN to require an X-Token header when the demo is reachable by others.
"""

from __future__ import annotations

import json
import queue
import re
import threading
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from ..agent import METHODS, Assistant
from ..config import Settings, env, env_path
from ..evaluate import RESULTS, write_summary
from ..models import FatalModelError
from ..scenarios import SEED_EVENTS

STATIC = Path(__file__).parent / "static"
DATA = env_path("LP_DATA", "data") / "live"
TOKEN = env("LP_TOKEN")
NAME = re.compile(r"^[A-Za-z0-9_.-]{1,120}$")  # run folders carry the model name, e.g. run-20261207-101722-gemini_3_5_flash_lite

app = FastAPI(title="LitePersonal", version="1.0.0")
settings = Settings.from_env()
_live: dict[tuple, Assistant] = {}
_locks: dict[tuple, threading.Lock] = {}
_glock = threading.Lock()


def _auth(tok: str | None) -> None:
    if TOKEN and tok != TOKEN:
        raise HTTPException(401, "invalid or missing X-Token")


def _name(s: str) -> str:
    if not NAME.match(s or ""):
        raise HTTPException(400, f"invalid name: {s!r}")
    return s


def _model(m: str) -> str:
    m = (m or "").strip() or settings.model
    if m not in settings.models:  # only allow-listed models (LP_MODEL + LP_MODELS)
        raise HTTPException(400, f"model not allowed: {m!r} (add it to LP_MODELS)")
    return m


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def _db_path(method: str, user: str, model: str) -> Path:
    backend = "mock" if settings.llm == "mock" else _slug(model)  # mock demos never touch real-model users' data
    return DATA / f"{method}__{user}__{backend}.sqlite"


def _bot(method: str, user: str, model: str) -> tuple[Assistant, threading.Lock]:
    if method not in METHODS:
        raise HTTPException(400, "unknown method")
    key = (method, _name(user), _model(model))
    with _glock:
        if key not in _live:
            from ..store import Store

            path = _db_path(method, user, key[2])
            fresh = not path.exists()
            store = Store(path, user)
            if fresh:  # a couple of existing events so the calendar is not empty
                import datetime as dt

                d0 = dt.date.fromisoformat(settings.today)
                for i in (1, 3):
                    t, s, e = SEED_EVENTS[i % len(SEED_EVENTS)]
                    store.add_event(t, (d0 + dt.timedelta(days=i)).isoformat(), s, e)
            _live[key] = Assistant(method, store, settings, model=key[2])
            _locks[key] = threading.Lock()
        return _live[key], _locks[key]


# ----------------------------------------------------------------------------------------- info
@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info():
    return {
        "llm": settings.llm,
        "model": settings.model,
        "models": settings.models,
        "today": settings.today,
        "methods": [{"id": k, "label": v} for k, v in METHODS.items()],
        "max_llm_calls": settings.max_llm_calls,
        "retrieval_k": settings.retrieval_k,
        "auth_required": bool(TOKEN),
    }


# ----------------------------------------------------------------------------------------- live
class ChatReq(BaseModel):
    method: str = "adaptive"
    user: str = "demo"
    model: str = ""
    message: str = ""
    new_session: bool = False


@app.get("/api/live/state")
def live_state(method: str = "adaptive", user: str = "demo", model: str = "", x_token: str | None = Header(None)):
    _auth(x_token)
    bot, _ = _bot(method, user, model)
    return {**bot.store.snapshot(), "session_id": bot.session_id}


@app.post("/api/live/reset")
def live_reset(req: ChatReq, x_token: str | None = Header(None)):
    _auth(x_token)
    key = (req.method, _name(req.user), _model(req.model))
    with _glock:
        bot = _live.pop(key, None)
        if bot:
            bot.store.close()
        p = _db_path(req.method, req.user, key[2])
        if p.exists():
            p.unlink()
    return live_state(req.method, req.user, req.model, x_token)


@app.post("/api/live/chat")
def live_chat(req: ChatReq, x_token: str | None = Header(None)):
    _auth(x_token)
    msg = req.message.strip()
    if not msg or len(msg) > 1000:
        raise HTTPException(400, "message must be 1-1000 characters")
    bot, lock = _bot(req.method, req.user, req.model)
    q: queue.Queue = queue.Queue()

    def work():
        with lock:
            try:
                trace = bot.turn(msg, new_session=req.new_session, on_event=q.put)
                q.put(
                    {
                        "type": "final",
                        "trace": {k: v for k, v in trace.items() if k != "events"},
                        "state": bot.store.snapshot(),
                    }
                )
            except FatalModelError as e:
                q.put({"type": "error", "message": str(e)})
            except Exception as e:  # noqa: BLE001
                q.put({"type": "error", "message": f"{type(e).__name__}: {e}"[:600]})
            finally:
                q.put(None)

    threading.Thread(target=work, daemon=True).start()

    def gen():
        while (item := q.get()) is not None:
            yield json.dumps(item, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson")


# ------------------------------------------------------------------------------------- results
def _run(run: str) -> Path:
    d = RESULTS / _name(run)
    if not (d / "meta.json").exists():
        raise HTTPException(404, "unknown run")
    return d


@app.get("/api/runs")
def runs(x_token: str | None = Header(None)):
    _auth(x_token)
    out = []
    for d in sorted(RESULTS.glob("run-*"), reverse=True) if RESULTS.exists() else []:
        if (d / "meta.json").exists():
            out.append({"id": d.name, "meta": json.loads((d / "meta.json").read_text(encoding="utf-8"))})
    return out


@app.get("/api/runs/{run}")
def run_detail(run: str, x_token: str | None = Header(None)):
    _auth(x_token)
    d = _run(run)
    summ = write_summary(d)  # cheap; also picks up cases of a run that is still going
    cases = {m.name: sorted(f.stem for f in m.glob("*.json")) for m in sorted((d / "cases").glob("*")) if m.is_dir()}
    return {
        "meta": json.loads((d / "meta.json").read_text(encoding="utf-8")),
        "summary": summ,
        "cases": cases,
        "labels": METHODS,
    }


@app.get("/api/runs/{run}/case")
def run_case(run: str, method: str, case: str, x_token: str | None = Header(None)):
    _auth(x_token)
    f = _run(run) / "cases" / _name(method) / f"{_name(case)}.json"
    if not f.exists():
        raise HTTPException(404, "no such case")
    return json.loads(f.read_text(encoding="utf-8"))
