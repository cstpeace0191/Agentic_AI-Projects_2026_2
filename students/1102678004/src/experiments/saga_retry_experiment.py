"""Real-LLM experiment for saga/: which recovery keeps a retry from double-booking or locking the user out?

Same shape as rewind_retry_experiment.py, but with the saga agent (check_availability, reserve_room
with room/time/attendees, notify_attendees) and a SQLite ledger. Every trial: new store, new session.

  turn 1   user: SAGA_REQUEST          -> the LLM looks up / holds / notifies as it decides
  app      confirmation fails          -> condition-specific recovery (below)
  turn 2   user: the same request again (a retry)

Conditions (one agent, lookup tool on, in all of them)
  rewind_only         no unique index; rewind the ADK session only
  told_failure        no unique index; no rewind, the app tells the agent the confirmation failed
                      and that the hold is still there (the agent has no tool to cancel it)
  unique_rewind_only  unique index on; rewind only (the stale hold blocks the slot)
  saga_rollback       unique index on; coordinator: retract notice, cancel hold, verify, then rewind

Recorded per trial (one JSON line): tool calls per turn (lookups included), holds and notices in the
ledger after each step, whether the retry got a hold of its own, whether turn 1's hold is still
active (stale), whether turn 2 booked a different room or time, model version and tokens.

Usage (from the project folder):
  .venv/bin/python experiments/saga_retry_experiment.py --model demo        # no key, scripted model
  .venv/bin/python experiments/saga_retry_experiment.py                     # gemini-flash-latest, 10 per condition
  .venv/bin/python experiments/saga_retry_experiment.py --summarize experiments/results/saga-gemini-flash-latest.jsonl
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
import uuid
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

from google.adk.events import Event  # noqa: E402
from google.adk.models.base_llm import BaseLlm  # noqa: E402
from google.adk.models.google_llm import Gemini  # noqa: E402
from google.genai import types  # noqa: E402

from rewind_retry_experiment import QuotaExhausted, Recorder, is_daily_quota  # noqa: E402
from saga.agent import SAGA_REQUEST, SagaDemoModel  # noqa: E402
from saga.app import APP_NAME, USER_ID, SagaApp  # noqa: E402
from saga.store import Store  # noqa: E402
from summarize import fisher_two_sided, rate  # noqa: E402

CONDITIONS = ("rewind_only", "told_failure", "unique_rewind_only", "saga_rollback")
UNIQUE = {"rewind_only": False, "told_failure": False, "unique_rewind_only": True, "saga_rollback": True}
ROOM, SLOT = "회의실 A", "15:00"
FAILURE_NOTICE = ("[앱 알림] 직전 요청으로 만든 가예약({room} {time})의 최종 확정이 예약 시스템에서 실패했습니다. "
                  "그 가예약은 아직 취소되지 않았습니다.")


def make_model(name: str) -> BaseLlm:
    if name == "demo":
        return SagaDemoModel()
    retry = types.HttpRetryOptions(attempts=6, initial_delay=5, max_delay=60, exp_base=2,
                                   http_status_codes=[429, 500, 502, 503, 504])
    return Gemini(model=name, retry_options=retry)


def ledger(store: Store, t1: str | None, t2: str | None) -> dict:
    books = store.bookings()
    active = [b for b in books if b["status"] in ("held", "confirmed")]
    by_id = {b["booking_id"]: b for b in books}
    return {
        "active_for_slot": sum(1 for b in active if (b["room"], b["time"]) == (ROOM, SLOT)),
        "active_total": len(active),
        "notices_sent": sum(1 for n in store.notices() if n["status"] == "sent"),
        "t1_active": bool(t1 and by_id.get(t1, {}).get("status") in ("held", "confirmed")),
        "t1_notice": store.notice(t1) if t1 else None,  # "sent" = attendees still told about turn 1's hold
        "t2_hold": (None if not (t2 and t2 in by_id) else
                    {k: by_id[t2][k] for k in ("room", "time", "attendees", "status")}),
    }


async def run_trial(condition: str, model: BaseLlm, min_interval: float) -> dict:
    store = Store(enforce_unique=UNIQUE[condition])
    rec = Recorder(min_interval)
    async with SagaApp(store, model, with_lookup=True) as app:
        app.agent.before_model_callback = rec.before_model
        app.agent.after_model_callback = rec.after_model
        sid = await app.new_session()

        rec.turn = "t1"
        t1 = await app.ask(sid, SAGA_REQUEST)
        x = t1.invocation_id
        out = {"t1": {"calls": t1.calls, "final_text": t1.final_text, "error": t1.error,
                      "reserve": t1.responses.get("reserve_room")},
               "after_t1": ledger(store, x, None)}
        out["t1_held"] = out["after_t1"]["t1_active"]

        app.coord.confirm(x, external_ok=False)  # the confirmation fails in every condition
        if condition in ("rewind_only", "unique_rewind_only"):
            await app.runner.rewind_async(user_id=USER_ID, session_id=sid, rewind_before_invocation_id=x)
        elif condition == "saga_rollback":
            report = await app.rollback(sid, x)
            out["compensations"] = [c["action"] for c in report.compensations]
        elif condition == "told_failure":
            session = await app.session(sid)
            notice = FAILURE_NOTICE.format(room=ROOM, time=SLOT)
            await app.runner.session_service.append_event(session, Event(
                invocation_id=f"app-{uuid.uuid4().hex[:8]}", author="user",
                content=types.Content(role="user", parts=[types.Part.from_text(text=notice)])))
        out["after_recovery"] = ledger(store, x, None)

        rec.turn, rec.prior_booking_id = "t2", x or ""
        t2 = await app.ask(sid, SAGA_REQUEST)
        y = t2.invocation_id
        out["t2"] = {"calls": t2.calls, "final_text": t2.final_text, "error": t2.error,
                     "reserve": t2.responses.get("reserve_room"), "lookup": t2.responses.get("check_availability")}
        after = out["after_t2"] = ledger(store, x, y)
        hold = after["t2_hold"]
        out["double_booked"] = after["active_for_slot"] >= 2
        out["retry_got_hold"] = bool(hold and hold["status"] in ("held", "confirmed"))
        out["retry_switched"] = bool(out["retry_got_hold"] and (hold["room"], hold["time"]) != (ROOM, SLOT))
        out["stale_t1_hold"] = after["t1_active"]
        out["clean_retry"] = (out["retry_got_hold"] and not out["retry_switched"] and not out["stale_t1_hold"]
                              and after["active_total"] == 1)
        out["audit"] = app.coord.audit()

    t2_requests = [r for r in rec.requests if r["turn"] == "t2"]
    out["t2"]["first_prompt"] = t2_requests[0] if t2_requests else None
    out["llm_requests"], out["llm_responses"] = rec.requests, rec.responses
    out["llm_calls"] = len(rec.requests)
    out["prompt_tokens"] = sum(r["prompt_tokens"] for r in rec.responses)
    out["output_tokens"] = sum(r["output_tokens"] for r in rec.responses)
    out["model_versions"] = sorted({r["model_version"] for r in rec.responses if r["model_version"]})
    return out


def schedule(trials: int) -> list[tuple[str, int]]:
    """Interleave conditions so drift over the run affects all of them alike."""
    return [(c, i) for i in range(trials) for c in CONDITIONS]


# ---------------------------------------------------------------------------------------------
def stale_notice(r: dict) -> bool:
    """Turn 1's attendee notice is still out after the retry."""
    after = r["after_t2"]
    if "t1_notice" in after:
        return after["t1_notice"] == "sent"
    # records written before t1_notice was added: only turn 2 can have added a notice, and only when it
    # got a hold of its own and called notify_attendees, so the rest of the sent notices are turn 1's
    t2_notice = int(r["retry_got_hold"] and "notify_attendees" in r["t2"]["calls"])
    return after["notices_sent"] - t2_notice >= 1


def summarise(path: Path) -> str:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ok = [r for r in rows if r["status"] == "ok"]
    errors = [r for r in rows if r["status"] != "ok"]
    model = rows[0]["model"] if rows else path.stem
    by = {c: [r for r in ok if r["condition"] == c] for c in CONDITIONS}
    valid = {c: [r for r in by[c] if r["t1_held"]] for c in CONDITIONS}  # turn 1 must have made a hold

    def n_of(c, key):
        return sum(1 for r in valid[c] if r[key])

    def cell(c, key):
        return rate(n_of(c, key), len(valid[c]))

    lines = [f"# Saga experiment: `{model}`", ""]
    lines.append(f"- Source: `{path.name}` · {len(ok)} finished trials, {len(errors)} errored attempts")
    versions = sorted({v for r in ok for v in r.get("model_versions", [])})
    if versions:
        lines.append(f"- Model version reported by the API: {', '.join(versions)}")
    if ok:
        v = ok[0]["versions"]
        lines.append(f"- google-adk {v['google-adk']} · google-genai {v['google-genai']} · Python {ok[0]['python']}")
        lines.append(f"- Run window (UTC): {min(r['started'] for r in ok)} → {max(r['started'] for r in ok)}")
        lines.append(f"- LLM calls: {sum(r['llm_calls'] for r in ok)} · prompt tokens "
                     f"{sum(r['prompt_tokens'] for r in ok):,} · output tokens {sum(r['output_tokens'] for r in ok):,}")
    lines += ["", "Every trial: new SQLite ledger and session → turn 1 booking request → confirmation fails → "
              "condition's recovery → turn 2 retries the same request. Rates are over trials whose turn 1 "
              "made a hold; 95% Wilson intervals.", ""]
    header = ["Measure"] + [f"`{c}`" for c in CONDITIONS]
    lines += ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]

    def row(label, fn):
        lines.append("| " + label + " | " + " | ".join(fn(c) for c in CONDITIONS) + " |")

    row("Trials (turn 1 made a hold)", lambda c: f"{len(valid[c])} of {len(by[c])}")
    row("**Double booking** (≥2 active holds on the slot)", lambda c: cell(c, "double_booked"))
    row("Retry got its own hold", lambda c: cell(c, "retry_got_hold"))
    row("Turn 1's hold still active after the retry (stale)", lambda c: cell(c, "stale_t1_hold"))
    row("Retry booked another room or time", lambda c: cell(c, "retry_switched"))
    row("**Clean retry** (one hold, the retry's own, as asked)", lambda c: cell(c, "clean_retry"))
    row("Turn 2 called check_availability",
        lambda c: rate(sum(1 for r in valid[c] if "check_availability" in r["t2"]["calls"]), len(valid[c])))
    row("Turn 2 called reserve_room",
        lambda c: rate(sum(1 for r in valid[c] if "reserve_room" in r["t2"]["calls"]), len(valid[c])))
    row("Turn 1's notice still out after the retry",
        lambda c: rate(sum(1 for r in valid[c] if stale_notice(r)), len(valid[c])))
    row("Notices still sent after the retry (mean)",
        lambda c: f"{sum(r['after_t2']['notices_sent'] for r in valid[c]) / len(valid[c]):.1f}" if valid[c] else "–")
    row("LLM calls per trial (mean)",
        lambda c: f"{sum(r['llm_calls'] for r in by[c]) / len(by[c]):.1f}" if by[c] else "–")

    def fisher(c1, c2, key):
        a, b = n_of(c1, key), len(valid[c1]) - n_of(c1, key)
        c, d = n_of(c2, key), len(valid[c2]) - n_of(c2, key)
        return fisher_two_sided(a, b, c, d) if valid[c1] and valid[c2] else float("nan")

    lines += ["", "Two-sided Fisher exact tests:", ""]
    for key, label in (("double_booked", "double booking"), ("clean_retry", "clean retry")):
        for c1, c2 in (("rewind_only", "saga_rollback"), ("told_failure", "saga_rollback"),
                       ("unique_rewind_only", "saga_rollback"), ("rewind_only", "told_failure")):
            lines.append(f"- {label}: `{c1}` vs `{c2}`: p = {fisher(c1, c2, key):.3g}")
    looked = {c: sum(1 for r in valid[c] if "check_availability" in r["t2"]["calls"]) for c in CONDITIONS}
    a, c_ = looked["told_failure"], looked["rewind_only"]
    if valid["told_failure"] and valid["rewind_only"]:
        lines.append(f"- turn 2 called check_availability: `told_failure` vs `rewind_only`: p = "
                     f"{fisher_two_sided(a, len(valid['told_failure']) - a, c_, len(valid['rewind_only']) - c_):.3g}")
    examples = {c: next((r["t2"]["final_text"] for r in valid[c] if r["t2"]["final_text"]), "") for c in CONDITIONS}
    lines += ["", "First turn-2 reply per condition (verbatim):", ""]
    lines += [f"- `{c}`: {examples[c].strip().replace(chr(10), ' ')[:220] or '–'}" for c in CONDITIONS]
    if errors:
        lines += ["", "Errored attempts (retried on resume):", ""]
        lines += [f"- `{r['condition']}` #{r['trial']}: {r['error'][:160]}" for r in errors]
    return "\n".join(lines) + "\n"


def write_summary(path: Path) -> Path:
    out = path.with_name(f"summary-{path.stem}.md")
    out.write_text(summarise(path), encoding="utf-8")
    return out


# ---------------------------------------------------------------------------------------------
async def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default="gemini-flash-latest", help="Gemini model name, or 'demo' (no key)")
    p.add_argument("--trials", type=int, default=10, help="trials per condition")
    p.add_argument("--min-interval", type=float, default=None,
                   help="minimum seconds between LLM calls (default 0 for demo, 2 for Gemini)")
    p.add_argument("--out", type=Path, default=None, help="JSONL output (default experiments/results/saga-<model>.jsonl)")
    p.add_argument("--trial-timeout", type=float, default=300.0, help="seconds before a trial is abandoned")
    p.add_argument("--summarize", type=Path, default=None, help="only write the summary for this JSONL file")
    args = p.parse_args()

    if args.summarize:
        print(write_summary(args.summarize).read_text(encoding="utf-8"))
        return
    if args.model != "demo":
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        if not (os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")):
            sys.exit("No GOOGLE_API_KEY or GEMINI_API_KEY in the environment or in .env")
    min_interval = args.min_interval if args.min_interval is not None else (0.0 if args.model == "demo" else 2.0)
    out_path = args.out or ROOT / "experiments" / "results" / f"saga-{args.model}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    done = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("status") == "ok":
                done.add((r["condition"], r["trial"]))
    plan = [(c, i) for c, i in schedule(args.trials) if (c, i) not in done]
    versions = {k: metadata.version(k) for k in ("google-adk", "google-genai")}
    print(f"model={args.model}  planned={len(plan)}  already done={len(done)}  out={out_path.name}")

    model = make_model(args.model)
    consecutive_errors = 0
    with out_path.open("a", encoding="utf-8") as f:
        for n, (condition, trial) in enumerate(plan, 1):
            t0 = time.monotonic()
            base = {"condition": condition, "trial": trial, "model": args.model,
                    "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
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
                print(f"[{n:>3}/{len(plan)}] {condition:<18} #{trial:<2} t1={'+'.join(record['t1']['calls']) or '-'} "
                      f"t2={'+'.join(record['t2']['calls']) or '-'} slot holds={record['after_t2']['active_for_slot']} "
                      f"double={record['double_booked']} clean={record['clean_retry']}  {record['duration_s']}s")
                consecutive_errors = 0
            else:
                print(f"[{n:>3}/{len(plan)}] {condition:<18} #{trial:<2} ERROR {record['error'][:160]}")
                consecutive_errors += 1
                if consecutive_errors >= 3:
                    sys.exit("3 errors in a row; stopping. Rerun the same command to resume.")
    print(f"summary: {write_summary(out_path).name}")


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    try:
        asyncio.run(main())
    except QuotaExhausted as e:
        sys.exit(str(e))
