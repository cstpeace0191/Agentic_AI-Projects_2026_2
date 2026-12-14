"""Small text parsers shared by the offline mock model and the evaluation (times, priorities, dates)."""

from __future__ import annotations

import datetime as dt
import re

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
REQUEST = re.compile(r"\b(schedule|book|put an?|add an? task|add a to-?do|create an? task|plan an?|block)\b", re.I)
PREFERENCE = re.compile(
    r"\b(prefer|from now on|i like|i'd rather|works best|remember|should be|going forward|"
    r"mark my|set my|make my|always|keep my)\b",
    re.I,
)


def _hhmm(h: int, m: int, ampm: str | None) -> str:
    if ampm:
        ampm = ampm.lower().replace(".", "")
        if ampm == "pm" and h < 12:
            h += 12
        if ampm == "am" and h == 12:
            h = 0
    return f"{h:02d}:{m:02d}"


def parse_window(text: str) -> tuple[str, str] | None:
    m = re.search(
        r"(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\s*(?:to|until|till|and|-|–)\s*"
        r"(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?",
        text,
        re.I,
    )
    if not m:
        return None
    h1, m1, ap1, h2, m2, ap2 = m.groups()
    ap1 = ap1 or ap2
    s, e = _hhmm(int(h1), int(m1 or 0), ap1), _hhmm(int(h2), int(m2 or 0), ap2)
    if e <= s and not ap2:
        return None
    return s, e


def parse_priority(text: str) -> str | None:
    m = re.search(r"\b(high|medium|low)\b", text, re.I)
    return m.group(1).lower() if m else None


def parse_date(text: str, today: str) -> str:
    d0 = dt.date.fromisoformat(today)
    low = text.lower()
    if "tomorrow" in low:
        return (d0 + dt.timedelta(days=1)).isoformat()
    m = re.search(r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})\b", low)
    if m:
        return dt.date(d0.year, MONTHS.index(m.group(1)) + 1, int(m.group(2))).isoformat()
    for i, w in enumerate(WEEKDAYS):
        if re.search(rf"\b{w}\b", low):
            delta = (i - d0.weekday()) % 7 or 7
            return (d0 + dt.timedelta(days=delta)).isoformat()
    return (d0 + dt.timedelta(days=1)).isoformat()


def pref_value(text: str) -> str | None:
    w = parse_window(text)
    if w:
        return f"{w[0]}-{w[1]}"
    p = parse_priority(text)
    return f"priority={p}" if p else None


def task_title(text: str) -> str:
    m = re.search(r"task:?\s*(.+?)(?:\s+(?:by|due|on|before)\s+.+)?[.?!]?$", text, re.I)
    return (m.group(1) if m else text).strip().rstrip(".?!")
