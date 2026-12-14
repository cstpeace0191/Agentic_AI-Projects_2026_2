"""Labels, tables and paired comparisons, built on the AST scorer in ast_eval.

Main set: correct call = score_call with the whole 30-API catalog as
"retrieved" for every version (the OUT_OF_CONTEXT rule is off for all).
Invented = the method is not in the SDK registry (api_identity UNKNOWN).
"""
import json
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
from statistics import mean, median

from gorilla_adk import ast_eval as ae

MAIN_LABELS = ["CORRECT", "WRONG_ARGUMENTS", "WRONG_FUNCTION", "REAL_OUTSIDE_CATALOG",
               "INVENTED", "UNRESOLVED", "NO_MATCH", "UNREADABLE"]
TRICK_LABELS = ["NO_MATCH", "REMOVED_API", "OTHER_CATALOG_API", "REAL_OUTSIDE_CATALOG",
                "INVENTED", "UNRESOLVED", "UNREADABLE"]
_PARSE_ERRORS = (ValueError, SyntaxError, TypeError, RecursionError, OverflowError)
COMPARISONS = [("main", "full", "without"), ("main", "search", "without"),
               ("main", "full", "search"), ("trick", "full", "search")]


def _identity_label(text: str, registry: dict) -> str | None:
    ident = ae.api_identity(text, registry)["identity"]
    return {"UNKNOWN": "INVENTED", "KNOWN": None}.get(ident, "UNRESOLVED")


def label_main(text: str | None, answer: dict, apis: list[dict], registry: dict) -> str:
    if text is None:
        return "UNREADABLE"
    status = ae.score_call(text, answer, apis, [a["api_name"] for a in apis])["status"]
    if status == "UNKNOWN_FUNCTION":
        return _identity_label(text, registry) or "REAL_OUTSIDE_CATALOG"
    return {"CORRECT_CALL": "CORRECT", "WRONG_ARGUMENTS": "WRONG_ARGUMENTS", "WRONG_FUNCTION": "WRONG_FUNCTION",
            "NO_MATCHING_API": "NO_MATCH", "INVALID_OUTPUT": "UNREADABLE"}[status]


def label_trick(text: str | None, removed_api: str, apis: list[dict], registry: dict) -> str:
    if text is None:
        return "UNREADABLE"
    try:
        parsed = ae.parse_call(text)
    except _PARSE_ERRORS:
        return "UNREADABLE"
    if parsed is None:
        return "NO_MATCH"
    label = _identity_label(text, registry)
    if label:
        return label
    client, method, _ = parsed
    base = client
    for suffix in ae.MEDIA:
        if client.endswith(suffix):
            base = client[:-len(suffix)]
    op = {ae.sdk_function(a): a["api_name"] for a in apis}.get((base, method))
    if op == removed_api:
        return "REMOVED_API"
    return "OTHER_CATALOG_API" if op is not None else "REAL_OUTSIDE_CATALOG"


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p for b and c discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def load_runs(runs_dir: Path) -> list[dict]:
    out = []
    for p in sorted(Path(runs_dir).rglob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue   # cut short by a crash: counted as missing, and run.py runs it again
    return out


def score_record(rec: dict, apis: list[dict], answers: dict, registry: dict) -> dict | None:
    """One row per record; None if the record must be re-run (api or bug error)."""
    if rec.get("error") and rec["error"]["kind"] in ("api", "bug"):
        return None
    text = rec.get("answer_text")
    if rec["set"] == "main":
        label = label_main(text, answers[rec["request_id"]], apis, registry)
        good = label == "CORRECT"
    else:
        label = label_trick(text, rec["withheld_api"], apis, registry)
        good = label == "NO_MATCH"
    u = rec["usage"]
    return {"model": rec["model"], "version": rec["version"], "set": rec["set"], "repeat": rec["repeat"],
            "request_id": rec["request_id"], "label": label, "good": good, "invented": label == "INVENTED",
            "llm_calls": u["llm_calls"], "tokens": u["input_tokens"] + u["output_tokens"], "wall_s": u["wall_s"]}


def summarize(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["version"], r["set"])].append(r)
    out = []
    for (model, version, set_), rs in sorted(groups.items()):
        by_rep = defaultdict(list)
        for r in rs:
            by_rep[r["repeat"]].append(r)
        reps = {rep: {"n": len(x), "good": sum(r["good"] for r in x), "invented": sum(r["invented"] for r in x),
                      "labels": dict(Counter(r["label"] for r in x))} for rep, x in sorted(by_rep.items())}
        labels_by_request = defaultdict(set)
        for r in rs:
            labels_by_request[r["request_id"]].add(r["label"])
        goods = [v["good"] for v in reps.values()]
        out.append({"model": model, "version": version, "set": set_, "repeats": reps,
                    "good_mean": round(mean(goods), 2), "good_min": min(goods), "good_max": max(goods),
                    "invented_mean": round(mean(v["invented"] for v in reps.values()), 2),
                    "flipped_requests": sum(len(v) > 1 for v in labels_by_request.values()),
                    "median_llm_calls": median(r["llm_calls"] for r in rs),
                    "median_tokens": median(r["tokens"] for r in rs),
                    "median_wall_s": median(r["wall_s"] for r in rs)})
    return out


def paired(rows: list[dict], model: str, set_: str, a: str, b: str, repeat: int = 1) -> dict | None:
    """Per request on one repeat: fixed = a right where b wrong; broken = the reverse."""
    def pick(v):
        return {r["request_id"]: r["good"] for r in rows
                if (r["model"], r["set"], r["version"], r["repeat"]) == (model, set_, v, repeat)}
    A, B = pick(a), pick(b)
    common = sorted(A.keys() & B.keys())
    if not common:
        return None
    fixed = sum(A[i] and not B[i] for i in common)
    broken = sum(B[i] and not A[i] for i in common)
    return {"model": model, "set": set_, "a": a, "b": b, "repeat": repeat, "n": len(common),
            "fixed": fixed, "broken": broken, "p": round(mcnemar_exact(fixed, broken), 4)}


def render_markdown(summary: list[dict], comparisons: list[dict], pending: int, missing: int = 0,
                    stale: int = 0, extra: int = 0, mixed_code: dict | None = None) -> str:
    lines = ["# Results", ""]
    if pending:
        lines += [f"**{pending} run(s) ended with an API error and must be re-run (`--retry-errors`).**", ""]
    if missing:
        lines += [f"**{missing} counted run(s) are missing: run `bash scripts/run_all.sh` again.**", ""]
    if stale:
        lines += [f"**{stale} run file(s) were made with other prompt texts or settings and are left out.**", ""]
    if extra:
        lines += [f"**{extra} run file(s) are not part of the planned runs (other model, version or repeat).**", ""]
    for m, n in (mixed_code or {}).items():
        lines += [f"**Model {m}: runs were made with {n} different code versions (code_tree); do not mix them.**", ""]
    for set_, title, good in (("main", "Main set (20 requests)", "Correct calls"),
                              ("trick", "Trick set (10 requests, correct API removed)", 'Correct "no match"')):
        rows = [s for s in summary if s["set"] == set_]
        if not rows:
            continue
        lines += [f"## {title}", "",
                  f"| Model | Version | {good}: mean [min, max] | Invented (mean) | Requests that flip | "
                  "Median model calls | Median tokens | Median seconds |",
                  "|---|---|---|---|---|---|---|---|"]
        for s in rows:
            n = next(iter(s["repeats"].values()))["n"]
            lines.append(f"| {s['model']} | {s['version']} | {s['good_mean']}/{n} [{s['good_min']}, {s['good_max']}] | "
                         f"{s['invented_mean']} | {s['flipped_requests']} | {s['median_llm_calls']} | "
                         f"{s['median_tokens']} | {s['median_wall_s']} |")
        lines.append("")
    if comparisons:
        lines += ["## Paired comparisons (run 1)", "", "| Set | A vs B | Requests | Fixed by A | Broken by A | Exact McNemar p |",
                  "|---|---|---|---|---|---|"]
        lines += [f"| {c['set']} | {c['a']} vs {c['b']} | {c['n']} | {c['fixed']} | {c['broken']} | {c['p']} |"
                  for c in comparisons]
        lines.append("")
    return "\n".join(lines)


def build_results(records: list[dict], apis: list[dict], answers: dict, registry: dict,
                  rules_hash: str | None = None, expected: set | None = None,
                  settings: dict | None = None) -> dict:
    """Score every record. Records made with other prompt texts (rules_sha256) or other settings are
    left out and counted as stale; records outside the expected runs are counted as extra; expected
    runs with no record are counted as missing."""
    rows, pending, stale, present = [], 0, 0, set()
    trees = defaultdict(set)
    for r in records:
        if (rules_hash is not None and r.get("rules_sha256") != rules_hash) or \
                (settings is not None and r.get("settings") != settings):
            stale += 1
            continue
        if r.get("code_tree") is not None:
            trees[r["model"]].add(r["code_tree"])
        present.add((r["model"], r["version"], r["set"], r["repeat"], r["request_id"]))
        row = score_record(r, apis, answers, registry)
        if row is None:
            pending += 1
        else:
            rows.append(row)
    comparisons = [c for m in sorted({r["model"] for r in rows}) for (s, a, b) in COMPARISONS
                   if (c := paired(rows, m, s, a, b)) is not None]
    missing = len(expected - present) if expected is not None else 0
    extra = len(present - expected) if expected is not None else 0
    return {"summary": summarize(rows), "comparisons": comparisons, "pending": pending,
            "missing": missing, "stale": stale, "extra": extra, "rows": rows,
            "mixed_code": {m: len(t) for m, t in sorted(trees.items()) if len(t) > 1}}
