#!/bin/bash
# container-local MPS daemon (private pipe dir) -> does not touch other users' CUDA processes
export CUDA_MPS_PIPE_DIRECTORY=/tmp/mps_pipe CUDA_MPS_LOG_DIRECTORY=/tmp/mps_log
mkdir -p $CUDA_MPS_PIPE_DIRECTORY $CUDA_MPS_LOG_DIRECTORY
nvidia-cuda-mps-control -d && echo "mps daemon up"
for p in 100 50 25; do
  CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=$p python -c "
import torch,time
a=torch.randn(8192,8192,device='cuda',dtype=torch.bfloat16)
for _ in range(3): a@a
torch.cuda.synchronize(); t=time.time()
for _ in range(20): a@a
torch.cuda.synchronize(); dt=(time.time()-t)/20
print(f'pct=$p  sm={torch.cuda.get_device_properties(0).multi_processor_count}  gemm={dt*1e3:.1f}ms  {2*8192**3/dt/1e12:.1f} TFLOPS')
" 2>&1 | grep pct
done
echo quit | nvidia-cuda-mps-control; cat $CUDA_MPS_LOG_DIRECTORY/control.log 2>/dev/null | tail -3
