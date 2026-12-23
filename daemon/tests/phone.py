"""The app's side of the contract, for the tests: asks, joins the fragments of the answers, confirms, comes back.

`link` is a connection: `await link.write(fragment)`, `link.mtu`, and `link.received`, a queue of fragments that ends
with None when the connection is over.
"""
import asyncio
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam.contract import LARGEST_ANSWER  # noqa: E402
from detecam.fragments import ERROR, Joiner, ack, longest_fragment, split  # noqa: E402


class Refused(Exception):
    """The receiver has answered with an error. `name` is one of contract.ApiError.NAMES."""

    def __init__(self, body):
        super().__init__(f"{body['error']}: {body['message']}")
        self.name = body["error"]


class Gone(Exception):
    """The connection has ended."""


class Phone:
    def __init__(self, link, pin):
        self.link, self.pin = link, pin
        self.alerts = []
        self._numbers = itertools.cycle(range(1, 256))
        self._joiner = Joiner(LARGEST_ANSWER)
        self._first = True

    async def ask(self, method, path, body=None, confirm=False, timeout=20):
        """confirm: tell the receiver that the answer has arrived (when a measurement begins)."""
        number = next(self._numbers)
        request = {"method": method, "path": path, "body": body or {}}
        if self._first:
            request["pin"], self._first = self.pin, False
        await self.send(number, json.dumps(request, ensure_ascii=False).encode())
        answer = await asyncio.wait_for(self._answer(number), timeout)
        if confirm:
            await self.link.write(ack(number))
        return answer

    async def gone(self, timeout=20):
        """Waits until the connection has ended. Alerts that still arrive are kept."""
        while (fragment := await asyncio.wait_for(self.link.received.get(), timeout)) is not None:
            if message := self._joiner.add(fragment):
                self.alerts.append(json.loads(message[2]))

    async def send(self, number, payload):
        for fragment in split(number, payload, longest_fragment(self.link.mtu)):
            await self.link.write(fragment)

    async def _answer(self, number):
        while True:
            fragment = await self.link.received.get()
            if fragment is None:
                raise Gone
            message = self._joiner.add(fragment)
            if message is None:
                continue
            answered, flags, payload = message
            body = json.loads(payload)
            if answered == 0:
                self.alerts.append(body)
            elif answered == number and flags & ERROR:
                raise Refused(body)
            elif answered == number:
                return body
