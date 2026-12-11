"""Model backends and per-case evaluation.

Backends
--------
* ``adk``  - Google ADK ``LlmAgent`` + ``InMemoryRunner`` (Gemini). The evaluation agent
             has NO tools: the function list is in its system prompt and it answers in
             text, as in the "Prompting" rows of the paper's Table 1.
* ``mock`` - offline backend that answers from the answer key. ``gold`` mode must score
             100% (pipeline sanity check); ``noisy`` mode injects schema errors on the
             first try and fixes them after validator feedback (tests the extension).

Each case runs in a fresh session, so no context leaks between cases.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import random
import time
from dataclasses import dataclass, field

from .checker import check_case, gold_calls
from .data import Case
from .parser import format_calls, parse_reply
from .prompts import CONDITIONS, build_feedback, build_system_prompt, build_user_message
from .validator import validate_calls

RETRYABLE = ("429", "RESOURCE_EXHAUSTED", "500", "502", "503", "504", "UNAVAILABLE", "DEADLINE", "timeout")


@dataclass
class Usage:
    input: int = 0
    output: int = 0
    thoughts: int = 0

    def add(self, other: "Usage") -> None:
        self.input += other.input
        self.output += other.output
        self.thoughts += other.thoughts


class RateLimiter:
    """Keep at most ``rpm`` model calls per minute (free-tier friendly)."""

    def __init__(self, rpm: float | None):
        self.interval = 60.0 / rpm if rpm else 0.0
        self._last = 0.0

    async def wait(self) -> None:
        if not self.interval:
            return
        delay = self._last + self.interval - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        self._last = time.monotonic()


# --------------------------------------------------------------------------- ADK backend
class AdkBackend:
    name = "adk"

    def __init__(self, model: str, temperature: float = 0.0, thinking_level: str | None = None,
                 thinking_budget: int | None = None):
        from google.adk.agents import LlmAgent  # imported lazily: tests run without ADK
        from google.adk.runners import InMemoryRunner
        from google.genai import types

        self._LlmAgent, self._Runner, self._types = LlmAgent, InMemoryRunner, types
        self.model = model
        config = {"temperature": temperature}
        thinking = self._thinking_config(thinking_level, thinking_budget)
        if thinking is not None:
            config["thinking_config"] = thinking
        self.config = types.GenerateContentConfig(**config)

    def _thinking_config(self, level, budget):
        types = self._types
        if level:
            try:
                return types.ThinkingConfig(thinking_level=level)
            except Exception:  # older google-genai without thinking_level
                print(f"[warn] thinking_level={level!r} not supported by this google-genai; ignoring")
        if budget is not None:
            return types.ThinkingConfig(thinking_budget=int(budget))
        return None

    async def new_session(self, system_prompt: str, case: Case | None = None) -> "AdkSession":
        # A callable instruction skips ADK's {state} templating, so the braces in the
        # JSON function documents are passed to the model unchanged.
        agent = self._LlmAgent(
            name="fc_eval",
            model=self.model,
            instruction=lambda _ctx: system_prompt,
            generate_content_config=self.config,
        )
        runner = self._Runner(agent=agent, app_name="gst_eval")
        session = await runner.session_service.create_session(app_name="gst_eval", user_id="eval")
        return AdkSession(runner, session.id, self._types)


class AdkSession:
    def __init__(self, runner, session_id, types):
        self.runner, self.session_id, self.types = runner, session_id, types

    async def send(self, text: str) -> tuple[str, Usage]:
        message = self.types.Content(role="user", parts=[self.types.Part(text=text)])
        texts, usage = [], Usage()
        async for event in self.runner.run_async(user_id="eval", session_id=self.session_id,
                                                 new_message=message):
            meta = getattr(event, "usage_metadata", None)
            if meta is not None:
                usage.input += meta.prompt_token_count or 0
                usage.output += meta.candidates_token_count or 0
                usage.thoughts += getattr(meta, "thoughts_token_count", 0) or 0
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if getattr(part, "thought", False):
                        continue
                    if part.text:
                        texts.append(part.text)
        return "".join(texts), usage


# --------------------------------------------------------------------------- mock backend
class MockBackend:
    name = "mock"

    def __init__(self, mode: str = "gold", error_rate: float = 0.3):
        self.mode, self.error_rate = mode, error_rate
        self.model = f"mock-{mode}"

    async def new_session(self, system_prompt: str, case: Case | None = None) -> "MockSession":
        return MockSession(self, system_prompt, case)


class MockSession:
    def __init__(self, backend: MockBackend, system_prompt: str, case: Case):
        self.backend, self.system_prompt, self.case = backend, system_prompt, case
        self.turn = 0
        seed = int(hashlib.md5((case.id + system_prompt[-200:]).encode()).hexdigest(), 16)
        self.rng = random.Random(seed)

    async def send(self, text: str) -> tuple[str, Usage]:
        self.turn += 1
        calls = [] if self.case.is_irrelevance else gold_calls(self.case)
        if (self.backend.mode == "noisy" and self.turn == 1 and calls
                and self.rng.random() < self.backend.error_rate):
            calls = self._break(calls)
        reply = f"<thinking>mock reasoning</thinking>\n<function>{format_calls(calls)}</function>"
        usage = Usage(input=len(self.system_prompt + text) // 4, output=len(reply) // 4)
        return reply, usage

    def _break(self, calls):
        call = {"name": calls[0]["name"], "args": dict(calls[0]["args"])}
        if call["args"]:
            key = sorted(call["args"])[0]
            value = call["args"][key]
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                call["args"][key] = str(value)  # wrong type: validator can catch it
            else:
                del call["args"][key]  # missing param: validator catches it if required
        return [call] + calls[1:]


def make_backend(name: str, **kwargs):
    if name == "adk":
        return AdkBackend(
            model=kwargs.get("model") or os.getenv("MODEL_NAME", "gemini-3.5-flash-lite"),
            temperature=float(kwargs.get("temperature", 0.0)),
            thinking_level=kwargs.get("thinking_level") or os.getenv("THINKING_LEVEL") or None,
            thinking_budget=(int(os.getenv("THINKING_BUDGET")) if os.getenv("THINKING_BUDGET") else None),
        )
    if name in ("mock", "mock-gold"):
        return MockBackend("gold")
    if name == "mock-noisy":
        return MockBackend("noisy")
    raise ValueError(f"unknown backend {name}")


# --------------------------------------------------------------------------- evaluation
@dataclass
class EvalSettings:
    max_retry: int = 1
    api_attempts: int = 6
    limiter: RateLimiter = field(default_factory=lambda: RateLimiter(None))


async def _send_with_retry(session, text: str, settings: EvalSettings) -> tuple[str, Usage, int]:
    """Send one message; retry on rate limits / server errors with exponential backoff."""
    for attempt in range(settings.api_attempts):
        await settings.limiter.wait()
        try:
            reply, usage = await session.send(text)
            return reply, usage, attempt
        except Exception as exc:  # noqa: BLE001 - provider errors vary by SDK version
            message = str(exc)
            if attempt == settings.api_attempts - 1 or not any(code in message for code in RETRYABLE):
                raise
            wait = min(60, 2 ** attempt * 2) + random.random()
            print(f"  [api retry {attempt + 1}] {message[:80]} ... waiting {wait:.0f}s")
            await asyncio.sleep(wait)
    raise RuntimeError("unreachable")


async def evaluate_case(backend, case: Case, condition: str, settings: EvalSettings) -> dict:
    reasoning, revalidate = CONDITIONS[condition]
    system_prompt = build_system_prompt(case.functions, reasoning)
    user_message = build_user_message(case.messages)

    session = await backend.new_session(system_prompt, case)
    usage, api_retries, model_calls = Usage(), 0, 0
    started = time.perf_counter()

    reply, u, r = await _send_with_retry(session, user_message, settings)
    usage.add(u)
    api_retries += r
    model_calls += 1
    first_reply = reply

    validator_rounds = []
    if revalidate:
        for _ in range(settings.max_retry):
            calls, parse_error = parse_reply(reply, "strict")
            if parse_error:
                problems = [f"Your answer could not be read: {parse_error}. "
                            "End your answer with <function>[...]</function> using keyword arguments."]
            else:
                problems = validate_calls(calls, case.functions)
            if not problems:
                break
            validator_rounds.append(problems)
            reply, u, r = await _send_with_retry(session, build_feedback(problems, reasoning), settings)
            usage.add(u)
            api_retries += r
            model_calls += 1

    latency = time.perf_counter() - started
    record = {
        "id": case.id,
        "category": case.category,
        "condition": condition,
        "model": getattr(backend, "model", backend.name),
        "model_calls": model_calls,
        "validator_rounds": len(validator_rounds),
        "validator_errors": validator_rounds,
        "tokens_input": usage.input,
        "tokens_output": usage.output,
        "tokens_thoughts": usage.thoughts,
        "latency_s": round(latency, 3),
        "api_retries": api_retries,
        "first_reply": first_reply if validator_rounds else None,
        "final_reply": reply,
    }
    for mode in ("strict", "lenient"):
        calls, parse_error = parse_reply(reply, mode)
        correct, error = check_case(case, calls, parse_error)
        record[f"{mode}_correct"] = correct
        record[f"{mode}_error"] = error
        record[f"{mode}_calls"] = calls
    if validator_rounds:  # was the first answer already right? (to measure "fixed by retry")
        calls, parse_error = parse_reply(first_reply, "strict")
        record["first_strict_correct"] = check_case(case, calls, parse_error)[0]
    return record
