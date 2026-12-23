"""Finds the Wi-Fi devices of the neighbourhood and tells which of them look like cameras.

Each round takes one band after the other, in two parts. First a short look at every channel shows where somebody
talks. Then the card stays on each of these channels for as long as the classifier needs. The channel with the
strongest sender comes first, because that one is likely to be in this room.
"""
import asyncio
import logging
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np

from . import neighbours  # noqa: F401  (finds camera_judge)
from .capture import CaptureError, Channel
from .frames import Beacon, text
from .interfaces import Device

from camera_judge import AccessPoint, judge

LOOK_S = 1.0                    # on each channel: a camera that shows a moving picture sends at least once a second
STAY_S = 30.0                   # the classifier has learned from this much (ai SPEC-001)
POLL_S = 0.1
USUAL_STAYS = 2                 # channels in use in a band, as long as nobody has looked
FAINTEST = -100                 # dBm

FIVE_GHZ = [*range(36, 65, 4), *range(100, 145, 4), *range(149, 166, 4)]
LOOKS = {"2.4": [Channel("2.4", number) for number in range(1, 14)],
         "5": [Channel("5", number, "20" if number == 165 else "80") for number in FIVE_GHZ]}
UNHEARD = {"2.4": {"40+", "40-"}, "5": {"160"}}         # a look is too narrow for the data of such networks
WIDTHS = ("20", "40-", "40+", "80", "160")              # each hears the narrower ones, too

log = logging.getLogger(__name__)


@dataclass
class Traffic:
    """What one device has sent and received while the card stayed on its channel."""
    times: list = field(default_factory=list)
    lengths: list = field(default_factory=list)
    sent: list = field(default_factory=list)            # by this device, or to it
    packets: Counter = field(default_factory=Counter)   # (format, bandwidth, streams) -> packets that it has sent
    last_packet: int | None = None
    network: bytes | None = None
    partners: set = field(default_factory=set)          # whom it has sent something
    made: int = 0                                       # frames that it has made itself
    passed_on: int = 0                                  # and those that it has only passed on

    def add(self, frame, sent):
        self.times.append(frame.time_s)
        self.lengths.append(frame.length)
        self.sent.append(sent)
        self.network = frame.network
        if not sent:
            return
        self.partners.add(frame.receiver)
        self.made += frame.source == frame.sender
        self.passed_on += frame.source not in (None, frame.sender)
        if frame.packet is None or frame.packet != self.last_packet:
            self.packets[frame.format, frame.bandwidth_mhz, frame.streams] += 1
        self.last_packet = frame.packet


class Scanner:
    def __init__(self, monitor, model=lambda: None, clock=time.time, sleep=asyncio.sleep):
        """model(): the tree_model.TreeModel to judge with, or None. clock and sleep are for tests."""
        self._monitor, self._model, self._clock, self._sleep = monitor, model, clock, sleep
        self._networks = {}             # address of an access point -> its last Beacon in this round
        self._stays = dict.fromkeys(LOOKS, USUAL_STAYS)
        self._stimuli = []              # (kind, start, end)
        self._left_s, self._step_began = {}, 0.0

    def scan_left_s(self):
        return max(0.0, sum(self._left_s.values()) - (self._clock() - self._step_began))

    def stimulus(self, kind, start_s, end_s):
        self._stimuli.append((kind, start_s, end_s))

    async def scan(self, found):
        self._networks.clear()
        self._step_began = self._clock()
        self._left_s = {band: len(looks) * LOOK_S + self._stays[band] * STAY_S for band, looks in LOOKS.items()}
        try:
            with self._monitor:
                for band in LOOKS:
                    channels = await self._look_around(band)
                    self._stays[band] = len(channels)
                    for i, channel in enumerate(channels):
                        self._left_s[band] = (len(channels) - i) * STAY_S
                        for device in await self._stay(channel):
                            found(device)
                    self._left_s[band] = 0
        finally:
            self._left_s = {}

    async def _look_around(self, band):
        signals, heard = defaultdict(lambda: FAINTEST), False
        for i, look in enumerate(LOOKS[band]):
            def take(frame, number=look.number):
                signals[number, frame.network] = max(signals[number, frame.network], frame.signal_dbm or FAINTEST)
            self._left_s[band] = (len(LOOKS[band]) - i) * LOOK_S + self._stays[band] * STAY_S
            heard |= await self._listen(look, LOOK_S, take) is not None
        if not heard:
            raise CaptureError(f"the card takes no channel of {band} GHz")
        return channels_in_use(band, signals, self._networks)

    async def _stay(self, channel):
        """The devices of this channel."""
        traffic = defaultdict(Traffic)

        def take(frame):
            traffic[frame.sender].add(frame, sent=True)
            traffic[frame.receiver].add(frame, sent=False)
        start_s = self._clock()
        channel = await self._listen(channel, STAY_S, take)
        if channel is None:
            return []
        devices = [self._device(address, traffic[address], channel, start_s) for address in traffic]
        return [device for device in devices if device is not None]

    async def _listen(self, channel, seconds, take):
        """Gives take() all data frames of this time. Returns the channel, as wide as the card takes it, or None."""
        wanted = channel
        while not self._monitor.tune(channel):  # not allowed in this country, or not possible with this card
            channel = channel.narrower
            if channel is None:
                log.info("%s GHz, channel %d: the card does not take it", wanted.band, wanted.number)
                return None
        self._step_began = self._clock()
        ends = self._step_began + seconds
        while (left_s := ends - self._clock()) > 0:
            await self._sleep(min(left_s, POLL_S))
            for frame in self._monitor.read():
                if isinstance(frame, Beacon):
                    self._networks[frame.network] = frame
                else:
                    take(frame)
        if lost := self._monitor.lost():
            log.warning("%s GHz, channel %d: %d frames came too fast", channel.band, channel.number, lost)
        return channel

    def _device(self, address, traffic, channel, start_s):
        network = self._networks.get(traffic.network)
        if not traffic.packets or (network is not None and network.channel != channel.number):
            return None                         # only spoken to, or heard from a neighbouring channel
        access_point = None
        if address == traffic.network:
            access_point = AccessPoint(stations=len(traffic.partners), streams=network.streams if network else 1,
                                       passes_on=traffic.passed_on > traffic.made)
        verdict = judge(np.array(traffic.times), np.array(traffic.lengths), np.array(traffic.sent), start_s, STAY_S,
                        access_point, self._stimuli, self._model())
        if verdict is None:
            return None
        with_csi = {kind: packets for kind, packets in traffic.packets.items() if kind[0] != "b"}
        packets = max((with_csi or traffic.packets).values())           # a measurement uses only the usual kind
        wide = any(bandwidth_mhz > 20 for _, bandwidth_mhz, _ in with_csi)
        return Device(text(address), channel.band, channel.number, packets / STAY_S, verdict.features,
                      verdict.camera_prob, verdict.judged, verdict.reasons, bool(with_csi),
                      channel.width if wide else "20")


def channels_in_use(band, signals, networks):
    """The channels to stay on.

    signals: (number of the channel, network) -> the strongest signal of its data in dBm. networks: address -> Beacon.
    """
    widths, strongest = defaultdict(set), {}
    for beacon in networks.values():
        if beacon.band == band:
            widths[beacon.channel].add(beacon.width)
            if beacon.width in UNHEARD[band]:
                strongest[beacon.channel] = FAINTEST
    for (number, network), signal_dbm in signals.items():
        if network in networks:
            number = networks[network].channel          # the look may have heard it from a neighbouring channel
        strongest[number] = max(strongest.get(number, FAINTEST), signal_dbm)
    return [Channel(band, number, width) for number in sorted(strongest, key=strongest.get, reverse=True)
            for width in _widths(band, number, widths[number])]


def _widths(band, number, used):
    if band == "2.4":
        return sorted(used - {"20"}) or ["20"]          # the second half may lie above or below
    if not used:
        return ["20" if number == 165 else "80"]
    return [max(used, key=WIDTHS.index)]
