"""SQLite persistence: calendar events, tasks and per-user memory items.

One database file per simulated or live user (or ':memory:' in tests). All access goes through a lock so the
ADK tool functions (run on the agent's event-loop thread) and the web server can share a Store safely.
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, title TEXT NOT NULL,
  date TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, created_turn INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, title TEXT NOT NULL,
  due TEXT NOT NULL, priority TEXT NOT NULL, created_turn INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS memory (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, topic TEXT NOT NULL, value TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active',      -- active | superseded
  created_turn INTEGER NOT NULL DEFAULT 0, updated_turn INTEGER NOT NULL DEFAULT 0,
  access_count INTEGER NOT NULL DEFAULT 0, last_access INTEGER NOT NULL DEFAULT 0, superseded_by INTEGER);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS mem_user ON memory(user_id, status, topic);
"""


def _overlap(a_start: str, a_end: str, b_start: str, b_end: str) -> bool:
    return a_start < b_end and b_start < a_end


class Store:
    def __init__(self, path: str | Path = ":memory:", user_id: str = "user") -> None:
        self.path, self.user_id = str(path), user_id
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    # ------------------------------------------------------------------ helpers
    def q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def x(self, sql: str, args: tuple = ()) -> int:
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur.lastrowid

    @property
    def turn(self) -> int:
        r = self.q("SELECT value FROM meta WHERE key='turn'")
        return int(r[0]["value"]) if r else 0

    def next_turn(self) -> int:
        t = self.turn + 1
        self.x("INSERT OR REPLACE INTO meta(key, value) VALUES('turn', ?)", (str(t),))
        return t

    # ---------------------------------------------------------------- calendar
    def events(self, date: str | None = None) -> list[dict]:
        if date:
            return self.q("SELECT * FROM events WHERE user_id=? AND date=? ORDER BY start", (self.user_id, date))
        return self.q("SELECT * FROM events WHERE user_id=? ORDER BY date, start", (self.user_id,))

    def conflicts(self, date: str, start: str, end: str) -> list[dict]:
        return [e for e in self.events(date) if _overlap(start, end, e["start"], e["end"])]

    def add_event(self, title: str, date: str, start: str, end: str) -> int:
        return self.x(
            "INSERT INTO events(user_id, title, date, start, end, created_turn) VALUES(?,?,?,?,?,?)",
            (self.user_id, title, date, start, end, self.turn),
        )

    # ------------------------------------------------------------------- tasks
    def tasks(self) -> list[dict]:
        return self.q("SELECT * FROM tasks WHERE user_id=? ORDER BY due, id", (self.user_id,))

    def add_task(self, title: str, due: str, priority: str) -> int:
        return self.x(
            "INSERT INTO tasks(user_id, title, due, priority, created_turn) VALUES(?,?,?,?,?)",
            (self.user_id, title, due, priority, self.turn),
        )

    # ------------------------------------------------------------------ memory
    def memory(self, status: str | None = None) -> list[dict]:
        if status:
            return self.q("SELECT * FROM memory WHERE user_id=? AND status=? ORDER BY id", (self.user_id, status))
        return self.q("SELECT * FROM memory WHERE user_id=? ORDER BY id", (self.user_id,))

    # ---------------------------------------------------------------- snapshot
    def snapshot(self) -> dict:
        return {"events": self.events(), "tasks": self.tasks(), "memory": self.memory(), "turn": self.turn}

    def backup(self) -> sqlite3.Connection:
        """Copy the whole DB into memory (used to undo a turn that has to be retried)."""
        mem = sqlite3.connect(":memory:", check_same_thread=False)
        with self.lock:
            self.conn.backup(mem)
        return mem

    def restore(self, mem: sqlite3.Connection) -> None:
        with self.lock:
            mem.backup(self.conn)

    def close(self) -> None:
        with self.lock:
            self.conn.close()
