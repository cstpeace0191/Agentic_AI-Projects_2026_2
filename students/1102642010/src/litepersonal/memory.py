"""Memory managers. Everything here is local Python: no LLM call is spent on memory management.

StaticMemory   (baseline B2)  write-once key/value store; a later statement on the same topic is rejected, the
                               agent has to fetch all memories with a tool call.
AdaptiveMemory (LitePersonal) LightMem-inspired (Zhang et al., ACL 2026), with rule-based components standing in
                               for the paper's small language models:
  * write/update   new statement on an existing topic supersedes the old item (temporal cue: newer wins), the old
                   one is kept as history; identical statements are merged (no duplicates).
  * online retrieval under a fixed budget K, two stages:
        stage 1  metadata filter (user, active) + coarse lexical scoring  -> 2K candidates
        stage 2  intent re-ranking (topic match, then lexical score, then recency) -> keep K
    the K items are injected into the prompt, so the agent needs no "get_preferences" tool call.
  * offline consolidation (after the turn, outside the online path): merge duplicates, trim superseded history,
    enforce the capacity bound B by evicting low-utility items.
"""

from __future__ import annotations

import math
import re

from .store import Store

# canonical topics and the words that route a request or a statement to them (intent routing)
TOPICS: dict[str, list[str]] = {
    "study": ["study", "studying", "learn", "learning", "revision", "revise", "homework", "exam"],
    "workout": ["workout", "work out", "working out", "gym", "exercise", "exercising", "run", "running", "training"],
    "reading": ["reading", "read", "novel"],  # not "book": it is also a scheduling verb
    "focus": ["deep work", "focus", "focused", "concentrate"],
    "meeting": ["meeting", "meetings", "call", "calls", "sync", "1:1"],
    "work_tasks": ["work task", "work tasks", "report", "client", "slides", "invoice", "proposal", "presentation"],
    "personal_tasks": ["personal task", "personal tasks", "groceries", "laundry", "bills", "pharmacy", "errand"],
}
_STOP = set(
    "a an the my me i to for of on in at and or is are be please can you it this that with from by as "
    "now should would like prefer rather want will going forward instead".split()
)


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9:]+", (text or "").lower())
    out = []
    for t in toks:
        if t in _STOP:
            continue
        for suf in ("ing", "es", "s"):
            if len(t) > 4 and t.endswith(suf):
                t = t[: -len(suf)]
                break
        out.append(t)
    return out


def route_topics(text: str) -> list[str]:
    """Intent routing: which canonical topics does this text talk about (in order of first mention)."""
    low = (text or "").lower()
    hits = []
    for topic, words in TOPICS.items():
        pos = [m.start() for w in words for m in [re.search(rf"(?<![a-z]){re.escape(w)}s?(?![a-z])", low)] if m]
        if pos:
            hits.append((min(pos), topic))
    return [t for _, t in sorted(hits)]


def normalize_topic(topic: str) -> str:
    t = (topic or "").strip().lower().replace("-", " ").replace("_", " ")
    if t.replace(" ", "_") in TOPICS:
        return t.replace(" ", "_")
    routed = route_topics(t)
    if routed:
        return routed[0]
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:40] or "general"


def normalize_value(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())[:200]


# ======================================================================= B2
class StaticMemory:
    """Write-once profile memory: no update, no conflict handling."""

    kind = "static"

    def __init__(self, store: Store) -> None:
        self.s = store

    def save(self, topic: str, value: str, source: str = "") -> dict:
        topic, value = normalize_topic(topic), normalize_value(value)
        old = self.s.q("SELECT * FROM memory WHERE user_id=? AND topic=?", (self.s.user_id, topic))
        if old:
            return {
                "status": "exists",
                "topic": topic,
                "stored_value": old[0]["value"],
                "message": f"'{topic}' is already stored ({old[0]['value']}); stored preferences cannot be changed.",
            }
        mid = self.s.x(
            "INSERT INTO memory(user_id, topic, value, source, created_turn, updated_turn) VALUES(?,?,?,?,?,?)",
            (self.s.user_id, topic, value, source, self.s.turn, self.s.turn),
        )
        return {
            "status": "saved",
            "id": mid,
            "topic": topic,
            "value": value,
            "message": f"Saved preference: {topic} = {value}.",
        }

    def all(self) -> list[dict]:
        return [{"topic": m["topic"], "value": m["value"]} for m in self.s.memory()]


# ============================================================== LitePersonal
class AdaptiveMemory:
    kind = "adaptive"

    def __init__(self, store: Store, k: int = 3, capacity: int = 50, history_per_topic: int = 2) -> None:
        self.s, self.k, self.capacity, self.history = store, k, capacity, history_per_topic

    # ---------------------------------------------------------------- writing
    def write(self, topic: str, value: str, source: str = "") -> dict:
        topic, value = normalize_topic(topic), normalize_value(value)
        turn = self.s.turn
        active = self.s.q(
            "SELECT * FROM memory WHERE user_id=? AND topic=? AND status='active'", (self.s.user_id, topic)
        )
        if active and active[-1]["value"].lower() == value.lower():
            self.s.x("UPDATE memory SET updated_turn=? WHERE id=?", (turn, active[-1]["id"]))
            return {
                "status": "unchanged",
                "id": active[-1]["id"],
                "topic": topic,
                "value": value,
                "message": f"Already remembered: {topic} = {value}.",
            }
        mid = self.s.x(
            "INSERT INTO memory(user_id, topic, value, source, created_turn, updated_turn) VALUES(?,?,?,?,?,?)",
            (self.s.user_id, topic, value, source, turn, turn),
        )
        for old in active:  # conflict: the newer statement wins, older ones become history
            self.s.x(
                "UPDATE memory SET status='superseded', superseded_by=?, updated_turn=? WHERE id=?",
                (mid, turn, old["id"]),
            )
        if active:
            prev = active[-1]["value"]
            return {
                "status": "updated",
                "id": mid,
                "topic": topic,
                "value": value,
                "previous": prev,
                "message": f"Updated preference: {topic} = {value} (was {prev}).",
            }
        return {
            "status": "saved",
            "id": mid,
            "topic": topic,
            "value": value,
            "message": f"Remembered: {topic} = {value}.",
        }

    # -------------------------------------------------------------- retrieval
    def retrieve(self, query: str, k: int | None = None) -> dict:
        """Two-stage retrieval under a fixed budget. Returns the kept items plus a trace for the UI."""
        k = k or self.k
        items = self.s.memory("active")  # stage 1 metadata filter: this user, active items only
        intents = route_topics(query)
        qtok = set(tokenize(query)) | set(intents)
        n = len(items) or 1
        df: dict[str, int] = {}
        for it in items:
            for t in set(tokenize(it["topic"] + " " + it["value"] + " " + it["source"])):
                df[t] = df.get(t, 0) + 1

        def lexical(it: dict) -> float:
            toks = set(tokenize(it["topic"].replace("_", " ") + " " + it["value"] + " " + it["source"])) | {it["topic"]}
            return sum(math.log(1 + n / df.get(t, 1)) for t in qtok & toks)

        coarse = sorted(items, key=lambda it: (-lexical(it), -it["updated_turn"]))[: 2 * k]
        coarse = [it for it in coarse if lexical(it) > 0 or it["topic"] in intents]
        # stage 2: intent-aware re-ranking (topic match first), keep the top K
        ranked = sorted(coarse, key=lambda it: (it["topic"] not in intents, -lexical(it), -it["updated_turn"]))
        kept = ranked[:k]
        turn = self.s.turn
        for it in kept:
            self.s.x("UPDATE memory SET access_count=access_count+1, last_access=? WHERE id=?", (turn, it["id"]))
        return {
            "query": query,
            "intents": intents,
            "k": k,
            "pool": len(items),
            "stage1": [
                {"id": it["id"], "topic": it["topic"], "value": it["value"], "score": round(lexical(it), 2)}
                for it in coarse
            ],
            "kept": [{"id": it["id"], "topic": it["topic"], "value": it["value"]} for it in kept],
        }

    @staticmethod
    def as_prompt(ret: dict) -> str:
        if not ret["kept"]:
            return "(no stored preference is relevant to this request)"
        return "\n".join(f"- [m{it['id']}] {it['topic']}: {it['value']}" for it in ret["kept"])

    # ---------------------------------------------------------- consolidation
    def consolidate(self) -> dict:
        """Offline maintenance (runs after the turn, never on the online path)."""
        log: dict = {"merged": [], "trimmed": [], "evicted": []}
        seen: dict[tuple, int] = {}
        for m in self.s.memory("active"):  # merge exact duplicates that slipped in
            key = (m["topic"], m["value"].lower())
            if key in seen:
                self.s.x("DELETE FROM memory WHERE id=?", (m["id"],))
                log["merged"].append(m["id"])
            else:
                seen[key] = m["id"]
        by_topic: dict[str, list[dict]] = {}
        for m in self.s.memory("superseded"):  # keep only the last few superseded versions per topic
            by_topic.setdefault(m["topic"], []).append(m)
        for ms in by_topic.values():
            for m in sorted(ms, key=lambda m: -m["updated_turn"])[self.history :]:
                self.s.x("DELETE FROM memory WHERE id=?", (m["id"],))
                log["trimmed"].append(m["id"])
        rows = self.s.memory()
        if len(rows) > self.capacity:  # capacity bound B: evict superseded first, then least used / oldest
            victims = sorted(
                rows, key=lambda m: (m["status"] == "active", m["access_count"], m["last_access"], m["updated_turn"])
            )
            for m in victims[: len(rows) - self.capacity]:
                self.s.x("DELETE FROM memory WHERE id=?", (m["id"],))
                log["evicted"].append(m["id"])
        log["size"] = len(self.s.memory())
        return log
