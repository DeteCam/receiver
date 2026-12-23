"""From a recording to the response of every antenna, which the estimator compares with its model (ai SPEC-002 S2).

Each row is an antenna (ring elements 0 to 15, then the reference), each column a group of neighbouring subcarriers.
The values mean the same as in simulation/localization_3d/synthesize_csi.py: a ring element divided by the reference
antenna, times the usual strength of the reference at that frequency.
"""
import numpy as np

from .interfaces import MeasureError
from .recording import POSES_DEG

RING = 16
MOST_MISSING = 2                    # elements of a pose without a packet. Starting value.
KEEP = 0.7                          # of an antenna's packets: those nearest to their middle, as in the simulation
CONJUGATED = True                   # the card writes the complex conjugate of the channel. Seen in public recordings,
                                    # not yet with our card (재는_순서와_기록_파일.md 7)


def responses(recording, calibration, source=0):
    """(x, df): x is complex64 [pose, 17, column], df each column's distance from the middle of the channel in Hz.
    source: which transmitter of a calibration."""
    used = (recording.source == source) & (recording.state >= 0)
    csi = np.conj(recording.csi[used]) if CONJUGATED else recording.csi[used]
    filled = np.any(csi, axis=(0, 1, 2))            # the card gives zeros for the pilot subcarriers
    csi = csi[..., filled]
    groups, df = columns(recording.freq_hz[filled])
    cross, power = _against_reference(csi, groups)
    pose, state = recording.pose[used], recording.state[used]
    anchor = _anchor(cross[state == 0], power[state == 0], df, calibration.anchor)
    ring = _unflipped(cross, anchor) - anchor * power

    x = np.zeros((len(POSES_DEG), RING + 1, len(df)), np.complex64)
    for at in range(len(POSES_DEG)):
        here = (pose == at) & (state > 0)
        missing = 0
        for port in range(1, RING + 1):
            mine = here & (state == port)
            element = calibration.element_of_port[port - 1]
            if mine.any():
                x[at, element] = _middle(ring[mine], power[mine]) / calibration.port[element]
            else:
                missing += 1
        if missing > MOST_MISSING:
            raise MeasureError("few_packets", f"{missing} antennas without a packet at {POSES_DEG[at]} degrees")
        x[at, RING] = 1.0
        strength = np.sqrt(np.mean(power[here], axis=0))
        x[at] *= strength / np.sqrt(np.mean(strength ** 2))
    return x, df


def width_mhz(freq_hz):
    """20, 40, 80, or 160: the subcarriers cover a little less than the channel."""
    span = (np.max(freq_hz) - np.min(freq_hz)) / 1e6
    return next((width for width in (20, 40, 80) if span < width), 160)


def columns(freq_hz):
    """(groups, df): the subcarriers in as many groups as the simulation has frequencies (signal_model.make_df), and
    each group's distance from the middle of the channel."""
    count = min(len(freq_hz), {20: 16, 40: 24}.get(width_mhz(freq_hz), 32))
    groups = np.array_split(np.argsort(freq_hz), count)
    off = freq_hz - (np.max(freq_hz) + np.min(freq_hz)) / 2     # before the mean: the same numbers for every channel
    return groups, np.array([np.mean(off[group]) for group in groups])


def _against_reference(csi, groups):
    """B times the conjugate of A, and A's power; [packet, column]. A is the row of the reference antenna.

    The card does not say which row belongs to which terminal. The reference has the shorter way and no attenuator, so
    the stronger row is taken for it."""
    packets = np.arange(len(csi))
    a_row = np.argmax(np.sum(np.abs(csi) ** 2, axis=(2, 3)), axis=1)
    a, b = csi[packets, a_row], csi[packets, 1 - a_row]
    cross, power = b * np.conj(a), np.abs(a) ** 2
    return (np.stack([np.mean(cross[..., group], axis=(1, 2)) for group in groups], axis=1),
            np.stack([np.mean(power[..., group], axis=(1, 2)) for group in groups], axis=1))


def _anchor(cross, power, df, stored):
    """B / A with all antennas of the switch off, for each column.

    Taken from this recording, because it moves with the temperature, and for each column on its own, because the two
    receivers inside the card do not follow the frequency alike. The stored value only settles the sign, which the card
    flips at random."""
    if len(cross) == 0:
        if stored is None:
            raise MeasureError("few_packets", "no packet with the switch off, and no calibration table")
        return np.full(len(df), stored)
    if stored is None:
        total = np.sum(cross, axis=1)
        stored = np.exp(0.5j * np.angle(np.sum(total ** 2)))    # one of the two directions of the line they lie on
    return np.sum(_unflipped(cross, np.full(len(df), stored)), axis=0) / np.sum(power, axis=0)


def _unflipped(cross, anchor):
    """The card turns B against A by 180 degrees at random. The anchor is stronger than any ring antenna, so B must
    point its way."""
    sign = np.where(np.real(np.sum(cross * np.conj(anchor), axis=1)) < 0, -1, 1)
    return cross * sign[:, None]


def _middle(ring, power):
    """One antenna's value over its packets: the odd ones out, then the mean weighted by the reference's power."""
    if len(ring) >= 3:
        ratio = ring / power
        middle = np.median(ratio.real, axis=0) + 1j * np.median(ratio.imag, axis=0)
        off = np.mean(np.abs(ratio - middle) ** 2, axis=1)
        keep = np.argsort(off)[:max(2, int(np.ceil(KEEP * len(ring))))]
        ring, power = ring[keep], power[keep]
    return np.sum(ring, axis=0) / np.sum(power, axis=0)
