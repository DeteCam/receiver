"""Reads the file that VesperCSI writes: a 272-byte header and the CSI of one packet, over and over.

    records, skipped = read_file("capture.csi")
    records[0].csi[row, stream, subcarrier]

The layout is `vespercsi_csi_header_t` in VesperCSI's include/vespercsi/csi/types.h. The microsecond clock lies in a gap of
that struct; in public FeitCSI recordings it runs in step with the 320 MHz clock at byte 8.
"""
import struct
from dataclasses import dataclass

import numpy as np

#                       size  ftm host    rx tx sub-  rssi  mac    us rate
#                                               carr. 1 2            _n_flags
HEADER = struct.Struct("<I 4x I   Q   26x B  B  4x I 4x I I  6s 14x I  I 176x")
FORMATS = ("CCK", "legacy", "HT", "VHT", "HE", "EHT")       # bits 8..10 of rate_n_flags
BYTES_PER_VALUE = 4                                         # int16 I, int16 Q
MAX_SUBCARRIERS = 4096                                      # far above the 1992 of a 160 MHz packet


@dataclass(frozen=True)
class CsiRecord:
    card_time_us: int           # when the packet arrived, on the card's 32-bit clock (starts over every 71.6 minutes)
    host_time_s: float          # when VesperCSI got the record, in Unix time; later than the packet, and 0 in old files
    source: str                 # address of the sender, "aa:bb:cc:dd:ee:ff"
    rssi_dbm: tuple             # as the card reports the two levels; which row each belongs to is not known
    frame_format: str
    bandwidth_mhz: int
    csi: np.ndarray             # complex64 [row, stream, subcarrier]; the row order is the card's, not the port order


def read_file(path):
    with open(path, "rb") as file:
        return parse(file.read())


def parse(data):
    """Returns the records and the number of bytes that belong to none (a cut-off end, or damage in the middle)."""
    records, skipped, start = [], 0, 0
    while start < len(data):
        end = _record_end(data, start)
        if end is None or _is_cut_off(data, start, end):
            # Nothing marks the beginning of a record, so look for the next one byte by byte.
            start += 1
            skipped += 1
        else:
            records.append(_decode(data, start))
            start = end
    return records, skipped


def _is_cut_off(data, start, end):
    """Does another record begin inside this one? So it is when a recording broke off and the next went to the same file."""
    if end == len(data) or _record_end(data, end) is not None:
        return False
    return any(_record_end(data, inside) is not None for inside in range(start + 1, end))


def _record_end(data, start):
    """Where the record that begins at `start` ends, or None if no whole record begins there."""
    if start + HEADER.size > len(data):
        return None
    size, _, _, rows, streams, subcarriers, *_ = HEADER.unpack_from(data, start)
    if not (1 <= rows <= 2 and 1 <= streams <= 2 and 1 <= subcarriers <= MAX_SUBCARRIERS):
        return None
    if size != BYTES_PER_VALUE * rows * streams * subcarriers:
        return None
    end = start + HEADER.size + size
    return end if end <= len(data) else None


def _decode(data, start):
    size, _, host_us, rows, streams, subcarriers, rssi_1, rssi_2, mac, card_us, rate = HEADER.unpack_from(data, start)
    parts = np.frombuffer(data, "<i2", size // 2, start + HEADER.size).astype(np.float32)
    frame_format = rate >> 8 & 7
    return CsiRecord(
        card_time_us=card_us,
        host_time_s=host_us / 1e6,
        source=mac.hex(":"),
        rssi_dbm=(-rssi_1, -rssi_2),
        frame_format=FORMATS[frame_format] if frame_format < len(FORMATS) else "unknown",
        bandwidth_mhz=20 << (rate >> 11 & 7),
        csi=(parts[0::2] + 1j * parts[1::2]).reshape(rows, streams, subcarriers),
    )
