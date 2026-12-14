"""Print every number the results slides use, from results/results.json (run score.py first)."""
import json

from gorilla_adk.config import RESULTS_DIR


def main() -> None:
    res = json.loads((RESULTS_DIR / "results.json").read_text(encoding="utf-8"))
    for s in res["summary"]:
        n = next(iter(s["repeats"].values()))["n"]
        key = f"{s['model']}.{s['set']}.{s['version']}"
        for field in ("good_mean", "good_min", "good_max", "invented_mean", "flipped_requests",
                      "median_llm_calls", "median_tokens", "median_wall_s"):
            print(f"{key}.{field} = {s[field]}")
        print(f"{key}.n = {n}")
        print(f"{key}.labels_run1 = {s['repeats'].get('1', {}).get('labels')}")
    for c in res["comparisons"]:
        print(f"{c['model']}.{c['set']}.{c['a']}_vs_{c['b']} = fixed {c['fixed']}, broken {c['broken']}, p {c['p']}")
    print(f"pending_reruns = {res['pending']}")
    print(f"missing_runs = {res.get('missing')}")
    print(f"stale_runs = {res.get('stale')}")
    print(f"extra_runs = {res.get('extra')}")


if __name__ == "__main__":
    main()
