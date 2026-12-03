#!/bin/bash
# SM-100% baseline on the same 96 samples as the SM-50/25 runs (starts after run_e4.sh finishes)
cd ~/screenspot-pro; R=results/e4
until grep -q "ALL DONE" $R/STATUS; do sleep 20; done
python3 power_sampler.py $R/power_b.csv 0.02 & SP=$!
for spec in "sm100n96_down4096 --cap 4096 --depth 1" "sm100n96_zoom1280 --cap 1280 --depth 3"; do
  set -- $spec; name=$1; shift
  echo "RUN $name $(date +%s.%N)" >> $R/STATUS
  docker run --rm --name ssp-e4 --runtime nvidia --ipc=host -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf \
    -v $HOME/.cache/huggingface:/hf:ro -v $PWD:/work -w /work ssp-eval:26.05 ./e4_inner.sh 100 --n 96 --strategies center "$@" --out $R/$name.jsonl > $R/$name.log 2>&1
  echo "END $name rc=$? $(date +%s.%N) $(grep '^ACC' $R/$name.log | tr '\n' ' ')" >> $R/STATUS
done
kill $SP
echo "ALL DONE B $(date -Is)" >> $R/STATUS
