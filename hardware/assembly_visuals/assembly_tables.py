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
# short names of the screws in the scene (N.. plastic, S.. metal, BP.. ball plungers) -> "쓰는 곳" in the screw table of
# 조립_준비물.md 2.1. They stay inside the code: the film, the viewer and the documents say the material and the size
SCREW_ROW = {
    "N1": "상자 뚜껑과 머리 덮개", "N2": "기둥 덧대와 레일 받침", "N4": "다리의 맨 아래와 맨 위", "N5": "잠금 고리 2개",
    "N6": "가운데 날개", "N9": "기울기 센서", "N11": "다리의 이음(아래 고리 판)",
    "S1": "허브의 위쪽", "S1l": "허브의 아래쪽", "S2": "허브 위 고정나사", "S2b": "허브 앞 고정나사", "S3": "속 빈 축",
    "S4": "CM4 보드", "S5": "Pico", "S6": "덮개판", "S7": "탑 덮개", "S8": "축받이 뚜껑", "S9": "고무발", "S10": "벽용 흡착판",
    "S11": "도르래 1의 축", "S12": "도르래 2의 축", "S13": "스프링의 먼 고리", "S14": "모터 드라이버 누름쇠", "S15": "5 V 벅",
    "BP1": "허브의 볼 플런저", "BP3": "축받이 뚜껑의 볼 플런저",
}
VARIANT_RE = re.compile(r"_(park|loose|up\d+|m\d+|lo|drop|tail|end|out|on)$")   # in-between shapes or parts of one wire: parked
                                                    # end, plug not on yet, lifted shelf or lid; the 6 base wires laid part by part (E/F)


def base_name(n):
    """The wire an in-between shape belongs to (dup_sp1_up70 -> dup_sp1).  buck_out is a wire of its own."""
    return n if n in I.WIRES else VARIANT_RE.sub("", n)


def together(labels):
    """Leads that go in together, in a few words: 'P4 (2B)', 'P4 (2A)' .. -> 'P4 네 가닥 (2B, 2A, ..)'."""
    parts = [re.match(r"(.+?) \((.+)\)$", x) for x in labels]
    if len(labels) > 1 and all(parts) and len({m.group(1) for m in parts}) == 1:
        many = {2: "두", 3: "세", 4: "네"}.get(len(labels), len(labels))
        return f"{parts[0].group(1)} {many} 가닥 ({', '.join(m.group(2) for m in parts)})"
    return ", ".join(labels)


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
    screws = {r["쓰는 곳"]: r for r in md_table(ready, "쓰는 곳", "나사")}
    odd = set(screws) ^ set(SCREW_ROW.values())
    if odd:
        raise SystemExit(f"rows only in one of 조립_준비물.md 2.1 and SCREW_ROW: {' / '.join(sorted(odd))}")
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
    m = re.match(r"([HBWT]\d+[a-c]?)_", n)
    return m.group(1) if m else None


def screw_key(n):
    """Key of a screw or a ball plunger in SCREW_ROW, with "n" behind it for its nut; None for anything else. The lower two
    screws of the hub (S1_2, S1_3) are longer than the upper two; BP1 and BP2 are the same plunger in two holes of the hub."""
    m = SCREW_RE.match(n)
    if not m:
        return None
    key = {"BP2": "BP1"}.get(m.group(1), m.group(1))
    if key == "S1" and m.group(4) in ("2", "3"):
        key = "S1l"
    return key + m.group(3)


def screw_info(screws):
    """key -> name (material and size), number, place and how to tighten it, for every screw and nut of the table."""
    info, total = {}, {}
    rows = []
    for key, place in SCREW_ROW.items():
        r = screws[place]
        n, _, n_mate = r["수량"].partition(" + ")
        rows.append((key, place, r["나사"], int(n), r["너트나 와셔"], int(n_mate or 0)))
        for name, k in ((r["나사"], int(n)), (r["너트나 와셔"], int(n_mate or 0))):
            total[name] = total.get(name, 0) + k
    for key, place, name, n, mate, n_mate in rows:
        what = next((w for w in ("볼 플런저", "볼트") if w in name), "나사")
        d = dict(name=name, kind="나사", count=f"{what} {n}개", total=total[name], note=place,
                 tight=I.TIGHTEN.get(key) or I.TIGHTEN["N" if key.startswith("N") else "S"])
        if n_mate:
            d["count"] += f" + {'너트' if '너트' in mate else '와셔'} {n_mate}개"
            d["mate"] = mate
        info[key] = d
        if "너트" in mate:                             # a washer is drawn and named as its own item (washer_s12, washer_s13)
            info[key + "n"] = dict(name=mate, kind="너트", count=str(n_mate), total=total[mate], note=f"{place}에 쓰는 너트. " + I.NUT_NOTE)
    return info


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
    info.update(screw_info(screws))
    for n, it in scene.items():
        code = part_code(n)
        if code in info:
            of[n] = code
        elif screw_key(n) in info:
            of[n] = screw_key(n)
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
                               b=f"SP16T 포트 {r['포트']} 어댑터", cable=f"필름에 달린 1.13 mm 케이블 300 mm판, 계산한 길이 {r['합']} mm",
                               note="자기 단의 판 위에서 뒤쪽으로 비스듬히(약 45°) 등뼈에 모아, 판 뒤 묶음 구멍 → 두 레일 사이 → 뚜껑 아래로 "
                                    "내린다. U.FL은 눈으로 보며 수직으로 눌러 딸깍 꽂는다(테이프 없음).")
            of[n] = n
        else:
            base = base_name(n)
            base = I.SAME.get(base, base)               # the cord in its four shapes is one cord
            if base in I.WIRES:
                lab, a, b, cable = I.WIRES[base]
                if base not in info:
                    name = lab if lab.endswith(("줄", "끈", "타이", "합사")) else f"{lab} 선"
                    info[base] = dict(name=name, kind="선", label=lab, a=a, b=b, cable=cable,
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
    """'8' -> '8개'; other words stay."""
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
                     photo=[f"images/parts/{IP.PHOTO[p]}" for p in e.get("photo", [])], again=list(e.get("again", [])))
            c["name"] = e.get("name") or d.get("name") or key
            c["count"] = e.get("count") or (f"모두 {d['total']}개" if "total" in d else count_text(d.get("count", "")))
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
