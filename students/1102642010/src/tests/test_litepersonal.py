"""Offline tests: the full Google ADK pipeline runs with the rule-based MockLlm (no API key, no network)."""

import os

os.environ["LP_LLM"] = "mock"

import json  # noqa: E402

import pytest  # noqa: E402

from litepersonal.agent import Assistant  # noqa: E402
from litepersonal.checker import check_request, memory_accuracy  # noqa: E402
from litepersonal.config import Settings  # noqa: E402
from litepersonal.memory import AdaptiveMemory, StaticMemory, normalize_topic, route_topics  # noqa: E402
from litepersonal.parsing import parse_date, parse_window, pref_value  # noqa: E402
from litepersonal.scenarios import make_cases  # noqa: E402
from litepersonal.store import Store  # noqa: E402


@pytest.fixture
def settings():
    st = Settings.from_env()
    st.llm = "mock"
    return st


def bot(method, settings, user="u"):
    return Assistant(method, Store(":memory:", user), settings, llm="mock")


# ------------------------------------------------------------------------------------- parsing
def test_parsers():
    assert parse_window("from 7 PM to 9 PM") == ("19:00", "21:00")
    assert parse_window("between 6:30 AM and 7:30 AM") == ("06:30", "07:30")
    assert parse_window("8 to 10 AM") == ("08:00", "10:00")
    assert parse_date("tomorrow", "2026-03-02") == "2026-03-03"
    assert parse_date("on Monday", "2026-03-02") == "2026-03-09"  # strictly in the future
    assert pref_value("Mark my work tasks as high priority.") == "priority=high"
    assert route_topics("Book a study session on Friday.") == ["study"]
    assert route_topics("my workouts should be from 6 PM") == ["workout"]
    assert normalize_topic("Studying") == "study" and normalize_topic("work-tasks") == "work_tasks"


# ---------------------------------------------------------------------------------------- memory
def test_static_memory_is_write_once():
    s = Store(":memory:", "u")
    m = StaticMemory(s)
    assert m.save("study", "19:00-21:00")["status"] == "saved"
    r = m.save("studying", "08:00-10:00")
    assert r["status"] == "exists" and m.all() == [{"topic": "study", "value": "19:00-21:00"}]


def test_adaptive_memory_supersedes_and_retrieves():
    s = Store(":memory:", "u")
    m = AdaptiveMemory(s, k=2)
    m.write("study", "19:00-21:00")
    m.write("workout", "06:30-07:30")
    m.write("reading", "21:00-22:00")
    assert m.write("study", "19:00-21:00")["status"] == "unchanged"
    r = m.write("studying", "08:00-10:00")
    assert r["status"] == "updated" and r["previous"] == "19:00-21:00"
    active = {x["topic"]: x["value"] for x in s.memory("active")}
    assert active == {"study": "08:00-10:00", "workout": "06:30-07:30", "reading": "21:00-22:00"}
    ret = m.retrieve("Schedule a study session for tomorrow")
    assert ret["intents"] == ["study"] and ret["kept"][0]["value"] == "08:00-10:00"
    assert all(k["topic"] == "study" for k in ret["kept"])  # the stale value is never retrieved


def test_consolidation_bounds_memory():
    s = Store(":memory:", "u")
    m = AdaptiveMemory(s, capacity=5, history_per_topic=1)
    for i in range(6):
        s.next_turn()
        m.write("study", f"{8 + i:02d}:00-{9 + i:02d}:00")
    log = m.consolidate()
    assert len(s.memory("superseded")) == 1 and log["trimmed"]
    assert s.memory("active")[0]["value"] == "13:00-14:00"


# ------------------------------------------------------------------------------- ADK agent (mock)
DEMO = [
    "I prefer studying in the evening, from 7 PM to 9 PM.",
    "Schedule a study session for tomorrow.",
    "From now on, I prefer studying from 8 AM to 10 AM.",
    "Book a study session on Friday.",
]


def run_demo(method, settings):
    b = bot(method, settings)
    traces = [b.turn(msg, new_session=True) for msg in DEMO]
    return b, traces, [(e["date"], e["start"], e["end"]) for e in b.store.events()]


def test_adaptive_agent_learns_and_adapts(settings):
    b, traces, events = run_demo("adaptive", settings)
    assert events == [("2026-03-03", "19:00", "21:00"), ("2026-03-06", "08:00", "10:00")]
    assert [t["llm_calls"] for t in traces] == [1, 1, 1, 1]  # skip_summarization: one call per turn
    assert traces[3]["retrieval"]["kept"][0]["value"] == "08:00-10:00"
    assert any(e["type"] == "tool_call" and e["name"] == "remember_preference" for e in traces[2]["events"])


def test_static_agent_keeps_stale_preference(settings):
    _, traces, events = run_demo("static", settings)
    assert events[1] == ("2026-03-06", "19:00", "21:00")  # write-once memory: the update is lost
    assert traces[1]["llm_calls"] == 2  # get_preferences + create_schedule


def test_stateless_agent_uses_defaults(settings):
    _, traces, events = run_demo("stateless", settings)
    assert events == [("2026-03-03", "09:00", "10:00"), ("2026-03-06", "09:00", "10:00")]


def test_llm_call_limit_is_enforced(settings):
    settings.max_llm_calls = 1
    b = bot("static", settings)
    b.turn(DEMO[0], new_session=True)
    t = b.turn(DEMO[1], new_session=True)
    assert t["error"] and "max_llm_calls" in t["error"] and not b.store.events()


def test_time_conflict_is_rejected():
    from litepersonal.tools import task_tools

    s = Store(":memory:", "u")
    s.add_event("Call", "2026-03-03", "19:30", "20:00")
    create = task_tools(s)[0]
    r = create("Study", "2026-03-03", "19:00", "21:00", tool_context=None)
    assert r["status"] == "error" and "conflict" in r["message"]


# ---------------------------------------------------------------------------------- scenarios/eval
def test_scenarios_and_checker_oracle():
    for c in make_cases(30, seed=3):
        assert [t.kind for t in c.turns].count("request") == 5
        s = Store(":memory:", c.user)
        for t in c.turns:
            if t.kind != "request":
                assert pref_value(t.message) and route_topics(t.message), t.message
                continue
            e = t.expect
            assert e["topic"] in route_topics(t.message) and parse_date(t.message, "2026-03-02") == e["date"]
            before = s.snapshot()
            if e["kind"] == "event":
                s.add_event(e["topic"], e["date"], e["start"], e["end"])
            else:
                s.add_task("t", e["date"], e["priority"])
            assert check_request(e, before, s.snapshot())["pref_ok"]
        assert (
            memory_accuracy(c.truth, [{"topic": k, "value": v, "status": "active"} for k, v in c.truth.items()]) == 1.0
        )


def test_full_mock_evaluation(tmp_path, settings):
    from litepersonal.evaluate import run_experiment

    run = run_experiment(
        ["stateless", "static", "adaptive"], 3, settings=settings, llm="mock", out_root=tmp_path, log=lambda *_: None
    )
    summ = json.loads((run / "summary.json").read_text())
    assert summ["adaptive"]["pref"]["mean"] == 1.0 and summ["stateless"]["pref"]["mean"] == 0.0
    assert summ["static"]["pref_after_update"]["mean"] == 0.0 and summ["static"]["pref_retention"]["mean"] == 1.0
    assert summ["static"]["calls_per_request"]["mean"] > summ["adaptive"]["calls_per_request"]["mean"]
    assert "WARNING" in (run / "report.md").read_text()
    # resume: nothing left to do, same results
    again = run_experiment([], resume=run, settings=settings, log=lambda *_: None)
    assert json.loads((again / "summary.json").read_text())["adaptive"]["cases"] == 3


def test_web_api(tmp_path, monkeypatch, settings):
    from fastapi.testclient import TestClient

    import litepersonal.serve.app as webapp
    from litepersonal.evaluate import run_experiment

    monkeypatch.setattr(webapp, "DATA", tmp_path / "live")
    monkeypatch.setattr(webapp, "RESULTS", tmp_path)
    monkeypatch.setattr(webapp, "settings", settings)
    run_experiment(["static", "adaptive"], 1, settings=settings, llm="mock", out_root=tmp_path, log=lambda *_: None)
    c = TestClient(webapp.app)
    assert c.get("/api/info").json()["llm"] == "mock"
    body = {"method": "adaptive", "user": "t1", "message": DEMO[0], "new_session": True}
    lines = [json.loads(x) for x in c.post("/api/live/chat", json=body).text.splitlines()]
    assert lines[-1]["type"] == "final" and lines[-1]["state"]["memory"][0]["value"] == "19:00-21:00"
    body["message"] = DEMO[1]
    lines = [json.loads(x) for x in c.post("/api/live/chat", json=body).text.splitlines()]
    assert {"retrieval", "model_call", "tool_call", "tool_result", "final"} <= {x["type"] for x in lines}
    assert c.post("/api/live/chat", json={**body, "model": "not-allowed"}).status_code == 400
    assert c.post("/api/live/reset", json=body).json()["memory"] == []
    runs = c.get("/api/runs").json()
    d = c.get(f"/api/runs/{runs[0]['id']}").json()
    assert set(d["summary"]) == {"static", "adaptive"}
    case = c.get(f"/api/runs/{runs[0]['id']}/case", params={"method": "adaptive", "case": "case00"}).json()
    assert len(case["turns"]) == 10
    assert c.get("/api/runs/..%2Fx").status_code == 404
    real = tmp_path / "run-20261207-101722-gemini_3_5_flash_lite"  # real runs carry the model name (41 characters)
    (tmp_path / runs[0]["id"]).rename(real)
    assert c.get(f"/api/runs/{real.name}").status_code == 200
