"""Opens the Bluetooth trial on the Android phone that is plugged into this computer.

    python3 open_on_phone.py [--results FOLDER] [--port 8765]

Chrome gives Bluetooth only to pages from https or from the phone itself (localhost). So this program serves the page,
and adb makes the port appear on the phone as one of its own. All of it goes through the cable, so no Wi-Fi is needed.
"""
import argparse
import contextlib
import json
import re
import shutil
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).resolve().parent
FILES = {"/", "/index.html", "/style.css", "/page.js", "/trial.js", "/link.js", "/protocol.js", "/sample_room.js"}
RESULT = re.compile(r"/results/(ble_trial_[0-9_-]+\.json)")
LARGEST_RESULT = 1_000_000
CHROME = "com.android.chrome/com.google.android.apps.chrome.Main"      # the phone's usual browser may be another one


class Problem(Exception):
    """Something that the user has to see to."""


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def __init__(self, results, *args, **options):
        self._results = results
        super().__init__(*args, directory=PAGE, **options)

    def send_head(self):
        if self.path in FILES:
            return super().send_head()
        return self.send_error(404)

    def do_POST(self):
        """The page hands over a result file."""
        name, size = RESULT.fullmatch(self.path), int(self.headers.get("Content-Length", 0))
        if not name or not 0 < size <= LARGEST_RESULT:
            return self.send_error(400)
        content = self.rfile.read(size)
        try:
            json.loads(content)
        except ValueError:
            return self.send_error(400)
        file = self._results / name[1]
        file.write_bytes(content)
        print(f"결과를 저장했습니다: {file}", flush=True)
        reply = str(file).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")       # a changed file must not be mixed with an old one
        super().end_headers()

    def log_message(self, *_):
        pass


def adb(*args):
    try:
        done = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        raise Problem("adb가 30초 동안 답하지 않습니다. USB 선을 뽑았다 꽂고 다시 하세요.") from None
    said = (done.stdout + done.stderr).strip()
    if done.returncode or "Error" in said:                  # am start reports an error with exit code 0
        raise Problem(f"adb {args[0]}이(가) 실패했습니다: {said}")
    return said


def find_phone():
    if not shutil.which("adb"):
        raise Problem("adb가 없습니다. 먼저 까세요: sudo apt install adb")
    phones = [line.split("\t") for line in adb("devices").splitlines() if "\t" in line]
    if not phones:
        raise Problem("폰이 보이지 않습니다. USB 선을 꽂고, 폰의 개발자 옵션에서 USB 디버깅을 켜세요.")
    if len(phones) > 1:
        raise Problem("폰이 두 대 이상 꽂혀 있습니다. 시험할 폰만 남기세요.")
    state = phones[0][1]
    if state == "unauthorized":
        raise Problem("폰이 이 컴퓨터를 믿을지 묻고 있습니다. 폰의 잠금을 풀고 허용한 뒤 다시 하세요.")
    if state != "device":
        raise Problem(f"폰을 쓸 수 없는 상태입니다({state}). USB 선을 뽑았다 꽂고 다시 하세요.")


def serve(port, results):
    try:
        return ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, results))
    except OSError as error:
        raise Problem(f"포트 {port}번을 열지 못했습니다({error.strerror}). --port로 다른 번호를 주세요.") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=Path.cwd(), help="folder for the results (default: this one)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not args.results.is_dir():
        parser.error(f"no such folder: {args.results}")
    port, address = f"tcp:{args.port}", f"http://localhost:{args.port}/"
    try:
        find_phone()
        with serve(args.port, args.results.resolve()) as server:
            adb("reverse", port, port)
            try:
                adb("shell", "am", "start", "-n", CHROME, "-a", "android.intent.action.VIEW", "-d", address)
                print(f"폰의 크롬에 {address} 가 열립니다. 시험이 끝날 때까지 USB 선을 꽂아 두세요.")
                print("끝내려면 Ctrl+C를 누르세요.", flush=True)
                server.serve_forever()
            except KeyboardInterrupt:
                print()
            finally:
                with contextlib.suppress(Problem):          # without the phone there is nothing to undo
                    adb("reverse", "--remove", port)
    except Problem as problem:
        raise SystemExit(str(problem)) from None


if __name__ == "__main__":
    main()
