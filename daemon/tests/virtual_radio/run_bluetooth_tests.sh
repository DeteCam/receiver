#!/bin/bash
# Makes four Bluetooth adapters that exist only in memory and hear only each other, and runs test_bluetooth.py on them.
#
#   sudo ./run_bluetooth_tests.sh [test names]      PYTHON=... chooses another Python
#
# Needs: bluez, bluez-test-tools, dbus, and the kernel module hci_vhci. run_in_vm.sh helps where the kernel has no such
# module. While it runs, the Bluetooth of this computer is off.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
kernel_cpus=/sys/devices/virtual/workqueue/cpumask
cpus_before=$(cat "$kernel_cpus")
service_ran=

clean_up() {
    kill $(jobs -p) 2>/dev/null || true
    wait 2>/dev/null || true
    echo "$cpus_before" > "$kernel_cpus"
    if [ -d /run/systemd/system ]; then
        systemctl unmask --quiet --runtime bluetooth
        [ -z "$service_ran" ] || systemctl start bluetooth
    fi
    rm -r "$work"
}
trap clean_up EXIT

[ -e /dev/vhci ] || modprobe hci_vhci
if [ -d /run/systemd/system ]; then
    ! systemctl is-active --quiet bluetooth || service_ran=yes
    systemctl mask --quiet --runtime --now bluetooth        # or it takes the new adapters for itself
elif [ ! -S /run/dbus/system_bus_socket ]; then
    mkdir -p /run/dbus
    dbus-daemon --system --fork
fi

adapters() { ls /sys/class/bluetooth 2>/dev/null || true; }
before=$(adapters)
# A virtual adapter hears the others only at the instant at which its scan begins, and the kernel throws away what comes
# before it has noted that it scans. So the kernel works on processor 0, and the adapters get what it leaves of that.
echo 1 > "$kernel_cpus"
taskset -c 0 chrt --idle 0 btvirt -L -l4 > "$work/btvirt.log" 2>&1 &
for _ in $(seq 100); do
    new=$(comm -13 <(echo "$before") <(adapters) | xargs)
    [ "$(wc -w <<< "$new")" = 4 ] && break
    sleep 0.1
done

/usr/libexec/bluetooth/bluetoothd -n -f "$PWD/../bluetooth_main.conf" > "$work/bluetoothd.log" 2>&1 &
for _ in $(seq 100); do
    dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.NameHasOwner string:org.bluez |
        grep -q true && break
    sleep 0.1
done

if ! DETECAM_ADAPTERS="$new" "${PYTHON:-python3}" -m unittest -v "${@:-test_bluetooth}"; then
    echo "--- bluetoothd"
    tail -n 40 "$work/bluetoothd.log"
    exit 1
fi
