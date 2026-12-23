"""Bench test: by how many degrees does each analogue gain step of the card turn the phase of each terminal?

    python3 measure_gain_steps.py recording.csi another.csi        (all of one band)

The table STEP_PHASE_DEG in terminals.py comes from here. The card chooses the steps itself, by the level at each
terminal. While nothing moves, the phase difference of the two terminals stays as it is, but for the flips by 180 degrees
and for these steps. So two packets of the same sender that come shortly after each other, between which the step of only
one terminal changes, show how far these two steps lie apart. All such pairs together give the angle of every step,
counted from the most common one.

A level near a border, where the card goes back and forth between two steps, joins them. Steps that no pair joins are
printed as groups of their own, and how far the groups lie apart stays unknown.
"""
import argparse
from collections import defaultdict

import numpy as np

from antenna_tagger import card_seconds
from csi_record import read_file
from terminals import QUARTER_DB, levels_dbm, row_sizes_db

LONGEST_GAP_S = 0.05            # between the two packets of a pair: in a longer one, other things change as well
LARGEST_DEG = 45.0              # a larger turn between two packets is no gain step
USUAL_ERROR_DEG = 1.0           # pairs that are much farther off than this count little


def changes(records):
    """[(terminal, step before, step after, turn in degrees)], and how many packets had each (terminal, step)."""
    alike, found, seen = defaultdict(list), [], defaultdict(int)
    for record, time in zip(records, card_seconds([r.card_time_us for r in records])):
        if record.csi.shape[0] == 2:
            alike[record.source, record.frame_format, record.bandwidth_mhz, record.csi.shape].append((record, time))
    for packets in alike.values():
        csi = np.array([record.csi for record, _ in packets])
        gain = np.array([record.gain for record, _ in packets])
        _, known, crossed = levels_dbm(row_sizes_db(csi), gain)
        first, second = csi[:, 0], csi[:, 1]
        turn = np.angle(np.mean(second * np.conj(first), axis=(1, 2))) * np.where(crossed, -1, 1)   # terminal 1 to 0
        moved = np.degrees(np.angle(np.exp(2j * np.diff(turn)))) / 2                # twice the angle: no flips in it
        near = known[1:] & known[:-1] & (np.diff([time for _, time in packets]) < LONGEST_GAP_S)
        step = gain[:, :, 0]
        for terminal in (0, 1):
            for value, count in zip(*np.unique(step[known, terminal], return_counts=True)):
                seen[terminal, int(value)] += int(count)
            alone = (step[1:, terminal] != step[:-1, terminal]) & (step[1:, 1 - terminal] == step[:-1, 1 - terminal])
            for i in np.flatnonzero(near & alone & (np.abs(moved) < LARGEST_DEG)):
                found.append((terminal, int(step[i, terminal]), int(step[i + 1, terminal]),
                              float(moved[i] if terminal else -moved[i])))
    return found, dict(seen)


def angles(found, seen, terminal):
    """[{step: (degrees, number of changes)}], one for each group of steps that the changes join."""
    pairs = [(before, after, turn) for at, before, after, turn in found if at == terminal]
    groups = [{step} for at, step in seen if at == terminal]
    for before, after, _ in pairs:
        joined = [group for group in groups if before in group or after in group]
        groups = [group for group in groups if group not in joined] + [set().union(*joined)]
    return [_solve(sorted(group), [p for p in pairs if p[0] in group], {s: seen[terminal, s] for s in group})
            for group in sorted(groups, key=min)]


def _solve(steps, pairs, seen):
    column = {step: i for i, step in enumerate(steps)}
    lines, turn = np.zeros((len(pairs), len(steps))), np.array([p[2] for p in pairs])
    for line, (before, after, _) in zip(lines, pairs):
        line[column[after]], line[column[before]] = 1, -1
    weight, angle = np.ones(len(pairs)), np.zeros(len(steps))
    for _ in range(20 if pairs else 0):
        angle = np.linalg.lstsq(lines * weight[:, None], turn * weight, rcond=None)[0]
        weight = 1 / np.sqrt(1 + ((turn - lines @ angle) / USUAL_ERROR_DEG) ** 2)
    usual = column[max(steps, key=seen.get)]
    return {step: (float(angle[i] - angle[usual]), int(np.count_nonzero(lines[:, i]))) for step, i in column.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("captures", nargs="+", help="files written by VesperCSI (-o), all of one band")
    options = parser.parse_args()
    found, seen = [], defaultdict(int)
    for capture in options.captures:
        more, counts = changes(read_file(capture)[0])
        found += more
        for step, count in counts.items():
            seen[step] += count
    for terminal in (0, 1):
        for number, group in enumerate(angles(found, seen, terminal), 1):
            print(f"terminal {terminal}, group {number}")
            for step, (degrees, count) in group.items():
                print(f"  {step * QUARTER_DB:6.2f} dB  {degrees:+6.1f} deg   {count} changes, "
                      f"{seen[terminal, step]} packets")


if __name__ == "__main__":
    main()
