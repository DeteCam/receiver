"""Builds Wi-Fi frames as a monitor interface gives them, and an air full of devices for the scanner."""
import asyncio
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam import frames  # noqa: E402
from detecam.capture import CaptureError  # noqa: E402
from detecam.scanner import Scanner  # noqa: E402

EVERYBODY = b"\xff" * 6
CHECK_SUM = 4


def address(number):
    return bytes([2, 0, 0, 0, 0, number])


# ------------------------------------------------------------ headers

def radiotap(main_mhz=2437, signal=-50, rate=None, ht=None, vht=None, he=None, packet=None, bad=False, chains=2,
             check_sum=False):
    """The fields that mac80211 writes, in its order. rate: Mbit/s. ht: (MCS, 40 MHz?). vht, he: (width, streams)."""
    body, present = bytearray(), 0
    begin = 8 + 4 * chains

    def add(bit, layout, *values, align=1):
        nonlocal present
        while (begin + len(body)) % align:
            body.append(0)
        body.extend(struct.pack("<" + layout, *values))
        present |= 1 << bit

    add(0, "Q", 123456789, align=8)
    add(1, "B", 0x40 * bad | 0x10 * check_sum)
    if rate is not None:
        add(2, "B", int(2 * rate))
    else:
        body.append(0)                                                  # a gap, as in the kernel
    add(3, "HH", main_mhz, 0x00A0 if main_mhz < 3000 else 0x0140, align=2)
    add(5, "b", signal)
    add(14, "H", 0, align=2)
    if ht:
        add(19, "BBB", 0x0F, 1 if ht[1] else 0, ht[0])
    if packet is not None:
        add(20, "IHBB", packet, 0, 0, 0, align=4)
    if vht:
        bandwidth = {20: 0, 40: 1, 80: 4, 160: 11}[vht[0]]
        add(21, "HBB4BBBH", 0x44, 0, bandwidth, 5 << 4 | vht[1], 0, 0, 0, 0, 0, 0, align=2)
    if he:
        add(23, "6H", 0, 0, 0, 0, {20: 0, 40: 1, 80: 2, 160: 3}[he[0]], he[1], align=2)
    words = [present | 1 << 29 | 1 << 31] + [1 << 5 | 1 << 11 | 1 << 29 | 1 << 31] * (chains - 1) + [1 << 5 | 1 << 11]
    words = words[:chains] + [1 << 5 | 1 << 11] if chains else [present]
    for chain in range(chains):
        body.extend(struct.pack("bB", signal, chain))
    return struct.pack("<BBH", 0, 0, begin + len(body)) + struct.pack(f"<{len(words)}I", *words) + bytes(body)


def data_frame(sender, receiver, third, direction, length, several=False, subtype=0x88):
    """direction: "up" to the access point, "down" from it, or "direct". length: with the check sum."""
    control = bytes([subtype, {"up": 0x41, "down": 0x42, "direct": 0x40}[direction]])
    head = control + b"\x2c\x00" + receiver + sender + third + b"\x10\x00" + bytes([0x80 if several else 0, 0])
    return head + bytes(max(0, length - CHECK_SUM - len(head)))


def beacon(network, channel, width="20", streams=1, name=b"net"):
    def element(number, content):
        return bytes([number, len(content)]) + content
    offset = {"20": 0, "40+": 1, "40-": 3}.get(width, 1)
    frame = b"\x80\x00\x00\x00" + EVERYBODY + network + network + b"\x00\x00" + bytes(8) + b"\x64\x00\x11\x04"
    frame += element(0, name) + element(1, b"\x82\x84\x8b\x96")
    if channel <= 14:
        frame += element(3, bytes([channel]))
    frame += element(45, bytes(3) + b"\xff" * streams + bytes(4 - streams) + bytes(19))
    frame += element(61, bytes([channel, offset | 4 * (width != "20")]) + bytes(20))
    if width in ("80", "160"):
        middle = 36 + (channel - 36) // 16 * 16 + 6 if channel < 149 else 155
        used = sum(3 << 2 * i for i in range(streams, 8))
        frame += element(191, bytes(4) + struct.pack("<H", used) + bytes(6))
        frame += element(192, bytes([1, middle, 50 if width == "160" else 0]) + bytes(2))
    return frame


def heard(radio_header, frame, time_s=0.0):
    whole = radio_header + frame
    return frames.read(whole, len(whole), time_s)


# ------------------------------------------------------------ an air

class Talk:
    """One device sends to another all the time: bursts of frames, regularly."""

    def __init__(self, sender, receiver, channel, width="20", rate=15.0, burst=3, length=1200, signal=-50,
                 network=None, source=None, form="ht", only=None, delay=0.0):
        """rate: bursts per second. burst: frames in each, which travel in one packet. only: (start, end)."""
        self.sender, self.receiver, self.network = sender, receiver, network
        self.source = source or sender
        self.channel, self.width, self.signal = channel, width, signal
        self.rate, self.burst, self.length, self.form = rate, burst, length, form
        self.only, self.delay = only, delay


class Air:
    """Plays the Monitor. The time passes only while the scanner sleeps."""

    def __init__(self, talks=(), beacons=(), refused=()):
        """beacons: (frames.Beacon, signal) of each network. refused: widths or channels that the card cannot use."""
        self.now = 1_798_020_000.0
        self.talks, self.beacons, self.refused = talks, beacons, refused
        self.tuned, self.history, self.open = None, [], False
        self._read_until = self.now

    def scanner(self):
        return Scanner(self, clock=self.clock, sleep=self.sleep)

    def clock(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds
        await asyncio.sleep(0)

    def __enter__(self):
        assert not self.open
        self.open = True
        return self

    def __exit__(self, *_):
        self.open = False

    def tune(self, channel):
        assert self.open
        if channel.width in self.refused or channel.number in self.refused:
            return False
        self.tuned, self._read_until = channel, self.now
        self.history.append(channel)
        return True

    def read(self):
        if not self.open:
            raise CaptureError("closed")
        begin, self._read_until = self._read_until, self.now
        found = [b for b in self.beacons if (b.band, b.channel) == (self.tuned.band, self.tuned.number)]
        for talk in self.talks:
            if self._hears(talk):
                found += self._frames(talk, begin, self.now)
        return sorted(found, key=lambda f: getattr(f, "time_s", 0.0))

    def lost(self):
        return 0

    def _hears(self, talk):
        band = "2.4" if talk.channel <= 14 else "5"
        same = (band, talk.channel) == (self.tuned.band, self.tuned.number)
        order = {"20": 0, "40-": 1, "40+": 1, "80": 2, "160": 3}
        fits = talk.width in ("20", self.tuned.width) or order[talk.width] < order[self.tuned.width]
        return same and fits

    def _frames(self, talk, begin, end):
        if talk.only:
            begin, end = max(begin, talk.only[0]), min(end, talk.only[1])
        first, last = np.ceil((begin - talk.delay) * talk.rate), np.ceil((end - talk.delay) * talk.rate)
        bandwidth = {"20": 20, "40+": 40, "40-": 40}.get(talk.width) or int(talk.width)
        for number in np.arange(first, last):
            for i in range(talk.burst):
                time_s = number / talk.rate + talk.delay + 0.0004 * i
                yield frames.Frame(time_s, talk.length, talk.sender, talk.receiver,
                                   talk.source, talk.receiver, talk.network, talk.form, bandwidth, 1,
                                   int(number) % 2 ** 32, talk.signal)
