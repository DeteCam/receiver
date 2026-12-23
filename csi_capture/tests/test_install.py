"""How install_csi.sh and load_driver.sh work, with stand-ins for the programs that would change this computer."""
import hashlib
import lzma
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1]
KERNEL = "6.12.75+rpt-rpi-v8"
MODULES = ("compat/compat", "net/wireless/cfg80211", "net/mac80211/mac80211",
           "drivers/net/wireless/intel/iwlwifi/iwlwifi", "drivers/net/wireless/intel/iwlwifi/mvm/iwlmvm")
STAND_IN = """#!/bin/bash
echo "$(basename "$0") $*" >> "$CALLS"
case "$(basename "$0") $*" in
    "id "*) echo "${USER_NUMBER:-1000}" ;;
    "uname "*) echo "$KERNEL" ;;
    "sudo DEBIAN_FRONTEND="*) "${@:2}" ;;
    "sudo "*) "$@" || exit ;;
    "make -C build/feitcsi-iwlwifi install")
        for module in $MODULES; do
            mkdir -p "$(dirname "$DETECAM_ROOT/lib/modules/$KERNEL/updates/$module")"
            echo built > "$DETECAM_ROOT/lib/modules/$KERNEL/updates/$module.ko.xz"
        done ;;
    "make -C build/vespercsi install") echo built > "$DETECAM_ROOT/usr/local/bin/vespercsi" ;;
    "fetch_sources.sh "*)
        mkdir -p build/feitcsi-iwlwifi/firmware
        for name in -83.ucode -89.ucode .pnvm; do
            echo built > "build/feitcsi-iwlwifi/firmware/iwlwifi-ty-a0-gf-a0$name"
        done ;;
esac
[ "$(basename "$0")" != "${FAILS:-}" ]
"""
SOURCES = ("fetch_sources.sh", "build_driver.sh", "build_program.sh")


def made_from(folder):
    """What install_csi.sh compares: the sum of everything that decides what comes out of a build."""
    files = [folder / name for name in SOURCES] + sorted(folder.glob("driver/*.patch")) + \
        sorted(folder.glob("program/*.patch"))
    return "".join(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.relative_to(folder)}\n" for file in files)


class Script(unittest.TestCase):
    PROGRAMS = ()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.here, self.root, self.calls = (self.folder / name for name in ("csi_capture", "root", "calls"))
        for name in self.PROGRAMS:
            self.write(self.folder / "programs" / name, STAND_IN)
        self.environment = {**os.environ, "PATH": f"{self.folder}/programs:{os.environ['PATH']}", "KERNEL": KERNEL,
                            "CALLS": str(self.calls), "DETECAM_ROOT": str(self.root), "MODULES": " ".join(MODULES)}

    @staticmethod
    def write(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)

    def run_script(self, *command, **more):
        """(did it work, what was called, what it said)"""
        self.calls.write_text("")
        done = subprocess.run(command, capture_output=True, text=True, env={**self.environment, **more})
        called = [line.strip() for line in self.calls.read_text().splitlines()]
        return done.returncode == 0, called, done.stdout + done.stderr


class InstallTest(Script):
    PROGRAMS = ("id", "uname", "sudo", "make", "apt-get", "depmod", "sync")

    def setUp(self):
        super().setUp()
        for name in ("driver", "program"):
            self.write(self.here / name / "0001.patch", "first")
        for name in (*SOURCES, "load_driver.sh"):
            self.write(self.here / name, STAND_IN)
        shutil.copy(FOLDER / "install_csi.sh", self.here)
        self.new_receiver()
        self.prebuilt = self.here / "prebuilt" / KERNEL
        for module in MODULES:
            self.write(self.prebuilt / "updates" / f"{module}.ko.xz", "ready")
        for name in ("firmware/iwlwifi-ty-a0-gf-a0-89.ucode", "firmware/iwlwifi-ty-a0-gf-a0.pnvm", "vespercsi"):
            self.write(self.prebuilt / name, "ready")
        self.write(self.prebuilt / "made_from", made_from(self.here))

    def new_receiver(self):
        shutil.rmtree(self.root, ignore_errors=True)
        shutil.rmtree(self.here / "build", ignore_errors=True)
        for name in (f"lib/modules/{KERNEL}", "lib/firmware", "usr/local/bin"):
            (self.root / name).mkdir(parents=True)

    def install(self, *arguments, **more):
        worked, called, said = self.run_script(self.here / "install_csi.sh", *arguments, **more)
        return worked, [line for line in called if not line.startswith(("id", "uname", "sudo"))], said

    def installed(self):
        """What the files on the receiver say: ready, built, or both."""
        updates = [self.root / f"lib/modules/{KERNEL}/updates/{module}.ko.xz" for module in MODULES]
        firmware = [self.root / f"lib/firmware/iwlwifi-ty-a0-gf-a0{name}" for name in ("-89.ucode", ".pnvm")]
        return {file.read_text().strip() for file in (*updates, *firmware, self.root / "usr/local/bin/vespercsi")}

    def test_takes_the_ready_files(self):
        worked, called, said = self.install()
        self.assertTrue(worked, said)
        self.assertEqual(called, ["depmod", "sync", "load_driver.sh"])
        self.assertEqual(self.installed(), {"ready"})

    def test_builds_for_another_kernel(self):
        self.prebuilt.rename(self.here / "prebuilt/6.18.34+rpt-rpi-v8")
        worked, called, said = self.install()
        self.assertTrue(worked, said)
        self.assertEqual([line.split(" ")[0] for line in called],
                         ["apt-get", "apt-get", *SOURCES, "make", "make", "sync", "load_driver.sh"])
        self.assertEqual(self.installed(), {"built"})

    def test_builds_after_a_change_of_a_patch(self):
        self.install()
        (self.here / "build/old").touch()
        (self.here / "driver/0001.patch").write_text("second")
        self.assertIn("build_driver.sh", self.install()[1])
        self.assertFalse((self.here / "build/old").exists())
        self.assertEqual(self.installed(), {"built"})

    def test_builds_after_a_new_patch(self):
        (self.here / "program/0002.patch").write_text("new")
        self.assertIn("build_program.sh", self.install()[1])

    def test_a_second_run_does_nothing(self):
        self.install()
        worked, called, said = self.install()
        self.assertEqual((worked, called), (True, []))
        self.assertIn("already installed", said)

    def test_goes_on_after_a_failure(self):
        shutil.rmtree(self.prebuilt)
        self.assertFalse(self.install(FAILS="build_driver.sh")[0])
        self.assertFalse((self.here / "build/installed").exists())
        self.assertEqual(self.install()[1][-1], "load_driver.sh")

    def test_keeps_a_new_build_for_the_next_receiver(self):
        (self.here / "driver/0001.patch").write_text("second")
        worked, called, said = self.install("--keep")
        self.assertTrue(worked, said)
        self.assertIn("build_driver.sh", called)
        self.assertEqual((self.prebuilt / "made_from").read_text(), made_from(self.here))
        self.new_receiver()
        self.assertEqual(self.install()[1], ["depmod", "sync", "load_driver.sh"])
        self.assertEqual(self.installed(), {"built"})
        self.assertIn("build_driver.sh", self.install("--keep")[1], "--keep always builds")

    def test_tells_to_unplug_when_the_driver_stays(self):
        worked, _, said = self.install(FAILS="load_driver.sh")
        self.assertTrue(worked, said)
        self.assertIn("unplug it", said)
        self.assertTrue((self.here / "build/installed").exists())

    def test_not_as_the_administrator(self):
        self.assertEqual(self.install(USER_NUMBER="0")[:2], (False, []))


class LoadTest(Script):
    """/sys/module is a folder here. modprobe and rmmod change it like the kernel does."""
    PROGRAMS = ("uname", "systemctl", "sleep")
    MODPROBE = """#!/bin/bash
echo "modprobe $*" >> "$CALLS"
modules=$DETECAM_ROOT/sys/module
if [ "$1" = -r ]; then
    [ "$2" != "${STAYS:-}" ] && rm -r "${modules:?}/$2"
    exit
fi
mkdir "$modules"/{cfg80211,iwlwifi}
echo "${LOADS:-new}" | tee "$modules/cfg80211/srcversion" > "$modules/iwlwifi/srcversion"
[ -n "${NO_CARD:-}" ] || mkdir -p "$DETECAM_ROOT/sys/bus/pci/drivers/iwlwifi/0000:01:00.0/net/wlan0"
"""

    def setUp(self):
        super().setUp()
        self.write(self.folder / "programs/modprobe", self.MODPROBE)
        self.write(self.folder / "programs/rmmod", "#!/bin/bash\necho \"rmmod $*\" >> \"$CALLS\"\nexit 1\n")
        self.write(self.folder / "programs/modinfo", "#!/bin/bash\necho new\n")
        self.write(self.folder / "programs/systemctl", "#!/bin/bash\necho \"systemctl $*\" >> \"$CALLS\"\n"
                   "[ \"$1\" != is-active ] || echo \"${STATE:-inactive}\"\n")
        for module in ("iwlwifi", "iwlmvm", "brcmfmac", "mac80211", "cfg80211", "rfkill"):
            self.write(self.root / "sys/module" / module / "srcversion", "old\n")

    def load(self, **more):
        worked, called, said = self.run_script(FOLDER / "load_driver.sh", **more)
        return worked, [line for line in called if not line.startswith("uname")], said

    def test_changes_the_driver(self):
        worked, called, said = self.load()
        self.assertTrue(worked, said)
        self.assertEqual(called, ["systemctl is-active detecam-receiver.service", "modprobe -r iwlmvm",
                                  "modprobe -r iwlwifi", "modprobe -r brcmfmac", "modprobe -r mac80211",
                                  "modprobe -r cfg80211", "modprobe iwlwifi"])
        self.assertIn("the AX210 is ready", said)

    def test_the_receiver_lets_go_of_the_card(self):
        for state in "active", "activating":
            self.setUp()
            worked, called, said = self.load(STATE=state)
            self.assertTrue(worked, said)
            self.assertEqual(called[1], "systemctl stop detecam-receiver.service")
            self.assertEqual(called[-1], "systemctl start detecam-receiver.service")

    def test_a_driver_that_stays(self):
        worked, called, _ = self.load(STATE="active", STAYS="cfg80211")
        self.assertFalse(worked)
        self.assertNotIn("modprobe iwlwifi", called)
        self.assertEqual(called[-1], "systemctl start detecam-receiver.service")

    def test_notices_the_driver_of_the_kernel(self):
        worked, _, said = self.load(LOADS="old")
        self.assertFalse(worked)
        self.assertIn("cfg80211 is running, but it is not the one", said)

    def test_tells_when_there_is_no_card(self):
        worked, _, said = self.load(NO_CARD="yes")
        self.assertTrue(worked, said)
        self.assertIn("there is no AX210", said)


class PrebuiltTest(unittest.TestCase):
    """The files in prebuilt/ of this repository."""

    def test_they_fit_the_patches(self):
        self.assertEqual((FOLDER / "prebuilt" / KERNEL / "made_from").read_text(), made_from(FOLDER),
                         "Build again on a CM4 with install_csi.sh --keep, and commit prebuilt/ (README.md, section 4)")

    def test_they_are_for_the_kernel_of_the_image(self):
        for module in MODULES:
            with self.subTest(module):
                content = lzma.decompress((FOLDER / "prebuilt" / KERNEL / "updates" / f"{module}.ko.xz").read_bytes())
                self.assertEqual(content[:5] + content[18:20], b"\x7fELF\x02\xb7\x00")     # 64 bit, AArch64
                self.assertIn(b"\0vermagic=" + KERNEL.encode() + b" ", content)
        program = (FOLDER / "prebuilt" / KERNEL / "vespercsi").read_bytes()
        self.assertEqual(program[:5] + program[18:20], b"\x7fELF\x02\xb7\x00")


if __name__ == "__main__":
    unittest.main()
