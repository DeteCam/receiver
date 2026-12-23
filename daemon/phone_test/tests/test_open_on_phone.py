"""Starts open_on_phone.py with a stand-in for adb, and does what the phone's browser would do.

    python3 -m unittest test_open_on_phone
"""
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

PROGRAM = Path(__file__).resolve().parent.parent / "open_on_phone.py"
ADB = """#!/bin/sh
echo "$*" >> "$ADB_LOG"
case "$1" in devices) printf "List of devices attached\\n$ADB_PHONES\\n";; shell) echo "$ADB_CHROME";; esac
"""


class OpenOnPhone(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.log = self.folder / "adb.log"
        self.results = self.folder / "results"
        self.results.mkdir()
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            self.port = free.getsockname()[1]

    def start(self, phones="ABC\\tdevice", chrome="Starting: Intent", has_adb=True):
        tools = Path(tempfile.mkdtemp(dir=self.folder))
        if has_adb:
            (tools / "adb").write_text(ADB)
            (tools / "adb").chmod(0o755)
        environment = {**os.environ, "PATH": f"{tools}:/bin" if has_adb else str(tools), "ADB_LOG": str(self.log),
                       "ADB_PHONES": phones, "ADB_CHROME": chrome, "PYTHONUTF8": "1"}
        program = subprocess.Popen([sys.executable, PROGRAM, "--results", self.results, "--port", str(self.port)],
                                   env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
        self.addCleanup(program.communicate)
        self.addCleanup(program.kill)
        return program

    def refused(self, **setting):
        program = self.start(**setting)
        _, said = program.communicate(timeout=10)
        self.assertEqual(program.returncode, 1)
        return said

    def ask(self, path, data=None):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/{path}", data, timeout=5) as reply:
                return reply.status, reply.read()
        except urllib.error.HTTPError as error:
            error.close()
            return error.code, b""

    def test_what_is_missing_is_said(self):
        for expected, setting in {"adb가 없습니다": {"has_adb": False},
                                  "보이지 않습니다": {"phones": ""},
                                  "두 대 이상": {"phones": "ABC\\tdevice\\nDEF\\tdevice"},
                                  "허용한 뒤": {"phones": "ABC\\tunauthorized"},
                                  "(offline)": {"phones": "ABC\\toffline"},
                                  "does not exist": {"chrome": "Error: Activity class does not exist."}}.items():
            with self.subTest(expected):
                self.assertIn(expected, self.refused(**setting))

    def test_a_port_in_use_is_said(self):
        with socket.create_server(("127.0.0.1", self.port)):
            self.assertIn("--port", self.refused())

    def test_the_page_opens_and_the_results_come_back(self):
        program = self.start()
        self.assertIn(f"http://localhost:{self.port}/", program.stdout.readline())
        program.stdout.readline()

        self.assertIn(b'src="page.js"', self.ask("")[1])
        for name in ("style.css", "page.js", "trial.js", "link.js", "protocol.js", "sample_room.js"):
            self.assertEqual(self.ask(name)[0], 200, name)
        for name in ("open_on_phone.py", "tests/", "../run_receiver.py", "results/"):
            self.assertEqual(self.ask(name)[0], 404, name)

        content = json.dumps({"ended_with": "done"}).encode()
        name = "ble_trial_2026-05-01_1403.json"
        self.assertEqual(self.ask(f"results/{name}", content), (200, str(self.results.resolve() / name).encode()))
        self.assertEqual((self.results / name).read_bytes(), content)
        for path, wrong in ((f"results/{name}", b"no json"), ("results/../page.js", content), ("page.js", content)):
            self.assertEqual(self.ask(path, wrong)[0], 400, path)
        self.assertEqual([file.name for file in self.results.iterdir()], [name])

        program.send_signal(signal.SIGINT)
        program.wait(10)
        self.assertEqual(program.returncode, 0)
        port = f"tcp:{self.port}"
        calls = self.log.read_text().splitlines()
        self.assertEqual(calls[:2], ["devices", f"reverse {port} {port}"])
        self.assertTrue(calls[2].startswith("shell am start -n com.android.chrome/"))
        self.assertEqual(calls[3:], [f"reverse --remove {port}"])


if __name__ == "__main__":
    unittest.main()
