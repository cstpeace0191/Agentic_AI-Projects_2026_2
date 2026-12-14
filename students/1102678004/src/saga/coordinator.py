"""Saga coordinator: write-ahead intents, a rule-based validator, compensation and rollback.

Each tool logs an *intent* before its side effect and *done* (or *failed*) after it. Undo is
driven by the intents, not by what the tool managed to return, so a step that wrote and then
crashed (the timeout case main.py cannot see) is still compensated. Compensations are
idempotent, so compensating a step that never wrote is harmless.

  COMPENSATION        reserve_room -> cancel the booking, notify_attendees -> retract the notice
  compensate(ids)     undo the steps of those invocations in reverse order of their intents
                      (newest invocation first; inside one, notice before booking); stops at the
                      first compensation that keeps failing, so nothing it depends on is undone
  validate(id)        rules checked before the app confirms (hold exists, every step finished,
                      capacity, hours, slot)
  audit()             store-wide invariants (one active booking per slot, no orphan notice)
  rollback(...)       compensate every live invocation from the target on, verify, then rewind ADK
  recover_pending()   after a crash: compensate intents that never reached done/compensated
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from google.adk.events._rewind_events import get_active_events  # ADK's own live-events filter

from .store import Store

COMPENSATION = {"reserve_room": "cancel_booking", "notify_attendees": "retract_notice"}
DEPENDS_ON = {"notify_attendees": "reserve_room"}  # a notice is about a booking: undo it first


class CompensationFailed(RuntimeError):
    """A compensation kept failing; the session is left as it is so it still matches reality."""


class RollbackRefused(RuntimeError):
    """The rollback target is not a live invocation of this session."""


@dataclass
class RollbackReport:
    invocations: list[str]
    compensations: list[dict[str, Any]] = field(default_factory=list)
    rewound: bool = False


def hhmm_minutes(value: str) -> int | None:
    try:
        hours, minutes = value.split(":")
        h, m = int(hours), int(minutes)
    except (AttributeError, ValueError):
        return None
    return h * 60 + m if 0 <= h < 24 and 0 <= m < 60 else None


class Coordinator:
    def __init__(self, store: Store, rooms: dict[str, int], hours: tuple[str, str] = ("09:00", "18:00"),
                 attempts: int = 3) -> None:
        self.store, self.rooms, self.hours, self.attempts = store, rooms, hours, attempts
        self._undo = {"reserve_room": store.cancel, "notify_attendees": store.retract_notice}

    # ---- write-ahead log, called by the tools ------------------------------------------------
    def begin(self, invocation_id: str, step: str, detail: Any = None) -> None:
        self.store.log(invocation_id, step, "intent", detail)

    def done(self, invocation_id: str, step: str, detail: Any = None) -> None:
        self.store.log(invocation_id, step, "done", detail)

    def failed(self, invocation_id: str, step: str, detail: Any = None) -> None:
        self.store.log(invocation_id, step, "failed", detail)

    # ---- compensation -------------------------------------------------------------------------
    def plan(self, invocation_ids: list[str]) -> list[tuple[str, str]]:
        """(invocation, step) pairs to undo: newest invocation first; inside one invocation, dependents
        (a notice) before what they depend on (its booking), otherwise reverse order of the intents."""
        wanted = set(invocation_ids)
        intents = [r for r in self.store.oplog() if r["kind"] == "intent" and r["invocation_id"] in wanted
                   and r["step"] in COMPENSATION]
        last_seq: dict[str, int] = {}
        steps: dict[str, dict[str, int]] = {}
        for r in intents:
            inv = r["invocation_id"]
            last_seq[inv] = max(last_seq.get(inv, 0), r["seq"])
            steps.setdefault(inv, {})[r["step"]] = r["seq"]
        order = []
        for inv in sorted(steps, key=lambda i: last_seq[i], reverse=True):
            ranked = sorted(steps[inv], key=lambda st: (st not in DEPENDS_ON, -steps[inv][st]))
            order += [(inv, st) for st in ranked]
        return order

    def compensate(self, invocation_ids: list[str]) -> list[dict[str, Any]]:
        """Run the plan. A compensation that still fails after `attempts` tries stops the run: the
        steps after it in the plan are older, and may be what the failed one depends on (a booking
        whose notice could not be retracted stays held). Calling again resumes, since every
        compensation is idempotent."""
        performed: list[dict[str, Any]] = []
        plan = self.plan(invocation_ids)
        for index, (inv, step) in enumerate(plan):
            action, error = COMPENSATION[step], None
            for attempt in range(1, self.attempts + 1):
                try:
                    changed = self._undo[step](inv)
                except Exception as exc:  # retried, then reported; never silently dropped
                    self.store.log(inv, action, "failed", {"attempt": attempt, "error": f"{type(exc).__name__}: {exc}"})
                    error = exc
                    continue
                self.store.log(inv, step, "compensated", {"action": action, "changed": changed})
                performed.append({"invocation_id": inv, "step": step, "action": action, "changed": changed})
                error = None
                break
            if error is not None:
                skipped = len(plan) - index - 1
                raise CompensationFailed(f"could not compensate: {action}({inv[:8]}); stopped with "
                                         f"{skipped} later step(s) not undone") from error
        return performed

    def leftovers(self, invocation_ids: list[str]) -> list[str]:
        """External effects of these invocations that are still in force (should be none after undo)."""
        out = []
        for inv in invocation_ids:
            booking = self.store.booking(inv)
            if booking and booking["status"] in ("held", "confirmed"):
                out.append(f"booking {inv[:8]} still {booking['status']}")
            if self.store.notice(inv) == "sent":
                out.append(f"notice {inv[:8]} still sent")
        return out

    def audit(self) -> list[str]:
        """Store-wide invariants: one active booking per slot, no notice outliving its booking."""
        out = []
        for room, slot, n in self.store.crowded_slots():
            out.append(f"{n} active bookings for {room} {slot}")
        for n in self.store.notices():
            booking = self.store.booking(n["booking_id"])
            if n["status"] == "sent" and not (booking and booking["status"] in ("held", "confirmed")):
                out.append(f"notice {n['booking_id'][:8]} sent for a booking that is not active")
        return out

    # ---- validation and confirmation ----------------------------------------------------------
    def validate(self, invocation_id: str) -> list[str]:
        """Reasons not to confirm this request's booking; empty means it may be confirmed."""
        b = self.store.booking(invocation_id)
        if b is None or b["status"] != "held":
            return ["no held booking for this request"]
        problems = [f"{step} never finished (intent logged, no done)" for inv, step in self.open_steps([invocation_id])]
        capacity = self.rooms.get(b["room"])
        if capacity is None:
            problems.append(f"unknown room {b['room']}")
        elif b["attendees"] > capacity:
            problems.append(f"{b['attendees']} attendees exceed the capacity of {b['room']} ({capacity})")
        t, (open_, close) = hhmm_minutes(b["time"]), self.hours
        if t is None or not (hhmm_minutes(open_) <= t < hhmm_minutes(close)):
            problems.append(f"{b['time']} is outside business hours {open_}-{close}")
        others = [o for o in self.store.active(b["room"], b["time"]) if o["booking_id"] != invocation_id]
        if others:
            problems.append(f"{len(others)} other active booking(s) for {b['room']} {b['time']}")
        return problems

    def confirm(self, invocation_id: str, *, external_ok: bool = True, turn_error: str | None = None) -> list[str]:
        """Validate, then confirm. Returns the reasons it was refused (empty list = confirmed).
        turn_error: the request raised (e.g. a tool timed out after writing); never confirm it."""
        problems = self.validate(invocation_id)
        if turn_error:
            problems.insert(0, f"the request ended with an error ({turn_error.split(':')[0]})")
        if not external_ok:
            problems.append("the booking system refused the confirmation")
        if problems:
            self.store.log(invocation_id, "confirm", "failed", problems)
            return problems
        self.store.confirm(invocation_id)
        self.store.log(invocation_id, "confirm", "done")
        return []

    # ---- rollback = compensate, verify, then rewind -------------------------------------------
    async def rollback(self, runner: Any, *, app_name: str, user_id: str, session_id: str,
                       before_invocation_id: str) -> RollbackReport:
        session = await runner.session_service.get_session(app_name=app_name, user_id=user_id,
                                                           session_id=session_id)
        live = get_active_events(list(session.events))
        start = next((i for i, e in enumerate(live) if e.invocation_id == before_invocation_id), None)
        if start is None:
            raise RollbackRefused(f"{before_invocation_id} is not a live invocation of this session")
        invocations = list(dict.fromkeys(e.invocation_id for e in live[start:] if e.invocation_id))
        report = RollbackReport(invocations=invocations)
        report.compensations = self.compensate(invocations)  # raises CompensationFailed -> no rewind
        left = self.leftovers(invocations)
        if left:
            raise CompensationFailed("; ".join(left))
        await runner.rewind_async(user_id=user_id, session_id=session_id,
                                  rewind_before_invocation_id=before_invocation_id)
        self.store.log(before_invocation_id, "rewind", "done", {"invocations": len(invocations)})
        report.rewound = True
        return report

    def open_steps(self, invocation_ids: list[str] | None = None) -> list[tuple[str, str]]:
        """(invocation, step) pairs whose last oplog row is the intent: the side effect may have
        happened, but the tool never logged done/failed (a crash or a timeout after the write)."""
        wanted = None if invocation_ids is None else set(invocation_ids)
        state: dict[tuple[str, str], str] = {}
        for r in self.store.oplog():
            key = (r["invocation_id"], r["step"])
            if r["step"] not in COMPENSATION or (wanted is not None and key[0] not in wanted):
                continue
            if r["kind"] == "intent":
                state[key] = "open"
            elif key in state:
                state[key] = r["kind"]
        return [key for key, s in state.items() if s == "open"]

    def recover_pending(self) -> list[dict[str, Any]]:
        """Crash recovery: compensate invocations with an intent that never finished (no done/failed)."""
        pending = sorted({inv for inv, _ in self.open_steps()})
        return self.compensate(pending) if pending else []


def describe_oplog(store: Store, invocation_ids: list[str] | None = None) -> list[str]:
    """Human-readable oplog lines, e.g. 'inv1 reserve_room intent'."""
    names = {}
    out = []
    for r in store.oplog():
        if invocation_ids is not None and r["invocation_id"] not in invocation_ids:
            continue
        label = names.setdefault(r["invocation_id"], f"req{len(names) + 1}")
        detail = json.loads(r["detail"]) if r["detail"] else None
        action = f" ({detail['action']})" if isinstance(detail, dict) and "action" in detail else ""
        out.append(f"{label} {r['step']} {r['kind']}{action}")
    return out
