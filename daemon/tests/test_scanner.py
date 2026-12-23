"""The way through the channels, in an air that is made up and with a clock that jumps."""
import asyncio
import unittest

from sample_frames import Air, Talk, address

from detecam.capture import CaptureError, Channel
from detecam.frames import Beacon, text
from detecam.scanner import FIVE_GHZ, LOOK_S, STAY_S, USUAL_STAYS, channels_in_use

CAMERA, NETWORK, SERVER, PHONE, OTHER, NEIGHBOUR = map(address, range(1, 7))


def camera(channel=6, width="20", sender=CAMERA, network=NETWORK, **more):
    """Sends pictures to an access point, which confirms them with small frames."""
    return [Talk(sender, network, channel, width, network=network, **more),
            Talk(network, sender, channel, width, network=network, burst=1, length=90, source=SERVER)]


def access_point(channel=6, width="20", network=NETWORK, streams=2, signal=-50):
    return Beacon(network, "2.4" if channel <= 14 else "5", channel, width, streams, signal)


class Scan(unittest.TestCase):
    def scan(self, *arguments, rounds=1, **more):
        """The devices that one scan of this air finds: address -> Device."""
        self.air = Air(*arguments, **more)
        self.scanner = self.air.scanner()
        self.found = {}

        def found(device):
            self.assertEqual(self.found.get(device.address, device).channel, device.channel)
            self.found[device.address] = device

        async def run():
            for _ in range(rounds):
                await self.scanner.scan(found)
        asyncio.run(run())
        return self.found

    def stays(self):
        """The channels that the card has stayed on, as (number, width)."""
        looks = {"2.4": 13, "5": len(FIVE_GHZ)}
        parts = {band: [c for c in self.air.history if c.band == band] for band in looks}
        return [(c.number, c.width) for band in looks for c in parts[band][looks[band]:]]

    def test_camera(self):
        found = self.scan(camera(), [access_point()])
        camera_found = found[text(CAMERA)]
        self.assertEqual((camera_found.band, camera_found.channel, camera_found.width), ("2.4", 6, "20"))
        self.assertEqual(camera_found.judged, "camera")
        self.assertAlmostEqual(camera_found.packets_per_s, 15, delta=0.1)
        self.assertEqual(len(camera_found.features), 25)
        self.assertTrue(camera_found.csi_available)

    def test_access_point_that_passes_on(self):
        found = self.scan(camera(), [access_point()])
        self.assertEqual(set(found), {text(CAMERA), text(NETWORK)})
        self.assertEqual(found[text(NETWORK)].judged, "other")
        self.assertIn("다른 기기의 데이터를 전하는 공유기", found[text(NETWORK)].reasons)

    def test_camera_that_is_a_network_of_its_own(self):
        talks = [Talk(NETWORK, PHONE, 6, network=NETWORK), Talk(PHONE, NETWORK, 6, network=NETWORK, burst=1, length=90)]
        self.assertEqual(self.scan(talks, [access_point(streams=1)])[text(NETWORK)].judged, "camera")
        self.assertEqual(self.scan(talks, [access_point(streams=2)])[text(NETWORK)].judged, "unsure")

    def test_whoever_is_only_spoken_to_is_left_out(self):
        self.assertEqual(set(self.scan(camera()[:1], [access_point()])), {text(CAMERA)})

    def test_old_format_has_no_csi(self):
        found = self.scan(camera(form="b"), [access_point()])
        self.assertFalse(found[text(CAMERA)].csi_available)
        self.assertTrue(found[text(NETWORK)].csi_available)

    def test_rate_is_that_of_the_usual_format(self):
        found = self.scan([*camera(form="ht"), *camera(form="ofdm", rate=4, burst=1, delay=0.03),
                           *camera(form="b", rate=40, burst=1, delay=0.01)], [access_point()])
        self.assertAlmostEqual(found[text(CAMERA)].packets_per_s, 15, delta=0.1)

    def test_wide_channels(self):
        """The look at 2.4 GHz is 20 MHz wide and that at 5 GHz 80 MHz: the beacon tells of wider data."""
        for channel, width in ((6, "40+"), (11, "40-"), (36, "80"), (149, "80"), (100, "160")):
            with self.subTest(channel=channel, width=width):
                found = self.scan(camera(channel, width), [access_point(channel, width)])[text(CAMERA)]
                self.assertEqual((found.channel, found.width), (channel, width))
                self.assertEqual(self.stays(), [(channel, width)])

    def test_narrow_data_on_a_wide_channel(self):
        found = self.scan(camera(36, "20"), [access_point(36, "80")])[text(CAMERA)]
        self.assertEqual((found.channel, found.width), (36, "20"))

    def test_channel_that_is_too_wide_for_the_card(self):
        found = self.scan(camera(36, "80"), [access_point(36, "160")], refused={"160"})
        self.assertEqual(found[text(CAMERA)].width, "80")
        found = self.scan(camera(136, "40-"), [access_point(136, "40-")], refused={"80"})
        self.assertEqual(found[text(CAMERA)].width, "40-")

    def test_channel_that_is_not_allowed(self):
        found = self.scan(camera(12), [], refused={12})
        self.assertFalse(found)
        self.assertNotIn(12, [channel.number for channel in self.air.history])

    def test_band_that_the_card_does_not_take(self):
        """Whoever reads 'no camera' must be able to rely on it."""
        found = []
        with self.assertRaises(CaptureError):
            asyncio.run(Air(camera(), [access_point()], set(FIVE_GHZ)).scanner().scan(found.append))
        self.assertIn(text(CAMERA), [device.address for device in found])

    def test_neighbouring_channels_hear_it_too(self):
        class Leaky(Air):
            def _hears(self, talk):
                return self.tuned.band == "2.4" and abs(self.tuned.number - talk.channel) <= 2
        self.air = Leaky(camera(6), [access_point(6)])
        found = []
        asyncio.run(self.air.scanner().scan(found.append))
        self.assertEqual({device.channel for device in found}, {6})
        self.assertEqual(self.stays(), [(6, "20")])

    def test_strongest_channel_first(self):
        self.scan([*camera(1, signal=-80), *camera(11, sender=OTHER, network=NEIGHBOUR, signal=-40)],
                  [access_point(1), access_point(11, network=NEIGHBOUR)])
        self.assertEqual(self.stays(), [(11, "20"), (1, "20")])

    def test_empty_air(self):
        self.assertFalse(self.scan())
        self.assertEqual(self.stays(), [])

    def test_stimulus(self):
        def with_light(kind):
            air = Air([*camera(), *camera(rate=20, only=(1_798_020_025.0, 1_798_020_030.0))], [access_point()])
            scanner, found = air.scanner(), {}
            scanner.stimulus(kind, 1_798_020_025.0, 1_798_020_029.0)
            asyncio.run(scanner.scan(lambda device: found.update({device.address: device})))
            return found[text(CAMERA)].reasons
        self.assertIn("조명에 반응함", with_light("light"))
        self.assertIn("움직임에 반응함", with_light("motion"))


class Time(unittest.TestCase):
    LOOKS_S = (13 + len(FIVE_GHZ)) * LOOK_S

    def test_time_that_is_left(self):
        air = Air([*camera(1), *camera(6), *camera(36, "80")], [])
        scanner, left = air.scanner(), []

        async def sleep(seconds):
            left.append((air.now, scanner.scan_left_s()))
            await air.sleep(seconds)
        scanner._sleep = sleep
        self.assertEqual(scanner.scan_left_s(), 0)
        for stays, guess in ((3, 2 * USUAL_STAYS), (3, 3)):         # the second round knows how many channels there are
            left.clear()
            begin = air.now
            asyncio.run(scanner.scan(lambda device: None))
            self.assertAlmostEqual(air.now - begin, self.LOOKS_S + stays * STAY_S, delta=1)
            self.assertAlmostEqual(left[0][1], self.LOOKS_S + guess * STAY_S, delta=1)
            for (time_s, left_s), (later_s, then_s) in zip(left, left[1:]):
                self.assertTrue(then_s < left_s or guess != stays, (time_s, left_s, later_s, then_s))
            self.assertEqual(scanner.scan_left_s(), 0)

    def test_measurement_interrupts_it(self):
        air = Air(camera(), [access_point()])
        scanner = air.scanner()

        async def run():
            scan = asyncio.create_task(scanner.scan(lambda device: None))
            for _ in range(200):
                await asyncio.sleep(0)
            self.assertTrue(air.open)
            scan.cancel()
            await asyncio.wait([scan])
        asyncio.run(run())
        self.assertFalse(air.open)
        self.assertEqual(scanner.scan_left_s(), 0)


class ChannelsInUse(unittest.TestCase):
    def test_both_halves_when_networks_differ(self):
        networks = {NETWORK: access_point(6, "40+"), NEIGHBOUR: access_point(6, "40-", NEIGHBOUR)}
        self.assertEqual(channels_in_use("2.4", {}, networks), [Channel("2.4", 6, "40+"), Channel("2.4", 6, "40-")])

    def test_without_a_beacon(self):
        self.assertEqual(channels_in_use("2.4", {(3, None): -60}, {}), [Channel("2.4", 3)])
        self.assertEqual(channels_in_use("5", {(44, None): -60, (165, None): -70}, {}),
                         [Channel("5", 44, "80"), Channel("5", 165)])

    def test_silent_networks_do_not_count(self):
        self.assertEqual(channels_in_use("2.4", {}, {NETWORK: access_point(6)}), [])
        self.assertEqual(channels_in_use("5", {}, {NETWORK: access_point(36, "80")}), [])

    def test_other_band(self):
        self.assertEqual(channels_in_use("5", {}, {NETWORK: access_point(6, "40+")}), [])


if __name__ == "__main__":
    unittest.main()
