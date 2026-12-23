"""Reads the file that VesperCSI writes: a 272-byte header and the CSI of one packet, over and over.

    records, skipped = read_file("capture.csi")
    records[0].csi[row, stream, subcarrier]

The layout is `vespercsi_csi_header_t` in VesperCSI's include/vespercsi/csi/types.h. The microsecond clock lies in a gap
of that struct; in public FeitCSI recordings it runs in step with the 320 MHz clock at byte 8. The gains lie in another
gap. We found them by comparing our own recordings (첫_관문_시험_결과.md, section 3); a different firmware may place
them elsewhere.
"""
import struct
from dataclasses import dataclass

import numpy as np

#                       size  ftm host    rx tx sub-  rssi  mac    us rate      gain: analogue, digital
#                                               carr. 0 1            _n_flags        0 1     0 1
HEADER = struct.Struct("<I 4x I   Q   26x B  B  4x I 4x I I  6s 14x I  I 164x   2h      2h 4x")
FORMATS = ("CCK", "legacy", "HT", "VHT", "HE", "EHT")       # bits 8..10 of rate_n_flags
BYTES_PER_VALUE = 4                                         # int16 I, int16 Q
MAX_SUBCARRIERS = 4096                                      # far above the 1992 of a 160 MHz packet


@dataclass(frozen=True)
class CsiRecord:
    card_time_us: int           # when the packet arrived, on the card's 32-bit clock (starts over every 71.6 minutes)
    host_time_s: float          # when VesperCSI got the record, in Unix time; later than the packet, and 0 in old files
    source: str                 # address of the sender, "aa:bb:cc:dd:ee:ff"
    rssi_dbm: tuple             # of terminal 0 and terminal 1
    frame_format: str
    bandwidth_mhz: int
    csi: np.ndarray             # complex64 [row, stream, subcarrier]; the row of the stronger terminal comes first
    gain: tuple                 # ((analogue, digital) of terminal 0, of terminal 1), in quarters of a dB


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
    """Does another record begin inside this one? So it is when a recording broke off and the next went to the same
    file."""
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
    (size, _, host_us, rows, streams, subcarriers, rssi_0, rssi_1, mac, card_us, rate,
     analogue_0, analogue_1, *digital) = HEADER.unpack_from(data, start)
    digital_0, digital_1 = (value - 1024 if value >= 512 else value for value in digital)       # signed, of 10 bits
    parts = np.frombuffer(data, "<i2", size // 2, start + HEADER.size).astype(np.float32)
    frame_format = rate >> 8 & 7
    return CsiRecord(
        card_time_us=card_us,
        host_time_s=host_us / 1e6,
        source=mac.hex(":"),
        rssi_dbm=(-rssi_0, -rssi_1),
        frame_format=FORMATS[frame_format] if frame_format < len(FORMATS) else "unknown",
        bandwidth_mhz=20 << (rate >> 11 & 7),
        csi=(parts[0::2] + 1j * parts[1::2]).reshape(rows, streams, subcarriers),
        gain=((analogue_0, digital_0), (analogue_1, digital_1)),
    )
