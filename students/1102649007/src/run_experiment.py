"""Run the Plan-and-Solve workflow on a dataset sample with one model and trigger.

Safety rules for the free Gemini API key (see README.md, "Running"):
  - one request at a time, at most --rpm requests and --tpm tokens per minute;
  - a daily cap per model (--daily-cap), counted across runs in a call ledger
    and reset at midnight Pacific time, when the API quota resets;
  - a quota error (429) marks the current key as used up for the day; the run
    moves to the next key in KEYS, or stops if none is left;
  - a server error (500, 503) is retried at most twice, after 60 s and 120 s;
    with --server-errors tolerate, 3 retries, then the question is skipped
    for a later rerun, and 3 skips in a row cause a 30-minute pause;
  - --max-hours ends a long unattended run;
  - every answer is saved as soon as it arrives, and finished questions are
    skipped on a rerun, so no call is paid for twice;
  - --fake runs the whole pipeline on a fake model with no API calls.

Usage examples:
  .venv/bin/python run_experiment.py --fake --dataset gsm8k --trigger 201 --n 3
  .venv/bin/python run_experiment.py --model gemma-4-31b-it --dataset aqua --trigger 305 --n 20
"""

import argparse
import asyncio
import json
import os
import sys
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from pas import agent, data, keys, scoring

HERE = Path(__file__).resolve().parent
# API keys in order of use. The second key is used only when the first has
# reached its daily cap or returned a quota error that day (student's decision,
# 2026-11-15). Labels, never the keys themselves, go into the ledger.
# The keys come from GOOGLE_API_KEY and GOOGLE_API_KEY_2 (see pas/keys.py).
KEYS = [(label, keys.KEYS[label]) for label, _ in keys.KEY_VARS]
RUNS = HERE / "results" / "runs"
LEDGER = HERE / "results" / "call_ledger.jsonl"
PACIFIC = ZoneInfo("America/Los_Angeles")
KOREA = ZoneInfo("Asia/Seoul")
# After a quota error the key waits this long past the next midnight Pacific,
# because the quota did not seem to reset on time once it had been exceeded.
RESET_MARGIN_HOURS = 1


def resume_time() -> datetime:
    """Next midnight Pacific plus the margin: when a used-up key may be tried again."""
    now = datetime.now(PACIFIC)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight + timedelta(hours=RESET_MARGIN_HOURS)


class StopRun(Exception):
    """Raised to end the run cleanly: daily cap reached or quota error."""


class Limiter:
    """Paces model calls and records each one in the ledger.

    Attached to both agents as before/after model callbacks, so every model
    call, first or second, goes through it.
    """

    def __init__(self, model: str, rpm: float, tpm: int, daily_cap: int, fake: bool):
        self.model, self.rpm, self.tpm, self.daily_cap, self.fake = model, rpm, tpm, daily_cap, fake
        self.key = "key1"
        self.last_call = 0.0
        self.recent_tokens: deque[tuple[float, int]] = deque()
        self.calls_this_run = 0

    @staticmethod
    def quota_day() -> str:
        return datetime.now(PACIFIC).strftime("%Y-%m-%d")

    def _today(self, key: str) -> list[dict]:
        """Ledger lines for this model and key on the current quota day.

        Lines written before keys were tracked have no "key" field; they were key1.
        """
        if self.fake or not LEDGER.exists():
            return []
        day = self.quota_day()
        with LEDGER.open() as f:
            rows = [json.loads(line) for line in f]
        return [r for r in rows if r["model"] == self.model and r["quota_day"] == day
                and r.get("key", "key1") == key]

    def calls_today(self, key: str | None = None) -> int:
        return sum(1 for r in self._today(key or self.key) if r.get("event") != "quota_error")

    def remaining_today(self, key: str | None = None) -> int:
        rows = self._today(key or self.key)
        if any(r.get("event") == "quota_error" for r in rows):
            return 0
        if self._blocked_by_yesterday(key or self.key):
            return 0
        return self.daily_cap - sum(1 for r in rows if r.get("event") != "quota_error")

    def _blocked_by_yesterday(self, key: str) -> bool:
        """True during the margin hour after midnight if the key hit a quota error the day before."""
        if self.fake or not LEDGER.exists():
            return False
        now = datetime.now(PACIFIC)
        if now.hour >= RESET_MARGIN_HOURS:
            return False
        yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        with LEDGER.open() as f:
            return any((r := json.loads(line)).get("event") == "quota_error" and r["model"] == self.model
                       and r.get("key") == key and r["quota_day"] == yesterday for line in f)

    def mark_quota_error(self, message: str):
        record = {"time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "quota_day": self.quota_day(), "model": self.model, "key": self.key,
                  "event": "quota_error", "message": message[:300]}
        with LEDGER.open("a") as f:
            f.write(json.dumps(record) + "\n")

    async def before_model(self, callback_context, llm_request):
        if not self.fake and self.remaining_today() <= 0:
            raise StopRun(f"daily cap of {self.daily_cap} calls reached for {self.model}")
        if self.fake:
            return None
        # Requests per minute: keep a fixed gap between calls.
        wait = self.last_call + 60.0 / self.rpm - time.monotonic()
        # Tokens per minute: wait until the last minute's tokens leave room.
        now = time.monotonic()
        while self.recent_tokens and now - self.recent_tokens[0][0] > 60:
            self.recent_tokens.popleft()
        used = sum(t for _, t in self.recent_tokens)
        if used > self.tpm * 0.8 and self.recent_tokens:
            wait = max(wait, self.recent_tokens[0][0] + 60 - now)
        if wait > 0:
            await asyncio.sleep(wait)
        self.last_call = time.monotonic()
        return None

    async def after_model(self, callback_context, llm_response):
        self.calls_this_run += 1
        usage = llm_response.usage_metadata
        total = (usage.total_token_count or 0) if usage else 0
        self.recent_tokens.append((time.monotonic(), total))
        record = {
            "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "quota_day": self.quota_day(), "model": self.model, "key": self.key,
            "agent": callback_context.agent_name,
            "prompt_tokens": usage.prompt_token_count if usage else None,
            "output_tokens": usage.candidates_token_count if usage else None,
            "thinking_tokens": usage.thoughts_token_count if usage else None,
            "total_tokens": total,
            "finish_reason": str(llm_response.finish_reason) if llm_response.finish_reason else None,
            "error_code": llm_response.error_code,
        }
        callback_context.state[f"call_{callback_context.agent_name}"] = record
        if not self.fake:
            with LEDGER.open("a") as f:
                f.write(json.dumps(record) + "\n")
        return None


def is_quota_error(exc: BaseException) -> bool:
    text = f"{type(exc).__name__} {exc}"
    return getattr(exc, "code", None) == 429 or "RESOURCE_EXHAUSTED" in text or "429" in text


def is_server_error(exc: BaseException) -> bool:
    """A failure on Google's side (500 internal, 503 overloaded), not a quota error."""
    code = getattr(exc, "code", None)
    return isinstance(code, int) and 500 <= code < 600


# Pauses after a server error, per try of the same question. In "stop" mode the
# question gets 3 tries; in "tolerate" mode 4, then it is skipped (left for a rerun).
SERVER_PAUSES = {"stop": [60, 120], "tolerate": [120, 240, 360]}
SKIPS_BEFORE_LONG_PAUSE = 3   # tolerate mode: consecutive skipped questions
LONG_PAUSE = 30 * 60          # seconds


def generation_configs(args) -> tuple[types.GenerateContentConfig, types.GenerateContentConfig]:
    thinking = None
    if args.thinking_level != "default":
        thinking = types.ThinkingConfig(thinking_level=args.thinking_level)
    reason = types.GenerateContentConfig(temperature=0, max_output_tokens=args.max_reason_tokens,
                                         thinking_config=thinking)
    # The repository's answer step: 32 tokens, stop at a blank line.
    answer = types.GenerateContentConfig(temperature=0, max_output_tokens=args.max_answer_tokens,
                                         stop_sequences=["\n\n"], thinking_config=thinking)
    return reason, answer


def build_model(args, api_key: str | None):
    """A fresh model object, so that a key switch also gets a fresh API client."""
    if args.fake:
        from dryrun_fake import FakeLlm
        return FakeLlm()
    from google.adk.models import Gemini
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "FALSE"
    os.environ["GOOGLE_API_KEY"] = api_key
    return Gemini(model=args.model)


def next_key(limiter: Limiter):
    """The first key, in KEYS order, that has at least 2 calls left today."""
    for label, api_key in KEYS:
        if api_key and limiter.remaining_today(label) >= 2:
            return label, api_key
    return None


async def run(args):
    questions = data.load(args.dataset)
    if args.n:
        questions = data.sample(questions, args.n, args.seed)
    model_tag = "fake" if args.fake else args.model
    out_dir = RUNS / ("fake" if args.fake else "") / model_tag
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"-{args.tag}" if args.tag else ""
    out_file = out_dir / f"{args.dataset}-{args.trigger}-think_{args.thinking_level}{tag}.jsonl"
    done_ids = set()
    if out_file.exists():
        done_ids = {json.loads(line)["id"] for line in out_file.open()}
    todo = [q for q in questions if q["id"] not in done_ids]

    limiter = Limiter(model_tag, args.rpm, args.tpm, args.daily_cap, args.fake)
    reason_cfg, answer_cfg = generation_configs(args)
    sessions = InMemorySessionService()

    def make_runner(api_key):
        workflow = agent.build(build_model(args, api_key), reason_cfg, answer_cfg,
                               before_model=limiter.before_model, after_model=limiter.after_model)
        return Runner(agent=workflow, app_name="pas_batch", session_service=sessions)

    if args.fake:
        runner = make_runner(None)
    else:
        chosen = next_key(limiter)
        if chosen is None:
            r = resume_time()
            print(f"{model_tag}: every key has reached its daily cap or a quota error today; "
                  f"resume after {r.astimezone(KOREA):%Y-%m-%d %H:%M} KST")
            return 2
        limiter.key = chosen[0]
        runner = make_runner(chosen[1])

    print(f"{len(questions)} questions, {len(done_ids)} already done, {len(todo)} to run -> {out_file}")
    if not args.fake:
        print(f"{model_tag}: using {limiter.key}; calls today (Pacific) "
              + ", ".join(f"{label} {limiter.calls_today(label)}" for label, _ in KEYS)
              + f"; cap {args.daily_cap} per key")

    started, stop_reason = time.monotonic(), "finished"
    pauses = SERVER_PAUSES[args.server_errors]
    skipped, consecutive_skips = 0, 0
    for i, q in enumerate(todo, 1):
        if args.max_hours and time.monotonic() - started > args.max_hours * 3600:
            stop_reason = f"time limit of {args.max_hours} h reached"
            break
        if not args.fake and limiter.remaining_today() < 2:
            chosen = next_key(limiter)
            if chosen is None:
                stop_reason = "daily cap: fewer than 2 calls left today on every key"
                break
            print(f"  {limiter.key} reached its daily cap; switching to {chosen[0]}", flush=True)
            limiter.key = chosen[0]
            runner = make_runner(chosen[1])
        session = await sessions.create_session(
            app_name="pas_batch", user_id="batch",
            state={"trigger_id": args.trigger, "dataset": args.dataset})
        message = types.Content(role="user", parts=[types.Part(text=q["question"])])
        t0 = time.monotonic()
        error, server_failed = None, False
        for attempt in range(1, len(pauses) + 2):
            try:
                async for _ in runner.run_async(user_id="batch", session_id=session.id, new_message=message):
                    pass
                error = None
                break
            except StopRun as exc:
                error = str(exc)
                break
            except Exception as exc:
                error = f"{'QUOTA' if is_quota_error(exc) else 'ERROR'}: {type(exc).__name__}: {exc}"
                if is_quota_error(exc) and not args.fake:
                    limiter.mark_quota_error(str(exc))
                    chosen = next_key(limiter)
                    if chosen is None:
                        break
                    print(f"  quota error on {limiter.key}; switching to {chosen[0]}", flush=True)
                    limiter.key = chosen[0]
                    runner = make_runner(chosen[1])
                    session = await sessions.create_session(
                        app_name="pas_batch", user_id="batch",
                        state={"trigger_id": args.trigger, "dataset": args.dataset})
                    continue  # error stays set unless the retry succeeds
                # Only server errors (5xx) are retried, after a long pause.
                # Quota errors and all other errors end the run at once.
                if not is_server_error(exc):
                    break
                server_failed = True
                if attempt > len(pauses):
                    break
                wait = pauses[attempt - 1]
                print(f"  server error {exc.code}; waiting {wait} s, try {attempt + 1}/{len(pauses) + 1}",
                      flush=True)
                await asyncio.sleep(wait)
                session = await sessions.create_session(
                    app_name="pas_batch", user_id="batch",
                    state={"trigger_id": args.trigger, "dataset": args.dataset})
        if error and server_failed and args.server_errors == "tolerate":
            skipped += 1
            consecutive_skips += 1
            print(f"[{i}/{len(todo)}] {q['id']}: skipped after repeated server errors", flush=True)
            if consecutive_skips >= SKIPS_BEFORE_LONG_PAUSE:
                print(f"  {consecutive_skips} questions skipped in a row; pausing {LONG_PAUSE // 60} min",
                      flush=True)
                await asyncio.sleep(LONG_PAUSE)
                consecutive_skips = 0
            continue
        if error:
            stop_reason = error
            break
        consecutive_skips = 0
        state = (await sessions.get_session(app_name="pas_batch", user_id="batch",
                                            session_id=session.id)).state
        pred = state.get("pred")
        row = {
            "id": q["id"], "dataset": args.dataset, "trigger": args.trigger, "model": model_tag,
            "thinking_level": args.thinking_level, "gold": q["answer"], "pred": pred,
            "correct": scoring.is_correct(args.dataset, pred, q["answer"]),
            "answer_path": state.get("answer_path"), "reasoning": state.get("reasoning"),
            "answer_text": state.get("answer_text"),
            "call_reason": state.get("call_reason"), "call_answer": state.get("call_answer"),
            "seconds": round(time.monotonic() - t0, 2),
        }
        with out_file.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"[{i}/{len(todo)}] {q['id']}: pred={pred} gold={q['answer']} "
              f"{'OK' if row['correct'] else 'wrong'} via {row['answer_path']}", flush=True)

    rows = [json.loads(line) for line in out_file.open()] if out_file.exists() else []
    acc = 100 * sum(r["correct"] for r in rows) / len(rows) if rows else 0
    print(f"\nStopped: {stop_reason}; questions skipped on server errors: {skipped}")
    if "daily cap" in stop_reason or "QUOTA" in stop_reason:
        r = resume_time()
        print(f"Resume after {r.astimezone(KOREA):%Y-%m-%d %H:%M} KST "
              f"({r:%H:%M} Pacific; quota resets at midnight Pacific, plus {RESET_MARGIN_HOURS} h margin)")
    print(f"Calls this run: {limiter.calls_this_run}; minutes: {(time.monotonic() - started) / 60:.1f}")
    print(f"File now holds {len(rows)} answers, accuracy {acc:.1f}%")
    return 0 if stop_reason == "finished" else 2


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model", help="Gemini API model name, for example gemma-4-31b-it")
    p.add_argument("--fake", action="store_true", help="use the fake model; no API calls")
    p.add_argument("--dataset", required=True, choices=["gsm8k", "aqua", "svamp"])
    p.add_argument("--trigger", required=True, choices=sorted(agent.TRIGGERS))
    p.add_argument("--n", type=int, default=0, help="sample size; 0 = whole dataset")
    p.add_argument("--seed", type=int, default=2026, help="seed of the fixed sample")
    p.add_argument("--rpm", type=float, required=False, default=None, help="requests per minute to use")
    p.add_argument("--tpm", type=int, default=12000, help="tokens per minute to stay under")
    p.add_argument("--daily-cap", type=int, default=None, help="model calls per Pacific day, across runs")
    p.add_argument("--thinking-level", default="default",
                   help="default (send nothing), or minimal/low/medium/high")
    p.add_argument("--server-errors", choices=["stop", "tolerate"], default="stop",
                   help="tolerate: skip a question after repeated 5xx errors and keep going")
    p.add_argument("--max-hours", type=float, default=0, help="stop the run after this many hours")
    p.add_argument("--tag", default="", help="suffix that keeps a probe or trial in its own results file")
    p.add_argument("--max-reason-tokens", type=int, default=2048)
    p.add_argument("--max-answer-tokens", type=int, default=32)
    args = p.parse_args()
    if not args.fake:
        if not args.model or args.rpm is None or args.daily_cap is None:
            p.error("a real run needs --model, --rpm and --daily-cap set explicitly")
    else:
        args.rpm = args.rpm or 1000
        args.daily_cap = args.daily_cap or 10**9
    sys.exit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
