#!/bin/bash
# E5: MC (GUI grounding) + BE (batched LLM generation) GPU sharing, with/without MPS SM partitioning
cd ~/screenspot-pro; R=results/e5; mkdir -p $R
echo "START $(date -Is)" > $R/STATUS
run() { # name mps mc_pct be_pct
  echo "RUN $* $(date -Is)" >> $R/STATUS
  docker run --rm --name ssp-e5 --runtime nvidia --ipc=host -u $(id -u):$(id -g) -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e HF_HOME=/hf \
    -v $HOME/.cache/huggingface:/hf:ro -v $PWD:/work -w /work ssp-eval:26.05 ./e5_inner.sh "$@" > $R/$1_driver.log 2>&1
  echo "END $1 rc=$? $(date -Is) $(grep -h '^ACC' $R/$1_*.log | tr '\n' ' ')" >> $R/STATUS
}
run C0_alone        0 100 0
run C1_timeslice    0 100 100
run C2_mps_nolimit  1 100 100
run C3_mps_be25     1 100 25
run C4_mps_75_25    1 75  25
# C5 was planned as MC 50% / BE 50%, but the BE LLM crashes (CUBLAS_STATUS_EXECUTION_FAILED) when MPS limits it
# to 8 or 10 SMs on Jetson Thor (see be_pct_probe.sh). It was re-run as MC 50% / BE 60% with run_e5_c5_retry.sh.
run C5_mps_50_50    1 50  50
echo "ALL DONE $(date -Is)" >> $R/STATUS
