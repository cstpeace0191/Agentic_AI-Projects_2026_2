#!/usr/bin/env bash
# Daily Flash Lite run (main model). Run once per Pacific day; it resumes where
# it stopped and ends when both keys reach the day's cap of 480 calls each
# (key 1 first, then key 2; the rotation is inside run_experiment.py).
# Scope decided 2026-11-15: AQuA in full, then 100 GSM8K questions (seed 2026,
# a subset of Gemma's 300; the 20 trial answers were reused).
# Time limit: 7 hours per run. The real pace is about 2.5 calls a minute, because
# each call waits for the reply, so 960 calls take about 6.5 hours (seen 2026-11-16).
cd "$(dirname "$0")"
LOG=results/logs/flashlite_full.log
COMMON=(--model gemini-3.5-flash-lite --rpm 7 --daily-cap 480 --thinking-level minimal
        --server-errors tolerate --max-hours 7)
echo "=== day start $(date -u +%FT%TZ)" >> "$LOG"
for job in "aqua 0" "gsm8k 100"; do
  set -- $job
  for t in 101 201 305; do
    .venv/bin/python run_experiment.py "${COMMON[@]}" --dataset "$1" --n "$2" --trigger "$t" 2>&1 \
      | grep --line-buffered -v -e "Skipping missing" -e "^Traceback" -e "^  File " -e "^    " >> "$LOG"
    if grep -q -e "QUOTA" -e "daily cap" <(tail -3 "$LOG"); then echo "=== stopped for today" >> "$LOG"; exit 0; fi
  done
done
echo "=== all Flash Lite runs finished $(date -u +%FT%TZ)" >> "$LOG"
