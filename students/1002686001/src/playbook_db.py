"""플레이북을 담는 DB (SQLite 파일 하나: playbooks.db).

학습이 끝까지 끝난 플레이북만 들어간다. B와 C는 한 번에 같이 저장되어, 하나만 바뀌는 일이 없다.
DB가 없으면 발표에 쓴 플레이북(demo/playbook_*.json)으로 1번 묶음을 만든다.
"""
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from ace_paper import Playbook

ROOT = Path(__file__).parent
DB = Path(os.getenv("PLAYBOOK_DB") or ROOT / "playbooks.db")
SEED_RUN = "presentation"

SCHEMA = """
CREATE TABLE IF NOT EXISTS playbook_set(
  id INTEGER PRIMARY KEY, run_id TEXT UNIQUE NOT NULL, name TEXT NOT NULL, created TEXT NOT NULL, model TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS playbook(
  set_id INTEGER NOT NULL REFERENCES playbook_set(id), version TEXT NOT NULL, next_id INTEGER NOT NULL,
  steps INTEGER, tokens INTEGER, ended_by TEXT, PRIMARY KEY(set_id, version));
CREATE TABLE IF NOT EXISTS lesson(
  set_id INTEGER NOT NULL, version TEXT NOT NULL, pos INTEGER NOT NULL, item_id TEXT NOT NULL, section TEXT NOT NULL,
  content TEXT NOT NULL, helpful INTEGER NOT NULL, harmful INTEGER NOT NULL, PRIMARY KEY(set_id, version, pos));
"""


def _open():
    con = sqlite3.connect(DB, timeout=20)
    con.executescript(SCHEMA)
    return con


def publish(run_id, name, model, books, created=None):
    """books = {"B": {"pb", "steps", "tokens", "ended_by"}, "C": {...}}. 모두 저장되거나 하나도 저장되지 않는다."""
    if set(books) != {"B", "C"}:
        raise ValueError("B와 C가 모두 있어야 저장할 수 있다")
    with closing(_open()) as con, con:  # 중간에 오류가 나면 전부 되돌린다
        old = con.execute("SELECT id FROM playbook_set WHERE run_id=?", (run_id,)).fetchone()
        if old:  # 같은 학습을 두 번 저장하지 않는다
            return old[0]
        sid = con.execute("INSERT INTO playbook_set(run_id, name, created, model) VALUES(?,?,?,?)",
                          (run_id, name, created or time.strftime("%Y-%m-%d %H:%M"), model)).lastrowid
        for v, b in books.items():
            con.execute("INSERT INTO playbook VALUES(?,?,?,?,?,?)",
                        (sid, v, b["pb"]["next_id"], b.get("steps"), b.get("tokens"), b.get("ended_by")))
            con.executemany("INSERT INTO lesson VALUES(?,?,?,?,?,?,?,?)", [
                (sid, v, i, it["id"], it["section"], it["content"], it["helpful"], it["harmful"])
                for i, it in enumerate(b["pb"]["items"])])
    return sid


def ensure_seed():
    with closing(_open()) as con:
        if con.execute("SELECT 1 FROM playbook_set WHERE run_id=?", (SEED_RUN,)).fetchone():
            return
    pb = {v: json.loads((ROOT / "demo" / f"playbook_{v}.json").read_text(encoding="utf-8")) for v in "BC"}
    publish(SEED_RUN, "발표에 쓴 플레이북", "gemini-3.5-flash-lite", {
        "B": {"pb": pb["B"], "steps": 143, "tokens": 7013761, "ended_by": "token limit"},
        "C": {"pb": pb["C"], "steps": 3, "tokens": 1942462, "ended_by": "token limit"}}, created="2026-12-03")


def sets():
    """저장된 묶음 목록. 새것이 앞에 온다."""
    with closing(_open()) as con:
        return [{"id": r[0], "name": r[1], "created": r[2], "model": r[3], "seed": r[4] == SEED_RUN} for r in
                con.execute("SELECT id, name, created, model, run_id FROM playbook_set ORDER BY id DESC")]


def books(set_id):
    """{"A": 빈 플레이북, "B": ..., "C": ...}. 없는 번호면 None."""
    with closing(_open()) as con:
        out = {"A": Playbook()}
        for v, nxt in con.execute("SELECT version, next_id FROM playbook WHERE set_id=?", (set_id,)).fetchall():
            out[v] = Playbook([dict(zip(("id", "section", "content", "helpful", "harmful"), r)) for r in con.execute(
                "SELECT item_id, section, content, helpful, harmful FROM lesson WHERE set_id=? AND version=? ORDER BY pos",
                (set_id, v))], nxt)
    return out if len(out) == 3 else None
