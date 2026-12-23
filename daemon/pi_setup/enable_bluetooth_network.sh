#!/bin/bash
# Lets a laptop reach the receiver over Bluetooth (PAN), for SSH when no network cable fits any more. Run it once on the
# receiver, over the cable, with the laptop next to it:
#   sudo ./enable_bluetooth_network.sh
# It shares the adapter with the app. This is classic Bluetooth: ControllerMode = le in main.conf of BlueZ ends it.
set -euo pipefail

profile=/etc/NetworkManager/system-connections/detecam-bluetooth.nmconnection

# "shared" hands out addresses with dnsmasq and forwards with nftables
apt-get install -y --no-install-recommends dnsmasq-base nftables

# nmcli cannot make this one: it knows the Bluetooth part only for the side that joins
install -m 600 /dev/null "$profile"
cat > "$profile" <<'END'
[connection]
id=detecam-bluetooth
type=bridge
interface-name=pan0
autoconnect=true

[bridge]
stp=false

[bluetooth]
type=nap

[ipv4]
method=shared
address1=10.55.0.1/24

[ipv6]
method=disabled
END
nmcli connection reload
nmcli connection up detecam-bluetooth

bluetoothctl discoverable-timeout 300
bluetoothctl discoverable on
bluetoothctl show | grep -E "Controller|Name|Discoverable:"
read -r -p "Pair the laptop now (README.md, section 6), then press Enter here. "
bluetoothctl discoverable off || true      # it ends by itself after 5 minutes

# The receiver's program lets a paired laptop in by itself. A trusted one also gets in while the program is not running.
bluetoothctl devices Paired | awk '$1 == "Device" {print $2}' | while read -r address; do
    bluetoothctl trust "$address" < /dev/null
done
