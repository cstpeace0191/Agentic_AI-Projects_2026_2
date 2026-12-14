"""FastAPI web UI for the Google ADK MAS + MASPO-lite demo.

Run with:
    .venv\\Scripts\\python.exe -m uvicorn webapp.server:app --reload --port 8000

Then open http://127.0.0.1:8000/
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import AsyncIterator

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse

from mas.pipeline import DEFAULT_MODEL, run_pipeline_stream
from mas.topologies import HIERARCHICAL
from mas.topology import has_optimized_prompts, load_prompts

DATA_PATH = ROOT / "data" / "questions.json"
INDEX_PATH = Path(__file__).resolve().parent / "static" / "index.html"

TOPOLOGY = HIERARCHICAL

app = FastAPI(title="MASPO-lite demo")


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


def _current_prompts() -> tuple[str, dict]:
    if has_optimized_prompts(TOPOLOGY):
        return "optimized", load_prompts(TOPOLOGY)
    return "default", dict(TOPOLOGY.default_prompts)


def _prompts_for_source(source: str) -> dict:
    if source == "default":
        return dict(TOPOLOGY.default_prompts)
    if source == "optimized" and has_optimized_prompts(TOPOLOGY):
        return load_prompts(TOPOLOGY)
    _resolved_source, prompts_dict = _current_prompts()
    return prompts_dict


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return INDEX_PATH.read_text(encoding="utf-8")


@app.get("/api/questions")
async def questions() -> list:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/topology")
async def topology_descriptor() -> dict:
    return {
        "name": TOPOLOGY.name,
        "agent_order": TOPOLOGY.agent_order,
        "parallel_groups": TOPOLOGY.parallel_groups,
        "final_agent": TOPOLOGY.final_agent,
        "roles": {
            key: {"icon": role.icon, "title": role.title, "description": role.description}
            for key, role in TOPOLOGY.roles.items()
        },
    }


@app.get("/api/prompts")
async def prompts() -> dict:
    source, resolved_prompts = _current_prompts()
    has_optimized = has_optimized_prompts(TOPOLOGY)
    return {
        "topology": TOPOLOGY.name,
        "source": source,
        "has_optimized": has_optimized,
        "agent_order": TOPOLOGY.agent_order,
        "prompts": resolved_prompts,
        "default_prompts": dict(TOPOLOGY.default_prompts),
        "optimized_prompts": load_prompts(TOPOLOGY) if has_optimized else None,
    }


@app.get("/api/solve/stream")
async def solve_stream(question: str, source: str = "auto") -> StreamingResponse:
    prompts_dict = _prompts_for_source(source)

    async def gen() -> AsyncIterator[str]:
        try:
            async for event in run_pipeline_stream(TOPOLOGY, question, prompts_dict, DEFAULT_MODEL):
                yield _sse(event)
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI, not swallowed
            yield _sse({"agent": "error", "output": str(exc)})

    return StreamingResponse(gen(), media_type="text/event-stream")
