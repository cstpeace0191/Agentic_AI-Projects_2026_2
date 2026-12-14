#!/usr/bin/env bash
# Real-Gemini rewind-and-retry experiment (about 10 minutes, about 200 LLM calls).
# Needs src/.env with GOOGLE_API_KEY or GEMINI_API_KEY (see src/.env.example). The key is never printed.
source "$(dirname "$0")/_setup.sh"
if [ ! -f .env ]; then
  echo "src/.env not found: copy src/.env.example to src/.env and add your key." >&2
  exit 1
fi
OUT="experiments/results/rerun-$(date +%Y%m%d-%H%M%S).jsonl"
"$PY" experiments/rewind_retry_experiment.py --trials "${TRIALS:-20}" --control-trials "${CONTROL_TRIALS:-10}" --out "$OUT"
"$PY" experiments/summarize.py "$OUT"
