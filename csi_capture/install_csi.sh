#!/bin/bash
# Installs the driver and VesperCSI for the running kernel and loads the driver (README.md, section 4):
#   ./install_csi.sh           takes the files in prebuilt/. Builds them if those do not fit the kernel or our patches
#   ./install_csi.sh --keep    builds them in any case and puts them into prebuilt/, for after a change of a patch
# install_receiver.sh runs it at the first boot. A second run does only what is left.
set -euo pipefail
cd "$(dirname "$0")"

root=${DETECAM_ROOT:-}                      # the tests install into an empty folder
kernel=$(uname -r)
prebuilt=prebuilt/$kernel
# The modules that an AX210 needs, in the order in which they build on each other
modules=(compat/compat net/wireless/cfg80211 net/mac80211/mac80211 drivers/net/wireless/intel/iwlwifi/iwlwifi
    drivers/net/wireless/intel/iwlwifi/mvm/iwlmvm)

if [ "$(id -u)" = 0 ]; then
    echo "Run this without sudo. VesperCSI refuses to be built by the administrator." >&2
    exit 1
fi

made_from() {                               # everything that decides what comes out of a build
    sha256sum fetch_sources.sh build_driver.sh build_program.sh driver/*.patch program/*.patch
}

build() {
    local tools=(build-essential flex bison libnl-3-dev libnl-genl-3-dev libconfig-dev)
    sudo apt-get update
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${tools[@]}"
    ./fetch_sources.sh
    ./build_driver.sh
    ./build_program.sh
    sudo make -C build/feitcsi-iwlwifi install
    sudo cp build/feitcsi-iwlwifi/firmware/iwlwifi-ty-a0-gf-a0* "$root/lib/firmware/"
    sudo make -C build/vespercsi install
}

keep() {                                    # what is installed now, for the receivers that come after this one
    local module
    rm -rf "$prebuilt"
    for module in "${modules[@]}"; do
        install -D -m 644 "$root/lib/modules/$kernel/updates/$module.ko.xz" "$prebuilt/updates/$module.ko.xz"
    done
    install -D -m 644 -t "$prebuilt/firmware" "$root"/lib/firmware/iwlwifi-ty-a0-gf-a0{-89.ucode,.pnvm}
    install -m 755 "$root/usr/local/bin/vespercsi" "$prebuilt/"
    made_from > "$prebuilt/made_from"
    echo "The new files are in csi_capture/$prebuilt. Commit them together with the change."
}

take_prebuilt() {
    sudo cp -r "$prebuilt/updates" "$root/lib/modules/$kernel/"
    sudo cp "$prebuilt"/firmware/* "$root/lib/firmware/"
    sudo install "$prebuilt/vespercsi" "$root/usr/local/bin/"
    sudo depmod
}

# What the installed files depend on
version=$( { echo "$kernel"; cat ./*.sh driver/*.patch program/*.patch; } | sha256sum)
if [ "$(cat build/version 2> /dev/null)" != "$version" ] || [ "${1:-}" = --keep ]; then
    rm -rf build
    mkdir build
    echo "$version" > build/version
fi
if [ -e build/installed ]; then
    echo "The CSI driver and VesperCSI are already installed."
    exit
fi

if [ "${1:-}" = --keep ]; then
    build
    keep
elif made_from | cmp -s - "$prebuilt/made_from"; then
    echo "Taking the driver and VesperCSI from csi_capture/$prebuilt."
    take_prebuilt
else
    echo "Nothing in csi_capture/prebuilt fits the kernel $kernel and the patches. Building takes about 6 minutes."
    build
fi
sync                                        # the plug may be pulled soon
touch build/installed
echo "The CSI driver and VesperCSI are installed."
if ! sudo ./load_driver.sh; then
    echo "The new driver is not running yet. Switch the receiver off, unplug it, and start it again."
fi
