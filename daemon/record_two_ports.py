"""First bench test: do both ports of the AX210 give CSI, and does their phase difference stand still for a minute?

    sudo python3 record_two_ports.py 02:00:00:00:00:01 --channel 6

Listens to one sender, the router or one's own camera, and judges what spec FR-1 and FR-2 ask for: 30 packets per second
with both ports, and a phase difference that stays within 5 degrees. It needs no phone, no head, and no switch. The
sender, the two antennas, and the people in the room must not move meanwhile.

Each run adds one line to a table, without the address. How to do the whole test: csi_capture/첫_관문_시험.md
"""
import argparse
import csv
import os
import shutil
import subprocess
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np

from detecam.capture import AX210, WIDTHS, Capture, CaptureError, Channel
from detecam.monitor import REGION
from run_receiver import DATA

from check_phase_direction import judge             # detecam/neighbours.py has found the folder of these
from check_two_ports import LIMIT_DEG, SHORTEST_S, check

SERVICE = "detecam-receiver.service"
PCI = Path("/sys/bus/pci/devices")
TABLE = "bench/two_ports.csv"
FEWEST_PER_S = 30.0             # spec FR-1
START_S = 15.0                  # VesperCSI has to listen by then
STEP_S = 0.2
SHOW_S = 10.0


def missing(capture, pci=PCI):
    """What has to be done before the test can run, or None."""
    if os.geteuid() != 0:
        return "Put sudo in front of the command."
    if not any(file.read_text().strip() == AX210 for file in Path(pci).glob("*/device")):
        return ("The computer does not see the AX210. Turn the power off. Then look whether the card sits flat in the "
                "adapter, and the adapter in the M.2 socket.")
    if not capture.card_ready:
        return "The driver that gives CSI is not running. Run csi_capture/install_csi.sh, then restart."
    if shutil.which("vespercsi") is None:
        return "VesperCSI is not installed. Run csi_capture/install_csi.sh."
    return None


def free_card():
    """The receiver's program and this one cannot use the card at the same time."""
    if subprocess.run(["systemctl", "is-active", "--quiet", SERVICE], check=False).returncode == 0:
        subprocess.run(["systemctl", "stop", SERVICE], check=True)
        print("The receiver's program is stopped. It starts again at the next boot.")


def record(capture, address, channel, seconds, keep=None, clock=time.time, sleep=time.sleep):
    """(records, how many got lost or None). Shows every ten seconds how it goes. keep: a file for the raw records."""
    def of_the_sender():            # the card is told to listen to this one only, but it has never been seen to obey
        return [record for record in capture.records if record.source == address]

    try:
        capture.start([address], channel)
        asked = clock()
        while not capture.running:
            if clock() - asked > START_S:
                raise CaptureError("VesperCSI does not begin to listen")
            sleep(STEP_S)
        print(f"Listening on channel {channel.number}. Nothing may move for {seconds:.0f} seconds.", flush=True)
        begun, next_s = clock(), SHOW_S
        while (passed := clock() - begun) < seconds:
            sleep(STEP_S)
            capture.poll()
            if passed + STEP_S >= next_s:
                print(progress(of_the_sender(), next_s), flush=True)
                next_s += SHOW_S
    finally:
        lost = capture.stop(keep)
    records = of_the_sender()
    if len(records) < len(capture.records):
        print(f"{len(capture.records) - len(records)} packets of other senders came through and are left out")
    return records, lost


def progress(records, passed_s):
    levels = " / ".join(f"{level:.0f}" for level in levels_dbm(records)) if records else "-"
    return f"  {passed_s:3.0f} s   {len(records):6d} packets   {levels} dBm"


def levels_dbm(records):
    """The usual level of each port. The card does not say which row of the CSI belongs to which."""
    return [float(np.median([record.rssi_dbm[port] for record in records])) for port in (0, 1)]


def verdict(checks, records):
    """(word, what it means). Judges the kind of packet that came most often, and the rate of all kinds together."""
    if not records:
        return "NOTHING", ("Nothing came from this address. Look at the address and the channel, and let the sender "
                           "send something.")
    if not checks:
        return "FAIL", "Only one port gives CSI. Look at the two small plugs on the card."
    usual = max(checks, key=lambda c: c.packets)
    if usual.seconds < SHORTEST_S:
        return "TOO SHORT", f"Packets came for {usual.seconds:.0f} seconds. It takes {SHORTEST_S:.0f} to judge."
    if not steadier(usual).steady:
        return "FAIL", "The phase difference moves. Repeat it, and let nothing move in the room."
    if sum(c.per_second for c in checks) < FEWEST_PER_S:
        return "TOO FEW", "The phase difference is steady, but too few packets came. Let the sender send more."
    return "PASS", "Both ports give CSI, and their phase difference stood still."


def steadier(port_check):
    """The rows come ordered by level or by port. The order that this card keeps gives the smaller spread (FR-5)."""
    return min(port_check.row_0, port_check.stronger, key=lambda steadiness: steadiness.spread_deg)


def describe(checks, records, lost):
    """The lines for the screen."""
    for c in sorted(checks, key=lambda c: -c.packets):
        steadiness = steadier(c)
        yield f"{c.kind}: {c.packets} packets"
        yield f"  rate   {c.per_second:6.1f} per second   at least {FEWEST_PER_S:.0f}, all kinds together"
        yield f"  spread {steadiness.spread_deg:6.1f} degrees      at most {LIMIT_DEG:.0f}"
        yield f"  drift  {steadiness.drift_deg:6.1f} degrees      at most {LIMIT_DEG:.0f}"
        yield (f"  rows   {c.row_gap_db:6.1f} dB apart     the second one is stronger in {c.row_1_stronger:.0%}, "
               f"flipped in {steadiness.flipped:.0%}")
    if records:
        yield "ports: {:.0f} dBm and {:.0f} dBm".format(*levels_dbm(records))
    direction, lead, rows = judge(records)
    if rows:
        yield f"40 MHz: the upper half is ahead by {lead:.0f} degrees, so the card writes the {direction}"
    yield f"lost records: {'unknown' if lost is None else lost}"


def add_to_table(file, note, channel, checks, records, lost, word):
    """One line per run. The address stays out of it."""
    line = {"time": datetime.now().isoformat(timespec="seconds"), "note": note, "channel": channel.number,
            "width": channel.width, "result": word, "packets": len(records), "lost": lost}
    if records:
        line["level_0_dbm"], line["level_1_dbm"] = levels_dbm(records)
    if checks:
        usual = max(checks, key=lambda c: c.packets)
        steadiness = steadier(usual)
        line |= {"kind": usual.kind, "per_second": round(sum(c.per_second for c in checks), 1),
                 "spread_deg": round(steadiness.spread_deg, 2), "drift_deg": round(steadiness.drift_deg, 2),
                 "phase_deg": round(steadiness.phase_deg, 1), "row_gap_db": round(usual.row_gap_db, 1),
                 "row_1_stronger": round(usual.row_1_stronger, 3), "flipped": round(steadiness.flipped, 3)}
    columns = ["time", "note", "channel", "width", "result", "packets", "per_second", "spread_deg", "drift_deg",
               "phase_deg", "level_0_dbm", "level_1_dbm", "row_gap_db", "row_1_stronger", "flipped", "lost", "kind"]
    file.parent.mkdir(parents=True, exist_ok=True)
    new = not file.exists()
    with open(file, "a", newline="", encoding="utf-8") as table:
        writer = csv.DictWriter(table, columns)
        if new:
            writer.writeheader()
        writer.writerow(line)


def frames(records):
    """What came, by format and width: this tells why nothing could be judged."""
    kinds = Counter(f"{r.frame_format} {r.bandwidth_mhz} MHz, {r.csi.shape[0]} rows" for r in records)
    return ", ".join(f"{count} {kind}" for kind, count in kinds.most_common())


def run_test(capture, address, channel, seconds=60.0, note="", keep=None, table=None, **times):
    """Records, judges, shows, and writes it down. Returns the word of the verdict."""
    records, lost = record(capture, address, channel, seconds, keep, **times)
    checks = check(records, [address])[0] if records else []
    word, meaning = verdict(checks, records)
    for text in describe(checks, records, lost):
        print(text)
    if records and not checks:
        print(f"came: {frames(records)}")
    print(f"{word}: {meaning}")
    if table is not None:
        add_to_table(table, note, channel, checks, records, lost, word)
        print(f"Written to {table}")
    return word


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("address", help="MAC address of the sender")
    parser.add_argument("--channel", type=int, required=True, help="main channel of the sender: 1 to 13, or 36 to 165")
    parser.add_argument("--width", choices=WIDTHS, default="20", help="width of the channel in MHz (default: 20)")
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--note", default="", help="what is special about this run, for the table")
    parser.add_argument("--keep", type=Path, metavar="FILE", help="also keep the raw records. They hold the address")
    parser.add_argument("--data", type=Path, default=Path(DATA), help="folder with the table")
    args = parser.parse_args()
    capture = Capture()
    if (todo := missing(capture)) is not None:
        raise SystemExit(todo)
    free_card()
    subprocess.run(["iw", "reg", "set", REGION], check=True)
    channel = Channel("2.4" if args.channel <= 14 else "5", args.channel, args.width)
    try:
        run_test(capture, args.address.lower(), channel, args.seconds, args.note, args.keep, args.data / TABLE)
    except CaptureError as error:
        raise SystemExit(f"{error}") from None
    except KeyboardInterrupt:
        raise SystemExit("Stopped. Nothing is written down.") from None


if __name__ == "__main__":
    main()
