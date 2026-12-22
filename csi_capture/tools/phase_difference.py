"""Turns the two rows of one CSI record into one complex number: switched port over reference port.

Its angle is the phase difference of the two ports, its size their level ratio. Which row belongs to which port is not
documented. Papers found that the card gives the stronger one first. Our wiring makes the reference antenna the stronger
one (6 dB attenuator in front of the switched port), so by default the stronger row is the reference (spec FR-5). If the
bench shows that the rows keep the order of the ports, name the row instead: check_two_ports.py tells the two cases apart.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PortRatio:
    value: complex              # switched / reference; its sign may still be flipped by the card (see flip_corrector.py)
    reference_row: int
    row_gap_db: float           # how much stronger the reference row is; near 0 dB the choice by level is a guess


def port_ratio(csi, reference_row=None):
    """csi: complex [row, stream, subcarrier] with two rows. reference_row: 0, 1, or None for the stronger one."""
    if csi.shape[0] != 2:
        raise ValueError(f"two rows are needed, this record has {csi.shape[0]}")
    power = np.sum(np.abs(csi) ** 2, axis=(1, 2), dtype=float)
    if not np.all(power > 0):
        raise ValueError("a row is empty")
    reference = int(np.argmax(power)) if reference_row is None else reference_row
    # Mean over the subcarriers, weighted by the power of the reference: subcarriers in a fade count little.
    cross = np.sum(csi[1 - reference] * np.conj(csi[reference]), dtype=complex)
    return PortRatio(
        value=complex(cross / power[reference]),
        reference_row=reference,
        row_gap_db=float(10 * np.log10(power[reference] / power[1 - reference])),
    )


def phase_deg(value):
    return float(np.degrees(np.angle(value)))


def level_db(value):
    return float(20 * np.log10(np.abs(value)))
