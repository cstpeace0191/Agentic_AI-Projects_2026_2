"""Rebuild results/results.{json,md} from the saved runs. Needs no API key. README, level 1."""
import json

from gorilla_adk.batch import expected_runs
from gorilla_adk.catalog import load_answers, load_apis, load_registry
from gorilla_adk.config import RESULTS_DIR, RUNS_DIR, load_settings
from gorilla_adk.score import build_results, load_runs, render_markdown


def comparisons_table(comparisons: list[dict]) -> str:
    """The paired comparisons with a Model column (one experiment per model)."""
    if not comparisons:
        return ""
    lines = ["", "## Paired comparisons (run 1)", "",
             "| Model | Set | A vs B | Requests | Fixed by A | Broken by A | Exact McNemar p |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {c['model']} | {c['set']} | {c['a']} vs {c['b']} | {c['n']} | {c['fixed']} | {c['broken']} | {c['p']} |"
              for c in comparisons]
    return "\n".join(lines) + "\n"


def main() -> None:
    settings = load_settings()
    records = load_runs(RUNS_DIR)
    expected = set()
    for model in sorted({r.get("model") for r in records if r.get("model")}):   # each model is its own experiment
        expected |= expected_runs(model, settings["repeats"])
    res = build_results(records, load_apis(), load_answers(), load_registry(),
                        rules_hash=settings["rules_sha256"], expected=expected,
                        settings=settings)
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    md = render_markdown(res["summary"], [], res["pending"], res["missing"], res["stale"],
                         res["extra"], res["mixed_code"])
    md += comparisons_table(res["comparisons"])
    (RESULTS_DIR / "results.md").write_text(md + "\n", encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
