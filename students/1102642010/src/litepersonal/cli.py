"""LitePersonal command line.

evaluate   run the benchmark (methods x test cases) -> results/run-*/report.md
report     rebuild summary.json + report.md of a run
check      self-test of the scenarios and the checker (no LLM)
chat       talk to the agent in the terminal
serve      web app: live agent with reasoning trace + experiment viewer
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def cmd_evaluate(a) -> None:
    from .agent import METHODS
    from .config import Settings
    from .evaluate import compare_models, run_experiment

    st = Settings.from_env()
    if a.max_llm_calls:
        st.max_llm_calls = a.max_llm_calls
    if a.resume:
        run = run_experiment([], resume=a.resume, settings=st, workers=a.workers)
        print((run / "report.md").read_text(encoding="utf-8"))
        return
    methods = a.methods or list(METHODS)
    models = a.models or [a.model or st.model]
    runs = []
    for m in models:
        if len(models) > 1:
            print(f"\n===== model: {m} =====", flush=True)
        runs.append(
            (m, run_experiment(methods, a.cases, seed=a.seed, model=m, llm=a.llm, settings=st, workers=a.workers))
        )
    print((runs[0][1] / "report.md").read_text(encoding="utf-8") if len(runs) == 1 else compare_models(runs))


def cmd_report(a) -> None:
    from .evaluate import build_report, write_summary

    write_summary(Path(a.run))
    rep = build_report(Path(a.run))
    (Path(a.run) / "report.md").write_text(rep, encoding="utf-8")
    print(rep)


def cmd_check(a) -> None:
    from .checker import check_request, memory_accuracy
    from .config import Settings
    from .memory import route_topics
    from .parsing import parse_date, pref_value
    from .scenarios import make_cases
    from .store import Store

    today = Settings.from_env().today
    bad = 0
    cases = make_cases(a.cases, a.seed, today)
    for c in cases:
        s = Store(":memory:", c.user)
        for t in c.turns:
            if t.kind == "request":  # oracle: create exactly the expected artifact, the checker must accept it
                e = t.expect
                assert parse_date(t.message, today) == e["date"], (t.message, e)
                assert e["topic"] in route_topics(t.message), (t.message, e)
                before = s.snapshot()
                if e["kind"] == "event":
                    s.add_event(e["topic"].capitalize(), e["date"], e["start"], e["end"])
                else:
                    s.add_task("task", e["date"], e["priority"])
                v = check_request(e, before, s.snapshot())
                bad += not v["pref_ok"]
            elif not pref_value(t.message) or not route_topics(t.message):
                print("unparseable statement:", t.message)
                bad += 1
        assert (
            memory_accuracy(c.truth, [{"topic": k, "value": v, "status": "active"} for k, v in c.truth.items()]) == 1.0
        )
    n = sum(1 for c in cases for t in c.turns)
    print(f"checked {len(cases)} cases / {n} turns: {'OK' if not bad else f'{bad} problems'}")
    sys.exit(1 if bad else 0)


def cmd_chat(a) -> None:
    from .agent import Assistant
    from .config import Settings, env_path
    from .store import Store

    st = Settings.from_env()
    store = Store(env_path("LP_DATA", "data") / "chat" / f"{a.method}__{a.user}.sqlite", a.user)
    bot = Assistant(a.method, store, st, model=a.model, llm=a.llm)
    print(f"LitePersonal [{a.method}] model={bot.model_name if bot.llm != 'mock' else 'mock'}  (/new session, /quit)")
    new = True
    while True:
        try:
            msg = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if msg in ("/quit", "/exit"):
            break
        if msg == "/new":
            new = True
            continue
        if not msg:
            continue
        t = bot.turn(msg, new_session=new)
        new = False
        for ev in t["events"]:
            if ev["type"] == "retrieval":
                kept = ", ".join(f"{k['topic']}={k['value']}" for k in ev["kept"]) or "nothing"
                print(f"  [memory] kept {kept}")
            elif ev["type"] == "tool_call":
                print(f"  [tool] {ev['name']}({ev['args']})")
        print(
            f"bot> {t['reply'] or t['error']}   ({t['llm_calls']} LLM calls, {t['in_tokens'] + t['out_tokens']} tokens)"
        )


def cmd_serve(a) -> None:
    import uvicorn

    print(f"LitePersonal web app: open http://localhost:{a.port} in your browser (Ctrl+C to stop)", flush=True)
    uvicorn.run("litepersonal.serve.app:app", host=a.host, port=a.port, log_level="info")


def main(argv=None) -> None:
    p = argparse.ArgumentParser(
        prog="litepersonal", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sp = p.add_subparsers(dest="cmd", required=True)
    e = sp.add_parser("evaluate", help="run the benchmark")
    e.add_argument("--methods", nargs="+", choices=["stateless", "static", "adaptive"])
    e.add_argument("--cases", type=int, default=10)
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--model", help="model id (default LP_MODEL)")
    e.add_argument("--models", nargs="+", help="run once per model and print a comparison")
    e.add_argument("--llm", choices=["adk", "mock"])
    e.add_argument("--max-llm-calls", type=int)
    e.add_argument("--workers", type=int, default=1)
    e.add_argument("--resume", help="continue an interrupted run directory")
    e.set_defaults(fn=cmd_evaluate)
    r = sp.add_parser("report")
    r.add_argument("run")
    r.set_defaults(fn=cmd_report)
    c = sp.add_parser("check")
    c.add_argument("--cases", type=int, default=50)
    c.add_argument("--seed", type=int, default=0)
    c.set_defaults(fn=cmd_check)
    ch = sp.add_parser("chat")
    ch.add_argument("--method", default="adaptive", choices=["stateless", "static", "adaptive"])
    ch.add_argument("--user", default="me")
    ch.add_argument("--model")
    ch.add_argument("--llm", choices=["adk", "mock"])
    ch.set_defaults(fn=cmd_chat)
    s = sp.add_parser("serve")
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(fn=cmd_serve)
    a = p.parse_args(argv)
    a.fn(a)
