"""The examples of the contract are sent to the receiver, and its answers must look like theirs.

    APP_DOCS=../../app/docs python3 -m unittest test_contract_examples        the folder with the two documents
"""
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

import app
from fake_receiver import MemoryReceiver

from detecam import contract
from detecam.fake import FakeInstruments
from detecam.fragments import Joiner, ack, split

DOCS = os.environ.get("APP_DOCS")
JSON_BLOCK = re.compile(r"```json\n(.*?)```", re.DOTALL)


def values_in(text):
    """All JSON values of the examples in this text, in their order."""
    values, decoder = [], json.JSONDecoder()
    for block in JSON_BLOCK.findall(text):
        while block := block.strip():
            value, end = decoder.raw_decode(block)
            values.append(value)
            block = block[end:]
    return values


def sections(text):
    """{first number of the headline: text of the section}"""
    parts = re.split(r"^## (\d+)\. ", text, flags=re.MULTILINE)
    return {int(number): body for number, body in zip(parts[1::2], parts[2::2])}


@unittest.skipUnless(DOCS, "APP_DOCS does not name the folder with the contract")
class Examples(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.order = sections((Path(DOCS) / "앱_수신기_API_계약.md").read_text(encoding="utf-8"))
        self.fields = {number: values_in(text) for number, text in
                       sections((Path(DOCS) / "앱_수신기_API_필드.md").read_text(encoding="utf-8")).items()}
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.fake = MemoryReceiver(folder.name)

    def alike(self, ours, example, name=""):
        """The same fields and the same kinds of values. An example's list may be shorter. Null stands for anything."""
        if example is None or ours is None:
            return
        if isinstance(example, dict):
            self.assertEqual(set(ours), set(example), name)
            for key in example:
                self.alike(ours[key], example[key], f"{name}.{key}")
        elif isinstance(example, list):
            self.assertIsInstance(ours, list, name)
            for a in ours[:3] if example else ():
                self.alike(a, example[0], f"{name}[]")
        elif isinstance(example, (int, float)) and not isinstance(example, bool):
            self.assertIsInstance(ours, (int, float), name)
        else:
            self.assertIsInstance(ours, type(example), name)

    async def test_the_fields_of_every_message(self):
        examples = self.fields
        self.phone = await self.fake.connect()
        request, answer = examples[2]
        self.assertEqual(await self.phone.ask("PUT", "/api/v1/model", request), answer)
        self.alike(await self.phone.ask("GET", "/api/v1/status"), examples[1][0], "status")
        request, answer = examples[3]
        self.alike(await self.phone.ask("POST", "/api/v1/inspection", request), answer, "inspection")
        self.assertEqual(await self.phone.ask("PUT", "/api/v1/room", examples[4][0]), {})
        running, done = examples[5]
        self.alike(await self.phone.ask("GET", "/api/v1/devices"), running, "devices while scanning")
        while (devices := await self.phone.ask("GET", "/api/v1/devices"))["scan"]["state"] == "running":
            await app.asyncio.sleep(0.01)
        self.alike(devices, done, "devices")
        self.assertEqual(await self.phone.ask("POST", "/api/v1/stimulus", examples[6][0]), {})
        request, answer = examples[7]
        self.assertEqual(await self.phone.ask("POST", "/api/v1/spots", request), answer)

        camera = devices["devices"][0]["device_id"]
        start, promise, computing, finished = [v for v in values_in(self.order[4]) if "measure_id" in v or "body" in v]
        request = {**start["body"], "device_id": camera}
        self.alike(await self.phone.ask(start["method"], start["path"], request, confirm=True), promise, "measure")
        await self.phone.gone()
        self.phone = await self.fake.connect()
        path = f"/api/v1/measure/{request['measure_id']}"
        self.assertEqual(computing["state"], "computing")
        self.alike(await app.result_of(self.phone, request["measure_id"]), finished, "measure/{id}")
        self.assertEqual((await self.phone.ask("GET", path))["state"], finished["state"])

        self.alike(await self.phone.ask("GET", "/api/v1/result", {"device_id": camera}), examples[10][0], "result")
        self.alike(await self.phone.ask("GET", "/api/v1/next", {"device_id": camera}), examples[11][0], "next")
        request, promise, finished = examples[9]
        for transmitter in request["transmitters"]:
            transmitter["device_id"] = camera
        self.alike(await self.phone.ask("POST", "/api/v1/calibrate", request, confirm=True), promise, "calibrate")
        await self.phone.gone()
        self.phone = await self.fake.connect()
        self.alike(await app.result_of(self.phone, request["measure_id"]), finished, "calibrate result")
        request, answer = examples[12]
        self.assertEqual(await self.phone.ask("POST", "/api/v1/power", request), answer)

    async def test_the_tables_name_what_the_code_uses(self):
        order, fields = (Path(DOCS, f"앱_수신기_API_{name}.md").read_text(encoding="utf-8") for name in ("계약", "필드"))
        for uuid in (contract.SERVICE_UUID, contract.REQUEST_UUID, contract.ANSWER_UUID):
            self.assertIn(uuid, order)
        for name in contract.ApiError.NAMES:
            self.assertIn(f"| `{name}` |", order)
        for name in contract.FAIL_REASONS:
            self.assertIn(f"| `{name}` |", fields)
        for name in (*contract.SPACES, *contract.PLANES, *contract.SPOT_KINDS, *contract.SURFACES, *contract.STIMULI):
            self.assertIn(f"`{name}`", fields)
        for method, path in self.fake.api._handlers:
            self.assertIn(f"| `{path}` | {method} |", order)
        for name in FakeInstruments(self.fake.scenario, None).status():
            self.assertIn(f"`{name}`", fields)

    async def test_the_example_of_the_fragments(self):
        headers = re.findall(r"^((?:[0-9a-f]{2} ){3}[0-9a-f]{2}) ", self.order[3], flags=re.MULTILINE)
        ours = [fragment[:4].hex(" ") for fragment in split(7, b"x" * 40, 20)] + [ack(7).hex(" ")]
        self.assertEqual(headers, ours)
        self.assertEqual(Joiner(100).add(bytes.fromhex(headers[-1]))[0], 7)


if __name__ == "__main__":
    unittest.main()
