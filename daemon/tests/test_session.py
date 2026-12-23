"""One connection: the number of the receiver, the start of a measurement, damaged and oversized messages."""
import asyncio
import json
import logging
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam import contract, session  # noqa: E402
from detecam.api import Answer  # noqa: E402
from detecam.contract import ApiError  # noqa: E402
from detecam.fragments import ALERT, ERROR, Joiner, ack, longest_fragment, split  # noqa: E402

PIN = "482913"
WAIT_S = 0.04               # instead of the 3 s that the receiver waits for the phone's confirmation


class StubApi:
    def __init__(self):
        self.begun = 0

    def handle(self, method, path, body):
        if path == "/start":
            return Answer({"max_s": 40}, self._begin, WAIT_S)
        if path == "/long":
            return Answer({"data": "가" * body["letters"]})
        if path == "/refused":
            raise ApiError("not_found", "없습니다")
        if path == "/broken":
            raise RuntimeError("a mistake in the program")
        return Answer({"path": path})

    def _begin(self):
        self.begun += 1


class SessionTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        for name, seconds in (("ANSWER_TIME_S", 0.01), ("STRANGER_LIMIT_S", 0.05)):
            patch = mock.patch.object(session, name, seconds)
            patch.start()
            self.addCleanup(patch.stop)
        self.connect()

    def connect(self):
        self.api, self.sent, self.hung_up = StubApi(), [], []
        self.session = session.Session(self.api, PIN, self.sent.append, self.hung_up.append)
        self.addCleanup(self.session.closed)
        self.joiner = Joiner(contract.LARGEST_ANSWER)

    def ask(self, path, body=None, pin=PIN, number=1, mtu=247):
        """Sends one request and returns (flags, answer), or None if there is no answer."""
        request = {"method": "GET", "path": path, "body": body or {}}
        if pin is not None:
            request["pin"] = pin
        return self.put(json.dumps(request).encode(), number, mtu)

    def put(self, payload, number=1, mtu=247):
        for fragment in split(number, payload, longest_fragment(mtu)):
            self.session.receive(fragment, mtu)
        return self.answer(number)

    def answer(self, number=1):
        messages = [message for fragment in self.sent if (message := self.joiner.add(fragment))]
        self.sent.clear()
        if not messages:
            return None
        (answered, flags, payload), = messages
        self.assertEqual(answered, number)
        return flags & ERROR, json.loads(payload)

    def error(self, name, answer):
        self.assertEqual((answer[0], answer[1]["error"]), (ERROR, name))
        self.assertTrue(answer[1]["message"])


class TheNumber(SessionTest):
    async def test_only_the_first_request_needs_it(self):
        self.assertEqual(self.ask("/a"), (0, {"path": "/a"}))
        self.assertEqual(self.ask("/b", pin=None, number=2), (0, {"path": "/b"}))
        await asyncio.sleep(0.08)
        self.assertEqual(self.hung_up, [])

    async def test_a_wrong_or_missing_one_ends_the_connection(self):
        for pin in (None, "", "000000", 482913, "48291３", ["482913"]):
            with self.subTest(pin=pin):
                self.connect()
                self.error("bad_pin", self.ask("/a", pin=pin))
                self.assertEqual(self.hung_up, [], "the answer has no time to get out")
                await asyncio.sleep(0.03)
                self.assertEqual(self.hung_up, [True])

    async def test_there_is_one_guess_for_each_connection(self):
        self.ask("/a", pin="000000")
        self.assertIsNone(self.ask("/a", pin=PIN))

    async def test_who_does_not_give_it_is_sent_away(self):
        await asyncio.sleep(0.08)
        self.assertEqual(self.hung_up, [True])

    async def test_nothing_happens_after_the_end(self):
        self.ask("/a", pin="000000")
        self.session.closed()
        await asyncio.sleep(0.08)
        self.assertEqual(self.hung_up, [])


class TheStartOfAMeasurement(SessionTest):
    """It begins exactly once, whether the confirmation comes or not (contract, section 4)."""

    async def begins_once(self):
        self.assertEqual(self.api.begun, 1)
        self.session.receive(ack(1))
        self.session.closed()
        await asyncio.sleep(2 * WAIT_S)
        self.assertEqual(self.api.begun, 1)

    async def test_with_the_confirmation(self):
        self.ask("/start")
        self.assertEqual(self.api.begun, 0)
        self.session.receive(ack(1))
        await self.begins_once()

    async def test_without_it_after_a_while(self):
        self.ask("/start")
        self.session.receive(ack(2))            # belongs to another answer
        self.assertEqual(self.api.begun, 0)
        await asyncio.sleep(2 * WAIT_S)
        await self.begins_once()

    async def test_when_the_connection_breaks(self):
        self.ask("/start")
        self.session.closed()
        await self.begins_once()

    async def test_when_the_connection_breaks_with_the_answer(self):
        self.session._send = lambda fragment: self.session.closed()
        self.ask("/start")
        await self.begins_once()


class Messages(SessionTest):
    async def test_what_cannot_be_read(self):
        self.ask("/a")
        for payload in (b"", b"{", b"\xff\xfe", b"[]", b"3", b'"GET"', b'{"method": "GET"}', b'{"path": "/a"}',
                        b'{"method": 1, "path": "/a"}', b'{"method": "GET", "path": "/a", "body": []}'):
            with self.subTest(payload=payload):
                self.error("bad_request", self.put(payload))

    async def test_errors_of_the_api_and_of_the_program(self):
        self.error("not_found", self.ask("/refused"))
        self.error("internal", self.ask("/broken", number=2))
        self.assertEqual(self.ask("/a", number=3), (0, {"path": "/a"}))

    async def test_a_lost_fragment_is_answered_once(self):
        self.ask("/a")
        fragments = split(9, json.dumps({"method": "GET", "path": "/a", "body": {"x": "y" * 900}}).encode(), 244)
        for fragment in fragments[:1] + fragments[2:]:
            self.session.receive(fragment, 247)
        self.error("bad_request", self.answer(9))
        self.assertEqual(self.ask("/a", number=10), (0, {"path": "/a"}))

    async def test_a_request_that_is_too_large(self):
        self.ask("/a")
        self.error("too_large", self.put(b"x" * (contract.LARGEST_REQUEST + 5000), 2, 517))
        self.assertEqual(self.ask("/a", number=3), (0, {"path": "/a"}))

    async def test_an_answer_that_is_too_large(self):
        flags, answer = self.ask("/long", {"letters": 20_000})
        self.assertEqual((flags, len(answer["data"])), (0, 20_000))
        self.error("too_large", self.ask("/long", {"letters": 21_400}, number=2))         # 3 bytes each in UTF-8

    async def test_fragments_fit_the_connection(self):
        for mtu, longest in ((23, 20), (185, 182), (517, 512)):         # in this order, because an MTU only grows
            with self.subTest(mtu=mtu), mock.patch.object(self.session, "_send") as send:
                self.ask("/long", {"letters": 500}, mtu=mtu)
                self.assertEqual(max(len(call.args[0]) for call in send.call_args_list), longest)

    async def test_bluez_may_forget_the_mtu(self):
        """It then says 0. The answer must arrive whole."""
        self.ask("/a", mtu=23)
        for fragment in split(2, b'{"method":"GET","path":"/long","body":{"letters":500}}', 20):
            self.session.receive(fragment, 0)
        self.assertEqual(max(map(len, self.sent)), 20)
        self.assertEqual(self.answer(2), (0, {"data": "가" * 500}))

    async def test_the_number_0_belongs_to_the_alerts(self):
        self.ask("/a")
        self.assertIsNone(self.ask("/a", number=ALERT))
        self.session.receive(b"\x01", 247)
        self.assertIsNone(self.answer())

    async def test_alerts_go_only_to_a_phone_that_is_known(self):
        self.session.alert({"device_id": 5})
        self.assertIsNone(self.answer(ALERT))
        self.ask("/a")
        self.session.alert({"device_id": 5})
        self.assertEqual(self.answer(ALERT), (0, {"device_id": 5}))
        self.session.closed()
        self.session.alert({"device_id": 6})
        self.assertIsNone(self.answer(ALERT))


if __name__ == "__main__":
    unittest.main()
