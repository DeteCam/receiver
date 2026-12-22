#!/bin/bash
# Builds the driver for the running kernel. On another computer, name the prepared kernel and the compiler instead:
#   KLIB_BUILD=/path/to/kernel ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- ./build_driver.sh
set -euo pipefail
cd "$(dirname "$0")/build/feitcsi-iwlwifi"

KLIB_BUILD=${KLIB_BUILD:-/lib/modules/$(uname -r)/build}
version=$(make -s -C "$KLIB_BUILD" kernelversion)
case $version in
    6.12.*) ;;
    *) echo "This kernel is $version. The driver was only built for 6.12 (see README.md)." >&2; exit 1 ;;
esac

make defconfig-iwlwifi-public KLIB_BUILD="$KLIB_BUILD"
make -j"${JOBS:-$(nproc)}" KLIB_BUILD="$KLIB_BUILD"
