#!/usr/bin/env bash
# Launch the T2I-Copilot reproduction. Usage: bash execution_files/run.sh {demo|smoke|test|analyze RUN_DIR}
# Needs: src/t2i_copilot/.env with GOOGLE_API_KEY (except for "test"). No keys are stored in this script.
set -euo pipefail
cd "$(dirname "$0")/../src/t2i_copilot"
if [ -f .env ]; then set -a; source .env; set +a; fi

case "${1:-}" in
  demo)    adk web . ;;
  smoke)   python -m t2i_copilot.run_experiments --prompts "${2:-data/drawbench.csv}" \
             --conditions direct full --limit 20 --out runs/smoke ;;
  test)    python -m pytest -q ;;
  analyze) python -m t2i_copilot.analyze --run "${2:?give a run folder}" --out "results/$(basename "$2")" ;;
  *)       echo "usage: $0 {demo|smoke [prompts.csv]|test|analyze RUN_DIR}"; exit 1 ;;
esac
