"""Makes the wireless card listen to everything on one channel after the other.

VesperCSI (capture.py) uses the same card to measure, so the scanner must have closed the Monitor before that. Both
remove the interfaces that they find on the card and add their own.
"""
import ctypes
import logging
import socket
import struct
import subprocess

from . import frames
from .capture import CaptureError, find_card, switch_on

INTERFACE = "scan0"
REGION = "KR"                               # which channels are allowed
BUFFER = 8 * 1024 * 1024                    # bytes of frames that wait in the kernel until read() takes them
DATA_BYTES, BEACON_BYTES = 32, 1024         # of these frames the program gets: headers, and nothing of the contents
LARGEST = 4096

# Numbers that Python's socket module does not name
SO_ATTACH_FILTER, SO_TIMESTAMPNS = 26, 35
SO_RCVBUFFORCE = 33                         # beyond the limit for ordinary programs
SOL_PACKET, PACKET_AUXDATA, PACKET_STATISTICS = 263, 8, 6
ETH_P_ALL = 3

log = logging.getLogger(__name__)


# For the kernel: lets data frames that carry data, and beacons, through, and cuts off their contents. A is the
# number that it works with, X the length of the radiotap header, where the frame begins.
FILTER = [
    (0x30, 0, 0, 3),                        # A = byte 3
    (0x64, 0, 0, 8),                        # A <<= 8
    (0x07, 0, 0, 0),                        # X = A
    (0x30, 0, 0, 2),                        # A = byte 2
    (0x0C, 0, 0, 0),                        # A += X
    (0x07, 0, 0, 0),                        # X = A
    (0x50, 0, 0, 0),                        # A = the first byte of the frame: its type
    (0x15, 5, 0, 0x80),                     # a beacon? then go on 5 lines below
    (0x54, 0, 0, 0x4C),
    (0x15, 0, 4, 0x08),                     # no data? then go on 4 lines below
    (0x87, 0, 0, 0),                        # A = X
    (0x04, 0, 0, DATA_BYTES),               # A += DATA_BYTES
    (0x16, 0, 0, 0),                        # keep A bytes
    (0x06, 0, 0, BEACON_BYTES),             # keep BEACON_BYTES
    (0x06, 0, 0, 0),                        # keep nothing
]


def attach_filter(listener):
    program = b"".join(struct.pack("HBBI", *line) for line in FILTER)
    memory = ctypes.create_string_buffer(program, len(program))         # must live until setsockopt is over
    listener.setsockopt(socket.SOL_SOCKET, SO_ATTACH_FILTER,
                        struct.pack("HP", len(FILTER), ctypes.addressof(memory)))


class Monitor:
    """Use it as `with monitor:`. Outside of that, the card is free for others."""

    def __init__(self, find=find_card):
        """find(): the card's folder in /sys/class/ieee80211, or None."""
        self._find = find
        self._socket = None
        self._buffer = bytearray(LARGEST)

    def __enter__(self):
        card = self._find()
        if card is None:
            raise CaptureError("no AX210 with the iwlwifi driver")
        try:
            switch_on(card)
            for other in (card / "device/net").glob("*"):
                _run("iw", "dev", other.name, "del")
            _run("iw", "reg", "set", REGION)
            _run("iw", "phy", card.name, "interface", "add", INTERFACE, "type", "monitor")
            _run("ip", "link", "set", INTERFACE, "up")
            self._socket = self._listen()
        except OSError as error:
            self.__exit__()
            raise CaptureError(f"{INTERFACE}: {error}") from None
        return self

    def __exit__(self, *_):
        if self._socket is not None:
            self._socket.close()
            self._socket = None
        try:
            _run("iw", "dev", INTERFACE, "del")
        except OSError as error:
            log.warning("%s", error)

    def _listen(self):
        listener = socket.socket(socket.AF_PACKET, socket.SOCK_RAW | socket.SOCK_NONBLOCK, 0)
        attach_filter(listener)
        listener.setsockopt(socket.SOL_SOCKET, SO_RCVBUFFORCE, BUFFER)
        listener.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMPNS, 1)
        listener.setsockopt(SOL_PACKET, PACKET_AUXDATA, 1)
        listener.bind((INTERFACE, ETH_P_ALL))
        return listener

    def tune(self, channel):
        """Returns False if the card must not or cannot use this channel. Forgets what it has heard before."""
        width = {"20": ["20"], "40+": ["HT40+"], "40-": ["HT40-"]}.get(channel.width)
        if width is None:
            width = [channel.width, str(channel.centre_mhz(int(channel.width)))]
        try:
            _run("iw", "dev", INTERFACE, "set", "freq", str(channel.main_mhz), *width)
        except OSError as error:
            log.debug("%s", error)
            return False
        self.read()
        return True

    def read(self):
        """The Frames and Beacons that have come since the last time."""
        found = []
        while True:
            try:
                size, extras, _, _ = self._socket.recvmsg_into([self._buffer], 256)
            except BlockingIOError:
                return found
            except InterruptedError:
                continue
            except OSError as error:                    # the interface is gone
                raise CaptureError(f"{INTERFACE}: {error}") from None
            time_s, length = _extras(extras, size)
            try:
                frame = frames.read(bytes(self._buffer[:size]), length, time_s)
            except (IndexError, struct.error):          # cut off in the middle of a header
                continue
            if frame is not None:
                found.append(frame)

    def lost(self):
        """Frames that did not fit into the buffer since the last time."""
        return struct.unpack("II", self._socket.getsockopt(SOL_PACKET, PACKET_STATISTICS, 8))[1]


def _extras(extras, size):
    """(time of arrival, length of the whole frame) from what the kernel says beside the frame."""
    time_s, length = 0.0, size
    for level, kind, data in extras:
        if (level, kind) == (socket.SOL_SOCKET, SO_TIMESTAMPNS):
            seconds, nanoseconds = struct.unpack("qq", data)
            time_s = seconds + nanoseconds / 1e9
        elif (level, kind) == (SOL_PACKET, PACKET_AUXDATA):
            length = struct.unpack_from("II", data)[1]
    return time_s, length


def _run(*command):
    done = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise OSError(f"{' '.join(command)}: {done.stderr.strip()}")
