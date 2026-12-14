"""Turn scored records into the paper's tables and figures.

    python -m t2i_copilot.analyze --run runs/drawbench --out results/drawbench

Writes summary.csv, summary.md (paste into the paper) and two figures.
Relative gain is computed the way the paper reports it:
    gain(C) = (mean VQAScore(C) - mean VQAScore(C0)) / mean VQAScore(C0) * 100
on the prompts that both conditions completed, with a 95% paired bootstrap CI.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from statistics import mean

from .copilot import CONDITION_IDS

ORDER = ["direct", "full", "no_interp", "no_loop", "no_edit", "hitl", "cost_aware"]


def load(run: Path) -> list[dict]:
    f = run / "records_scored.jsonl"
    if not f.exists():
        f = run / "records.jsonl"
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def paired_gain(base: dict[str, float], cond: dict[str, float], n_boot: int = 2000, seed: int = 0):
    ids = sorted(set(base) & set(cond))
    if not ids:
        return None, None, None, 0
    b = [base[i] for i in ids]
    c = [cond[i] for i in ids]
    g = (mean(c) - mean(b)) / mean(b) * 100
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        idx = [rng.randrange(len(ids)) for _ in ids]
        bb, cc = mean(b[j] for j in idx), mean(c[j] for j in idx)
        boots.append((cc - bb) / bb * 100)
    boots.sort()
    return g, boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)], len(ids)


def summarise(recs: list[dict]) -> list[dict]:
    by: dict[str, list[dict]] = {}
    for r in recs:
        by.setdefault(r["condition"], []).append(r)
    base = {r["id"]: r["vqascore"] for r in by.get("direct", []) if "vqascore" in r}
    rows = []
    for cond in [c for c in ORDER if c in by]:
        rs = by[cond]
        ok = [r for r in rs if "error" not in r]
        scored = {r["id"]: r["vqascore"] for r in ok if "vqascore" in r}
        g, lo, hi, n_pair = paired_gain(base, scored) if cond != "direct" and base else (None, None, None, 0)
        rows.append({
            "id": CONDITION_IDS[cond], "condition": cond, "n": len(rs), "errors": len(rs) - len(ok),
            "vqascore": round(mean(scored.values()), 4) if scored else None,
            "gain_vs_C0_%": None if g is None else round(g, 2),
            "ci95": None if g is None else f"[{lo:.2f}, {hi:.2f}]",
            "paired_n": n_pair,
            "rounds": round(mean(r.get("n_rounds", 1) for r in ok), 2) if ok else None,
            "tokens": round(mean(r["usage"]["total_tokens"] for r in ok)) if ok else None,
            "image_calls": round(mean(r["usage"]["image_calls"] for r in ok), 2) if ok else None,
            "seconds": round(mean(r["usage"]["seconds"] for r in ok), 1) if ok else None,
        })
    return rows


def to_markdown(rows: list[dict]) -> str:
    cols = ["id", "condition", "n", "errors", "vqascore", "gain_vs_C0_%", "ci95", "rounds", "tokens",
            "image_calls", "seconds"]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join("" if r[c] is None else str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def plot_rounds(recs: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(5, 3.2))
    for cond, style in [("full", "-o"), ("cost_aware", "--s")]:
        per_round: dict[int, list[float]] = {}
        for r in recs:
            if r.get("condition") != cond or "rounds" not in r:
                continue
            best = 0.0
            for rd in r["rounds"]:
                if rd["evaluation"]:
                    best = max(best, (rd["evaluation"]["alignment_score"] + rd["evaluation"]["aesthetic_score"]) / 2)
                per_round.setdefault(rd["index"], []).append(best)
        if per_round:
            xs = sorted(per_round)
            ax.plot(xs, [mean(per_round[x]) for x in xs], style, label=CONDITION_IDS[cond] + " " + cond)
    ax.set_xlabel("Round")
    ax.set_ylabel("Best evaluator score so far (0-10)")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def plot_cost(rows: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pts = [r for r in rows if r["vqascore"] is not None and r["tokens"] is not None]
    if not pts:
        return
    fig, ax = plt.subplots(figsize=(5, 3.2))
    ax.scatter([r["tokens"] for r in pts], [r["vqascore"] for r in pts], color="#2a6fdb")
    for r in pts:
        ax.annotate(r["id"], (r["tokens"], r["vqascore"]), textcoords="offset points", xytext=(4, 4), fontsize=8)
    ax.set_xlabel("Mean tokens per image")
    ax.set_ylabel("Mean VQAScore")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    recs = load(Path(args.run))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = summarise(recs)
    import csv
    with (out / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (out / "summary.md").write_text(to_markdown(rows) + "\n", encoding="utf-8")
    plot_rounds(recs, out / "score_vs_rounds.png")
    plot_cost(rows, out / "score_vs_tokens.png")
    print(to_markdown(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
