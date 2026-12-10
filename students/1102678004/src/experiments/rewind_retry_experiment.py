"""Real-LLM experiment: after a failed confirmation, does the user's retry double-book the room?

Every trial starts from an empty ledger and a new ADK session, and runs the project's own
agent (agent.create_booking_agent) and compensation (main.cancel_booking) unchanged.

  turn 1   user: BOOKING_REQUEST  -> the LLM decides whether to call reserve_room
  app      confirmation fails     -> condition-specific recovery (below)
  turn 2   user: the same request again (a retry)

Conditions
  no_rewind    no compensation, no rewind (control: the agent keeps its history)
  rewind_only  rewind the ADK session only (what the original ADK sample does)
  compensate   cancel_booking, then rewind (this project's change)

Recorded per trial (one JSON line): tool calls per turn, holds in the ledger after each step,
the session's booking_id, what the LLM was sent on turn 2, model version and token usage.

Usage (from the project folder):
  .venv/bin/python experiments/rewind_retry_experiment.py --model demo          # no key, scripted model
  .venv/bin/python experiments/rewind_retry_experiment.py                       # gemini-flash-latest
  .venv/bin/python experiments/rewind_retry_experiment.py --trials 20 --control-trials 10
The Gemini key is read from .env (GOOGLE_API_KEY or GEMINI_API_KEY) and is never printed.
Finished trials in the output file are skipped, so an interrupted run can be resumed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from google.adk.models.base_llm import BaseLlm  # noqa: E402
from google.adk.models.google_llm import Gemini  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from agent import BOOKING_REQUEST, ROOM, TIME_SLOT, DemoModel, create_booking_agent  # noqa: E402
from main import APP_NAME, USER_ID, cancel_booking  # noqa: E402

CONDITIONS = ("no_rewind", "rewind_only", "compensate")


class QuotaExhausted(RuntimeError):
    """The API refused further calls for the day; stop and keep what was recorded."""


class Recorder:
    """Collects what the agent sent to and received from the model, per turn."""

    def __init__(self, min_interval: float) -> None:
        self.turn = ""
        self.prior_booking_id = ""
        self.requests: list[dict] = []
        self.responses: list[dict] = []
        self.min_interval = min_interval
        self._last_call = 0.0

    async def before_model(self, callback_context, llm_request):
        wait = self._last_call + self.min_interval - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_call = time.monotonic()
        sent = json.dumps([c.model_dump(mode="json", exclude_none=True) for c in llm_request.contents],
                          ensure_ascii=False)
        self.requests.append({
            "turn": self.turn,
            "contents": len(llm_request.contents),
            "function_responses": sent.count('"function_response"'),
            "mentions_prior_booking": bool(self.prior_booking_id) and self.prior_booking_id in sent,
        })
        return None

    async def after_model(self, callback_context, llm_response):
        parts = (llm_response.content.parts if llm_response.content else None) or []
        usage = llm_response.usage_metadata
        self.responses.append({
            "turn": self.turn,
            "model_version": llm_response.model_version,
            "function_calls": [p.function_call.name for p in parts if p.function_call],
            "text": "".join(p.text for p in parts if p.text and not getattr(p, "thought", False)),
            "prompt_tokens": (usage.prompt_token_count or 0) if usage else 0,
            "output_tokens": (usage.candidates_token_count or 0) if usage else 0,
            "error_code": llm_response.error_code,
        })
        return None


async def run_turn(runner: InMemoryRunner, session_id: str) -> dict:
    """Send BOOKING_REQUEST once and summarise the events ADK produced."""
    message = types.Content(role="user", parts=[types.Part.from_text(text=BOOKING_REQUEST)])
    invocation_id, tool_calls, tool_responses, texts = None, 0, 0, []
    async for event in runner.run_async(user_id=USER_ID, session_id=session_id, new_message=message):
        invocation_id = invocation_id or event.invocation_id
        for part in (event.content.parts if event.content else None) or []:
            if part.function_call and part.function_call.name == "reserve_room":
                tool_calls += 1
            if part.function_response and part.function_response.name == "reserve_room":
                tool_responses += 1
            if part.text and event.author != "user" and not getattr(part, "thought", False):
                texts.append(part.text)
    return {"invocation_id": invocation_id, "tool_calls": tool_calls, "tool_responses": tool_responses,
            "final_text": texts[-1] if texts else ""}


async def run_trial(condition: str, model: BaseLlm, min_interval: float) -> dict:
    bookings: dict[str, dict[str, str]] = {}
    agent = create_booking_agent(bookings, model)
    rec = Recorder(min_interval)
    agent.before_model_callback = rec.before_model
    agent.after_model_callback = rec.after_model

    def active_holds() -> int:
        return sum(1 for b in bookings.values()
                   if b["room"] == ROOM and b["time"] == TIME_SLOT and b["status"] == "held")

    async with InMemoryRunner(agent=agent, app_name=APP_NAME) as runner:
        session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)

        async def booking_id_in_session():
            s = await runner.session_service.get_session(app_name=APP_NAME, user_id=USER_ID,
                                                         session_id=session.id)
            return s.state.get("booking_id")

        rec.turn = "t1"
        t1 = await run_turn(runner, session.id)
        x = t1["invocation_id"]
        out = {"t1": t1, "holds_after_t1": active_holds(),
               "session_booking_id_after_t1": await booking_id_in_session() is not None}

        # the app's confirmation step fails in every condition
        if condition == "compensate":
            cancel_booking(bookings, x)
        if condition in ("rewind_only", "compensate"):
            await runner.rewind_async(user_id=USER_ID, session_id=session.id, rewind_before_invocation_id=x)
        out["holds_after_recovery"] = active_holds()
        out["session_booking_id_after_recovery"] = await booking_id_in_session() is not None

        rec.turn, rec.prior_booking_id = "t2", x
        out["t2"] = await run_turn(runner, session.id)
        out["holds_after_t2"] = active_holds()
        out["double_booked"] = out["holds_after_t2"] >= 2
        out["session_booking_id_after_t2"] = await booking_id_in_session() is not None

    t2_requests = [r for r in rec.requests if r["turn"] == "t2"]
    out["t2"]["first_prompt"] = t2_requests[0] if t2_requests else None
    out["llm_requests"] = rec.requests
    out["llm_responses"] = rec.responses
    out["llm_calls"] = len(rec.requests)
    out["prompt_tokens"] = sum(r["prompt_tokens"] for r in rec.responses)
    out["output_tokens"] = sum(r["output_tokens"] for r in rec.responses)
    out["model_versions"] = sorted({r["model_version"] for r in rec.responses if r["model_version"]})
    return out


def is_rate_limit(exc: BaseException) -> bool:
    text = f"{type(exc).__name__} {exc}"
    return "429" in text or "RESOURCE_EXHAUSTED" in text


def is_daily_quota(exc: BaseException) -> bool:
    text = str(exc)
    return is_rate_limit(exc) and ("PerDay" in text or "per day" in text.lower())


def schedule(trials: int, control_trials: int) -> list[tuple[str, int]]:
    """Interleave the conditions so time-of-day drift affects all of them alike."""
    order = []
    for i in range(max(trials, control_trials)):
        if i < control_trials:
            order.append(("no_rewind", i))
        if i < trials:
            order.append(("rewind_only", i))
            order.append(("compensate", i))
    return order


def make_model(name: str) -> BaseLlm:
    if name == "demo":
        return DemoModel()
    retry = types.HttpRetryOptions(attempts=6, initial_delay=5, max_delay=60, exp_base=2,
                                   http_status_codes=[429, 500, 502, 503, 504])
    return Gemini(model=name, retry_options=retry)


async def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default="gemini-flash-latest", help="Gemini model name, or 'demo' (no key)")
    p.add_argument("--trials", type=int, default=20, help="trials each for rewind_only and compensate")
    p.add_argument("--control-trials", type=int, default=10, help="trials for the no_rewind control")
    p.add_argument("--min-interval", type=float, default=None,
                   help="minimum seconds between LLM calls (default 0 for demo, 2 for Gemini)")
    p.add_argument("--out", type=Path, default=None, help="JSONL output (default experiments/results/<model>.jsonl)")
    p.add_argument("--trial-timeout", type=float, default=300.0,
                   help="seconds before a trial is abandoned and recorded as an error (guards hung connections)")
    args = p.parse_args()

    if args.model != "demo":
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        if not (os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")):
            sys.exit("No GOOGLE_API_KEY or GEMINI_API_KEY in the environment or in .env")
    min_interval = args.min_interval if args.min_interval is not None else (0.0 if args.model == "demo" else 2.0)
    out_path = args.out or ROOT / "experiments" / "results" / f"{args.model}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    done = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("status") == "ok":
                done.add((r["condition"], r["trial"]))
    plan = [(c, i) for c, i in schedule(args.trials, args.control_trials) if (c, i) not in done]
    versions = {k: metadata.version(k) for k in ("google-adk", "google-genai")}
    print(f"model={args.model}  planned={len(plan)}  already done={len(done)}  out={out_path}")

    model = make_model(args.model)
    consecutive_errors = 0
    with out_path.open("a", encoding="utf-8") as f:
        for n, (condition, trial) in enumerate(plan, 1):
            started = datetime.now(timezone.utc).isoformat(timespec="seconds")
            t0 = time.monotonic()
            base = {"condition": condition, "trial": trial, "model": args.model, "started": started,
                    "versions": versions, "python": sys.version.split()[0]}
            try:
                result = await asyncio.wait_for(run_trial(condition, model, min_interval), args.trial_timeout)
                record = {**base, "status": "ok", **result}
            except Exception as exc:  # recorded, never silently dropped
                detail = str(exc)[:500] or f"no response within {args.trial_timeout:.0f}s"
                record = {**base, "status": "error", "error": f"{type(exc).__name__}: {detail}"}
                if is_daily_quota(exc):
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                    raise QuotaExhausted("daily quota reached; rerun later to resume") from exc
            record["duration_s"] = round(time.monotonic() - t0, 2)
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            if record["status"] == "ok":
                print(f"[{n:>3}/{len(plan)}] {condition:<11} #{trial:<2} t1 calls={record['t1']['tool_calls']} "
                      f"holds {record['holds_after_t1']}->{record['holds_after_recovery']}->"
                      f"{record['holds_after_t2']}  t2 prompt={record['t2']['first_prompt']['contents'] if record['t2']['first_prompt'] else '-'} "
                      f"double={record['double_booked']}  {record['duration_s']}s")
                consecutive_errors = 0
            else:
                print(f"[{n:>3}/{len(plan)}] {condition:<11} #{trial:<2} ERROR {record['error'][:160]}")
                consecutive_errors += 1
                if consecutive_errors >= 3:
                    sys.exit("3 errors in a row; stopping. Rerun the same command to resume.")


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)  # progress shows up live when redirected to a log
    try:
        asyncio.run(main())
    except QuotaExhausted as e:
        sys.exit(str(e))
