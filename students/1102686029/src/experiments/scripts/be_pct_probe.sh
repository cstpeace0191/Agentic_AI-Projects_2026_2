#!/bin/bash
export CUDA_MPS_PIPE_DIRECTORY=/tmp/mps_pipe CUDA_MPS_LOG_DIRECTORY=/tmp/mps_log
mkdir -p $CUDA_MPS_PIPE_DIRECTORY $CUDA_MPS_LOG_DIRECTORY; nvidia-cuda-mps-control -d
for p in 40 45 50 55 60; do
  CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=$p timeout 90 python -c "
import torch,time
from transformers import AutoModelForCausalLM
m=AutoModelForCausalLM.from_pretrained('Qwen/Qwen2.5-3B-Instruct',dtype=torch.bfloat16).cuda().eval()
sm=torch.cuda.get_device_properties(0).multi_processor_count
x=torch.randint(0,1000,(8,40),device='cuda')
try:
    with torch.inference_mode(): m.generate(x,max_new_tokens=8,min_new_tokens=8,do_sample=False); torch.cuda.synchronize()
    print('pct=$p sm',sm,'OK')
except Exception as e: print('pct=$p sm',sm,'FAIL',str(e)[:60])
" 2>&1 | grep "^pct"
done
echo quit | nvidia-cuda-mps-control
