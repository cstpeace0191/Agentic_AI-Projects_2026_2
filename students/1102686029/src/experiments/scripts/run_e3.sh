#!/bin/bash
cd ~/screenspot-pro
echo "START $(date -Is)" > results/e3/STATUS
for cap in 1280 2048; do
  docker run --rm --name ssp-e3 --runtime nvidia --ipc=host -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf \
    -v $HOME/.cache/huggingface:/hf:ro -v $PWD:/work -w /work ssp-eval:26.05 \
    python ssp_zoom.py --repo /work/ScreenSpot-Pro-GUI-Grounding --data /work/data/ScreenSpot-Pro --n 200 --cap $cap --depth 3 \
    --out results/e3/zoom_cap${cap}.jsonl > results/e3/zoom_cap${cap}.log 2>&1
  echo "END cap$cap rc=$? $(date -Is)" >> results/e3/STATUS; grep "^ACC" results/e3/zoom_cap${cap}.log >> results/e3/STATUS
done
echo "ALL DONE $(date -Is)" >> results/e3/STATUS
