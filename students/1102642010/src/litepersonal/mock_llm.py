"""Offline rule-based stand-in for an LLM, implemented as a real ADK `BaseLlm`.

It lets the complete ADK pipeline (Runner, sessions, function tools, skip_summarization, max_llm_calls,
callbacks) run without an API key, for tests and for demoing the UI. It reads exactly what a real model would
see (system instruction, conversation, tool results) and behaves like an obedient assistant. Its behaviour is
hand-written, so numbers produced with it are NOT research results.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from .memory import route_topics
from .parsing import PREFERENCE, REQUEST, parse_date, parse_priority, parse_window, pref_value, task_title


# --------------------------------------------------------------------------------------- the model
def _call(name: str, args: dict) -> types.Part:
    return types.Part(function_call=types.FunctionCall(name=name, args=args))


class MockLlm(BaseLlm):
    model: str = "mock-rule-based"

    @classmethod
    def supported_models(cls) -> list[str]:
        return ["mock-rule-based"]

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        sysi = str(llm_request.config.system_instruction or "")
        tools = set(llm_request.tools_dict)
        user_text, results = "", []
        for c in llm_request.contents:
            for p in c.parts or []:
                if c.role == "user" and p.text:
                    user_text, results = p.text, []
                if p.function_response:
                    results.append(p.function_response)
        part = self.decide(user_text, sysi, tools, results)
        prompt_chars = (
            len(sysi)
            + sum(
                len(p.text or "") + len(json.dumps(p.function_response.response if p.function_response else ""))
                for c in llm_request.contents
                for p in (c.parts or [])
            )
            + 250 * len(tools)
        )
        out_chars = len(part.text or "") + (len(json.dumps(part.function_call.args)) + 20 if part.function_call else 0)
        yield LlmResponse(
            content=types.Content(role="model", parts=[part]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=prompt_chars // 4 + 1,
                candidates_token_count=out_chars // 4 + 1,
                total_token_count=(prompt_chars + out_chars) // 4 + 2,
            ),
        )

    def decide(self, text: str, sysi: str, tools: set[str], results: list) -> types.Part:
        m = re.search(r"Today is \w+ (\d{4}-\d{2}-\d{2})", sysi)
        today = m.group(1) if m else dt.date.today().isoformat()
        last = results[-1] if results else None
        if last is not None and (last.response or {}).get("status") == "error":
            return types.Part(text=f"Sorry, I could not do that: {last.response.get('message')}")
        if last is not None and last.name not in ("get_preferences", "get_schedule"):
            return types.Part(text=str((last.response or {}).get("message", "Done.")))

        if not REQUEST.search(text) and PREFERENCE.search(text):  # a lasting preference
            topics, value = route_topics(text), pref_value(text)
            if not topics or not value:
                return types.Part(text="Noted.")
            args = {"topic": topics[0], "value": value}
            if "remember_preference" in tools:
                return _call("remember_preference", args)
            if "save_preference" in tools:
                return _call("save_preference", args)
            return types.Part(text="Got it, thanks for letting me know.")

        if not REQUEST.search(text):
            return types.Part(text="How can I help with your schedule or tasks?")

        prefs: dict[str, str] = {}
        if "remember_preference" in tools:  # adaptive: memories were injected into the instruction
            for t, v in re.findall(r"- \[m\d+\] (\S+): (.+)", sysi):
                prefs[t] = v.strip()
        elif "get_preferences" in tools:
            fr = next((r for r in results if r.name == "get_preferences"), None)
            if fr is None:
                return _call("get_preferences", {})
            for it in (fr.response or {}).get("preferences", []):
                prefs.setdefault(it["topic"], it["value"])

        is_task = re.search(r"\btask|to-?do\b", text, re.I) is not None
        topics = route_topics(text)
        date = parse_date(text, today)
        if is_task:
            topic = next((t for t in topics if t.endswith("_tasks")), "personal_tasks")
            pr = parse_priority(prefs.get(topic, "")) or "medium"
            return _call("create_task", {"title": task_title(text), "due_date": date, "priority": pr})
        topic = next((t for t in topics if not t.endswith("_tasks")), topics[0] if topics else "event")
        w = parse_window(prefs.get(topic, "")) or ("09:00", "10:00")
        title = "Meeting" if topic == "meeting" else f"{topic.replace('_', ' ').capitalize()} session"
        return _call("create_schedule", {"title": title, "date": date, "start_time": w[0], "end_time": w[1]})
