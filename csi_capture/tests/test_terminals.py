import os
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import card_model  # noqa: E402
from csi_record import parse, read_file  # noqa: E402
from synthetic_capture import Receiver, record_bytes  # noqa: E402
from terminals import STEP_PHASE_DEG, are_gains, reference_terminal, to_terminals  # noqa: E402

SAMPLES = os.environ.get("CSI_SAMPLES")     # folder CSIKit/data/feitcsi of github.com/Gi-z/CSIKit


def signals(levels_dbm, seed=1, subcarriers=56):
    """Noise-like signals with exactly these levels [packet, terminal]. A mean square of 1 is 0 dBm."""
    dice, levels_dbm = np.random.default_rng(seed), np.asarray(levels_dbm, float)
    shape = (*levels_dbm.shape, 1, subcarriers)
    x = dice.normal(size=shape) + 1j * dice.normal(size=shape)
    x /= np.sqrt(np.mean(np.abs(x) ** 2, axis=(2, 3), keepdims=True))
    return x * 10 ** (levels_dbm / 20)[:, :, None, None]


class PutsTheRowsBack(unittest.TestCase):
    def test_every_pair_of_levels(self):
        for band, weakest in (("2.4", -58), ("5", -50)):
            pairs = np.array([(a, b) for a in range(weakest, -19) for b in range(weakest, -19) if a != b], float)
            x = signals(pairs)
            rows, gain, _ = card_model.write(x, band, unit_dbm=0.0)
            sizes = np.mean(np.abs(rows) ** 2, axis=(2, 3))
            self.assertLess(np.ptp(10 * np.log10(sizes)), 1.01, "as the card does it: the rows do not tell the levels")
            y, level, known, _ = to_terminals(rows, gain, band)
            self.assertTrue(known[np.abs(np.diff(pairs)[:, 0]) > 1].all(), "a gap of 1 dB may stay without an answer")
            np.testing.assert_allclose(level[known], pairs[known], atol=1e-6)
            ratio = (np.mean(y * np.conj(x), axis=(2, 3)) / np.mean(np.abs(x) ** 2, axis=(2, 3)))[known]
            np.testing.assert_allclose(ratio, np.mean(ratio), rtol=1e-6)      # one constant for all: size and phase

    def test_the_step_phase_matters(self):
        ratio = []
        for reference_dbm in (-36.0, -40.0):                        # the gain of 27 dB, and that of 33 dB
            rows, gain, _ = card_model.write(signals([(reference_dbm, -48.0)] * 2), unit_dbm=0.0)
            ratio.append(np.sum(rows[:, 1] * np.conj(rows[:, 0])))
        turned = np.degrees(np.angle(ratio[1] / ratio[0]))
        steps = dict((gain, phase) for gain, phase, _ in STEP_PHASE_DEG["2.4"])
        self.assertAlmostEqual(turned, steps[27.0] - steps[33.75])

    def test_equal_levels_stay_unknown(self):
        rows, gain, _ = card_model.write(signals([(-45.2, -45.2), (-45.2, -45.0), (-45.2, -47.2)]), unit_dbm=0.0)
        self.assertEqual(to_terminals(rows, gain, "2.4")[2].tolist(), [False, False, True])

    def test_equal_levels_in_a_measurement(self):
        """Every port is about as strong as the reference. The spectra tell the rows apart, unless they are alike."""
        dice = np.random.default_rng(4)
        pose, state, _ = (axis.ravel() for axis in np.indices((3, 17, 5)))
        gap = np.where(state == 0, -9.5, dice.uniform(-1.2, 1.2, (3, 17))[pose, state])
        for reference in (0, 1):
            for ripple_db, sorted_share in ((1.5, 1.0), (0.0, 0.0)):
                shape = 10 ** (dice.normal(0, ripple_db, (3, 18, 1, 56)) / 20)                  # [pose, antenna, ...]
                shape /= np.sqrt(np.mean(shape ** 2, axis=3, keepdims=True))
                x = np.stack([shape[pose, 17], shape[pose, state]], axis=1).astype(complex)
                x *= 10 ** (np.stack([np.zeros(len(pose)), gap], axis=1) / 20)[:, :, None, None]
                x += 0.02 * (dice.normal(size=x.shape) + 1j * dice.normal(size=x.shape))        # 31 dB below the signal
                rows, gain, _ = card_model.write(x[:, ::-1] if reference else x, unit_dbm=-45.0)
                alone = to_terminals(rows, gain, "2.4")[2]
                _, level, known, _ = to_terminals(rows, gain, "2.4", pose, state)
                self.assertLess(np.mean(alone), 0.7)
                self.assertGreaterEqual(np.mean(known[~alone]), 0.98 * sorted_share)
                lead = level[:, reference] - level[:, 1 - reference]
                np.testing.assert_allclose(lead[known], -gap[known], atol=0.3)

    def test_marks_in_the_place_of_the_gains(self):
        gain = np.array([((154, -36), (179, -24)), ((184, 0), (179, 0)), ((154, -72), (179, -72)),
                         ((154, 0), (179, -24))])
        self.assertEqual(are_gains(gain).tolist(), [True, False, False, True])

    def test_through_the_file(self):
        receiver = Receiver(np.random.default_rng(2), noise=0.0, reference=1, flips_per_s=0.0)
        data = b"".join(record_bytes(**receiver.packet(0, n / 40), card_us=n * 25_000, host_s=n / 40) for n in range(9))
        records, _ = parse(data)
        y, level, known, _ = to_terminals([r.csi for r in records], [r.gain for r in records], "2.4")
        self.assertTrue(known.all())
        for r, (switched, reference) in zip(records, level):
            self.assertAlmostEqual(reference, -45.0, delta=0.1)
            self.assertAlmostEqual(reference - switched, -20 * np.log10(0.30), delta=0.1)
            self.assertLessEqual(max(abs(r.rssi_dbm[0] - switched), abs(r.rssi_dbm[1] - reference)), 0.6)
        ratio = np.sum(y[:, 0] * np.conj(y[:, 1]), axis=(1, 2)) / np.sum(np.abs(y[:, 1]) ** 2, axis=(1, 2))
        sign = np.sign(np.real(ratio * np.conj(receiver.anchor)))
        np.testing.assert_allclose(ratio * sign, receiver.anchor, atol=0.005)


class FindsTheReference(unittest.TestCase):
    def test_on_either_terminal_and_while_the_room_changes(self):
        dice = np.random.default_rng(3)
        state = np.tile(np.repeat(np.arange(17), 5), 3)
        room = np.cumsum(dice.normal(0, 1.0, len(state)))                       # the same for both terminals
        gap = np.where(state == 0, -9.5, dice.normal(2, 5, len(state)))     # ring antennas stronger than the reference
        for reference in (0, 1):
            level = np.stack([-45 + room, -45 + room + gap], axis=1) + dice.normal(0, 0.2, (len(state), 2))
            self.assertEqual(reference_terminal(level[:, ::-1] if reference else level, state), reference)


@unittest.skipUnless(SAMPLES, "CSI_SAMPLES does not name the folder with the public FeitCSI recordings")
class PublicRecordings(unittest.TestCase):
    """Made by others with a card of their own. Its two antennas received about equally well."""

    def test_the_gains_stand_at_the_same_place_and_explain_the_rssi(self):
        sorted_packets = 0
        for file in sorted(Path(SAMPLES).glob("*.csi")):
            with self.subTest(file=file.name):
                records, _ = read_file(file)
                band = "2.4" if file.stem.endswith("2452") else "5"
                _, level, known, _ = to_terminals([r.csi for r in records], [r.gain for r in records], band)
                rssi = np.array([r.rssi_dbm for r in records])
                self.assertLess(np.max(np.abs((level - rssi)[known]), initial=0), 2.5)
                apart = level[:, 1] - level[:, 0] - (rssi[:, 1] - rssi[:, 0])
                self.assertLess(np.max(np.abs(apart[known]), initial=0), 1.6)
                sorted_packets += np.count_nonzero(known)
        self.assertGreater(sorted_packets, 100)


if __name__ == "__main__":
    unittest.main()
