#!/bin/bash
# Re-create every table and figure from the logs in others/results (no GPU needed).
# Needs: pip install -r src/requirements.txt, and annotations for the target-size table:
#   python src/fetch_data.py dataset --out data/ScreenSpot-Pro   (or only the annotations/ folder)
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/others"                       # analysis scripts read ./results/<exp>/
ANN="${ANN:-$ROOT/data/ScreenSpot-Pro/annotations}"
python "$ROOT/src/analysis/analyze_sweep.py" results/sweep "$ANN"
python "$ROOT/src/analysis/analyze_e3.py"
python "$ROOT/src/analysis/analyze_e4.py"
python "$ROOT/src/analysis/analyze_e5.py"
python "$ROOT/src/analysis/p1_sim.py"
echo "done: tables -> others/results/*/summary.md, figures -> others/results/*/*.png"
