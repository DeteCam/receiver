"""Talks to the receiver head (the Pico firmware in firmware/pico_head) over USB serial.

    with HeadLink() as head:
        head.nod(-40)
        for state in range(17):
            change = head.switch(state)      # change.time: when the antenna changed, on this computer's clock
            ...collect packets...
        head.switch(0)

The firmware switches everything off when it hears nothing for 2 seconds, so HeadLink keeps talking in the background.
If this program dies, the head goes to its safe state by itself.
"""
import itertools
import queue
import threading
import time
from collections import deque
from dataclasses import dataclass

PROTOCOL = 1
USB_PRODUCT = "DeteCam head"
USB_ID = (0x2E8A, 0x000A)        # any Pico with the SDK's USB serial; Windows does not show the product name
STATES = 17                      # 0 = all antennas off, 1..16 = CH1..CH16
KEEP_ALIVE_S = 0.5
NEW_ANGLE_S = 0.2                # after a new setting the firmware measures the angle afresh before it moves
CLOCK_PINGS = 20                 # 10 s of pings: short enough for the drift of the Pico's crystal


class HeadError(Exception):
    """The head refused a command ("err ..."), did not answer, or cut a move off."""


@dataclass(frozen=True)
class Angle:
    """Head angle over a stretch of time. + = the top leans toward the room."""
    readings: int
    mean: float
    lowest: float
    highest: float


@dataclass(frozen=True)
class SwitchChange:
    time: float                  # when the nine control lines changed, on the clock given to HeadLink
    number: int                  # running number of the change since the Pico started
    state: int
    before: int
    levels: int                  # read back from the pins GP2..GP10; compare with the wiring table
    angle: Angle | None          # while the state `before` was on; None if the sensor gave nothing


def fields(text):
    """'ok sw=3 pads=0x0d4 deg=1.5' -> {'sw': 3, 'pads': 212, 'deg': 1.5}"""
    result = {}
    for word in text.split():
        name, equals, value = word.partition("=")
        if equals:
            result[name] = _number(value)
    return result


def _number(value):
    for convert in (lambda v: int(v, 0), float):
        try:
            return convert(value)
        except ValueError:
            pass
    return value


def _angle(values):
    if not values.get("n"):
        return None
    return Angle(values["n"], values["deg"], values["lo"], values["hi"])


def find_port():
    """Name of the serial port of the head, such as /dev/ttyACM0 or COM3."""
    from serial.tools import list_ports
    ports = list(list_ports.comports())
    for wanted in (lambda p: p.product == USB_PRODUCT, lambda p: (p.vid, p.pid) == USB_ID):
        found = [p.device for p in ports if wanted(p)]
        if len(found) == 1:
            return found[0]
        if found:
            raise HeadError(f"more than one possible head: {', '.join(found)}. Name the port.")
    raise HeadError("no head found on USB")


def open_port(name=None):
    import serial
    # The firmware counts the host as present only while DTR is on; pyserial turns it on when it opens the port.
    return serial.Serial(name or find_port(), timeout=0.1, write_timeout=1)


class HeadLink:
    """`port` is a port name, or an open object that works like serial.Serial.

    `clock` must be the clock that also stamps the packets, or SwitchChange.time cannot be compared with them.
    """

    def __init__(self, port=None, clock=time.time):
        self._port = open_port(port) if port is None or isinstance(port, str) else port
        self._clock = clock
        self._numbers = itertools.count(1)
        self._waiting = {}                          # tag -> queue for the answer
        self._lock = threading.Lock()
        self._pings = deque(maxlen=CLOCK_PINGS)     # (round trip, clock at its middle, Pico time)
        self._changes = deque(maxlen=1000)          # Pico times of changes that nobody asked for
        self._moves = queue.Queue()                 # how moves ended
        self.notices = deque(maxlen=1000)           # every "! ..." line, for the log
        self._closed = threading.Event()
        threading.Thread(target=self._read, name="head-read", daemon=True).start()
        try:
            self.info = self.command("id", timeout=3)
            if self.info.get("name") != "detecam-head" or self.info.get("proto") != PROTOCOL:
                raise HeadError(f"not a head with protocol {PROTOCOL}: {self.info}")
            for _ in range(5):
                self._ping()
        except BaseException:
            self._shut()
            raise
        threading.Thread(target=self._keep_alive, name="head-keep-alive", daemon=True).start()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # ------------------------------------------------------------ measuring

    def switch(self, state):
        """Connects one antenna (1..16) or none (0)."""
        return self._change(self.command(f"sw {state}"))

    def switch_levels(self, levels):
        """Puts any pattern on the nine control lines, as in the wiring table (0x08c = all off). For bench tests."""
        return self._change(self.command(f"swbits {levels:#05x}"))

    def nod(self, degrees, timeout=20):
        """Turns the head to an angle and waits until it stands still. Returns the measured angle."""
        ended = self._move(f"nod {degrees:.2f}", timeout)
        if ended["_"] != "nod done":
            raise HeadError(f"the head stopped at {ended['deg']} degrees instead of {degrees}")
        return ended["deg"]

    def jog(self, degrees, timeout=60):
        """Turns by an angle without correcting it. For bench tests: returns the fields steps, from, and deg."""
        return self._move(f"jog {degrees:.2f}", timeout)

    def angle(self):
        """Average since the last call."""
        return _angle(self.command("ang"))

    def stop(self):
        """Slows the motor down and switches its driver off."""
        self.command("stop")

    # ------------------------------------------------------------ everything else

    def status(self):
        return self.command("stat")

    def voltage(self):
        """What touches pin 31 (GP26) of the Pico, 0 to 3.3 V."""
        return self.command("volt")["pin"]

    def supply(self):
        """What the Pico gets, behind the diode that takes about 0.3 V of the 5 V of its USB socket."""
        return self.command("volt")["supply"]

    def touching(self):
        """The voltage between pins 31 and 32: near 0 if what they touch is connected, up to 3.3 if it is not."""
        return self.command("touch")["pin"]

    def clear_fault(self):
        self.command("clear")

    def settings(self):
        return self.command("get")

    def set(self, name, value):
        self.command(f"set {name} {value:g}")
        time.sleep(NEW_ANGLE_S)

    def save(self):
        """Keeps the settings in the Pico's flash, so that they survive a restart."""
        self.command("save", timeout=3)

    def command(self, text, timeout=1.0):
        """Sends one command and returns the fields of its answer."""
        tag = f"#{next(self._numbers)}"
        answer = self._waiting[tag] = queue.Queue()
        try:
            with self._lock:
                self._port.write(f"{tag} {text}\n".encode("ascii"))
            line = answer.get(timeout=timeout)
        except queue.Empty:
            raise HeadError(f"no answer to '{text}'") from None
        except OSError as error:
            raise HeadError(f"the connection to the head was lost: {error}") from None
        finally:
            del self._waiting[tag]
        if line is None:
            raise HeadError("the connection to the head was lost")
        word, _, rest = line.partition(" ")
        if word != "ok":
            raise HeadError(f"'{text}' was refused: {rest}")
        return fields(rest)

    def close(self):
        """Leaves the head in its safe state."""
        if self._closed.is_set():
            return
        try:
            self.command("sw 0")
            self.command("stop")
        except HeadError:
            pass                                    # the firmware does the same by itself when the port closes
        self._shut()

    # ------------------------------------------------------------ inside

    def _shut(self):
        self._closed.set()
        self._port.close()

    def _change(self, answer):
        return SwitchChange(self._to_clock(answer["t"]), answer["seq"], answer["sw"], answer["before"], answer["pads"],
                            _angle(answer))

    def _move(self, text, timeout):
        while not self._moves.empty():
            self._moves.get_nowait()
        self.command(text)
        try:
            ended = self._moves.get(timeout=timeout)
        except queue.Empty:
            self.stop()
            raise HeadError(f"'{text}' did not end within {timeout} s") from None
        if ended["_"].startswith("fault"):
            raise HeadError(f"the move was cut off: {ended['_'].split()[1]}")
        return ended

    def _ping(self):
        sent = self._clock()
        pico = self.command("ping")["t"]
        heard = self._clock()
        self._pings.append((heard - sent, (sent + heard) / 2, pico))

    def _to_clock(self, pico_us):
        # The fastest round trip leaves the least room for a wrong guess of when the Pico read its timer.
        _, middle, pico = min(self._pings)
        return middle + (pico_us - pico) / 1e6

    def _keep_alive(self):
        while not self._closed.wait(KEEP_ALIVE_S):
            try:
                self._ping()
            except HeadError:
                pass                                # the next command of the caller reports it

    def _read(self):
        text = b""
        while not self._closed.is_set():
            try:
                # Asking for more than is there would hold every answer back until the timeout.
                text += self._port.read(self._port.in_waiting or 1)
            except Exception:                       # unplugged, or closed by close()
                break
            *lines, text = text.split(b"\n")
            for line in lines:
                self._heard(line.decode("ascii", "replace").strip())
        for answer in list(self._waiting.values()):
            answer.put(None)

    def _heard(self, line):
        if line.startswith("! "):
            self.notices.append(line[2:])
            words = [w for w in line[2:].split() if "=" not in w]
            if words[0] in ("nod", "jog", "stopped", "fault"):
                self._moves.put({"_": " ".join(words), **fields(line)})
        elif line.startswith("#"):
            tag, _, rest = line.partition(" ")
            answer = self._waiting.get(tag)         # None if the caller has stopped waiting
            if answer is not None:
                answer.put(rest)
