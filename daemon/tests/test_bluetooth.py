"""The fake receiver as a program of its own, and a phone that reaches it through BlueZ and a second Bluetooth adapter.

Needs root, a running bluetoothd, and adapters that nobody else uses. virtual_radio/run_bluetooth_tests.sh makes such
adapters and names them in DETECAM_ADAPTERS: the receiver's first, then that of the phone. Two tests need two more.
"""
import asyncio
import base64
import contextlib
import hashlib
import os
import random
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import app
from bluez_phone import BluezError, BluezPhone
from dbus_fast import Variant
from phone import Phone, Refused
from sample_room import Placed

from detecam.bluetooth import PENALTY_S, BluetoothServer

ADAPTERS = os.environ.get("DETECAM_ADAPTERS", "").split()
DAEMON = Path(__file__).resolve().parent.parent
SCENARIO = DAEMON / "scenarios" / "숙소_카메라_한_대.json"
SERIAL, PIN = "DC-01", "482913"
HEAR_S = 30                             # longest wait for the receiver to be on the air; usually it takes one second


class Program:
    """run_receiver.py --fake"""

    def __init__(self, folder, speed):
        self._folder, self._speed, self._process = folder, speed, None
        self.log = Path(folder) / "log.txt"

    async def start(self):
        with open(self.log, "ab") as log:
            started = log.tell()
            self._process = await asyncio.create_subprocess_exec(
                sys.executable, DAEMON / "run_receiver.py", "--fake", SCENARIO, "--speed", str(self._speed),
                "--serial", SERIAL, "--pin", PIN, "--data", self._folder, "--adapter", ADAPTERS[0],
                stdout=log, stderr=log)
        async with asyncio.timeout(20):
            while b" ready on " not in self.log.read_bytes()[started:]:
                assert self._process.returncode is None, self.log.read_text()
                await asyncio.sleep(0.05)

    async def ended(self):
        return await asyncio.wait_for(self._process.wait(), 15)

    async def stop(self):
        with contextlib.suppress(ProcessLookupError):
            self._process.send_signal(signal.SIGTERM)
        await self.ended()


@unittest.skipUnless(len(ADAPTERS) >= 2, "no adapters named in DETECAM_ADAPTERS")
class OverTheAir(unittest.IsolatedAsyncioTestCase):
    speed = 20

    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        asyncio.get_running_loop().set_debug(False)         # it is slow, and the virtual machine is slow already
        self.program = Program(folder.name, self.speed)
        await self.program.start()
        self.addAsyncCleanup(self.program.stop)
        self.link = await self.new_phone()

    async def new_phone(self, adapter=1, name=f"DeteCam {SERIAL}", **options):
        link = BluezPhone(ADAPTERS[adapter], name, **options)
        await link.start()
        self.addAsyncCleanup(link.stop)
        return link

    async def connect(self, pin=PIN):
        """What the app does each time: look for the receiver, connect, pair if that has not been done, subscribe.

        And once more if that fails. BlueZ 5.72 loses a connection when a paired phone encrypts it before BlueZ has
        looked at it ("setsockopt(BT_SECURITY): Invalid argument" in its log). It then ends by itself after 4 s.
        """
        for _ in range(3):
            self.assertTrue(await self.link.hears(HEAR_S), "the receiver is not on the air")
            with contextlib.suppress(BluezError):
                await self.link.connect()
                await self.link.subscribe()
                return Phone(self.link, pin)
        self.fail("no connection in three attempts")

    async def until_it_advertises(self):
        while (await self.link.on_the_air(ADAPTERS[0]))[0] == 0:
            await asyncio.sleep(0.05)

    def said(self, text):
        return self.program.log.read_text().count(text)


class Pairing(OverTheAir):
    async def test_without_pairing_nothing_gets_in_or_out(self):
        await self.link.stop()
        stranger = await self.new_phone(agrees=False)
        for attempt in (lambda: stranger.write(b"\x01\x00\x00\x01{}", kind="request"), stranger.subscribe):
            asked = stranger.agent.asked
            self.assertTrue(await stranger.hears(HEAR_S))
            with self.assertRaises(BluezError):
                await stranger.connect()                    # BlueZ may ask for the pairing already here
                await attempt()
            self.assertGreater(stranger.agent.asked, asked)
            await stranger.switch(False)
            await stranger.switch(True)
        self.assertEqual(self.said("refused"), 0)           # the program has not even seen the request

    async def test_pairing_is_needed_once(self):
        phone = await self.connect()
        self.assertEqual((await phone.ask("GET", "/api/v1/status"))["serial"], SERIAL)
        self.assertEqual(self.link.pairings, 1)
        await self.program.stop()                           # the pairing outlives the program, the connection does not
        await self.program.start()
        await phone.gone()
        phone = await self.connect()
        self.assertEqual((await phone.ask("GET", "/api/v1/status"))["serial"], SERIAL)
        self.assertEqual(self.link.pairings, 1)

    async def test_a_phone_that_has_forgotten_the_receiver_pairs_again(self):
        await self.connect()
        await self.link.stop()
        self.link = await self.new_phone()
        phone = await self.connect()
        self.assertEqual((await phone.ask("GET", "/api/v1/status"))["serial"], SERIAL)

    @unittest.skipUnless(len(ADAPTERS) >= 4, "needs four adapters")
    async def test_a_phone_that_hides_its_address(self):
        """The kernel and BlueZ learn the true address in the middle of the connection. The program must not lose it."""
        self.link = await self.new_phone(adapter=3, hides=True)     # an adapter that the receiver has not met before
        for _ in range(2):
            phone = await self.connect()
            for _ in range(3):
                await phone.ask("GET", "/api/v1/status")
                await asyncio.sleep(1)                      # the program looks who is here
            await self.link.switch(False)
            await phone.gone()
            await self.link.switch(True)
        self.assertEqual(self.link.pairings, 1)
        self.assertEqual(self.said("a phone has connected"), 2)
        self.assertEqual(self.said("a device that is not a phone has connected"), 0)

    async def test_a_wrong_number_ends_the_connection_and_the_advertising(self):
        phone = await self.connect(pin="000000")
        with self.assertRaises(Refused) as refused:
            await phone.ask("GET", "/api/v1/status")
        self.assertEqual(refused.exception.name, "bad_pin")
        begun = time.monotonic()
        await phone.gone()
        await self.until_it_advertises()
        self.assertGreater(time.monotonic() - begun, PENALTY_S)
        self.assertTrue(await self.link.hears(HEAR_S))


class Traffic(OverTheAir):
    async def test_large_requests_and_answers_arrive_whole(self):
        phone = await self.connect()
        content = random.Random(1).randbytes(100_000)
        sha256 = hashlib.sha256(content).hexdigest()
        model = {"version": "1", "sha256": sha256, "data": base64.b64encode(content).decode()}
        await phone.ask("PUT", "/api/v1/model", model, timeout=60)
        self.assertEqual((await phone.ask("GET", "/api/v1/status"))["model"], {"version": "1", "sha256": sha256})
        for size in (0, 1, 500, 10_000, 63_000):
            answer = await phone.ask("POST", "/test/v1/echo", {"data": "", "answer_bytes": size}, timeout=60)
            self.assertEqual(len(answer["data"]), size)

    async def test_coming_back_twenty_times(self):
        phone = await self.connect()
        for _ in range(20):
            await phone.ask("GET", "/api/v1/status")
            await self.link.switch(False)
            await phone.gone()
            await self.link.switch(True)
            phone = await self.connect()
        self.assertEqual(self.link.pairings, 1)
        self.assertGreaterEqual(self.said("a phone has connected"), 21)


class OnePhoneAtATime(unittest.IsolatedAsyncioTestCase):
    """With a BlueZ that only takes notes, because the virtual adapters mix up two connections to one receiver."""

    def setUp(self):
        self.sent_away = []
        self.server = BluetoothServer("DeteCam", lambda send, hang_up: Mock(), "hci0")
        self.server._call = self.call
        self.kernel = set()                                 # addresses of the phones that are really here
        links = patch("detecam.bluetooth.links", lambda adapter: (self.kernel, 1))
        links.start()
        self.addCleanup(links.stop)

    async def call(self, member, signature, body, interface, path=None, destination=None):
        if member == "Disconnect":
            name = path.rpartition("_")[2]
            self.sent_away.append(name)
            self.phone(name, False)

    def phone(self, name, connected):
        (self.kernel.add if connected else self.kernel.discard)(name)
        self.device(name, connected)

    def device(self, name, connected, address=None):
        """BlueZ tells about a device."""
        self.server._device_is(f"/org/bluez/hci0/dev_{name}",
                               {"Address": Variant("s", address or name), "Connected": Variant("b", connected)})

    def write(self, name):
        self.server._written(b"fragment", {"device": Variant("o", f"/org/bluez/hci0/dev_{name}")})

    async def test_a_second_phone_is_sent_away(self):
        self.phone("A", True)
        session = self.server.session
        self.phone("B", True)
        await asyncio.sleep(0.01)
        self.assertEqual(self.sent_away, ["B"])
        self.assertIs(self.server.session, session)
        self.phone("A", False)
        session.closed.assert_called_once_with()
        self.phone("B", True)
        self.assertIsNotNone(self.server.session)

    async def test_nobody_gets_in_while_measuring(self):
        self.phone("A", True)
        await self.server.off()
        self.assertEqual(self.sent_away, ["A"])
        self.phone("A", True)
        await asyncio.sleep(0.01)
        self.assertEqual(self.sent_away, ["A", "A"])
        await self.server.on()
        self.phone("A", True)
        self.assertIsNotNone(self.server.session)

    async def test_other_devices_of_the_computer_are_left_alone(self):
        self.device("mouse", True)
        self.assertIsNone(self.server.session)
        self.phone("A", True)
        self.assertIsNotNone(self.server.session)
        with self.assertLogs("detecam.bluetooth", "WARNING"):
            await self.server.off()
        self.assertEqual(self.sent_away, ["A"])

    async def test_a_phone_that_is_also_here_over_classic_bluetooth(self):
        """BlueZ calls it connected all the time."""
        self.device("A", True)
        self.assertIsNone(self.server.session)
        self.look_twice(kernel={"A"})
        first = self.server.session
        self.assertIsNotNone(first)
        self.look_twice(kernel=set())
        first.closed.assert_called_once_with()
        self.kernel = {"A"}
        self.write("A")                                     # sooner than the next look
        self.server.session.receive.assert_called_once()

    async def test_a_phone_that_bluez_does_not_know_again(self):
        """It hides its address until it pairs. Then BlueZ has two paths for one phone, and mixes them up."""
        self.device("before", False, address="A")
        self.kernel = {"B"}
        self.device("hidden", True, address="B")
        session = self.server.session
        self.kernel = {"A"}                                 # the kernel knows the true address already, BlueZ does not
        self.server._look()
        self.write("hidden")
        self.device("hidden", True, address="A")
        self.look_twice(kernel={"A"})
        self.write("before")
        self.assertEqual(session.receive.call_count, 2)
        await asyncio.sleep(0.01)
        self.assertEqual(self.sent_away, [])
        session.closed.assert_not_called()
        self.look_twice(kernel=set())
        session.closed.assert_called_once_with()

    def look_twice(self, kernel):
        self.kernel = kernel
        self.server._look()
        self.server._look()


class OnAComputerInUse(OverTheAir):
    """The fake receiver may run on a laptop that somebody works with."""

    @unittest.skipUnless(len(ADAPTERS) >= 4, "needs four adapters")
    async def test_its_mouse_stays_connected(self):
        mouse = await self.connect_accessory(0, "Mouse", 2)
        # A virtual adapter tells the other end its own number of a connection. So the phone needs one more as well.
        await self.connect_accessory(1, "Watch", 3)
        placed = Placed()
        phone, camera = await app.begin(self.connect, placed.lodging())
        await phone.ask("POST", "/api/v1/spots", placed.spot(1, (0.6, 0.6, 0.95), 45.0))
        await phone.ask("POST", "/api/v1/measure", {"measure_id": 1, "spot": 1, "device_id": camera}, confirm=True)
        await phone.gone()
        phone = await self.connect()
        self.assertEqual((await phone.ask("GET", "/api/v1/measure/1"))["spot"], 1)
        self.assertEqual((await mouse.on_the_air(ADAPTERS[0]))[1], 2)
        self.assertEqual(self.said("a device that is not a phone has connected"), 1)

    async def connect_accessory(self, computer, name, accessory):
        """Has a computer or phone connect to a gadget of its own. Returns its end of the connection."""
        gadget = BluetoothServer(name, lambda send, hang_up: Mock(), ADAPTERS[accessory])
        serving = asyncio.create_task(gadget.serve())
        self.addCleanup(serving.cancel)
        link = await self.new_phone(computer, name)
        self.assertTrue(await link.hears(HEAR_S))
        await link.connect()
        return link

    async def test_its_settings_come_back(self):
        self.assertEqual(await self.settings(), [f"DeteCam {SERIAL}", True, 0])
        await self.program.stop()
        usual = await self.settings()
        self.assertNotIn("DeteCam", usual[0])
        await self.program.start()
        await self.program.stop()
        self.assertEqual(await self.settings(), usual)

    async def settings(self):
        return [await self.link.setting(name, ADAPTERS[0]) for name in ("Alias", "Pairable", "PairableTimeout")]


class Inspection(OverTheAir):
    async def test_from_the_first_spot_to_stop(self):
        result, chosen, following = await app.follow(self.connect, Placed(30.0, (3.0, -1.5, -1.3)))
        self.assertEqual(result["advice"], "stop")
        self.assertEqual(following["spots_measured"], 4)
        self.assertEqual(len(chosen), 2)
        self.assertEqual(self.said("a phone has connected"), 5)

    async def test_the_end(self):
        phone = await self.connect()
        self.assertEqual(await phone.ask("POST", "/api/v1/power", {"action": "shutdown"}), {"off_after_s": 30})
        await phone.gone()
        self.assertEqual(await self.program.ended(), 0)


class WhileMeasuring(OverTheAir):
    speed = 2                           # a measurement takes 4 s

    async def test_nothing_is_on_the_air(self):
        placed = Placed()
        phone, camera = await app.begin(self.connect, placed.lodging())
        await phone.ask("POST", "/api/v1/spots", placed.spot(1, (0.6, 0.6, 0.95), 45.0))
        await phone.ask("POST", "/api/v1/measure", {"measure_id": 1, "spot": 1, "device_id": camera}, confirm=True)
        await phone.gone()
        begun = time.monotonic()
        self.assertFalse(await self.link.hears(1))
        await self.until_it_advertises()
        self.assertGreater(time.monotonic() - begun, 3)         # the recording takes 4 s
        phone = await self.connect()
        self.assertIn((await phone.ask("GET", "/api/v1/measure/1"))["state"], ("computing", "done"))


if __name__ == "__main__":
    unittest.main()
