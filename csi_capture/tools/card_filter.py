"""Tells the card to make CSI only for packets from the given addresses, before anything can get lost on the way.

    sudo python3 card_filter.py aa:bb:cc:dd:ee:ff [more addresses]
    sudo python3 card_filter.py --all

Run it before VesperCSI starts: the driver hands the list to the firmware when VesperCSI switches the CSI on. The list holds
until the driver is loaded again. The firmware must announce "CSI reporting V2", as the ty-a0-gf-a0 files 83 and 89 do.
"""
import argparse
from pathlib import Path

from source_filter import normalize_mac

DEBUGFS = Path("/sys/kernel/debug/iwlwifi")
MOST_ADDRESSES = 20             # IWL_NUM_CHANNEL_ESTIMATION_FILTER_ADDRS


def set_addresses(macs, debugfs=DEBUGFS):
    """Writes the list for each card and returns how many cards took it. An empty list lets every address through."""
    addresses = list(dict.fromkeys(normalize_mac(mac) for mac in macs))
    if len(addresses) > MOST_ADDRESSES:
        raise ValueError(f"the firmware takes {MOST_ADDRESSES} addresses at most, not {len(addresses)}")
    cards = sorted(Path(debugfs).glob("*/iwlmvm/csi_addresses"))
    for card in cards:
        card.write_text(" ".join(addresses) + "\n")     # in one write: each write replaces the whole list
        if card.read_text().split() != addresses:
            raise OSError("the driver did not keep the addresses")
    return len(cards)


def main():
    parser = argparse.ArgumentParser(description="Let the card make CSI for these senders only")
    parser.add_argument("source", nargs="*", help="MAC address of a sender to keep")
    parser.add_argument("--all", action="store_true", help="take the filter away")
    options = parser.parse_args()
    if options.all == bool(options.source):
        parser.error("give addresses or --all")
    cards = set_addresses(options.source)
    if not cards:
        raise SystemExit("No card with CSI found. Is the driver from build_driver.sh loaded, and is this run with sudo?")
    print(f"{len(options.source) or 'All'} senders on {cards} card(s)")


if __name__ == "__main__":
    main()
