"""The host module against the real firmware, which runs in the emulator (tests/emulator).

Run in firmware/: python3 -m unittest discover tests
"""
import contextlib
import io
import itertools
import json
import os
import queue
import subprocess
import sys
import threading
import time
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

FIRMWARE = Path(__file__).resolve().parent.parent
EMULATOR = FIRMWARE / "tests/emulator"
sys.path.insert(0, str(FIRMWARE / "host"))
import bench_test  # noqa: E402
from head_link import HeadError, HeadLink, fields  # noqa: E402


class EmulatedPort:
    """The emulated head behind the few things that HeadLink needs from a serial port."""
    in_waiting = 4096            # read() below returns what is there and waits only if there is nothing

    def __init__(self, **options):
        self.process = subprocess.Popen(["node", "serial_bridge.mjs", json.dumps(options)], cwd=EMULATOR,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.silent = False

    def read(self, size):
        data = os.read(self.process.stdout.fileno(), size)
        if not data:
            raise OSError("the emulator ended")
        return data

    def write(self, data):
        if not self.silent:
            self.process.stdin.write(data)
            self.process.stdin.flush()

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()


class SlowPort:
    """Answers like the firmware, over a line that is quick only now and then. Its clock starts at 0."""
    in_waiting = 1

    def __init__(self):
        self.answers = queue.Queue()
        self.delays = itertools.cycle([0.06, 0.005, 0.002, 0.002, 0.08, 0.01])   # there, back, there, back, ...
        self.started = time.time()
        self.changed = None

    def write(self, data):
        time.sleep(next(self.delays))
        now = time.time()
        tag, command = data.decode().split(maxsplit=1)
        answer = "ok name=detecam-head proto=1" if command == "id\n" else f"ok t={int((now - self.started) * 1e6)}"
        if command.startswith("sw"):
            self.changed = now
            answer += " seq=1 sw=3 pads=0x0d4 before=0 n=0"
        time.sleep(next(self.delays))
        self.answers.put(f"{tag} {answer}\n".encode())

    def read(self, _):
        return self.answers.get()

    def close(self):
        pass


def emulator_ready():
    ready = os.environ.get("RP2040_BOOTROM") or (EMULATOR / "bootrom.ts").exists()
    built = os.environ.get("HEAD_UF2") or (FIRMWARE / "pico_head/build/detecam_head.uf2").exists()
    return ready and built and (EMULATOR / "node_modules").exists()


class Fields(unittest.TestCase):
    def test_reads_numbers_and_words(self):
        self.assertEqual(fields("ok sw=3 pads=0x0d4 deg=-1.5 motor=off nod"),
                         {"sw": 3, "pads": 0xD4, "deg": -1.5, "motor": "off"})


class Clock(unittest.TestCase):
    def test_gives_the_time_of_a_change_on_the_clock_of_this_computer(self):
        port = SlowPort()
        head = HeadLink(port)
        self.addCleanup(head.close)
        self.assertAlmostEqual(head.switch(3).time, port.changed, delta=0.01)

    @unittest.skipUnless(find_spec("serial") and find_spec("pty"), "needs pyserial and a system with pseudo terminals")
    def test_pyserial_does_not_hold_answers_back(self):
        import tty
        ours, theirs = os.openpty()
        tty.setraw(theirs)

        def answer():
            with contextlib.suppress(OSError), os.fdopen(ours, "rb", buffering=0) as lines:
                for line in lines:
                    tag, command = line.decode().split(maxsplit=1)
                    os.write(ours, f"{tag} ok name=detecam-head proto=1 t={time.monotonic_ns() // 1000}\n".encode())

        threading.Thread(target=answer, daemon=True).start()
        head = HeadLink(os.ttyname(theirs))
        self.addCleanup(os.close, theirs)
        self.addCleanup(head.close)
        self.assertLess(min(head._pings)[0], 0.02, "an answer must arrive within milliseconds, not at the timeout")


class Meter(unittest.TestCase):
    """The menu items that make the Pico a meter."""

    def shown(self, volts, label=""):
        head = mock.Mock()
        head.voltage.side_effect = [*volts, KeyboardInterrupt]
        text = io.StringIO()
        answers = iter([label, ""])
        with (mock.patch("builtins.input", lambda question: next(answers)), mock.patch.object(bench_test.time, "sleep"),
              contextlib.redirect_stdout(text)):
            bench_test.run(head, bench_test.set_motor_current)
        return [line.split("V  ")[1] for line in text.getvalue().splitlines() if "V  " in line], text.getvalue()

    def test_says_which_way_to_turn(self):
        words, text = self.shown([0.012, 0.212, 0.402, 0.412, 0.452, 0.542])      # 0.012 V is what it reads at GND
        self.assertEqual(words, ["더 올리세요", "맞습니다", "맞습니다", "조금 낮추세요", "너무 높습니다"], text)

    def test_the_other_motor_gets_another_value(self):
        words, text = self.shown([0.0, 0.40, 0.57, 0.74], label="1.5 A")
        self.assertEqual(words, ["더 올리세요", "맞습니다", "너무 높습니다"], text)

    def test_a_wire_that_does_not_touch_is_noticed(self):
        words, text = self.shown([0.8])
        self.assertEqual(words, [], text)
        self.assertIn("GND인데 0.80 V", text)

    def test_two_places_are_connected_or_not(self):
        head = mock.Mock()
        head.touching.side_effect = [0.004, 0.02, 0.6, 3.28, KeyboardInterrupt]
        text = io.StringIO()
        with mock.patch.object(bench_test.time, "sleep"), contextlib.redirect_stdout(text):
            bench_test.run(head, bench_test.find_connection)
        self.assertEqual([line.split()[0] for line in text.getvalue().splitlines() if line.startswith("  ")],
                         ["이어짐", "이어짐", "사이에", "이어지지"])


@unittest.skipUnless(emulator_ready(), "needs the built firmware and the emulator, see firmware/README.md")
class WithFirmware(unittest.TestCase):
    def connect(self, **options):
        port = EmulatedPort(**options)
        self.addCleanup(port.close)
        self.addCleanup(port.process.stdin.close)
        self.addCleanup(port.process.stdout.close)
        head = HeadLink(port)
        self.addCleanup(head.close)
        return head, port

    def test_measures_one_position(self):
        head, _ = self.connect(angle=1.7)
        self.assertAlmostEqual(head.nod(-10), -10, delta=0.5)
        states = [*range(17), 0]
        changes = []
        for state in states:
            changes.append(head.switch(state))
            time.sleep(0.05)
        self.assertEqual([change.state for change in changes], states)
        self.assertEqual([change.before for change in changes], [0, *states[:-1]])
        self.assertEqual([change.number for change in changes], list(range(1, 19)))
        for change in changes[1:]:
            self.assertAlmostEqual(change.angle.mean, -10, delta=0.5)

    def test_keeps_the_head_awake_while_the_program_is_busy(self):
        head, _ = self.connect()
        head.switch(5)
        time.sleep(3)
        self.assertEqual(head.status()["sw"], 5)
        self.assertEqual(head.status()["lost"], 0)

    def test_head_switches_off_when_the_program_falls_silent(self):
        head, port = self.connect()
        head.switch(5)
        port.silent = True
        time.sleep(4)
        port.silent = False
        status = head.status()
        self.assertEqual((status["sw"], status["lost"]), (0, 1))
        self.assertTrue(any(line.startswith("host lost") for line in head.notices))

    def test_says_why_a_command_failed(self):
        head, _ = self.connect()
        with self.assertRaisesRegex(HeadError, "value 0..16"):
            head.switch(17)
        with self.assertRaisesRegex(HeadError, "value -40..40"):
            head.nod(41)

    def test_reports_a_nod_that_was_cut_off(self):
        head, _ = self.connect(turns=-1)              # the motor turns the wrong way
        with self.assertRaisesRegex(HeadError, "track"):
            head.nod(20)
        self.assertEqual(head.status()["motor"], "off")
        head.clear_fault()
        head.set("dir", -1)
        self.assertAlmostEqual(head.nod(5), 5, delta=0.5)

    def test_bench_menu_finds_the_direction_and_the_gear_ratio(self):
        head, _ = self.connect(turns=-1, gear=50, angle=1.7)
        answers = iter(["1", "2", "3", *[""] * 17, "5", "y", "y", "y", "6", "y", "7", "", "y", "1", "q"])
        shown = io.StringIO()
        with (mock.patch.object(bench_test, "HeadLink", lambda _: head), mock.patch.object(sys, "argv", ["bench_test"]),
              mock.patch("builtins.input", lambda question: next(answers)), contextlib.redirect_stdout(shown)):
            final = {}
            close = head.close
            head.close = lambda: (final.update(head.settings()), close())
            bench_test.main()
        text = shown.getvalue()
        self.assertEqual(final["dir"], -1, text)
        self.assertAlmostEqual(final["gear"], 50, delta=0.6, msg=text)
        self.assertEqual(final["saved"], 1, text)
        self.assertNotIn("안 됐습니다", text)
        self.assertIn("제어선 9개가 모두 시킨 대로", text)

    def test_bench_menu_holds_the_head_while_the_string_is_tied(self):
        head, _ = self.connect()
        seen = []

        def answer(question):
            if question.startswith("다 묶었으면"):
                time.sleep(3)                             # longer than the firmware waits for a quiet host
                seen.append(head.status())
            return "y"

        with mock.patch("builtins.input", answer), contextlib.redirect_stdout(io.StringIO()):
            bench_test.hold_for_string(head)
        self.assertEqual([(status["motor"], status["lost"]) for status in seen], [("on", 0)])
        self.assertAlmostEqual(seen[0]["deg"], -40, delta=0.5)
        self.assertEqual(head.status()["motor"], "off")

    def test_leaves_the_head_safe(self):
        head, port = self.connect()
        head.switch(3)
        seen = []
        write = port.write
        port.write = lambda data: (seen.append(data.split(b" ", 1)[1]), write(data))
        head.close()
        self.assertEqual([line for line in seen if line != b"ping\n"], [b"sw 0\n", b"stop\n"])
        self.assertFalse([t for t in threading.enumerate() if t.name == "head-keep-alive" and t.is_alive()
                          and not t.join(1) and t.is_alive()])


if __name__ == "__main__":
    unittest.main()
