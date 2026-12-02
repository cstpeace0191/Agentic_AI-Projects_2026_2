#!/usr/bin/env bash
# Start the live demo (ADK web interface with the Plan-and-Solve agent).
# Needs: setup steps 1-3 in docs/build.md (Python environment, authors'
# repository, GOOGLE_API_KEY in the shell or in src/.env).
# Options are passed on to src/start_demo.sh: --key2, --port N, --no-check, --no-browser.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/../src"
exec ./start_demo.sh "$@"
