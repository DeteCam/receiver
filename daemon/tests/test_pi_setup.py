"""Tests the card for the Raspberry Pi: what prepare_card.py writes, and what install_receiver.sh does with it.

The Raspberry Pi itself is not here. The install script runs in an empty folder, with stand-ins for the programs that
would change this computer. They write down how they were called.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SETUP = Path(__file__).resolve().parents[1] / "pi_setup"
sys.path.insert(0, str(SETUP))

from prepare_card import open_card

SCENARIO = "숙소_카메라_한_대.json"
UNKNOWN = "0123456789" * 4                  # a commit that this copy of the repository does not have
KEY = "ssh-ed25519 " + base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + bytes(32)).decode()
COMMAND_LINE = "console=serial0,115200 console=tty1 root=PARTUUID=1234-02 rootfstype=ext4 fsck.repair=yes rootwait\n"


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def git(self, *arguments, repository="receiver"):
        names = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "init.defaultBranch=main"]
        return subprocess.run(["git", *names, "-C", str(self.folder / repository), *arguments], check=True,
                              capture_output=True, text=True).stdout.strip()

    def make_repositories(self):
        """Small copies of the two repositories with one commit each. Returns the commit of the receiver's."""
        shutil.copytree(SETUP, self.folder / "receiver/daemon/pi_setup", ignore=shutil.ignore_patterns("__pycache__"))
        ai = self.make_repository("ai", {"model/camera_judge.py": "", "evaluation/large_table": "x"})
        return self.make_repository("receiver", {
            "daemon/run_receiver.py": "", f"daemon/scenarios/{SCENARIO}": "{}", "daemon/bluetooth_main.conf": "",
            "daemon/detecam-receiver.service": "[Service]\nExecStart=real\n", "daemon/ai_version.conf":
            f"AI_COMMIT={ai}\n", "firmware/README.md": "", "csi_capture/install_csi.sh": INSTALL_CSI,
            "simulation/localization_3d/grid_estimator.py": "", "simulation/images/large_picture": "x",
            "hardware/large_drawing": "x"})

    def make_repository(self, name, files):
        """Files that begin with #! can be run."""
        for file, text in files.items():
            path = self.folder / name / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            path.chmod(0o755 if text.startswith("#!") else 0o644)
        for command in ("init", "-q"), ("add", "."), ("commit", "-qm", "first"):
            self.git(*command, repository=name)
        return self.git("rev-parse", "HEAD", repository=name)


class CardTest(Folder):
    def setUp(self):
        super().setUp()
        self.card = self.folder / "bootfs"
        self.card.mkdir()
        for name in ("config.txt", "kernel8.img"):
            (self.card / name).touch()
        self.image("2026-04-13")
        (self.card / "cmdline.txt").write_text(COMMAND_LINE)
        for name in ("user-data", "meta-data", "network-config"):
            (self.card / name).write_text("# only comments, like in the image\n")
        self.key = self.folder / "id.pub"
        self.key.write_text(f"{KEY} somebody@laptop\n")

    def image(self, date, stage="stage2"):
        (self.card / "issue.txt").write_text(f"Raspberry Pi reference {date}\nGenerated using pi-gen, 12345, {stage}\n")

    def contents(self):
        return {str(path.relative_to(self.card)): path.read_bytes() for path in self.card.rglob("*") if path.is_file()}

    def prepare(self, *arguments, role="fake-receiver", commit=UNKNOWN, script=SETUP / "prepare_card.py", typed=None):
        command = [sys.executable, str(script), str(self.card), "--role", role, "--ssh-key", str(self.key), *arguments]
        if commit:
            command += ["--commit", commit]
        # Without a terminal getpass reads the password from the standard input
        return subprocess.run(command, capture_output=True, text=True, input=typed, start_new_session=True,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})

    def refuses(self, reason, *arguments, **options):
        before = self.contents()
        done = self.prepare(*arguments, **options)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn(reason, done.stderr)
        self.assertEqual(self.contents(), before)

    def user_data(self):
        first, text = (self.card / "user-data").read_text(encoding="utf-8").split("\n", 1)
        self.assertEqual(first, "#cloud-config")
        return json.loads(text)

    def test_fake_receiver(self):
        done = self.prepare()
        self.assertEqual(done.returncode, 0, done.stderr)
        user_data = self.user_data()
        self.assertEqual(user_data["hostname"], "detecam-fake")
        self.assertEqual(user_data["user"]["ssh_authorized_keys"], [KEY])
        settings = json.loads((self.card / "detecam/receiver.json").read_text())
        self.assertEqual(settings["serial"], "DC-FAKE")
        self.assertRegex(settings["pin"], r"^\d{6}$")
        self.assertIn(settings["pin"], done.stdout)
        self.assertNotIn("pcie_aspm", (self.card / "cmdline.txt").read_text())
        contents = self.contents()
        self.assertEqual(contents["detecam/install_receiver.sh"], (SETUP / "install_receiver.sh").read_bytes())
        self.assertFalse([name for name, data in contents.items() if b"somebody" in data or name.endswith(".new")])

    def test_every_installed_file_is_on_the_card(self):
        self.prepare()
        for command in self.user_data()["runcmd"]:
            for word in command:
                if word.startswith("/boot/firmware/"):
                    self.assertTrue((self.card / word.removeprefix("/boot/firmware/")).is_file(), word)

    def test_second_run_replaces_the_first(self):
        self.prepare("--wifi", "home", typed="correct horse\n")
        first = (self.card / "cmdline.txt").read_text()
        self.assertIn("cfg80211.ieee80211_regdom=KR", first)
        done = self.prepare("--serial", "DC-02", "--pin", "012345", role="receiver")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("They are replaced", done.stdout)
        second = (self.card / "cmdline.txt").read_text()
        self.assertEqual(second.count("\n"), 1)
        instance = (self.card / "meta-data").read_text().split()[1]
        self.assertEqual(second, f"{COMMAND_LINE.strip()} pcie_aspm=off ds=nocloud;i={instance}\n")
        self.assertNotIn(instance, first)
        settings = json.loads((self.card / "detecam/receiver.json").read_text())
        self.assertEqual(settings, {"serial": "DC-02", "pin": "012345"})
        self.assertFalse([name for name, data in self.contents().items() if b"correct horse" in data])

    def test_wifi(self):
        name, password = 'our "home" \\ 우리집', 'a"b\\c: #d\'e'
        done = self.prepare("--wifi", name, typed=password + "\n")
        self.assertEqual(done.returncode, 0, done.stderr)
        network = json.loads((self.card / "network-config").read_text(encoding="utf-8"))["network"]
        self.assertEqual(network["wifis"]["wlan0"]["access-points"], {name: {"password": password}})
        self.assertIn("eth0", network["ethernets"])
        self.assertNotIn(password, done.stdout + done.stderr)
        self.refuses("8 to 63", "--wifi", name, typed="short\n")
        self.refuses("network cable", "--wifi", name, role="receiver")

    def test_other_folders_are_left_alone(self):
        (self.card / "network-config").unlink()
        self.refuses("not the boot partition")
        (self.card / "network-config").touch()
        self.image("2026-04-13", stage="stage4")
        self.refuses("not Raspberry Pi OS Lite")
        (self.card / "issue.txt").write_text("something else\n")
        self.refuses("does not name")

    def test_finds_the_card_that_is_open(self):
        with self.assertRaisesRegex(SystemExit, "No Raspberry Pi OS card"):
            open_card(self.folder)
        (self.folder / "media/somebody/bootfs").mkdir(parents=True)                 # a card was here
        later = self.folder / "run/media/somebody/bootfs"
        shutil.copytree(self.card, later)
        self.assertEqual(open_card(self.folder), later)
        shutil.copytree(self.card, self.folder / "run/media/somebody/bootfs1")
        with self.assertRaisesRegex(SystemExit, "More than one card"):
            open_card(self.folder)

    def test_the_cm4_needs_its_image(self):
        self.image("2026-12-22")
        self.refuses("needs the image of 2026-04-13", role="receiver")
        self.assertEqual(self.prepare().returncode, 0)

    def test_keys(self):
        self.key.write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n-----END OPENSSH PRIVATE KEY-----\n")
        self.refuses("never the private one")
        self.key.unlink()
        self.refuses("No SSH public key")

    def test_commit_must_be_on_github(self):
        commit = self.make_repositories()
        script = self.folder / "receiver/daemon/pi_setup/prepare_card.py"
        self.refuses("is not on GitHub", commit=None, script=script)
        self.git("update-ref", "refs/remotes/origin/main", commit)
        self.assertEqual(self.prepare(commit=None, script=script).returncode, 0)
        self.assertIn(f"COMMIT={commit}\n", (self.card / "detecam/setup.conf").read_text(encoding="utf-8"))
        self.refuses("has no daemon/scenarios/other.json", "--scenario", "other.json", commit=None, script=script)
        self.refuses("Cannot tell which commit", commit="0123456", script=script)

    @unittest.skipUnless(shutil.which("cloud-init"), "cloud-init is not installed")
    def test_cloud_init_accepts_the_files(self):
        self.prepare("--wifi", "home", typed="correct horse\n")
        for kind, name in (("cloud-config", "user-data"), ("network-config", "network-config")):
            done = subprocess.run(["cloud-init", "schema", "-t", kind, "--config-file", str(self.card / name)],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


INSTALL_CSI = """#!/bin/bash
[ "$HOME" = /home/detecam ] || exit 1
[ -z "${BREAKS:-}" ] || { echo "make: *** Error 2"; exit 2; }
echo "The CSI driver and VesperCSI are installed."
"""

STAND_IN = """#!/bin/bash
echo "$(basename "$0") $*" >> "$CALLS"
case "$(basename "$0") $*" in
    "timedatectl "*) echo yes ;;
    "dpkg --print-architecture") echo arm64 ;;
    "systemctl is-active "*) echo "${STATE:-active}" ;;
    "dpkg-query "*) printf 'ii  linux-image-rpi-v8\\nun  linux-image-old\\nii  linux-headers-rpi-v8\\n' ;;
    "runuser -u detecam -- "*) "${@:4}" || exit ;;
esac
[ "$(basename "$0")" != "${FAILS:-}" ]
"""


class InstallTest(Folder):
    def setUp(self):
        super().setUp()
        self.commit = self.make_repositories()
        self.root, self.calls, programs = self.folder / "root", self.folder / "calls", self.folder / "programs"
        for name in ("etc/detecam", "etc/default", "etc/systemd/system", "etc/bluetooth", "opt/detecam",
                     "boot/firmware/detecam"):
            (self.root / name).mkdir(parents=True)
        (self.root / "boot/firmware/detecam/receiver.json").touch()
        (self.root / "boot/firmware/network-config").write_text("password")
        programs.mkdir()
        for name in ("apt-get", "apt-mark", "dpkg", "dpkg-query", "systemctl", "journalctl", "timedatectl", "chown",
                     "sleep", "sync", "runuser"):
            (programs / name).write_text(STAND_IN)
            (programs / name).chmod(0o755)
        # git takes the small copies instead of GitHub, and it trusts only them
        settings, lines = self.folder / "gitconfig", []
        for name in ("receiver", "ai"):
            lines += [f'[url "{(self.folder / name).as_uri()}"]', f"insteadOf = https://github.com/DeteCam/{name}",
                      "[safe]", f"directory = {self.folder / name}", f"directory = {self.folder / name}/.git"]
        settings.write_text("\n".join(lines), encoding="utf-8")
        self.environment = {**os.environ, "PATH": f"{programs}:{os.environ['PATH']}", "CALLS": str(self.calls),
                            "DETECAM_ROOT": str(self.root), "GIT_CONFIG_GLOBAL": str(settings),
                            "GIT_CONFIG_SYSTEM": os.devnull}

    def install(self, role, *arguments, **more):
        (self.root / "etc/detecam/setup.conf").write_text(
            f"ROLE={role}\nCOMMIT={self.commit}\nLOGIN_USER=detecam\nSCENARIO='{SCENARIO}'\n", encoding="utf-8")
        self.calls.write_text("")
        return subprocess.run(["bash", str(SETUP / "install_receiver.sh"), *arguments], capture_output=True, text=True,
                              env={**self.environment, **more})

    def options(self):
        return self.root / "etc/default/detecam-receiver"

    def test_fake_receiver(self):
        done = self.install("fake-receiver")
        self.assertEqual(done.returncode, 0, done.stderr)
        program = self.root / "opt/detecam/receiver"
        self.assertTrue((program / "daemon/run_receiver.py").is_file())
        self.assertTrue((program / "simulation/localization_3d/grid_estimator.py").is_file())
        self.assertFalse((program / "simulation/images").exists())
        self.assertFalse((program / "hardware").exists())
        self.assertFalse((self.root / "opt/detecam/ai").exists())
        self.assertEqual(self.options().read_text(encoding="utf-8"),
                         f"OPTIONS=--fake /opt/detecam/receiver/daemon/scenarios/{SCENARIO}\n")
        calls = self.calls.read_text()
        self.assertIn("systemctl enable detecam-receiver.service", calls)
        self.assertNotIn("apt-mark", calls)
        self.assertFalse((self.root / "boot/firmware/detecam").exists())
        self.assertNotIn("password", (self.root / "boot/firmware/network-config").read_text())
        self.assertTrue((self.root / "etc/detecam/setup-done").exists())
        self.assertTrue(done.stdout.endswith("detecam-receiver.service is active.\n"), done.stdout)

    def test_cm4(self):
        self.install("fake-receiver")
        self.assertIn("systemctl restart bluetooth\n", self.calls.read_text())
        done = self.install("receiver")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(self.options().exists())
        calls = self.calls.read_text()
        self.assertNotIn("systemctl restart bluetooth\n", calls)       # its settings have not changed
        self.assertIn("apt-mark hold linux-image-rpi-v8 linux-headers-rpi-v8\n", calls)
        self.assertLess(calls.index("apt-mark hold"), calls.index("apt-get install"))
        self.assertIn("libconfig11", calls)
        self.assertLess(calls.index("systemctl restart systemd-journald"), calls.index("journalctl --flush"))
        self.assertTrue((self.root / "opt/detecam/ai/model/camera_judge.py").is_file())
        self.assertFalse((self.root / "opt/detecam/ai/evaluation").exists())
        self.assertEqual((self.root / "etc/NetworkManager/conf.d/90-detecam.conf").read_text(),
                         "[keyfile]\nunmanaged-devices+=driver:iwlwifi\n")
        self.assertIn("systemctl reload NetworkManager\n", calls)

    def test_installs_the_csi_driver_without_a_restart(self):
        done = self.install("receiver")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLess(done.stdout.index("The CSI driver and VesperCSI are installed."), done.stdout.index("Done."))
        self.assertNotIn("reboot", self.calls.read_text())
        self.assertTrue((self.root / "etc/detecam/setup-done").exists())

    def test_shows_the_log_when_the_program_did_not_start(self):
        done = self.install("receiver", STATE="activating")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Done. detecam-receiver.service is activating.\n", done.stdout)
        self.assertIn("journalctl -u detecam-receiver.service -n 20", self.calls.read_text())
        self.install("receiver")
        self.assertNotIn("journalctl -u detecam-receiver.service", self.calls.read_text())

    def test_goes_on_when_the_csi_driver_cannot_be_installed(self):
        done = self.install("receiver", BREAKS="yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("The CSI driver is not installed", done.stdout)
        self.assertIn("Done.", done.stdout)
        self.assertTrue((self.root / "etc/detecam/setup-done").exists())

    def test_starts_over_after_a_failure(self):
        self.assertNotEqual(self.install("fake-receiver", FAILS="chown").returncode, 0)
        self.assertFalse((self.root / "etc/detecam/setup-done").exists())
        self.assertFalse((self.root / "opt/detecam/receiver").exists())
        self.assertTrue((self.root / "boot/firmware/detecam").exists())
        self.assertEqual(self.install("fake-receiver").returncode, 0)

    def test_starts_over_with_the_folders_of_another_user(self):
        """The program belongs to the user who logs in, and the first boot runs the script as the administrator."""
        self.assertNotEqual(self.install("receiver", FAILS="systemctl").returncode, 0)
        self.assertTrue((self.root / "opt/detecam/ai").is_dir())
        done = self.install("receiver", GIT_TEST_ASSUME_DIFFERENT_OWNER="1")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_changes_to_a_newer_commit(self):
        self.install("fake-receiver")
        (self.folder / "receiver/daemon/run_receiver.py").write_text("newer")
        self.git("commit", "-qam", "second")
        done = self.install("fake-receiver", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.root / "opt/detecam/receiver/daemon/run_receiver.py").read_text(), "newer")
        self.assertTrue(os.access(self.root / "usr/local/sbin/detecam-install-receiver", os.X_OK))


if __name__ == "__main__":
    unittest.main()
