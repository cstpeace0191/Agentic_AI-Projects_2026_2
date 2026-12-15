#!/usr/bin/env bash
# Check the installation without any model call and without an API key:
#   1. the whole batch pipeline on a fake model (3 GSM8K questions);
#   2. the scorer check on the authors' released answers;
#   3. the summary tables from the saved results.
# Needs: setup steps 1 and 2 in docs/build.md.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/../src"
PY=.venv/bin/python
[ -x "$PY" ] || { echo "No src/.venv. See docs/build.md, step 1."; exit 1; }
[ -d external/Plan-and-Solve-Prompting ] || { echo "No src/external/Plan-and-Solve-Prompting. See docs/build.md, step 2."; exit 1; }
echo "== 1. Fake-model pipeline";  "$PY" run_experiment.py --fake --dataset gsm8k --trigger 201 --n 3 | tail -3
rm -rf results/runs/fake       # the fake run's answers are not results
echo "== 2. Scorer check";        "$PY" step1_check_scorer.py | tail -4
echo "== 3. Summary (first block)"
# No pipe into head: head stops reading early, and with pipefail the writer's
# broken pipe would stop this script. Keep the whole output, then cut it.
SUMMARY=$("$PY" summarize.py)
head -8 <<<"$SUMMARY"
echo "All checks ran."
