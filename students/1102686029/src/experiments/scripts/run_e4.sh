#!/bin/bash
# E4: energy (INA sensors, host sampler) + SM limiting (MPS) for downscale vs center zoom-in search
cd ~/screenspot-pro; R=results/e4; mkdir -p $R
echo "START $(date -Is)" > $R/STATUS
python3 power_sampler.py $R/power.csv 0.02 & SP=$!
sleep 20; echo "IDLE_END $(date +%s.%N)" >> $R/STATUS   # first 20 s = idle baseline
run() { # name pct args...
  name=$1; pct=$2; shift 2
  echo "RUN $name $(date +%s.%N)" >> $R/STATUS
  docker run --rm --name ssp-e4 --runtime nvidia --ipc=host -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf \
    -v $HOME/.cache/huggingface:/hf:ro -v $PWD:/work -w /work ssp-eval:26.05 ./e4_inner.sh $pct "$@" --out $R/$name.jsonl > $R/$name.log 2>&1
  echo "END $name rc=$? $(date +%s.%N) $(grep '^ACC' $R/$name.log | tr '\n' ' ')" >> $R/STATUS
}
# A: SM 100%, full 198
run sm100_down4096   100 --n 200 --cap 4096 --depth 1 --strategies center
run sm100_zoom1280   100 --n 200 --cap 1280 --depth 3 --strategies center
run sm100_zoom2048   100 --n 200 --cap 2048 --depth 3 --strategies center
# B: SM 50% / 25%, 96 samples (16 per group)
for p in 50 25; do
  run sm${p}_down4096 $p --n 96 --cap 4096 --depth 1 --strategies center
  run sm${p}_zoom1280 $p --n 96 --cap 1280 --depth 3 --strategies center
done
kill $SP
echo "ALL DONE $(date -Is)" >> $R/STATUS
