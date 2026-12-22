"""From a recording and the switch log to one value per packet and a summary per antenna.

    python3 process_capture.py capture.csi --switches switches.csv --source aa:bb:cc:dd:ee:ff --out packets.csv

switches.csv has the columns time_s,state and one line for each SwitchChange of firmware/host/head_link.py.
"""
import argparse
import csv
from dataclasses import dataclass

import numpy as np

from antenna_tagger import GUARD_S, UNKNOWN, arrival_times, tag
from csi_record import read_file
from flip_corrector import anchor_value, restore_signs, ring_antenna
from phase_difference import level_db, phase_deg, port_ratio
from source_filter import from_sources, normalize_mac

ALL_OFF = 0


@dataclass(frozen=True)
class Measurement:
    time_s: float
    source: str
    antenna: int                # 0 = all off, 1..16
    ports: complex              # switched / reference port, sign restored
    ring: complex               # the same without the anchor: ring antenna / reference antenna
    flipped: bool
    certainty: float            # of the sign, 0..1
    reference_row: int
    row_gap_db: float


def process(records, change_times_s, states, sources, stored_anchor=None, guard_s=GUARD_S, reference_row=None):
    """Returns the measurements and the anchor value that was used. reference_row: see phase_difference.port_ratio."""
    # Every packet on the channel helps to line up the clocks, so choose the sources only afterwards.
    arrival = arrival_times([r.card_time_us for r in records], [r.host_time_s for r in records])
    antenna = tag(arrival, change_times_s, states, guard_s)
    two_rows = np.array([r.csi.shape[0] == 2 for r in records], bool)
    chosen = np.flatnonzero(from_sources(records, sources) & two_rows & (antenna != UNKNOWN))
    ratios = [port_ratio(records[i].csi, reference_row) for i in chosen]
    values = np.array([ratio.value for ratio in ratios], complex)
    anchor = anchor_value(values[antenna[chosen] == ALL_OFF], stored_anchor)
    restored, flipped, certainty = restore_signs(values, anchor)
    ring = ring_antenna(restored, anchor)
    return [Measurement(arrival[i], records[i].source, int(antenna[i]), complex(restored[k]), complex(ring[k]),
                        bool(flipped[k]), float(certainty[k]), ratios[k].reference_row, ratios[k].row_gap_db)
            for k, i in enumerate(chosen)], anchor


def read_switch_log(path):
    with open(path, newline="") as file:
        lines = list(csv.DictReader(file))
    return [float(line["time_s"]) for line in lines], [int(line["state"]) for line in lines]


def write_measurements(path, measurements, sources):
    """The file names a device by its place in `sources`, so that no MAC address gets into it."""
    device = {normalize_mac(mac): number for number, mac in enumerate(sources, 1)}
    with open(path, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time_s", "device", "antenna", "ports_deg", "ports_db", "ring_deg", "ring_db", "flipped", "certainty",
                         "reference_row", "row_gap_db"])
        for m in measurements:
            writer.writerow([f"{m.time_s:.6f}", device[m.source], m.antenna, f"{phase_deg(m.ports):.2f}", f"{level_db(m.ports):.2f}",
                             f"{phase_deg(m.ring):.2f}", f"{level_db(m.ring):.2f}", int(m.flipped), f"{m.certainty:.3f}",
                             m.reference_row, f"{m.row_gap_db:.2f}"])


def print_summary(measurements):
    print("source             antenna  packets  phase(deg)  level(dB)  flipped")
    for source, antenna in sorted({(m.source, m.antenna) for m in measurements}):
        group = [m for m in measurements if (m.source, m.antenna) == (source, antenna)]
        # With all antennas off there is no ring antenna, only the anchor.
        values = np.array([m.ports if antenna == ALL_OFF else m.ring for m in group])
        middle = np.median(values.real) + 1j * np.median(values.imag)
        print(f"{source}  {antenna or 'off':>7}  {len(group):7}  {phase_deg(middle):10.1f}  {level_db(middle):9.1f}"
              f"  {np.mean([m.flipped for m in group]):7.0%}")


def main():
    parser = argparse.ArgumentParser(description="One phase difference and level ratio per packet and antenna")
    parser.add_argument("capture", help="file written by VesperCSI (-o)")
    parser.add_argument("--switches", required=True, help="CSV with the columns time_s,state")
    parser.add_argument("--source", action="append", required=True, help="MAC address to keep; may be given several times")
    parser.add_argument("--anchor", type=complex, help="stored anchor value, such as 0.30-0.15j; without it all phases may be"
                                                       " off by 180 degrees together")
    parser.add_argument("--reference-row", type=int, choices=(0, 1), help="row of the reference antenna; without it, the"
                                                                           " stronger row of each packet")
    parser.add_argument("--guard-ms", type=float, default=GUARD_S * 1e3, help="drop packets this close to a switch change")
    parser.add_argument("--out", help="CSV with one line for each packet")
    options = parser.parse_args()

    records, skipped = read_file(options.capture)
    measurements, anchor = process(records, *read_switch_log(options.switches), options.source, options.anchor,
                                   options.guard_ms / 1e3, options.reference_row)
    print(f"{len(records)} records, {skipped} damaged bytes, {len(measurements)} usable packets")
    print(f"anchor {level_db(anchor):.1f} dB, {phase_deg(anchor):.1f} deg")
    print_summary(measurements)
    if options.out:
        write_measurements(options.out, measurements, options.source)


if __name__ == "__main__":
    main()
