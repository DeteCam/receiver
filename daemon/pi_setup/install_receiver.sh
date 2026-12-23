#!/bin/bash
# Installs the receiver's program on the Raspberry Pi and starts it. detecam-setup.service runs this at the first boot,
# and again every 30 seconds until it has worked. Later it changes the program to another commit or branch:
#   sudo detecam-install-receiver main
set -euo pipefail

root=${DETECAM_ROOT:-}                      # the tests install into an empty folder
settings=$root/etc/detecam
repository=/opt/detecam/receiver
units=$root/etc/systemd/system
card=$root/boot/firmware
# shellcheck source=/dev/null
. "$settings/setup.conf"                    # ROLE, COMMIT, LOGIN_USER, SCENARIO
COMMIT=${1:-$COMMIT}

wait_for_clock() {
    # The clock has no battery. While it is behind, the certificate of GitHub and the package lists look invalid.
    for _ in $(seq 60); do
        [ "$(timedatectl show --property NTPSynchronized --value)" = yes ] && return
        sleep 2
    done
    echo "The clock is still not set. Going on with $(date)."
}

hold_kernel() {
    # The CSI driver is built for one kernel. An upgrade would leave the receiver without it.
    local packages
    mapfile -t packages < <(dpkg-query -W -f '${db:Status-Abbrev} ${Package}\n' 'linux-image-*' 'linux-headers-*' |
        awk '$1 == "ii" {print $2}')
    apt-mark hold "${packages[@]}"
}

install_packages() {
    local packages=(git bluez python3-dbus-fast python3-numpy python3-serial)
    if [ "$ROLE" = receiver ]; then
        packages+=(build-essential flex bison libnl-3-dev libnl-genl-3-dev libconfig-dev iw)
    fi
    export DEBIAN_FRONTEND=noninteractive
    dpkg --configure -a                     # finishes an installation that lost its power
    apt-get update
    apt-get install -y --no-install-recommends "${packages[@]}"
}

fetch_program() {
    local folder=$root$repository
    if [ ! -d "$folder" ]; then
        # Under another name until it is complete, so that a broken download is not taken for the real thing
        folder=$folder.part
        rm -rf "$folder"
        git init -q "$folder"
        git -C "$folder" remote add origin https://github.com/DeteCam/receiver
    fi
    # The drawings are large, and of the simulation only the estimator is needed
    git -C "$folder" sparse-checkout set daemon firmware csi_capture simulation/localization_3d
    git -C "$folder" fetch -q --depth 1 --filter=blob:none origin "$COMMIT"
    git -C "$folder" checkout -q --detach FETCH_HEAD
    # The CSI programs refuse to be built by the administrator
    chown -R "$LOGIN_USER" "$folder"
    [ "$folder" = "$root$repository" ] || mv "$folder" "$root$repository"
    # The next change of the program uses the script that came with this one
    install -D -m 755 "$root$repository/daemon/pi_setup/install_receiver.sh" \
        "$root/usr/local/sbin/detecam-install-receiver"
    echo "Program: $(git -c safe.directory='*' -C "$root$repository" log -1 --format='%H %s')"
}

keep_logs() {
    # There is no screen, so what went wrong must still be there after the next start
    mkdir -p "$root/etc/systemd/journald.conf.d"
    printf '[Journal]\nStorage=persistent\nSystemMaxUse=200M\n' > "$root/etc/systemd/journald.conf.d/90-detecam.conf"
    systemctl restart systemd-journald
}

start_program() {
    local daemon=$repository/daemon options=$root/etc/default/detecam-receiver
    if ! cmp -s "$root$daemon/bluetooth_main.conf" "$root/etc/bluetooth/main.conf"; then
        install -m 644 "$root$daemon/bluetooth_main.conf" "$root/etc/bluetooth/main.conf"
        systemctl restart bluetooth         # throws out whoever is connected, so only when it is needed
    fi
    install -m 644 "$root$daemon/detecam-receiver.service" "$units/detecam-receiver.service"
    rm -f "$options"
    if [ "$ROLE" = fake-receiver ]; then
        echo "OPTIONS=--fake $daemon/scenarios/$SCENARIO" > "$options"
    fi
    systemctl daemon-reload
    systemctl enable detecam-receiver.service
    systemctl restart detecam-receiver.service
}

clean_card() {
    # The number and the Wi-Fi password are now where only the administrator can read them
    rm -rf "$card/detecam"
    echo "# Used at the first boot. The settings are now in /etc/netplan." > "$card/network-config"
}

[ "$(dpkg --print-architecture)" = arm64 ] || { echo "This needs the 64-bit Raspberry Pi OS." >&2; exit 1; }
wait_for_clock
[ "$ROLE" = fake-receiver ] || hold_kernel
install_packages
fetch_program
keep_logs
start_program
clean_card
touch "$settings/setup-done"
sleep 5                                     # a program that cannot start has stopped by then
echo "Done. detecam-receiver.service is $(systemctl is-active detecam-receiver.service || true)."
