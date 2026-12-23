"""The fake receiver without Bluetooth: everything but bluetooth.py, in one program with the test."""
import asyncio
from pathlib import Path

from memory_radio import MemoryRadio

from detecam.api import Api
from detecam.fake import FakeEstimator, FakeInstruments, FakeSession, Scenario
from detecam.models import ModelStore
from detecam.receiver import Receiver

SCENARIOS = Path(__file__).parent.parent / "scenarios"
LODGING = "숙소_카메라_한_대"
PIN = "482913"


class MemoryReceiver:
    def __init__(self, folder, scenario=LODGING, speed=400, **changes):
        """folder: for the model. changes: fields of the scenario to set differently."""
        self.scenario = Scenario(SCENARIOS / f"{scenario}.json", speed)
        for name, value in changes.items():
            assert hasattr(self.scenario, name), name
            setattr(self.scenario, name, value)
        self.radio, self.is_off = MemoryRadio(), asyncio.Event()
        self.instruments, self.estimator = FakeInstruments(self.scenario, self.is_off.set), FakeEstimator(self.scenario)
        self.receiver = Receiver(self.instruments, self.estimator, self.radio)
        self.models = ModelStore(folder)
        self.api = Api(self.receiver, self.models, "DC-01")
        self.radio.make_session = lambda send, hang_up: FakeSession(self.scenario, self.api, PIN, send, hang_up)
        self.receiver.on_new_camera = self._alert

    def _alert(self, number):
        if self.radio.session:
            self.radio.session.alert({"device_id": number})

    async def connect(self, pin=PIN):
        """Waits until the receiver is on the air, and returns a Phone."""
        return await self.radio.connect(pin)
