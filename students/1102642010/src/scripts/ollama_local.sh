#!/usr/bin/env bash
# Self-contained Ollama: everything (binary, models) lives inside this project folder.
# Nothing is installed system-wide and no sudo is needed. Delete ./ollama to remove it.
#
#   scripts/ollama_local.sh install            download the standalone Linux build into ./ollama
#   scripts/ollama_local.sh serve              start the server in the foreground (use tmux)
#   scripts/ollama_local.sh pull qwen3:14b     download a model into ./ollama/models
#   scripts/ollama_local.sh ps | list | ...    any other ollama command
#
# Uses port 11500 so it never clashes with a system Ollama on the default 11434.
# Put in .env:  OLLAMA_API_BASE=http://127.0.0.1:11500
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OL="$HERE/ollama"
export OLLAMA_MODELS="$OL/models"
export OLLAMA_HOST="127.0.0.1:11500"

case "${1:-}" in
  install)
    mkdir -p "$OL" "$OL/models"
    ARCH="$(uname -m)"; case "$ARCH" in x86_64) A=amd64;; aarch64) A=arm64;; *) echo "unsupported arch $ARCH"; exit 1;; esac
    # The download page lists no standalone archive, so these URLs are unverified: try .tar.zst, then .tgz.
    # Override with OLLAMA_URL=<archive url> (e.g. a GitHub release asset: https://github.com/ollama/ollama/releases).
    got=""
    for URL in ${OLLAMA_URL:-"https://ollama.com/download/ollama-linux-$A.tar.zst" "https://ollama.com/download/ollama-linux-$A.tgz"}; do
      echo "trying $URL"
      if curl -fL "$URL" -o "$OL/ollama.pkg"; then got="$URL"; break; fi
    done
    [ -n "$got" ] || { echo "no archive found. Get a Linux amd64/arm64 archive URL from https://github.com/ollama/ollama/releases and re-run with OLLAMA_URL=<url>"; exit 1; }
    case "$got" in
      *.zst) command -v zstd >/dev/null || { echo "need zstd (sudo apt install zstd) to unpack .tar.zst"; exit 1; }
             tar --zstd -xf "$OL/ollama.pkg" -C "$OL" ;;
      *) tar -xzf "$OL/ollama.pkg" -C "$OL" ;;
    esac
    rm -f "$OL/ollama.pkg"
    ls "$OL/bin/ollama" && echo "installed in $OL"
    ;;
  serve) exec "$OL/bin/ollama" serve ;;
  "") sed -n '2,12p' "$0" ;;
  *) exec "$OL/bin/ollama" "$@" ;;
esac
