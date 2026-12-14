"""T2I-Copilot as a Google ADK 2.0 graph workflow (``root_agent``) for ``adk web``.

Graph (see docs/architecture.md):

    START -> start -> interpret -> clarify -> generate -> evaluate --DONE--> finish
                                    (HITL)        ^            |
                                                  +--REVISE----+   (back-edge, capped)

Node functions reuse the agents in ``copilot.py`` so the demo and the experiments
share one implementation. Generated images are written to ``runs/adk/<session>/``
and their paths travel through the graph (bytes do not belong in events or state).

API names follow the ADK 2.0 patterns in the course notes (weeks 10-13):
``Workflow``, ``Event(route=..., output=...)``, ``@node(rerun_on_resume=True)``,
``RequestInput`` and ``ctx.resume_inputs``.
"""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path

from google.adk import Context, Event, Workflow
from google.adk.events import RequestInput
from google.adk.workflow import node
from pydantic import BaseModel

from .config import Config
from .copilot import T2ICopilot
from .llm import GeminiBackend, Usage
from .schemas import Evaluation, InterpreterReport

CFG = Config()
HITL = os.environ.get("T2I_HITL", "1") == "1"   # set T2I_HITL=0 for fully automatic mode
RUNS = Path(os.environ.get("T2I_RUNS_DIR", "runs/adk"))

_copilot: T2ICopilot | None = None


def _cp() -> T2ICopilot:
    global _copilot
    if _copilot is None:  # created on first use so that importing needs no API key
        _copilot = T2ICopilot(GeminiBackend(), CFG)
    return _copilot


class Clarification(BaseModel):
    answers: str  # free text, e.g. "the horse; brown; side view"


def _text(node_input) -> str:
    """The user's message may arrive as a str, a genai Content, or a dict; return its text."""
    if isinstance(node_input, str):
        return node_input
    parts = getattr(node_input, "parts", None)
    if parts:
        return " ".join(p.text for p in parts if getattr(p, "text", None))
    if isinstance(node_input, dict):
        return str(node_input.get("text") or node_input.get("prompt") or node_input)
    return str(node_input)


def start(node_input):
    prompt = _text(node_input).strip()
    if not prompt:
        raise ValueError("Type a prompt for the image, e.g. 'a Mustang in the desert at sunset'.")
    run_dir = RUNS / f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return {"prompt": prompt, "round": 0, "run_dir": str(run_dir),
            "image_path": None, "last_eval": None, "best": None, "tokens": 0}


def interpret(node_input: dict):
    usage = Usage()
    report = _cp().interpret(node_input["prompt"], usage)
    return {**node_input, "report": report.model_dump(), "tokens": node_input["tokens"] + usage.total_tokens}


@node(rerun_on_resume=True)
async def clarify(ctx: Context, node_input: dict):
    report = InterpreterReport.model_validate(node_input["report"])
    if HITL and report.ambiguities:
        answer = ctx.resume_inputs.get("clarify")
        if answer is None:  # first run: ask the person and pause the graph
            questions = "\n".join(f"- {a.question} (options: {', '.join(a.options)})" for a in report.ambiguities)
            yield RequestInput(interrupt_id="clarify",
                               message=f"Your prompt is ambiguous:\n{questions}\nPlease answer.",
                               payload=node_input["report"],
                               response_schema=Clarification)
            return
        text = answer.get("answers", "") if isinstance(answer, dict) else str(answer)
        report = report.model_copy()
        report.refined_prompt += f" (User clarifications: {text})"
    else:
        report = _cp().apply_answers(report, {})
    yield Event(output={**node_input, "report": report.model_dump()})


def generate(node_input: dict):
    cp, usage = _cp(), Usage()
    report = InterpreterReport.model_validate(node_input["report"])
    last = Evaluation.model_validate(node_input["last_eval"]) if node_input["last_eval"] else None
    prev = Path(node_input["image_path"]).read_bytes() if node_input["image_path"] else None
    plan = cp.plan(node_input["prompt"], report, last, prev is not None, True, usage)
    img = cp.execute(plan, prev, usage)
    rnd = node_input["round"] + 1
    path = Path(node_input["run_dir"]) / f"round{rnd}_{plan.action}.png"
    path.write_bytes(img)
    return {**node_input, "round": rnd, "image_path": str(path), "action": plan.action,
            "tokens": node_input["tokens"] + usage.total_tokens}


def evaluate(node_input: dict):
    cp, usage = _cp(), Usage()
    report = InterpreterReport.model_validate(node_input["report"])
    ev = cp.evaluate(node_input["prompt"], report, Path(node_input["image_path"]).read_bytes(), usage)
    best = node_input["best"]
    if best is None or ev.overall > best["score"]:
        best = {"score": ev.overall, "image_path": node_input["image_path"], "round": node_input["round"]}
    state = {**node_input, "last_eval": ev.model_dump(), "best": best,
             "tokens": node_input["tokens"] + usage.total_tokens}
    done = (ev.overall >= CFG.score_threshold and ev.main_subject_present) or node_input["round"] >= CFG.max_rounds
    return Event(route="DONE" if done else "REVISE", output=state,
                 message=f"Round {node_input['round']} ({node_input['action']}): score {ev.overall:.1f}"
                         + ("" if done else f"; missing: {', '.join(ev.missing_elements) or 'none'}"))


def finish(node_input: dict):
    b = node_input["best"]
    return Event(message=f"Done after {node_input['round']} round(s). Best image (round {b['round']}, "
                         f"score {b['score']:.1f}): {b['image_path']}. Tokens used: {node_input['tokens']}.")


root_agent = Workflow(name="t2i_copilot", edges=[
    ("START", start, interpret, clarify, generate, evaluate),
    (evaluate, {"DONE": finish, "REVISE": generate}),   # back-edge; capped by CFG.max_rounds in evaluate
])
