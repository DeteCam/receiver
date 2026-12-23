"""The bench test of the antenna switch with a made-up bench: a good switch passes, others are found out."""
import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path

import measure_switch
import numpy as np
from detecam.capture import Capture, Channel
from fake_card import CAMERA, FakeCard, FakeHead, TrueStates, VirtualClock

LOSS, ISOLATION, FLOOR = 3.4, 45.0, 52.0        # dB, of the switch and of an empty port of the card
STRAIGHT, NOTHING = "without the switch", "nothing"


class Bench:
    """The cables on the desk. Answers the program's questions by moving them, and knows the levels that follow."""

    def __init__(self, opens=lambda state: state, delay_s=0.0, level=-38.0, walk=lambda time_s: 0.0):
        """opens(state): the port that this state opens. walk(time_s): dB by which both halves of the signal change."""
        self.opens, self.delay_s, self.level, self.walk = opens, delay_s, level, walk
        self.loss, self.isolation, self.floor = {}, {}, FLOOR       # of single ports
        self.plugged = self.wanted = NOTHING
        self.asked = []
        self.mistakes = {}                                          # number of the question -> what is plugged instead
        self.switch_is_port = 1

    def answer(self, question):
        self.asked.append(question)
        if "바로 잇고" in question:
            self.wanted = STRAIGHT
        elif "빼고" in question:
            self.wanted = NOTHING
        elif "꽂고" in question:
            self.wanted = int(question.split("RF")[-1].split("에")[0])
        self.plugged = self.mistakes.pop(len(self.asked), self.wanted)
        return "r" if "r을" in question and self.asked.count(question) == 1 else ""     # tries once more

    def levels_dbm(self, state, time_s):
        """Of the port with the straight way, and of the other one."""
        antenna = self.level + self.walk(time_s)
        if self.plugged == STRAIGHT:
            lost = 0.0
        elif self.plugged == NOTHING:
            lost = 200.0
        else:
            lost = self.loss.get(self.plugged, LOSS) + 0.2
            if self.opens(state) != self.plugged:
                lost += self.isolation.get(self.plugged, ISOLATION)
        through = antenna + 10 * np.log10(10 ** (-lost / 10) + 10 ** (-self.floor / 10))
        return antenna - 12.0, through                              # two attenuators on the straight way


class Switch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "bench/switch.csv"

    def run_test(self, bench, numbers=(1, 2, 16), **options):
        """(word of the verdict, ports, what was on the screen)"""
        clock = VirtualClock()
        truth = TrueStates(clock)
        fake = FakeCard(clock, truth, **{"rate": 90.0, **options})
        self.addCleanup(fake.close)
        dither = np.random.default_rng(2)

        def set_up(state, degrees, time_s):
            straight, through = bench.levels_dbm(truth.at(time_s - bench.delay_s)[0], time_s)
            fake.receiver.level_dbm = straight + dither.normal(0, 0.6)      # both ports see the packets fade a little
            fake.receiver.anchor = 10 ** ((through - straight) / 20) * np.exp(0.7j)

        fake.set_up = set_up
        fake.receiver.reference, fake.receiver.noise = 1 - bench.switch_is_port, 1e-3
        clock.after_each_wait.append(fake.advance)
        capture, screen = Capture(fake.folder, fake.launch, fake.debugfs, fake.cards), io.StringIO()
        self.head = FakeHead(clock, truth)

        def ask(question):
            print(question)
            clock.sleep(4.0)
            return bench.answer(question)

        with contextlib.redirect_stdout(screen):
            word, ports = measure_switch.run_test(self.head, capture, CAMERA, Channel("2.4", 6), numbers, self.file,
                                                  ask, clock=clock, sleep=clock.sleep)
        self.assertIsNotNone(fake.code, "VesperCSI must not go on after the test")
        return word, ports, screen.getvalue()

    def table(self):
        with open(self.file, newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    def test_a_good_switch_passes(self):
        word, ports, screen = self.run_test(Bench(), range(1, 17))
        self.assertEqual(word, "합격", screen)
        self.assertEqual([port.state for port in ports], list(range(1, 17)))
        for port in ports:
            self.assertAlmostEqual(port.loss_db, LOSS, delta=0.1)
            self.assertAlmostEqual(port.isolation_db, ISOLATION, delta=2.0)     # what the empty port shows adds to it
        lines = self.table()
        self.assertEqual([line["port"] for line in lines], [str(number) for number in range(1, 17)])
        self.assertAlmostEqual(float(lines[4]["ch5"]), LOSS, delta=0.1)
        self.assertGreater(float(lines[4]["off"]), 40)
        self.assertLess(float(lines[4]["settled_ms"]), 4)
        self.assertNotIn(CAMERA, screen + str(lines))

    def test_people_may_walk_around(self):
        word, ports, screen = self.run_test(Bench(walk=lambda time_s: 7 * np.sin(time_s / 1.7)))
        self.assertEqual(word, "합격", screen)
        self.assertLess(max(abs(port.loss_db - LOSS) for port in ports), 0.1)

    def test_the_switch_may_be_on_either_port_of_the_card(self):
        bench = Bench()
        bench.switch_is_port = 0
        word, ports, screen = self.run_test(bench)
        self.assertEqual((word, [port.state for port in ports]), ("합격", [1, 2, 16]), screen)

    def test_other_numbers_on_the_board_are_reported(self):
        word, ports, screen = self.run_test(Bench(opens=lambda state: 17 - state if state else 0))
        self.assertEqual((word, [port.state for port in ports]), ("합격", [16, 15, 1]), screen)
        self.assertIn("배선표 4.2절", screen)

    def test_a_leaking_port_goes_back(self):
        bench = Bench()
        bench.isolation[2] = 24.0
        word, _, screen = self.run_test(bench)
        self.assertEqual(word, "반품", screen)
        self.assertIn("가장 작은 포트 RF2: 24 dB", screen)

    def test_a_leak_below_what_the_card_can_show_is_unknown(self):
        bench = Bench()
        bench.floor = 27.0
        word, _, screen = self.run_test(bench)
        self.assertEqual(word, "확인 못 함", screen)
        self.assertIn("30 dB를 확인하기에는 모자랍니다", screen)

    def test_the_loss_decides_in_three_steps(self):
        for more, wanted in ((1.0, "합격"), (3.0, "쓸 수 있음"), (5.0, "반품")):
            bench = Bench()
            bench.loss[16] = LOSS + more
            word, _, screen = self.run_test(bench)
            self.assertEqual(word, wanted, screen)

    def test_a_port_that_no_state_opens_goes_back(self):
        bench = Bench(opens=lambda state: 0 if state == 2 else state)
        word, _, screen = self.run_test(bench)
        self.assertEqual(word, "반품", screen)
        self.assertIn("여는 상태가 없는 포트: RF2\n", screen)
        self.assertEqual(self.table()[1]["opened_by"], "")

    def test_a_slow_switch_is_noticed(self):
        word, _, screen = self.run_test(Bench(delay_s=0.015))
        self.assertEqual(word, "쓸 수 있음", screen)
        self.assertGreater(float(self.table()[0]["settled_ms"]), 12)

    def test_a_forgotten_cable_is_asked_for_again(self):
        bench = Bench()
        bench.mistakes[2] = STRAIGHT                # did not take it off
        bench.mistakes[6] = 1                       # still in RF1 when RF2 was asked for
        word, ports, screen = self.run_test(bench)
        self.assertEqual((word, [port.state for port in ports]), ("합격", [1, 2, 16]), screen)
        self.assertIn("피그테일 B가 비었는지", screen)
        self.assertIn("RF1도 CH1에서 열렸습니다", screen)

    def test_the_router_may_be_too_near_or_too_far(self):
        for level, wanted in ((-15.0, "너무 셉니다"), (-58.0, "약합니다")):
            bench = Bench(level=level)
            bench_answer, moved = bench.answer, []

            def answer(question, bench=bench, bench_answer=bench_answer, moved=moved):
                if "바로 잇고" in question:
                    moved.append(question)
                    bench.level = level if len(moved) == 1 else -38.0
                return bench_answer(question)

            bench.answer = answer
            word, _, screen = self.run_test(bench)
            self.assertEqual(word, "합격", screen)
            self.assertIn(wanted, screen)

    def test_missing_packets_do_not_end_the_test(self):
        word, ports, screen = self.run_test(Bench(), silent=[(20.0, 45.0)])
        self.assertEqual((word, [port.state for port in ports]), ("합격", [1, 2, 16]), screen)
        self.assertIn("패킷이 모자랍니다", screen)

    def test_columns_of_the_table_stand_below_each_other(self):
        *_, screen = self.run_test(Bench())
        lines = [line for line in screen.splitlines() if line.startswith("RF")]
        self.assertEqual(len({line.index("dB") for line in lines}), 1, screen)


if __name__ == "__main__":
    unittest.main()
