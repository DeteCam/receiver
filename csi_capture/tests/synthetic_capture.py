"""Makes recordings with known content: what VesperCSI would write for given signals at the card's two terminals."""
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import card_model  # noqa: E402

CAMERA = "02:00:00:00:00:01"                # made-up addresses (locally administered)
BENCH_SENDER = "02:00:00:00:00:02"
NEIGHBOUR = "02:00:00:00:00:03"
HT20 = 0x4200                               # rate_n_flags: HT, 20 MHz, one stream
HE80 = 0x5400


def record_bytes(rows, card_us, host_s, mac=CAMERA, rate=HT20, rssi=(47, 56), gain=((154, -36), (179, -24))):
    """rows: complex [row, stream, subcarrier]. rssi: of each terminal in -dBm. gain: (analogue, digital) of each
    terminal in quarters of a dB. Fields are placed by their byte numbers, not with the parser's own table."""
    rows = np.asarray(rows)
    parts = np.empty(rows.size * 2, "<i2")
    parts[0::2] = np.round(rows.real).ravel()
    parts[1::2] = np.round(rows.imag).ravel()
    data = parts.tobytes()
    header = bytearray(272)
    struct.pack_into("<I", header, 0, len(data))
    struct.pack_into("<I", header, 8, int(card_us * 320) % 2 ** 32)
    struct.pack_into("<Q", header, 12, int(round(host_s * 1e6)))
    header[46], header[47] = rows.shape[0], rows.shape[1]
    struct.pack_into("<I", header, 52, rows.shape[2])
    struct.pack_into("<II", header, 60, *rssi)
    header[68:74] = bytes.fromhex(mac.replace(":", ""))
    struct.pack_into("<I", header, 88, int(card_us) % 2 ** 32)
    struct.pack_into("<I", header, 92, rate)
    (analogue_0, digital_0), (analogue_1, digital_1) = gain
    struct.pack_into("<4H", header, 260, analogue_0, analogue_1, digital_0 % 1024, digital_1 % 1024)
    return bytes(header) + data


@dataclass
class Receiver:
    """The two terminals with the anchor between them, and the habits of the card behind them (card_model.py)."""
    rng: np.random.Generator
    anchor: complex = 0.30 * np.exp(0.7j)
    ring: dict = field(default_factory=dict)        # antenna 1..16 -> ring antenna / reference antenna; missing = 0
    noise: float = 0.02                             # of one subcarrier, relative to the reference antenna
    flips_per_s: float = card_model.FLIPS_PER_S
    reference: int = 0                              # terminal of the reference antenna
    level_dbm: float = -45.0                        # of the reference antenna
    _sign: float = 1.0
    _last_s: float = -1e9

    def signals(self, antenna, subcarriers=56):
        """At the terminals: complex [terminal, stream, subcarrier], where a mean square of 1 is level_dbm."""
        # A channel that bends over the band, the same for both terminals, and a phase that no two packets share.
        tone = np.linspace(-1, 1, subcarriers)
        channel = (1 + 0.5 * np.exp(1j * (2.0 * tone + 1))) * np.exp(2j * np.pi * self.rng.random())
        channel /= np.sqrt(np.mean(np.abs(channel) ** 2))
        reference = channel + self._noise(subcarriers)
        switched = (self.anchor + self.ring.get(antenna, 0)) * channel + self._noise(subcarriers)
        return np.array((switched, reference) if self.reference else (reference, switched))[:, None, :]

    def packet(self, antenna, time_s, subcarriers=56):
        """What the card makes of them, as arguments for record_bytes. Packets have to come in the order of time."""
        if self.rng.random() < card_model.chance_of_flip(time_s - self._last_s, self.flips_per_s):
            self._sign = -self._sign
        self._last_s = time_s
        signals = self.signals(antenna, subcarriers) * np.array([1, self._sign])[:, None, None]
        rows, gain, rssi = card_model.write(signals[None], unit_dbm=self.level_dbm)
        return {"rows": rows[0], "rssi": tuple(-rssi[0].astype(int)), "gain": gain[0].tolist()}

    def _noise(self, count):
        return self.noise / np.sqrt(2) * (self.rng.normal(size=count) + 1j * self.rng.normal(size=count))
