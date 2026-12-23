"""One spot measured with the AX210 as our recordings show it (첫_관문_시험_결과.md, section 3).   [simulation]

synthesize_csi.synth_risk gives the packets of each pose as they arrive at the two terminals.  Here they pass the card
(csi_capture/tools/card_model.py: the stronger terminal first, two rows of the same size, gain steps that turn the
phase, a sign that flips now and then), and then the receiver's own program (csi_capture/tools/antenna_values.py).  So
the rules that this simulation tests are the rules that the receiver uses.
signal_model.synth_looks calls it for the conditions "design_card" and "real2_card".  Not a program.
"""
import os
import sys

import numpy as np

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "csi_capture", "tools"))
import card_model  # noqa: E402
from antenna_values import TooFewPackets, antenna_values  # noqa: E402
from flip_corrector import restore_signs  # noqa: E402

PACKETS_PER_S = 26.0            # what the slowest camera of the paper on camera traffic sends
SETTLE_S = 0.012                # before and after a change of the switch, no packet counts
MOVE_S = 2.5                    # from one pose of the head to the next
OFF_PACKETS = 3                 # with all antennas off
OFF_AT = {"start": (0,), "ends": (0, 16), "three": (0, 8, 16)}     # all antennas off after so many ports of a pose
LEVEL_PAD_DB = 6.0              # the attenuator in front of the switched terminal
UNIT_DBM = 11.0                 # a path gain of 0 dB: a camera that sends 15 dBm, less 4 dB in the reference's divider
CARD = dict(flips_per_s=0.55,   # the most that we saw at 2.4 GHz
            jitter_db=0.6,      # how much the level of the camera changes from packet to packet, 1 sigma
            table_deg=1.0, table_db=0.1,        # how far each gain step is off the table that the program has, 1 sigma
            off="ends", rule="new")


def receive(poses, band, card, stored_anchor, pad_db, rng, unit_rng):
    """poses: one dict of synth_risk for each pose of the head, with the packets at the terminals and without flips:
    ref, sw [reading, antenna, column], keep [reading, antenna], off_ref, off_sw [packet, column].
    stored_anchor: as calibrated, for the levels that the switched terminal has in `poses`.
    pad_db: how much weaker than there the switched terminal is at the card.
    rng: of this spot, unit_rng: of the receiver.

    Returns value [pose, antenna, column] (the switched terminal over the reference, without the anchor), strength
    [pose, column], and stats: one dict for each pose, as _shares makes it."""
    pad = 10 ** (-pad_db / 20)
    ref, sw, pose, state = [], [], [], []
    for at, p in enumerate(poses):
        n_off = len(p["off_ref"]) // OFF_PACKETS
        ports = p["ref"].shape[1]
        off = {after: slice(OFF_PACKETS * i, OFF_PACKETS * (i + 1))
               for i, after in enumerate(OFF_AT[card["off"]][:n_off])}
        for port in range(ports + 1):
            if port:
                on = p["keep"][:, port - 1]
                ref.append(p["ref"][on, port - 1])
                sw.append(p["sw"][on, port - 1])
                state.append(np.full(np.count_nonzero(on), port))
            if port in off:
                ref.append(p["off_ref"][off[port]])
                sw.append(p["off_sw"][off[port]])
                state.append(np.zeros(OFF_PACKETS, int))
        pose.append(np.full(sum(map(len, state)) - sum(map(len, pose)), at))
    pose, state = np.concatenate(pose), np.concatenate(state)
    changed = np.append(False, (np.diff(state) != 0) | (np.diff(pose) != 0))
    time_s = np.cumsum(np.where(changed, 2 * SETTLE_S, 0) + np.append(0, np.diff(pose)) * MOVE_S + 1 / PACKETS_PER_S)
    signals = np.stack([np.concatenate(ref), pad * np.concatenate(sw)], axis=1)
    signals = signals * 10 ** (rng.normal(0, card["jitter_db"], len(signals)) / 20)[:, None, None]
    flips = card_model.flips(time_s, rng, card["flips_per_s"])
    signals[:, 1] *= flips[:, None]
    csi, gain, rssi = card_model.write(signals[:, :, None], band, UNIT_DBM, unit_rng, card["table_deg"],
                                       card["table_db"])
    second_first = np.mean(np.abs(signals[:, 1]) ** 2, axis=1) > np.mean(np.abs(signals[:, 0]) ** 2, axis=1)
    each = [(pose == at, state, rssi[:, 0]) for at in range(len(poses))]
    if card["rule"] == "old":
        return None, None, _old_rule(csi[:, :, 0], stored_anchor * pad, each, second_first, flips)
    try:
        found = antenna_values(csi, gain, band, time_s, pose, state, stored_anchor * pad, poses=len(poses))
    except TooFewPackets:
        columns = csi.shape[-1]
        nothing = np.zeros(len(state), bool)
        return (np.zeros((len(poses), ports, columns), complex), np.zeros((len(poses), columns)),
                [_shares(*of, nothing, nothing, nothing) for of in each])
    stats = [_shares(*of, found.known, found.crossed != second_first, found.sign * flips) for of in each]
    return found.value / pad, found.strength, stats


def _shares(here, state, rssi, known, row_wrong, sign_right):
    """What became of the packets with an antenna on in one pose.
    sign, row_wrong: the right signs and the wrong rows among those that were used.  unknown: those that were not used.
    group: of the antennas, those whose packets mostly have the right sign.  missing: antennas without a used packet.
    level: of the reference antenna at the card, in dBm."""
    here = here & (state > 0)
    used = here & known
    ports = np.unique(state[used])
    groups = [np.mean(sign_right[used & (state == port)] > 0) > 0.5 for port in ports]
    return dict(sign=float(np.mean(sign_right[used] > 0)) if used.any() else 0.0,
                row_wrong=float(np.mean(row_wrong[used])) if used.any() else 0.0,
                unknown=float(np.mean(~known[here])), group=float(np.mean(groups)) if groups else 0.0,
                missing=len(np.unique(state[here])) - len(ports), level=float(np.median(rssi[here])))


def _old_rule(rows, anchor, each, second_first, flips):
    """The receiver's rule before our first recordings: the larger row is the reference, and each packet gets the sign
    nearer to the anchor.  Only its shares, not its values."""
    larger = np.argmax(np.mean(np.abs(rows) ** 2, axis=2), axis=1)          # the row taken as the reference
    packets = np.arange(len(rows))
    a, b = rows[packets, larger], rows[packets, 1 - larger]
    _, flipped, _ = restore_signs(np.sum(b * np.conj(a) * np.conj(anchor), axis=1), 1.0)
    row_wrong = larger != second_first                                      # second_first: the reference is in row 1
    sign_right = np.where(flipped, -1, 1) * flips
    return [_shares(*of, np.ones(len(rows), bool), row_wrong, sign_right) for of in each]
