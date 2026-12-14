#!/bin/sh
set -eu

CDPATH= cd -P "$(dirname "$0")/.."
submission_dir=$PWD
venv_python="$submission_dir/.venv/bin/python"

if [ ! -x "$venv_python" ]; then
    if ! command -v python3.12 >/dev/null 2>&1; then
        echo "Install Python 3.12, then run this launcher again." >&2
        exit 1
    fi
    python3.12 -m venv "$submission_dir/.venv"
fi

if ! "$venv_python" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'; then
    echo "The submission's .venv must use Python 3.12. See docs/build.md." >&2
    exit 1
fi
"$venv_python" -m pip --disable-pip-version-check install --quiet -r "$submission_dir/src/requirements.txt"

if [ "$#" -eq 0 ]; then
    set -- --port 8012
fi
cd "$submission_dir/src/Linked"
exec "$venv_python" -m linkedin_post_agent.review_web "$@"
