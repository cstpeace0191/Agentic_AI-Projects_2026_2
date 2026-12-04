#!/bin/bash
# E1/E2 resolution sweep: fixed stratified 200-sample set (seed 0), Qwen2.5-VL-3B, Thor MAXN
cd ~/screenspot-pro
mkdir -p results/sweep
echo "START $(date -Is) nvpmodel=$(cat /var/lib/nvpmodel/status 2>/dev/null)" > results/sweep/STATUS
for tok in 1280 2048 4096 0; do
  mp=$((tok*784)); name="cap${tok}"; [ "$tok" = 0 ] && { mp=0; name=native; }
  echo "RUN $name $(date -Is)" >> results/sweep/STATUS
  docker run --rm --name ssp-sweep --runtime nvidia --ipc=host -u $(id -u):$(id -g) \
    -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf \
    -v $HOME/.cache/huggingface:/hf:ro -v $PWD:/work -w /work ssp-eval:26.05 \
    python ssp_profile.py --repo /work/ScreenSpot-Pro-GUI-Grounding --data /work/data/ScreenSpot-Pro \
      --n 200 --seed 0 --max_pixels $mp --out results/sweep/${name}.jsonl \
    > results/sweep/${name}.log 2>&1
  echo "END $name rc=$? $(tail -1 results/sweep/${name}.log) $(date -Is)" >> results/sweep/STATUS
done
echo "ALL DONE $(date -Is)" >> results/sweep/STATUS
