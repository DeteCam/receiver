#!/usr/bin/env python3
"""Prepares a freshly written Raspberry Pi OS card, on the laptop. The receiver then sets itself up at the first boot.

    python3 prepare_card.py --role fake-receiver     Raspberry Pi 4B that plays the receiver
    python3 prepare_card.py --role receiver          the CM4

It finds the card that is open on this computer, or takes its folder as the first argument. It writes only there, and
only after it has recognised a card of Raspberry Pi OS Lite. The first boot reads user-data, meta-data and
network-config (cloud-init), makes the user, and starts install_receiver.sh.
"""
import argparse
import getpass
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
CARD = "/boot/firmware"                     # where the Raspberry Pi shows the folder that we write to
SERVICE = "daemon/detecam-receiver.service"
CSI_IMAGE = "2026-04-13"                    # our CSI driver is built for the kernel of this image
# Where a desktop opens the card: Ubuntu up to 24.04, later ones, and macOS
PLACES = ("media/*/bootfs*", "run/media/*/bootfs*", "Volumes/bootfs*")
IMAGE_FILES = ("cmdline.txt", "config.txt", "issue.txt", "kernel8.img", "user-data", "meta-data", "network-config")
# What an earlier run or Raspberry Pi Imager may have added to the kernel's command line
OUR_OPTIONS = ("ds=nocloud", "cfg80211.ieee80211_regdom=", "pcie_aspm=")


def open_card(root="/"):
    """The folder of the one card that is open on this computer. A folder that a card has left behind is empty."""
    folders = [folder for place in PLACES for folder in sorted(Path(root).glob(place))]
    found = [folder for folder in folders if (folder / "issue.txt").is_file()]
    if not found:
        sys.exit("No Raspberry Pi OS card is open on this computer. Take it out, put it in again, and wait until the "
                 "file manager shows bootfs.")
    if len(found) > 1:
        sys.exit(f"More than one card is open: {', '.join(map(str, found))}. Name the folder of the right one.")
    return found[0]


def image_date(card):
    """The date of the image on the card. Stops if this is not the boot partition of Raspberry Pi OS Lite."""
    missing = [name for name in IMAGE_FILES if not (card / name).is_file()]
    if missing:
        sys.exit(f"{card} is not the boot partition of a new Raspberry Pi OS card (no {', '.join(missing)}). "
                 "Nothing was written.")
    issue = (card / "issue.txt").read_text(encoding="utf-8", errors="replace")
    date = re.search(r"Raspberry Pi reference (\d{4}-\d\d-\d\d)", issue)
    if not date:
        sys.exit(f"{card}/issue.txt does not name a Raspberry Pi OS image. Nothing was written.")
    if not re.search(r"\bstage2\b", issue):
        sys.exit("This is not Raspberry Pi OS Lite. Write the card again with the Lite image. Nothing was written.")
    return date[1]


def public_key(path):
    """The key without its comment, which often holds the name of a person and a computer."""
    candidates = [path] if path else [Path.home() / ".ssh" / f"id_{kind}.pub" for kind in ("ed25519", "ecdsa", "rsa")]
    found = next((file for file in candidates if file.is_file()), None)
    if not found:
        sys.exit("No SSH public key. Make one with: ssh-keygen -t ed25519    or name it with --ssh-key")
    text = found.read_text(encoding="utf-8", errors="replace")
    key = re.fullmatch(r"((?:ssh|ecdsa|sk)-[\w@.-]+ [A-Za-z0-9+/]+=*)(?: [^\n]*)?\s*", text)
    if not key:
        sys.exit(f"{found} is not one SSH public key. Give the file that ends in .pub, never the private one.")
    return key[1]


def git(*arguments):
    done = subprocess.run(["git", "-C", str(REPOSITORY), *arguments], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def pinned_commit(wanted, needed):
    """The full commit that the Raspberry Pi will download. It must be on GitHub and hold the needed files."""
    if not shutil.which("git"):
        sys.exit("git is not installed on this computer. Install it first.")
    commit = git("rev-parse", "--verify", "--quiet", f"{wanted or 'HEAD'}^{{commit}}")
    if not commit:
        if wanted and re.fullmatch(r"[0-9a-f]{40}", wanted):
            return wanted                   # not in this copy, so it cannot be checked here
        sys.exit("Cannot tell which commit to install. Name one with --commit (all 40 characters).")
    if not git("branch", "--remotes", "--contains", commit):
        sys.exit(f"Commit {commit[:10]} is not on GitHub, so the Raspberry Pi could not download it. "
                 "Push it, or change to main and pull.")
    for file in needed:
        if git("cat-file", "-e", f"{commit}:{file}") is None:
            sys.exit(f"Commit {commit[:10]} has no {file}. Choose a newer one, for example --commit origin/main.")
    return commit


def wifi_password(name):
    print(f"The password of {name} is written to the card as it is. The Raspberry Pi moves it from the part of the "
          "card that any computer can read to the part that only its administrator can.")
    password = getpass.getpass(f"Password of {name} (it is not shown while you type): ")
    if not 8 <= len(password.encode()) <= 63:
        sys.exit("A Wi-Fi password has 8 to 63 characters. Nothing was written.")
    return password


def as_yaml(data):
    """JSON is also YAML, and json.dumps gets every quote right."""
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def user_data(hostname, user, key):
    setup = f"{CARD}/detecam"
    return "#cloud-config\n" + as_yaml({
        "hostname": hostname,
        "manage_etc_hosts": True,
        "timezone": "Asia/Seoul",
        "apt": {"preserve_sources_list": True},             # otherwise cloud-init writes its own list of servers
        # "user" changes the image's own first user and keeps its groups. "users" would make one without any.
        "user": {"name": user, "shell": "/bin/bash", "lock_passwd": True, "ssh_authorized_keys": [key],
                 "sudo": "ALL=(ALL) NOPASSWD:ALL"},         # there is no password that sudo could ask for
        "ssh_pwauth": False,
        "runcmd": [
            ["systemctl", "enable", "--now", "ssh"],
            ["install", "-D", "-m", "600", f"{setup}/receiver.json", "/etc/detecam/receiver.json"],
            ["install", "-m", "644", f"{setup}/setup.conf", "/etc/detecam/setup.conf"],
            ["install", "-m", "755", f"{setup}/install_receiver.sh", "/usr/local/sbin/detecam-install-receiver"],
            ["install", "-m", "644", f"{setup}/detecam-setup.service", "/etc/systemd/system/detecam-setup.service"],
            ["rm", "-f", "/etc/detecam/setup-done"],
            ["systemctl", "enable", "detecam-setup.service"],
            ["systemctl", "start", "--no-block", "detecam-setup.service"],
        ],
    })


def network_config(wifi, country, password):
    if not wifi:
        return "# Nothing to set: the wired network works by itself.\n"
    return as_yaml({"network": {
        "version": 2,
        "ethernets": {"eth0": {"dhcp4": True, "dhcp6": True, "optional": True}},
        "wifis": {"wlan0": {"dhcp4": True, "optional": True, "regulatory-domain": country,
                            "access-points": {wifi: {"password": password}}}},
    }})


def command_line(old, instance, role, country):
    """The kernel's options stay on one line. A second run replaces what the first one added."""
    options = [option for option in old.split() if not option.startswith(OUR_OPTIONS)]
    if role == "receiver":
        options.append("pcie_aspm=off")     # the Wi-Fi card must not put its link to sleep
    if country:
        options.append(f"cfg80211.ieee80211_regdom={country}")
    # With the name of the instance here, cloud-init keeps what it has read and does not look at the card again
    return " ".join([*options, f"ds=nocloud;i={instance}"]) + "\n"


def write(path, text):
    """Under another name first, so that a card pulled out too early keeps the old file."""
    part = path.with_name(path.name + ".new")
    with open(part, "w", encoding="utf-8", newline="\n") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    os.replace(part, path)


def matching(pattern, example):
    def check(text):
        if not re.fullmatch(pattern, text):
            raise argparse.ArgumentTypeError(f"{text!r} does not look like {example}")
        return text
    return check


def read_arguments(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("card", type=Path, nargs="?", metavar="FOLDER",
                        help="the card's boot partition, like /media/$USER/bootfs. Default: the card that is open")
    parser.add_argument("--role", required=True, choices=("fake-receiver", "receiver"))
    parser.add_argument("--serial", type=matching(r"[A-Za-z0-9-]{1,12}", "DC-01"),
                        help="serial number. Default: DC-FAKE for the fake receiver, DC-01 for the real one")
    parser.add_argument("--pin", type=matching(r"[0-9]{6}", "482913"),
                        help="the 6-digit number, if one is already written under the base. Default: a new one")
    parser.add_argument("--ssh-key", type=Path, metavar="FILE.pub", help="default: the public key in ~/.ssh")
    parser.add_argument("--user", default="detecam", type=matching(r"[a-z][a-z0-9_-]{0,30}", "detecam"))
    parser.add_argument("--hostname", type=matching(r"[a-z0-9]([a-z0-9-]{0,40}[a-z0-9])?", "detecam-01"),
                        help="default: detecam- and the end of the serial number")
    parser.add_argument("--scenario", default="숙소_카메라_한_대.json",
                        help="what the fake receiver plays: a file of daemon/scenarios")
    parser.add_argument("--commit", help="what the Raspberry Pi downloads. Default: the commit that you have here")
    parser.add_argument("--wifi", metavar="NAME", help="fake receiver only: join this Wi-Fi too. Asks for the password")
    parser.add_argument("--country", default="KR", type=matching(r"[A-Z]{2}", "KR"), help="country of the Wi-Fi")
    args = parser.parse_args(arguments)
    if args.role == "receiver" and args.wifi:
        parser.error("the CM4 uses the network cable: our CSI driver takes over the system's Wi-Fi modules")
    if "/" in args.scenario:
        parser.error("--scenario is the name of a file in daemon/scenarios")
    args.serial = args.serial or ("DC-FAKE" if args.role == "fake-receiver" else "DC-01")
    args.hostname = args.hostname or "detecam-" + args.serial.lower().removeprefix("dc-").strip("-")
    return args


def main():
    args = read_arguments()
    card, fake = (args.card or open_card()).resolve(), args.role == "fake-receiver"

    # Everything that can go wrong is checked before the first file is written
    date = image_date(card)
    if not fake and date != CSI_IMAGE:
        sys.exit(f"The CM4 needs the image of {CSI_IMAGE}, and this is the one of {date}. Nothing was written.")
    key = public_key(args.ssh_key)
    commit = pinned_commit(args.commit, [SERVICE, *([f"daemon/scenarios/{args.scenario}"] if fake else [])])
    password = wifi_password(args.wifi) if args.wifi else None
    country = args.country if args.wifi else None

    old = (card / "user-data").read_text(encoding="utf-8", errors="replace")
    if any(line.strip() and not line.lstrip().startswith("#") for line in old.splitlines()):
        print("The card already had settings (from Raspberry Pi Imager or an earlier run). They are replaced.")
    if git("status", "--porcelain", "--", "daemon"):
        print("Note: changes in daemon/ that are not committed do not reach the Raspberry Pi.")

    pin = args.pin or f"{secrets.randbelow(10 ** 6):06d}"
    instance = f"detecam-{time.time_ns() // 10 ** 6}"       # a new name makes the next boot a first boot
    setup = {"ROLE": args.role, "COMMIT": commit, "LOGIN_USER": args.user, "SCENARIO": args.scenario if fake else ""}
    (card / "detecam").mkdir(exist_ok=True)
    write(card / "detecam/receiver.json", json.dumps({"serial": args.serial, "pin": pin}) + "\n")
    write(card / "detecam/setup.conf", "".join(f"{name}={shlex.quote(value)}\n" for name, value in setup.items()))
    for name in ("install_receiver.sh", "detecam-setup.service"):
        write(card / "detecam" / name, (HERE / name).read_text(encoding="utf-8"))
    write(card / "network-config", network_config(args.wifi, country, password))
    write(card / "user-data", user_data(args.hostname, args.user, key))
    write(card / "meta-data", f"instance-id: {instance}\n")
    options = (card / "cmdline.txt").read_text(encoding="utf-8")
    write(card / "cmdline.txt", command_line(options, instance, args.role, country))
    os.sync()

    print(f"""
The card is ready ({args.role}, image of {date}, commit {commit[:10]}).

    card              {card}
    serial number     {args.serial}
    6-digit number    {pin}      write it under the base now: it is not shown again

Eject the card, put it into the Raspberry Pi, connect the network{'' if args.wifi else ' cable'} and switch it on.
It downloads and installs the program by itself. To watch:

    ssh {args.user}@{args.hostname}.local
    journalctl -fu detecam-setup""")


if __name__ == "__main__":
    main()
