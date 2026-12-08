#!/usr/bin/env bash
# LitePersonal launcher for Linux and macOS (needs Python 3.10+).
# First run: creates src/.venv, installs the dependencies and copies .env.example to .env.
# With no API key in src/.env it runs on the offline mock model; add GOOGLE_API_KEY for Gemini.
#   ./run.sh                      start the web app at http://localhost:8000
#   ./run.sh evaluate --cases 2   any other command: evaluate, report, check, chat, serve
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../src"
if [ ! -x .venv/bin/python ]; then
  echo "Creating src/.venv and installing dependencies..."
  python3 -m venv .venv
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt
fi
[ -f .env ] || cp .env.example .env
exec .venv/bin/python main.py "$@"
