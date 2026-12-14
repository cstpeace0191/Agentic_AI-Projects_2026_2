"""Slide 7 evidence: replay Google ADK's rewind_session sample without an API key.

The sample's agent (experiments/adk_sample/rewind_session_agent.py, unmodified) gets a scripted
model that maps each of the sample's ten prompts to the tool call Gemini would make. The ten
requests and the rewind are the ones in the sample's main.py (ADK v2.16.0). Measured: state
`color`, the latest version of artifact `file1`, stored and live session events, and how many
contents ADK sends to the model.

Usage (from the project folder):
    .venv/bin/python experiments/replay_rewind_sample.py
Writes experiments/results/replay_rewind_sample.md and prints the same table.
"""
from __future__ import annotations

import asyncio
import re
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

from harness import markdown_table, quiet, versions_line, write_report

sys.path.insert(0, str(Path(__file__).resolve().parent / "adk_sample"))

import rewind_session_agent as sample  # noqa: E402
from google.adk.events._rewind_events import get_active_events  # noqa: E402
from google.adk.models.base_llm import BaseLlm  # noqa: E402
from google.adk.models.llm_request import LlmRequest  # noqa: E402
from google.adk.models.llm_response import LlmResponse  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

APP_NAME, USER_ID = "rewind_test_app", "test_user"  # as in the sample's main.py

# The sample's prompts, in order. Request 5 is the rewind target; the rewind runs after request 8.
PROMPTS = [
    "set state `color` to red",
    "save artifact file1 with content version1",
    "what is the value of state `color`?",
    "load artifact file1",
    "update state key color to blue",
    "save artifact file1 with content version2",
    "what is the value of state key color?",
    "load artifact file1",
    "what is the value of state `color`?",
    "load artifact file1",
]
REWIND_TARGET, REWIND_AFTER = 5, 8  # 1-based request numbers


def scripted_call(prompt: str) -> tuple[str, dict]:
    """The tool call a model would make for each of the sample's prompts."""
    if m := re.fullmatch(r"(?:set|update) state (?:key )?`?(\w+)`? to (\w+)", prompt):
        return "update_state", {"key": m[1], "value": m[2]}
    if m := re.fullmatch(r"save artifact (\w+) with content (\w+)", prompt):
        return "save_artifact", {"filename": m[1], "content": m[2]}
    if m := re.fullmatch(r"what is the value of state (?:key )?`?(\w+)`?\?", prompt):
        return "load_state", {"key": m[1]}
    if m := re.fullmatch(r"load artifact (\w+)", prompt):
        return "load_artifact", {"filename": m[1]}
    raise ValueError(f"no scripted call for {prompt!r}")


class ScriptedSampleModel(BaseLlm):
    """Calls the matching tool for the latest user prompt, then answers with the tool's result."""

    model: str = "scripted-rewind-sample"
    prompt_sizes: list[int] = []

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False
                                     ) -> AsyncGenerator[LlmResponse, None]:
        last = llm_request.contents[-1]
        responses = [p.function_response for p in (last.parts or []) if p.function_response]
        if responses:
            part = types.Part.from_text(text=f"Done: {dict(responses[0].response or {})}")
        else:
            self.prompt_sizes.append(len(llm_request.contents))  # first call of each request
            name, args = scripted_call(" ".join(p.text for p in last.parts if p.text))
            part = types.Part.from_function_call(name=name, args=args)
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


async def latest_file1(runner, session_id) -> tuple[str, int]:
    svc = runner.artifact_service
    versions = await svc.list_versions(app_name=APP_NAME, user_id=USER_ID, session_id=session_id, filename="file1")
    art = await svc.load_artifact(app_name=APP_NAME, user_id=USER_ID, session_id=session_id, filename="file1")
    return art.inline_data.data.decode(), len(versions)


async def snapshot(runner, session_id) -> dict:
    s = await runner.session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
    content, n_versions = await latest_file1(runner, session_id)
    return {"color": s.state.get("color"), "file1": content, "file1_versions": n_versions,
            "stored": len(s.events), "live": len(get_active_events(list(s.events)))}


async def collect() -> dict:
    model = ScriptedSampleModel()
    model.prompt_sizes = []
    agent = sample.root_agent.clone(update={"model": model})
    out: dict = {}
    async with InMemoryRunner(agent=agent, app_name=APP_NAME) as runner:
        session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
        target = None
        for n, prompt in enumerate(PROMPTS, 1):
            if n == REWIND_AFTER + 1:
                out["before"] = await snapshot(runner, session.id)
                await runner.rewind_async(user_id=USER_ID, session_id=session.id, rewind_before_invocation_id=target)
                out["after"] = await snapshot(runner, session.id)
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            with quiet():
                events = [e async for e in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=msg)]
            if n == REWIND_TARGET:
                target = events[0].invocation_id
        out["final"] = await snapshot(runner, session.id)
    out["prompt_sizes"] = list(model.prompt_sizes)  # contents ADK sent on the first model call of requests 1..10
    return out


def report(r: dict) -> str:
    b, a, sizes = r["before"], r["after"], r["prompt_sizes"]
    table = markdown_table(["Measured", f"Before rewind (after request {REWIND_AFTER})", "After rewind"], [
        ["state `color`", b["color"], a["color"]],
        ["artifact `file1`, latest content (versions stored)", f"{b['file1']} ({b['file1_versions']})",
         f"{a['file1']} ({a['file1_versions']})"],
        ["session events stored / live", f"{b['stored']} / {b['live']}", f"{a['stored']} / {a['live']}"],
        ["contents in the model request", f"{sizes[REWIND_AFTER - 1]} (request {REWIND_AFTER})",
         f"{sizes[REWIND_AFTER]} (request {REWIND_AFTER + 1})"],
    ])
    return "\n".join([
        "# Replay of ADK's rewind_session sample (slide 7)",
        "",
        f"Generated by `experiments/replay_rewind_sample.py` · "
        f"{versions_line().replace('DemoModel (scripted, no API key)', 'ScriptedSampleModel (no API key)')}",
        "",
        f"Ten requests from the sample's `main.py`; `rewind_async` runs after request {REWIND_AFTER} and targets "
        f"request {REWIND_TARGET} (`update state key color to blue`), so requests {REWIND_TARGET}–{REWIND_AFTER} are undone.",
        "",
        table,
        "",
        f"- Each request stores 4 events (user message, tool call, tool response, model text), so "
        f"{REWIND_AFTER} requests store {4 * REWIND_AFTER}. The rewind appends one event and deletes none.",
        "- The old artifact content is saved again as a new version; the newer version is still stored.",
        f"- Contents sent on the first model call of each request: {sizes}.",
        f"- After the rewind, requests 9–10 read color = {r['final']['color']} and file1 = {r['final']['file1']}.",
        "",
    ])


if __name__ == "__main__":
    text = report(asyncio.run(collect()))
    path = write_report("replay_rewind_sample", text)
    print(text)
    print(f"(written to {path.relative_to(path.parents[2])})")
