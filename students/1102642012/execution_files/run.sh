#!/bin/sh
# Start the MASS demo at http://localhost:8000   (macOS / Linux)
# Needs Python 3.10+ and a src/.env (copy src/.env.example). Mock mode works without any API key.
cd "$(dirname "$0")/../src" || exit 1
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
.venv/bin/uvicorn demo.server:app --port 8000 --reload --reload-dir demo --reload-dir mass
