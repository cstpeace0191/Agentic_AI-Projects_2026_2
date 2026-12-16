#!/usr/bin/env bash
# Full pipeline: tests -> data -> pipeline check -> pilot -> full run -> report.
# Run from the student folder:  bash execution_files/run_all.sh
set -euo pipefail
cd "$(dirname "$0")/../src"

echo "== 1. offline tests"
python -m pytest -q

echo "== 2. BFCL data (bundled subset in data/bfcl_subset; download only if neither is present)"
[ -f data/bfcl/BFCL_v3_simple.json ] || [ -f data/bfcl_subset/BFCL_v3_simple.json ] || python -m gst.fetch_bfcl --out data/bfcl

echo "== 3. pipeline check with gold answers (must be 100%)"
python -m gst.run_eval --backend mock-gold --n 40 --rpm 0 --out results_mock
python -m gst.report --results results_mock > /dev/null
grep -A4 "strict reading" results_mock/summary.md

echo "== 4. pilot with Gemini (5 cases per category)"
python -m gst.run_eval --backend adk --n 5 --subset-file data/subset_pilot.json --out results_pilot
python -m gst.report --results results_pilot

read -r -p "Pilot OK? Run the full experiment (about 1400 model calls)? [y/N] " ok
[ "${ok:-N}" = "y" ] || exit 0

echo "== 5. full run (resumable: re-run this script if it stops)"
python -m gst.run_eval --backend adk --n 40 --out results
python -m gst.report --results results
