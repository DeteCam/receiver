"""Recordings with known answers: python3 -m unittest test_responses (in this folder)."""
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

import phone  # noqa: F401  (finds the package detecam)
from detecam.calibration import DESIGN, Calibration, Calibrations
from detecam.interfaces import MeasureError
from detecam.responses import responses, width_mhz

from sample_signals import ANCHOR, recording

DF = np.linspace(-9e6, 9e6, 16)


def table(seed=1, gain=0.5, **made):
    dice = np.random.default_rng(seed)
    port = gain * dice.uniform(0.8, 1.2, 16) * np.exp(2j * np.pi * dice.random(16))
    conditions = {"version": "1", "date": "2026-12-23", "band": "2.4", "channel": 6, "width_mhz": 20,
                  "surface": "dielectric", "cover": True}
    return Calibration(port.astype(np.complex64), complex(ANCHOR), made={**conditions, **made})


def answers(seed=2):
    """[pose, antenna, column], with the last row as responses() gives it: the reference's strength, mean square 1."""
    dice = np.random.default_rng(seed)
    x = 0.5 * dice.uniform(0.2, 1.0, (3, 17, 16)) * np.exp(2j * np.pi * dice.random((3, 17, 16)))
    strength = dice.uniform(0.7, 1.3, (3, 16))
    strength /= np.sqrt(np.mean(strength ** 2, axis=1, keepdims=True))
    x[:, 16] = 1.0
    return x * strength[:, None]


class ResponsesTest(unittest.TestCase):
    def test_gives_back_what_was_sent(self):
        x, calibration = answers(), table()
        got, df = responses(recording(x, DF, calibration), calibration)
        np.testing.assert_allclose(df, DF)
        np.testing.assert_allclose(got, x, atol=1e-5)

    def test_the_reference_antenna_may_be_on_either_terminal(self):
        x, calibration = answers(), table()
        for reference in (0, 1):
            got, _ = responses(recording(x, DF, calibration, reference=reference), calibration)
            np.testing.assert_allclose(got, x, atol=1e-5)

    def test_a_sign_of_its_own_for_every_packet_is_no_harm_while_the_anchor_is_stronger(self):
        x, calibration = answers(), table()
        got, _ = responses(recording(x, DF, calibration, flips_per_s=np.inf), calibration)
        np.testing.assert_allclose(got, x, atol=1e-5)

    def test_antennas_that_drown_the_anchor_get_their_sign_from_the_others(self):
        """Up to 4.5 times as strong as the anchor and with nearly the same phase at all frequencies, some of them as
        strong as the reference antenna itself."""
        wrong = {0.55: [], np.inf: []}
        for seed in range(6):
            dice, strength, calibration = np.random.default_rng(seed), answers()[:, 16:], table(seed, gain=2.5)
            x = 0.5 * dice.uniform(0.2, 1.0, (3, 17, 1)) * np.exp(2j * np.pi * dice.random((3, 17, 1))) * strength
            x = x * 10 ** (dice.normal(0, 1.0, (3, 17, 16)) / 20)
            x[:, 16:] = strength
            for flips_per_s, share in wrong.items():
                got, _ = responses(recording(x, DF, calibration, seed=seed, flips_per_s=flips_per_s), calibration)
                self.assertTrue(np.any(got, axis=2).all(), "every packet can be sorted")
                share.append(np.mean(np.abs(got - x).max(axis=2) > 1e-4))
        self.assertLess(np.mean(wrong[0.55]), 0.1)
        self.assertGreater(np.mean(wrong[np.inf]), 0.2)

    def test_packets_that_cannot_be_sorted(self):
        content = recording(answers(), DF, table())
        content.gain[:] = content.gain[:, :1]                   # the same for both terminals: which one was stronger?
        with self.assertRaises(MeasureError) as caught:
            responses(content, table())
        self.assertEqual(caught.exception.reason, "few_packets")

    def test_finds_the_anchor_without_a_table_but_not_its_sign(self):
        x, wired = answers(), Calibration(DESIGN.port, ANCHOR)
        got, _ = responses(recording(x, DF, wired), DESIGN)
        sign = np.sign(np.real(np.vdot(x[:, :16], got[:, :16])))
        np.testing.assert_allclose(sign * got[:, :16], x[:, :16], atol=1e-5)

    def test_tells_two_transmitters_apart(self):
        x, calibration = np.stack([answers(3), answers(4)]), table()
        both = recording(x, DF, calibration, targets=2)
        for source in (0, 1):
            np.testing.assert_allclose(responses(both, calibration, source)[0], x[source], atol=1e-5)

    def test_leaves_the_pilots_out(self):
        numbers, dice = np.array([k for k in range(-28, 29) if k]), np.random.default_rng(5)
        pilot, x = np.isin(np.abs(numbers), (7, 21)), dice.uniform(0.3, 1.0, (3, 17, 56)) + 0j
        content = recording(x, 312_500.0 * numbers, table())
        content.csi[..., pilot] = 0
        without = replace(content, csi=content.csi[..., ~pilot], freq_hz=content.freq_hz[~pilot])
        for got, right in zip(responses(content, table()), responses(without, table())):
            np.testing.assert_array_equal(got, right)

    def test_leaves_odd_packets_out(self):
        x, calibration = answers(), table()
        spoilt = recording(x, DF, calibration, packets=10)
        spoilt.csi[(spoilt.state > 0) & (np.arange(len(spoilt.csi)) % 10 == 0), 1] *= np.exp(1j)
        np.testing.assert_allclose(responses(spoilt, calibration)[0][:, :16], x[:, :16], atol=1e-5)

    def test_needs_most_antennas(self):
        x, calibration = answers(), table()
        content = recording(x, DF, calibration)
        content.state[(content.pose == 1) & np.isin(content.state, (3, 4))] = -1
        self.assertTrue(np.all(np.isfinite(responses(content, calibration)[0])))
        content.state[(content.pose == 1) & (content.state == 5)] = -1
        got, _ = responses(content, calibration)
        np.testing.assert_allclose(got[[0, 2]], x[[0, 2]], atol=1e-5)
        self.assertFalse(got[1].any(), "one pose may be left out")
        content.state[(content.pose == 2) & np.isin(content.state, (3, 4, 5))] = -1
        with self.assertRaises(MeasureError) as caught:
            responses(content, calibration)
        self.assertEqual(caught.exception.reason, "few_packets")

    def test_groups_the_subcarriers_of_every_width(self):
        for width, half, columns in ((20, 28, 16), (40, 58, 24), (80, 122, 32), (160, 250, 32)):
            off = 312_500.0 * np.array([k for k in range(-half, half + 1) if k])
            self.assertEqual(width_mhz(5180e6 + off), width)
            _, df = responses(recording(np.ones((3, 17, len(off))), off, table()), table())
            self.assertEqual(len(df), columns)


class CalibrationsTest(unittest.TestCase):
    def test_chooses_the_table_that_fits_best(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, made in (("a", {}), ("b", {"channel": 11}), ("c", {"surface": "metal"}),
                               ("d", {"channel": 11, "date": "2027-01-05"})):
                table(**made, version=name).save(Path(folder, f"{name}.npz"))
            Path(folder, "broken.npz").write_bytes(b"not a table")
            with self.assertLogs("detecam.calibration", "WARNING"):
                tables = Calibrations(folder)
        self.assertEqual(len(tables.listing()), 4)
        self.assertEqual(len(tables.listing()[0]["sha256"]), 64)
        for asked, version, fits in (((6, 20, "dielectric"), "a", True), ((11, 20, "dielectric"), "d", True),
                                     ((7, 20, "dielectric"), "a", False), ((6, 20, "metal"), "c", True),
                                     ((6, 40, "dielectric"), "a", False)):
            best, trusted = tables.choose("2.4", *asked)
            self.assertEqual((best.made["version"], trusted), (version, fits), asked)
            np.testing.assert_array_equal(best.port, table().port)
        self.assertEqual(tables.choose("5", 36, 20, "dielectric"), (DESIGN, False))


if __name__ == "__main__":
    unittest.main()
