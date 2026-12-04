#!/bin/bash
cd ~/screenspot-pro; R=results/e5
for try in 1 2; do
  echo "RUN C5_mps_50_60 1 50 60 try$try $(date -Is)" >> $R/STATUS
  docker run --rm --name ssp-e5 --runtime nvidia --ipc=host -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf \
    -v $HOME/.cache/huggingface:/hf:ro -v $PWD:/work -w /work ssp-eval:26.05 ./e5_inner.sh C5_mps_50_60 1 50 60 > $R/C5_mps_50_50_driver.log 2>&1
  rc=$?; echo "END C5_mps_50_60 rc=$rc $(date -Is) $(grep -h '^ACC' $R/C5_mps_50_60_*.log 2>/dev/null | tr '\n' ' ')" >> $R/STATUS
  [ $rc = 0 ] && break
  mkdir -p $R/failed_C5b_try$try; mv $R/C5_mps_50_60_* $R/failed_C5b_try$try/ 2>/dev/null
done
echo "ALL DONE $(date -Is)" >> $R/STATUS
