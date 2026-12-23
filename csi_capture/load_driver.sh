#!/bin/bash
# Takes the running Wi-Fi driver out and starts the installed one:
#   sudo ./load_driver.sh
# A restart would do the same, but the CM4 has once not come back from one until it was unplugged.
set -euo pipefail

root=${DETECAM_ROOT:-}                      # the tests have an empty folder instead of a CM4
updates=$root/lib/modules/$(uname -r)/updates
loaded=$root/sys/module
receiver=detecam-receiver.service           # it holds the card

case $(systemctl is-active "$receiver") in
    active | activating)
        trap 'systemctl start "$receiver"' EXIT
        systemctl stop "$receiver" ;;
esac

# From the top down. The CM4's own Wi-Fi (brcmfmac) goes too: it does not fit the new cfg80211.
for module in iwlmvm iwldvm iwlwifi brcmfmac_wcc brcmfmac_cyw brcmfmac_bca brcmfmac mac80211 cfg80211 compat; do
    [ ! -d "$loaded/$module" ] || timeout 30 modprobe -r "$module" 2> /dev/null || true
    [ ! -d "$loaded/$module" ] || timeout 30 rmmod "$module"
done
modprobe iwlwifi

for module in net/wireless/cfg80211 drivers/net/wireless/intel/iwlwifi/iwlwifi; do
    name=${module##*/}
    if [ "$(cat "$loaded/$name/srcversion")" != "$(modinfo -F srcversion "$updates/$module.ko.xz")" ]; then
        echo "$name is running, but it is not the one in $updates." >&2
        exit 1
    fi
done
for _ in $(seq 20); do                      # the card first has to take its firmware
    if [ -n "$(ls -A "$root"/sys/bus/pci/drivers/iwlwifi/*/net 2> /dev/null)" ]; then
        echo "The CSI driver is running, and the AX210 is ready."
        exit
    fi
    sleep 0.5
done
echo "The CSI driver is running, but there is no AX210. Look at: lspci, and sudo dmesg | grep iwlwifi"
