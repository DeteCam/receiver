"""What the AX210 makes of the signals at its two terminals, as our recordings show (첫_관문_시험_결과.md, section 3).

For the tests and the simulation. The programs that work with the card never use it: they see only what comes out.
"""
import numpy as np

from terminals import QUARTER_DB, WRITTEN_DB, step_phase

# The analogue gain that the card takes while the level is above this many dBm
STEPS = {"2.4": ((-24.0, 15.0), (-30.5, 21.0), (-37.5, 27.0), (-43.0, 33.0), (-49.0, 38.5), (-np.inf, 44.75)),
         "5": ((-38.0, 31.0), (-41.0, 34.0), (-44.0, 37.0), (-np.inf, 40.0))}
TARGET_DBM = -17.5              # level plus both gains: the digital gain comes this near in steps of 1 dB
FLIPS_PER_S = 0.55              # the most that was seen at 2.4 GHz


def write(signals, band="2.4", unit_dbm=-40.0, rng=None, phase_error_deg=0.0, size_error_db=0.0):
    """signals: complex [packet, terminal, stream, subcarrier]; a mean square of 1 is a level of unit_dbm.
    phase_error_deg, size_error_db: how far each gain step is off the table that the programs know.

    Returns csi [packet, row, stream, subcarrier], gain [packet, terminal, (analogue, digital)] in quarters of a dB, and
    rssi [packet, terminal] in dBm."""
    signals = np.asarray(signals)
    packets = np.arange(len(signals))
    level = unit_dbm + 10 * np.log10(np.mean(np.abs(signals) ** 2, axis=(2, 3)) + 1e-30)
    above, steps = np.array(STEPS[band]).T
    step = np.argmax(level[:, :, None] >= above, axis=2)
    analogue = steps[step]
    digital = np.round(TARGET_DBM - level - analogue)
    turned = np.stack([step_phase(analogue[:, terminal] / QUARTER_DB, terminal, band) for terminal in (0, 1)], axis=1)
    factor = 10 ** ((analogue + digital + unit_dbm + WRITTEN_DB) / 20) * np.exp(1j * turned)
    if phase_error_deg or size_error_db:
        off = 10 ** (rng.normal(0, size_error_db, (len(steps), 2)) / 20) \
            * np.exp(1j * np.radians(rng.normal(0, phase_error_deg, (len(steps), 2))))
        factor = factor * np.stack([off[step[:, terminal], terminal] for terminal in (0, 1)], axis=1)
    first = np.argmax(level, axis=1)
    order = np.stack([first, 1 - first], axis=1)
    written = (signals * factor[:, :, None, None])[packets[:, None], order]
    return written, np.round(np.stack([analogue, digital], axis=2) / QUARTER_DB).astype(np.int16), np.round(level)


def flips(time_s, rng, per_s=FLIPS_PER_S):
    """+1 or -1 for each packet: the sign of terminal 1 against terminal 0. It turns now and then and then stays.
    per_s = inf: every packet has a sign of its own."""
    turns = rng.random(len(time_s)) < np.append(0.5, chance_of_flip(np.diff(np.asarray(time_s, float)), per_s))
    return np.where(np.cumsum(turns) % 2, -1.0, 1.0)


def chance_of_flip(gap_s, per_s):
    """That the sign turns an odd number of times in the gap between two packets."""
    return 0.5 * (1 - np.exp(-2 * per_s * np.maximum(gap_s, 1e-9)))
