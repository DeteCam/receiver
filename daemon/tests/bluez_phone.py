"""A phone made of a second Bluetooth adapter: finds the receiver, connects, pairs, subscribes, writes.

Uses BlueZ as the Android app uses the Bluetooth of the phone, so that bluetooth.py is tried over a real connection.
"""
import asyncio
import contextlib
import ctypes
import os
import socket
import struct
import sys
import time
from pathlib import Path

from dbus_fast import BusType, DBusError, Message, MessageType, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.service import ServiceInterface
from dbus_fast.service import method as dbus_method

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam.contract import ANSWER_UUID, REQUEST_UUID, SERVICE_UUID  # noqa: E402

BLUEZ, ADAPTER, DEVICE = "org.bluez", "org.bluez.Adapter1", "org.bluez.Device1"
GATT = "org.bluez.GattCharacteristic1"
PROPERTIES, OBJECTS = "org.freedesktop.DBus.Properties", "org.freedesktop.DBus.ObjectManager"
AGENT = "/phone/agent"
SCAN_S = 0.2


class BluezError(Exception):
    pass


class BluezPhone:
    """`link` of phone.py: write, mtu, received."""

    def __init__(self, adapter, name, agrees=True, hides=False):
        """name: of the receiver to look for. agrees: the user says yes to the pairing. hides: shows addresses that
        change, as real phones do, and tells the true one only when it pairs."""
        self._adapter, self._name, self._hides = f"/org/bluez/{adapter}", name, hides
        self.agent = _Agent(agrees)
        self.pairings = 0                       # how often this phone and the receiver have paired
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
        self._bus.export(AGENT, self.agent)
        await self._call("org.bluez.AgentManager1", "RegisterAgent", "os", [AGENT, "DisplayYesNo"], "/org/bluez")
        if not self.agent.agrees:               # the receiver uses the same BlueZ, which asks only the default agent
            await self._call("org.bluez.AgentManager1", "RequestDefaultAgent", "o", [AGENT], "/org/bluez")
        await self.switch(False)                # or the kernel does not take the next setting
        _set_privacy(int(self._adapter.rpartition("hci")[2]), self._hides)
        await self.switch(True)
        await self._set(ADAPTER, "Pairable", Variant("b", True), self._adapter)

    async def stop(self):
        """Leaves nothing behind: no connection, no pairing."""
        if self._bus.connected:
            if self._device:
                with contextlib.suppress(BluezError):
                    await self._call(ADAPTER, "RemoveDevice", "o", [self._device], self._adapter)
            self._bus.disconnect()

    async def switch(self, on):
        """The user switches the Bluetooth of the phone on or off. Off ends a connection at once."""
        await self._set(ADAPTER, "Powered", Variant("b", on), self._adapter)

    async def hears(self, seconds):
        """Scans, as the app does by the service's UUID. Returns whether the receiver has advertised in this time."""
        await self._call(ADAPTER, "SetDiscoveryFilter", "a{sv}",
                         [{"Transport": Variant("s", "le"), "UUIDs": Variant("as", [SERVICE_UUID])}], self._adapter)
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            # Many short scans: a virtual adapter hears the others only once, at the beginning of a scan, and the kernel
            # may not be ready for it.
            await self._call(ADAPTER, "StartDiscovery", "", [], self._adapter)
            try:
                async with asyncio.timeout(min(left, SCAN_S)):
                    while not await self._is_heard():
                        await self._something_new()
                    return True
            except TimeoutError:
                pass
            finally:
                await self._call(ADAPTER, "StopDiscovery", "", [], self._adapter)
        return False

    async def on_the_air(self, adapter):
        """What another adapter of this computer does, as BlueZ tells it: how many advertisements and connections."""
        objects = await self._objects()
        advertisements = objects[f"/org/bluez/{adapter}"]["org.bluez.LEAdvertisingManager1"]["ActiveInstances"].value
        connections = [path for path, interfaces in objects.items()
                       if path.startswith(f"/org/bluez/{adapter}/") and interfaces.get(DEVICE, {}).get("Connected")
                       and interfaces[DEVICE]["Connected"].value]
        return advertisements, len(connections)

    async def setting(self, name, adapter):
        """Of another adapter of this computer."""
        return await self._get(ADAPTER, name, f"/org/bluez/{adapter}")

    async def _is_heard(self):
        for path, interfaces in (await self._objects()).items():
            device = interfaces.get(DEVICE, {})
            # BlueZ knows the level of a device only while it hears it.
            if path.startswith(f"{self._adapter}/") and "RSSI" in device and device["Alias"].value == self._name:
                self._device = path
                return True
        return False

    async def connect(self):
        """Connects to the receiver that was heard. BlueZ pairs by itself when a request needs it."""
        self.received = asyncio.Queue()
        await self._call(DEVICE, "Connect", "", [], self._device)
        self._connected = True
        while not await self._get(DEVICE, "ServicesResolved", self._device):
            await self._something_new()
            if not self._connected:
                raise BluezError("the receiver has ended the connection")
        for path, interfaces in (await self._objects()).items():
            uuid = interfaces.get(GATT, {}).get("UUID")
            if path.startswith(self._device + "/") and uuid:
                if uuid.value == REQUEST_UUID:
                    self._requests = path
                elif uuid.value == ANSWER_UUID:
                    self._answers = path
        self.mtu = await self._get(GATT, "MTU", self._requests)
        if self._hides and not await self._get(DEVICE, "Paired", self._device):
            # Otherwise the one BlueZ of both ends asks its agent twice at the same time, which it refuses.
            await self._ask(DEVICE, "Pair", "", [], self._device)

    async def subscribe(self):
        await self._ask(GATT, "StartNotify", "", [], self._answers)

    async def write(self, fragment, kind="command"):
        """kind: "command" expects no answer from the receiver's Bluetooth, "request" waits for it."""
        await self._ask(GATT, "WriteValue", "aya{sv}", [bytes(fragment), {"type": Variant("s", kind)}], self._requests)

    async def _ask(self, *call):
        """BlueZ never answers when the connection ends in the meantime."""
        answer = asyncio.ensure_future(self._call(*call))
        while not answer.done():
            if not self._connected:
                answer.cancel()
                raise BluezError("the connection has ended")
            await asyncio.wait([answer], timeout=0.1)
        return answer.result()

    # ------------------------------------------------------------ D-Bus

    def _on_message(self, message):
        if message.message_type is not MessageType.SIGNAL:
            return
        if message.member == "PropertiesChanged":
            interface, changed = message.body[:2]
            if interface == GATT and message.path == self._answers and "Value" in changed:
                self.received.put_nowait(bytes(changed["Value"].value))
            elif interface == DEVICE and message.path == self._device:
                if "Paired" in changed and changed["Paired"].value:
                    self.pairings += 1
                if "Connected" in changed and self._connected and not changed["Connected"].value:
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

    async def _set(self, interface, name, value, path):
        await self._call(PROPERTIES, "Set", "ssv", [interface, name, value], path)

    async def _call(self, interface, member, signature, body, path, destination=BLUEZ):
        reply = await self._bus.call(Message(destination=destination, path=path, interface=interface, member=member,
                                             signature=signature, body=body))
        if reply.message_type is MessageType.ERROR:
            raise BluezError(f"{member}: {reply.error_name} {' '.join(map(str, reply.body))}")
        return reply.body


def _set_privacy(adapter, hides):
    key = os.urandom(16) if hides else bytes(16)
    command = struct.pack("<HHHB16s", 0x2F, adapter, 17, hides, key)                # MGMT_OP_SET_PRIVACY
    management = struct.pack("<HHH", 31, 0xFFFF, 3)     # struct sockaddr_hci: AF_BLUETOOTH, no adapter, control channel
    with socket.socket(31, socket.SOCK_RAW, 1) as kernel:
        kernel.settimeout(5)
        if ctypes.CDLL(None).bind(kernel.fileno(), management, len(management)):    # Python's own bind has no channel
            raise OSError("the kernel does not let us manage the Bluetooth")
        kernel.send(command)
        while True:
            event, _, _, opcode, status = struct.unpack_from("<HHHHB", kernel.recv(1024).ljust(9, b"\0"))
            if event in (1, 2) and opcode == 0x2F:      # the command is complete, or has failed
                if status:
                    raise OSError(f"setting the privacy: {status}")
                return


class _Agent(ServiceInterface):
    """The user who is asked whether to pair."""

    def __init__(self, agrees):
        super().__init__("org.bluez.Agent1")
        self.agrees = agrees
        self.asked = 0

    @dbus_method()
    def Release(self):
        pass

    @dbus_method()
    def Cancel(self):
        pass

    @dbus_method()
    def RequestAuthorization(self, device: "o"):
        self._ask()

    @dbus_method()
    def RequestConfirmation(self, device: "o", passkey: "u"):
        self._ask()

    @dbus_method()
    def AuthorizeService(self, device: "o", uuid: "s"):
        pass

    def _ask(self):
        self.asked += 1
        if not self.agrees:
            raise DBusError("org.bluez.Error.Rejected", "the user says no")
