"""What the app does during an inspection, for the tests.

`connect` is a coroutine function that waits until the receiver can be reached and returns a Phone (phone.py). It is
called again after every measurement, because the receiver ends the connection while it measures.
"""
import asyncio

from phone import Gone
from sample_room import SPOTS

RING_HEIGHT = 0.24                  # the ring's centre above the feet of the receiver


async def begin(connect, room=None, identity="7c0e2f4a"):
    """Starts the inspection and waits until every channel has been heard. Returns (phone, number of the camera)."""
    phone = await connect()
    await phone.ask("POST", "/api/v1/inspection", {"inspection_id": identity, "phone_time_ms": 1798020000000})
    if room:
        await phone.ask("PUT", "/api/v1/room", room)
    while (answer := await phone.ask("GET", "/api/v1/devices"))["scan"]["state"] == "running":
        await asyncio.sleep(0.01)
    return phone, next(d["device_id"] for d in answer["devices"] if d["judged"] == "camera")


async def measure(connect, phone, number, spot, device_id):
    """One measurement: starts it, confirms the answer, comes back, waits for the result. Returns (phone, result)."""
    phone = await start(connect, phone, number, spot, device_id)
    return phone, await result_of(phone, number)


async def start(connect, phone, number, spot, device_id):
    """Starts a measurement and returns the phone of the next connection, when the receiver has measured."""
    promise = await phone.ask("POST", "/api/v1/measure", {"measure_id": number, "spot": spot, "device_id": device_id},
                              confirm=True)
    assert promise["measure_id"] == number and promise["max_s"] >= max(40, 2 * promise["expected_s"])
    await phone.gone()
    return await connect()


async def come_back(connect, number):
    """After a lost answer the app comes back so early that the receiver may still be about to go off the air. Returns
    the phone of the connection in which it has measured."""
    while True:
        phone = await connect()
        try:
            if (await phone.ask("GET", f"/api/v1/measure/{number}"))["state"] != "measuring":
                return phone
            await phone.gone()
        except Gone:
            pass


async def result_of(phone, number):
    while (result := await phone.ask("GET", f"/api/v1/measure/{number}"))["state"] == "computing":
        assert result["eta_s"] >= 1
        await asyncio.sleep(0.005)
    return result


async def follow(connect, placed):
    """A lodging room from the first spot to the last: two spots by the walls, then where the receiver says, until it
    says stop. placed: a Placed of sample_room.py. Returns (result, the places the receiver chose, its last answer to
    /next)."""
    phone, camera = await begin(connect, placed.lodging())
    chosen, number = [], 0
    for number, (place, yaw, kind) in enumerate(SPOTS, 1):
        await phone.ask("POST", "/api/v1/spots", placed.spot(number, place, yaw, kind))
        phone, result = await measure(connect, phone, number, number, camera)
        assert result["state"] == "done", result
    while not (following := await phone.ask("GET", "/api/v1/next", {"device_id": camera}))["stop"]:
        best = following["candidates"][0]
        chosen.append(best)
        number += 1
        lift = RING_HEIGHT if best["kind"] == "furniture" else 0.0
        place = placed.back([best["x"], best["y"], best["z"] + lift])
        yaw = best["yaw"] - placed.turn_deg
        await phone.ask("POST", "/api/v1/spots", placed.spot(number, place, yaw, best["kind"]))
        phone, _ = await measure(connect, phone, number, number, camera)
    return await phone.ask("GET", "/api/v1/result", {"device_id": camera}), chosen, following
