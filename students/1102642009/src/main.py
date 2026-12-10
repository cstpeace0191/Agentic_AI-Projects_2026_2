"""CLI entrypoint for the MASPO-inspired Google ADK multi-agent demo.

Subcommands:
  solve     Run the MAS on one question.
  eval      Run the MAS over the sample question pool and report accuracy.
  optimize  Run the MASPO-lite joint prompt optimizer and save the result.

MAS topology: Problem Analyzer -> 3 parallel specialist Predictors ->
Aggregator (MASPO's Hierarchical MAS baseline, Appendix D).

Examples:
  python main.py solve "What is 17 * 24?"
  python main.py eval                     # uses optimized_prompts.json if it exists
  python main.py eval --defaults-only     # force the built-in default prompts
  python main.py optimize --rounds 1 --epochs 1 --batch-size 3
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from mas.pipeline import DEFAULT_MODEL, run_pipeline
from mas.topologies import TOPOLOGIES, get_topology
from mas.topology import DEFAULT_OPTIMIZED_PATH, load_prompts, save_prompts

DATA_PATH = Path(__file__).resolve().parent / "data" / "questions.json"


def _check_api_key() -> None:
    if not os.environ.get("GOOGLE_API_KEY"):
        print(
            "ERROR: GOOGLE_API_KEY is not set. Copy .env.example to .env and "
            "add a Gemini API key from https://aistudio.google.com/apikey",
            file=sys.stderr,
        )
        sys.exit(1)


def _load_questions(path: Path) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


_FRAC_RE = re.compile(r"\\(?:d|t)?frac\{([^{}]+)\}\{([^{}]+)\}")


def _normalize(text: str) -> str:
    text = _FRAC_RE.sub(r"\1/\2", text)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # 270,725 -> 270725 (thousands separator)
    return re.sub(r"[^0-9a-zA-Z./-]", "", text).lower()


def _resolve_prompts(topology, args: argparse.Namespace) -> Dict[str, str]:
    if args.defaults_only:
        return dict(topology.default_prompts)
    if args.prompts:
        return load_prompts(topology, Path(args.prompts))
    return load_prompts(topology)


async def cmd_solve(args: argparse.Namespace) -> None:
    topology = get_topology(args.topology)
    prompts = _resolve_prompts(topology, args)
    result = await run_pipeline(topology, args.question, prompts, model=args.model)
    for key in topology.agent_order:
        print(f"\n=== {key} ===")
        print(result.output_for(key))
    print(f"\n=== final answer ===\n{result.final_answer}")


async def cmd_eval(args: argparse.Namespace) -> None:
    topology = get_topology(args.topology)
    prompts = _resolve_prompts(topology, args)
    items = _load_questions(Path(args.data))
    correct = 0
    for item in items:
        result = await run_pipeline(topology, item["question"], prompts, model=args.model)
        is_correct = _normalize(result.final_answer) == _normalize(item["answer"])
        correct += int(is_correct)
        status = "OK " if is_correct else "MISS"
        print(f"[{status}] {item['question']!r} -> got {result.final_answer!r}, expected {item['answer']!r}")
    total = len(items)
    print(f"\nAccuracy: {correct}/{total} ({100 * correct / max(total, 1):.1f}%)")


async def cmd_optimize(args: argparse.Namespace) -> None:
    from maspo.search import SearchConfig, optimize

    topology = get_topology(args.topology)
    items = _load_questions(Path(args.data))
    questions = [item["question"] for item in items]
    initial_prompts = (
        load_prompts(topology, Path(args.prompts)) if args.prompts else dict(topology.default_prompts)
    )

    config = SearchConfig(
        beam_size=args.beam,
        k_sub=args.k_sub,
        k_mis=args.k_mis,
        rounds=args.rounds,
        epochs=args.epochs,
        batch_size=args.batch_size,
        alpha=args.alpha,
        beta=args.beta,
        theta=args.theta,
        seed=args.seed,
    )
    print(
        f"Running MASPO-lite search on topology={topology.name}: "
        f"beam={config.beam_size} k_sub={config.k_sub} rounds={config.rounds} "
        f"epochs={config.epochs} batch_size={config.batch_size} over "
        f"{len(questions)} questions with model={args.model}\n"
        "This issues many Gemini API calls and may take several minutes.\n"
    )
    best_prompts = await optimize(topology, questions, args.model, initial_prompts, config, log=print)
    out_path = Path(args.out) if args.out else DEFAULT_OPTIMIZED_PATH
    save_prompts(topology, best_prompts, out_path)
    print(f"\nSaved optimized '{topology.name}' prompts to {out_path}")


def _add_common_args(sub_parser: argparse.ArgumentParser) -> None:
    sub_parser.add_argument(
        "--topology", default="hierarchical", choices=sorted(TOPOLOGIES), help="MAS topology (default: %(default)s)"
    )
    sub_parser.add_argument("--model", default=DEFAULT_MODEL, help="Gemini model id (default: %(default)s)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_solve = sub.add_parser("solve", help="Run the MAS on a single question")
    p_solve.add_argument("question", help="The question to solve")
    p_solve.add_argument("--prompts", help="Path to a saved prompts JSON file")
    p_solve.add_argument(
        "--defaults-only", action="store_true",
        help="Ignore optimized_prompts.json even if present; use the built-in default prompts",
    )
    _add_common_args(p_solve)
    p_solve.set_defaults(func=cmd_solve)

    p_eval = sub.add_parser("eval", help="Evaluate the MAS over the sample question pool")
    p_eval.add_argument("--data", default=str(DATA_PATH), help="Path to a questions JSON file")
    p_eval.add_argument("--prompts", help="Path to a saved prompts JSON file")
    p_eval.add_argument(
        "--defaults-only", action="store_true",
        help="Ignore optimized_prompts.json even if present; use the built-in default prompts",
    )
    _add_common_args(p_eval)
    p_eval.set_defaults(func=cmd_eval)

    p_opt = sub.add_parser("optimize", help="Run the MASPO-lite joint prompt optimizer")
    p_opt.add_argument("--data", default=str(DATA_PATH), help="Path to a questions JSON file")
    p_opt.add_argument("--prompts", help="Path to a starting prompts JSON file (default: built-ins)")
    p_opt.add_argument("--out", help="Where to save the optimized prompts (default: optimized_prompts.json)")
    _add_common_args(p_opt)
    p_opt.add_argument("--beam", type=int, default=2, help="Beam width K (default: %(default)s)")
    p_opt.add_argument("--k-sub", type=int, default=2, help="Candidates per parent K_sub (default: %(default)s)")
    p_opt.add_argument("--k-mis", type=int, default=2, help="Misalignment cases injected K_mis (default: %(default)s)")
    p_opt.add_argument("--rounds", type=int, default=1, help="Search rounds T per agent per epoch (default: %(default)s)")
    p_opt.add_argument("--epochs", type=int, default=1, help="Coordinate-ascent epochs D (default: %(default)s)")
    p_opt.add_argument("--batch-size", type=int, default=3, help="Mini-batch size |B| (default: %(default)s)")
    p_opt.add_argument("--alpha", type=float, default=0.4, help="Local Validity weight (default: %(default)s)")
    p_opt.add_argument("--beta", type=float, default=0.4, help="Lookahead Potential weight (default: %(default)s)")
    p_opt.add_argument("--theta", type=float, default=0.2, help="Global Alignment weight (default: %(default)s)")
    p_opt.add_argument("--seed", type=int, default=0, help="Random seed for batch sampling")
    p_opt.set_defaults(func=cmd_optimize)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    _check_api_key()
    asyncio.run(args.func(args))


if __name__ == "__main__":
    main()
