#!/bin/bash
# Runs the lines of a jobs file (make_job_lines.sh), <nproc> at a time.  Relative paths start at simulation/.
#   bash run_job_pool.sh <jobs file> <nproc> <log>
#   CPU: default.   One GPU: ENG_GPU=1 bash run_job_pool.sh jobs.txt 1 logs/gpu.log  (ENG_GPU_MEM=4.0e8 for a 4 GB card)
# The log ends with POOL_DONE, or with POOL_FAILED (exit code 1) when a job stopped: its line is there as JOB_FAILED.
cd "$(dirname "$0")" || exit 1
if [ $# -ne 3 ]; then sed -n '2,/^cd/s/^# \{0,1\}//p' "$(basename "$0")" >&2; exit 1; fi
if [ ! -f "$1" ]; then echo "jobs file $1 not found in $(pwd)" >&2; exit 1; fi
mkdir -p logs "$(dirname "$3")"
export NEC_FILES="${NEC_FILES:-localization_3d/nec_cab8_2g4_H4.npy}"   # antenna tables (default: the head in use)
export ENG_RNG=v2 PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export ENG_GPU="${ENG_GPU:-0}"
if [ "$ENG_GPU" = 0 ]; then export CUDA_VISIBLE_DEVICES=""; fi
export ENG_GPU_MEM="${ENG_GPU_MEM:-3.0e8}"
export PY="${PY:-python3}"   # e.g. PY=.venv/bin/python
export LOG="$3"
one_job() {      # $1 = the job line; keeps the exit code of the job, not that of grep
  ( eval "$1" ) 2>&1 | grep --line-buffered -v Warning >> "$LOG"
  local code=${PIPESTATUS[0]}
  if [ "$code" != 0 ]; then echo "JOB_FAILED (exit $code) $1" >> "$LOG"; return 1; fi
}
export -f one_job
echo "POOL_START $1 $(date +%H:%M:%S)" >> "$LOG"
if grep -v '^[[:space:]]*$' "$1" | xargs -d '\n' -P "$2" -I{} bash -c 'one_job "$1"' _ {}; then
  echo "POOL_DONE $1 $(date +%H:%M:%S)" >> "$LOG"
else
  echo "POOL_FAILED $1 $(date +%H:%M:%S)" | tee -a "$LOG" >&2
  exit 1
fi
