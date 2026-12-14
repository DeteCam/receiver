"""Bake the assembly steps of make_video.py into one data file for the web viewer in hw/anim/web/.  Design values.

Geometry: every item that make_video.build() draws, as triangles (positions as uint16 inside the item's box, uint16 or
uint32 indices).  Wires keep their polyline and radius; the viewer makes the tube and grows it.
Motion: each step is sampled RATE times a second through make_video.apply(), with make_video.place() replaced by a
recorder.  For each item the viewer gets what place() was given (offset, turn about the screw or ring axis), whether it is
shown, its opacity and how far a growing wire has grown, kept only around changes.  The head's nod and lift and the
offset of the whole receiver form one more track per step (they move every head item at once).
Words: step titles and captions come from make_video.STEPS; printed parts, screws and cable lengths from the tables of
hw/조립_순서.md, the print plates from hw/cad/print/README.md; electronics and wires from web_info.py (taken from hw/배선표.md).
  python3 hw/anim/export_web.py            # -> hw/anim/web/scene.js  (needs vtk and cadquery, like make_video.py)
"""
import base64
import datetime
import json
import math
import os
import re
import sys

import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import make_video as M  # noqa: E402  (puts hw/cad on the path too)
import web_info as I  # noqa: E402

RATE = 24                                   # samples per second of step time
OUT = os.path.join(HERE, "web", "scene.js")
SCREW_RE = re.compile(r"([NS]\d+)([cfshul]?)(n?)(?:_(\d+))?$")


# ---------------------------------------------------------------- tables in the documents
def plain(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    return s.replace("**", "").replace("`", "").strip()


def md_table(path, first):
    """Rows (dicts) of the first table in a markdown file whose first header cell is `first`."""
    rows, head = [], None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("|"):
                if head:
                    break
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if head is None:
                if cells[0] == first:
                    head = cells
                continue
            if set(cells[0]) <= set("-: "):
                continue
            rows.append(dict(zip(head, [plain(c) for c in cells])))
    if not rows:
        raise SystemExit(f"table '{first}' not found in {path}")
    return rows


def docs():
    asm = os.path.join(HW, "조립_순서.md")
    parts = {r["번호"]: r for r in md_table(asm, "번호")}
    screws = {r["기호"]: r for r in md_table(asm, "기호")}
    ports = {int(r["소자"]): r for r in md_table(asm, "소자")}
    plates = []
    for r in md_table(os.path.join(HW, "cad", "print", "README.md"), "판"):
        if "텍스처판" in r["판"]:                       # the same plate for a textured sheet
            continue
        codes = re.findall(r"\b([HBW]\d+[a-c]?)\b", r["올리는 부품"])
        plates.append(dict(key=r["판"].split("_")[0], name=r["판"], parts=codes, sheet=r["판 종류"], time=r["시간"],
                           grams=r["필라멘트"], what=r["올리는 부품"]))
    return parts, screws, ports, plates


# ---------------------------------------------------------------- what every item is
def part_code(n):
    m = re.match(r"H10_fin_(\d+)$", n)
    if m:
        k = int(m.group(1))
        return "H10c" if k == 16 else ("H10a" if k % 2 == 0 else "H10b")
    m = re.match(r"([HBW]\d+)_", n)
    return m.group(1) if m else None


def build_info(parts, screws, ports, plates):
    """info: key -> notes shown in the viewer;  of: item name -> key."""
    info, of = {}, {}
    plate_of = {}
    sd = {p: (i + 1, f) for i, (f, p) in enumerate(I.SD_ORDER)}
    for p in plates:
        for c in p["parts"]:
            plate_of[c] = p
    for code, r in parts.items():
        p = plate_of.get(code)
        d = dict(name=f"{r['이름']} ({code})", kind="출력", count=r["수량"], note=r["하는 일"])
        if p:
            d["plate"] = p["name"]
            if p["key"] in sd:
                d["sd"] = f"{sd[p['key']][0]:02d}번 판 · SD 카드 {sd[p['key']][1]}"
            else:
                d["sd"] = dict(I.LATER).get(p["key"], "")
        info[code] = d
    for sym, r in screws.items():
        if not re.match(r"[NS]\d+$", sym):
            continue
        spec = r["나사"]
        screw, _, nut = spec.partition(" + ")
        tight = I.TIGHTEN.get(sym) or I.TIGHTEN["N" if sym.startswith("N") else "S"]
        info[sym] = dict(name=f"{sym} 나사", kind="나사", spec=screw, count=r["수량"], note=r["쓰는 곳"], tight=tight)
        if nut:
            info[sym + "n"] = dict(name=f"{sym} 너트", kind="너트", spec=("M3 " + nut) if "M3" not in nut else nut,
                                   note=f"{sym} 나사를 받는 너트. " + I.NUT_NOTE)
    for n, it in M.SCENE.items():
        code = part_code(n)
        m = SCREW_RE.match(n)
        if code in info:
            of[n] = code
        elif m and m.group(1) in info:
            of[n] = m.group(1) + ("n" if m.group(3) and m.group(1) + "n" in info else "")
        elif n.startswith("film_"):
            k = int(n[5:])
            if k == 16:
                info[n] = dict(name="기준 안테나 필름", kind="안테나", note="가운데 날개(H10c)의 방 쪽 면에 붙인다. 두 단 사이 가운데 높이(고리 중심)에 세워진다. "
                               "Molex 146153 300 mm판, 35 × 9 mm, 제 접착면(3M 9077)으로 붙인다.")
            else:
                tier = "위" if k % 2 == 0 else "아래"
                info[n] = dict(name=f"필름 안테나 · 소자 {k}", kind="안테나",
                               note=f"{tier} 단 날개의 매끈한 면(출력할 때 판에 닿은 면, 설치하면 위를 봄)에 붙인다. 필름 모서리를 날개의 작은 홈 네 곳에 맞추고, "
                                    "케이블이 고리 안쪽을 보게 한 뒤 30초 눌러 준다. Molex 146153 300 mm판, 35 × 9 mm.")
            of[n] = n
        elif n.startswith("ufl_"):
            k = int(n[4:])
            if k == 16:
                info[n] = dict(name="기준 안테나 케이블", kind="선", label="기준", a="가운데 날개의 필름", b="윌킨슨 1 어댑터(U.FL)",
                               cable="필름에 달린 1.13 mm 케이블, 약 21 cm(셈)",
                               note="가운데 띠 위 등뼈를 따라 묶음 구멍으로 내려 윌킨슨 1로 보낸다.")
            else:
                r = ports[k]
                info[n] = dict(name=f"안테나 케이블 · 소자 {k}", kind="선", label=f"소자 {k}", a=f"소자 {k} 필름({r['단']} 단)",
                               b=f"SP16T 포트 {r['포트']} 어댑터", cable=f"필름에 달린 1.13 mm 케이블 300 mm판, 셈 길이 {r['합']}",
                               note="자기 단의 판 위에서 뒤쪽으로 비스듬히(약 45°) 등뼈에 모아, 판 뒤 묶음 구멍 → 두 레일 사이 → 뚜껑 아래로 "
                                    "내린다. U.FL은 눈으로 보며 수직으로 눌러 딸깍 꽂는다(테이프 없음).")
            of[n] = n
        else:
            base = n[:-5] if n.endswith("_park") else n
            if base in I.WIRES:
                lab, a, b, cable = I.WIRES[base]
                if base not in info:
                    info[base] = dict(name=f"{lab} 선", kind="선", label=lab, a=a, b=b, cable=cable,
                                      note=f"{a} → {b}. {cable}.")
                of[n] = base
            elif n in I.ITEMS:
                nm, kind, note = I.ITEMS[n]
                info[n] = dict(name=nm, kind=kind, note=note)
                of[n] = n
            else:
                raise SystemExit(f"no notes for item {n}: add it to web_info.py")
    return info, of


# ---------------------------------------------------------------- geometry
def mesh_arrays(pd):
    tf = vtk.vtkTriangleFilter()
    tf.SetInputData(pd)
    tf.PassLinesOff()
    tf.PassVertsOff()
    tf.Update()
    o = tf.GetOutput()
    pts = vtk_to_numpy(o.GetPoints().GetData()).astype(np.float64)
    tri = vtk_to_numpy(o.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    used = np.unique(tri)                                  # drop points that no triangle uses
    remap = np.full(len(pts), -1, np.int64)
    remap[used] = np.arange(len(used))
    return pts[used], remap[tri]


def geometry():
    blob = bytearray()
    items = []
    for n, it in M.SCENE.items():
        d = dict(n=n, c=[round(float(x), 3) for x in it.color], o=round(float(it.base_opacity), 3), g=it.group,
                 sp=round(float(it.actor.GetProperty().GetSpecular()), 2))
        if getattr(it, "axis", None) is not None:
            d["ax"] = [round(float(x), 4) for x in it.axis]
            d["hd"] = [round(float(x), 3) for x in it.head]
            d["len"] = float(it.length)
        if it.wire is not None:
            d["w"] = [[round(float(x), 2) for x in p] for p in it.wire]
            d["r"] = float(it.wire_r)
        else:
            pts, tri = mesh_arrays(it.pd)
            lo, hi = pts.min(0), pts.max(0)
            span = np.where(hi - lo > 1e-9, hi - lo, 1.0)
            q = np.round((pts - lo) / span * 65535.0).astype(np.uint16)
            wide = len(pts) > 65535
            idx = tri.astype(np.uint32 if wide else np.uint16)
            while len(blob) % 4:
                blob.append(0)
            d["po"] = len(blob)
            blob += q.tobytes()
            while len(blob) % 4:
                blob.append(0)
            d["io"] = len(blob)
            blob += idx.tobytes()
            d.update(nv=int(len(pts)), ni=int(idx.size), iw=4 if wide else 2, lo=[round(float(x), 4) for x in lo],
                     hi=[round(float(x), 4) for x in hi])
        items.append(d)
    return items, bytes(blob)


# ---------------------------------------------------------------- motion
def sample_steps():
    names = list(M.SCENE)
    rec = {}

    def place(it, st_, extra=(0, 0, 0), spin=0.0):
        off = np.array(extra, float) + np.array([0.0, 0.0, st_.lift.get(it.name, 0.0)])
        if it.group == "drive":
            off = off + np.array([0.0, st_.drive_dy, 0.0])
        rec[it.name] = (off, float(spin))
    M.place = place
    st = M.State()
    last = {n: (np.zeros(3), 0.0) for n in names}
    cur = {n: (0, round(float(M.SCENE[n].base_opacity), 3), 1.0, 0.0, 0.0, 0.0, 0.0) for n in names}
    rig_cur = (0.0, 0.0, 0.0, 0.0, 0.0)
    out = []
    for step in M.STEPS:
        dur = float(step["dur"])
        times = [i / RATE for i in range(int(math.floor(dur * RATE + 1e-9)) + 1)]
        if times[-1] > dur - 1e-9:
            times = times[:-1]
        times.append(dur + 1.0)                            # the state after the step, shown from t = dur on
        grows = {op[1]: (op[2], op[3]) for op in step["ops"] if op[0] == "grow"}
        samples, rigs = {n: [] for n in names}, []
        for t in times:
            rec.clear()
            M.apply(st, t, step, None)
            for n in names:
                it = M.SCENE[n]
                vis = n in rec
                if vis:
                    last[n] = rec[n]
                off, spin = last[n]
                g = 1.0
                if n in grows and t >= grows[n][0]:
                    t0, t1 = grows[n]
                    g = min(1.0, (t - t0) / max(1e-6, t1 - t0))
                samples[n].append((int(vis), round(float(it.actor.GetProperty().GetOpacity()), 3), round(g, 3),
                                   round(float(off[0]), 2), round(float(off[1]), 2), round(float(off[2]), 2), round(spin, 1)))
            rigs.append((round(float(st.nod), 3), round(float(st.head_dz), 2), round(float(st.whole[0]), 2),
                         round(float(st.whole[1]), 2), round(float(st.whole[2]), 2)))
        st.nod = 0.0
        ts = [round(t, 4) for t in times[:-1]] + [dur]
        tracks = {}
        for i, n in enumerate(names):
            s = samples[n]
            if all(x == cur[n] for x in s):
                continue
            tracks[i] = [[ts[j], *s[j]] for j in keep(s)]
            cur[n] = s[-1]
        rig = None
        if not all(x == rig_cur for x in rigs):
            rig = [[ts[j], *rigs[j]] for j in keep(rigs)]
            rig_cur = rigs[-1]
        out.append(dict(tracks=tracks, rig=rig))
    return out


def keep(s):
    k = [0]
    for i in range(1, len(s) - 1):
        if s[i] != s[i - 1] or s[i] != s[i + 1]:
            k.append(i)
    if len(s) > 1:
        k.append(len(s) - 1)
    return k


# ---------------------------------------------------------------- what happens in each step, one action at a time
def actions(step, info, of):
    acts = []

    def kind_of_fly(n):
        m = SCREW_RE.match(n)
        return "nut" if m and m.group(3) else "part"
    for op in step["ops"]:
        k = op[0]
        if k in ("screw", "screw_part"):
            fe = op[4] if len(op) > 4 else 1.0
            fs = op[5] if len(op) > 5 else 0.0
            how = "out" if fe < fs else ("part" if fe < 1.0 else ("finish" if fs > 0 else "full"))
            acts.append(dict(k="screw", items=[op[1]], t0=op[2], t1=op[3], how=how))
        elif k == "fly":
            acts.append(dict(k=kind_of_fly(op[1]), items=[op[1]], t0=op[3], t1=op[4]))
        elif k == "fly2":
            acts.append(dict(k="part", items=list(op[1]), t0=op[4], t1=op[6]))
        elif k == "show_fly":
            acts.append(dict(k="part", items=list(op[1]), t0=op[3], t1=op[4]))
        elif k == "grow":
            acts.append(dict(k="wire" if info[of[op[1]]]["kind"] == "선" else "part", items=[op[1]], t0=op[2], t1=op[3]))
        elif k == "ring_turn":
            acts.append(dict(k="turn", items=[op[1]], t0=op[4], t1=op[5]))
        elif k == "swap":
            acts.append(dict(k="plug", items=[op[2]], t0=op[3], t1=op[3] + 0.35))
        elif k == "head_down":
            acts.append(dict(k="move", items=[], t0=op[2], t1=op[3], text="머리를 받침 위로 내려놓기: 속 빈 축은 왼쪽 탑 축받이에, 허브는 오른쪽 탑 벽 앞에"))
        elif k == "slide_drive":
            acts.append(dict(k="move", items=["gearbox", "dshaft", "motor", "motor_caps"], t0=op[2], t1=op[3],
                             text="감속기 · 모터를 열린 쪽에서 밀어 넣으며 머리를 천천히 앞뒤로 돌려 D축 평면을 허브 구멍에 맞추기"))
        elif k == "unlift":
            acts.append(dict(k="move", items=[], t0=op[2], t1=op[3], text="받쳐 둔 물건을 치우고 뚜껑을 상자 위로 내리기"))
        elif k == "whole_fly":
            acts.append(dict(k="move", items=[], t0=op[2], t1=op[3], text="수신기를 거치대 선반에 얹기(받침 바닥 구멍 2개가 선반 돌기에 끼워짐)"))
        elif k == "nod":
            acts.append(dict(k="move", items=[], t0=0.0, t1=float(step["dur"]), text="−40° · 0° · +40°로 끄덕이며 닿는 곳 · 당기는 선이 없는지 보기"))
    acts.sort(key=lambda a: (a["t0"], a["t1"]))
    merged = []
    for a in acts:                                         # e.g. a fin and its film, a board and its pins
        b = merged[-1] if merged else None
        if b and b["k"] == a["k"] and a["k"] in ("part", "move") and abs(b["t0"] - a["t0"]) < 1e-6 and abs(b["t1"] - a["t1"]) < 1e-6:
            b["items"] += [n for n in a["items"] if n not in b["items"]]
        else:
            merged.append(a)
    # the n-th screw or nut of the same symbol in this step
    count, seen = {}, {}

    def group(a):
        m = SCREW_RE.match(a["items"][0])
        return (a["k"], m.group(1) + m.group(2) + m.group(3)) if m else (a["k"], a["text"] if "text" in a else of[a["items"][0]])
    for a in merged:
        if a["k"] in ("screw", "nut"):
            count[group(a)] = count.get(group(a), 0) + 1
    for a in merged:
        a["t0"], a["t1"] = round(float(a["t0"]), 3), round(float(a["t1"]), 3)
        if a["k"] in ("screw", "nut"):
            n = a["items"][0]
            g = group(a)
            seen[g] = seen.get(g, 0) + 1
            a["i"], a["of"] = seen[g], count[g]
            m = SCREW_RE.match(n)
            where = I.SCREW_WHERE.get(m.group(1) + m.group(2)) if m else None
            if where:
                a["where"] = where
        a["text"] = a.get("text") or action_text(a, info, of)
    same = {}
    for a in merged:
        if a["k"] == "part":
            same.setdefault(a["text"], []).append(a)
    for lst in same.values():
        if len(lst) > 1:
            for i, a in enumerate(lst):
                a["text"] += f" {i + 1}/{len(lst)}"
    return merged


def action_text(a, info, of):
    n = a["items"][0] if a["items"] else None
    d = info[of[n]] if n else {}
    k = a["k"]
    if k == "screw":
        how = {"part": "2~3바퀴만 넣어 둡니다", "finish": "마저 조입니다", "out": "풉니다", "full": "조입니다"}[a["how"]]
        return f"{d['name']} {a['i']}/{a['of']} · {d['spec']} · {how}"
    if k == "nut":
        return f"{d['name']} {a['i']}/{a['of']} 넣기 · {d['spec']}"
    if k == "wire":
        if n.endswith("_park"):
            return f"{d['label']} · {d['a']} 쪽만 꽂고 다른 끝은 위로 빼 두기"
        return f"{d['label']} · {d['a']} → {d['b']}"
    if k == "plug":
        return f"{d['label']} · 빼 둔 끝을 {d['b']}에 꽂기"
    if k == "turn":
        if n.startswith("H17"):
            return "위 잠금 고리를 위에서 볼 때 시계 방향으로 끝까지 돌려 잠그기(핀 8개가 날개 꼬리 구멍에)"
        return "아래 잠금 고리를 위에서 볼 때 반시계 방향으로 돌려 잠그기"
    names, cnt = [], {}
    many = len(a["items"]) > 3
    for x in a["items"]:
        if x in I.SUB and len(a["items"]) > 1:
            continue
        nm = info[of[x]]["name"]
        key = re.sub(r" · 소자 \d+$", "", nm) if many else nm       # a bundle: count fins and films, else keep the element number
        if key not in cnt:
            names.append(key)
            cnt[key] = 0
        cnt[key] += 1
    shown = [f"{n} {cnt[n]}개" if cnt[n] > 1 else n for n in names]
    if len(shown) <= 2:
        return " + ".join(shown)
    return f"{shown[0]} 묶음({', '.join(shown[1:])})"


def uses(acts, info, of):
    """What the step needs: info key -> number of items."""
    cnt = {}
    for a in acts:
        for n in a["items"]:
            if n in I.SUB:
                continue
            key = of[n]
            if a["k"] == "plug" or n.endswith("_park") and a["k"] == "wire":
                key = of[n]
            cnt.setdefault(key, set()).add(re.sub(r"^N1c_", "N1_", n[:-5] if n.endswith("_park") else n))
    return {k: len(v) for k, v in cnt.items()}


# ---------------------------------------------------------------- write
def main():
    M.REN = vtk.vtkRenderer()
    M.build()
    parts, screws, ports, plates = docs()
    info, of = build_info(parts, screws, ports, plates)
    items, blob = geometry()
    for d in items:
        d["k"] = of[d["n"]]
    motion = sample_steps()
    steps, first = [], {}
    for idx, (step, mo) in enumerate(zip(M.STEPS, motion)):
        acts = actions(step, info, of)
        use = uses(acts, info, of)
        if step["code"] not in ("0", "A1"):
            for key in use:
                first.setdefault(key, step["code"])
        pos, foc = step["view"]
        steps.append(dict(code=step["code"], title=step["title"], text=step["text"], dur=float(step["dur"]),
                          view=[[round(float(x), 2) for x in pos], [round(float(x), 2) for x in foc]],
                          orbit=float(next((op[1] for op in step["ops"] if op[0] == "orbit"), 0.0)),
                          labels=[dict(t=lab[0], p=[round(float(x), 2) for x in lab[1]], base=len(lab) > 2 and lab[2] == "base")
                                  for lab in step["labels"]],
                          note=step.get("note") or [], acts=acts, uses=use, tracks=mo["tracks"], rig=mo["rig"]))
    for key, code in first.items():
        info[key]["first"] = code
    sd = {p: (i + 1, f) for i, (f, p) in enumerate(I.SD_ORDER)}
    plate_list = []
    for p in plates:
        e = dict(p)
        if p["key"] in sd:
            e["order"], e["sd"] = sd[p["key"]][0], sd[p["key"]][1]
        else:
            e["later"] = dict(I.LATER).get(p["key"], "")
        plate_list.append(e)
    plate_list.sort(key=lambda e: e.get("order", 99))
    data = dict(made=datetime.date.today().isoformat(), rate=RATE, zp=float(M.ZP), fov=30, items=items, info=info, steps=steps, plates=plate_list,
                bin=base64.b64encode(blob).decode("ascii"))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("// made by hw/anim/export_web.py from make_video.py and the hw documents (design values). Do not edit by hand.\n")
        f.write("window.DETECAM_SCENE = ")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    nk = sum(len(tr) for s in steps for tr in s["tracks"].values())
    print(f"wrote {OUT}: {os.path.getsize(OUT) / 1e6:.2f} MB, {len(items)} items, geometry {len(blob) / 1e6:.2f} MB, "
          f"{nk} keyframes, {sum(len(s['acts']) for s in steps)} actions")


if __name__ == "__main__":
    main()
