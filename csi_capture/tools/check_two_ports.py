"""First bench test, before the switch is there: do both ports give CSI, and does their phase difference stand still?

    python3 check_two_ports.py capture.csi --source aa:bb:cc:dd:ee:ff

Prints what spec FR-1 (30 records with two rows per second) and FR-2 (the phase stands still for a minute, flips left out)
ask for, for each kind of packet, because each format and bandwidth may have its own phase. Two numbers decide on FR-2, and
both have to stay within LIMIT_DEG: the spread of all packets, and the drift of the one-second means. A slow turn of 12
degrees in a minute has a spread of only 3.5 degrees, so the spread alone would let it pass. The phase is worked out by both
rules for the reference row. The rule with the smaller spread is the one that this card follows (spec FR-5).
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

LIMIT_DEG = 5.0                 # spec FR-2, for the spread and for the drift
SHORTEST_S = 55.0               # FR-2 is about a recording of one minute


@dataclass(frozen=True)
class Steadiness:
    phase_deg: float            # known up to 180 degrees only
    spread_deg: float           # standard deviation around it, flips removed
    drift_deg: float            # largest minus smallest one-second mean, flips removed
    flipped: float              # share of the packets with the rarer sign

    @property
    def steady(self):
        return self.spread_deg <= LIMIT_DEG and self.drift_deg <= LIMIT_DEG


@dataclass(frozen=True)
class PortCheck:
    kind: str
    packets: int
    seconds: float              # length of the whole recording
    per_second: float           # over the whole recording
    row_0: Steadiness           # reference = always the first row
    stronger: Steadiness        # reference = the stronger row of each packet
    row_1_stronger: float       # share of the packets
    row_gap_db: float           # median distance between the rows


def check(records, sources):
    """One PortCheck for each kind of packet, and the share of the wanted records that have two rows."""
    times = card_seconds([r.card_time_us for r in records])
    wanted = [(r, time) for r, time, keep in zip(records, times, from_sources(records, sources)) if keep]
    kinds = defaultdict(list)
    for record, time in wanted:
        if record.csi.shape[0] == 2:
            kinds[f"{record.frame_format} {record.bandwidth_mhz} MHz, {record.csi.shape[1]} stream"].append((record.csi, time))
    two_rows = sum(map(len, kinds.values())) / len(wanted) if wanted else 0.0
    return [_check_kind(kind, *zip(*packets), np.ptp(times)) for kind, packets in sorted(kinds.items())], two_rows


def _check_kind(kind, csi, times, seconds):
    by_level = [port_ratio(c) for c in csi]
    return PortCheck(
        kind=kind,
        packets=len(csi),
        seconds=float(seconds),
        per_second=len(csi) / seconds,
        row_0=_steadiness([port_ratio(c, reference_row=0) for c in csi], times),
        stronger=_steadiness(by_level, times),
        row_1_stronger=float(np.mean([ratio.reference_row for ratio in by_level])),
        row_gap_db=float(np.median([ratio.row_gap_db for ratio in by_level])),
    )


def _steadiness(ratios, times):
    values = np.array([ratio.value for ratio in ratios])
    middle = anchor_value(values)
    restored, flipped, _ = restore_signs(values, middle)
    deviation = np.angle(restored / middle)
    return Steadiness(phase_deg(middle), float(np.degrees(np.sqrt(np.mean(deviation ** 2)))),
                      _drift_deg(deviation, np.asarray(times)), float(min(flipped.mean(), 1 - flipped.mean())))


def _drift_deg(deviation, times):
    """How far apart the circular means of the single seconds lie. deviation: from the middle, within 90 degrees (rad)."""
    second = np.floor(times - times.min()).astype(int)
    packets = np.bincount(second)
    means = np.angle(np.bincount(second, np.cos(deviation)) + 1j * np.bincount(second, np.sin(deviation)))
    enough = packets >= np.median(packets[packets > 0]) / 2         # the mean of a few packets is mostly noise
    return float(np.degrees(np.ptp(means[enough])))


def main():
    parser = argparse.ArgumentParser(description="Rate and phase stability of the two ports")
    parser.add_argument("capture", help="file written by VesperCSI (-o)")
    parser.add_argument("--source", action="append", required=True, help="MAC address to keep; may be given several times")
    options = parser.parse_args()
    records, skipped = read_file(options.capture)
    checks, two_rows = check(records, options.source)
    print(f"{len(records)} records, {skipped} damaged bytes, {two_rows:.0%} of the wanted ones have two rows")
    for c in checks:
        print(f"{c.kind}: {c.packets} packets, {c.per_second:.1f} per second, recording of {c.seconds:.0f} s")
        print(f"  rows {c.row_gap_db:.1f} dB apart, the second one stronger in {c.row_1_stronger:.0%}")
        for rule, s in (("first row   ", c.row_0), ("stronger row", c.stronger)):
            verdict = "too short to judge" if c.seconds < SHORTEST_S else "steady" if s.steady else "NOT STEADY"
            print(f"  reference = {rule}: phase {s.phase_deg:6.1f} deg, spread {s.spread_deg:4.1f} deg, "
                  f"drift {s.drift_deg:4.1f} deg, {s.flipped:.0%} flipped: {verdict}")
    print(f"steady = spread and drift are {LIMIT_DEG:.0f} deg or less in a recording of a minute (spec FR-2)")


if __name__ == "__main__":
    main()
