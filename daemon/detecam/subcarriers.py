"""Frequencies of the values in a CSI record.

The card gives the used subcarriers from the lowest frequency to the highest and leaves out the empty ones between them.
The public FeitCSI recordings (CSIKit, data/feitcsi) show it for every line of the table but "legacy": the phase steps
further just at the gaps below, and in HT and VHT packets of 40 MHz and more it turns by 90 or 180 degrees at the
subcarriers where 802.11 turns them. The card does not undo these turns, but both rows have them, so they are gone from
the ratio of the rows. The pilots of 802.11 are in the table and hold zeros: 7 and 21 on both sides at 20 MHz, for
example.

The same recordings hold the complex conjugate of the channel: the phase rises with the frequency where a delay makes it
fall. Which way it is on our card has to be seen on the bench.
"""
import numpy as np

WIDE, NARROW = 312_500.0, 78_125.0      # Hz between two subcarriers; narrow since Wi-Fi 6

#   (format, MHz): spacing, (first, last) of each part
USED = {
    ("legacy", 20): (WIDE, (-26, -1), (1, 26)),
    ("HT", 20): (WIDE, (-28, -1), (1, 28)),
    ("HT", 40): (WIDE, (-58, -2), (2, 58)),
    ("VHT", 20): (WIDE, (-28, -1), (1, 28)),
    ("VHT", 40): (WIDE, (-58, -2), (2, 58)),
    ("VHT", 80): (WIDE, (-122, -2), (2, 122)),
    ("VHT", 160): (WIDE, (-250, -130), (-126, -6), (6, 126), (130, 250)),
    ("HE", 20): (NARROW, (-122, -2), (2, 122)),
    ("HE", 40): (NARROW, (-244, -3), (3, 244)),
    ("HE", 80): (NARROW, (-500, -3), (3, 500)),
    ("HE", 160): (NARROW, (-1012, -515), (-509, -12), (12, 509), (515, 1012)),
}


def offsets_hz(frame_format, bandwidth_mhz, count):
    """Distance of each subcarrier from the middle of the packet, or None for a packet that is not in the table."""
    if (frame_format, bandwidth_mhz) not in USED:
        return None
    spacing, *parts = USED[frame_format, bandwidth_mhz]
    numbers = np.concatenate([np.arange(first, last + 1) for first, last in parts])
    return numbers * spacing if len(numbers) == count else None
