# Sourced by the run_*.sh scripts: go to src/ and create src/.venv on first use (pinned versions).
# Needs Python 3.11+ (google-adk 2.16.0). Pick the interpreter with PYTHON=/path/to/python3.x if needed.
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/../src" && pwd)"
cd "$SRC"
if [ ! -x .venv/bin/python ]; then
  BASE="${PYTHON:-python3}"
  if ! "$BASE" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    echo "Python 3.11 or newer is required; '$BASE' is $("$BASE" --version 2>&1)." >&2
    echo "Run again with PYTHON=/path/to/python3.11+ (for example PYTHON=python3.12)." >&2
    exit 1
  fi
  echo "Creating src/.venv with $("$BASE" --version 2>&1) (first run only; needs internet)..."
  "$BASE" -m venv .venv
  .venv/bin/python -m pip install --quiet --upgrade pip
  .venv/bin/python -m pip install --quiet -r requirements.txt -c requirements-lock.txt
fi
PY="$SRC/.venv/bin/python"
