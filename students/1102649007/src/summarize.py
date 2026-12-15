"""Summarise run files: accuracy, cost per question and paired tests.

For each model, dataset and thinking level it prints, per trigger:
accuracy, how often the second call was needed, model calls and tokens per
question, seconds per question, and how often the reasoning was longer than
the 256 tokens the original code allowed. Then, for each pair of triggers, an
exact McNemar test on the questions both runs answered.

Two accuracies are shown: the strict pipeline of the paper's code, and a
fallback score that reads the answer from the end of the reasoning when the
answer step returned none (see scoring.fallback_from_reasoning).

Usage: .venv/bin/python summarize.py
"""

import signal
# Let "| head" end this script quietly instead of with a BrokenPipeError.
signal.signal(signal.SIGPIPE, signal.SIG_DFL)

import argparse
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from scipy.stats import binomtest

from pas import scoring

RUNS = Path(__file__).resolve().parent / "results" / "runs"
NAMES = {"101": "step by step", "201": "plan (PS)", "305": "detailed plan (PS+)", "307": "detailed plan (PS+)"}


def load_runs():
    groups = defaultdict(dict)  # (model, dataset, thinking, tag) -> trigger -> rows
    for path in sorted(RUNS.glob("*/*.jsonl")):
        if path.parent.name == "fake":
            continue
        rows = [json.loads(line) for line in path.open()]
        if not rows:
            continue
        r0 = rows[0]
        tag = path.stem.split(f"think_{r0['thinking_level']}")[-1].lstrip("-") or "main"
        groups[(r0["model"], r0["dataset"], r0["thinking_level"], tag)][r0["trigger"]] = rows
    return groups


def tokens(row):
    return sum((row.get(k) or {}).get("total_tokens") or 0 for k in ("call_reason", "call_answer"))


def fallback_correct(row) -> bool:
    """Correct under the fallback score: the strict answer, else the one stated in the reasoning."""
    if row["pred"] is not None:
        return row["correct"]
    pred = scoring.fallback_from_reasoning(row["dataset"], row["reasoning"])
    return scoring.is_correct(row["dataset"], pred, row["gold"])


def describe(rows):
    n = len(rows)
    calls = sum(1 + (r["answer_path"] == "second_call") for r in rows)
    long = sum(((r.get("call_reason") or {}).get("output_tokens") or 0) > 256 for r in rows)
    return {
        "n": n,
        "accuracy": 100 * sum(r["correct"] for r in rows) / n,
        "accuracy_fallback": 100 * sum(fallback_correct(r) for r in rows) / n,
        "second_call_pct": 100 * sum(r["answer_path"] == "second_call" for r in rows) / n,
        "calls_per_q": calls / n,
        "tokens_per_q": sum(tokens(r) for r in rows) / n,
        "seconds_per_q": sum(r["seconds"] for r in rows) / n,
        "over_256_pct": 100 * long / n,
        "no_answer": sum(r["pred"] is None for r in rows),
    }


def mcnemar(a_rows, b_rows, key=lambda r: r["correct"]):
    a = {r["id"]: key(r) for r in a_rows}
    b = {r["id"]: key(r) for r in b_rows}
    shared = a.keys() & b.keys()
    only_a = sum(a[i] and not b[i] for i in shared)
    only_b = sum(b[i] and not a[i] for i in shared)
    p = binomtest(only_a, only_a + only_b, 0.5).pvalue if only_a + only_b else 1.0
    return len(shared), only_a, only_b, p


def main():
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args()
    for (model, dataset, thinking, tag), by_trigger in sorted(load_runs().items()):
        if tag == "probe":
            continue
        print(f"\n== {model} | {dataset} | thinking {thinking} | {tag}")
        print(f"{'trigger':24} {'n':>4} {'acc %':>6} {'fb acc %':>8} {'2nd call %':>10} {'calls/q':>8} "
              f"{'tokens/q':>9} {'s/q':>6} {'>256 tok %':>10} {'no ans':>7}")
        for trig, rows in sorted(by_trigger.items()):
            d = describe(rows)
            print(f"{trig + ' ' + NAMES.get(trig, ''):24} {d['n']:>4} {d['accuracy']:>6.1f} {d['accuracy_fallback']:>8.1f} "
                  f"{d['second_call_pct']:>10.0f} {d['calls_per_q']:>8.2f} {d['tokens_per_q']:>9.0f} "
                  f"{d['seconds_per_q']:>6.1f} {d['over_256_pct']:>10.0f} {d['no_answer']:>7}")
        for t1, t2 in combinations(sorted(by_trigger), 2):
            n, only1, only2, p = mcnemar(by_trigger[t1], by_trigger[t2])
            print(f"  McNemar {t1} vs {t2}: {n} shared, only {t1} right {only1}, "
                  f"only {t2} right {only2}, p = {p:.3f}")
            n, only1, only2, p = mcnemar(by_trigger[t1], by_trigger[t2], fallback_correct)
            print(f"    with fallback: only {t1} right {only1}, only {t2} right {only2}, p = {p:.3f}")


if __name__ == "__main__":
    main()
