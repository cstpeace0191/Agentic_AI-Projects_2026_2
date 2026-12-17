#!/bin/bash
# Re-create every table and figure from the logs in others/results (no GPU needed).
# Needs: pip install -r src/requirements.txt
# The target-size table also needs the ScreenSpot-Pro annotation JSONs (~1 MB). If they are missing,
# this script downloads them with src/fetch_data.py, and stops with an error if the download fails.
set -e
export PYTHONUTF8=1                     # same file encoding on every OS (Windows' default cp949 cannot read the annotations)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ANN="${ANN:-$ROOT/data/ScreenSpot-Pro/annotations}"
if ! ls "$ANN"/*.json >/dev/null 2>&1; then
    echo "annotations not found in $ANN -> downloading (~1 MB)"
    python "$ROOT/src/fetch_data.py" annotations --out "$ROOT/data/ScreenSpot-Pro" || true
    ANN="$ROOT/data/ScreenSpot-Pro/annotations"
    if ! ls "$ANN"/*.json >/dev/null 2>&1; then
        echo "ERROR: could not get the annotations; without them the target-size table in others/results/sweep/summary.md" >&2
        echo "       would be empty. Run: python src/fetch_data.py annotations --out data/ScreenSpot-Pro  (see docs/run.md)" >&2
        exit 1
    fi
fi
cd "$ROOT/others"                       # analysis scripts read ./results/<exp>/
python "$ROOT/src/analysis/analyze_sweep.py" results/sweep "$ANN"
python "$ROOT/src/analysis/analyze_e3.py"
python "$ROOT/src/analysis/analyze_e4.py"
python "$ROOT/src/analysis/analyze_e5.py"
python "$ROOT/src/analysis/p1_sim.py"
echo "done: tables -> others/results/*/summary.md, figures -> others/results/*/*.png"
