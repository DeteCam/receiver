"""The scan with the wireless part of a real kernel: cards that exist only in memory, access points, and two cameras.

Needs root and five cards that nobody else uses. virtual_radio/run_wifi_tests.sh makes them and names them in
DETECAM_CARDS.
"""
import asyncio
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run_receiver  # noqa: E402
from detecam import monitor, scanner  # noqa: E402
from detecam.capture import CARDS, Channel  # noqa: E402
from detecam.frames import Beacon, text  # noqa: E402
from detecam.receiver import Receiver  # noqa: E402

NAMES = os.environ.get("DETECAM_CARDS", "").split()
OWN_TYPE = b"\x88\xb5"                      # of Ethernet frames for experiments
NARROW = "HT20.* MCS5", """
hw_mode=g
channel=6
"""
WIDE = "VHT80.* MCS5/1", """
hw_mode=a
channel=36
ht_capab=[HT40+]
ieee80211ac=1
vht_oper_chwidth=1
vht_oper_centr_freq_seg0_idx=42
"""


def run(*command):
    done = subprocess.run(command, capture_output=True, text=True)
    assert done.returncode == 0, (command, done.stdout, done.stderr)
    return done.stdout


def interface(card):
    return next((CARDS / card / "device/net").iterdir()).name


def address(name):
    return bytes.fromhex(Path(f"/sys/class/net/{name}/address").read_text().strip().replace(":", ""))


def wait_for(ready, seconds=20):
    ends = time.monotonic() + seconds
    while not ready():
        assert time.monotonic() < ends, "waited too long"
        time.sleep(0.1)


class Network:
    """An access point, and a camera that is connected to it."""

    def __init__(self, folder, name, point_card, camera_card, rate, settings):
        """rate: with which the camera sends, as the kernel writes it in rc_stats."""
        self.point, self.camera = interface(point_card), interface(camera_card)
        run("ip", "link", "set", self.camera, "up")
        config = Path(folder) / f"{name}.conf"
        config.write_text(f"interface={self.point}\ndriver=nl80211\nssid={name}\ncountry_code=KR\nieee80211d=1\n"
                          f"ieee80211n=1\nwmm_enabled=1\n{settings}")
        self._access_point = subprocess.Popen(["hostapd", config], stdout=subprocess.PIPE, text=True)
        said = []
        for line in self._access_point.stdout:
            said.append(line)
            if "AP-ENABLED" in line:
                break
        else:
            raise AssertionError(f"{name} did not start: {''.join(said)}{run('iw', 'reg', 'get')}")
        wait_for(lambda: self._connect(name))
        # Otherwise the kernel stays with whatever rate it is trying when the camera begins to send several frames in
        # one packet: these cards do not tell it how such packets have fared. It takes the new rate at the next
        # connection.
        card = Path("/sys/kernel/debug/ieee80211", camera_card)
        rates = next(card.glob("netdev:*/stations/*/rc_stats")).read_text()
        (card / "rc/fixed_rate_idx").write_text(re.search(rf"^{rate} +(\d+)", rates, re.M)[1])
        run("iw", "dev", self.camera, "disconnect")
        wait_for(lambda: self._connect(name))
        self._over = threading.Event()
        self._talk = threading.Thread(target=self._send, daemon=True)
        self._talk.start()

    def _connect(self, name):
        if "Connected to" in run("iw", "dev", self.camera, "link"):
            return True
        subprocess.run(["iw", "dev", self.camera, "connect", name], capture_output=True)
        time.sleep(1)
        return False

    def _send(self):
        """15 pictures a second in 4 pieces, and a small answer to each."""
        up = address(self.point) + address(self.camera) + OWN_TYPE + bytes(1200)
        down = address(self.camera) + address(self.point) + OWN_TYPE + bytes(60)
        with (socket.socket(socket.AF_PACKET, socket.SOCK_RAW) as camera,
              socket.socket(socket.AF_PACKET, socket.SOCK_RAW) as point):
            camera.bind((self.camera, 0))
            point.bind((self.point, 0))
            while not self._over.wait(1 / 15):
                for _ in range(4):
                    camera.send(up)
                point.send(down)

    def stop(self):
        self._over.set()
        self._talk.join()
        self._access_point.terminate()
        self._access_point.wait()
        self._access_point.stdout.close()


@unittest.skipUnless(len(NAMES) >= 5 and os.geteuid() == 0, "needs virtual Wi-Fi cards, see virtual_radio/")
class Wifi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        run("iw", "reg", "set", monitor.REGION)
        cls.monitor = monitor.Monitor(lambda: CARDS / NAMES[0])
        cls.networks = []
        for name, settings, cards in (("narrow", NARROW, NAMES[1:3]), ("wide", WIDE, NAMES[3:5])):
            cls.networks.append(Network(folder.name, name, *cards, *settings))
            cls.addClassCleanup(cls.networks[-1].stop)

    def test_an_inspection_finds_both_cameras(self):
        """With the whole program, but for the phone and the head."""
        async def inspect(folder):
            instruments, estimator, _ = run_receiver.real_parts(Path(folder))
            receiver = Receiver(instruments, estimator, radio=None)
            receiver.begin("7c0e2f4a", time.time())
            while not receiver.scanned:
                await asyncio.sleep(0.1)
            return {device.address: device for _, device in receiver.inspection.devices.listing()}

        with (tempfile.TemporaryDirectory() as folder, patch.object(monitor, "Monitor", lambda: self.monitor),
              patch.multiple(scanner, LOOK_S=0.4, STAY_S=6.0)):
            found = asyncio.run(inspect(folder))
        narrow, wide = (found[text(address(network.camera))] for network in self.networks)
        self.assertEqual((narrow.band, narrow.channel, narrow.width), ("2.4", 6, "20"))
        self.assertEqual((wide.band, wide.channel, wide.width), ("5", 36, "80"))
        for device in narrow, wide:
            self.assertEqual(device.judged, "camera", device)
            self.assertTrue(device.csi_available, device)
            self.assertAlmostEqual(device.packets_per_s, 60, delta=15)
        points = {text(address(network.point)) for network in self.networks}
        self.assertEqual({device.channel for device in found.values()}, {6, 36})
        self.assertLessEqual(set(found) - {narrow.address, wide.address}, points)
        for point in points & set(found):
            self.assertNotEqual(found[point].judged, "camera")

    def test_beacons(self):
        networks = {}
        with self.monitor as card:
            for channel in (Channel("2.4", 6), Channel("5", 36, "80")):
                self.assertTrue(card.tune(channel))
                time.sleep(0.5)
                networks |= {frame.network: frame for frame in card.read() if isinstance(frame, Beacon)}
        for network, expected in zip(self.networks, (("2.4", 6, "20"), ("5", 36, "80"))):
            heard = networks[address(network.point)]
            self.assertEqual((heard.band, heard.channel, heard.width), expected)

    def test_all_channels_of_a_scan(self):
        """The card must understand how each of them is written. Korea ends the middle of the 5 GHz band at 5725 MHz."""
        narrower = {132: "40+", 136: "40-", 140: "20", 144: None}
        with self.monitor as card:
            for look in sum(scanner.LOOKS.values(), []):
                channel = look
                while channel and not card.tune(channel):
                    channel = channel.narrower
                self.assertEqual(channel and channel.width, narrower.get(look.number, look.width), look)
                if channel:
                    set_to = re.search(r"channel (\d+).*width: (\d+)", run("iw", "dev", monitor.INTERFACE, "info"))
                    self.assertEqual(set_to.groups(), (str(channel.number), channel.width.rstrip("+-")))
            self.assertTrue(card.tune(Channel("5", 36, "160")))

    def test_frees_the_card(self):
        with self.monitor:
            self.assertTrue(Path("/sys/class/net", monitor.INTERFACE).exists())
        self.assertFalse(list((CARDS / NAMES[0] / "device/net").glob("*")))

    def test_radio_that_is_switched_off(self):
        [block] = (CARDS / NAMES[0]).glob("rfkill*/soft")
        block.write_text("1")
        with self.monitor as card:
            self.assertTrue(card.tune(Channel("2.4", 6)))

    def test_contents_stay_in_the_kernel(self):
        with self.monitor as card:
            card.tune(Channel("2.4", 6))
            time.sleep(0.5)
            pieces = [card._socket.recvmsg(4096)[0] for _ in range(20)]
        data = [piece for piece in pieces if piece[piece[2] | piece[3] << 8] & 0x0C == 0x08]
        self.assertTrue(data)
        for piece in data:
            self.assertLessEqual(len(piece), (piece[2] | piece[3] << 8) + monitor.DATA_BYTES)


if __name__ == "__main__":
    unittest.main()
