#!/usr/bin/env bash
# Best-effort full run of Gemma 4 26B on the free key (approved 2026-11-15).
# AQuA in full, then the fixed 300-question GSM8K sample (seed 2026), three
# prompts each; a second pass picks up questions skipped on server errors.
# Overall limit: 24 hours (enforced by the caller's timeout and --max-hours).
cd "$(dirname "$0")"
LOG=results/logs/gemma26b_full.log
COMMON=(--model gemma-4-26b-a4b-it --rpm 12 --tpm 12000 --daily-cap 3000
        --thinking-level minimal --server-errors tolerate --max-hours 12)
for pass in 1 2; do
  echo "=== pass $pass $(date -u +%FT%TZ)" >> "$LOG"
  for job in "aqua 0" "gsm8k 300"; do
    set -- $job
    for t in 101 201 305; do
      .venv/bin/python run_experiment.py "${COMMON[@]}" --dataset "$1" --n "$2" --trigger "$t" 2>&1 \
        | grep --line-buffered -v -e "Skipping missing" -e "^Traceback" -e "^  File " -e "^    " >> "$LOG"
      status=${PIPESTATUS[0]}
      # Stop everything on a quota error or the daily cap; tolerate the rest.
      if grep -q -e "QUOTA" -e "daily cap" <(tail -5 "$LOG"); then echo "=== stopped: quota" >> "$LOG"; exit 2; fi
    done
  done
done
echo "=== done $(date -u +%FT%TZ)" >> "$LOG"
