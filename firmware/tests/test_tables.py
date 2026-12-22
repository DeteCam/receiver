"""Checks the parts of the firmware that are plain calculation, compiled for this computer with gcc.

Run in firmware/: python3 -m unittest discover tests
"""
import ctypes
import math
import re
import shutil
import subprocess
import tempfile
import unittest
from ctypes import POINTER, Structure, c_bool, c_char_p, c_float, c_int, c_int16, c_uint32
from pathlib import Path

FIRMWARE = Path(__file__).resolve().parent.parent
SOURCES = ["switch_table.c", "step_profile.c", "tilt.c", "settings.c"]
CTRL1_GPIO = 2


class StepProfile(Structure):
    _fields_ = [("accel", c_float), ("speed", c_float), ("total", c_uint32), ("ramp", c_uint32)]


class TiltCalibration(Structure):
    _fields_ = [(name, c_float) for name in ("offset_x", "gain_x", "offset_z", "gain_z", "zero_deg")]


class SettingInfo(Structure):
    _fields_ = [("name", c_char_p), ("initial", c_float), ("lowest", c_float), ("highest", c_float)]


def documented_levels(folder):
    """state -> GPIO levels, from rows such as "| CH1 | H L H | H H H | L L L | `0x0F4` |" in hardware/*.md."""
    levels = {}
    for path in sorted(folder.glob("*.md")):
        for row in path.read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in row.split("|")[1:-1]]
            lines = " ".join(c for c in cells[1:] if re.fullmatch(r"[HL]( [HL])*", c)).split()
            if len(lines) == 9:
                channel = re.fullmatch(r"CH(\d+)", cells[0])
                value = sum((level == "H") << (CTRL1_GPIO + i) for i, level in enumerate(lines))
                levels.setdefault(int(channel[1]) if channel else 0, set()).add(value)
    return levels


@unittest.skipUnless(shutil.which("gcc"), "needs gcc")
class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        library = Path(folder.name) / "head.so"
        subprocess.run(["gcc", "-std=c11", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", library,
                        *(FIRMWARE / "pico_head/src" / name for name in SOURCES), "-lm"], check=True)
        cls.lib = lib = ctypes.CDLL(str(library))
        lib.switch_levels.argtypes, lib.switch_levels.restype = [c_uint32], c_uint32
        lib.step_profile_init.argtypes = [POINTER(StepProfile), c_uint32, c_float, c_float]
        lib.step_profile_interval_us.argtypes = [POINTER(StepProfile), c_uint32]
        lib.step_profile_interval_us.restype = c_float
        lib.step_profile_stop.argtypes = [POINTER(StepProfile), c_uint32]
        lib.tilt_degrees.argtypes = [POINTER(TiltCalibration), c_int16, c_int16]
        lib.tilt_degrees.restype = c_float
        lib.settings_find.argtypes, lib.settings_find.restype = [c_char_p], c_int
        lib.settings_put.restype = c_bool

    def test_switch_table_is_the_one_in_the_wiring_document(self):
        documented = documented_levels(FIRMWARE.parent / "hardware")
        self.assertEqual(sorted(documented), list(range(17)), "truth table not found in hardware/*.md")
        for state, values in documented.items():
            self.assertEqual(values, {self.lib.switch_levels(state)}, f"state {state}")

    def test_unknown_switch_state_is_all_off(self):
        self.assertEqual(self.lib.switch_levels(17), self.lib.switch_levels(0))

    def profile(self, total, accel, speed):
        p = StepProfile()
        self.lib.step_profile_init(p, total, accel, speed)
        return p

    def test_moves_keep_to_speed_and_acceleration(self):
        per_degree = 1600 * 51 / 360
        accel, speed = math.degrees(2) * per_degree, 20 * per_degree
        for total in (1, 2, 50, 700, 9067, 18133):        # up to 80 degrees
            p = self.profile(total, accel, speed)
            times = [self.lib.step_profile_interval_us(p, k) / 1e6 for k in range(1, total + 1)]
            self.assertGreaterEqual(min(times), 1 / speed * 0.999, f"{total} steps: too fast")
            travel = total / speed + speed / accel if total > speed**2 / accel else 2 * math.sqrt(total / accel)
            self.assertAlmostEqual(sum(times), travel, delta=0.02 * travel + 0.03, msg=f"{total} steps: duration")
            # Blocks of 20 steps (0.09 degrees at the head): single steps only show the rounding of the numbers.
            blocks = [sum(times[k:k + 20]) for k in range(0, total - 19, 20)]
            for before, after in zip(blocks[1:], blocks[2:]):
                change = abs(20 / after - 20 / before) / ((before + after) / 2)
                self.assertLess(change, accel * 1.03, f"{total} steps: acceleration")

    def test_early_stop_slows_down(self):
        p = self.profile(18133, 25977, 4533)
        self.lib.step_profile_stop(p, 5000)
        self.assertGreater(p.total, 5000 + 300)
        self.assertLess(p.total, 5000 + 500)               # v^2 / 2a = 396 steps
        last = self.lib.step_profile_interval_us(p, p.total)
        self.assertGreater(last, 4 * self.lib.step_profile_interval_us(p, 5001))

    def test_angle_follows_the_sensor_calibration(self):
        c = TiltCalibration(6.6, 265, -5.1, 256, 0)
        for degrees in (-45, -40, -10, 0, 0.5, 40, 45):
            x = round(-265 * math.sin(math.radians(degrees)) + 6.6)
            z = round(256 * math.cos(math.radians(degrees)) - 5.1)
            self.assertAlmostEqual(self.lib.tilt_degrees(c, x, z), degrees, delta=0.2)
        c.zero_deg = 1.5
        self.assertAlmostEqual(self.lib.tilt_degrees(c, 7, 251), -1.5, delta=0.2)

    def test_default_settings_are_within_their_limits(self):
        info = (SettingInfo * 10).in_dll(self.lib, "SETTING_INFO")
        for i, setting in enumerate(info):
            self.assertTrue(setting.lowest <= setting.initial <= setting.highest, setting.name)
            self.assertEqual(self.lib.settings_find(setting.name), i)
        accel = info[self.lib.settings_find(b"accel")]
        self.assertAlmostEqual(accel.highest, 2.0, msg="FR-8 allows no more than 2 rad/s^2")


if __name__ == "__main__":
    unittest.main()
