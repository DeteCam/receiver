"""Runs the two programs of the test of the antenna switch with a made-up switch, and keeps what they write for the film.

  python3 hardware/assembly_visuals/record_switch_screens.py      -> switch_test_screens.json

menu: the bench menu of the head (firmware/host/bench_test.py), items 2 and 3.  asked: the questions of daemon/measure_switch.py
in their order, each with the line that follows the answer; end: what it writes when all is measured; ports: (number, loss,
isolation).  The numbers are examples, not measurements.  Needs numpy and pyserial.
"""
import builtins
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
RECEIVER = HERE.parents[1]
sys.path[:0] = [str(RECEIVER / "firmware/host"), str(RECEIVER / "daemon"), str(RECEIVER / "daemon/tests")]
import bench_test  # noqa: E402
import detecam.neighbours  # noqa: E402, F401
import test_switch  # noqa: E402

OUT = HERE / "switch_test_screens.json"
TABLE = RECEIVER / "firmware/pico_head/src/switch_table.c"


class Head:
    """The head as the menu sees it: every control pin reads what it was told."""

    def __init__(self):
        self.states = [int(value, 16) for value in re.findall(r"0x[0-9a-f]+", TABLE.read_text(encoding="utf-8"))]

    def switch(self, state):
        return SimpleNamespace(levels=self.states[state])

    def switch_levels(self, wanted):
        return SimpleNamespace(levels=wanted)


def lines_of(action):
    """What the action writes.  Its questions are answered with Enter and stand among the lines."""
    lines, usual = [], (builtins.print, bench_test.ask)
    builtins.print = lambda *words, **_: lines.append(" ".join(map(str, words)))
    bench_test.ask = lambda question: lines.append(question.rstrip()) or ""
    try:
        action(Head())
    finally:
        builtins.print, bench_test.ask = usual
    return lines


def menu():
    titles = [f"  {i}. {title}" for i, (title, _) in enumerate(bench_test.MENU, 1)]
    return {"titles": titles, "lines": lines_of(bench_test.check_lines), "states": lines_of(bench_test.step_switch)}


class Measurement(test_switch.Switch):
    def runTest(self):
        """Not a test: only borrows how the tests put the bench together."""


def measurement():
    dice, bench = np.random.default_rng(16), test_switch.Bench()
    bench.loss = {n: round(float(np.clip(dice.normal(3.8, 0.6), 2.9, 4.8)), 2) for n in range(1, 17)}
    bench.isolation = {n: round(44.0 + float(dice.normal(0.0, 1.8)), 1) for n in range(1, 17)}
    run = Measurement()
    run.setUp()
    word, ports, screen = run.run_test(bench, range(1, 17))
    run.doCleanups()
    if word != "합격":
        raise SystemExit("the made-up switch should pass:\n" + screen)
    asked, rest = [], screen.splitlines()
    for question in bench.asked:                               # one line follows every answer
        at = [line.strip() for line in rest].index(question.strip())
        asked.append([question.strip(), rest[at + 1]])
        rest = rest[at + 2:]
    end = [re.sub(r"/.*/bench/", "/var/lib/detecam/bench/", line) for line in rest]
    return {"asked": asked, "end": end, "ports": [(port.state, round(port.loss_db, 1), round(port.isolation_db)) for port in ports]}


def main():
    screens = {"menu": menu(), **measurement()}
    text = json.dumps(screens, ensure_ascii=False, indent=1)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
