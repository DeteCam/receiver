"""Cuts messages into fragments that fit into one Bluetooth packet, and puts them together again (contract, section 3).

    header: request number (1 byte), fragment number (2 bytes, high byte first), flags (1 byte)
"""
import math
import struct

HEADER = struct.Struct(">BHB")
LAST, ERROR, ACK = 0x01, 0x02, 0x04
ALERT = 0                           # request number of messages that nobody asked for
LONGEST_VALUE = 512                 # a GATT value cannot be longer, however large the MTU is


class FragmentError(Exception):
    """`number` is the request that the damaged fragment belongs to."""

    def __init__(self, number, message):
        super().__init__(message)
        self.number = number


class TooLarge(FragmentError):
    pass


def longest_fragment(mtu):
    """The 3 bytes that an MTU loses are the ATT header."""
    return min(mtu - 3, LONGEST_VALUE)


def split(number, payload, longest, flags=0):
    room = longest - HEADER.size
    count = max(1, math.ceil(len(payload) / room))
    return [HEADER.pack(number, i, flags | (LAST if i == count - 1 else 0)) + payload[i * room:(i + 1) * room]
            for i in range(count)]


def ack(number):
    return HEADER.pack(number, 0, ACK)


class Joiner:
    """Takes fragments and gives back whole messages. One message at a time: the sender does not mix two."""

    def __init__(self, largest):
        self._largest = largest
        self._number = None         # of the message that is being joined
        self._parts = []
        self._size = 0
        self._dropped = None        # number of a message whose remaining fragments are ignored

    def add(self, fragment):
        """Returns (number, flags, payload) when a message is complete, otherwise None."""
        if len(fragment) < HEADER.size:
            raise FragmentError(ALERT, "a fragment without a header")
        number, index, flags = HEADER.unpack_from(fragment)
        if flags & ACK:
            return number, flags, b""
        if index == 0:
            self._start(number)
        elif number == self._dropped:
            return None
        elif number != self._number or index != len(self._parts):
            self._drop(number)
            raise FragmentError(number, f"fragment {index} came out of turn")
        self._parts.append(fragment[HEADER.size:])
        self._size += len(fragment) - HEADER.size
        if self._size > self._largest:
            self._drop(number)
            raise TooLarge(number, f"more than {self._largest} bytes")
        if not flags & LAST:
            return None
        payload = b"".join(self._parts)
        self._start(None)
        return number, flags, payload

    def _start(self, number):
        self._number, self._parts, self._size, self._dropped = number, [], 0, None

    def _drop(self, number):
        self._start(None)
        self._dropped = number
