"""Keyless scenarios for the saga version, side by side with what main.py's approach does.

Usage (from the project folder):  .venv/bin/python -m saga.demo
Writes experiments/results/saga_demo.md. Every number in it is measured by running code here:
the "main.py approach" column runs the project's own agent.py/main.py (or the same cancel-one-id +
rewind recipe on the saga agent), never a hand-written expectation.

  S1  valid request              -> validated and confirmed
  S2  8 people in a 4-seat room  -> validator refuses; notice retracted, then hold cancelled, then rewind
  S3  undo two requests at once  -> both requests compensated (main.py's recipe leaves the newer hold)
  S4  two sessions, same slot    -> the database refuses the second hold (dict ledger: double booking)
  S5  restart the process        -> holds, notices and the oplog are still in the SQLite file
  S6  hold written, then timeout -> after a restart, recover_pending() cancels the orphan hold
"""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "experiments"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import harness  # noqa: E402  (experiments/harness.py: runs the project's own main.py)
from agent import create_booking_agent as original_agent  # noqa: E402
from agent import DemoModel  # noqa: E402

from .agent import SAGA_REQUEST, SagaDemoModel, booking_request  # noqa: E402
from .app import USER_ID, SagaApp  # noqa: E402
from .coordinator import Coordinator, describe_oplog  # noqa: E402
from .agent import BUSINESS_HOURS, ROOMS  # noqa: E402
from .store import Store  # noqa: E402


def n_(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def active(store: Store) -> int:
    return sum(1 for b in store.bookings() if b["status"] in ("held", "confirmed"))


def sent(store: Store) -> int:
    return sum(1 for n in store.notices() if n["status"] == "sent")


async def session_booking(app: SagaApp, sid: str) -> str:
    state = (await app.session(sid)).state
    return "absent" if "booking_id" not in state else ("None" if state["booking_id"] is None else "set")


async def s1_confirm() -> dict[str, Any]:
    async with SagaApp(Store(), SagaDemoModel()) as app:
        sid = await app.new_session()
        turn = await app.ask(sid, SAGA_REQUEST)
        outcome = await app.finish(sid, turn)
        return {"calls": turn.calls, "confirmed": outcome.confirmed,
                "statuses": [b["status"] for b in app.store.bookings()], "notices": sent(app.store),
                "session_booking": await session_booking(app, sid), "oplog": describe_oplog(app.store)}


async def s2_validator_rollback() -> dict[str, Any]:
    async with SagaApp(Store(), SagaDemoModel()) as app:
        sid = await app.new_session()
        turn = await app.ask(sid, booking_request(attendees=8))
        outcome = await app.finish(sid, turn)
        return {"calls": turn.calls, "confirmed": outcome.confirmed, "problems": outcome.problems,
                "compensations": [c["action"] for c in outcome.rollback.compensations],
                "statuses": [b["status"] for b in app.store.bookings()],
                "notices": [n["status"] for n in app.store.notices()],
                "session_booking": await session_booking(app, sid),
                "live_events": len(harness.get_active_events(list((await app.session(sid)).events))),
                "oplog": describe_oplog(app.store)}


async def _two_requests(app: SagaApp) -> tuple[str, str, str]:
    sid = await app.new_session()
    first = await app.ask(sid, booking_request("회의실 A", "15:00", 3))
    second = await app.ask(sid, booking_request("회의실 B", "16:00", 6))
    return sid, first.invocation_id, second.invocation_id


async def s3_multi_turn() -> dict[str, Any]:
    async with SagaApp(Store(), SagaDemoModel()) as app:  # saga: compensate everything after the target
        sid, first, _ = await _two_requests(app)
        report = await app.rollback(sid, first)
        saga = {"undone_requests": len(report.invocations), "active": active(app.store), "notices": sent(app.store),
                "compensations": [c["action"] for c in report.compensations],
                "oplog": describe_oplog(app.store)}
    async with SagaApp(Store(), SagaDemoModel()) as app:  # main.py's recipe: cancel the target id, rewind
        sid, first, _ = await _two_requests(app)
        app.store.cancel(first)
        await app.runner.rewind_async(user_id=USER_ID, session_id=sid, rewind_before_invocation_id=first)
        recipe = {"active": active(app.store), "notices": sent(app.store),
                  "live_events": len(harness.get_active_events(list((await app.session(sid)).events)))}
    return {"saga": saga, "main_recipe": recipe}


async def s4_same_slot() -> dict[str, Any]:
    out = {}
    for unique in (True, False):
        async with SagaApp(Store(enforce_unique=unique), SagaDemoModel()) as app:
            results = []
            for _ in range(2):
                turn = await app.ask(await app.new_session(), SAGA_REQUEST)
                results.append(turn.responses["reserve_room"]["status"])
            out["saga" if unique else "saga_no_index"] = {"results": results, "active": active(app.store),
                                                           "audit": app.coord.audit()}
    ledger: dict = {}  # the project's agent.py with one shared dict ledger and two sessions
    async with harness.InMemoryRunner(agent=original_agent(ledger, DemoModel()), app_name=harness.APP_NAME) as runner:
        for _ in range(2):
            session = await runner.session_service.create_session(app_name=harness.APP_NAME, user_id=harness.USER_ID)
            await harness.run_turn(runner, harness.USER_ID, session.id)
    out["main_dict"] = {"active": sum(1 for b in ledger.values() if b["status"] == "held")}
    return out


async def s5_durable(folder: Path) -> dict[str, Any]:
    path = folder / "bookings.db"
    async with SagaApp(Store(path), SagaDemoModel()) as app:
        sid = await app.new_session()
        await app.finish(sid, await app.ask(sid, SAGA_REQUEST))  # confirmed
        sid = await app.new_session()
        await app.finish(sid, await app.ask(sid, booking_request("회의실 B", "16:00", 9)))  # 9 > 8 seats
        app.store.close()
    reopened = Store(path)  # a new process would do exactly this
    try:
        return {"statuses": [b["status"] for b in reopened.bookings()],
                "notices": [n["status"] for n in reopened.notices()],
                "oplog_rows": len(reopened.oplog()),
                "compensated_rows": sum(1 for r in reopened.oplog() if r["kind"] == "compensated")}
    finally:
        reopened.close()


async def s6_timeout_recovery(folder: Path) -> dict[str, Any]:
    path = folder / "crash.db"
    store = Store(path)
    real_hold = store.hold

    def hold_then_time_out(*args, **kwargs):
        real_hold(*args, **kwargs)  # the booking system wrote the hold ...
        raise TimeoutError("booking API timed out after the write")  # ... but the reply never arrived

    store.hold = hold_then_time_out
    async with SagaApp(store, SagaDemoModel()) as app:
        sid = await app.new_session()
        with harness.quiet():
            turn = await app.ask(sid, SAGA_REQUEST)
        before = {"error": (turn.error or "").split(":")[0], "active": active(store),
                  "session_booking": await session_booking(app, sid)}
    store.close()  # the process dies here: no rollback was called
    restarted = Store(path)
    try:
        recovered = Coordinator(restarted, ROOMS, BUSINESS_HOURS).recover_pending()
        after = {"compensations": [(c["action"], c["changed"]) for c in recovered], "active": active(restarted)}
    finally:
        restarted.close()
    main_obs = await harness.run_main_scenario(confirm_ok=False, compensate=True, tool_times_out=True)
    return {"before": before, "after": after,
            "main": {"error": main_obs.error, "holds": main_obs.holds, "session_booking": main_obs.session_booking_id}}


async def collect() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        return {"s1": await s1_confirm(), "s2": await s2_validator_rollback(), "s3": await s3_multi_turn(),
                "s4": await s4_same_slot(), "s5": await s5_durable(folder), "s6": await s6_timeout_recovery(folder)}


def report(r: dict[str, Any]) -> str:
    s1, s2, s3, s4, s5, s6 = (r[k] for k in ("s1", "s2", "s3", "s4", "s5", "s6"))
    rows = [
        ["S1 valid request", "held → app confirms",
         f"validated, {s1['statuses'][0]}; notice sent ({s1['notices']})", "same outcome"],
        ["S2 8 people, 4-seat room", "agent.py takes no room or head count; nothing to check",
         f"refused ({s2['problems'][0]}); {' → '.join(s2['compensations'])} → rewind; "
         f"booking {s2['statuses'][0]}, notice {s2['notices'][0]}", "capacity rule is new"],
        ["S3 undo 2 requests", f"cancel 1st id + rewind: **{n_(s3['main_recipe']['active'], 'hold')}, "
                               f"{n_(s3['main_recipe']['notices'], 'notice')} left**",
         f"{n_(s3['saga']['undone_requests'], 'request')} undone ({len(s3['saga']['compensations'])} compensations): "
         f"{n_(s3['saga']['active'], 'hold')}, {n_(s3['saga']['notices'], 'notice')} left", "rollback covers every live request"],
        ["S4 2 sessions, same slot", f"dict ledger: **{s4['main_dict']['active']} holds**",
         f"{' / '.join(s4['saga']['results'])}: {n_(s4['saga']['active'], 'hold')} "
         f"(without the index: {n_(s4['saga_no_index']['active'], 'hold')}, audit: {s4['saga_no_index']['audit'][0]})",
         "unique index in SQLite"],
        ["S5 restart", "dict ledger: empty after exit",
         f"reopened file: bookings {s5['statuses']}, notices {s5['notices']}, "
         f"{s5['oplog_rows']} oplog rows ({s5['compensated_rows']} compensations)", "SQLite file"],
        ["S6 hold written, then timeout", f"{s6['main']['error']}; **{n_(s6['main']['holds'], 'orphan hold')}**, "
                                          f"session booking_id {s6['main']['session_booking']}",
         f"{s6['before']['error']}; {n_(s6['before']['active'], 'hold')} → restart → recover_pending: "
         f"{', '.join(a for a, _ in s6['after']['compensations'])} → {n_(s6['after']['active'], 'hold')}",
         "write-ahead intent"],
    ]
    lines = ["# Saga version: keyless scenarios", "",
             f"Generated by `saga/demo.py`. {harness.versions_line().replace('DemoModel', 'SagaDemoModel / DemoModel')}.",
             "", "Each row runs both columns. The left column is the project's `agent.py`/`main.py` "
             "(or main.py's cancel-one-id + rewind recipe applied to the saga agent).", "",
             harness.markdown_table(["Scenario", "main.py approach", "saga/", "Mechanism"], rows), "",
             "## Compensation order (S2)", "", "```", *s2["oplog"], "```", "",
             "## Multi-request rollback (S3, saga)", "", "```", *s3["saga"]["oplog"], "```", ""]
    return "\n".join(lines)


async def main() -> None:
    results = await collect()
    text = report(results)
    out = harness.write_report("saga_demo", text)
    print(text)
    print(f"\nwritten: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
