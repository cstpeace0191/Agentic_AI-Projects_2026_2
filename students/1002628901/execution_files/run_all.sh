#!/usr/bin/env bash
# Reproduce every check and experiment of this project (Linux / macOS).
# Usage:  bash run_all.sh [work folder]        default work folder: ~/romancer_work
# Needs:  git, Python 3.12 or newer, internet access (GitHub and PyPI). Takes about 3-5 minutes.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$(cd "$HERE/../src" && pwd)"
WORK="${1:-$HOME/romancer_work}"
PY="${PYTHON:-python3}"
COMMIT=8c939e2
mkdir -p "$WORK"; cd "$WORK"

echo "[1/5] Get RAND ROMANCER at commit $COMMIT (original copy)"
if [ ! -d original ]; then
  git clone -q https://github.com/RANDCorporation/ROMANCER.git original
fi
git -C original checkout -q "$COMMIT"

echo "[2/5] Make the fixed copy and apply romancer_fixes.patch"
rm -rf fixed
git clone -q original fixed
git -C fixed checkout -q "$COMMIT"
git -C fixed apply "$SRC/romancer_fixes.patch"
git -C fixed diff --stat | tail -1

echo "[3/5] Python environment"
if [ ! -d venv ]; then "$PY" -m venv venv; fi
VPY="$WORK/venv/bin/python"
"$VPY" -m pip install -q --upgrade pip
"$VPY" -m pip install -q -r "$SRC/requirements.txt"

mkdir -p results
echo "[4/5] Defect checks (original vs fixed)"
"$VPY" "$SRC/defect_checks.py" original > results/checks_original.txt 2>&1 || true
"$VPY" "$SRC/defect_checks.py" fixed    > results/checks_fixed.txt    2>&1
grep '^\[' results/checks_original.txt | sed 's/^/  original /'
grep '^\[' results/checks_fixed.txt    | sed 's/^/  fixed    /'

echo "[5/5] Experiments (one simulated day each)"
for s in standard misperceive_blue stress_bias; do
  for v in original fixed; do
    echo "  $v / $s"
    "$VPY" "$SRC/exp_runner.py" "$v" "$s" "results/${v}_${s}.json" > /dev/null
  done
  for th in 0.25 0.3; do
    echo "  fixed / $s / Blue theta $th"
    "$VPY" "$SRC/exp_runner.py" fixed "$s" "results/fixed_${s}_theta${th}.json" "blue_response_threshhold=$th" > /dev/null
  done
done
"$VPY" "$SRC/summarize.py" results
echo "Done. Results: $WORK/results (summary.md, *.json, *_log.txt, *_plots/)"
