"""ADK function tools. Each factory closes over the user's Store / memory, so one agent instance only ever
touches its own user's data.

"Terminal" tools (create_schedule, create_task, save/remember_preference) set
`tool_context.actions.skip_summarization` on success: the tool's own confirmation becomes the reply and ADK does
not spend a second LLM call just to paraphrase it. Failures (bad date, time conflict) are returned to the model so
it can correct itself within the max_llm_calls budget.
"""

from __future__ import annotations

import datetime as dt
import re

from google.adk.tools.tool_context import ToolContext

from .memory import AdaptiveMemory, StaticMemory
from .store import Store

PRIORITIES = ("low", "medium", "high")


def _date(s: str) -> str | None:
    try:
        return dt.date.fromisoformat((s or "").strip()).isoformat()
    except ValueError:
        return None


def _time(s: str) -> str | None:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", s or "")
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def _done(tool_context: ToolContext | None) -> None:
    if tool_context is not None:
        tool_context.actions.skip_summarization = True


def week_table(today: str) -> str:
    """Date cheat-sheet for the prompt, so date arithmetic errors do not pollute the memory comparison."""
    d0 = dt.date.fromisoformat(today)
    days = [d0 + dt.timedelta(days=i) for i in range(14)]
    return ", ".join(f"{d.strftime('%a')} {d.isoformat()}" for d in days)


# ---------------------------------------------------------------------------------------------- tasks
def task_tools(store: Store) -> list:
    def create_schedule(title: str, date: str, start_time: str, end_time: str, tool_context: ToolContext) -> dict:
        """Create a calendar event for the user.

        Args:
          title: Short event title, e.g. "Study session".
          date: Event date as YYYY-MM-DD.
          start_time: Start time as HH:MM (24-hour clock).
          end_time: End time as HH:MM (24-hour clock), after start_time.
        """
        d, s, e = _date(date), _time(start_time), _time(end_time)
        if not d or not s or not e:
            return {"status": "error", "message": "Use date YYYY-MM-DD and times HH:MM (24h)."}
        if e <= s:
            return {"status": "error", "message": "end_time must be after start_time."}
        clash = store.conflicts(d, s, e)
        if clash:
            c = clash[0]
            return {
                "status": "error",
                "message": f"Time conflict with '{c['title']}' {c['start']}-{c['end']} on {d}. Pick another time.",
            }
        eid = store.add_event(title.strip() or "Event", d, s, e)
        _done(tool_context)
        return {"status": "ok", "event_id": eid, "message": f"Scheduled '{title}' on {d} from {s} to {e}."}

    def get_schedule(date: str) -> dict:
        """List the user's calendar events on one day.

        Args:
          date: Day to inspect as YYYY-MM-DD.
        """
        d = _date(date)
        if not d:
            return {"status": "error", "message": "Use date YYYY-MM-DD."}
        return {
            "status": "ok",
            "date": d,
            "events": [{k: e[k] for k in ("title", "start", "end")} for e in store.events(d)],
        }

    def create_task(title: str, due_date: str, priority: str, tool_context: ToolContext) -> dict:
        """Add a to-do task for the user.

        Args:
          title: What has to be done.
          due_date: Due date as YYYY-MM-DD.
          priority: One of "low", "medium", "high".
        """
        d, p = _date(due_date), (priority or "").strip().lower()
        if not d:
            return {"status": "error", "message": "Use due_date YYYY-MM-DD."}
        if p not in PRIORITIES:
            return {"status": "error", "message": "priority must be low, medium or high."}
        tid = store.add_task(title.strip() or "Task", d, p)
        _done(tool_context)
        return {"status": "ok", "task_id": tid, "message": f"Added task '{title}' due {d} ({p} priority)."}

    return [create_schedule, get_schedule, create_task]


# --------------------------------------------------------------------------------------------- memory
def static_memory_tools(mem: StaticMemory) -> list:
    def save_preference(topic: str, value: str, tool_context: ToolContext) -> dict:
        """Store a lasting user preference in the user's profile.

        Args:
          topic: What the preference is about: "study", "workout", "reading", "focus", "meeting",
            "work_tasks" or "personal_tasks".
          value: The preference, concise: a time window "HH:MM-HH:MM" or "priority=high".
        """
        r = mem.save(topic, value)
        _done(tool_context)
        return r

    def get_preferences() -> dict:
        """Return every preference stored in the user's profile."""
        return {"status": "ok", "preferences": mem.all()}

    return [save_preference, get_preferences]


def adaptive_memory_tools(mem: AdaptiveMemory, source: str = "") -> list:
    def remember_preference(topic: str, value: str, tool_context: ToolContext) -> dict:
        """Remember a lasting user preference, or replace an older one on the same topic.

        Args:
          topic: What the preference is about: "study", "workout", "reading", "focus", "meeting",
            "work_tasks" or "personal_tasks".
          value: The preference, concise: a time window "HH:MM-HH:MM" or "priority=high".
        """
        r = mem.write(topic, value, source)
        _done(tool_context)
        return r

    return [remember_preference]
