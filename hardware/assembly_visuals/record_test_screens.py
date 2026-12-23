"""Runs the bench program of the first test with a made-up card, and keeps what it writes for the film of that test.

  python3 hardware/assembly_visuals/record_test_screens.py      -> first_test_screens.json

For every case: the lines with the second at which each one comes, and the phase difference of the packets around its middle.
The numbers are examples, not measurements.  Needs numpy only.
"""
import builtins
import functools
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DAEMON = HERE.parents[1] / "daemon"
sys.path[:0] = [str(DAEMON), str(DAEMON / "tests")]
import fake_card  # noqa: E402
import record_two_ports as program  # noqa: E402
from check_two_ports import check  # noqa: E402
from detecam.capture import Capture, Channel  # noqa: E402
from flip_corrector import anchor_value, restore_signs  # noqa: E402
from phase_difference import port_ratio  # noqa: E402

OUT = HERE / "first_test_screens.json"
MOST_POINTS = 700
# name: (packets per second, what the second port gives relative to the first, noise, levels of the ports in -dBm, note)
CASES = {"router": (92.0, 0.78, 0.28, (47, 49), "router"),
         "one": (90.0, 0.012, 0.02, (47, 83), "antenna on port 1 only"),
         "camera1": (48.0, 0.80, 0.24, (41, 43), "camera 1 m"),
         "camera3": (45.0, 0.72, 0.32, (51, 54), "camera 3 m"),
         "camera6": (41.0, 0.70, 0.42, (57, 60), "camera 6 m"),
         "moving": (90.0, 0.78, 0.28, (47, 49), "somebody walks")}


def walk(second):
    """The turn of the phase difference (rad) while somebody walks through the room."""
    return np.radians(16.0 * np.sin(2 * np.pi * second / 23.0) + 9.0 * np.sin(2 * np.pi * second / 7.3 + 1.0))


def run(name, table):
    rate, second_port, noise, levels, note = CASES[name]
    clock = fake_card.VirtualClock()
    start = clock()
    fake = fake_card.FakeCard(clock, fake_card.TrueStates(clock), rate=rate)
    fake.receiver.noise, fake.receiver.anchor = noise, second_port * np.exp(0.7j)
    clock.after_each_wait.append(fake.advance)
    if name == "moving":
        steady = fake.receiver.anchor
        clock.after_each_wait.append(lambda: setattr(fake.receiver, "anchor", steady * np.exp(1j * walk(clock() - start))))
    lines, points = [], []

    def note_down(records, sources):
        ratios = np.array([port_ratio(record.csi, 0).value for record in records])
        middle = anchor_value(ratios)
        turned = np.degrees(np.angle(restore_signs(ratios, middle)[0] / middle))
        points.extend(zip(np.linspace(0.0, 60.0, len(turned)).round(2).tolist(), turned.round(2).tolist()))
        return check(records, sources)

    usual = builtins.print, program.check, fake_card.record_bytes
    builtins.print = lambda *words, **_: lines.append((round(clock() - start, 1), " ".join(map(str, words))))
    program.check = note_down
    fake_card.record_bytes = functools.partial(usual[2], rssi=levels)
    try:
        program.run_test(Capture(fake.folder, fake.launch, fake.debugfs, fake.cards), fake_card.CAMERA, Channel("2.4", 6),
                         note=note, table=table, clock=clock, sleep=clock.sleep)
    finally:
        builtins.print, program.check, fake_card.record_bytes = usual
        fake.close()
    return {"lines": lines, "points": points[::max(1, len(points) // MOST_POINTS)]}


def main():
    with tempfile.TemporaryDirectory() as folder:
        table = Path(folder) / program.TABLE
        screens = {name: run(name, table) for name in CASES}
    text = json.dumps(screens).replace(folder + os.sep, "/var/lib/detecam/")
    OUT.write_text(text + "\n", encoding="utf-8")
    for name, screen in screens.items():
        print(name, *(line for _, line in screen["lines"]), sep="\n  ")
    print(f"wrote {OUT.name}: {len(text) / 1000:.0f} kB")


if __name__ == "__main__":
    main()
