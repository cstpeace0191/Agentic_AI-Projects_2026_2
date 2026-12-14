"""Slide 10 evidence: inject one fault at a time into the booking flow and record the outcome.

Rows 1, 2 and 4 run the real main.run_scenario (failure branch: cancel, then rewind) with one
step made to fail. Row 3 runs the opposite order (rewind, then cancel), which main.py does not
use, to show why the order matters. Row 5 sends the same request from two sessions that share
one ledger. Two retry-safety checks follow. The files on disk are never changed.

Usage (from the project folder, no API key needed):
    .venv/bin/python experiments/fault_injection.py
Writes experiments/results/fault_injection.md and prints the same tables.
"""
from __future__ import annotations

import asyncio

from harness import (APP_NAME, USER_ID, DemoModel, InjectedFault, InMemoryRunner, create_booking_agent,
                     markdown_table, observe, run_main_scenario, run_turn, versions_line, write_report)

import main  # noqa: E402  (importable once harness has put the project folder on sys.path)
from agent import ROOM, TIME_SLOT  # noqa: E402


async def cancel_raises():
    return await run_main_scenario(confirm_ok=False, compensate=True, cancel_raises=True)


async def rewind_raises_after_cancel():
    return await run_main_scenario(confirm_ok=False, compensate=True, rewind_raises=True)


def failing_cancel(bookings, booking_id):
    """Stands in for cancel_booking when the booking API is down: raises before releasing the hold."""
    raise InjectedFault("cancel_booking failed")


async def reversed_order_cancel_fails():
    """Rewind first, then cancel, and the cancel fails (the order main.py avoids)."""
    bookings: dict = {}
    async with InMemoryRunner(agent=create_booking_agent(bookings, DemoModel()), app_name=APP_NAME) as runner:
        session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
        booking_id = await run_turn(runner, USER_ID, session.id)
        await runner.rewind_async(user_id=USER_ID, session_id=session.id, rewind_before_invocation_id=booking_id)
        error = None
        try:
            failing_cancel(bookings, booking_id)
        except InjectedFault as exc:
            error = exc
        session = await runner.session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=session.id)
        return observe(session, bookings, booking_id, error, ["rewind", "cancel"])


async def tool_writes_then_times_out():
    return await run_main_scenario(confirm_ok=False, compensate=True, tool_times_out=True)


async def two_requests_same_slot():
    """Two users ask for Room A at 15:00; both sessions share one ledger. No failure at all."""
    bookings: dict = {}
    async with InMemoryRunner(agent=create_booking_agent(bookings, DemoModel()), app_name=APP_NAME) as runner:
        for user in ("user_a", "user_b"):
            session = await runner.session_service.create_session(app_name=APP_NAME, user_id=user)
            await run_turn(runner, user, session.id)
    return bookings


async def repeated_cancel_is_safe():
    bookings: dict = {}
    async with InMemoryRunner(agent=create_booking_agent(bookings, DemoModel()), app_name=APP_NAME) as runner:
        session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
        booking_id = await run_turn(runner, USER_ID, session.id)
    main.cancel_booking(bookings, booking_id)
    main.cancel_booking(bookings, booking_id)  # second call: pop(id, None) must not raise
    return len(bookings)


async def repeated_rewind_is_safe():
    bookings: dict = {}
    async with InMemoryRunner(agent=create_booking_agent(bookings, DemoModel()), app_name=APP_NAME) as runner:
        session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
        booking_id = await run_turn(runner, USER_ID, session.id)
        counts = []
        for _ in range(2):
            await runner.rewind_async(user_id=USER_ID, session_id=session.id, rewind_before_invocation_id=booking_id)
            s = await runner.session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=session.id)
            obs = observe(s, bookings, booking_id)
            counts.append((obs.events_stored, obs.events_live, obs.session_booking_id))
    return counts


async def collect() -> dict:
    return {
        "cancel_raises": await cancel_raises(),
        "rewind_raises": await rewind_raises_after_cancel(),
        "reversed": await reversed_order_cancel_fails(),
        "timeout": await tool_writes_then_times_out(),
        "two_requests": await two_requests_same_slot(),
        "cancel_twice": await repeated_cancel_is_safe(),
        "rewind_twice": await repeated_rewind_is_safe(),
    }


def _ledger(statuses) -> str:
    return " + ".join(statuses) if statuses else "empty"


def report(r: dict) -> str:
    rows = []
    spec = [  # key, label, slide 10 says (session, ledger, result)
        ("cancel_raises", "Cancel raises (main.py order)", ("ID X", "held"), "consistent; run stops"),
        ("rewind_raises", "Rewind raises after cancel (main.py order)", ("ID X", "empty"), "dangling ID; room free"),
        ("reversed", "Reversed order, cancel fails", ("None", "held"), "orphan hold"),
        ("timeout", "Tool writes, then times out", ("no ID", "held"), "never cancelled"),
    ]
    session_word = {"X": "ID X", "None": "None", "absent": "no ID"}
    for key, label, (want_s, want_l), result in spec:
        obs = r[key]
        got_s, got_l = session_word.get(obs.session_booking_id, obs.session_booking_id), _ledger(obs.ledger)
        ok = "✓" if (got_s, got_l) == (want_s, want_l) else "✗"
        rows.append([label, got_s, got_l, obs.error or "—", " → ".join(obs.calls) or "—", result, ok])
    two = list(r["two_requests"].values())
    two_ok = "✓" if len(two) == 2 and {(b["room"], b["time"]) for b in two} == {(ROOM, TIME_SLOT)} else "✗"
    rows.append(["2 requests, same slot (2 sessions, 1 ledger)", "—", _ledger([b["status"] for b in two]), "—", "—",
                 "'held' is not a lock", two_ok])
    t1 = markdown_table(["Injected fault", "Session booking_id", "Ledger", "Error raised", "Recovery calls",
                         "Slide 10 result", "Matches slide 10"], rows)
    (s1, l1, i1), (s2, l2, i2) = r["rewind_twice"]
    t2 = markdown_table(["Retry-safety check", "Observed", "Safe"], [
        ["cancel_booking twice on the same id", f"no error · {r['cancel_twice']} holds left",
         "✓" if r["cancel_twice"] == 0 else "✗"],
        ["rewind_async twice to the same id", f"events stored {s1} → {s2}, live {l1} → {l2}, booking_id {i1} → {i2}",
         "✓" if (s2 == s1 + 1 and l1 == l2 and i1 == i2) else "✗"],
    ])
    return "\n".join([
        "# Fault injection (slide 10)",
        "",
        f"Generated by `experiments/fault_injection.py` · {versions_line()}",
        "",
        "Each row starts from a new session and an empty ledger, then makes exactly one step fail.",
        "Rows 1, 2 and 4 run the unmodified `main.run_scenario`; the fault is patched in at run time.",
        "",
        t1,
        "",
        t2,
        "",
        "- `ID X` = the session still holds the request's id; `None` = the key is kept with value None;",
        "  `no ID` = the key was never written (the tool's response event was never stored).",
        "",
    ])


if __name__ == "__main__":
    text = report(asyncio.run(collect()))
    path = write_report("fault_injection", text)
    print(text)
    print(f"(written to {path.relative_to(path.parents[2])})")
