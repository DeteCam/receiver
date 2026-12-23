#!/bin/bash
# Installs the receiver's program on the Raspberry Pi and starts it. detecam-setup.service runs this at the first boot,
# and again every 30 seconds until it has worked. Later it changes the program to another commit or branch:
#   sudo detecam-install-receiver main
set -euo pipefail

root=${DETECAM_ROOT:-}                      # the tests install into an empty folder
settings=$root/etc/detecam
repository=/opt/detecam/receiver
programs=$root/opt/detecam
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

fetch() {                                   # NAME COMMIT FOLDER...: those folders of our repository of that name
    local name=$1 commit=$2 whole=$programs/$1 folder=$programs/$1
    shift 2
    if [ ! -d "$folder" ]; then
        # Under another name until it is complete, so that a broken download is not taken for the real thing
        folder=$whole.part
        rm -rf "$folder"
        git init -q "$folder"
        git -C "$folder" remote add origin "https://github.com/DeteCam/$name"
    fi
    # Git does not trust the folder of another user unless it is told to
    local git=(git -c "safe.directory=*" -C "$folder")
    "${git[@]}" sparse-checkout set "$@"
    "${git[@]}" fetch -q --depth 1 --filter=blob:none origin "$commit"
    "${git[@]}" checkout -q --detach FETCH_HEAD
    echo "Program: $name $("${git[@]}" log -1 --format='%H %s')"
    # The CSI programs refuse to be built by the administrator
    chown -R "$LOGIN_USER" "$folder"
    [ "$folder" = "$whole" ] || mv "$folder" "$whole"
}

fetch_program() {
    # The drawings are large, and of the simulation only the estimator is needed
    fetch receiver "$COMMIT" daemon firmware csi_capture simulation/localization_3d
    if [ "$ROLE" = receiver ]; then         # the fake one does not have to tell cameras from other devices
        # shellcheck source=../ai_version.conf
        . "$root$repository/daemon/ai_version.conf"
        fetch ai "$AI_COMMIT" model
    fi
    # The next change of the program uses the script that came with this one
    install -D -m 755 "$root$repository/daemon/pi_setup/install_receiver.sh" \
        "$root/usr/local/sbin/detecam-install-receiver"
}

reserve_card() {
    # Otherwise NetworkManager uses the AX210 to look for networks while the receiver measures with it
    mkdir -p "$root/etc/NetworkManager/conf.d"
    printf '[keyfile]\nunmanaged-devices+=driver:iwlwifi\n' > "$root/etc/NetworkManager/conf.d/90-detecam.conf"
    systemctl reload NetworkManager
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

install_csi() {
    # Takes long. Without it the receiver still talks to the phone, so a failure is told and does not start all over.
    local folder=$root$repository/csi_capture before
    before=$(stat -c %Y "$folder/build/installed" 2> /dev/null || true)
    if ! runuser -u "$LOGIN_USER" -- env HOME="/home/$LOGIN_USER" "$folder/install_csi.sh"; then
        echo "The CSI driver is not installed. Look above, and then run $repository/csi_capture/install_csi.sh."
    elif [ "$(stat -c %Y "$folder/build/installed")" != "$before" ]; then
        new_driver=yes
    fi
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
[ "$ROLE" = fake-receiver ] || reserve_card
keep_logs
start_program
clean_card
new_driver=no
[ "$ROLE" = fake-receiver ] || install_csi
touch "$settings/setup-done"
sleep 5                                     # a program that cannot start has stopped by then
echo "Done. detecam-receiver.service is $(systemctl is-active detecam-receiver.service || true)."
if [ "$new_driver" = yes ]; then
    if [ -t 1 ]; then
        echo "The CSI driver is new. Restart to use it: sudo reboot"
    else
        echo "Restarting once, because the CSI driver is new."
        systemctl reboot
    fi
fi
