#!/bin/bash
# Makes five Wi-Fi cards that exist only in memory and hear only each other, and runs test_wifi.py on them.
#
#   sudo ./run_wifi_tests.sh [test names]           PYTHON=... chooses another Python
#
# Needs: hostapd, iw, iproute2, wireless-regdb, and the kernel module mac80211_hwsim. run_in_vm.sh helps where the
# kernel has no such module.
set -euo pipefail
cd "$(dirname "$0")/.."
mountpoint -q /sys/kernel/debug || mount -t debugfs debugfs /sys/kernel/debug
modprobe mac80211_hwsim radios=5
trap 'modprobe -r mac80211_hwsim' EXIT
iw reg reload           # the kernel may have looked for the rules of the countries before wireless-regdb was installed

cards() {
    for card in /sys/class/ieee80211/*; do
        ! readlink "$card/device/driver" | grep -q "/mac80211_hwsim$" || basename "$card"
    done
}
DETECAM_CARDS=$(cards | xargs) "${PYTHON:-python3}" -m unittest -v "${@:-test_wifi}"
