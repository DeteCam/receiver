"""First bench test, before the switch is there: do both ports give CSI, and does their phase difference stand still?

    python3 check_two_ports.py capture.csi --source aa:bb:cc:dd:ee:ff

Prints what spec FR-1 (30 records with two rows per second) and FR-2 (the phase stands still for a minute, flips left out)
ask for, for each kind of packet, because each format and bandwidth may have its own phase. Two numbers decide on FR-2, and
both have to stay within LIMIT_DEG: the spread of all packets, and the drift of the one-second means. A slow turn of 12
degrees in a minute has a spread of only 3.5 degrees, so the spread alone would let it pass.
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from antenna_tagger import card_seconds
from csi_record import read_file
from flip_corrector import anchor_value, restore_signs
from phase_difference import against_reference, phase_deg
from source_filter import from_sources
from terminals import CLOSEST_DB, to_terminals

LIMIT_DEG = 5.0                 # spec FR-2, for the spread and for the drift
SHORTEST_S = 55.0               # FR-2 is about a recording of one minute
FEWEST_SORTED = 0.5             # of the packets, or the two ports are too much alike to judge


@dataclass(frozen=True)
class PortCheck:
    kind: str
    packets: int
    seconds: float              # length of the whole recording
    per_second: float           # over the whole recording
    sorted: float               # share of the packets whose rows could be given to the ports; the rest is left out
    level_gap_db: float         # port 0 over port 1, median
    phase_deg: float            # port 1 ahead of port 0; known up to 180 degrees only
    spread_deg: float           # standard deviation around it, flips removed
    drift_deg: float            # largest minus smallest one-second mean, flips removed
    flips_per_s: float

    @property
    def steady(self):
        return self.spread_deg <= LIMIT_DEG and self.drift_deg <= LIMIT_DEG

    @property
    def alike(self):
        return self.sorted < FEWEST_SORTED


def check(records, sources, band="2.4"):
    """One PortCheck for each kind of packet, and the share of the wanted records that have two rows."""
    times = card_seconds([r.card_time_us for r in records])
    wanted = [(r, time) for r, time, keep in zip(records, times, from_sources(records, sources)) if keep]
    kinds = defaultdict(list)
    for record, time in wanted:
        rows, streams = record.csi.shape[:2]
        if rows == 2:
            kinds[f"{record.frame_format} {record.bandwidth_mhz} MHz, {streams} stream"].append((record, time))
    two_rows = sum(map(len, kinds.values())) / len(wanted) if wanted else 0.0
    return [_check_kind(kind, *zip(*packets), np.ptp(times), band) for kind, packets in sorted(kinds.items())], two_rows


def _check_kind(kind, records, times, seconds, band):
    signals, level, known, _ = to_terminals([r.csi for r in records], [r.gain for r in records], band)
    if not known.any():
        return PortCheck(kind, len(records), float(seconds), len(records) / seconds, 0.0, 0.0, *[float("nan")] * 4)
    times, (cross, _) = np.asarray(times)[known], against_reference(signals[known], 0)
    turn = cross[:, 0] / np.abs(cross[:, 0])
    middle = anchor_value(turn)
    restored, flipped, _ = restore_signs(turn, middle)
    deviation = np.angle(restored / middle)
    return PortCheck(
        kind=kind,
        packets=len(records),
        seconds=float(seconds),
        per_second=len(records) / seconds,
        sorted=float(np.mean(known)),
        level_gap_db=float(np.median(level[known, 0] - level[known, 1])),
        phase_deg=phase_deg(middle),
        spread_deg=float(np.degrees(np.sqrt(np.mean(deviation ** 2)))),
        drift_deg=_drift_deg(deviation, times),
        flips_per_s=float(np.count_nonzero(flipped[1:] != flipped[:-1]) / seconds),
    )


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
    parser.add_argument("--band", choices=("2.4", "5"), default="2.4", help="in GHz (default: 2.4)")
    options = parser.parse_args()
    records, skipped = read_file(options.capture)
    checks, two_rows = check(records, options.source, options.band)
    print(f"{len(records)} records, {skipped} damaged bytes, {two_rows:.0%} of the wanted ones have two rows")
    for c in checks:
        print(f"{c.kind}: {c.packets} packets, {c.per_second:.1f} per second, recording of {c.seconds:.0f} s")
        if c.alike:
            print(f"  the two ports are less than {CLOSEST_DB} dB apart, so their rows cannot be told apart")
            continue
        verdict = "too short to judge" if c.seconds < SHORTEST_S else "steady" if c.steady else "NOT STEADY"
        print(f"  port 0 is {c.level_gap_db:.1f} dB stronger than port 1, {c.flips_per_s:.2f} flips per second")
        print(f"  phase {c.phase_deg:.1f} deg, spread {c.spread_deg:.1f} deg, drift {c.drift_deg:.1f} deg: {verdict}")
    print(f"steady = spread and drift are {LIMIT_DEG:.0f} deg or less in a recording of a minute (spec FR-2)")


if __name__ == "__main__":
    main()
