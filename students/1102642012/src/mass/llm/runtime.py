"""Single choke-point for executing ADK agents: session handling, retry/backoff, concurrency, call budget, token stats."""
from __future__ import annotations

import asyncio
import logging
import os
import uuid

import httpx
from typing import Any, Awaitable, Callable

from google.adk.agents import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.google_llm import Gemini
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from ..config import DEFAULT_MODEL, LLM_CONCURRENCY, OPENCODE_BASE_URL, PROVIDER, live_key
from .mock import MockLlm

logging.getLogger("google_adk").setLevel(logging.ERROR)
APP = "mass_adk"
OnEvent = Callable[[str, str], Awaitable[None]]


class BudgetExceeded(RuntimeError):
    pass


MIN_INTERVAL = float(os.getenv("LLM_MIN_INTERVAL", "4"))   # seconds between request starts (4s ~ 15 RPM, free-tier safe)


class Gate:
    """Per-REQUEST throttle + hard budget. Every real Gemini request passes here, including parallel agents inside one run."""

    def __init__(self, min_interval: float, max_calls: int | None):
        self.min_interval, self.max_calls, self.requests, self._next = min_interval, max_calls, 0, 0.0

    async def acquire(self):
        if self.max_calls is not None and self.requests >= self.max_calls:
            raise BudgetExceeded(f"LLM request budget of {self.max_calls} reached")
        self.requests += 1
        now = asyncio.get_running_loop().time()
        slot = max(now, self._next)               # no await between read and write -> safe for concurrent agents
        self._next = slot + self.min_interval
        if slot > now:
            await asyncio.sleep(slot - now)


class ThrottledGemini(Gemini):
    """Gemini whose every request is throttled/budgeted, and whose 429/503 are retried PER REQUEST (503 only: a 429 means quota is gone, retrying just burns more of it) (not by re-running the workflow)."""
    gate: Any = None

    async def generate_content_async(self, llm_request, stream: bool = False):
        if self.gate:
            await self.gate.acquire()
        async for r in super().generate_content_async(llm_request, stream):
            yield r


def _system_text(req) -> str:
    si = req.config.system_instruction if req and req.config else None
    if si is None or isinstance(si, str):
        return si or ""
    return "\n".join(p.text or "" for p in (getattr(si, "parts", None) or []))


class OpenAICompatLlm(BaseLlm):
    """ADK model over an OpenAI-compatible /chat/completions API (OpenCode Go). Throttled + budgeted per request, never retries."""
    model: str = ""
    base_url: str = OPENCODE_BASE_URL
    api_key: str = ""
    gate: Any = None

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r".*"]

    async def generate_content_async(self, llm_request, stream: bool = False):
        if self.gate:
            await self.gate.acquire()
        msgs = [{"role": "system", "content": _system_text(llm_request)}] if _system_text(llm_request) else []
        for c in llm_request.contents or []:
            txt = "".join(p.text or "" for p in (c.parts or []))
            if txt:
                msgs.append({"role": "assistant" if c.role == "model" else "user", "content": txt})
        if not any(m["role"] == "user" for m in msgs):
            msgs.append({"role": "user", "content": "Run."})
        cfg = llm_request.config
        # reasoning models spend max_tokens on hidden thinking first -> keep effort low and leave a large budget for the answer
        body = {"model": self.model, "messages": msgs, "reasoning_effort": "low",
                "max_tokens": max(4 * ((cfg.max_output_tokens if cfg else None) or 2048), 8192)}
        if cfg and cfg.temperature is not None:
            body["temperature"] = cfg.temperature
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.post(f"{self.base_url}/chat/completions", json=body, headers={
                "Authorization": f"Bearer {self.api_key}", "x-opencode-session": "mass-demo"})
        if r.status_code != 200:
            raise RuntimeError(f"{r.status_code} {r.text[:300]}")
        d = r.json()
        u = d.get("usage") or {}
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=d["choices"][0]["message"].get("content") or "")]),
                          usage_metadata=types.GenerateContentResponseUsageMetadata(
                              prompt_token_count=u.get("prompt_tokens", 0), candidates_token_count=u.get("completion_tokens", 0),
                              total_token_count=u.get("total_tokens", 0)))


class Runtime:
    def __init__(self, mode: str = "mock", model_name: str | None = None, max_calls: int | None = None,
                 concurrency: int = LLM_CONCURRENCY):
        self.mode = mode
        self.max_calls = max_calls
        self.gate = None
        if mode == "mock":
            self.model = MockLlm()
        else:
            self.gate = Gate(MIN_INTERVAL, max_calls)
            if PROVIDER == "opencode":
                self.model = OpenAICompatLlm(model=model_name or DEFAULT_MODEL, api_key=live_key() or "", gate=self.gate)
            else:
                self.model = ThrottledGemini(model=model_name or DEFAULT_MODEL, gate=self.gate, retry_options=types.HttpRetryOptions(
                    attempts=2, initial_delay=8, max_delay=20, exp_base=2, http_status_codes=[503]))
        self.model_name = "mock-llm" if mode == "mock" else self.model.model
        self.sessions = InMemorySessionService()
        self._sem = asyncio.Semaphore(concurrency)
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0

    def gen_config(self, temperature: float = 0.7) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(temperature=temperature, max_output_tokens=2048,
                                           thinking_config=types.ThinkingConfig(thinking_budget=0))

    async def run(self, agent, state: dict, on_event: OnEvent | None = None, retries: int = 1) -> dict:
        """Run an ADK agent tree in a fresh session; return the final session state."""
        last = None
        for attempt in range(retries):
            if self.max_calls is not None and self.calls >= self.max_calls:
                raise BudgetExceeded(f"LLM call budget of {self.max_calls} reached")
            try:
                async with self._sem:
                    runner = Runner(agent=agent, app_name=APP, session_service=self.sessions)
                    sid = uuid.uuid4().hex
                    await self.sessions.create_session(app_name=APP, user_id="u", session_id=sid, state=dict(state))
                    msg = types.Content(role="user", parts=[types.Part(text="Run.")])
                    async for ev in runner.run_async(user_id="u", session_id=sid, new_message=msg):
                        if ev.usage_metadata:
                            self.tokens_in += ev.usage_metadata.prompt_token_count or 0
                            self.tokens_out += ev.usage_metadata.candidates_token_count or 0
                        if ev.content and ev.content.parts and ev.is_final_response():
                            self.calls += 1
                            if on_event:
                                await on_event(ev.author, "".join(p.text or "" for p in ev.content.parts))
                    sess = await self.sessions.get_session(app_name=APP, user_id="u", session_id=sid)
                    await self.sessions.delete_session(app_name=APP, user_id="u", session_id=sid)
                    return dict(sess.state)
            except BudgetExceeded:
                raise
            except Exception as e:                        # 429 / transient
                last = e
                await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError(f"LLM call failed after {retries} attempts: {str(last)[:300]}")

    async def ask(self, name: str, text: str, temperature: float = 0.0) -> str:
        """One-shot LlmAgent (judge / proposer / verifier). `text` is passed via a callable so braces are safe."""
        agent = LlmAgent(name=name, model=self.model, instruction=lambda ctx: text, output_key="out",
                         include_contents="none", generate_content_config=self.gen_config(temperature))
        st = await self.run(agent, {})
        return st.get("out", "")
