#!/usr/bin/env bash
# Real-Gemini retry experiment for saga/ (4 conditions x 10 trials, about 11 minutes, about 220 LLM calls).
# Needs src/.env with GOOGLE_API_KEY or GEMINI_API_KEY (see src/.env.example). The key is never printed.
source "$(dirname "$0")/_setup.sh"
if [ ! -f .env ]; then
  echo "src/.env not found: copy src/.env.example to src/.env and add your key." >&2
  exit 1
fi
OUT="experiments/results/saga-rerun-$(date +%Y%m%d-%H%M%S).jsonl"
"$PY" experiments/saga_retry_experiment.py --trials "${TRIALS:-10}" --out "$OUT"
