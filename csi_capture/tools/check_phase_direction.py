"""Does the card write the channel, or its complex conjugate?

    python3 check_phase_direction.py wide.csi

Needs packets of 40 MHz in the format HT or VHT, from any sender: a router that is set to 40 MHz will do. 802.11 lets
the sender turn the upper half of such a packet ahead by 90 degrees, and the card does not undo it. So the upper half is
ahead in the channel, and behind in its conjugate. The receiver's program takes the conjugate back (CONJUGATED in
daemon/detecam/responses.py), because the public recordings with this driver hold it. Our card has to be seen first.
"""
import argparse

import numpy as np

from csi_record import read_file

LOWER, UPPER = np.arange(-58, -1), np.arange(2, 59)     # the subcarriers of a packet of 40 MHz
NEAR = 24                       # subcarriers on each side of the middle that show the channel's own slope there
CLOSE = 8                       # and those that are compared
SURE_DEG = 45.0                 # around +90 or -90
FEWEST = 10                     # packets


def upper_half_deg(csi):
    """How far the upper half of a packet is ahead of the lower one. csi: complex [subcarrier], 0 for the pilots."""
    lower, upper = csi[:len(LOWER)], csi[len(LOWER):]
    steps = np.concatenate([lower[-NEAR:][1:] * np.conj(lower[-NEAR:][:-1]), upper[1:NEAR] * np.conj(upper[:NEAR - 1])])
    steps = steps[steps != 0]
    slope = np.angle(np.sum(steps / np.abs(steps)))
    below = np.sum(lower[-CLOSE:] * np.exp(-1j * slope * LOWER[-CLOSE:]))
    above = np.sum(upper[:CLOSE] * np.exp(-1j * slope * UPPER[:CLOSE]))
    return float(np.degrees(np.angle(above * np.conj(below))))


def judge(records):
    """("channel", "conjugate", or "unclear"; the usual lead of the upper half in degrees; how many packets)."""
    leads = [upper_half_deg(row[0]) for record in records
             if record.frame_format in ("HT", "VHT") and record.bandwidth_mhz == 40
             and record.csi.shape[2] == len(LOWER) + len(UPPER) for row in record.csi if np.any(row[0])]
    if not leads:
        return "unclear", float("nan"), 0
    usual = float(np.degrees(np.angle(np.sum(np.exp(1j * np.radians(leads))))))
    for name, right in (("channel", 90.0), ("conjugate", -90.0)):
        if len(leads) >= FEWEST and abs(usual - right) <= SURE_DEG:
            return name, usual, len(leads)
    return "unclear", usual, len(leads)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("capture")
    found, usual, count = judge(read_file(parser.parse_args().capture)[0])
    print(f"{count} rows of packets with 40 MHz. The upper half is ahead by {usual:.0f} degrees "
          "(channel: 90, conjugate: -90)")
    print({"channel": "The card writes the channel itself. Set CONJUGATED = False in daemon/detecam/responses.py",
           "conjugate": "The card writes the conjugate, as CONJUGATED = True in daemon/detecam/responses.py expects",
           "unclear": f"Unclear. It takes at least {FEWEST} rows from a sender close by"}[found])


if __name__ == "__main__":
    main()
