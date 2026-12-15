#!/usr/bin/env bash
# Start the live demo: the ADK web interface with the Plan-and-Solve agent.
#
# What it does, in order:
#   1. checks that the Python environment and the API key exist;
#   2. checks that the key and the network work, by reading the model's
#      details (no text is generated, so no quota is used);
#   3. starts "adk web" on the demo agent only, so there is no app to pick;
#   4. opens the browser on the agent and prints the question to paste
#      (and copies it to the clipboard when a clipboard tool is installed).
#
# Usage:  ./start_demo.sh [--key2] [--port N] [--no-check] [--no-browser]
#   --key2        use GOOGLE_API_KEY_2 (when key 1 hit its daily limit)
#   --port N      web port, default 8000
#   --no-check    skip step 2 (for example when offline, to show the page only)
#   --no-browser  do not open the browser
# Stop the demo with Ctrl+C.

set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

PORT=8000
KEY_NAME=GOOGLE_API_KEY
CHECK=1
BROWSER=1
while [ $# -gt 0 ]; do
  case "$1" in
    --key2) KEY_NAME=GOOGLE_API_KEY_2 ;;
    --port) PORT="$2"; shift ;;
    --no-check) CHECK=0 ;;
    --no-browser) BROWSER=0 ;;
    -h|--help) sed -n '2,18p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1 (see --help)"; exit 1 ;;
  esac
  shift
done

MODEL="${PAS_MODEL:-gemini-3.5-flash-lite}"
URL="http://127.0.0.1:$PORT/dev-ui/?app=ps_agent"
QUESTION="Mike bought 5 face masks while Johnny bought 2 more than thrice as many as Mike. How many face masks did Johnny buy?"

# 1. Environment and key.
[ -x .venv/bin/adk ] || { echo "No .venv/bin/adk here. See ../docs/build.md."; exit 1; }
# The key comes from the shell, or from .env in this folder (see .env.example).
if [ -z "${!KEY_NAME:-}" ] && [ -f .env ]; then set -a; . ./.env; set +a; fi
[ -n "${!KEY_NAME:-}" ] || { echo "$KEY_NAME is not set. Copy .env.example to .env and fill it in."; exit 1; }
# The agent uses GOOGLE_API_KEY when it is set, so this picks key 1 or key 2.
# The key is never printed.
export GOOGLE_API_KEY="${!KEY_NAME}"
export GOOGLE_GENAI_USE_VERTEXAI=FALSE

# Do not start a second server, or stop someone else's program, on a busy port.
# (No pipe into grep -q: it stops reading early, and pipefail would count that.)
if [ -n "$(ss -Hltn "sport = :$PORT" 2>/dev/null)" ]; then
  echo "Port $PORT is already in use. Is the demo already running? Open $URL"
  echo "Or start on another port:  ./start_demo.sh --port 8001"
  exit 1
fi

# 2. Key and network check, with no generation call.
if [ "$CHECK" = 1 ]; then
  echo "Checking the key ($KEY_NAME) and the network ..."
  if ! timeout 20 .venv/bin/python - "$MODEL" <<'PY'
import os, sys
from google import genai
client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
m = client.models.get(model=sys.argv[1])
print("  OK:", m.name)
PY
  then
    echo "Check failed: no network, or the key is refused. Use the backup video,"
    echo "or try key 2:  ./start_demo.sh --key2"
    exit 1
  fi
fi

# 4 (prepared now, run once the server answers). Open the browser, show the question.
show_question() {
  for _ in $(seq 60); do
    curl -s -o /dev/null "http://127.0.0.1:$PORT/list-apps" && break
    sleep 0.5
  done
  if [ "$BROWSER" = 1 ]; then xdg-open "$URL" >/dev/null 2>&1 || true; fi
  local copied=""
  if command -v wl-copy >/dev/null; then printf %s "$QUESTION" | wl-copy && copied=" (copied to the clipboard)"
  elif command -v xclip >/dev/null; then printf %s "$QUESTION" | xclip -selection clipboard && copied=" (copied to the clipboard)"
  fi
  cat <<EOF

================================================================
 Demo ready: $URL
 Model: $MODEL, plan prompt, key: $KEY_NAME
 Question to paste$copied:
   $QUESTION
 Expected last message:  Final answer: 17.0  (answer read via second_call)
 Then open the Events tab. Stop with Ctrl+C.
================================================================

EOF
}
show_question &

# 3. Start the web interface on the demo agent folder only.
exec .venv/bin/adk web --port "$PORT" ps_agent
