#!/bin/bash
# Start the on-device grounding server on the Jetson (inside the demo container) and tunnel it to this laptop.
#   JETSON_HOST=<ssh-alias> ./start_ground_server.sh        # then: adk web  (or python run_agent.py <sample_id>)
# Needs on the Jetson: the ssp-demo:26.05 image, the demo folder (src/demo + thor/ground_server.py) in ~/screenspot-pro/demo,
# the dataset in ~/screenspot-pro/data/ScreenSpot-Pro, and Qwen2.5-VL-3B-Instruct in ~/.cache/huggingface.
set -e
H="${JETSON_HOST:-thor}"; JD="${JETSON_DIR:-screenspot-pro}"; cd "$(dirname "$0")"
rsync -a thor/ground_server.py ../demo/grounder.py "$H":"$JD"/demo/
rsync -a ../demo/third_party "$H":"$JD"/demo/
ssh "$H" "cd ~/$JD" '&& docker rm -f ssp-ground >/dev/null 2>&1; docker run -d --name ssp-ground --runtime nvidia --ipc=host --network host -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf -e SSP_MODEL=Qwen/Qwen2.5-VL-3B-Instruct -e SSP_DATA=/data/ScreenSpot-Pro -e SM_SHARE=${SM_SHARE:-100} -v $HOME/.cache/huggingface:/hf:ro -v $PWD/data:/data:ro -v $PWD/demo:/demo -w /demo ssp-demo:26.05 python ground_server.py >/dev/null
  until docker logs ssp-ground 2>&1 | grep -q "Uvicorn running"; do sleep 3; done'
pkill -f "ssh -fN .*7861:127.0.0.1:7861 $H" 2>/dev/null || true
ssh -fN -o ExitOnForwardFailure=yes -L 7861:127.0.0.1:7861 "$H"
echo "grounding server ready: http://127.0.0.1:7861/health"
