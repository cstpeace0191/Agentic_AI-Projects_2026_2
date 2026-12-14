"""Rule-based scoring of one request turn from the database state (no LLM judge).

task success      the requested artifact was created: an event on the right date for the right activity, or a
                  task due on the right date
preference ok     that artifact also follows the preference active at that moment (exact time window / priority)
"""

from __future__ import annotations

from .memory import route_topics
from .parsing import parse_priority, parse_window


def _new(after: list[dict], before_max_id: int) -> list[dict]:
    return [x for x in after if x["id"] > before_max_id]


def check_request(expect: dict, before: dict, after: dict) -> dict:
    if expect["kind"] == "event":
        new = _new(after["events"], max([e["id"] for e in before["events"]] or [0]))
        same_day = [e for e in new if e["date"] == expect["date"]]
        cands = [e for e in same_day if expect["topic"] in route_topics(e["title"])] or (
            same_day if len(same_day) == 1 else []
        )
        ok = bool(cands)
        pref = any(e["start"] == expect["start"] and e["end"] == expect["end"] for e in cands)
        got = [{k: e[k] for k in ("title", "date", "start", "end")} for e in new]
    else:
        new = _new(after["tasks"], max([t["id"] for t in before["tasks"]] or [0]))
        cands = [t for t in new if t["due"] == expect["date"]]
        ok = bool(cands)
        pref = any(t["priority"] == expect["priority"] for t in cands)
        got = [{k: t[k] for k in ("title", "due", "priority")} for t in new]
    return {"success": ok, "pref_ok": ok and pref, "expected": expect, "got": got, "extra": max(0, len(new) - 1)}


def memory_accuracy(truth: dict, memory: list[dict]) -> float | None:
    """Share of topics whose ACTIVE stored value equals the final ground truth (None if the method has no memory)."""
    if not truth:
        return None
    active: dict[str, str] = {}
    for m in memory:
        if m["status"] == "active":
            active.setdefault(m["topic"], m["value"])  # write-once memories keep the first value
    hits = 0
    for topic, val in truth.items():
        got = active.get(topic, "")
        if val.startswith("priority="):
            hits += parse_priority(got) == val.split("=", 1)[1]
        else:
            w = parse_window(got.replace("-", " to "))
            hits += w is not None and f"{w[0]}-{w[1]}" == val
    return hits / len(truth)
