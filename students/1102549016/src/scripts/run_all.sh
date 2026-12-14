#!/usr/bin/env bash
# Every counted run, repeat 1 first. Safe to start again: finished requests are skipped.
# The second loop re-runs only requests that ended with an API error or a bug.
# Arguments are passed to every run.py call: `bash scripts/run_all.sh --backup` runs the backup model,
# `bash scripts/run_all.sh --model hosted_vllm/gpt-oss-20b` another local model.
set -euo pipefail
cd "$(dirname "$0")/.."
for flag in "" "--retry-errors"; do
  for r in 1 2 3; do
    for v in without search full; do python scripts/run.py --version "$v" --set main --repeat "$r" $flag "$@"; done
    for v in search full; do python scripts/run.py --version "$v" --set trick --repeat "$r" $flag "$@"; done
  done
done
python scripts/score.py
