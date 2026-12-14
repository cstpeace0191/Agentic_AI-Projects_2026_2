"""Evaluation: every method x every test case, same model, same scripted conversation, same LLM-call budget.

results/run-<time>[-<model>]/
  meta.json                     settings of the run
  cases/<method>/<case>.json    full transcript: every turn's ADK trace + checker verdict (written as it finishes)
  cases/<method>/<case>.sqlite  the simulated user's database after the case
  summary.json, report.md       aggregate metrics (rebuilt with `python -m litepersonal report <run>`)

A run can be resumed (`--resume <run dir>`): finished cases are skipped. Useful with free-tier daily quotas.
"""

from __future__ import annotations

import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .agent import METHODS, Assistant
from .checker import check_request, memory_accuracy
from .config import Settings, env_path
from .models import FatalModelError
from .scenarios import Case, case_dict, make_cases
from .store import Store

RESULTS = env_path("LP_RESULTS", "results")
PHASES = ["acquire", "after_update", "retention"]


def slug(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in s).strip("_")[:40]


def run_case(method: str, case: Case, settings: Settings, model: str, llm: str, out: Path, log=print) -> dict:
    db = out.with_suffix(".sqlite")
    if db.exists():
        db.unlink()
    store = Store(db, case.user)
    for e in case.seed_events:
        store.add_event(e["title"], e["date"], e["start"], e["end"])
    bot = Assistant(method, store, settings, model=model, llm=llm)
    turns = []
    for i, t in enumerate(case.turns):
        before = store.snapshot()
        trace = bot.turn(t.message, new_session=True)  # every turn is a new session: only long-term memory carries over
        rec = {"idx": i, "message": t.message, "kind": t.kind, "phase": t.phase, "trace": trace}
        if t.kind == "request":
            rec["check"] = check_request(t.expect, before, store.snapshot())
        turns.append(rec)
        verdict = (
            ("OK " if rec["check"]["pref_ok"] else "FAIL" if rec["check"]["success"] else "MISS")
            if "check" in rec
            else "    "
        )
        log(
            f"[{method}/{case.id}] {i + 1:>2}/{len(case.turns)} {t.kind:<10} {verdict} calls={trace['llm_calls']} "
            f"tok={trace['in_tokens'] + trace['out_tokens']:>5}  {trace['reply'][:70]!r}{'  ERR ' + trace['error'] if trace['error'] else ''}"
        )
    final = store.snapshot()
    store.close()
    res = {
        "method": method,
        "case": case_dict(case),
        "turns": turns,
        "final": final,
        "memory_accuracy": memory_accuracy(case.truth, final["memory"]) if method != "stateless" else None,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def run_experiment(
    methods: list[str],
    n_cases: int = 10,
    *,
    seed: int = 0,
    model: str | None = None,
    llm: str | None = None,
    settings: Settings | None = None,
    workers: int = 1,
    out_root: str | Path | None = None,
    resume: str | Path | None = None,
    log=print,
) -> Path:
    settings = settings or Settings.from_env()
    model, llm = model or settings.model, llm or settings.llm
    if resume:
        run_dir = Path(resume)
        meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
        methods, n_cases, seed, model, llm = meta["methods"], meta["cases"], meta["seed"], meta["model"], meta["llm"]
        settings.max_llm_calls = meta["max_llm_calls"]
    else:
        tag = "" if llm == "mock" and model == settings.model else f"-{slug(model if llm != 'mock' else 'mock')}"
        run_dir = Path(out_root or RESULTS) / f"run-{time.strftime('%Y%m%d-%H%M%S')}{tag}"
        run_dir.mkdir(parents=True, exist_ok=True)
        meta = {
            "methods": methods,
            "cases": n_cases,
            "seed": seed,
            "model": model if llm != "mock" else "mock-rule-based",
            "llm": llm,
            "max_llm_calls": settings.max_llm_calls,
            "retrieval_k": settings.retrieval_k,
            "today": settings.today,
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    cases = make_cases(n_cases, seed, settings.today)
    jobs = [(m, c) for c in cases for m in methods if not (run_dir / "cases" / m / f"{c.id}.json").exists()]
    log(
        f"{run_dir.name}: {len(jobs)} of {len(cases) * len(methods)} (method, case) runs to do; model={meta['model']} "
        f"max_llm_calls={settings.max_llm_calls}"
    )

    def job(mc):
        m, c = mc
        return run_case(m, c, settings, model, llm, run_dir / "cases" / m / f"{c.id}.json", log)

    try:
        if workers > 1:
            with ThreadPoolExecutor(workers) as ex:
                list(ex.map(job, jobs))
        else:
            for j in jobs:
                job(j)
    except FatalModelError as e:
        log(
            f"\nSTOPPED: {e}\nFinished cases are saved; continue later with:  python -m litepersonal evaluate --resume {run_dir}"
        )
    write_summary(run_dir)
    (run_dir / "report.md").write_text(build_report(run_dir), encoding="utf-8")
    log(f"\nresults -> {run_dir}")
    return run_dir


# ======================================================================== metrics
def _ms(xs: list[float]) -> dict | None:
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return {"mean": statistics.fmean(xs), "std": statistics.pstdev(xs) if len(xs) > 1 else 0.0, "n": len(xs)}


def load_cases(run_dir: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for f in sorted((Path(run_dir) / "cases").glob("*/*.json")):
        out.setdefault(f.parent.name, []).append(json.loads(f.read_text(encoding="utf-8")))
    return out


def summarize_method(results: list[dict]) -> dict:
    per_case = []
    for r in results:
        reqs = [t for t in r["turns"] if "check" in t]
        tr = [t["trace"] for t in r["turns"]]
        row = {
            "success": statistics.fmean(t["check"]["success"] for t in reqs),
            "pref": statistics.fmean(t["check"]["pref_ok"] for t in reqs),
            "calls_per_turn": statistics.fmean(x["llm_calls"] for x in tr),
            "calls_per_request": statistics.fmean(t["trace"]["llm_calls"] for t in reqs),
            "tokens_per_turn": statistics.fmean(x["in_tokens"] + x["out_tokens"] for x in tr),
            "tokens_per_request": statistics.fmean(t["trace"]["in_tokens"] + t["trace"]["out_tokens"] for t in reqs),
            "calls_total": sum(x["llm_calls"] for x in tr),
            "tokens_total": sum(x["in_tokens"] + x["out_tokens"] for x in tr),
            "errors": sum(1 for x in tr if x["error"]),
            "memory_accuracy": r["memory_accuracy"],
        }
        for ph in PHASES:
            ts = [t for t in reqs if t["phase"] == ph]
            row[f"pref_{ph}"] = statistics.fmean(t["check"]["pref_ok"] for t in ts) if ts else None
        per_case.append(row)
    keys = per_case[0].keys() if per_case else []
    agg = {k: _ms([row[k] for row in per_case]) for k in keys}
    agg["cases"] = len(per_case)
    agg["calls_sum"] = sum(row["calls_total"] for row in per_case)
    agg["tokens_sum"] = sum(row["tokens_total"] for row in per_case)
    return agg


def write_summary(run_dir: Path) -> dict:
    data = load_cases(run_dir)
    summ = {m: summarize_method(data[m]) for m in METHODS if m in data}
    (Path(run_dir) / "summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    return summ


def _pct(x: dict | None) -> str:
    return "n/a" if not x else f"{100 * x['mean']:.1f}% ±{100 * x['std']:.1f}"


def _num(x: dict | None, nd: int = 2) -> str:
    return "n/a" if not x else f"{x['mean']:.{nd}f} ±{x['std']:.{nd}f}"


def build_report(run_dir: Path) -> str:
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    summ = (
        json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
        if (run_dir / "summary.json").exists()
        else write_summary(run_dir)
    )
    L = [
        f"# LitePersonal results - {run_dir.name}",
        "",
        f"Model `{meta['model']}` (backend `{meta['llm']}`) - {meta['cases']} test cases x 10 turns - seed {meta['seed']} - "
        f"max_llm_calls {meta['max_llm_calls']} - retrieval budget K={meta['retrieval_k']} - mean ± std over cases",
        "",
    ]
    if meta["llm"] == "mock":
        L += [
            "> **WARNING**: offline mock model (rule-based). This checks the pipeline only; it is not a research result.",
            "",
        ]
    L += [
        "## Main results",
        "",
        "| Method | Cases | Task success | Preference accuracy | Memory accuracy | LLM calls / turn | Tokens / turn | Total LLM calls | Total tokens |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for m, a in summ.items():
        L.append(
            f"| {METHODS[m]} | {a['cases']} | {_pct(a['success'])} | {_pct(a['pref'])} | {_pct(a['memory_accuracy'])} | "
            f"{_num(a['calls_per_turn'])} | {_num(a['tokens_per_turn'], 0)} | {a['calls_sum']} | {a['tokens_sum']} |"
        )
    L += [
        "",
        "## Preference accuracy by phase",
        "",
        "| Method | Acquire (learned once) | After update (preference changed) | Retention (other preference kept) |",
        "|---|---|---|---|",
    ]
    for m, a in summ.items():
        L.append(
            f"| {METHODS[m]} | {_pct(a['pref_acquire'])} | {_pct(a['pref_after_update'])} | {_pct(a['pref_retention'])} |"
        )
    L += [
        "",
        "## Cost of scheduling requests",
        "",
        "| Method | LLM calls / request | Tokens / request | Turns stopped by errors or the call limit |",
        "|---|---|---|---|",
    ]
    for m, a in summ.items():
        errs = round(a["errors"]["mean"] * a["cases"]) if a["errors"] else 0
        L.append(f"| {METHODS[m]} | {_num(a['calls_per_request'])} | {_num(a['tokens_per_request'], 0)} | {errs} |")
    L += [
        "",
        "## Definitions",
        "",
        "- **Task success**: the requested event (right activity and date) or task (right due date) was created.",
        "- **Preference accuracy**: the artifact also follows the preference active at that time (exact time window or priority).",
        "- **Memory accuracy**: share of topics whose active stored value equals the final ground truth at the end of the case.",
        "- **LLM calls / tokens**: counted per model call by an ADK `after_model_callback` (usage metadata from the provider).",
        "- Every turn runs in a new ADK session, so earlier preferences are only available through long-term memory.",
        "- Replay every turn in the web viewer: `python -m litepersonal serve`.",
    ]
    return "\n".join(L) + "\n"


def compare_models(runs: list[tuple[str, Path]]) -> str:
    L = [
        "# Model comparison",
        "",
        "| Model | Method | Task success | Preference accuracy | LLM calls / turn | Tokens / turn | Run |",
        "|---|---|---|---|---|---|---|",
    ]
    for model, d in runs:
        summ = json.loads((Path(d) / "summary.json").read_text(encoding="utf-8"))
        for m, a in summ.items():
            L.append(
                f"| {model} | {METHODS[m]} | {_pct(a['success'])} | {_pct(a['pref'])} | {_num(a['calls_per_turn'])} | "
                f"{_num(a['tokens_per_turn'], 0)} | {Path(d).name} |"
            )
    return "\n".join(L) + "\n"
