"""Reads the headers of Wi-Fi frames that a monitor interface has heard: radiotap from the kernel, then IEEE 802.11.

It reads only what everybody can see from outside: who sends to whom, when, how much, and in which format. The contents
are encrypted, and monitor.py leaves them in the kernel.
"""
import functools
import struct
from typing import NamedTuple

SLOW_RATES = (2, 4, 11, 22)                 # of 802.11b, in 500 kbit/s. The card gives no CSI for these packets
BAD = 0x40                                  # radiotap flags: the check sum was wrong
WITH_CHECK_SUM = 0x10                       # ... the last 4 bytes are the check sum
EVERYBODY = 0x01                            # first byte of an address: for a group, or for all

# Where each field of the radiotap header begins and how long it is (include/net/ieee80211_radiotap.h of the kernel)
FLAGS, RATE, CHANNEL, SIGNAL, MCS, AMPDU, VHT, HE = 1, 2, 3, 5, 19, 20, 21, 23
FIELDS = {0: (8, 8), FLAGS: (1, 1), RATE: (1, 1), CHANNEL: (2, 4), 4: (2, 2), SIGNAL: (1, 1), 6: (1, 1), 7: (2, 2),
          8: (2, 2), 9: (2, 2), 10: (1, 1), 11: (1, 1), 12: (1, 1), 13: (1, 1), 14: (2, 2), 15: (2, 2), 16: (1, 1),
          17: (1, 1), 18: (4, 8), MCS: (1, 3), AMPDU: (4, 8), VHT: (2, 12), 22: (8, 12), HE: (2, 12)}
MORE_WORDS = 1 << 31

VHT_MHZ = {0: 20, 1: 40, 4: 80, 11: 160}
HE_MHZ = {0: 20, 1: 40, 2: 80, 3: 160}      # larger numbers are parts of a channel, shared with other devices

# Elements of a beacon
CHANNEL_NUMBER, HT_CAPABILITIES, HT_OPERATION, VHT_CAPABILITIES, VHT_OPERATION = 3, 45, 61, 191, 192


class Frame(NamedTuple):
    """A data frame. Addresses are 6 bytes each."""
    time_s: float                   # of its arrival, Unix time
    length: int                     # bytes on the air: header, contents, and check sum
    sender: bytes                   # whose radio has sent it
    receiver: bytes                 # to whose radio
    source: bytes | None            # who has made it: an access point also passes on what others have made
    destination: bytes | None       # for whom it is. None: the frame does not say it
    network: bytes | None           # address of the access point
    format: str                     # "b", "ofdm", "ht", "vht", or "he"
    bandwidth_mhz: int
    streams: int                    # at once, from several antennas
    packet: int | None              # number of the packet that carried it, if a packet can carry several frames
    signal_dbm: int | None


class Beacon(NamedTuple):
    """An access point says 10 times a second which channel it uses."""
    network: bytes
    band: str                       # "2.4" or "5"
    channel: int                    # its main 20 MHz channel
    width: str                      # as in interfaces.Device
    streams: int                    # how many it can receive at once: the number of its antennas, or fewer
    signal_dbm: int | None


def read(data, length, time_s):
    """Returns a Frame, a Beacon, or None for everything else.

    data: the beginning of what the kernel gives, all headers included. length: of the whole.
    """
    start, *words = _words(data)
    fields = _places(tuple(words))
    flags = data[fields[FLAGS]] if FLAGS in fields else 0
    if flags & BAD or len(data) < start + 24:
        return None
    signal_dbm = struct.unpack_from("b", data, fields[SIGNAL])[0] if SIGNAL in fields else None
    if data[start] == 0x80:
        return _beacon(data, start, fields, signal_dbm)
    if data[start] & 0x4C != 0x08:          # not a data frame, or one without data
        return None
    receiver, sender, third = (data[start + i:start + i + 6] for i in (4, 10, 16))
    if receiver[0] & EVERYBODY:
        return None
    to_network, from_network = data[start + 1] & 1, data[start + 1] & 2
    source, destination, network = sender, receiver, third
    if to_network and from_network:         # between two access points
        network = None
    elif to_network:
        destination, network = third, receiver
    elif from_network:
        source, network = third, sender
    if network is not None and _holds_several(data, start):         # then the third address says nothing
        source, destination = None if from_network else source, None if to_network else destination
    return Frame(time_s, length - start + (0 if flags & WITH_CHECK_SUM else 4), sender, receiver, source, destination,
                 network, *_format(data, fields), signal_dbm)


def _words(data):
    """The length of the radiotap header, and the words that say which fields it has."""
    size, word = struct.unpack_from("<2xHI", data)
    words, at = [word], 8
    while word & MORE_WORDS:
        word, = struct.unpack_from("<I", data, at)
        words.append(word)
        at += 4
    return size, *words


@functools.lru_cache(maxsize=1024)
def _places(words):
    """Field -> its place in the header. Only the first word counts: the others describe single antennas."""
    places, at = {}, 4 + 4 * len(words)
    for bit in range(max(FIELDS) + 1):
        if words[0] >> bit & 1:
            align, size = FIELDS[bit]
            places[bit] = at = -(-at // align) * align
            at += size
    return places


def _format(data, fields):
    """(format, bandwidth_mhz, streams, packet) of the packet."""
    packet = struct.unpack_from("<I", data, fields[AMPDU])[0] if AMPDU in fields else None
    if HE in fields:
        data5, data6 = struct.unpack_from("<HH", data, fields[HE] + 8)
        return "he", HE_MHZ.get(data5 & 0xF, 20), max(1, data6 & 0xF), packet
    if VHT in fields:
        width, first_user = data[fields[VHT] + 3], data[fields[VHT] + 4]
        return "vht", VHT_MHZ.get(width, 20), max(1, first_user & 0xF), packet
    if MCS in fields:
        _, flags, index = data[fields[MCS]:fields[MCS] + 3]
        return "ht", 40 if flags & 3 == 1 else 20, index // 8 + 1, packet
    slow = RATE in fields and data[fields[RATE]] in SLOW_RATES
    return "b" if slow else "ofdm", 20, 1, packet


def _holds_several(data, start):
    """An A-MSDU: several pieces of data in one frame. The addresses of the pieces are encrypted."""
    return data[start] & 0x80 and len(data) > start + 24 and data[start + 24] & 0x80


def _beacon(data, start, fields, signal_dbm):
    elements, at = {}, start + 36
    while at + 2 <= len(data):
        number, size = data[at], data[at + 1]
        elements.setdefault(number, data[at + 2:at + 2 + size])
        at += 2 + size
    main_mhz = struct.unpack_from("<H", data, fields[CHANNEL])[0]
    band, channel = ("2.4", (main_mhz - 2407) // 5) if main_mhz < 3000 else ("5", (main_mhz - 5000) // 5)
    if elements.get(CHANNEL_NUMBER):
        channel = elements[CHANNEL_NUMBER][0]           # on 2.4 GHz the neighbouring channels are heard too
    width = "20"
    if len(operation := elements.get(HT_OPERATION, b"")) >= 2:
        channel = operation[0]
        width = {1: "40+", 3: "40-"}.get(operation[1] & 3, "20")
    if len(operation := elements.get(VHT_OPERATION, b"")) >= 3 and operation[0]:
        width = "160" if operation[0] == 2 or abs(operation[2] - operation[1]) == 8 and operation[2] else "80"
    return Beacon(data[start + 16:start + 22], band, channel, width, _streams(elements), signal_dbm)


def _streams(elements):
    streams = 1
    if len(known := elements.get(HT_CAPABILITIES, b"")) >= 7:
        streams = max(streams, sum(1 for rates in known[3:7] if rates))
    if len(known := elements.get(VHT_CAPABILITIES, b"")) >= 6:
        rates, = struct.unpack_from("<H", known, 4)
        streams = max(streams, sum(1 for i in range(8) if rates >> 2 * i & 3 != 3))
    return streams


def text(address):
    return address.hex(":")
