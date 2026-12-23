"""The calibration tables: what cables, switch, and anchor add to the signals of each antenna (보정_절차.md 7).

One file for each band, channel, and kind of surface under the receiver (metal or not). A table holds for the channel
and the bandwidth it was made at. When none fits, the nearest one is used and the result is marked as hard to trust.
"""
import hashlib
import io
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ELEMENT_OF_PORT = (13, 3, 8, 15, 12, 14, 0, 2, 4, 6, 1, 10, 5, 11, 7, 9)   # of CH1 to CH16 (배선표.md 4.2)
AXIS_TO_RING_M = 0.117              # the head's axis to the centre of the ring, as designed
MADE = ("version", "date", "band", "channel", "width_mhz", "surface", "cover")

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Calibration:
    """port:   (B - anchor) / A as measured, divided by the same from the antenna table; complex [ring element 0 - 15].
    anchor: terminal B / terminal A while all antennas of the switch are off, complex. None: unknown.
    Both belong to the channel, not to its conjugate that the card writes (responses.py)."""
    port: np.ndarray
    anchor: complex | None
    element_of_port: tuple = ELEMENT_OF_PORT
    axis_to_ring_m: float = AXIS_TO_RING_M
    made: dict = field(default_factory=dict)    # MADE, and "place": where it was measured
    sha256: str = ""

    def save(self, path):
        missing = [name for name in MADE if name not in self.made]
        if missing:
            raise ValueError(f"a calibration table must say how it was made: {', '.join(missing)}")
        content = io.BytesIO()
        np.savez(content, port=np.asarray(self.port, np.complex64), anchor=np.complex64(self.anchor),
                 element_of_port=np.array(self.element_of_port, np.int8), axis_to_ring_m=self.axis_to_ring_m,
                 made=json.dumps(self.made, ensure_ascii=False))
        Path(path).write_bytes(content.getvalue())

    @classmethod
    def load(cls, path):
        content = Path(path).read_bytes()
        with np.load(io.BytesIO(content), allow_pickle=False) as file:
            table = cls(file["port"].astype(np.complex64), complex(file["anchor"]),
                        tuple(int(element) for element in file["element_of_port"]), float(file["axis_to_ring_m"]),
                        json.loads(str(file["made"])), hashlib.sha256(content).hexdigest())
        if table.port.shape != (16,) or sorted(table.element_of_port) != list(range(16)):
            raise ValueError("a calibration table needs 16 ports and each ring element once")
        if not np.all(np.isfinite(table.port)) or np.min(np.abs(table.port)) == 0:
            raise ValueError("a port constant is zero or not a number")
        return table


# The drawing instead of a measurement: the attenuator of 6 dB in front of terminal B, and cables of equal length.
DESIGN = Calibration(np.full(16, 10 ** (-6 / 20), np.complex64), None)


class Calibrations:
    """All tables of a folder (*.npz)."""

    def __init__(self, folder):
        self._tables = []
        for path in sorted(Path(folder).glob("*.npz")):
            try:
                self._tables.append(Calibration.load(path))
            except (OSError, ValueError, KeyError) as error:
                log.warning("calibration table %s left out: %s", path.name, error)

    def listing(self):
        """For status()["calibration"]."""
        return [{"band": table.made["band"], "channels": [table.made["channel"]], "surface": table.made["surface"],
                 "version": table.made["version"], "sha256": table.sha256} for table in self._tables]

    def choose(self, band, channel, width_mhz, surface):
        """The table to use, and whether it was made under these very conditions. Newer tables win."""
        def misfit(table):
            made = table.made
            return made["surface"] != surface, made["width_mhz"] != width_mhz, abs(made["channel"] - channel)

        same_band = sorted((table for table in self._tables if table.made["band"] == band),
                           key=lambda table: str(table.made["date"]), reverse=True)
        if not same_band:
            return DESIGN, False
        best = min(same_band, key=misfit)
        return best, misfit(best) == (False, False, 0)
