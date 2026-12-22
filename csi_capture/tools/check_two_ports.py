"""First bench test, before the switch is there: do both ports give CSI, and does their phase difference stand still?

    python3 check_two_ports.py capture.csi --source aa:bb:cc:dd:ee:ff

Prints what spec FR-1 (30 records with two rows per second) and FR-2 (5 degrees within a minute, flips left out) ask for,
for each kind of packet, because each format and bandwidth may have its own phase. The phase is worked out by both rules
for the reference row. The rule with the smaller spread is the one that this card follows (spec FR-5).
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from antenna_tagger import card_seconds
from csi_record import read_file
from flip_corrector import anchor_value, restore_signs
from phase_difference import phase_deg, port_ratio
from source_filter import from_sources


@dataclass(frozen=True)
class Steadiness:
    phase_deg: float            # known up to 180 degrees only
    spread_deg: float           # standard deviation around it, flips removed
    flipped: float              # share of the packets with the rarer sign


@dataclass(frozen=True)
class PortCheck:
    kind: str
    packets: int
    per_second: float           # over the whole recording
    row_0: Steadiness           # reference = always the first row
    stronger: Steadiness        # reference = the stronger row of each packet
    row_1_stronger: float       # share of the packets
    row_gap_db: float           # median distance between the rows


def check(records, sources):
    """One PortCheck for each kind of packet, and the share of the wanted records that have two rows."""
    seconds = np.ptp(card_seconds([r.card_time_us for r in records]))
    wanted = [r for r, keep in zip(records, from_sources(records, sources)) if keep]
    kinds = defaultdict(list)
    for record in wanted:
        if record.csi.shape[0] == 2:
            kinds[f"{record.frame_format} {record.bandwidth_mhz} MHz, {record.csi.shape[1]} stream"].append(record.csi)
    two_rows = sum(map(len, kinds.values())) / len(wanted) if wanted else 0.0
    return [_check_kind(kind, csi, seconds) for kind, csi in sorted(kinds.items())], two_rows


def _check_kind(kind, csi, seconds):
    by_level = [port_ratio(c) for c in csi]
    return PortCheck(
        kind=kind,
        packets=len(csi),
        per_second=len(csi) / seconds,
        row_0=_steadiness([port_ratio(c, reference_row=0) for c in csi]),
        stronger=_steadiness(by_level),
        row_1_stronger=float(np.mean([ratio.reference_row for ratio in by_level])),
        row_gap_db=float(np.median([ratio.row_gap_db for ratio in by_level])),
    )


def _steadiness(ratios):
    values = np.array([ratio.value for ratio in ratios])
    middle = anchor_value(values)
    restored, flipped, _ = restore_signs(values, middle)
    deviation = np.degrees(np.angle(restored / middle))
    return Steadiness(phase_deg(middle), float(np.sqrt(np.mean(deviation ** 2))),
                      float(min(flipped.mean(), 1 - flipped.mean())))


def main():
    parser = argparse.ArgumentParser(description="Rate and phase stability of the two ports")
    parser.add_argument("capture", help="file written by VesperCSI (-o)")
    parser.add_argument("--source", action="append", required=True, help="MAC address to keep; may be given several times")
    options = parser.parse_args()
    records, skipped = read_file(options.capture)
    checks, two_rows = check(records, options.source)
    print(f"{len(records)} records, {skipped} damaged bytes, {two_rows:.0%} of the wanted ones have two rows")
    for c in checks:
        print(f"{c.kind}: {c.packets} packets, {c.per_second:.1f} per second")
        print(f"  rows {c.row_gap_db:.1f} dB apart, the second one stronger in {c.row_1_stronger:.0%}")
        for rule, s in (("first row   ", c.row_0), ("stronger row", c.stronger)):
            print(f"  reference = {rule}: phase {s.phase_deg:6.1f} deg, spread {s.spread_deg:4.1f} deg, {s.flipped:.0%} flipped")


if __name__ == "__main__":
    main()
