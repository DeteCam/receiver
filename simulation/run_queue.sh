#!/bin/bash
# runs the lines of logs/queue.txt one at a time (one GPU job at a time); stop with: touch logs/queue.stop
cd "$(dirname "$0")"
export NEC_FILES="${NEC_FILES:-localization_3d/nec_cab8_2g4_H4.npy}"  # antenna tables (default: the built head XT40W40r); other heads: set NEC_FILES
export ENG_RNG=v2 PYTHONHASHSEED=0 PY="${PY:-python3}"   # PY: the Python that has Sionna RT, PyNEC and CuPy
mkdir -p logs
touch logs/queue.txt
while [ ! -f logs/queue.stop ]; do
  line=$(flock logs/queue.lock -c 'head -n 1 logs/queue.txt; sed -i 1d logs/queue.txt')
  if [ -n "$line" ]; then
    echo "=== $(date +%H:%M:%S) START $line" >> logs/queue.log
    bash -c "$line" 2>&1 | grep --line-buffered -v Warning >> logs/queue.log
    echo "=== $(date +%H:%M:%S) END" >> logs/queue.log
  else
    sleep 5
  fi
done
