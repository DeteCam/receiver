"""What every item of the assembly scene is: names and counts from hardware/조립_준비물.md (printed parts, screws), the port pairs
from hardware/배선표.md, the print plates from hardware/cad/print/README.md and the electronics and wires from
web_viewer_notes.py (taken from hardware/배선표.md).
Shared by export_web_viewer_data.py (the web viewer) and make_assembly_video.py (the parts introduction cards).  Design values."""
import os
import re

import web_viewer_notes as I

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.normpath(os.path.join(HERE, ".."))
SCREW_RE = re.compile(r"((?:[NS]|BP)\d+b?)([cfshul]?)(n?)(?:_(\d+))?$")   # S2b (second hub set screw), BP1..3 (ball plungers)
VARIANT_RE = re.compile(r"_(park|loose|up\d+|m\d+|lo|drop|tail|end|out|on)$")   # in-between shapes or parts of one wire: parked
                                                    # end, plug not on yet, lifted shelf or lid; the 6 base wires laid part by part (E/F)


def base_name(n):
    """The wire an in-between shape belongs to (dup_sp1_up70 -> dup_sp1)."""
    return VARIANT_RE.sub("", n)


# ---------------------------------------------------------------- tables in the documents
def plain(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    return s.replace("**", "").replace("`", "").strip()


def md_table(path, *first):
    """Rows (dicts) of the first table in a markdown file whose header starts with the cells `first`."""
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
                if tuple(cells[:len(first)]) == first:
                    head = cells
                continue
            if set(cells[0]) <= set("-: "):
                continue
            rows.append(dict(zip(head, [plain(c) for c in cells])))
    if not rows:
        raise SystemExit(f"table '{' | '.join(first)}' not found in {path}")
    return rows


def docs():
    ready = os.path.join(HW, "조립_준비물.md")
    parts = {r["번호"]: r for r in md_table(ready, "번호")}
    screws = {r["기호"]: r for r in md_table(ready, "기호")}
    ports = {int(r["소자"]): r for r in md_table(os.path.join(HW, "배선표.md"), "소자")}
    plates, keys = [], set()
    for r in md_table(os.path.join(HW, "cad", "print", "README.md"), "판", "올리는 부품"):
        key = r["판"].split("_")[0]
        if key in keys:                                 # one file per plate (06판 too), all for the textured PEI sheet
            raise SystemExit(f"two rows for {key} in the plate table of hardware/cad/print/README.md")
        keys.add(key)
        codes = re.findall(r"\b([HBWT]\d+[a-c]?)\b", r["올리는 부품"])        # T1 (gap gauge, a tool)
        plates.append(dict(key=key, name=r["판"], parts=codes, color=r["색"], sheet=r["판 종류"], time=r["시간"], grams=r["필라멘트"],
                           what=r["올리는 부품"]))
    return parts, screws, ports, plates


def sd_files():
    """Plate key ('06판') -> (number on the SD card, file), from web_viewer_notes.SD_ORDER (one file per plate)."""
    out = {}
    for f, key in I.SD_ORDER:
        if key in out:
            raise SystemExit(f"two SD card files for {key} in web_viewer_notes.SD_ORDER")
        out[key] = (int(f[:2]), f)
    return out


# ---------------------------------------------------------------- what every item is
def part_code(n):
    m = re.match(r"H10_fin_(\d+)$", n)
    if m:
        k = int(m.group(1))
        return "H10c" if k == 16 else ("H10a" if k % 2 == 0 else "H10b")
    m = re.match(r"([HBWT]\d+)_", n)
    return m.group(1) if m else None


def build_info(scene, parts, screws, ports, plates):
    """info: key -> notes shown in the viewer;  of: item name -> key."""
    info, of = {}, {}
    plate_of = {}
    sd = sd_files()
    for p in plates:
        for c in p["parts"]:
            plate_of[c] = p
    for code, r in parts.items():
        p = plate_of.get(code)
        d = dict(name=f"{r['이름']} ({code})", kind="출력", count=r["수량"], note=r["하는 일"])
        if p:
            d["plate"] = p["name"]
            if p["key"] in sd:
                d["sd"] = f"SD 카드 {sd[p['key']][1]}"
            else:
                d["sd"] = dict(I.LATER).get(p["key"], "")
        info[code] = d
    last = {}
    for key, r in screws.items():
        for sym in key.split(" · "):                  # "BP1 · BP2" is one row for two ball plungers
            if not re.match(r"(?:[NS]|BP)\d+b?$", sym):
                continue
            spec = r["나사"]
            kind_ = re.match(r"[A-Z]+", sym).group(0)
            if spec.startswith("같은") and kind_ in last:  # "같은 볼 플런저": the spec of the row before
                spec = last[kind_]
            last[kind_] = spec
            screw, _, nut = spec.partition(" + ")
            tight = I.TIGHTEN.get(sym) or I.TIGHTEN["N" if sym.startswith("N") else "S"]
            name = f"{sym} 볼 플런저" if sym.startswith("BP") else f"{sym} 나사"
            count = "1" if " · " in key else r["수량"]
            info[sym] = dict(name=name, kind="나사", spec=screw, count=count, note=r["쓰는 곳"], tight=tight)
            if nut and "와셔" not in nut:              # a washer is drawn and named as its own item (washer_s12, washer_s13)
                info[sym + "n"] = dict(name=f"{sym} 너트", kind="너트", spec=("M3 " + nut) if "M3" not in nut else nut,
                                       note=f"{sym} 나사를 받는 너트. " + I.NUT_NOTE)
    for n, it in scene.items():
        code = part_code(n)
        m = SCREW_RE.match(n)
        if code in info:
            of[n] = code
        elif m and m.group(1) in info:
            of[n] = m.group(1) + ("n" if m.group(3) and m.group(1) + "n" in info else "")
        elif n.startswith("film_"):
            k = int(n[5:])
            if k == 16:
                info[n] = dict(name="기준 안테나 필름", kind="안테나", note="가운데 날개(H10c)의 방 쪽 면(출력할 때 맨 위에 있던 다림질한 면)에 붙인다. "
                               "붙이기 전에 다른 날개처럼 필름 자리를 알코올(IPA)로 닦는다. 두 단 사이 가운데 높이(고리 중심)에 세워진다. "
                               "Molex 146153 300 mm판, 35 × 9 mm, 제 접착면(3M 9077)으로 붙인다.")
            else:
                tier = "위" if k % 2 == 0 else "아래"
                info[n] = dict(name=f"필름 안테나 · 소자 {k}", kind="안테나",
                               note=f"{tier} 단 날개에서 출력할 때 맨 위에 있던 면(다림질한 매끈한 면, 설치하면 위를 봄)에 붙인다. 텍스처 판에 닿았던 "
                                    "무늬 면에는 붙이지 않는다. 붙이기 전에 필름 자리(작은 홈 네 곳이 표시하는 9 × 35 mm)를 알코올(IPA)로 "
                                    "닦고 말린다. 필름 모서리를 날개의 작은 홈 네 곳에 맞추고, "
                                    "케이블이 고리 안쪽을 보게 한 뒤 30초 눌러 준다. Molex 146153 300 mm판, 35 × 9 mm.")
            of[n] = n
        elif n.startswith("ufl_"):
            k = int(n[4:])
            if k == 16:
                info[n] = dict(name="기준 안테나 케이블", kind="선", label="기준", a="가운데 날개의 필름", b="윌킨슨 1 어댑터(U.FL)",
                               cable="필름에 달린 1.13 mm 케이블, 약 21 cm(계산값)",
                               note="가운데 띠 위 등뼈를 따라 묶음 구멍으로 내려 윌킨슨 1로 보낸다.")
            else:
                r = ports[k]
                info[n] = dict(name=f"안테나 케이블 · 소자 {k}", kind="선", label=f"소자 {k}", a=f"소자 {k} 필름({r['단']} 단)",
                               b=f"SP16T 포트 {r['포트']} 어댑터", cable=f"필름에 달린 1.13 mm 케이블 300 mm판, 계산한 길이 {r['합']}",
                               note="자기 단의 판 위에서 뒤쪽으로 비스듬히(약 45°) 등뼈에 모아, 판 뒤 묶음 구멍 → 두 레일 사이 → 뚜껑 아래로 "
                                    "내린다. U.FL은 눈으로 보며 수직으로 눌러 딸깍 꽂는다(테이프 없음).")
            of[n] = n
        else:
            base = base_name(n)
            base = I.SAME.get(base, base)               # the cord in its four shapes is one cord
            if base in I.WIRES:
                lab, a, b, cable = I.WIRES[base]
                if base not in info:
                    info[base] = dict(name=lab if lab.endswith("줄") else f"{lab} 선", kind="선", label=lab, a=a, b=b, cable=cable,
                                      note=f"{a} → {b}. {cable}.")
                of[n] = base
            elif n in I.ITEMS or base in I.ITEMS:
                key = n if n in I.ITEMS else base           # P1 with its plug out of the door is the same cable
                nm, kind, note = I.ITEMS[key]
                info[key] = dict(name=nm, kind=kind, note=note)
                of[n] = key
            else:
                raise SystemExit(f"no notes for item {n}: add it to web_viewer_notes.py")
    return info, of


# ---------------------------------------------------------------- the parts introduction (parts_intro_cards.py)
def bounds(scene, names):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for n in names:
        b = scene[n].pd.GetBounds()
        for a in range(3):
            lo[a], hi[a] = min(lo[a], b[2 * a]), max(hi[a], b[2 * a + 1])
    return lo, hi


def extents(scene, names):
    """Size of a part along its own main directions (a fin stands at 45 deg, its box in x y z would be too big), largest first."""
    import numpy as np
    from vtk.util.numpy_support import vtk_to_numpy
    pts = np.vstack([vtk_to_numpy(scene[n].pd.GetPoints().GetData()) for n in names]).astype(float)
    c = pts - pts.mean(0)
    _, vec = np.linalg.eigh(np.cov(c.T))
    q = c @ vec
    best = None
    for d in (pts.max(0) - pts.min(0), q.max(0) - q.min(0)):       # the box in x y z, or along the main directions: the smaller
        if best is None or np.prod(d) < np.prod(best):
            best = d
    return sorted(best.tolist(), reverse=True)


def count_text(c):
    """'4 + 4' (screw + nut) -> '나사 4개 + 너트 4개', '8' -> '8개'; other words stay."""
    m = re.fullmatch(r"(\d+) \+ (\d+)", c.strip())
    if m:
        return f"나사 {m.group(1)}개 + 너트 {m.group(2)}개"
    return f"{c}개" if re.fullmatch(r"\d+", c.strip()) else c


def intro_cards(scene, info):
    """code -> [card] for the intro steps: what the card beside the part says (design values; photos are the seller's)."""
    import parts_intro_cards as IP
    out = {}
    sd = sd_files()
    for code, title, kind, entries, dur in IP.steps():
        cards = []
        for e in entries:
            key = e["key"]
            d = info.get(key, {})
            c = dict(key=key, kind=e["kind"], use=e["use"], items=e["items"], ctx=e.get("ctx", []), pull=e.get("pull", {}),
                     az=e.get("az", 35.0), el=e.get("el", 25.0), t0=e["t0"], t1=e["t1"],
                     photo=[f"images/parts/{IP.PHOTO[p]}" for p in e.get("photo", [])])
            if e["kind"] == IP.SCREW:
                spec = d["spec"]
                nut = info.get(key + "n", {}).get("spec")
                c["name"] = e.get("name") or (f"{key} · {spec}" + (f" + {nut}" if nut else ""))
            else:
                c["name"] = e.get("name") or d.get("name") or key
            c["count"] = e.get("count") or count_text(d.get("count", ""))
            if d.get("plate"):
                pk = d["plate"].split("_")[0]
                if pk in sd:
                    c["plate"] = f"{d['plate'].replace('_', ' ')} · SD 카드 {sd[pk][1]}"
                else:
                    c["plate"] = f"{d['plate'].replace('_', ' ')} · {dict(I.LATER).get(pk, '')}"
            size = e.get("size", True)
            if isinstance(size, str) and size.startswith("약"):
                c["size"] = size
            elif size is not False and e["kind"] != IP.SCREW and (e["items"] or isinstance(size, str)):
                dims = extents(scene, [size] if isinstance(size, str) else e["items"])
                c["size"] = "약 " + " × ".join(f"{x:.0f}" if x >= 10 else f"{x:.1f}" for x in dims) + " mm"
            cards.append(c)
        out[code] = dict(title=title, kind=kind, dur=dur, cards=cards)
    return out
