"""Summarise rewind_retry_experiment.py results into a Markdown table.

Usage: .venv/bin/python experiments/summarize.py experiments/results/gemini-flash-latest.jsonl [more.jsonl ...]
Writes experiments/results/summary-<name>.md next to each input and prints it.
Rates come with Wilson 95% intervals; double-booking rates are compared with a two-sided Fisher exact test.
"""

from __future__ import annotations

import json
import statistics
import sys
from math import comb, sqrt
from pathlib import Path

CONDITIONS = ("no_rewind", "rewind_only", "compensate")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    """Two-sided Fisher exact p for the table [[a, b], [c, d]]."""
    r1, r2, c1 = a + b, c + d, a + c
    n = r1 + r2

    def prob(x: int) -> float:
        return comb(r1, x) * comb(r2, c1 - x) / comb(n, c1)

    p0 = prob(a)
    lo, hi = max(0, c1 - r2), min(r1, c1)
    return min(1.0, sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= p0 * (1 + 1e-9)))


def rate(k: int, n: int) -> str:
    if n == 0:
        return "–"
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({100 * k / n:.0f}%, CI {100 * lo:.0f}–{100 * hi:.0f}%)"


def summarise(path: Path) -> str:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ok = [r for r in rows if r["status"] == "ok"]
    errors = [r for r in rows if r["status"] != "ok"]
    by = {c: [r for r in ok if r["condition"] == c] for c in CONDITIONS}
    model = rows[0]["model"] if rows else path.stem
    versions = sorted({v for r in ok for v in r.get("model_versions", [])})

    def count(c, pred):
        return sum(1 for r in by[c] if pred(r))

    lines = [f"# Rewind-and-retry experiment: `{model}`", ""]
    lines.append(f"- Source: `{path.name}` · {len(ok)} finished trials, {len(errors)} errored attempts")
    if versions:
        lines.append(f"- Model version reported by the API: {', '.join(versions)}")
    if ok:
        v = ok[0]["versions"]
        lines.append(f"- google-adk {v['google-adk']} · google-genai {v['google-genai']} · Python {ok[0]['python']}")
        first, last = min(r["started"] for r in ok), max(r["started"] for r in ok)
        lines.append(f"- Run window (UTC): {first} → {last}")
        calls = sum(r["llm_calls"] for r in ok)
        tok_in, tok_out = sum(r["prompt_tokens"] for r in ok), sum(r["output_tokens"] for r in ok)
        lines.append(f"- LLM calls: {calls} · prompt tokens {tok_in:,} · output tokens {tok_out:,}")
    lines += ["", "Every trial: empty ledger, new session → turn 1 booking request → confirmation fails → "
              "condition's recovery → turn 2 retries the same request.", ""]

    header = ["Measure"] + [f"`{c}`" for c in CONDITIONS]
    lines += ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]

    def row(label, fn):
        lines.append("| " + label + " | " + " | ".join(fn(c) for c in CONDITIONS) + " |")

    row("Trials", lambda c: str(len(by[c])))
    row("Turn 1: LLM called reserve_room", lambda c: rate(count(c, lambda r: r["t1"]["tool_calls"] > 0), len(by[c])))
    row("Holds after recovery (mean)",
        lambda c: f"{statistics.mean(r['holds_after_recovery'] for r in by[c]):.2f}" if by[c] else "–")
    row("Session booking_id cleared by recovery",
        lambda c: rate(count(c, lambda r: not r["session_booking_id_after_recovery"]), len(by[c])))
    row("Turn 2: contents sent to the LLM (median)",
        lambda c: f"{statistics.median(r['t2']['first_prompt']['contents'] for r in by[c] if r['t2']['first_prompt']):g}"
        if by[c] else "–")
    row("Turn 2: prompt still shows the first booking",
        lambda c: rate(count(c, lambda r: bool(r["t2"]["first_prompt"]) and r["t2"]["first_prompt"]["mentions_prior_booking"]),
                       len(by[c])))
    row("Turn 2: LLM called reserve_room again", lambda c: rate(count(c, lambda r: r["t2"]["tool_calls"] > 0), len(by[c])))
    row("**Double booking after the retry** (≥ 2 holds)", lambda c: "**" + rate(count(c, lambda r: r["double_booked"]), len(by[c])) + "**")
    row("Holds after the retry (mean)",
        lambda c: f"{statistics.mean(r['holds_after_t2'] for r in by[c]):.2f}" if by[c] else "–")

    def fisher(c1, c2):
        k1, n1 = count(c1, lambda r: r["double_booked"]), len(by[c1])
        k2, n2 = count(c2, lambda r: r["double_booked"]), len(by[c2])
        if not n1 or not n2:
            return None
        return fisher_two_sided(k1, n1 - k1, k2, n2 - k2)

    lines.append("")
    for c1, c2 in (("rewind_only", "compensate"), ("rewind_only", "no_rewind")):
        pval = fisher(c1, c2)
        if pval is not None:
            lines.append(f"- Double booking, `{c1}` vs `{c2}`: Fisher exact two-sided p = {pval:.2g}")

    t2_texts = {}
    for c in CONDITIONS:
        for r in by[c]:
            t2_texts.setdefault(c, {}).setdefault(r["t2"]["final_text"].strip()[:120], 0)
            t2_texts[c][r["t2"]["final_text"].strip()[:120]] += 1
    lines += ["", "Turn 2 replies (most common, first 120 characters):"]
    for c in CONDITIONS:
        for text, k in sorted(t2_texts.get(c, {}).items(), key=lambda kv: -kv[1])[:2]:
            lines.append(f"- `{c}` ×{k}: {text!r}")
    if errors:
        lines += ["", "Errored attempts (retried or skipped):"]
        for r in errors[:10]:
            lines.append(f"- `{r['condition']}` #{r['trial']}: {r['error'][:200]}")
    return "\n".join(lines) + "\n"


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for arg in sys.argv[1:]:
        path = Path(arg)
        md = summarise(path)
        out = path.with_name(f"summary-{path.stem}.md")
        out.write_text(md, encoding="utf-8")
        print(md)
        print(f"(written to {out})")


if __name__ == "__main__":
    main()
