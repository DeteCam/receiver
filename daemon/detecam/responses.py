"""From a recording to the response of every antenna, which the estimator compares with its model (ai SPEC-002 S2).

Each row is an antenna (ring elements 0 to 15, then the reference), each column a group of neighbouring subcarriers.
The values mean the same as in simulation/localization_3d/synthesize_csi.py: a ring element divided by the reference
antenna, times the usual strength of the reference at that frequency.
"""
import numpy as np

from . import neighbours  # noqa: F401  (finds the modules of the last imports)
from .interfaces import MeasureError
from .recording import POSES_DEG

from antenna_tagger import card_seconds
from antenna_values import RING, TooFewPackets, antenna_values

CONJUGATED = True                   # the card writes the complex conjugate of the channel. Seen in public recordings,
                                    # not yet with our card (재는_순서와_기록_파일.md 7)


def responses(recording, calibration, source=0):
    """(x, df): x is complex64 [pose, 17, column], df each column's distance from the middle of the channel in Hz.
    source: which transmitter of a calibration. A pose or an antenna without enough packets has zeros."""
    used = np.flatnonzero((recording.source == source) & (recording.state >= 0))
    filled = np.any(recording.csi[used], axis=(0, 1, 2))        # the card gives zeros for the pilot subcarriers
    groups, df = columns(recording.freq_hz[filled])
    try:
        found = antenna_values(
            recording.csi[used][..., filled], recording.gain[used], "2.4" if np.min(recording.freq_hz) < 3e9 else "5",
            card_seconds(recording.t_card)[used], recording.pose[used], recording.state[used], calibration.anchor,
            groups, CONJUGATED, len(POSES_DEG))
    except TooFewPackets as error:
        raise MeasureError("few_packets", str(error)) from None

    x = np.zeros((len(POSES_DEG), RING + 1, len(df)), np.complex64)
    for port, element in enumerate(calibration.element_of_port):
        x[:, element] = found.value[:, port] / calibration.port[element]
    x[:, RING] = 1.0
    size = np.sqrt(np.mean(found.strength ** 2, axis=1, keepdims=True))
    return x * np.divide(found.strength, size, out=np.zeros_like(found.strength), where=size > 0)[:, None], df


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

