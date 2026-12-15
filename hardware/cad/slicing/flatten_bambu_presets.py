"""Bambu Studio의 시스템 설정을 상속(inherits · include) 없이 한 파일로 편다. settings/의 세 파일을 이것으로 만들었다.

    python3 flatten_bambu_presets.py <Bambu Studio의 profiles/BBL 폴더> <settings 폴더>

profiles/BBL 폴더는 Bambu Studio 설치 폴더의 resources/profiles/BBL(리눅스 Flatpak은 share/BambuStudio/profiles/BBL)이다.
"""
import json
import os
import sys

WANT = (("machine", "Bambu Lab X1 Carbon 0.4 nozzle", "machine_X1C_0.4.json"),
        ("process", "0.20mm Standard @BBL X1C", "process_0.20_Standard_X1C.json"),
        ("filament", "Generic PLA", "filament_Generic_PLA.json"))
META = ("name", "instantiation", "type", "from", "setting_id", "inherits", "include")


def load(base, kind, name):
    """부모(inherits) → 끼워 넣는 조각(include) → 자기 값 순서로 덮어쓴다."""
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
