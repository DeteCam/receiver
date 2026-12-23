"""The fake receiver at the other end of fake_bluetooth.js: commands come in and events go out as lines of JSON.

    python3 receiver_bridge.py SCENARIO [--speed 200] [--change '{"lost_answers": [2]}'] [--real]

--real leaves out what only the fake receiver has (the echo), so that the page can be seen to notice it.
"""
import argparse
import asyncio
import base64
import functools
import json
import sys
import tempfile
from pathlib import Path

DAEMON = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(DAEMON), str(DAEMON / "tests")]
from memory_radio import MemoryRadio  # noqa: E402

from detecam.api import Api  # noqa: E402
from detecam.fake import FakeEstimator, FakeInstruments, FakeSession, Scenario  # noqa: E402
from detecam.models import ModelStore  # noqa: E402
from detecam.receiver import Receiver  # noqa: E402
from detecam.session import Session  # noqa: E402

PIN = "482913"


def say(**event):
    print(json.dumps(event), flush=True)


class Bridge:
    def __init__(self, args, folder):
        scenario = Scenario(args.scenario, args.speed)
        for name, value in json.loads(args.change).items():
            value = {int(k): v for k, v in value.items()} if name == "fail" else set(value)
            setattr(scenario, name, value)
        self.radio, self.link, self.connecting = MemoryRadio(), None, None
        instruments = FakeInstruments(scenario, lambda: say(**{"is": "off"}))
        receiver = Receiver(instruments, FakeEstimator(scenario), self.radio)
        api = Api(receiver, ModelStore(folder), "DC-01")
        new_session = Session if args.real else functools.partial(FakeSession, scenario)
        self.radio.make_session = lambda send, hang_up: new_session(api, PIN, send, hang_up)
        receiver.on_new_camera = lambda number: self.radio.session and self.radio.session.alert({"device_id": number})

    async def do(self, op, mtu=None, value=""):
        if op == "connect":
            self.connecting = asyncio.create_task(self._connect(mtu))
        elif op == "write" and self.link:
            await self.link.write(base64.b64decode(value))
        elif op == "disconnect":            # by the phone, which does not need to be told
            if self.connecting:
                self.connecting.cancel()
            self.radio.hang_up()
        elif op == "cut":
            self.radio.hang_up()

    async def _connect(self, mtu):
        self.link = link = (await self.radio.connect("", mtu)).link
        say(**{"is": "connected"})
        while (fragment := await link.received.get()) is not None:
            say(**{"is": "notified", "value": base64.b64encode(fragment).decode()})
        say(**{"is": "closed"})


async def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scenario")
    parser.add_argument("--speed", type=float, default=200)
    parser.add_argument("--change", default="{}")
    parser.add_argument("--real", action="store_true")
    commands = asyncio.StreamReader()
    await asyncio.get_running_loop().connect_read_pipe(lambda: asyncio.StreamReaderProtocol(commands), sys.stdin)
    with tempfile.TemporaryDirectory() as folder:
        bridge = Bridge(parser.parse_args(), folder)
        while line := await commands.readline():
            await bridge.do(**json.loads(line))


if __name__ == "__main__":
    asyncio.run(main())
