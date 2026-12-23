"""Shows on the screen which Wi-Fi devices the receiver finds. For the bench: it needs no phone and no head.

    sudo systemctl stop detecam-receiver            only one program at a time can use the card
    sudo python3 list_devices.py --mine 02:00:00:00:00:01

Goes once through all channels, which takes minutes, and shows each device as soon as it has been judged. The addresses
stay hidden, because most of them belong to other people. --mine marks one's own devices.
"""
import argparse
import asyncio
from pathlib import Path

from detecam.capture import CaptureError
from run_receiver import DATA, real_parts


def line(device, mine=()):
    parts = [f"{device.band} GHz channel {device.channel}, {device.width.rstrip('+-')} MHz",
             f"{device.packets_per_s:.1f} packets/s", f"{device.judged} {device.camera_prob:.2f}", *device.reasons]
    if not device.csi_available:
        parts.append("no CSI")
    return " | ".join(parts) + (" <- mine" if device.address in mine else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mine", nargs="+", default=[], metavar="ADDRESS", help="devices to mark")
    parser.add_argument("--data", type=Path, default=DATA, help="folder with the model, as in run_receiver.py")
    args = parser.parse_args()
    mine = {address.lower() for address in args.mine}
    instruments, _, _ = real_parts(Path(args.data))
    try:
        asyncio.run(instruments.scan(lambda device: print(line(device, mine), flush=True)))
    except CaptureError as error:
        raise SystemExit(f"{error}") from None
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
