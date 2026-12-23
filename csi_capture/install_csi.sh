#!/bin/bash
# Fetches, builds, and installs the driver and VesperCSI for the running kernel, all of README.md, section 4, from step 5:
#   ./install_csi.sh
# install_receiver.sh runs it at the first boot. A second run does only what is left, and builds again after a change.
set -euo pipefail
cd "$(dirname "$0")"

if [ "$(id -u)" = 0 ]; then
    echo "Run this without sudo. VesperCSI refuses to be built by the administrator." >&2
    exit 1
fi

# What the result depends on
version=$( { uname -r; cat ./*.sh driver/*.patch program/*.patch; } | sha256sum)
if [ "$(cat build/version 2> /dev/null)" != "$version" ]; then
    rm -rf build
    mkdir build
    echo "$version" > build/version
fi
if [ -e build/installed ]; then
    echo "The CSI driver and VesperCSI are already installed."
    exit
fi

./fetch_sources.sh
./build_driver.sh
(cd build/vespercsi && ./configure --targets=vespercsi && make)
sudo make -C build/feitcsi-iwlwifi install
sudo cp build/feitcsi-iwlwifi/firmware/iwlwifi-ty-a0-gf-a0* /lib/firmware/
sudo make -C build/vespercsi install
touch build/installed
echo "The CSI driver and VesperCSI are installed. The driver runs from the next boot on."
