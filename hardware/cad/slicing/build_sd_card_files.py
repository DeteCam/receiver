"""SD card files: turns the print files of the receiver (gcode/) into files for the SD card of the X1 Carbon.

    python3 hardware/cad/slicing/build_sd_card_files.py hardware/cad/print/gcode hardware/cad/print/plates <output folder> [--only 05,06,12]

Copy everything in the output folder to the top level of the card (hardware/cad/print/README.md, section 4).
- Names: a card file starts with the plate number used on GitHub (06판_날개 -> 06_fins). The rest is in English, because
  the screen of the printer may not show Korean letters. A plate that changed after it was on a card gets a new name (_1226 = the
  change of 12-26): the time on the screen does not always tell the old file from the new one.
- Preview pictures: a file sliced without a display names /Metadata/plate_1.png and /Metadata/plate_1_small.png in _rels/.rels
  but does not hold them, and the printer leaves such a file out of its list (seen on the printer). Every entry of the file is
  copied as it is (the G-code and its .md5 stay the same byte for byte); previews made from the plate pictures (plates/) are
  added and named in model_settings.config, as in a file exported from the window of Bambu Studio.
- 00_READ_ME.txt: written on every run from the card files in the output folder (time and filament are read from each file).
  To change its text, edit this script, not the result.
- md5_list.txt: md5 of every file in the output folder.

--only makes just the plates with these numbers; card files already in the output folder stay as they are. Needs Pillow.
"""
import argparse
import datetime
import hashlib
import io
import re
import unicodedata
import zipfile
from pathlib import Path
from PIL import Image

NOW, DONE, LAST, WALL = "지금 뽑아도 됨", "이미 뽑음", "맨 나중", "벽에 걸 때만"
# card name, GitHub plate name, Korean name, parts on the plate, when to print,
# note: what to check first (LAST and WALL plates) or what to look at when printing (NOW plates).
# Order, colours and conditions are those of hardware/cad/print/README.md, sections 1, 2 and 5
PLATES = [
    ("01_base_tray", "01판_받침통", "01판 받침 통", "B1 받침 통, B4 배터리 문", DONE, ""),
    ("02_deck_towers_1226", "02판_덮개판과탑", "02판 덮개판과 탑",
     "B2 덮개판과 두 탑, B5 축받이 뚜껑, H4 허브, H5 속 빈 축, H6 축 고리, H23 줄 감는 고리, T1 틈 게이지(조립 도구)", NOW,
     "프린터에 뜨는 시간이 7시간 17분인지 먼저 봅니다. "
     "6시간 51분, 7시간 9분, 7시간 13분이면 나사산을 따로 내야 하는 옛 파일입니다.\n"
     "감속기 칸 천장이 1 mm 넘게 처졌으면 감속기를 넣기 전에 다듬습니다."),
    ("03_box_tray_1226", "03판_상자통", "03판 상자 통", "H1 상자 통, H3 SP16T 선반, H20 TMC2209 누름쇠, H24 창 덮개", NOW,
     "프린터에 뜨는 시간이 5시간 41분(상자 통과 창 덮개만 든 파일은 5시간 11분)인지 먼저 봅니다. "
     "5시간 39분이나 5시간 8분, 또는 그보다 짧으면 CM4 보드 기둥에 너트 홈이 없는 옛 파일입니다.\n"
     "네 귀퉁이 너트 홈이 막히지 않았는지, 바람구멍에 실이 걸리지 않았는지 봅니다."),
    ("04_box_lid_1226", "04판_상자뚜껑", "04판 상자 뚜껑", "H2 뚜껑, H15 가운데 띠, H12 레일 받침", NOW,
     "프린터에 뜨는 시간이 2시간 30분인지 먼저 봅니다. 2시간 33분이면 레일이 겹쳐 하나로 나오는 옛 파일입니다.\n"
     "이미 뽑은 기둥(H7)을 가운데 구멍에 끼우고, 08판의 클립(H25)이 딸깍 걸리는지 봅니다."),
    ("05_ring_plates_1226", "05판_고리판", "05판 고리 판", "H9 위 고리 판, H16 아래 고리 판", NOW,
     "파일 이름이 _1226으로 끝나는지 봅니다. 다리가 안 들어가는 옛 파일과 시간이 같아(2시간 36분) 시간으로는 못 가립니다.\n"
     "위 다리(H13b)의 가는 끝이 아래 고리 판(H16)의 네모 구멍에 들어가는지 끼워 봅니다."),
    ("06_fins", "06판_날개", "06판 날개", "H10a 위 날개 8장, H10b 아래 날개 8장, H10c 가운데 날개", DONE, ""),
    ("07_column", "07판_기둥", "07판 기둥", "H7 가운데 기둥, H11 기둥 덧대", DONE, ""),
    ("08_legs_rails_1226", "08판_다리_레일", "08판 다리와 레일", "H13a 아래 다리 3개, H13b 위 다리 3개, H8 레일 2개, H25 기둥 클립", NOW,
     "프린터에 뜨는 시간이 1시간 1분인지 먼저 봅니다. 47분이면 고리 판에 안 들어가는 옛 다리입니다.\n"
     "부품이 모두 9개인지 봅니다(다리 6, 레일 2, 클립 1)."),
    ("09_wall_bracket", "09판_벽거치대", "09판 벽 거치대", "W1 벽 거치대", WALL,
     "벽에 걸 때만 뽑습니다. 프린터에 뜨는 시간이 6시간 50분인지 먼저 봅니다. "
     "6시간 52분이면 흡착판의 레버가 걸리는 옛 파일입니다."),
    ("10_lock_rings", "10판_잠금고리", "10판 잠금 고리", "H17 위 잠금 고리, H18 아래 잠금 고리", DONE, ""),
    ("11_bank_frame_tower_cover_1226", "11판_배터리틀_탑덮개", "11판 배터리 틀 · 탑 덮개",
     "B6 보조배터리 틀, B3 탑 덮개, B8 선 홈 덮개", NOW,
     "파일 이름이 _1226으로 끝나는지 봅니다. 옛 파일과 시간이 같아(2시간 30분) 시간으로는 못 가립니다. "
     "1시간 51분이면 배터리 틀이 부러지기 쉬운 더 옛 파일입니다.\n"
     "배터리를 문으로 밀어 넣어, 판스프링 4개가 위에서 누르는지 봅니다(배터리 두께 27.6 ~ 28.4 mm에 맞습니다)."),
    ("12_head_cover_1226", "12판_머리덮개", "12판 머리 덮개", "H21 머리 덮개, H22 처마 밑 판 2장", LAST,
     "덮개 없이 동작을 확인한 다음에 씌우므로 맨 나중에 뽑습니다. 프린터에 뜨는 시간이 3시간 52분인지 먼저 봅니다. "
     "3시간 41분이나 3시간 51분이면 귀퉁이 나사에 드라이버를 기울일 자리가 없는 옛 파일입니다.\n"
     "첫 층이 지붕의 겉면이니, 걸기 전에 노즐에서 나오는 실이 완전히 흰지 봅니다. 처음 몇 층과 잔줄 벽이 매끈한지 지켜봅니다."),
]
# printing order (plate numbers): one list per colour, so that two printers can work side by side
ORDER_WHITE = ["08", "05", "04", "03"]
ORDER_BLUE = ["02", "11"]
ORDER_LAST = ["12", "09"]
BLUE = ["01", "02", "11", "09", "07"]                   # base and towers blue, head white
HIDDEN = ["05", "06", "07", "08", "10"]                 # inside the head cover: the colour does not show
# what the printer shows for the files before the last change
OLD_TIMES = {"02": "7시간 13분 이하", "03": "5시간 39분 이하(상자 통과 창 덮개만 들었으면 5시간 8분 이하)",
             "04": "2시간 33분", "05": "2시간 36분(새 파일과 같음)", "08": "47분", "09": "6시간 52분",
             "11": "2시간 30분(새 파일과 같음)이나 1시간 51분", "12": "3시간 51분이나 3시간 41분"}
SUFFIX = "_1226"                                        # ends the names of the plates changed last

EXTRA_KEYS = (
    '    <metadata key="thumbnail_file" value="Metadata/plate_1.png"/>\n'
    '    <metadata key="thumbnail_no_light_file" value="Metadata/plate_no_light_1.png"/>\n'
    '    <metadata key="top_file" value="Metadata/top_1.png"/>\n'
    '    <metadata key="pick_file" value="Metadata/pick_1.png"/>\n'
    '    <metadata key="pattern_bbox_file" value="Metadata/plate_1.json"/>\n'
)
GCODE_LINE = '<metadata key="gcode_file" value="Metadata/plate_1.gcode"/>\n'
PREVIEWS = ("Metadata/plate_1.png", "Metadata/plate_1_small.png", "Metadata/plate_no_light_1.png", "Metadata/top_1.png",
            "Metadata/pick_1.png")


def png_bytes(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def pictures(plate_png):
    src = Image.open(plate_png).convert("RGB")
    w = 512
    h = round(src.height * w / src.width)
    big = Image.new("RGB", (512, 512), (255, 255, 255))
    big.paste(src.resize((w, h), Image.LANCZOS), (0, (512 - h) // 2))
    small = big.resize((128, 128), Image.LANCZOS)
    pick = Image.new("RGB", (512, 512), (0, 0, 0))
    return png_bytes(big), png_bytes(small), png_bytes(pick)


def build(card, plate, gcode_dir, plate_dir, out_dir):
    """Copy one plate file to its card name with the preview pictures added. Returns the md5 of its G-code."""
    src = gcode_dir / f"{plate}.gcode.3mf"
    dst = out_dir / f"{card}.gcode.3mf"
    big, small, pick = pictures(plate_dir / f"{plate}.png")
    added = [
        ("Metadata/plate_1.png", big),
        ("Metadata/plate_1_small.png", small),
        ("Metadata/plate_no_light_1.png", big),
        ("Metadata/top_1.png", big),
        ("Metadata/pick_1.png", pick),
    ]
    with zipfile.ZipFile(src) as zin:
        names = zin.namelist()
        assert not any(n.endswith(".png") for n in names), (src, names)
        gcode = zin.read("Metadata/plate_1.gcode")
        md5_in_file = zin.read("Metadata/plate_1.gcode.md5").decode().strip().lower()
        assert hashlib.md5(gcode).hexdigest() == md5_in_file, src
        tmp = dst.with_suffix(".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename == "Metadata/model_settings.config":
                    text = data.decode()
                    assert text.count(GCODE_LINE) == 1 and "thumbnail_file" not in text
                    data = text.replace(GCODE_LINE, GCODE_LINE + EXTRA_KEYS).encode()
                zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.create_system = info.create_system
                zi.external_attr = info.external_attr
                zout.writestr(zi, data)
                if info.filename == "[Content_Types].xml":
                    for name, blob in added:
                        zp = zipfile.ZipInfo(name, date_time=info.date_time)
                        zp.compress_type = zipfile.ZIP_DEFLATED
                        zp.create_system = info.create_system
                        zp.external_attr = info.external_attr
                        zout.writestr(zp, blob)
        tmp.replace(dst)
    with zipfile.ZipFile(dst) as z:                     # check the result
        assert z.testzip() is None
        assert hashlib.md5(z.read("Metadata/plate_1.gcode")).hexdigest() == md5_in_file
        for name, blob in added:
            assert z.read(name) == blob
        rels = z.read("_rels/.rels").decode()
        for target in ("/Metadata/plate_1.png", "/Metadata/plate_1_small.png"):
            assert target in rels and target.lstrip("/") in z.namelist()
        ms = z.read("Metadata/model_settings.config").decode()
        for key in ("thumbnail_file", "top_file", "pick_file", "pattern_bbox_file"):
            assert key in ms
    return md5_in_file


def facts(path):
    """Print time (s), filament (g), G-code md5 and preview check of a card file."""
    with zipfile.ZipFile(path) as z:
        info = z.read("Metadata/slice_info.config").decode()
        sec = int(float(re.search(r'key="prediction" value="([\d.]+)"', info).group(1)))
        grams = float(re.search(r'key="weight" value="([\d.]+)"', info).group(1))
        gmd5 = hashlib.md5(z.read("Metadata/plate_1.gcode")).hexdigest()
        assert gmd5 == z.read("Metadata/plate_1.gcode.md5").decode().strip().lower(), path
        assert all(n in z.namelist() for n in PREVIEWS), path
    return sec, grams, gmd5


def hm(s):                      # nearest minute, the same rule as print/README.md and the CSV
    m = int((s + 30) // 60)
    return "%d시간 %02d분" % (m // 60, m % 60) if m >= 60 else "%d분" % m


def pad(text, width):           # Korean letters are two columns wide in a fixed-width font
    w = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)
    return text + " " * max(1, width - w)


def num(card):
    return card[:2]


NAME_OF = {num(card): name.split(" ", 1)[1] for card, _, name, *_ in PLATES}
NOTE_OF = {num(card): note for card, *_, note in PLATES}


def total(rows, numbers):
    """(seconds, grams) of the plates with these numbers."""
    chosen = [rows[card] for card, *_ in PLATES if num(card) in numbers]
    return sum(sec for sec, _ in chosen), sum(grams for _, grams in chosen)


def note_lines(n, extra=""):
    """One plate of the printing order with its note; the lines after the first are indented."""
    first, *rest = NOTE_OF[n].split("\n")
    return [f"    - {n} {NAME_OF[n]}{extra}: {first}"] + ["      " + line for line in rest]


def section_files():
    old = ", ".join(f"{n}판 {t}" for n, t in OLD_TIMES.items())
    return ["1. 파일 고르기",
            "- 파일 이름 맨 앞의 번호는 GitHub의 판 번호와 같습니다(DeteCam/receiver 저장소의 hardware/cad/print/gcode/).",
            f"- 판 {len(PLATES)}개가 모두 들어 있고, 판 하나에 파일 하나입니다.",
            "- 모든 파일이 텍스처 PEI 판(Textured PEI Plate)용입니다.",
            f"- 12-26에 고친 판은 파일 이름이 {SUFFIX}으로 끝납니다: "
            + ", ".join(num(card) for card, *_ in PLATES if card.endswith(SUFFIX)) + ".",
            "  같은 번호인데 이름에 이 숫자가 없는 파일은 옛 파일이니 카드에서 지웁니다.",
            "- 프린터에 뜨는 시간도 2절 표의 시간과 같은지 봅니다.",
            f"- {' · '.join(OLD_TIMES)}판은 고치기 전 파일을 뽑지 않습니다. "
            f"고치기 전 파일은 이렇게 뜹니다: {old}.",
            "  05와 08은 다리가 고리 판에 들어가게, 04는 안테나 선 구멍을 넓게 고쳤고 레일 2개는 08로 옮겼습니다.",
            "  02, 03, 11은 나사산을 낼 곳을 너트 자리로 바꿨습니다. 02와 12에는 드라이버를 기울일 자리를 냈습니다.",
            "  09는 흡착판의 잠금 레버가 지나갈 홈을 냈습니다."]


def section_list(rows, missing):
    out = ["2. 파일 목록",
           pad("번호", 6) + pad("파일 이름", 28) + pad("판 이름", 26) + pad("시간", 13) + pad("필라멘트", 10) + pad("색", 14) + "언제 뽑나"]
    for card, _, name, _, when, _ in PLATES:
        t, g = (hm(rows[card][0]), "%.1f g" % rows[card][1]) if card in rows else ("-", "-")
        color = ("파란색" if num(card) in BLUE else "흰색") + ("(숨음)" if num(card) in HIDDEN else "")
        out.append(pad(num(card), 6) + pad(card, 28) + pad(name, 26) + pad(t, 13) + pad(g, 10) + pad(color, 14) + when)
    if missing:
        out.append("(시간과 필라멘트가 - 인 파일은 아직 이 폴더에 없습니다: " + ", ".join(missing) + ")")
    out.append("\"숨음\"은 머리 덮개 안에 들어가 겉에서 보이지 않는 판입니다. 무슨 색으로 뽑아도 됩니다.")
    out += ["", "들어 있는 부품"] + [f"- {num(card)}: {parts}" for card, _, _, parts, *_ in PLATES]
    return out


def section_order():
    done = ", ".join(f"{num(card)} {NAME_OF[num(card)]}" for card, *_, when, _ in PLATES if when == DONE)
    out = ["3. 뽑는 순서",
           f"(1) 이미 뽑은 판: {done}. 다시 뽑지 않습니다."]
    for k, (color, order) in enumerate((("흰색", ORDER_WHITE), ("파란색", ORDER_BLUE)), start=2):
        out.append(f"({k}) {color}으로 뽑는 판: " + ", ".join(f"{n} {NAME_OF[n]}" for n in order) + " 순서")
        for n in order:
            out += note_lines(n)
    out.append("(4) 맨 나중에 뽑는 판")
    for n in ORDER_LAST:
        out += note_lines(n, "(파란색)" if n in BLUE else "(흰색)")
    out += ["프린터가 두 대면 흰색과 파란색을 한 대씩 맡겨 함께 뽑습니다.",
            f"한 대면 {ORDER_WHITE[-1]} 다음에 파란색으로, {ORDER_BLUE[-1]} 다음에 흰색으로 갈아 끼웁니다.",
            "09까지 뽑으면 12 다음에 한 번 더 갈아 끼웁니다.",
            "뽑기 전에 확인할 것은 GitHub의 hardware/cad/print/README.md 2절 표에, 뽑은 뒤에 볼 것은 같은 문서의 5절 표에 있습니다."]
    return out


def section_filament(rows, missing):
    out = ["4. 필라멘트와 시간 (Bambu Studio가 계산한 값이라 실제와 조금 다를 수 있습니다)"]
    if missing:
        return out + [f"- 합계는 파일 {len(PLATES)}개가 모두 들어온 뒤에 적습니다."]
    every = [num(card) for card, *_ in PLATES]
    left = [n for n in ORDER_WHITE + ORDER_BLUE + ORDER_LAST if n != "09"]        # still to print, without the wall bracket
    blue, white = [n for n in left if n in BLUE], [n for n in left if n not in BLUE]
    first_white = [n for n in white if n not in ORDER_LAST]

    def line(text, numbers):
        sec, grams = total(rows, numbers)
        return f"- {text}: {hm(sec)}, {grams:,.0f} g"

    def spool(color, numbers):                          # what the spool must hold before the first of these plates
        g = total(rows, numbers)[1]
        dense = int(round(g * 1.31 / 1.24, -1))
        return (f"  {numbers[0]} 파일을 걸 때 {color}이 {dense + 10} g보다 넉넉히 남아 있어야 합니다. "
                f"{', '.join(numbers)}에 {g:,.0f} g(밀도 1.31이면 약 {dense} g)이 듭니다.")
    heavy = sorted(sorted(left, key=lambda n: -total(rows, [n])[1])[:3])
    return out + [
        line("수신기 전체(09를 뺀 11판, 이미 뽑은 판 포함)", [n for n in every if n != "09"]),
        line("거기서 12(머리 덮개)도 뺌", [n for n in every if n not in ("09", "12")]),
        line("09(벽 거치대)까지 12판 모두", every),
        "- 1 kg 한 롤로는 모자라서 파란색과 흰색 두 롤로 나눠 뽑습니다. 받침은 파란색, 머리는 흰색입니다.",
        "  " + line("파란색에서 더 뽑을 것 " + ", ".join(blue), blue)[2:] + f" (09까지 뽑으면 {total(rows, blue + ['09'])[1]:,.0f} g)",
        "  " + line("흰색에서 뽑을 것 " + ", ".join(white), white)[2:],
        "- 무게는 밀도 1.24 g/cm³로 계산했습니다. 무광 PLA는 1.31일 수 있어 약 6 % 더 들 수 있습니다(추정).",
        "- 큰 판(" + ", ".join(heavy) + ")을 걸기 전에 스풀을 저울에 답니다. 빈 스풀 무게를 뺀 남은 양이 그 판과 뒤에 남은 판에",
        "  드는 양보다 넉넉히 많아야 합니다.",
        spool("파란색", blue), spool("흰색", first_white), "  12까지 이어 뽑으면 이렇습니다.", spool("흰색", white)]


SECTION_PRINTING = """5. 뽑을 때
- 카드는 프린터에서만 포맷합니다(화면의 Settings에서 SD Card의 Format). 노트북에서 포맷한 카드는 프린터가 받지
  않았습니다. 포맷하면 안의 파일이 지워지니, 포맷한 뒤에 파일을 넣습니다.
- 파일은 카드 맨 위(폴더 없이)에 둡니다. 폴더 안에 두면 프린터가 찾지 못합니다. 이 글 파일은 프린터가 무시합니다.
- GitHub의 gcode 파일을 그대로 카드에 넣으면 미리보기 그림이 없어 프린터 목록에 나오지 않습니다. 이 폴더의 파일을 씁니다.
  md5_list.txt는 복사가 맞는지 볼 때만 씁니다.
- 걸기 전에 노즐 끝을 봅니다. 눌어붙은 실이 있으면 겉면이 지저분하게 나오니 먼저 닦습니다. 닦는 법은 GitHub의
  hardware/cad/print/X1_Carbon_사용법.md 9절에 있습니다.
- 프린터에 텍스처 PEI 판이 끼워져 있는지 먼저 봅니다. 판 종류가 다르면 프린터가 멈춥니다.
- 뽑는 동안 앞문을 열고 위 유리 뚜껑도 벗겨 둡니다. PLA는 닫힌 프린터 안이 더워지면 노즐이 막힐 수 있습니다
  (판 온도가 45 °C를 넘을 때 Bambu가 권하는 방법이고, 이 파일들은 모두 판 55 °C입니다).
- 롤마다 스풀 라벨의 권장 온도를 봅니다. 이 파일들은 노즐 220 °C, 판 55 °C입니다. 라벨의 범위를 벗어나면 다시 슬라이스합니다.
- 필라멘트 색을 바꾼 뒤에는 노즐에서 나오는 실이 새 색으로 완전히 바뀔 때까지 밀어내고 나서 판을 겁니다.
  파일이 시작할 때 저절로 밀어내는 실은 105 mm뿐입니다. 12 머리 덮개는 지붕을 판에 대고 뽑아 첫 층이 곧 겉면이라,
  파란 물이 남으면 지붕에 그대로 보입니다.
- 모든 판은 다 식은 뒤에 뗍니다.
- 06 날개는 필름을 붙일 면이 맨 위에 오게 눕혀 뽑고, 그 윗면만 다림질합니다. 필름은 이 다림질한 면에 붙이고,
  텍스처 판에 닿았던 무늬 면에는 붙이지 않습니다. 붙이기 전에 작은 홈 네 곳이 표시하는 9 × 35 mm 자리를 알코올로 닦고
  말립니다. 먼저 한 장만 붙여 하루 두고, 들뜨면 그 자리를 #1000, #2000 물사포로 문지른 뒤 다시 붙입니다
  (GitHub의 hardware/조립_순서.md B1).
- 방에 바람이 통하게 하고, 뽑는 동안 프린터 바로 옆에 오래 있지 않습니다.
- 이 파일들은 설계값으로 만든 것입니다. 지금 모양으로 뽑아 본 것은 01, 06, 07, 10과 03의 선반, 누름쇠입니다."""


def readme(rows):
    """Text of 00_READ_ME.txt. rows: {card name: (seconds, grams)} of the card files that exist."""
    missing = [card for card, *_ in PLATES if card not in rows]
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d")
    head = ["DeteCam 수신기 출력 파일 (Bambu Lab X1 Carbon, 노즐 0.4 mm 전용)", f"만든 날: {today}"]
    parts = [head, section_files(), section_list(rows, missing), section_order(), section_filament(rows, missing),
             [SECTION_PRINTING], ["원본 파일과 설명: github.com/DeteCam/receiver 의 hardware/cad/print/"]]
    return "\n\n".join("\n".join(p) for p in parts) + "\n"


def main():
    ap = argparse.ArgumentParser(description="출력 파일을 X1 Carbon의 SD 카드에 넣는 꼴로 만든다")
    ap.add_argument("gcode_dir", type=Path, help="hardware/cad/print/gcode")
    ap.add_argument("plate_dir", type=Path, help="hardware/cad/print/plates")
    ap.add_argument("out_dir", type=Path, help="결과 폴더")
    ap.add_argument("--only", help="만들 판 번호 (예: 05,06,12)")
    a = ap.parse_args()
    only = {n.strip().zfill(2) for n in a.only.split(",") if n.strip()} if a.only else None
    a.out_dir.mkdir(parents=True, exist_ok=True)
    for card, plate, *_ in PLATES:
        if only is None or num(card) in only:
            gmd5 = build(card, plate, a.gcode_dir, a.plate_dir, a.out_dir)
            print(f"built {card}.gcode.3mf  from {plate}.gcode.3mf  gcode md5 {gmd5}")

    rows = {}
    for card, *_ in PLATES:
        p = a.out_dir / f"{card}.gcode.3mf"
        if p.exists():
            sec, grams, gmd5 = facts(p)
            rows[card] = (sec, grams)
            print(f"{p.name:36s} {p.stat().st_size:>10d}  file {hashlib.md5(p.read_bytes()).hexdigest()}  gcode {gmd5}  {hm(sec)}  {grams:.1f} g")
    (a.out_dir / "00_READ_ME.txt").write_text(readme(rows), encoding="utf-8")

    known = {f"{card}.gcode.3mf" for card, *_ in PLATES} | {"00_READ_ME.txt", "md5_list.txt"}
    other = sorted(p.name for p in a.out_dir.iterdir() if p.is_file() and p.name not in known)
    if other:
        print("other files in the output folder (not made by this script):", ", ".join(other))
    with open(a.out_dir / "md5_list.txt", "w", encoding="utf-8") as f:
        for p in sorted(a.out_dir.iterdir()):
            if p.is_file() and p.name != "md5_list.txt":
                f.write(f"{hashlib.md5(p.read_bytes()).hexdigest()}  {p.name}\n")
    print(f"{len(rows)} of {len(PLATES)} card files are in {a.out_dir}")


if __name__ == "__main__":
    main()
