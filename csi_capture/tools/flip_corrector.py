"""Undoes the 180 degree flips between the two ports with the anchor.

The anchor is a copy of the reference signal that two power splitters feed into the switched port. The switched port is
therefore anchor + ring antenna, and with all antennas off only the anchor is left. The anchor is mostly stronger than
the ring antenna, so of the two signs the one nearer to the anchor is mostly the right one: restore_signs takes it for
each packet on its own. But the card flips the sign only now and then, and in between it stays. signs_in_time uses that
too, which is the rule of spec FR-4.
"""
from dataclasses import dataclass

import numpy as np

CERTAIN = 40.0                  # log odds of a sign that only the anchor decides, with all antennas off
SMALLEST_SPREAD = 0.05          # of the ring antennas against the anchor, power; for a pose where they are all weak


@dataclass(frozen=True)
class Signs:
    sign: np.ndarray            # [packet], +1 or -1
    certainty: np.ndarray       # [packet], 0.5 to 1
    flips_per_s: float          # as counted while the switch stood still


def anchor_value(all_off_ratios, stored=None):
    """Ratio of the ports with all antennas off, from packets that may each be flipped.

    stored: the value from the calibration. Without it the sign of the result is a guess, and with it the sign of
    everything that is corrected later.
    """
    ratios = np.asarray(all_off_ratios, complex)
    if len(ratios) == 0:
        raise ValueError("no packet with all antennas off")
    # Squaring removes the sign, so flipped packets add up too. Size 1 each: no packet outvotes the others.
    axis = np.sqrt(np.sum((ratios / np.abs(ratios)) ** 2))
    aligned = _nearer_sign(ratios, axis) * ratios
    anchor = np.median(aligned.real) + 1j * np.median(aligned.imag)
    if stored is not None:
        anchor = anchor * _nearer_sign(anchor, stored)
    return complex(anchor)


def restore_signs(ratios, anchor):
    """Returns the ratios with their right signs, which ones were flipped, and how sure each decision is (0..1)."""
    ratios = np.asarray(ratios, complex)
    signs = _nearer_sign(ratios, anchor)
    certainty = np.abs(np.real(ratios * np.conj(anchor))) / (np.abs(ratios) * np.abs(anchor))
    return signs * ratios, signs < 0, certainty


def ring_antenna(ratios, anchor):
    """What the ring antenna adds: its signal over that of the reference antenna, up to the constants of the wiring."""
    return np.asarray(ratios, complex) - anchor


def _nearer_sign(ratios, target):
    return np.where(np.real(ratios * np.conj(target)) >= 0, 1.0, -1.0)


def signs_in_time(cross, power, anchor, time_s, pose, state):
    """The signs of the packets of a measurement, each decided with the ones before and after it.

    cross, power: [packet, column], the switched port times the conjugate of the reference, and the reference's power.
    anchor: [column]. time_s, pose, state: [packet] in the order of time; state 0 = all antennas off.

    While the switch stands still, a packet that points against the one before it shows a flip as it is. So each stay of
    the switch has one sign to be found. The anchor speaks for one of the two, more or less clearly; and a flip between
    two stays is as rare as the flips inside them."""
    time_s, new = np.asarray(time_s, float), np.ones(len(cross), bool)
    new[1:] = (pose[1:] != pose[:-1]) | (state[1:] != state[:-1])
    against = np.real(np.sum(cross[1:] * np.conj(cross[:-1]), axis=1)) < 0
    turn = np.append(1.0, np.where(against & ~new[1:], -1.0, 1.0))
    stay, first = np.cumsum(new) - 1, np.flatnonzero(new)
    last = np.append(first[1:], len(cross)) - 1
    inside = np.cumprod(turn)
    inside = inside * inside[first][stay]                   # each packet's sign over that of its stay's first packet

    gaps, turned = np.diff(time_s)[~new[1:]], against[~new[1:]]
    share = min((np.sum(turned) + 0.5) / (len(turned) + 1), 0.4999)
    per_s = -np.log(1 - 2 * share) / 2 / (np.mean(gaps) if len(gaps) else 0.04)

    along = np.real(np.sum(cross * np.conj(anchor), axis=1)) * inside       # 1 = just the anchor, after the division
    across = np.imag(np.sum(cross * np.conj(anchor), axis=1)) * inside
    whole = np.sum(power * np.abs(anchor) ** 2, axis=1)
    along, across = (np.bincount(stay, part) / np.bincount(stay, whole) for part in (along, across))
    odds = CERTAIN * np.sign(along)
    for at in np.unique(pose):
        ports = (pose[first] == at) & (state[first] != 0)
        if ports.any():
            spread = max(np.mean(along[ports] ** 2 + across[ports] ** 2) - 1, SMALLEST_SPREAD)
            odds[ports] = np.clip(4 * along[ports] / spread, -CERTAIN, CERTAIN)
    pause = np.maximum(time_s[first[1:]] - time_s[last[:-1]], 0)
    odds = _with_neighbours(odds, inside[last], np.exp(-2 * per_s * pause))
    return Signs(np.where(odds < 0, -1.0, 1.0)[stay] * inside, (1 / (1 + np.exp(-np.abs(odds))))[stay], float(per_s))


def _with_neighbours(odds, turned, kept):
    """Log odds that each stay's first sign is +1, from its own and those of all the others (forward and backward pass).
    turned: the last sign of a stay over its first. kept: how well the sign keeps from one stay to the next, 1 to 0."""
    def pass_on(value, keeps):
        return 2 * np.arctanh(min(keeps, 1 - 1e-15) * np.tanh(value / 2))

    before, after = np.zeros(len(odds)), np.zeros(len(odds))
    for i in range(1, len(odds)):
        before[i] = pass_on(turned[i - 1] * (before[i - 1] + odds[i - 1]), kept[i - 1])
    for i in range(len(odds) - 2, -1, -1):
        after[i] = turned[i] * pass_on(after[i + 1] + odds[i + 1], kept[i])
    return before + odds + after
