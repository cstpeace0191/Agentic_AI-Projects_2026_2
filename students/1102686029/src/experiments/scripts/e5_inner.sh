#!/bin/bash
# inside container: name use_mps mc_pct be_pct(0 = no BE)
name=$1; mps=$2; mcp=$3; bep=$4; R=results/e5
if [ "$mps" = 1 ]; then
  export CUDA_MPS_PIPE_DIRECTORY=/tmp/mps_pipe CUDA_MPS_LOG_DIRECTORY=/tmp/mps_log
  mkdir -p $CUDA_MPS_PIPE_DIRECTORY $CUDA_MPS_LOG_DIRECTORY; nvidia-cuda-mps-control -d
fi
if [ "$bep" != 0 ]; then
  rm -f $R/${name}_be.csv.ready
  CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=$bep python be_llm.py --log $R/${name}_be.csv > $R/${name}_be.log 2>&1 & BE=$!
  until [ -f $R/${name}_be.csv.ready ]; do kill -0 $BE 2>/dev/null || { echo BE_died >&2; exit 3; }; sleep 1; done
fi
for spec in "zoom1280 --cap 1280 --depth 3" "down4096 --cap 4096 --depth 1"; do
  set -- $spec; tag=$1; shift
  echo "MC_START $tag $(date +%s.%N)" >> $R/${name}_mc_times.txt
  CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=$mcp python ssp_zoom.py --repo /work/ScreenSpot-Pro-GUI-Grounding --data /work/data/ScreenSpot-Pro \
    --n 48 --strategies center "$@" --out $R/${name}_${tag}.jsonl > $R/${name}_${tag}.log 2>&1
  echo "MC_END $tag $(date +%s.%N)" >> $R/${name}_mc_times.txt
done
[ "$bep" != 0 ] && { kill -TERM $BE; wait $BE; }
[ "$mps" = 1 ] && echo quit | nvidia-cuda-mps-control
exit 0
