"""A phone made of a second Bluetooth adapter: finds the receiver, connects, pairs, subscribes, writes.

Uses BlueZ as the Android app uses the Bluetooth of the phone, so that bluetooth.py is tried over a real connection.
"""
import asyncio
import sys
from pathlib import Path

from dbus_fast import BusType, Message, MessageType, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.service import ServiceInterface, dbus_method

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam.contract import ANSWER_UUID, REQUEST_UUID, SERVICE_UUID  # noqa: E402

BLUEZ, DEVICE, GATT = "org.bluez", "org.bluez.Device1", "org.bluez.GattCharacteristic1"
PROPERTIES, OBJECTS = "org.freedesktop.DBus.Properties", "org.freedesktop.DBus.ObjectManager"
AGENT = "/phone/agent"


class BluezError(Exception):
    pass


class BluezPhone:
    """`link` of phone.py: write, mtu, received."""

    def __init__(self, adapter, name):
        self._adapter, self._name = f"/org/bluez/{adapter}", name
        self._bus = self._device = self._requests = self._answers = None
        self.mtu, self.received = 23, asyncio.Queue()
        self._connected = False
        self._news = asyncio.Event()

    async def start(self):
        self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self._bus.add_message_handler(self._on_message)
        for rule in (f"interface='{PROPERTIES}',member='PropertiesChanged'", f"interface='{OBJECTS}'"):
            await self._call("org.freedesktop.DBus", "AddMatch", "s", [f"type='signal',sender='{BLUEZ}',{rule}"],
                             "/org/freedesktop/DBus", "org.freedesktop.DBus")
        self._bus.export(AGENT, _Agent())
        await self._call("org.bluez.AgentManager1", "RegisterAgent", "os", [AGENT, "DisplayYesNo"], "/org/bluez")
        for name, value in (("Powered", Variant("b", True)), ("Pairable", Variant("b", True))):
            await self._call(PROPERTIES, "Set", "ssv", ["org.bluez.Adapter1", name, value], self._adapter)

    async def find(self, timeout=20):
        """Scans until the receiver is seen, as the app does by the service's UUID."""
        await self._call("org.bluez.Adapter1", "SetDiscoveryFilter", "a{sv}",
                         [{"Transport": Variant("s", "le"), "UUIDs": Variant("as", [SERVICE_UUID])}], self._adapter)
        await self._call("org.bluez.Adapter1", "StartDiscovery", "", [], self._adapter)
        try:
            async with asyncio.timeout(timeout):
                while True:
                    for path, interfaces in (await self._objects()).items():
                        device = interfaces.get(DEVICE, {})
                        if (path.startswith(self._adapter + "/") and "RSSI" in device
                                and device.get("Alias", Variant("s", "")).value == self._name):
                            self._device = path
                            return
                    await self._something_new()
        finally:
            await self._call("org.bluez.Adapter1", "StopDiscovery", "", [], self._adapter)

    async def connect(self, pair=True):
        """Connects to the receiver that was found, pairs if that has not been done, and subscribes to the answers."""
        self.received = asyncio.Queue()
        await self._call(DEVICE, "Connect", "", [], self._device)
        self._connected = True
        while not await self._get(DEVICE, "ServicesResolved", self._device):
            await self._something_new()
        if pair and not await self._get(DEVICE, "Paired", self._device):        # not earlier: BlueZ would never answer
            await self._call(DEVICE, "Pair", "", [], self._device)
        for path, interfaces in (await self._objects()).items():
            uuid = interfaces.get(GATT, {}).get("UUID")
            if path.startswith(self._device + "/") and uuid:
                if uuid.value == REQUEST_UUID:
                    self._requests = path
                elif uuid.value == ANSWER_UUID:
                    self._answers = path
        self.mtu = await self._get(GATT, "MTU", self._requests)
        await self._call(GATT, "StartNotify", "", [], self._answers)

    async def write(self, fragment):
        await self._call(GATT, "WriteValue", "aya{sv}", [bytes(fragment), {"type": Variant("s", "command")}], self._requests)

    async def disconnect(self):
        await self._call(DEVICE, "Disconnect", "", [], self._device)

    async def forget(self):
        await self._call("org.bluez.Adapter1", "RemoveDevice", "o", [self._device], self._adapter)

    # ------------------------------------------------------------ D-Bus

    def _on_message(self, message):
        if message.message_type is not MessageType.SIGNAL:
            return
        if message.member == "PropertiesChanged":
            interface, changed = message.body[:2]
            if interface == GATT and message.path == self._answers and "Value" in changed:
                self.received.put_nowait(bytes(changed["Value"].value))
            elif interface == DEVICE and message.path == self._device and "Connected" in changed:
                if self._connected and not changed["Connected"].value:
                    self._connected = False
                    self.received.put_nowait(None)
        self._news.set()

    async def _something_new(self):
        self._news.clear()
        try:
            await asyncio.wait_for(self._news.wait(), 1)
        except TimeoutError:
            pass

    async def _objects(self):
        return (await self._call(OBJECTS, "GetManagedObjects", "", [], "/"))[0]

    async def _get(self, interface, name, path):
        return (await self._call(PROPERTIES, "Get", "ss", [interface, name], path))[0].value

    async def _call(self, interface, member, signature, body, path, destination=BLUEZ):
        reply = await self._bus.call(Message(destination=destination, path=path, interface=interface, member=member,
                                             signature=signature, body=body))
        if reply.message_type is MessageType.ERROR:
            raise BluezError(f"{member}: {reply.error_name} {' '.join(map(str, reply.body))}")
        return reply.body


class _Agent(ServiceInterface):
    """The user who taps "pair"."""

    def __init__(self):
        super().__init__("org.bluez.Agent1")
        self.confirmed = 0

    @dbus_method()
    def Release(self):
        pass

    @dbus_method()
    def Cancel(self):
        pass

    @dbus_method()
    def RequestAuthorization(self, device: "o"):
        self.confirmed += 1

    @dbus_method()
    def RequestConfirmation(self, device: "o", passkey: "u"):
        self.confirmed += 1

    @dbus_method()
    def AuthorizeService(self, device: "o", uuid: "s"):
        pass
