#!/bin/bash
# run_job_pool.sh <jobs file> <nproc> <log> [wait: text that must appear in logs/cpu_pool.log first]
cd "$(dirname "$0")"
mkdir -p logs
export NEC_FILES="${NEC_FILES:-localization_3d/nec_cab8_2g4_H4.npy}"  # antenna tables (default: the built head XT40W40r); other heads: set NEC_FILES
export ENG_RNG=v2 PYTHONHASHSEED=0 ENG_GPU=0 CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 ENG_GPU_MEM=3.0e8
export PY="${PY:-python3}" LOGF=$3   # e.g. PY="taskset -c 4-11 .venv/bin/python" keeps cores free for the GPU queue
if [ -n "$4" ]; then while ! grep -q "$4" logs/cpu_pool.log; do sleep 20; done; fi
echo "POOL_START $1 $(date +%H:%M:%S)" >> $3
xargs -P $2 -I{} bash -c "{} 2>&1 | grep --line-buffered -v Warning >> $3" < $1
echo "POOL_DONE $1 $(date +%H:%M:%S)" >> $3
