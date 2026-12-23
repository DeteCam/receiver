"""Puts the two rows of a CSI record back to the two terminals of the card, with their true sizes and phases.

The AX210 does three things that no paper tells in full. Our recordings show them (첫_관문_시험_결과.md, section 3):

- The row of the stronger terminal comes first. The RSSI and the gains in the header stay in the order of the terminals.
- Both rows are scaled to about the same size. So the sizes do not tell which terminal was the stronger one, the gains
  do. Only when both terminals are about equally strong they do not; then the spectrum of the reference antenna helps.
- Every analogue gain step turns the phase by an angle of its own, by up to 20 degrees at 2.4 GHz.
"""
import numpy as np

CLOSEST_DB = 0.5                # the gains do not tell apart terminals nearer to each other than this. Starting value,
CLEARLY = 2.0                   # nor the spectra two rows of which none is this much more alike. Starting value.
QUARTER_DB = 0.25               # unit of the gains in the header
WRITTEN_DB = 61.8               # a row of x dB that got a gain of y dB came in with x - y - this many dBm (by the RSSI)

# Analogue gain in dB, and by how many degrees it turns the phase of terminal 0 and of terminal 1 in the value that the
# card writes. Measured with measure_gain_steps.py; each band counts from the step with 0. Not seen yet, and therefore
# only copied from the other terminal: 21 and 45 dB of terminal 0, 31 dB of terminal 1, 40 dB of terminal 0 at 5 GHz.
# At 2.4 GHz no recording holds both 21 and 27 dB: that the two groups join without a step is a guess.
STEP_PHASE_DEG = {
    "2.4": ((15.0, 0.6, 0.6), (21.0, 0.0, 0.0),
            (27.0, 19.9, 19.0), (33.75, 0.0, 0.0), (39.25, 2.8, 2.3), (44.75, 13.1, 13.1)),
    "5": ((31.0, -1.1, -1.1), (34.0, 0.0, 0.0), (37.0, -3.0, 1.4), (40.0, 2.7, 2.7)),
}


def to_terminals(csi, gain, band, pose=None, state=None):
    """The packets in the order of the terminals.

    csi: complex [packet, row, stream, subcarrier]. gain: [packet, terminal, (analogue, digital)] in quarters of a dB.
    band: "2.4" or "5". pose, state: [packet], for a measurement with the switch (state 0 = all antennas off). With them
    also most packets with two equally strong terminals can be sorted. Returns

    csi: [packet, terminal, stream, subcarrier], as it was at the terminals but for one constant;
    level: [packet, terminal] in dBm; as a level only as good as the RSSI, but the differences to some tenths of a dB;
    known: [packet]. False where nothing tells which row is which, or the gains are no gains. Leave these out;
    crossed: [packet]. True where the first row was given to terminal 1.
    """
    csi, gain = np.asarray(csi), np.asarray(gain, float)
    size = row_sizes_db(csi)
    level, known, crossed = levels_dbm(size, gain)
    if pose is not None and np.any(known & (state == 0)):
        reference = reference_terminal(level[known], state[known])
        known, crossed = sort_by_spectrum(csi, known, crossed, are_gains(gain), reference, pose, state)
        level = _in_order(size - WRITTEN_DB, crossed) - np.sum(gain, axis=2) * QUARTER_DB
    turned = np.stack([step_phase(gain[:, terminal, 0], terminal, band) for terminal in (0, 1)], axis=1)
    undo = 10 ** (-np.sum(gain, axis=2) * QUARTER_DB / 20) * np.exp(-1j * turned)
    return _in_order(csi, crossed) * undo[:, :, None, None], level, known, crossed


def _in_order(rows, crossed):
    """rows [packet, row, ...] as [packet, terminal, ...]."""
    return np.where(crossed.reshape(-1, *(1,) * (rows.ndim - 1)), rows[:, ::-1], rows)


def row_sizes_db(csi):
    """csi: complex [..., row, stream, subcarrier]."""
    return 10 * np.log10(np.mean(np.abs(csi) ** 2, axis=(-2, -1)) + 1e-30)


def levels_dbm(size_db, gain):
    """Only the levels of to_terminals, from the sizes of the rows [packet, row]. Returns level, known, and crossed:
    that the first row belongs to terminal 1."""
    size, gain = np.asarray(size_db) - WRITTEN_DB, np.asarray(gain, float)
    total = np.sum(gain, axis=2) * QUARTER_DB
    straight = size - total                         # the levels if the first row belongs to terminal 0,
    crossed = size[:, ::-1] - total                 # and if it belongs to terminal 1. The first must be the stronger.
    fits_straight = straight[:, 0] - straight[:, 1] > CLOSEST_DB
    fits_crossed = crossed[:, 1] - crossed[:, 0] > CLOSEST_DB
    return (np.where(fits_crossed[:, None], crossed, straight),
            (fits_straight != fits_crossed) & are_gains(gain), fits_crossed)


def sort_by_spectrum(csi, known, crossed, usable, reference, pose, state):
    """Sorts the packets of a measurement that the gains left open. While the head stands still, the reference antenna
    hears each subcarrier always alike, and the packets with all antennas off show how. The row that looks like that is
    the row of the reference. Returns known and crossed as levels_dbm has them."""
    known, crossed = known.copy(), crossed.copy()
    size = np.abs(csi).reshape(len(csi), 2, -1)
    size = size / (np.linalg.norm(size, axis=2, keepdims=True) + 1e-30)
    for at in np.unique(pose):
        shown = np.flatnonzero(known & (pose == at) & (state == 0))
        left = np.flatnonzero(~known & usable & (pose == at))
        if len(shown) and len(left):
            spectrum = np.sum(size[shown, np.where(crossed[shown], 1 - reference, reference)], axis=0)
            unlike = 1 - (size[left] @ spectrum / np.linalg.norm(spectrum)) ** 2                    # [packet, row]
            crossed[left] = np.argmin(unlike, axis=1) != reference
            known[left] = np.max(unlike, axis=1) > CLEARLY * np.min(unlike, axis=1)
    return known, crossed


def are_gains(gain):
    """Now and then the card puts the same mark, 0 or -18 dB, in the place of both digital gains."""
    digital = gain[:, :, 1]
    return ~(np.all(digital == 0, axis=1) | np.all(digital == -72, axis=1))


def step_phase(analogue, terminal, band):
    """In radians, for analogue gains in quarters of a dB."""
    steps = np.array(STEP_PHASE_DEG[band])
    nearest = np.argmin(np.abs(np.asarray(analogue, float)[..., None] * QUARTER_DB - steps[:, 0]), axis=-1)
    return np.radians(steps[nearest, 1 + terminal])


def reference_terminal(level, state):
    """The terminal with the reference antenna: the stronger one with all antennas off, because the anchor is a copy of
    the reference that the splitters and the attenuator make some 9 dB weaker. Works whichever way the two cables were
    plugged in. level: [packet, terminal] in dB, state: [packet], 0 = all antennas off."""
    off = level[state == 0]
    return int(np.median(off[:, 1] - off[:, 0]) > 0)
