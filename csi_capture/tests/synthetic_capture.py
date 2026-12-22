"""Makes recordings with known content: what VesperCSI would write for given signals at the two ports."""
import struct
from dataclasses import dataclass, field

import numpy as np

CAMERA = "02:00:00:00:00:01"                # made-up addresses (locally administered)
BENCH_SENDER = "02:00:00:00:00:02"
NEIGHBOUR = "02:00:00:00:00:03"
HT20 = 0x4200                               # rate_n_flags: HT, 20 MHz, one stream
HE80 = 0x5400


def record_bytes(rows, card_us, host_s, mac=CAMERA, rate=HT20, rssi=(47, 56)):
    """rows: complex [row, stream, subcarrier]. Fields are placed by their byte numbers, not with the parser's own table."""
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
    return bytes(header) + data


@dataclass
class Receiver:
    """The two ports, the anchor, and the habits of the card: it flips signs and gives the stronger row first."""
    rng: np.random.Generator
    anchor: complex = 0.30 * np.exp(0.7j)
    ring: dict = field(default_factory=dict)        # antenna 1..16 -> ring antenna / reference antenna; missing = 0
    noise: float = 0.02                             # of one subcarrier, relative to the reference port
    flips: float = 0.3
    weak_reference: float = 0.0                     # share of the packets whose reference row is reported second
    amplitude: float = 3000.0

    def csi(self, antenna, subcarriers=56):
        # A channel that bends over the band, the same for both ports, and a phase that no two packets share.
        tone = np.linspace(-1, 1, subcarriers)
        channel = (1 + 0.5 * np.exp(1j * (2.0 * tone + 1))) * np.exp(2j * np.pi * self.rng.random())
        reference = channel + self._noise(subcarriers)
        switched = (self.anchor + self.ring.get(antenna, 0)) * channel + self._noise(subcarriers)
        if self.rng.random() < self.flips:
            switched = -switched
        rows = [reference, switched]
        if self.rng.random() < self.weak_reference:
            rows.reverse()
        return self.amplitude * np.array(rows)[:, None, :]

    def _noise(self, count):
        return self.noise / np.sqrt(2) * (self.rng.normal(size=count) + 1j * self.rng.normal(size=count))
