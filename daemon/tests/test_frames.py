"""The headers of Wi-Fi frames, and the filter that the kernel runs on them."""
import os
import socket
import struct
import unittest

from sample_frames import EVERYBODY, address, beacon, data_frame, heard, radiotap

from detecam import frames, monitor

CAMERA, NETWORK, SERVER, PHONE = map(address, (1, 2, 3, 4))


class Data(unittest.TestCase):
    def test_up(self):
        frame = heard(radiotap(ht=(7, False), packet=9), data_frame(CAMERA, NETWORK, SERVER, "up", 1234), 5.5)
        self.assertEqual(frame, frames.Frame(5.5, 1234, CAMERA, NETWORK, CAMERA, SERVER, NETWORK, "ht", 20, 1, 9, -50))

    def test_down(self):
        frame = heard(radiotap(5180, vht=(80, 2)), data_frame(NETWORK, PHONE, SERVER, "down", 200))
        self.assertEqual((frame.sender, frame.receiver, frame.source, frame.destination, frame.network),
                         (NETWORK, PHONE, SERVER, PHONE, NETWORK))
        self.assertEqual((frame.format, frame.bandwidth_mhz, frame.streams, frame.packet), ("vht", 80, 2, None))

    def test_direct(self):
        frame = heard(radiotap(rate=54), data_frame(CAMERA, PHONE, NETWORK, "direct", 200))
        self.assertEqual((frame.source, frame.destination, frame.network), (CAMERA, PHONE, NETWORK))

    def test_formats(self):
        for header, expected in ((radiotap(rate=1), ("b", 20, 1)), (radiotap(rate=5.5), ("b", 20, 1)),
                                 (radiotap(rate=6), ("ofdm", 20, 1)), (radiotap(ht=(15, True)), ("ht", 40, 2)),
                                 (radiotap(he=(20, 1)), ("he", 20, 1)), (radiotap(he=(160, 2)), ("he", 160, 2)),
                                 (radiotap(chains=0, vht=(40, 1)), ("vht", 40, 1))):
            frame = heard(header, data_frame(CAMERA, NETWORK, SERVER, "up", 500))
            self.assertEqual((frame.format, frame.bandwidth_mhz, frame.streams), expected)

    def test_length_has_the_check_sum(self):
        for check_sum in (False, True):
            frame = data_frame(CAMERA, NETWORK, SERVER, "up", 500) + bytes(4 * check_sum)
            self.assertEqual(heard(radiotap(rate=6, check_sum=check_sum), frame).length, 500)

    def test_addresses_of_joined_data_are_not_visible(self):
        up = heard(radiotap(rate=6), data_frame(CAMERA, NETWORK, NETWORK, "up", 3000, several=True))
        down = heard(radiotap(rate=6), data_frame(NETWORK, PHONE, NETWORK, "down", 3000, several=True))
        self.assertEqual((up.source, up.destination), (CAMERA, None))
        self.assertEqual((down.source, down.destination), (None, PHONE))

    def test_left_out(self):
        good = data_frame(CAMERA, NETWORK, SERVER, "up", 500)
        self.assertIsNone(heard(radiotap(rate=6, bad=True), good))
        self.assertIsNone(heard(radiotap(rate=6), data_frame(CAMERA, NETWORK, SERVER, "up", 30, subtype=0xC8)))
        self.assertIsNone(heard(radiotap(rate=6), data_frame(NETWORK, EVERYBODY, SERVER, "down", 300)))
        self.assertIsNone(heard(radiotap(rate=6), b"\xd4\x00\x00\x00" + CAMERA))        # an acknowledgement


class Networks(unittest.TestCase):
    def test_widths(self):
        for channel, main_mhz, width in ((6, 2437, "20"), (6, 2437, "40+"), (11, 2462, "40-"), (36, 5180, "40+"),
                                         (44, 5220, "80"), (149, 5745, "80"), (36, 5180, "160")):
            found = heard(radiotap(main_mhz, rate=6), beacon(NETWORK, channel, width, streams=2))
            band = "2.4" if channel <= 14 else "5"
            self.assertEqual(found, frames.Beacon(NETWORK, band, channel, width, 2, -50))

    def test_heard_from_a_neighbouring_channel(self):
        self.assertEqual(heard(radiotap(2432, rate=1), beacon(NETWORK, 6)).channel, 6)

    def test_cut_off(self):
        whole = radiotap(rate=6) + beacon(NETWORK, 6, "40+", name=b"n" * 32)
        for size in range(len(whole)):
            try:
                frames.read(whole[:size], len(whole), 0.0)
            except (IndexError, struct.error):          # monitor.py leaves such a frame out
                pass


class Filter(unittest.TestCase):
    """The kernel runs the same filter on every kind of socket."""

    def through(self, content):
        ours, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK)
        with ours, theirs:
            monitor.attach_filter(ours)
            theirs.send(content)
            try:
                return ours.recv(4096)
            except BlockingIOError:
                return None

    def test_contents_stay_in_the_kernel(self):
        secret = os.urandom(1000)
        for chains in (0, 1, 2):
            header = radiotap(ht=(7, False), packet=1, chains=chains)
            frame = data_frame(CAMERA, NETWORK, SERVER, "up", 30)
            got = self.through(header + frame + secret)
            self.assertEqual(got, (header + frame + secret)[:len(header) + monitor.DATA_BYTES])
            self.assertEqual(frames.read(got, 1500, 0.0).sender, CAMERA)

    def test_beacons_come_whole(self):
        whole = radiotap(5180, rate=6) + beacon(NETWORK, 36, "80")
        self.assertEqual(self.through(whole), whole)

    def test_everything_else_is_kept_out(self):
        for frame in (b"\xd4\x00\x00\x00" + CAMERA, b"\x84\x00\x00\x00" + NETWORK + CAMERA + bytes(4),
                      data_frame(CAMERA, NETWORK, SERVER, "up", 30, subtype=0xC8),
                      data_frame(CAMERA, NETWORK, SERVER, "up", 30, subtype=0x48)):
            self.assertIsNone(self.through(radiotap(rate=6) + frame))
        self.assertIsNone(self.through(b"\x00\x00"))


if __name__ == "__main__":
    unittest.main()
