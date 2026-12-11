"""Run prompts x conditions and save images plus one JSON record per run.

Example:
    python -m t2i_copilot.run_experiments --prompts data/drawbench.csv \
        --conditions direct full no_interp no_loop --out runs/drawbench

Resumable: a (condition, prompt id) pair that already has a record is skipped.
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

from .config import Config
from .copilot import CONDITIONS, T2ICopilot
from .data import load_prompts, stratified_sample
from .llm import GeminiBackend
from .schemas import InterpreterReport


def cli_human(report: InterpreterReport) -> dict[str, str]:
    """C5: ask the person at the terminal; Enter keeps the default reading."""
    answers = {}
    print("\nThe interpreter found ambiguities:")
    for amb in report.ambiguities:
        opts = f" [{' / '.join(amb.options)}]" if amb.options else ""
        a = input(f"  {amb.question}{opts} (default: {amb.default_resolution}) > ").strip()
        answers[amb.question] = a or amb.default_resolution
    return answers


def done_keys(records: Path) -> set[tuple[str, str]]:
    if not records.exists():
        return set()
    keys = set()
    for line in records.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            keys.add((d["condition"], d["id"]))
    return keys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompts", required=True, help="csv/tsv/jsonl/txt prompt file")
    ap.add_argument("--conditions", nargs="+", default=["direct", "full"], choices=CONDITIONS)
    ap.add_argument("--limit", type=int, default=0, help="use at most N prompts (stratified by category)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="runs/exp")
    args = ap.parse_args(argv)

    items = load_prompts(args.prompts)
    if args.limit:
        items = stratified_sample(items, args.limit, args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    records = out / "records.jsonl"
    seen = done_keys(records)

    cfg = Config()
    copilot = T2ICopilot(GeminiBackend(), cfg, human_fn=cli_human)
    total = len(items) * len(args.conditions)
    k = 0
    for cond in args.conditions:
        (out / cond).mkdir(exist_ok=True)
        for it in items:
            k += 1
            if (cond, it.id) in seen:
                continue
            print(f"[{k}/{total}] {cond} #{it.id}: {it.prompt[:70]}", flush=True)
            try:
                res = copilot.run(it.prompt, cond)
            except Exception as e:  # keep going; failures are recorded and counted in the analysis
                rec = {"id": it.id, "category": it.category, "prompt": it.prompt, "condition": cond,
                       "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(limit=3)}
            else:
                img_path = out / cond / f"{it.id}.png"
                img_path.write_bytes(res.image)
                rec = {"id": it.id, "category": it.category, "image": str(img_path.relative_to(out)),
                       **res.to_record()}
            with records.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"Done. Records in {records}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
