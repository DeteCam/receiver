"""Finds the packets of the devices we want: the camera, and on the bench our own transmitter.

card_filter.py keeps other senders out of the recording. This one also works on recordings that were made without it.
"""
import re

import numpy as np


def normalize_mac(text):
    """'AA-BB-CC-DD-EE-FF' -> 'aa:bb:cc:dd:ee:ff'"""
    digits = re.sub(r"[:\-.]", "", text.strip()).lower()
    if not re.fullmatch(r"[0-9a-f]{12}", digits):
        raise ValueError(f"not a MAC address: {text!r}")
    return ":".join(digits[i:i + 2] for i in range(0, 12, 2))


def from_sources(records, wanted):
    """One bool for each record: was it sent by one of the addresses in `wanted`?"""
    addresses = {normalize_mac(mac) for mac in wanted}
    return np.array([record.source in addresses for record in records], bool)
