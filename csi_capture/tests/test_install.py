"""The order in which install_csi.sh works, with stand-ins for the programs that would build and install."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
STAND_IN = """#!/bin/bash
echo "$(basename "$0") $*" >> "$CALLS"
case "$(basename "$0")" in
    id) echo "${USER_NUMBER:-1000}" ;;
    sudo) "$@" ;;
esac
[ "$(basename "$0")" != "${FAILS:-}" ]
"""
FETCH = """
mkdir -p build/feitcsi-iwlwifi/firmware build/vespercsi
touch build/feitcsi-iwlwifi/firmware/iwlwifi-ty-a0-gf-a0-83.ucode
cp "$(command -v make)" build/vespercsi/configure
"""


class InstallTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        folder = Path(folder.name)
        self.here, self.calls, programs = folder / "csi_capture", folder / "calls", folder / "programs"
        programs.mkdir()
        for name in ("id", "sudo", "make", "cp"):
            self.script(programs / name, STAND_IN + ('exec /bin/cp "$@"\n' if name == "cp" else ""))
        self.here.mkdir()
        shutil.copy(FOLDER / "install_csi.sh", self.here)
        self.script(self.here / "fetch_sources.sh", STAND_IN + FETCH)
        self.script(self.here / "build_driver.sh", STAND_IN)
        for name in ("driver", "program"):
            (self.here / name).mkdir()
            (self.here / name / "0001.patch").write_text("first")
        self.environment = {**os.environ, "PATH": f"{programs}:{os.environ['PATH']}", "CALLS": str(self.calls)}

    @staticmethod
    def script(path, text):
        path.write_text(text)
        path.chmod(0o755)

    def install(self, **more):
        """(did it work, what was called)"""
        self.calls.write_text("")
        # The firmware would go to /lib/firmware of this computer
        self.script(self.here.parent / "programs/cp",
                    STAND_IN + 'case "$*" in */lib/firmware/) ;; *) /bin/cp "$@" ;; esac\n')
        done = subprocess.run([self.here / "install_csi.sh"], capture_output=True, text=True,
                              env={**self.environment, **more})
        called = [line for line in self.calls.read_text().splitlines() if not line.startswith(("id", "make", "cp"))]
        return done.returncode == 0, called

    def test_builds_then_installs(self):
        worked, called = self.install()
        self.assertTrue(worked)
        self.assertEqual([line.strip() for line in called], [
            "fetch_sources.sh", "build_driver.sh", "configure --targets=vespercsi",
            "sudo make -C build/feitcsi-iwlwifi install",
            "sudo cp build/feitcsi-iwlwifi/firmware/iwlwifi-ty-a0-gf-a0-83.ucode /lib/firmware/",
            "sudo make -C build/vespercsi install"])

    def test_a_second_run_does_nothing(self):
        self.install()
        self.assertEqual(self.install(), (True, []))

    def test_a_new_patch_builds_all_again(self):
        self.install()
        (self.here / "build/old").touch()
        (self.here / "driver/0001.patch").write_text("second")
        self.assertEqual(len(self.install()[1]), 6)
        self.assertFalse((self.here / "build/old").exists())

    def test_goes_on_after_a_failure(self):
        self.assertFalse(self.install(FAILS="build_driver.sh")[0])
        self.assertFalse((self.here / "build/installed").exists())
        self.assertEqual(self.install()[1][-1], "sudo make -C build/vespercsi install")

    def test_not_as_the_administrator(self):
        self.assertEqual(self.install(USER_NUMBER="0"), (False, []))


if __name__ == "__main__":
    unittest.main()
