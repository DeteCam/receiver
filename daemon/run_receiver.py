"""Starts the receiver's program.

    python3 run_receiver.py --fake scenarios/숙소_카메라_한_대.json      plays a receiver, for building the app
    python3 run_receiver.py                                              the real one (not finished yet)

The settings file holds the serial number and the 6-digit number under the base: {"serial": "DC-01", "pin": "482913"}
"""
import argparse
import asyncio
import functools
import json
import logging
import re
import signal
from pathlib import Path

from detecam.api import Api
from detecam.bluetooth import BluetoothServer
from detecam.fake import FakeEstimator, FakeInstruments, FakeSession, Scenario
from detecam.models import ModelStore
from detecam.receiver import Receiver
from detecam.session import Session

SETTINGS = "/etc/detecam/receiver.json"
DATA = "/var/lib/detecam"


def read_settings(path):
    settings = json.loads(Path(path).read_text(encoding="utf-8"))
    if not re.fullmatch(r"\d{6}", settings["pin"]):
        raise SystemExit(f"{path}: the pin must be 6 digits")
    return settings["serial"], settings["pin"]


async def run(args):
    serial, pin = args.serial, args.pin
    if not (serial and pin):
        serial, pin = read_settings(args.settings)
    off = asyncio.Event()
    # To end properly matters: BlueZ 5.72 keeps an advertisement for ever if its program dies while registering it.
    for name in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(name, off.set)
    new_session = Session
    if args.fake:
        scenario = Scenario(args.fake, args.speed)
        instruments, estimator = FakeInstruments(scenario, off.set), FakeEstimator(scenario)
        new_session = functools.partial(FakeSession, scenario)
    else:
        raise SystemExit("the real instruments are not built yet: use --fake")
    radio = BluetoothServer(f"DeteCam {serial}", lambda send, hang_up: new_session(api, pin, send, hang_up),
                            args.adapter)
    receiver = Receiver(instruments, estimator, radio)
    api = Api(receiver, ModelStore(Path(args.data) / "model"), serial)
    receiver.on_new_camera = lambda device_id: radio.session and radio.session.alert({"device_id": device_id})
    serving = asyncio.create_task(radio.serve())
    await asyncio.wait([serving, asyncio.create_task(off.wait())], return_when=asyncio.FIRST_COMPLETED)
    if serving.done():
        serving.result()                # raises what went wrong
    await radio.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fake", metavar="SCENARIO", help="play the receiver after this scenario file")
    parser.add_argument("--speed", type=float, default=1.0, help="with --fake: how many times faster than the scenario")
    parser.add_argument("--serial", help="instead of the one in the settings file")
    parser.add_argument("--pin", help="instead of the one in the settings file")
    parser.add_argument("--settings", default=SETTINGS)
    parser.add_argument("--data", default=DATA, help="folder for the model and the recordings")
    parser.add_argument("--adapter", help="Bluetooth adapter, for example hci0")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s")
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
