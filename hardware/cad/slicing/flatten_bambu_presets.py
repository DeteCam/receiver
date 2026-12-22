"""Writes system presets of Bambu Studio to one file each, without inheritance (inherits, include). The three files in settings/ come
from this script.

    python3 flatten_bambu_presets.py <profiles/BBL folder of Bambu Studio> <settings folder>

profiles/BBL is resources/profiles/BBL in the folder of Bambu Studio (Linux Flatpak: share/BambuStudio/profiles/BBL).
"""
import json
import os
import sys

WANT = (("machine", "Bambu Lab X1 Carbon 0.4 nozzle", "machine_X1C_0.4.json"),
        ("process", "0.20mm Standard @BBL X1C", "process_0.20_Standard_X1C.json"),
        ("filament", "Generic PLA", "filament_Generic_PLA.json"))
META = ("name", "instantiation", "type", "from", "setting_id", "inherits", "include")


def load(base, kind, name):
    """Later values win: the parent (inherits), then the included pieces (include), then the preset's own values."""
    j = json.load(open(os.path.join(base, kind, name + ".json"), encoding="utf-8"))
    out = load(base, kind, j["inherits"]) if j.get("inherits") else {}
    for inc in j.get("include") or []:
        out.update({k: v for k, v in load(base, kind, inc).items() if k not in META})
    out.update({k: v for k, v in j.items() if k != "include"})
    return out


if __name__ == "__main__":
    base, dst = sys.argv[1], sys.argv[2]
    ver = json.load(open(base.rstrip("/") + ".json", encoding="utf-8")).get("version")
    for kind, name, fname in WANT:
        d = load(base, kind, name)
        d.pop("inherits", None)
        d["name"] = name
        json.dump(d, open(os.path.join(dst, fname), "w", encoding="utf-8"), ensure_ascii=False, indent=4)
        print("%s  (%d개 값, 설정 묶음 %s)" % (fname, len(d), ver))
