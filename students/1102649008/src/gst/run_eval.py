"""Run experiments.

Examples
--------
Pipeline check without any API key (must give 100%):
    python -m gst.run_eval --backend mock --data-dir data/bfcl --n 40 --out results_mock

Pilot with Gemini (5 cases per category):
    python -m gst.run_eval --backend adk --n 5 --out results_pilot --subset-file data/subset_pilot.json

Full run (40 cases x 7 categories, all five conditions):
    python -m gst.run_eval --backend adk --n 40 --out results

The run is resumable: cases already present in results/<condition>.jsonl are skipped.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from .data import CATEGORIES, load_subset
from .prompts import CONDITIONS
from .runner import EvalSettings, RateLimiter, evaluate_case, make_backend


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    ids = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            ids.add(json.loads(line)["id"])
    return ids


async def run(args) -> None:
    subset_file = args.subset_file or f"data/subset_n{args.n}_seed{args.seed}.json"
    cases = load_subset(args.data_dir, args.categories, args.n, args.seed, subset_file)
    print(f"{len(cases)} cases from {len(args.categories)} categories (subset file: {subset_file})")

    backend = make_backend(args.backend, model=args.model, thinking_level=args.thinking_level)
    settings = EvalSettings(max_retry=args.max_retry, limiter=RateLimiter(args.rpm))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    for condition in args.conditions:
        out_file = out_dir / f"{condition}.jsonl"
        done = _done_ids(out_file)
        todo = [c for c in cases if c.id not in done]
        print(f"\n== {condition}: {len(todo)} to run, {len(done)} already done ==")
        correct = 0
        with out_file.open("a", encoding="utf-8") as fh:
            for i, case in enumerate(todo, 1):
                try:
                    record = await evaluate_case(backend, case, condition, settings)
                except Exception as exc:  # keep going; the case can be re-run later
                    print(f"  [{i}/{len(todo)}] {case.id}: FAILED ({str(exc)[:100]})")
                    continue
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                fh.flush()
                correct += record["strict_correct"]
                mark = "ok " if record["strict_correct"] else "ERR"
                print(f"  [{i}/{len(todo)}] {mark} {case.id:<28} {record['strict_error'] or ''}")
        if todo:
            print(f"  strict accuracy this run: {correct}/{len(todo)}")


def main(argv=None) -> None:
    _load_env()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", default="adk", choices=["adk", "mock", "mock-gold", "mock-noisy"])
    p.add_argument("--model", default=None, help="default: MODEL_NAME from .env")
    p.add_argument("--thinking-level", default=None, help="default: THINKING_LEVEL from .env")
    p.add_argument("--data-dir", default="data/bfcl")
    p.add_argument("--categories", nargs="+", default=CATEGORIES)
    p.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(CONDITIONS))
    p.add_argument("--n", type=int, default=40, help="cases per category")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--subset-file", default=None)
    p.add_argument("--max-retry", type=int, default=1, help="Revalidation Loop retries")
    p.add_argument("--rpm", type=float, default=12, help="max model calls per minute (0 = no limit)")
    p.add_argument("--out", default="results")
    args = p.parse_args(argv)
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
