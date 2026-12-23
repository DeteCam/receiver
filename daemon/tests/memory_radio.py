"""Stands in for bluetooth.py: carries the fragments between a Session and a Phone inside one program."""
import asyncio

from phone import Phone


class MemoryLink:
    def __init__(self, mtu):
        self.mtu, self.session, self.received = mtu, None, asyncio.Queue()

    async def write(self, fragment):
        await asyncio.sleep(0)
        if self.session is not None:
            self.session.receive(bytes(fragment), self.mtu)


class MemoryRadio:
    def __init__(self):
        self.make_session = None        # (send, hang_up) -> Session
        self.link = None
        self.times_off = 0
        self._on = asyncio.Event()
        self._on.set()

    @property
    def session(self):
        return self.link and self.link.session

    async def off(self):
        self.times_off += 1
        self._on.clear()
        self.hang_up()

    async def on(self):
        self._on.set()

    def hang_up(self, penalty=False):
        link, self.link = self.link, None
        if link:
            session, link.session = link.session, None
            session.closed()
            link.received.put_nowait(None)

    async def connect(self, pin, mtu=247):
        """Waits until the receiver is on the air, as a phone does."""
        await asyncio.wait_for(self._on.wait(), 20)
        self.link = link = MemoryLink(mtu)
        link.session = self.make_session(link.received.put_nowait, self.hang_up)
        return Phone(link, pin)
