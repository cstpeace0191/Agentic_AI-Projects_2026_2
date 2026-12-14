"""Deterministic test cases: one simulated user per case, a scripted multi-session conversation.

Every turn runs in a NEW ADK session, so the only way to know a preference stated earlier is long-term memory.
Each case (10 turns, 5 of them scored requests):

  1 state preference for activity A (window W1)
  2 request A                      -> must use W1            phase "acquire"
  3 state preference for activity B (window WB)               (a second, unrelated memory)
  4 state task priority P1
  5 request a work task             -> must use P1            phase "acquire"
  6 UPDATE preference for A to W2
  7 request A                      -> must use W2            phase "after_update"
  8 request B                      -> must still use WB      phase "retention"
  9 UPDATE task priority to P2
 10 request a work task             -> must use P2            phase "after_update"

Windows and priorities never equal the agent's default (09:00-10:00, "medium"), so a memoryless agent can only
match a preference by chance. Phrasings vary per case (unseen paraphrases for a real LLM).
"""

from __future__ import annotations

import datetime as dt
import random
from dataclasses import asdict, dataclass, field

ACTIVITIES = {
    "study": {
        "noun": "study session",
        "ger": "studying",
        "verb": "study",
        "windows": [("19:00", "21:00"), ("08:00", "10:00"), ("14:00", "16:00"), ("20:00", "22:00")],
    },
    "workout": {
        "noun": "workout",
        "ger": "working out",
        "verb": "work out",
        "windows": [("06:30", "07:30"), ("18:00", "19:00"), ("12:00", "13:00"), ("07:00", "08:00")],
    },
    "reading": {
        "noun": "reading session",
        "ger": "reading",
        "verb": "read",
        "windows": [("21:00", "22:00"), ("13:00", "14:00"), ("07:30", "08:30")],
    },
    "focus": {
        "noun": "deep work block",
        "ger": "doing deep work",
        "verb": "do deep work",
        "windows": [("09:00", "11:00"), ("14:00", "17:00"), ("10:00", "12:00")],
    },
}
PREF = [
    "I prefer {ger} in the {period}, from {s} to {e}.",
    "{Ger} works best for me between {s} and {e}.",
    "Please remember that I like to {verb} from {s} to {e}.",
    "I always {verb} from {s} to {e} if I can.",
]
UPDATE = [
    "From now on, I prefer {ger} from {s} to {e}.",
    "Change of plans: I'd rather {verb} between {s} and {e} from now on.",
    "Going forward, my {noun}s should be from {s} to {e} instead.",
]
REQ = [
    "Schedule a {noun} for {when}.",
    "Book a {noun} {on_when}.",
    "Can you put a {noun} on my calendar {on_when}?",
    "Please plan a {noun} {on_when}.",
]
TASK_PREF = ["Mark my work tasks as {p} priority.", "Work tasks should always be {p} priority for me."]
TASK_UPDATE = [
    "From now on, set my work tasks to {p} priority.",
    "Change of plans: work tasks should be {p} priority going forward.",
]
TASK_REQ = ["Add a task: {title} by {day}.", "Create a task to {title} by {day}."]
TASK_TITLES = [
    "finish the client report",
    "prepare the project slides",
    "review the proposal",
    "send the invoice summary",
]
SEED_EVENTS = [("Call with family", "17:15", "17:45"), ("Evening walk", "22:15", "22:45")]  # never inside a window


@dataclass
class Turn:
    message: str
    kind: str  # preference | update | request
    phase: str = ""  # acquire | after_update | retention (requests only)
    expect: dict = field(default_factory=dict)


@dataclass
class Case:
    id: str
    user: str
    turns: list[Turn]
    truth: dict  # final active preference per topic
    seed_events: list[dict]


def say_time(t: str) -> str:
    h, m = map(int, t.split(":"))
    suf = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{m:02d} {suf}" if m else f"{h12} {suf}"


def period(t: str) -> str:
    h = int(t[:2])
    return "morning" if h < 12 else "afternoon" if h < 17 else "evening"


def make_case(i: int, seed: int = 0, today: str = "2026-03-02") -> Case:
    r = random.Random(f"{seed}-{i}")
    a, b = r.sample(sorted(ACTIVITIES), 2)
    A, B = ACTIVITIES[a], ACTIVITIES[b]
    w1, w2 = r.sample(A["windows"], 2)
    wb = r.choice(B["windows"])
    p1 = r.choice(["high", "low"])
    p2 = "low" if p1 == "high" else "high"
    d0 = dt.date.fromisoformat(today)
    offs = r.sample(range(1, 8), 5)  # five distinct request days within the next week
    days = [d0 + dt.timedelta(days=o) for o in offs]

    def when(d: dt.date) -> tuple[str, str]:
        if (d - d0).days == 1:
            return "tomorrow", "tomorrow"
        return d.strftime("%A"), "on " + d.strftime("%A")

    def pref(tpl: str, act: dict, w: tuple) -> str:
        return tpl.format(
            ger=act["ger"],
            Ger=act["ger"][0].upper() + act["ger"][1:],
            verb=act["verb"],
            noun=act["noun"],
            s=say_time(w[0]),
            e=say_time(w[1]),
            period=period(w[0]),
        )

    def req(act: dict, d: dt.date) -> str:
        w, ow = when(d)
        return r.choice(REQ).format(noun=act["noun"], when=w, on_when=ow)

    def ev(topic: str, d: dt.date, w: tuple) -> dict:
        return {"kind": "event", "topic": topic, "date": d.isoformat(), "start": w[0], "end": w[1]}

    def task(d: dt.date, p: str) -> dict:
        return {"kind": "task", "topic": "work_tasks", "date": d.isoformat(), "priority": p}

    titles = r.sample(TASK_TITLES, 2)
    turns = [
        Turn(pref(r.choice(PREF), A, w1), "preference"),
        Turn(req(A, days[0]), "request", "acquire", ev(a, days[0], w1)),
        Turn(pref(r.choice(PREF), B, wb), "preference"),
        Turn(r.choice(TASK_PREF).format(p=p1), "preference"),
        Turn(r.choice(TASK_REQ).format(title=titles[0], day=when(days[1])[0]), "request", "acquire", task(days[1], p1)),
        Turn(pref(r.choice(UPDATE), A, w2), "update"),
        Turn(req(A, days[2]), "request", "after_update", ev(a, days[2], w2)),
        Turn(req(B, days[3]), "request", "retention", ev(b, days[3], wb)),
        Turn(r.choice(TASK_UPDATE).format(p=p2), "update"),
        Turn(
            r.choice(TASK_REQ).format(title=titles[1], day=when(days[4])[0]),
            "request",
            "after_update",
            task(days[4], p2),
        ),
    ]
    title, start, end = SEED_EVENTS[0]  # one existing event on every requested day (outside all windows)
    seeds = [{"title": title, "date": d.isoformat(), "start": start, "end": end} for d in days]
    truth = {a: f"{w2[0]}-{w2[1]}", b: f"{wb[0]}-{wb[1]}", "work_tasks": f"priority={p2}"}
    return Case(id=f"case{i:02d}", user=f"user{i:02d}", turns=turns, truth=truth, seed_events=seeds)


def make_cases(n: int, seed: int = 0, today: str = "2026-03-02") -> list[Case]:
    return [make_case(i, seed, today) for i in range(n)]


def case_dict(c: Case) -> dict:
    return asdict(c)
