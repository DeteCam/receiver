#!/bin/bash
# append job lines (one per argument) to the queue
cd "$(dirname "$0")"
mkdir -p logs
for l in "$@"; do flock logs/queue.lock -c "echo '$l' >> logs/queue.txt"; done
wc -l < logs/queue.txt
