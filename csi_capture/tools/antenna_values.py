"""From the packets of a measurement with the switch to one complex number for each ring antenna: its signal over that
of the reference antenna.

The receiver (daemon/detecam/responses.py) and the simulation (simulation/localization_3d/measured_card.py) both run
this file. So the simulation tests the very rules that the receiver uses (spec FR-4 and FR-5).
"""
from dataclasses import dataclass

import numpy as np

from flip_corrector import signs_in_time
from phase_difference import against_reference
from terminals import reference_terminal, to_terminals

RING = 16
MOST_MISSING = 2                # ring antennas that a pose of the head may lack. Starting value.
KEEP = 0.7                      # of an antenna's packets: those nearest to their middle


class TooFewPackets(ValueError):
    pass


@dataclass(frozen=True)
class AntennaValues:
    value: np.ndarray           # complex [pose, port - 1, column]; zeros for an antenna or a pose that is missing
    strength: np.ndarray        # [pose, column], root mean square of the reference antenna; zeros for a missing pose
    missing: np.ndarray         # [pose, port - 1], True where no packet of the antenna could be used
    anchor: np.ndarray          # complex [column], the switched terminal over the reference with all antennas off
    known: np.ndarray           # [packet], False where the rows could not be given to the terminals
    crossed: np.ndarray         # [packet], True where the first row was given to terminal 1
    sign: np.ndarray            # [packet], +1 or -1; 0 where not known
    flips_per_s: float


def antenna_values(csi, gain, band, time_s, pose, state, stored_anchor=None, groups=None, conjugated=False, poses=3):
    """csi: complex [packet, row, stream, subcarrier] and gain: [packet, terminal, (analogue, digital)], as in
    terminals.py.
    time_s, pose, state: [packet], in the order of time; state 0 = all antennas off, 1 to 16 = the port of the switch.
    stored_anchor: one number from the calibration. It settles the sign that all values have in common; without it the
    sign is a guess.
    groups: lists of subcarriers, one for each column. Without them every subcarrier is a column.
    conjugated: the card wrote the conjugate of the channel. The values and the anchors belong to the channel itself.

    A pose that lacks more than MOST_MISSING antennas counts for nothing. Raises TooFewPackets when two poses do."""
    pose, state = np.asarray(pose), np.asarray(state)
    signals, level, known, crossed = to_terminals(csi, gain, band, pose, state)
    if not np.any(known & (state == 0)):
        raise TooFewPackets("no usable packet with all antennas off")
    signals, pose, state = signals[known], pose[known], state[known]
    if groups is None:
        groups = np.arange(signals.shape[-1])[:, None]
    cross, power = against_reference(np.conj(signals) if conjugated else signals,
                                     reference_terminal(level[known], state), groups)
    anchor = _anchor(cross[state == 0], power[state == 0], stored_anchor)
    signs = signs_in_time(cross, power, anchor, np.asarray(time_s)[known], pose, state)
    ring = signs.sign[:, None] * cross - anchor * power

    value, strength = np.zeros((poses, RING, len(groups)), complex), np.zeros((poses, len(groups)))
    missing = np.ones((poses, RING), bool)
    for at in range(poses):
        for port in np.unique(state[(pose == at) & (state > 0)]):
            mine = (pose == at) & (state == port)
            value[at, port - 1], missing[at, port - 1] = _middle(ring[mine], power[mine]), False
        if np.count_nonzero(missing[at]) > MOST_MISSING:
            value[at] = 0.0
        else:
            strength[at] = np.sqrt(np.mean(power[(pose == at) & (state > 0)], axis=0))
    lost = np.count_nonzero(missing, axis=1) > MOST_MISSING
    if np.count_nonzero(~lost) < max(1, poses - 1):
        raise TooFewPackets(f"antennas without a usable packet in each pose: {np.sum(missing, axis=1).tolist()}")
    sign = np.zeros(len(known))
    sign[known] = signs.sign
    return AntennaValues(value, strength, missing, anchor, known, crossed, sign, signs.flips_per_s)


def _anchor(cross, power, stored):
    """Taken from this measurement, because it moves with the temperature, and for each column on its own, because the
    two receivers inside the card do not follow the frequency alike. The stored value only settles the sign, which the
    card flips now and then."""
    if stored is None:
        total = np.sum(cross, axis=1)
        stored = np.exp(0.5j * np.angle(np.sum(total ** 2)))    # one of the two directions of the line they lie on
    sign = np.where(np.real(np.sum(cross * np.conj(stored), axis=1)) < 0, -1, 1)
    return np.sum(sign[:, None] * cross, axis=0) / np.sum(power, axis=0)


def _middle(ring, power):
    """One antenna's value over its packets: the odd ones out, then the mean weighted by the reference's power."""
    if len(ring) >= 3:
        ratio = ring / power
        middle = np.median(ratio.real, axis=0) + 1j * np.median(ratio.imag, axis=0)
        off = np.mean(np.abs(ratio - middle) ** 2, axis=1)
        keep = np.argsort(off)[:max(2, int(np.ceil(KEEP * len(ring))))]
        ring, power = ring[keep], power[keep]
    return np.sum(ring, axis=0) / np.sum(power, axis=0)
