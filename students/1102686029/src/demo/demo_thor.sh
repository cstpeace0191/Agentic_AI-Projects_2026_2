#!/bin/bash
# Run the live demo on a Jetson board (tested: Jetson AGX Thor, MAXN) and view it in the Mac browser.
#   ./demo_thor.sh start   # sync code -> Thor, start container, open SSH tunnel, open browser
#   ./demo_thor.sh stop    # stop container on Thor + close tunnel
set -e
H="${JETSON_HOST:-thor}"   # ssh alias of the Jetson board (set JETSON_HOST to override)
JD="${JETSON_DIR:-screenspot-pro}"   # working folder on the Jetson, relative to its home (set JETSON_DIR to override)
cd "$(dirname "$0")"
case "${1:-start}" in
start)
  rsync -a --exclude models --exclude .venv --exclude results --exclude '__pycache__' ./ "$H":"$JD"/demo/
  ssh "$H" "cd ~/$JD" '&& docker rm -f ssp-demo >/dev/null 2>&1; docker run -d --name ssp-demo --runtime nvidia --ipc=host --network host -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf -e GRADIO_ANALYTICS_ENABLED=False -e SSP_MODEL=Qwen/Qwen2.5-VL-3B-Instruct -e SSP_HOST=127.0.0.1 -e SSP_PORT=7860 -v $HOME/.cache/huggingface:/hf:ro -v $PWD/demo:/demo -w /demo ssp-demo:26.05 python app.py >/dev/null'
  echo "waiting for model load + warmup on Thor ..."
  until ssh "$H" 'docker logs ssp-demo 2>&1 | grep -q "warmup done"'; do sleep 3; done
  pkill -f "ssh -fN .*7860:127.0.0.1:7860 $H" 2>/dev/null || true
  ssh -fN -o ExitOnForwardFailure=yes -L 7860:127.0.0.1:7860 "$H"
  echo "ready: http://127.0.0.1:7860"; open http://127.0.0.1:7860 ;;
stop)
  ssh "$H" 'docker rm -f ssp-demo' || true
  pkill -f "ssh -fN .*7860:127.0.0.1:7860 $H" || true ;;
esac
