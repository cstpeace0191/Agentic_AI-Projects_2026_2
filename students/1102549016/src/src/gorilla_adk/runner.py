"""Run one request through one agent and keep everything needed to score it.

Error kinds: "api" and "bug" are never scored (re-run them with --retry-errors);
"limit" (out of model calls) and "format" (the final answer did not fit the
schema) are the model's own failures and are scored as unreadable.
Usage: output_tokens includes thinking tokens (billed as output); thought_tokens shows that part.
"""
import time

from google.adk.agents import BaseAgent
from google.adk.agents.run_config import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import errors as genai_errors
from google.genai import types

from gorilla_adk.framework import STATE_ANSWER, STATE_CHECKS, STATE_FINAL
from gorilla_adk.schema import answer_text

APP, USER = "gorilla_adk", "eval"
API_MODULES = ("google.genai", "google.api_core", "httpx", "httpcore", "aiohttp", "litellm", "openai")
HIDDEN_TOOLS = {"set_model_response"}   # ADK's own tool for the structured answer


def error_kind(e: Exception) -> str:
    if "LlmCallsLimitExceeded" in type(e).__name__ or "ContextWindowExceeded" in type(e).__name__:
        return "limit"
    if type(e).__name__ == "ValidationError":
        return "format"
    if isinstance(e, genai_errors.APIError):   # includes ADK's own class for 429 errors
        return "api"
    return "api" if type(e).__module__.startswith(API_MODULES) else "bug"


async def run_request(agent: BaseAgent, request_text: str, max_llm_calls: int) -> dict:
    runner = InMemoryRunner(agent=agent, app_name=APP)
    session = await runner.session_service.create_session(app_name=APP, user_id=USER)
    rec = {"answer": None, "answer_text": None, "checks": [], "trajectory": [], "model_versions": [], "model_errors": [],
           "usage": {"llm_calls": 0, "input_tokens": 0, "output_tokens": 0, "thought_tokens": 0, "tool_calls": 0, "wall_s": None},
           "error": None}
    t0 = time.time()
    msg = types.Content(role="user", parts=[types.Part(text=request_text)])
    try:
        async for ev in runner.run_async(user_id=USER, session_id=session.id, new_message=msg,
                                         run_config=RunConfig(max_llm_calls=max_llm_calls)):
            t = round(time.time() - t0, 2)
            if ev.usage_metadata:
                um = ev.usage_metadata
                rec["usage"]["llm_calls"] += 1
                rec["usage"]["input_tokens"] += um.prompt_token_count or 0
                rec["usage"]["output_tokens"] += (um.candidates_token_count or 0) + (um.thoughts_token_count or 0)
                rec["usage"]["thought_tokens"] += um.thoughts_token_count or 0
            if ev.model_version and ev.model_version not in rec["model_versions"]:
                rec["model_versions"].append(ev.model_version)
            if ev.error_code:
                rec["model_errors"].append({"code": str(ev.error_code), "message": (ev.error_message or "")[:300],
                                            "finish_reason": str(ev.finish_reason) if ev.finish_reason else None})
            for fc in ev.get_function_calls():
                if fc.name not in HIDDEN_TOOLS:
                    rec["usage"]["tool_calls"] += 1
                    rec["trajectory"].append({"t": t, "tool": fc.name, "args": dict(fc.args or {})})
            for fr in ev.get_function_responses():
                if fr.name not in HIDDEN_TOOLS:
                    rec["trajectory"].append({"t": t, "result_of": fr.name, "response": fr.response})
            if ev.author == "user" and ev.content and ev.content.parts:
                rec["trajectory"].append({"t": t, "feedback": ev.content.parts[0].text})
    except Exception as e:  # recorded; api/bug errors are re-run, never scored
        rec["error"] = {"kind": error_kind(e), "type": type(e).__name__, "code": getattr(e, "code", None) or getattr(e, "status_code", None), "message": str(e)[:300]}
    state = (await runner.session_service.get_session(
        app_name=APP, user_id=USER, session_id=session.id)).state
    rec["checks"] = state.get(STATE_CHECKS, [])   # kept after an error too, to show the retries
    if rec["error"] is None:
        answer = state.get(STATE_FINAL) or state.get(STATE_ANSWER)
        rec["answer"] = answer
        rec["answer_text"] = answer_text(answer)
    rec["usage"]["wall_s"] = round(time.time() - t0, 2)
    return rec
