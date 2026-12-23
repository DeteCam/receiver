"""Runs the code that the patches change, original and patched, on the losses they are meant to stop.

Needs the sources (./fetch_sources.sh) and gcc. The VesperCSI part also needs its libraries (see README.md).
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import csi_record

CHECKS = HERE / "patch_checks"
DRIVER = HERE.parent / "build" / "feitcsi-iwlwifi"
PROGRAM = HERE.parent / "build" / "vespercsi"
VENDOR_CMD = "drivers/net/wireless/intel/iwlwifi/mvm/vendor-cmd.c"
CUT_FROM = "static void iwl_mvm_csi_free_pages("
CUT_TO = "void iwl_mvm_send_roaming_forbidden_event("


def run(*command, **options):
    return subprocess.run([str(part) for part in command], check=True, capture_output=True, text=True, **options).stdout


def original(tree, path):
    return run("git", "-C", tree, "show", f"HEAD:{path}")


@unittest.skipUnless(DRIVER.exists() and shutil.which("gcc"), "needs ./fetch_sources.sh and gcc")
class DriverRecordAssembly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        for name, source in (("original", original(DRIVER, VENDOR_CMD)), ("patched", (DRIVER / VENDOR_CMD).read_text())):
            build = Path(cls.folder.name, name)
            build.mkdir()
            cut = source[source.index(CUT_FROM):source.index(CUT_TO)]
            (build / "cut_out.c").write_text(cut)
            run("gcc", "-Wall", "-Wextra", "-Wno-sign-compare", "-g", "-fsanitize=address,undefined", "-I", build,
                "-o", build / "check", CHECKS / "driver_record_assembly.c")

    def result(self, name, notifications):
        """(whole records delivered, kernel warnings)"""
        return tuple(int(number) for number in run(Path(self.folder.name, name, "check"), *notifications.split()).split())

    def compare(self, notifications, original_result, patched_result):
        self.assertEqual(self.result("original", notifications), original_result, "original")
        self.assertEqual(self.result("patched", notifications), patched_result, "patched")

    def test_nothing_lost(self):
        self.compare("H 1/1 " * 5, (5, 0), (5, 0))

    def test_one_lost_chunk_costs_one_record(self):
        self.compare("H 1/1 H - H 1/1 H 1/1 H 1/1", (3, 2), (4, 0))

    def test_lost_header(self):
        self.compare("H 1/1 H 1/1 1/1 H 1/1 H 1/1", (4, 1), (4, 0))

    def test_lost_last_chunk(self):
        self.compare("H 1/3 2/3 3/3 H 1/3 2/3 - H 1/3 2/3 3/3 H 1/3 2/3 3/3", (2, 2), (3, 0))

    def test_lost_middle_chunk_never_gives_a_truncated_record(self):
        self.compare("H 1/3 2/3 3/3 H 1/3 - 3/3 H 1/3 2/3 3/3 H 1/3 2/3 3/3", (3, 0), (3, 0))

    def test_lost_last_chunk_and_next_header(self):
        self.compare("H 1/3 2/3 3/3 H 1/3 2/3 - - 1/3 2/3 3/3 H 1/3 2/3 3/3", (2, 2), (2, 0))

    def test_sixteen_chunks(self):
        whole = "H " + " ".join(f"{chunk}/16" for chunk in range(1, 17)) + " "
        self.compare(whole * 3, (0, 3), (3, 0))


def libraries():
    return shutil.which("pkg-config") and not subprocess.run(
        ["pkg-config", "--exists", "libnl-3.0", "libnl-genl-3.0", "libconfig"]).returncode


@unittest.skipUnless(PROGRAM.exists() and shutil.which("gcc") and libraries(), "needs ./fetch_sources.sh and the libraries")
class Program(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        unpatched = Path(cls.folder.name, "unpatched")
        shutil.copytree(PROGRAM, unpatched)
        run("git", "-C", unpatched, "checkout", "-q", "HEAD", "--", "src", "include")
        shutil.rmtree(unpatched / "build/include", ignore_errors=True)
        cls.checks = {"original": cls.build(unpatched), "patched": cls.build(PROGRAM)}

    @classmethod
    def build(cls, tree):
        if not (tree / "build/include/vespercsi").exists():
            run("./configure", "--targets=vespercsi", cwd=tree)
        check = Path(cls.folder.name, f"check_{tree.name}")
        sources = [path for path in sorted((tree / "src/vespercsi").glob("*.c")) if path.name != "vespercsi.c"]
        flags = run("pkg-config", "--cflags", "--libs", "libnl-3.0", "libnl-genl-3.0", "libconfig").split()
        run("gcc", "-Wall", *(f"-I{tree / part}" for part in ("include", "src", "lib", "build/include")), "-o",
            check, CHECKS / "program_shutdown.c", *sources, *flags, "-ldl", "-lpthread")
        return check

    def records_written(self, name, count, subcarriers=56):
        output = Path(self.folder.name, f"{name}_{count}_{subcarriers}.csi")
        command = [self.checks[name], output, str(count), str(subcarriers)]
        subprocess.run(command, check=True, capture_output=True, timeout=30)
        records, skipped = csi_record.read_file(output)
        self.assertEqual((skipped, {record.csi.shape for record in records} - {(2, 1, subcarriers)}), (0, set()))
        return len(records)

    def test_stopping_writes_every_record(self):
        # The original loses them only if it is stopped before its writer has caught up, so it gets a few tries
        self.assertTrue(any(self.records_written("original", 9000) < 9000 for _ in range(10)))
        self.assertEqual(self.records_written("patched", 9000), 9000)

    def test_takes_wide_packets(self):
        for subcarriers in (996, 1992):
            self.assertEqual(self.records_written("original", 50, subcarriers), 0)
            self.assertEqual(self.records_written("patched", 50, subcarriers), 50)


if __name__ == "__main__":
    unittest.main()
