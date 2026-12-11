"""Build result tables from results/<condition>.jsonl.

    python -m gst.report --results results

Writes into the results folder:
    summary.md          all tables in Markdown (paste into slides / README)
    accuracy_strict.csv, accuracy_lenient.csv, errors.csv, cost.csv, mcnemar.csv
    examples.md         cases where Template and CoT disagree (for the slides)
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from .checker import ERROR_TYPES
from .data import CATEGORIES, GROUPS
from .prompts import CONDITION_LABELS, CONDITIONS
from .stats import mcnemar_exact, paired_counts

PAIRS = [
    ("none", "cot"),
    ("none", "template"),
    ("cot", "template"),
    ("template", "template_reval"),
    ("none", "none_reval"),
    ("none_reval", "template_reval"),
]


def load_results(folder: Path) -> dict[str, list[dict]]:
    results = {}
    for condition in CONDITIONS:
        path = folder / f"{condition}.jsonl"
        if path.exists():
            rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
            # keep the last record per id (a case may have been re-run)
            results[condition] = list({r["id"]: r for r in rows}.values())
    return results


def _pct(values) -> str:
    values = list(values)
    return f"{100 * sum(values) / len(values):.1f}" if values else "-"


def accuracy_table(results, mode: str):
    categories = [c for c in CATEGORIES if any(r["category"] == c for rows in results.values() for r in rows)]
    header = ["Condition"] + categories + ["Non-Live", "Live", "Relevancy", "Average", "N"]
    table = [header]
    for condition, rows in results.items():
        by_cat = defaultdict(list)
        for r in rows:
            by_cat[r["category"]].append(r[f"{mode}_correct"])
        cat_acc = {c: (sum(v) / len(v)) for c, v in by_cat.items() if v}
        groups = defaultdict(list)
        for c, acc in cat_acc.items():
            groups[GROUPS[c]].append(acc)
        line = [CONDITION_LABELS[condition]]
        line += [f"{100 * cat_acc[c]:.1f}" if c in cat_acc else "-" for c in categories]
        line += [f"{100 * mean(groups[g]):.1f}" if groups[g] else "-" for g in ("Non-Live", "Live", "Relevancy")]
        line.append(f"{100 * mean(cat_acc.values()):.1f}" if cat_acc else "-")  # unweighted over categories
        line.append(str(len(rows)))
        table.append(line)
    return table


def error_table(results):
    table = [["Condition"] + ERROR_TYPES + ["total wrong"]]
    for condition, rows in results.items():
        counts = Counter(r["strict_error"] for r in rows if not r["strict_correct"])
        table.append([CONDITION_LABELS[condition]] + [str(counts.get(e, 0)) for e in ERROR_TYPES]
                     + [str(sum(counts.values()))])
    return table


def cost_table(results):
    table = [["Condition", "Input tokens", "Output tokens", "Thinking tokens", "Latency (s)",
              "Model calls / case", "Validator triggered %", "Fixed by retry %", "Broken by retry %"]]
    for condition, rows in results.items():
        triggered = [r for r in rows if r.get("validator_rounds")]
        fixed = [r for r in triggered if r["strict_correct"] and not r.get("first_strict_correct")]
        broken = [r for r in triggered if r.get("first_strict_correct") and not r["strict_correct"]]
        reval = CONDITIONS[condition][1]
        table.append([
            CONDITION_LABELS[condition],
            f"{mean(r['tokens_input'] for r in rows):.0f}",
            f"{mean(r['tokens_output'] for r in rows):.0f}",
            f"{mean(r['tokens_thoughts'] for r in rows):.0f}",
            f"{mean(r['latency_s'] for r in rows):.2f}",
            f"{mean(r['model_calls'] for r in rows):.2f}",
            f"{100 * len(triggered) / len(rows):.1f}" if reval else "-",
            f"{100 * len(fixed) / len(triggered):.1f}" if reval and triggered else "-",
            f"{100 * len(broken) / len(triggered):.1f}" if reval and triggered else "-",
        ])
    return table


def mcnemar_table(results, mode: str = "strict"):
    table = [["A", "B", "N", "only A right", "only B right", "p (exact McNemar)"]]
    for a, b in PAIRS:
        if a in results and b in results:
            ra = {r["id"]: r[f"{mode}_correct"] for r in results[a]}
            rb = {r["id"]: r[f"{mode}_correct"] for r in results[b]}
            n, only_a, only_b = paired_counts(ra, rb)
            table.append([CONDITION_LABELS[a], CONDITION_LABELS[b], str(n), str(only_a), str(only_b),
                          f"{mcnemar_exact(only_a, only_b):.3f}"])
    return table


def to_markdown(table) -> str:
    lines = ["| " + " | ".join(table[0]) + " |", "|" + "---|" * len(table[0])]
    lines += ["| " + " | ".join(row) + " |" for row in table[1:]]
    return "\n".join(lines)


def write_csv(table, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(table)


def examples(results, a="cot", b="template", limit=5) -> str:
    if a not in results or b not in results:
        return ""
    ra = {r["id"]: r for r in results[a]}
    rb = {r["id"]: r for r in results[b]}
    out = []
    for winner, loser, title in ((b, a, f"{CONDITION_LABELS[b]} right, {CONDITION_LABELS[a]} wrong"),
                                 (a, b, f"{CONDITION_LABELS[a]} right, {CONDITION_LABELS[b]} wrong")):
        rw = ra if winner == a else rb
        rl = rb if winner == a else ra
        ids = [i for i in rw if i in rl and rw[i]["strict_correct"] and not rl[i]["strict_correct"]]
        out.append(f"## {title} ({len(ids)} cases)\n")
        for case_id in ids[:limit]:
            out.append(f"### {case_id} - {CONDITION_LABELS[loser]} error: {rl[case_id]['strict_error']}\n")
            for cond, rec in ((winner, rw[case_id]), (loser, rl[case_id])):
                out.append(f"**{CONDITION_LABELS[cond]}**\n\n```text\n{rec['final_reply'][:1500]}\n```\n")
    return "\n".join(out)


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--results", default="results")
    args = p.parse_args(argv)
    folder = Path(args.results)
    results = load_results(folder)
    if not results:
        raise SystemExit(f"no <condition>.jsonl files in {folder}")

    sections = {
        "Accuracy, strict reading (%)": ("accuracy_strict.csv", accuracy_table(results, "strict")),
        "Accuracy, lenient reading (%)": ("accuracy_lenient.csv", accuracy_table(results, "lenient")),
        "Errors by type (strict, counts)": ("errors.csv", error_table(results)),
        "Cost per case (means) and Revalidation Loop": ("cost.csv", cost_table(results)),
        "Paired McNemar tests (strict)": ("mcnemar.csv", mcnemar_table(results)),
    }
    md = ["# Results\n",
          "Average = unweighted mean over categories. Group columns follow the paper (Non-Live / Live / Relevancy).\n"]
    for title, (filename, table) in sections.items():
        write_csv(table, folder / filename)
        md.append(f"## {title}\n\n{to_markdown(table)}\n")
    (folder / "summary.md").write_text("\n".join(md), encoding="utf-8")
    (folder / "examples.md").write_text(examples(results), encoding="utf-8")
    print("\n".join(md))
    print(f"Wrote tables to {folder}/")


if __name__ == "__main__":
    main()
