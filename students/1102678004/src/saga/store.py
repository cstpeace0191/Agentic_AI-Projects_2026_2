"""Durable booking ledger (SQLite) with an operation log.

main.py keeps holds in a Python dict, so they vanish with the process and nothing stops two
requests from holding the same slot. This store keeps three tables in one SQLite file:

  bookings  one row per user request (booking_id = the ADK invocation id), status held/confirmed/cancelled
  notices   the attendee notice sent for a booking, status sent/retracted
  oplog     append-only log: intent -> done | failed, then compensated (what the coordinator replays)

With enforce_unique=True a partial unique index allows at most one active (held or confirmed)
booking per room and time, so a second hold fails inside the database, not in the LLM's judgement.
Every operation is idempotent: repeating a hold, cancel, confirm, send or retract changes nothing.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

ACTIVE = ("held", "confirmed")

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookings (
    booking_id TEXT PRIMARY KEY,
    room       TEXT NOT NULL,
    time       TEXT NOT NULL,
    attendees  INTEGER NOT NULL,
    status     TEXT NOT NULL CHECK (status IN ('held', 'confirmed', 'cancelled')),
    session_id TEXT
);
CREATE TABLE IF NOT EXISTS notices (
    booking_id TEXT PRIMARY KEY REFERENCES bookings (booking_id),
    status     TEXT NOT NULL CHECK (status IN ('sent', 'retracted'))
);
CREATE TABLE IF NOT EXISTS oplog (
    seq           INTEGER PRIMARY KEY AUTOINCREMENT,
    invocation_id TEXT NOT NULL,
    step          TEXT NOT NULL,
    kind          TEXT NOT NULL CHECK (kind IN ('intent', 'done', 'failed', 'compensated')),
    detail        TEXT,
    ts            REAL NOT NULL
);
"""
UNIQUE_SLOT = ("CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking_per_slot "
               "ON bookings (room, time) WHERE status IN ('held', 'confirmed')")


class SlotTaken(Exception):
    """Another active booking already holds this room at this time."""


class Store:
    def __init__(self, path: str | Path = ":memory:", *, enforce_unique: bool = True) -> None:
        self.path = str(path)
        self.enforce_unique = enforce_unique
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock, self._db:
            self._db.executescript(SCHEMA)
            if enforce_unique:
                self._db.execute(UNIQUE_SLOT)
            else:
                self._db.execute("DROP INDEX IF EXISTS one_active_booking_per_slot")

    def close(self) -> None:
        self._db.close()

    # ---- bookings -------------------------------------------------------------------------
    def booking(self, booking_id: str) -> dict[str, Any] | None:
        row = self._db.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id,)).fetchone()
        return dict(row) if row else None

    def bookings(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._db.execute("SELECT * FROM bookings ORDER BY rowid")]

    def active(self, room: str, time_slot: str) -> list[dict[str, Any]]:
        rows = self._db.execute("SELECT * FROM bookings WHERE room = ? AND time = ? AND status IN (?, ?)",
                                (room, time_slot, *ACTIVE))
        return [dict(r) for r in rows]

    def crowded_slots(self) -> list[tuple[str, str, int]]:
        """(room, time, n) for every slot with more than one active booking (a double booking)."""
        rows = self._db.execute("SELECT room, time, COUNT(*) AS n FROM bookings WHERE status IN (?, ?) "
                                "GROUP BY room, time HAVING n > 1", ACTIVE)
        return [(r["room"], r["time"], r["n"]) for r in rows]

    def hold(self, booking_id: str, room: str, time_slot: str, attendees: int,
             session_id: str | None = None) -> dict[str, Any]:
        """Create the request's hold, or return the one it already made (one hold per request)."""
        with self._lock:
            existing = self.booking(booking_id)
            if existing:
                return existing
            try:
                with self._db:
                    self._db.execute("INSERT INTO bookings VALUES (?, ?, ?, ?, 'held', ?)",
                                     (booking_id, room, time_slot, int(attendees), session_id))
            except sqlite3.IntegrityError as exc:
                raise SlotTaken(f"{room} {time_slot} is already held") from exc
            return self.booking(booking_id)

    def cancel(self, booking_id: str) -> bool:
        """Release a hold or a confirmed booking. True if this call changed anything."""
        with self._lock, self._db:
            cur = self._db.execute("UPDATE bookings SET status = 'cancelled' "
                                   "WHERE booking_id = ? AND status IN (?, ?)", (booking_id, *ACTIVE))
            return cur.rowcount > 0

    def confirm(self, booking_id: str) -> bool:
        with self._lock, self._db:
            cur = self._db.execute("UPDATE bookings SET status = 'confirmed' "
                                   "WHERE booking_id = ? AND status = 'held'", (booking_id,))
            return cur.rowcount > 0

    # ---- attendee notices -------------------------------------------------------------------
    def notice(self, booking_id: str) -> str | None:
        row = self._db.execute("SELECT status FROM notices WHERE booking_id = ?", (booking_id,)).fetchone()
        return row["status"] if row else None

    def notices(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._db.execute("SELECT * FROM notices ORDER BY rowid")]

    def send_notice(self, booking_id: str) -> bool:
        with self._lock, self._db:
            cur = self._db.execute("INSERT INTO notices VALUES (?, 'sent') ON CONFLICT (booking_id) "
                                   "DO UPDATE SET status = 'sent' WHERE status != 'sent'", (booking_id,))
            return cur.rowcount > 0

    def retract_notice(self, booking_id: str) -> bool:
        with self._lock, self._db:
            cur = self._db.execute("UPDATE notices SET status = 'retracted' "
                                   "WHERE booking_id = ? AND status = 'sent'", (booking_id,))
            return cur.rowcount > 0

    # ---- operation log ----------------------------------------------------------------------
    def log(self, invocation_id: str, step: str, kind: str, detail: Any = None) -> int:
        with self._lock, self._db:
            cur = self._db.execute(
                "INSERT INTO oplog (invocation_id, step, kind, detail, ts) VALUES (?, ?, ?, ?, ?)",
                (invocation_id, step, kind,
                 None if detail is None else json.dumps(detail, ensure_ascii=False), time.time()))
            return cur.lastrowid

    def oplog(self, invocation_id: str | None = None) -> list[dict[str, Any]]:
        if invocation_id is None:
            rows = self._db.execute("SELECT * FROM oplog ORDER BY seq")
        else:
            rows = self._db.execute("SELECT * FROM oplog WHERE invocation_id = ? ORDER BY seq", (invocation_id,))
        return [dict(r) for r in rows]
