"""Undoes the 180 degree flips between the two ports with the anchor.

The anchor is a copy of the reference signal that two power splitters feed into the switched port. The switched port is
therefore anchor + ring antenna, and with all antennas off only the anchor is left. The card flips the sign of the ratio
from packet to packet. The anchor is stronger than the ring antenna, so of the two signs the one nearer to the anchor is
the right one (spec FR-4).
"""
import numpy as np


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
