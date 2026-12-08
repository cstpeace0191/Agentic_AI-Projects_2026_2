"""The ADK agent and one-turn runtime for the three methods.

  stateless  B1  standard ADK agent: task/calendar tools only, no memory across sessions
  static     B2  + write-once profile memory (save_preference / get_preferences tools)
  adaptive   LitePersonal: + LightMem-inspired adaptive memory, managed locally (memory.AdaptiveMemory):
                 relevant memories are retrieved in Python and injected, updates supersede old values,
                 consolidation runs offline after the turn.

One `Assistant` per (method, user). Every turn builds a fresh single ADK Agent (its instruction carries the
retrieved memories for that turn) and runs it with `RunConfig(max_llm_calls=N)`. A session service keeps the
short-term conversation (STM); `new_session=True` starts a new session, which is how cross-session memory is tested.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import threading
import time
from collections.abc import Callable

from google.adk.agents import Agent
from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from .config import Settings
from .memory import AdaptiveMemory, StaticMemory
from .models import LIMITER, FatalModelError, classify_error, resolve_model
from .store import Store
from .tools import adaptive_memory_tools, static_memory_tools, task_tools, week_table

logging.getLogger("google_adk").setLevel(logging.CRITICAL)  # errors are reported in the trace instead

METHODS = {
    "stateless": "B1 Standard ADK agent (no memory)",
    "static": "B2 Static memory agent",
    "adaptive": "LitePersonal (adaptive memory)",
}

BASE = """You are LitePersonal, a personal assistant that manages the user's calendar and to-do list.
Today is {weekday} {today}. Next 14 days: {week}.
Act through the tools; never claim you did something without calling the tool. Use dates YYYY-MM-DD and
24-hour times HH:MM. Be brief and avoid unnecessary tool calls.
If no preference applies: events last 1 hour starting at 09:00, tasks get "medium" priority.
"""
STATIC = """When the user states a lasting preference, store it with save_preference (one call).
Before creating an event or a task, call get_preferences once and follow the matching preference.
Preference topics: study, workout, reading, focus, meeting, work_tasks, personal_tasks.
Values: a time window "HH:MM-HH:MM", or "priority=low|medium|high".
"""
ADAPTIVE = """When the user states a lasting preference, or changes one, call remember_preference (one call): the
newer value replaces the older one automatically.
Relevant stored preferences for this request were retrieved for you (follow them; do not ask for them):
{memories}
Preference topics: study, workout, reading, focus, meeting, work_tasks, personal_tasks.
Values: a time window "HH:MM-HH:MM", or "priority=low|medium|high".
"""


class Assistant:
    def __init__(
        self,
        method: str,
        store: Store,
        settings: Settings | None = None,
        model: str | None = None,
        llm: str | None = None,
    ) -> None:
        if method not in METHODS:
            raise ValueError(f"unknown method {method!r}; choose from {list(METHODS)}")
        self.method, self.store = method, store
        self.settings = settings or Settings.from_env()
        self.llm = llm or self.settings.llm
        self.model_name = model or self.settings.model
        self.memory = (
            StaticMemory(store)
            if method == "static"
            else AdaptiveMemory(store, self.settings.retrieval_k, self.settings.mtm_capacity)
            if method == "adaptive"
            else None
        )
        self.sessions = InMemorySessionService()
        self.session_id: str | None = None
        self.uid = store.user_id

    # --------------------------------------------------------------------------- building
    def instruction(self, memories: str = "") -> str:
        d = dt.date.fromisoformat(self.settings.today)
        txt = BASE.format(weekday=d.strftime("%A"), today=d.isoformat(), week=week_table(d.isoformat()))
        if self.method == "static":
            txt += STATIC
        elif self.method == "adaptive":
            txt += ADAPTIVE.format(memories=memories)
        return txt

    def tools(self, message: str) -> list:
        ts = task_tools(self.store)
        if isinstance(self.memory, StaticMemory):
            ts += static_memory_tools(self.memory)
        elif isinstance(self.memory, AdaptiveMemory):
            ts += adaptive_memory_tools(self.memory, source=message)
        return ts

    # ------------------------------------------------------------------------------ a turn
    def turn(
        self,
        message: str,
        new_session: bool = False,
        on_event: Callable[[dict], None] | None = None,
        max_retries: int = 6,
    ) -> dict:
        """Run one user turn synchronously (safe to call from any thread). Returns the full trace."""
        backup = self.store.backup()
        turn_no = self.store.next_turn()
        for attempt in range(max_retries + 1):
            box: dict = {}
            fresh = new_session or attempt > 0  # a retried turn starts from a clean session
            t = threading.Thread(target=self._run_in_thread, args=(box, message, fresh, on_event))
            t.start()  # own thread + event loop: safe even when called from inside a running server loop
            t.join()
            if "r" in box:
                box["r"]["turn"] = turn_no
                return box["r"]
            kind, wait = classify_error(box["e"])
            if kind.startswith("fatal"):
                raise FatalModelError(kind.split(":", 1)[1]) from box["e"]
            if kind == "retry" and attempt < max_retries:
                self.store.restore(backup)  # undo partial side effects, then retry the whole turn
                self.store.x("INSERT OR REPLACE INTO meta(key, value) VALUES('turn', ?)", (str(turn_no),))
                if on_event:
                    on_event({"type": "retry", "wait_s": round(wait), "error": str(box["e"])[:300]})
                print(f"[retry] {self.model_name}: waiting {wait:.0f}s ({str(box['e'])[:160]})", flush=True)
                time.sleep(wait)
                continue
            raise box["e"]
        raise RuntimeError("unreachable")

    def _run_in_thread(self, box: dict, message: str, new_session: bool, on_event) -> None:
        try:
            box["r"] = asyncio.run(self._turn(message, new_session, on_event))
        except BaseException as e:  # noqa: BLE001 - reported to the caller thread
            box["e"] = e

    async def _turn(self, message: str, new_session: bool, on_event) -> dict:
        t0 = time.time()
        trace: dict = {
            "message": message,
            "method": self.method,
            "model": self.model_name,
            "events": [],
            "retrieval": None,
            "llm_calls": 0,
            "in_tokens": 0,
            "out_tokens": 0,
            "reply": "",
            "error": None,
            "consolidation": None,
            "new_session": False,
        }

        def emit(ev: dict) -> None:
            trace["events"].append(ev)
            if on_event:
                on_event(ev)

        memories = ""
        if isinstance(self.memory, AdaptiveMemory):  # online retrieval, local, fixed budget K
            ret = self.memory.retrieve(message)
            trace["retrieval"] = ret
            memories = self.memory.as_prompt(ret)
            emit({"type": "retrieval", **ret})

        def before_model(callback_context, llm_request):
            if self.llm != "mock":
                LIMITER.wait()
            return None

        def after_model(callback_context, llm_response):
            um = llm_response.usage_metadata
            i = (um.prompt_token_count or 0) if um else 0
            o = (um.candidates_token_count or 0) if um else 0
            trace["llm_calls"] += 1
            trace["in_tokens"] += i
            trace["out_tokens"] += o
            emit({"type": "model_call", "n": trace["llm_calls"], "in_tokens": i, "out_tokens": o})
            return None

        instruction = self.instruction(memories)
        agent = Agent(
            name="lite_personal_agent",
            model=resolve_model(self.model_name, self.llm),
            instruction=lambda ctx: instruction,  # a callable: ADK then skips {placeholder} templating
            tools=self.tools(message),
            generate_content_config=types.GenerateContentConfig(
                temperature=self.settings.temperature, max_output_tokens=self.settings.max_output_tokens
            ),
            before_model_callback=before_model,
            after_model_callback=after_model,
        )
        runner = Runner(agent=agent, app_name="litepersonal", session_service=self.sessions)
        if new_session or self.session_id is None:
            s = await self.sessions.create_session(app_name="litepersonal", user_id=self.uid)
            self.session_id, trace["new_session"] = s.id, True
        msg = types.Content(role="user", parts=[types.Part(text=message)])
        try:
            async for ev in runner.run_async(
                user_id=self.uid,
                session_id=self.session_id,
                new_message=msg,
                run_config=RunConfig(max_llm_calls=self.settings.max_llm_calls),
            ):
                for p in ev.content.parts if ev.content and ev.content.parts else []:
                    if p.function_call:
                        emit(
                            {
                                "type": "tool_call",
                                "name": p.function_call.name,
                                "args": dict(p.function_call.args or {}),
                            }
                        )
                    elif p.function_response:
                        resp = dict(p.function_response.response or {})
                        emit({"type": "tool_result", "name": p.function_response.name, "result": resp})
                        if ev.is_final_response():  # skip_summarization: the tool's message is the reply
                            trace["reply"] = str(resp.get("message", ""))
                    elif p.text and not getattr(p, "thought", False):
                        emit({"type": "text", "text": p.text})
                        if ev.is_final_response():
                            trace["reply"] = (trace["reply"] + p.text) if not ev.partial else trace["reply"]
        except LlmCallsLimitExceededError:
            trace["error"] = f"stopped: max_llm_calls={self.settings.max_llm_calls} reached"
            emit({"type": "limit", "message": trace["error"]})
        if isinstance(self.memory, AdaptiveMemory):  # offline consolidation, outside the online path
            trace["consolidation"] = self.memory.consolidate()
        trace["time_s"] = round(time.time() - t0, 2)
        return trace
