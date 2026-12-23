"""Keeps the classifier's model that the phone brings from the server."""
import base64
import binascii
import hashlib
import json
import logging
import os
from pathlib import Path

from .contract import LARGEST_MODEL, ApiError
from .fields import bad


log = logging.getLogger(__name__)


class ModelStore:
    def __init__(self, folder, read=bytes):
        """read: makes a model from the content of its file, or raises ValueError."""
        self._folder, self._read = Path(folder), read
        self._label = self._folder / "model.json"           # version and sha256 of the file
        self.model = None
        if self.current():
            try:
                self.model = read(self.path.read_bytes())
            except (OSError, ValueError) as error:          # it is broken, or from another version of this program
                log.warning("the model is left out: %s", error)
                self._label.unlink()

    def current(self):
        """{"version", "sha256"}, or None while there is no model."""
        try:
            return json.loads(self._label.read_text())
        except FileNotFoundError:
            return None

    @property
    def path(self):
        label = self.current()
        return self._folder / f"{label['sha256']}.model" if label else None

    def put(self, version, sha256, data):
        """data: the file as base64. The old model stays until the new one is complete."""
        try:
            content = base64.b64decode(data, validate=True)
        except binascii.Error:
            raise bad("data: base64가 아닙니다") from None
        if len(content) > LARGEST_MODEL:
            raise ApiError("too_large", f"모델은 {LARGEST_MODEL}바이트까지 받습니다")
        if hashlib.sha256(content).hexdigest() != sha256.lower():
            raise bad("sha256이 받은 파일과 다릅니다")
        try:
            model = self._read(content)
        except ValueError as error:
            raise bad(f"data: 수신기가 읽을 수 없는 모델입니다 ({error})") from None
        old = self.path
        self._folder.mkdir(parents=True, exist_ok=True)
        _write(self._folder / f"{sha256.lower()}.model", content)
        _write(self._label, json.dumps({"version": version, "sha256": sha256.lower()}).encode())
        if old and old != self.path:
            old.unlink(missing_ok=True)
        self.model = model


def _write(path, content):
    """A power cut leaves either the old file or the new one."""
    draft = path.with_suffix(".part")
    with open(draft, "wb") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    draft.replace(path)
