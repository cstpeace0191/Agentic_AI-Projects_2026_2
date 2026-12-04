#!/bin/bash
# runs inside the container: optional container-local MPS daemon (private pipe dir) + one ssp_zoom run
pct=$1; shift
if [ "$pct" != 100 ]; then
  export CUDA_MPS_PIPE_DIRECTORY=/tmp/mps_pipe CUDA_MPS_LOG_DIRECTORY=/tmp/mps_log
  mkdir -p $CUDA_MPS_PIPE_DIRECTORY $CUDA_MPS_LOG_DIRECTORY
  nvidia-cuda-mps-control -d
  export CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=$pct
fi
python ssp_zoom.py --repo /work/ScreenSpot-Pro-GUI-Grounding --data /work/data/ScreenSpot-Pro "$@"
rc=$?
[ "$pct" != 100 ] && echo quit | nvidia-cuda-mps-control
exit $rc
