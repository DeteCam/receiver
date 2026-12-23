"""The Bluetooth Low Energy side: advertises the receiver, pairs with a phone, carries fragments both ways.

Talks to BlueZ, the Bluetooth service of Linux, over D-Bus. Our service has two characteristics: the phone writes its
requests to one and subscribes to the other for the answers. Both want an encrypted connection, which makes the phone
pair the first time. The receiver has no screen, so pairing asks nothing ("just works"), and the number under its base
takes the place of a password (session.py).

One phone at a time: nothing is advertised while a phone is connected, and a second one that gets in is sent away. Other
devices of the computer, such as a mouse or a laptop on the Bluetooth network, are left alone.

bluetooth_main.conf has the settings that BlueZ itself needs for this.
"""
import asyncio
import contextlib
import logging

from dbus_fast import BusType, DBusError, Message, MessageType, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.constants import PropertyAccess
from dbus_fast.service import ServiceInterface, dbus_property
from dbus_fast.service import method as dbus_method         # its later name, which the version of Debian 13 has not yet

from .bluetooth_links import links
from .contract import ANSWER_UUID, REQUEST_UUID, SERVICE_UUID
from .session import SMALLEST_MTU

BLUEZ, ADAPTER, DEVICE = "org.bluez", "org.bluez.Adapter1", "org.bluez.Device1"
DBUS = "org.freedesktop.DBus"
OBJECTS, PROPERTIES = f"{DBUS}.ObjectManager", f"{DBUS}.Properties"
ROOT = "/detecam"
SERVICE, REQUESTS, ANSWERS = f"{ROOT}/service", f"{ROOT}/service/requests", f"{ROOT}/service/answers"
ADVERTISEMENT, AGENT = f"{ROOT}/advertisement", f"{ROOT}/agent"
ADVERTISE_MS = (100, 150)           # often enough for a phone to find us again within a second or two
PENALTY_S = 5.0                     # nothing is advertised this long after a wrong number, which makes guessing slow
RETRY_S = 1.0
LEAVE_S = 6.0                       # longest wait for a connection to end; BlueZ itself takes 2 s
LOOK_S = 1.0                        # between two looks at who is connected
SHARED_PACKET = 2                   # BlueZ joins notifications for phones that can take it, and then cuts 2 more bytes

_NO = Variant("b", False)

log = logging.getLogger(__name__)


class BluetoothError(Exception):
    pass


class BluetoothServer:
    def __init__(self, name, make_session, adapter=None):
        """make_session(send, hang_up) gives the Session of a phone that has connected. adapter: "hci0", or None."""
        self._name, self._make_session = name, make_session
        self._adapter = adapter and f"/org/bluez/{adapter}"
        self._bus = None
        self._answers = _Answers()
        self._before = {}                           # settings of the adapter that close() puts back
        self._addresses = {}                        # of all devices that BlueZ knows on our adapter, by D-Bus path
        self._phones = {}                           # D-Bus paths of the phones that are connected, by address
        self._unsure = set()                        # addresses about which the kernel said something else: _look
        self._phone = self._session = None          # address of the one that is served, and its session
        self._wanted = True                         # False while the receiver measures
        self._advertising = self._switching = self._gone = False
        self._quiet_until = 0.0
        self._changed = asyncio.Event()
        self._tasks = set()

    @property
    def session(self):
        """Of the phone that is connected, or None."""
        return self._session

    async def serve(self):
        """Sets everything up and then runs until BlueZ stops, which raises BluetoothError."""
        self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self._bus.add_message_handler(self._on_message)
        for rule in (f"sender='{BLUEZ}',interface='{PROPERTIES}',member='PropertiesChanged',arg0='{DEVICE}'",
                     f"sender='{BLUEZ}',interface='{OBJECTS}'",
                     f"sender='{DBUS}',interface='{DBUS}',member='NameOwnerChanged',arg0='{BLUEZ}'"):
            await self._call("AddMatch", "s", [f"type='signal',{rule}"], DBUS, "/org/freedesktop/DBus", DBUS)
        objects = (await self._call("GetManagedObjects", "", [], OBJECTS, "/"))[0]
        self._adapter = self._adapter or _first_adapter(objects)
        if self._adapter not in objects:
            raise BluetoothError(f"there is no {self._adapter}")
        for path, interfaces in objects.items():
            if DEVICE in interfaces and path.startswith(f"{self._adapter}/"):
                self._addresses[path] = interfaces[DEVICE]["Address"].value
        settings = {"Alias": Variant("s", self._name),
                    "PairableTimeout": Variant("u", 0), "Pairable": Variant("b", True)}
        self._before = {name: objects[self._adapter][ADAPTER][name] for name in settings}
        if self._before["Alias"] == settings["Alias"]:      # from a run that could not put it back
            self._before["Alias"] = Variant("s", "")        # stands for the usual name of the computer
        await self._set({"Powered": Variant("b", True)} | settings)
        for path, interface in ((SERVICE, _Service()), (REQUESTS, _Requests(self._written)), (ANSWERS, self._answers),
                                (ADVERTISEMENT, _Advertisement(self._name, self._released)), (AGENT, _Agent())):
            self._bus.export(path, interface)
        await self._call("RegisterAgent", "os", [AGENT, "NoInputNoOutput"], "org.bluez.AgentManager1")
        await self._call("RequestDefaultAgent", "o", [AGENT], "org.bluez.AgentManager1")
        await self._call("RegisterApplication", "oa{sv}", [ROOT, {}], "org.bluez.GattManager1", self._adapter)
        self._in_background(self._keep_looking())
        await self._send_all_away()
        log.info("ready on %s as %s", self._adapter, self._name)
        await self._keep_advertising()

    async def off(self):
        """Ends the connections and the advertising. Returns when nothing is on the air any more."""
        self._wanted = False
        self._changed.set()
        self.hang_up()
        if not await self._until(lambda: not (self._phones or self._advertising or self._switching)):
            log.warning("the Bluetooth did not go off in time")
        if others := links(self._adapter)[1]:
            log.warning("%d Bluetooth connections of other devices stay open", others)

    async def on(self):
        self._wanted = True
        self._changed.set()

    async def close(self):
        """Ends everything and leaves the adapter as it was."""
        if not self._before:
            return                              # serve() has not changed anything yet
        await self.off()
        with contextlib.suppress(BluetoothError):
            await self._set(self._before)

    def hang_up(self, penalty=False):
        if penalty:
            self._quiet_until = asyncio.get_running_loop().time() + PENALTY_S
        if self._phone:
            self._in_background(self._disconnect(self._phones[self._phone]))

    async def _until(self, reached):
        deadline = asyncio.get_running_loop().time() + LEAVE_S
        while not reached():
            if asyncio.get_running_loop().time() > deadline:
                return False
            await asyncio.sleep(0.02)
        return True

    # ------------------------------------------------------------ advertising

    async def _keep_advertising(self):
        """Advertises exactly while the receiver waits for a phone."""
        clock = asyncio.get_running_loop().time
        while not self._gone:
            self._changed.clear()
            quiet = self._quiet_until - clock()
            wanted = self._wanted and self._phone is None and quiet <= 0
            pause = quiet if quiet > 0 else None            # None: until something changes
            if wanted != self._advertising:
                pause = 0 if await self._advertise(wanted) else RETRY_S
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._changed.wait(), pause)
        raise BluetoothError("BlueZ has stopped")

    async def _advertise(self, wanted):
        manager = "org.bluez.LEAdvertisingManager1"
        self._switching = True
        try:
            if wanted:
                await self._call("RegisterAdvertisement", "oa{sv}", [ADVERTISEMENT, {}], manager, self._adapter)
            else:
                await self._call("UnregisterAdvertisement", "o", [ADVERTISEMENT], manager, self._adapter)
        except BluetoothError as error:
            log.warning("advertising %s: %s", "on" if wanted else "off", error)
            return False
        finally:
            self._switching = False
        self._advertising = wanted
        return True

    def _released(self):
        """BlueZ has ended the advertising by itself, for example because the adapter was switched off."""
        self._advertising = False
        self._changed.set()

    # ------------------------------------------------------------ phones

    def _on_message(self, message):
        """Notices phones that come and go, and the end of BlueZ."""
        if message.message_type is not MessageType.SIGNAL:
            return
        if message.member == "PropertiesChanged" and message.interface == PROPERTIES and message.body[0] == DEVICE:
            self._device_is(message.path, message.body[1])
        elif message.member == "InterfacesAdded" and DEVICE in message.body[1]:
            self._device_is(message.body[0], message.body[1][DEVICE])
        elif message.member == "InterfacesRemoved" and DEVICE in message.body[1]:
            self._check(self._addresses.pop(message.body[0], None), message.body[0])
        elif message.member == "InterfacesRemoved" and message.body[0] == self._adapter:
            self._end()                         # the chip has restarted: everything must be set up again
        elif message.member == "NameOwnerChanged" and message.body[0] == BLUEZ and not message.body[2]:
            self._end()

    def _end(self):
        self._gone = True
        self._changed.set()

    def _device_is(self, path, properties):
        """Takes in what BlueZ tells about a device."""
        if not path.startswith(f"{self._adapter}/"):
            return
        before = self._addresses.get(path)
        if "Address" in properties:
            self._addresses[path] = properties["Address"].value
        address = self._addresses.get(path)
        if address != before and self._phones.get(before) == path:      # a phone has paired, and told its true address
            self._phones[address] = self._phones.pop(before)
            if self._phone == before:
                self._phone = address
        if "Connected" in properties:
            self._check(address, path)
            if properties["Connected"].value and address not in self._phones:
                log.info("a device that is not a phone has connected")

    def _check(self, address, path):
        """The kernel knows whether a phone is here. BlueZ tells us when to ask, but not every time: see _look."""
        here = address in links(self._adapter)[0]
        if here == (address in self._phones):
            return                              # nothing new
        if not here:
            del self._phones[address]
            if address == self._phone:
                log.info("the phone has gone")
                session, self._phone, self._session = self._session, None, None
                session.closed()
        else:
            self._phones[address] = path
            if self._phone is None and self._wanted:
                log.info("a phone has connected")
                self._phone, self._session = address, self._make_session(self._answers.send, self.hang_up)
            else:
                log.info("a phone is sent away: %s", "another one is here" if self._phone else "measuring")
                self._in_background(self._disconnect(path))
        self._changed.set()

    async def _keep_looking(self):
        while not self._gone:
            await asyncio.sleep(LOOK_S)
            self._look()

    def _look(self):
        """Finds what BlueZ does not tell: a phone comes or goes while it is also here over classic Bluetooth, or goes
        after BlueZ has found out that it had met this phone before.

        Two looks must agree, because the kernel learns the true address of a phone that pairs a little before BlueZ.
        """
        paths = {address: path for path, address in self._addresses.items()}
        unsure = links(self._adapter)[0] & paths.keys() ^ self._phones.keys()
        for address in unsure & self._unsure:
            self._check(address, paths.get(address))
        self._unsure = unsure

    async def _send_all_away(self):
        """A phone may still be connected from before this program was started again. It must begin anew."""
        here, _ = links(self._adapter)
        for path, address in self._addresses.items():
            if address in here:
                self._phones[address] = path
                self._in_background(self._disconnect(path))
        await self._until(lambda: not self._phones)

    def _written(self, value, options):
        device = options.get("device", _NO).value
        if options.get("offset", _NO).value:
            raise DBusError("org.bluez.Error.InvalidOffset", "a fragment must fit into one packet")
        address = self._addresses.get(device)
        if self._phone is None:
            self._check(address, device)                    # sooner than the next look
        if address and address == self._phone:              # not by the path: BlueZ may have two for one phone
            mtu = options["mtu"].value if "mtu" in options else SMALLEST_MTU
            self._session.receive(bytes(value), mtu - SHARED_PACKET)

    async def _disconnect(self, path):
        try:
            await self._call("Disconnect", "", [], DEVICE, path)
        except BluetoothError as error:
            log.warning("disconnecting: %s", error)

    # ------------------------------------------------------------ D-Bus

    async def _set(self, settings):
        for name, value in settings.items():
            await self._call("Set", "ssv", [ADAPTER, name, value], PROPERTIES, self._adapter)

    async def _call(self, member, signature, body, interface, path="/org/bluez", destination=BLUEZ):
        reply = await self._bus.call(Message(destination=destination, path=path, interface=interface, member=member,
                                             signature=signature, body=body))
        if reply.message_type is MessageType.ERROR:
            raise BluetoothError(f"{member}: {reply.error_name} {' '.join(map(str, reply.body))}")
        return reply.body

    def _in_background(self, work):
        task = asyncio.get_running_loop().create_task(work)
        self._tasks.add(task)                   # the loop itself keeps no strong reference
        task.add_done_callback(self._tasks.discard)


def _first_adapter(objects):
    """The first one that can both serve and advertise."""
    for path, interfaces in sorted(objects.items()):
        if "org.bluez.GattManager1" in interfaces and "org.bluez.LEAdvertisingManager1" in interfaces:
            return path
    raise BluetoothError("no Bluetooth adapter")


class _Service(ServiceInterface):
    def __init__(self):
        super().__init__("org.bluez.GattService1")

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s":
        return SERVICE_UUID

    @dbus_property(access=PropertyAccess.READ)
    def Primary(self) -> "b":
        return True


class _Requests(ServiceInterface):
    """The characteristic that the phone writes to."""

    def __init__(self, written):
        super().__init__("org.bluez.GattCharacteristic1")
        self._written = written

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s":
        return REQUEST_UUID

    @dbus_property(access=PropertyAccess.READ)
    def Service(self) -> "o":
        return SERVICE

    @dbus_property(access=PropertyAccess.READ)
    def Flags(self) -> "as":
        return ["write", "write-without-response", "encrypt-write"]

    @dbus_method()
    def WriteValue(self, value: "ay", options: "a{sv}"):
        self._written(value, options)


class _Answers(ServiceInterface):
    """The characteristic that the phone subscribes to."""

    def __init__(self):
        super().__init__("org.bluez.GattCharacteristic1")
        self._value = b""

    def send(self, fragment):
        self._value = fragment
        self.emit_properties_changed({"Value": fragment})

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s":
        return ANSWER_UUID

    @dbus_property(access=PropertyAccess.READ)
    def Service(self) -> "o":
        return SERVICE

    @dbus_property(access=PropertyAccess.READ)
    def Flags(self) -> "as":
        return ["notify", "encrypt-notify"]

    @dbus_property(access=PropertyAccess.READ)
    def Value(self) -> "ay":
        return self._value

    @dbus_method()
    def StartNotify(self):
        pass

    @dbus_method()
    def StopNotify(self):
        pass


class _Advertisement(ServiceInterface):
    def __init__(self, name, released):
        super().__init__("org.bluez.LEAdvertisement1")
        self._name, self._released = name, released

    @dbus_property(access=PropertyAccess.READ)
    def Type(self) -> "s":
        return "peripheral"

    @dbus_property(access=PropertyAccess.READ)
    def ServiceUUIDs(self) -> "as":
        return [SERVICE_UUID]

    @dbus_property(access=PropertyAccess.READ)
    def LocalName(self) -> "s":
        return self._name

    @dbus_property(access=PropertyAccess.READ)
    def Discoverable(self) -> "b":
        return True

    @dbus_property(access=PropertyAccess.READ)
    def MinInterval(self) -> "u":
        return ADVERTISE_MS[0]

    @dbus_property(access=PropertyAccess.READ)
    def MaxInterval(self) -> "u":
        return ADVERTISE_MS[1]

    @dbus_method()
    def Release(self):
        self._released()


class _Agent(ServiceInterface):
    """Says yes to every pairing: the number under the base is what keeps strangers out."""

    def __init__(self):
        super().__init__("org.bluez.Agent1")

    @dbus_method()
    def Release(self):
        pass

    @dbus_method()
    def Cancel(self):
        pass

    @dbus_method()
    def RequestAuthorization(self, device: "o"):
        pass

    @dbus_method()
    def RequestConfirmation(self, device: "o", passkey: "u"):
        pass

    @dbus_method()
    def AuthorizeService(self, device: "o", uuid: "s"):
        """For anything but our own service, such as the Bluetooth network. BlueZ does not ask about trusted devices."""
        raise DBusError("org.bluez.Error.Rejected", "only trusted devices")
