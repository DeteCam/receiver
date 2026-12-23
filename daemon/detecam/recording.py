"""The file that a measurement leaves behind, one for each spot (재는_순서와_기록_파일.md, section 6).

It keeps what the card gave, with the card's order of rows and its flipped signs, so that old recordings can be
calculated again when a rule of the calculation changes. The address of the device is not in it, only its number.
"""
import json
from dataclasses import dataclass, fields

import numpy as np

POSES_DEG = (-40, 0, 40)
STATES = 17                     # of the switch: 0 = all antennas off, 1 to 16 = CH1 to CH16
UNKNOWN = -1                    # state of a packet that came too close to a change of the switch


@dataclass
class Recording:
    csi: np.ndarray             # complex64 [packet, row, stream, subcarrier]
    freq_hz: np.ndarray         # [subcarrier]
    rssi: np.ndarray            # [packet, terminal of the card], dBm
    gain: np.ndarray            # [packet, terminal of the card, (analogue, digital)], quarters of a dB
    t_host: np.ndarray          # [packet], when the program got it (Unix time)
    t_card: np.ndarray          # [packet], the card's clock in microseconds
    source: np.ndarray          # [packet], place in meta["targets"]; 1 only in a calibration with two transmitters
    pose: np.ndarray            # [packet], place in POSES_DEG
    state: np.ndarray           # [packet], 0 to 16 or UNKNOWN
    angle: np.ndarray           # [pose, state, (mean, lowest, highest)], degrees; NaN where the sensor gave nothing
    switch_log: np.ndarray      # [change, (time, pose, state)], on the clock of t_host
    short: np.ndarray           # [n, (pose, state)] with too few packets
    meta: dict

    def save(self, path):
        arrays = {field.name: getattr(self, field.name) for field in fields(self) if field.name != "meta"}
        with open(path, "wb") as file:
            np.savez(file, meta=json.dumps(self.meta, ensure_ascii=False), **arrays)

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as file:
            arrays = {name: file[name] for name in file.files if name != "meta"}
            return cls(meta=json.loads(str(file["meta"])), **arrays)
