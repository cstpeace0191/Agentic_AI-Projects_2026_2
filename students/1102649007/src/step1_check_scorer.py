"""Step 1: check the scorer on the authors' released outputs. No model calls.

For each released file (text-davinci-003, detailed plan prompt) it reports:
  - accuracy recounted from the authors' own "ans" field, over the records in
    the file and over the paper's full test-set size, next to Table 2;
  - whether our comparison rule gives the same verdict on the authors' "pred";
  - how often reading the answer from the reasoning alone (no second model
    call) gives the same prediction as the authors' pipeline.

Usage: .venv/bin/python step1_check_scorer.py
Writes results/step1_scorer_check.json and prints a summary table.
"""

import signal
# Let "| head" end this script quietly instead of with a BrokenPipeError.
signal.signal(signal.SIGPIPE, signal.SIG_DFL)

import json
from pathlib import Path

from pas import data, scoring

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
RELEASED = data.REPO / "generated_result"

# Table 2 of the paper (PDF p.6), detailed plan prompt (PS+), text-davinci-003.
CASES = [
    ("gsm8k", "gsm8k-zero_shot-305-text-davinci-003.json", 59.3),
    ("aqua", "AQuA-zero_shot-305-text-davinci-003.json", 46.0),
    ("svamp", "SVAMP-zero_shot-307-text-davinci-003.json", 75.7),
]


def code_only_prediction(dataset: str, reasoning: str):
    """The answer read from the reasoning text, without the second call."""
    inline = scoring.inline_answer_text(reasoning)
    if inline is not None:
        return scoring.extract(dataset, inline, repo_rule=True)
    if dataset == "aqua":
        return scoring.extract_choice(reasoning[-200:])
    return scoring.extract_number(reasoning)


def check(dataset: str, filename: str, table2: float) -> dict:
    records = json.loads((RELEASED / filename).read_text())
    n_full = data.PAPER_SIZES[dataset]
    correct = sum(r["ans"] for r in records)

    verdict_mismatch = [r["ID"] for r in records
                        if scoring.is_correct(dataset, r["pred"], r["answer"]) != r["ans"]]

    inline = [r for r in records if scoring.inline_answer_text(r["chain-of-thought"]) is not None]
    same_pred, code_correct = 0, 0
    for r in records:
        pred = code_only_prediction(dataset, r["chain-of-thought"])
        same_pred += pred == r["pred"]
        code_correct += scoring.is_correct(dataset, pred, r["answer"])

    released_ids = {r["ID"] for r in records}
    if dataset != "svamp":
        missing = [q["id"] for q in data.load(dataset) if q["id"] not in released_ids]
    else:
        missing = n_full - len(records)

    return {
        "dataset": dataset,
        "file": filename,
        "records": len(records),
        "paper_size": n_full,
        "missing": missing,
        "correct": correct,
        "accuracy_over_records": round(100 * correct / len(records), 2),
        "accuracy_over_paper_size": round(100 * correct / n_full, 2),
        "table2": table2,
        "verdict_mismatches": verdict_mismatch,
        "reasoning_states_answer": len(inline),
        "code_only_same_prediction": same_pred,
        "code_only_accuracy_over_records": round(100 * code_correct / len(records), 2),
    }


def main():
    RESULTS.mkdir(exist_ok=True)
    report = [check(*case) for case in CASES]
    (RESULTS / "step1_scorer_check.json").write_text(json.dumps(report, indent=2))
    print(f"{'dataset':8} {'records':>8} {'acc/records':>12} {'acc/paper n':>12} {'Table 2':>8} "
          f"{'verdict diff':>13} {'states ans':>11} {'code=pred':>10} {'code acc':>9}")
    for r in report:
        print(f"{r['dataset']:8} {r['records']:>8} {r['accuracy_over_records']:>12} "
              f"{r['accuracy_over_paper_size']:>12} {r['table2']:>8} {len(r['verdict_mismatches']):>13} "
              f"{r['reasoning_states_answer']:>11} {r['code_only_same_prediction']:>10} "
              f"{r['code_only_accuracy_over_records']:>9}")
    for r in report:
        print(r["dataset"], "missing:", r["missing"])


if __name__ == "__main__":
    main()
