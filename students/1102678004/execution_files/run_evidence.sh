#!/usr/bin/env bash
# Re-create the numbers on slides 7, 10 and 11, the saga/ scenarios S1-S6 and the mutation check (no API key).
# Writes src/experiments/results/*.md.
source "$(dirname "$0")/_setup.sh"
"$PY" experiments/replay_rewind_sample.py
"$PY" experiments/fault_injection.py
"$PY" experiments/trace_events.py
"$PY" -m saga.demo
"$PY" experiments/mutation_check.py
