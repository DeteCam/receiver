"""Asks the kernel who is connected to a Bluetooth adapter, and how.

BlueZ only tells that a device has connected. A phone has connected to us, and over Bluetooth Low Energy. The computer
itself connects to its mouse, and earphones or a laptop on the Bluetooth network use classic Bluetooth.
"""
import errno
import fcntl
import socket
import struct

FAMILY, PROTOCOL = 31, 1                    # AF_BLUETOOTH, BTPROTO_HCI: not every Python has names for them
LIST_LINKS = 0x800448D4                     # HCIGETCONNLIST, which anybody may ask
HEADER = struct.Struct("<HH")               # struct hci_conn_list_req
LINK = struct.Struct("<H6sBBHI")            # struct hci_conn_info: number, address, type, outgoing, state, mode
LOW_ENERGY = 0x80
MOST = 32


def links(adapter):
    """The addresses of the phones on this adapter ("hci0", or its D-Bus path), and the number of other connections."""
    answer = bytearray(HEADER.pack(int(adapter.rpartition("hci")[2]), MOST) + bytes(LINK.size * MOST))
    with socket.socket(FAMILY, socket.SOCK_RAW, PROTOCOL) as kernel:
        try:
            fcntl.ioctl(kernel, LIST_LINKS, answer)
        except OSError as error:
            if error.errno != errno.ENODEV:
                raise
            return set(), 0                 # the adapter has gone, and its connections with it
    phones, others = set(), 0
    _, number = HEADER.unpack_from(answer)
    for n in range(number):
        _, address, kind, outgoing, _, _ = LINK.unpack_from(answer, HEADER.size + n * LINK.size)
        if kind == LOW_ENERGY and not outgoing:
            phones.add(address[::-1].hex(":").upper())
        else:
            others += 1
    return phones, others
