"""Print which requests the live demo uses, chosen by fixed rules from recorded run 1.

Usage: python scripts/pick_demo.py [model], default: the main model in settings.json."""
import json
import sys

from gorilla_adk.config import RESULTS_DIR, load_settings
from gorilla_adk.demo_pick import describe, pick_demo, pick_failure


def main() -> None:
    path = RESULTS_DIR / "results.json"
    if not path.exists():
        sys.exit("results/results.json is missing: run python scripts/score.py first")
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    model = sys.argv[1] if len(sys.argv) > 1 else load_settings()["model"]   # e.g. hosted_vllm/gpt-oss-20b
    print(describe(pick_demo(rows, model)))
    print(f"Failure slide: {pick_failure(rows, model)}")


if __name__ == "__main__":
    main()
