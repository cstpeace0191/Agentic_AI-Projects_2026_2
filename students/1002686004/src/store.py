"""JSON-backed state store for WorkMem.

Everything the app knows lives in data/state.json:
  policies   one natural-language memory policy per relationship scope, with version history
  memories   facts the extractor decided to save
  filtered   candidate facts the extractor dropped, with the policy's reason
  messages   one entry per incoming message (the write log)
  feedback   Keep / Drop labels given by the user
  benchmark  the last benchmark result, if one was run
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from prompts import DEFAULT_UNIFORM_POLICY

DATA_DIR = Path(__file__).resolve().parent / "data"
STATE_FILE = DATA_DIR / "state.json"

VALID_CONTEXTS = ("manager", "report", "client")
SCOPE_LABELS = {"manager": "Manager", "report": "Direct report", "client": "Client"}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _default_state() -> dict:
    return {
        "policies": {
            ctx: {"version": 0, "text": DEFAULT_UNIFORM_POLICY, "history": []}
            for ctx in VALID_CONTEXTS
        },
        "memories": [],
        "filtered": [],
        "messages": [],
        "feedback": [],
        "benchmark": None,
    }


def _migrate(state: dict) -> dict:
    """Fill in keys that older state files do not have."""
    default = _default_state()
    for key, value in default.items():
        state.setdefault(key, value)
    for ctx in VALID_CONTEXTS:
        pol = state["policies"].setdefault(ctx, default["policies"][ctx])
        pol.setdefault("history", [])
        pol.setdefault("version", 0)
    for mem in state["memories"]:
        mem.setdefault("status", "unreviewed")
    return state


def load_state() -> dict:
    DATA_DIR.mkdir(exist_ok=True)
    if not STATE_FILE.exists():
        state = _default_state()
        save_state(state)
        return state
    return _migrate(json.loads(STATE_FILE.read_text(encoding="utf-8")))


def save_state(state: dict) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def reset_state() -> dict:
    state = _default_state()
    save_state(state)
    return state


def _next_id(items: list[dict]) -> int:
    return max((i["id"] for i in items), default=-1) + 1


def record_write(
    context: str,
    message: str,
    policy_version: int,
    extracted: list[str],
    ignored: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Store one message, the memories saved from it and the candidates it filtered out."""
    state = load_state()
    ts = _now()
    msg_id = _next_id(state["messages"])

    saved = []
    next_mem = _next_id(state["memories"])
    for text in extracted:
        entry = {
            "id": next_mem,
            "context": context,
            "text": text,
            "policy_version": policy_version,
            "message_id": msg_id,
            "timestamp": ts,
            "status": "unreviewed",
        }
        state["memories"].append(entry)
        saved.append(entry)
        next_mem += 1

    dropped = []
    for ig in ignored:
        entry = {
            "context": context,
            "fact": str(ig.get("fact", "")).strip(),
            "reason": str(ig.get("reason", "")).strip(),
            "policy_version": policy_version,
            "message_id": msg_id,
            "timestamp": ts,
        }
        if entry["fact"]:
            state["filtered"].append(entry)
            dropped.append(entry)

    state["messages"].append(
        {
            "id": msg_id,
            "context": context,
            "text": message,
            "policy_version": policy_version,
            "saved_ids": [m["id"] for m in saved],
            "filtered_count": len(dropped),
            "timestamp": ts,
        }
    )
    save_state(state)
    return saved, dropped


def record_feedback(mem_id: int, label: str, note: str = "") -> dict:
    if label not in ("approve", "reject"):
        raise ValueError("label must be 'approve' or 'reject'")
    state = load_state()
    mem = next((m for m in state["memories"] if m["id"] == mem_id), None)
    if not mem:
        raise ValueError(f"Memory ID {mem_id} not found.")
    mem["status"] = label

    existing = next((f for f in state["feedback"] if f["memory_id"] == mem_id), None)
    if existing:
        existing.update(label=label, note=note, timestamp=_now())
        entry = existing
    else:
        entry = {
            "memory_id": mem_id,
            "context": mem["context"],
            "memory_text": mem["text"],
            "label": label,
            "note": note,
            "timestamp": _now(),
        }
        state["feedback"].append(entry)

    save_state(state)
    return entry


def update_policy(context: str, new_text: str, feedback_used: int) -> tuple[dict, dict]:
    """Archive the current policy and make new_text the next version."""
    state = load_state()
    pol = state["policies"][context]
    old = {"version": pol["version"], "text": pol["text"], "replaced_at": _now()}
    pol["history"].append(old)
    pol["version"] += 1
    pol["text"] = new_text
    pol["updated_at"] = _now()
    pol["feedback_used"] = feedback_used
    save_state(state)
    return old, {"version": pol["version"], "text": new_text}


def save_benchmark(result: dict) -> None:
    state = load_state()
    state["benchmark"] = result
    save_state(state)
