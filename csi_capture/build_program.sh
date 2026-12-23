#!/bin/bash
# Builds VesperCSI, the program that records the CSI. It refuses to be built by the administrator.
set -euo pipefail
cd "$(dirname "$0")/build/vespercsi"

./configure --targets=vespercsi
make
