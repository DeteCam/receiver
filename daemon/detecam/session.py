"""One connection with a phone: joins its fragments to requests, checks the number of the receiver, sends the answers.

Knows nothing of Bluetooth: `send` takes one fragment, `hang_up` ends the connection.
"""
import asyncio
import hmac
import json
import logging
import time

from . import contract
from .contract import ApiError
from .fragments import ACK, ALERT, ERROR, FragmentError, Joiner, TooLarge, longest_fragment, split

SMALLEST_MTU = 23                   # what every Bluetooth connection begins with
ANSWER_TIME_S = 1.0                 # an answer needs a moment to get out before the connection may end
STRANGER_LIMIT_S = 60               # a phone must give the number within this time (the user may have to pair first)

log = logging.getLogger(__name__)


class Session:
    def __init__(self, api, pin, send, hang_up):
        self._api, self._pin, self._send, self._hang_up = api, pin, send, hang_up
        self._joiner = Joiner(contract.LARGEST_REQUEST)
        self._longest = longest_fragment(SMALLEST_MTU)
        self._known = False         # the phone has given the number of the receiver
        self._open = True
        self._wrong = False         # ... a wrong number: one guess for each connection
        self._unconfirmed = {}      # request number -> (what to do once the phone has the answer, timer, since when)
        self._timers = [asyncio.get_running_loop().call_later(STRANGER_LIMIT_S, self._still_a_stranger)]

    def receive(self, fragment, mtu=SMALLEST_MTU):
        if self._wrong:
            return None
        self._longest = max(self._longest, longest_fragment(mtu))   # an MTU only grows, and BlueZ may forget it
        try:
            message = self._joiner.add(fragment)
        except TooLarge as error:
            return self._refuse(error.number, ApiError("too_large", "한 번에 받을 수 있는 크기를 넘었습니다"))
        except FragmentError as error:
            log.warning("bad fragment: %s", error)
            return self._refuse(error.number, ApiError("bad_request", "조각의 차례가 어긋났습니다"))
        if message is None:
            return None
        number, flags, payload = message
        if flags & ACK:
            if number in self._unconfirmed:
                log.info("confirmed after %.0f ms", 1000 * (time.monotonic() - self._unconfirmed[number][2]))
            return self._confirmed(number)
        if number == ALERT:
            return log.warning("a request with the number of the alerts")
        return self._request(number, payload)

    def alert(self, body):
        """A message that the phone did not ask for."""
        if self._known:
            self._answer(ALERT, body)

    def closed(self):
        """The connection has ended. What waited for the phone's confirmation goes ahead without it."""
        self._open = False
        for timer in self._timers:
            timer.cancel()
        for number in list(self._unconfirmed):
            self._confirmed(number)

    # ------------------------------------------------------------ requests

    def _request(self, number, payload):
        try:
            method, path, pin, body = _read(payload)
            self._check(pin)
            answer = self._handle(method, path, body)
        except ApiError as error:
            return self._refuse(number, error)
        except Exception:
            log.exception("a request failed")
            return self._refuse(number, ApiError("internal", "수신기 안에서 실패했습니다"))
        log.info("%s %s", method, path)
        if answer.then:             # noted first, because the connection may break with the answer
            timer = asyncio.get_running_loop().call_later(answer.wait_s, self._confirmed, number)
            self._unconfirmed[number] = answer.then, timer, time.monotonic()
        self._answer(number, answer.body)
        return None

    def _handle(self, method, path, body):
        return self._api.handle(method, path, body)

    def _check(self, pin):
        if self._known:
            return
        if not isinstance(pin, str) or not hmac.compare_digest(pin.encode(), self._pin.encode()):
            raise ApiError("bad_pin", "번호가 맞지 않습니다")
        self._known = True

    def _refuse(self, number, error):
        log.info("refused: %s (%s)", error.name, error)
        if number == ALERT:
            return                  # a fragment without a header: nobody would know what the answer belongs to
        self._answer(number, error.body(), ERROR)
        if error.name == "bad_pin":
            self._wrong = True
            self._timers.append(asyncio.get_running_loop().call_later(ANSWER_TIME_S, self._hang_up, True))

    def _confirmed(self, number):
        then, timer, _ = self._unconfirmed.pop(number, (None, None, None))
        if then:
            timer.cancel()
            then()

    def _still_a_stranger(self):
        if not self._known and not self._wrong:         # a wrong one ends the connection anyway
            log.info("no number within %d s", STRANGER_LIMIT_S)
            self._hang_up(True)

    # ------------------------------------------------------------ answers

    def _answer(self, number, body, flags=0):
        if not self._open:
            return
        payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        if len(payload) > contract.LARGEST_ANSWER:
            log.error("an answer of %d bytes does not fit", len(payload))
            payload, flags = json.dumps(ApiError("too_large", "답이 너무 깁니다").body()).encode(), ERROR
        for fragment in split(number, payload, self._longest, flags):
            self._send(fragment)


def _read(payload):
    try:
        request = json.loads(payload)
        method, path, pin, body = request["method"], request["path"], request.get("pin"), request.get("body", {})
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ApiError("bad_request", "요청을 읽을 수 없습니다") from None
    if not isinstance(method, str) or not isinstance(path, str) or not isinstance(body, dict):
        raise ApiError("bad_request", "요청을 읽을 수 없습니다")
    return method, path, pin, body
