"""Compares the two terminals: from their signals to complex numbers, the switched terminal over the reference terminal.

The angle of such a number is the phase difference of the two terminals, its size their level ratio.
"""
import numpy as np


def against_reference(signals, reference, groups=None):
    """signals: complex [packet, terminal, stream, subcarrier], as terminals.to_terminals gives them. reference: 0 or 1.
    groups: lists of subcarriers, each of which becomes one column. Without it all subcarriers are one column.

    Returns two arrays [packet, column]: the other terminal times the conjugate of the reference, and the reference's
    power. Their quotient is the ratio of the terminals. Apart they can be added up over packets, and a subcarrier or a
    packet in which the reference is weak counts little."""
    a, b = signals[:, reference], signals[:, 1 - reference]
    cross, power = b * np.conj(a), np.abs(a) ** 2
    groups = [slice(None)] if groups is None else groups
    return (np.stack([np.mean(cross[..., group], axis=(1, 2)) for group in groups], axis=1),
            np.stack([np.mean(power[..., group], axis=(1, 2)) for group in groups], axis=1))


def phase_deg(value):
    return float(np.degrees(np.angle(value)))


def level_db(value):
    return float(20 * np.log10(np.abs(value)))
