"""SD 카드 파일: 수신기 출력 파일(gcode/)을 X1 Carbon의 SD 카드에 넣는 꼴로 만든다.

    python3 hardware/cad/slicing/build_sd_card_files.py hardware/cad/print/gcode hardware/cad/print/plates <결과 폴더> [--only 05,06,12]

결과 폴더의 내용을 카드 맨 위에 그대로 넣는다(hardware/cad/print/README.md "X1 Carbon으로 뽑기").
- 이름: 카드 파일 앞 번호는 GitHub의 판 번호다(05판_고리판 -> 05_ring_plates). 프린터 화면이 한글을 못 보일 수 있어
  영어로만 쓴다.
- 미리보기 그림: 화면 없이 슬라이스한 파일은 _rels/.rels에 /Metadata/plate_1.png와 /Metadata/plate_1_small.png를
  적어 두고도 그 그림이 없다. 프린터는 이런 파일을 목록에 보이지 않는다(2026-12-15). 파일 안의 항목은 모두 그대로
  옮기고(G-code와 그 .md5는 바이트가 같다), 판 그림(plates/)으로 만든 미리보기 그림을 더 넣어, Bambu Studio 화면에서
  내보낸 파일처럼 model_settings.config에 적는다.
- 00_READ_ME.txt: 돌릴 때마다 결과 폴더에 있는 카드 파일로 새로 쓴다(시간과 필라멘트는 파일마다 읽는다). 글을 고칠
  때는 결과가 아니라 이 파일을 고친다.
- md5_list.txt: 결과 폴더의 모든 파일의 md5.

--only는 적은 판 번호만 만든다. 결과 폴더에 이미 있는 카드 파일은 그대로 둔다. 쓰는 것: Pillow.
"""
import datetime, hashlib, io, re, sys, unicodedata, zipfile
from pathlib import Path
from PIL import Image

args = [a for a in sys.argv[1:] if not a.startswith("--")]
ONLY = None
if "--only" in sys.argv:
    ONLY = {n.strip().zfill(2) for n in sys.argv[sys.argv.index("--only") + 1].split(",") if n.strip()}
    args.remove(sys.argv[sys.argv.index("--only") + 1])
GCODE_DIR = Path(args[0])   # hardware/cad/print/gcode
PLATE_DIR = Path(args[1])   # hardware/cad/print/plates
OUT_DIR = Path(args[2])

TEXTURED = "텍스처 PEI"                                 # every plate (2026-12-16: the smooth-plate 06 file was dropped)
NOW, DONE, CHECK, LAST = "지금 뽑아도 됨", "12-15에 뽑음", "확인한 뒤", "맨 나중"
# card name, GitHub plate name, Korean name, parts on the plate, build plate, when to print,
# note: what to check first (CHECK plates) or what to look at when printing (other plates)
PLATES = [
    ("01_base_tray", "01판_받침통", "01판 받침 통", "B1 받침 통, B4 배터리 문", TEXTURED, CHECK,
     "종이 표식 시험을 먼저 합니다(표식 크기가 정해집니다). 산 부품 치수는 확인했습니다."),
    ("02_deck_towers", "02판_덮개판과탑", "02판 덮개판과 탑", "B2 덮개판과 두 탑, B5, H4, H5, H6, H23 줄 감는 고리, T1 틈 게이지(조립 도구)",
     TEXTURED, NOW, "감속기 칸 천장이 1 mm 넘게 처졌으면 감속기를 넣기 전에 다듬습니다."),
    ("03_box_tray", "03판_상자통", "03판 상자 통", "H1 상자 통, H3 선반, H20 누름쇠", TEXTURED, CHECK,
     "아직 오지 않은 CM4 보드(IO BASE), M.2 어댑터, SP16T가 오면 자리를 한 번 맞춰 보고 뽑습니다."),
    ("04_box_lid", "04판_상자뚜껑", "04판 상자 뚜껑", "H2 뚜껑, H8 레일 2개, H15 띠, H12 받침", TEXTURED, NOW,
     "분배기 기판이 손힘으로 안 들어가면 홈 천장의 누름 기둥 끝을 칼로 조금 깎습니다."),
    ("05_ring_plates", "05판_고리판", "05판 고리 판", "H9 위 고리 판, H16 아래 고리 판", TEXTURED, NOW,
     "너트가 안 들어가면 홈을 다듬습니다."),
    ("06_fins", "06판_날개", "06판 날개", "H10 날개 17장", TEXTURED, NOW,
     "다 식은 뒤에 판에서 뗍니다. 다림질한 윗면이 필름 면이니 긁히지 않게 둡니다(5절)."),
    ("07_column", "07판_기둥", "07판 기둥", "H7 가운데 기둥, H11 기둥 덧대", TEXTURED, DONE, ""),
    ("08_legs", "08판_다리", "08판 다리", "H13 다리 3개", TEXTURED, NOW,
     "먼저 뽑아, 나사를 조여 보고 너트가 홈에 들어가는지 봅니다."),
    ("09_wall_bracket", "09판_벽거치대", "09판 벽 거치대", "W1 벽 거치대(벽에 걸 때만)", TEXTURED, LAST,
     "벽에 걸 때만 뽑습니다."),
    ("10_lock_rings", "10판_잠금고리", "10판 잠금 고리", "H17 위 잠금 고리, H18 아래 잠금 고리", TEXTURED, NOW,
     "핀 아래 꼭짓점이 뭉개지면 칼로 다듬습니다."),
    ("11_bank_frame_tower_cover", "11판_배터리틀_탑덮개", "11판 배터리 틀 · 탑 덮개", "B6 보조배터리 틀, B3 탑 덮개, B8 선 홈 덮개",
     TEXTURED, NOW, "보조배터리 두께가 27.6 ~ 28.4 mm(판매 글 28 mm)면 그대로 맞습니다."),
    ("12_head_cover", "12판_머리덮개", "12판 머리 덮개", "H21 머리 덮개, H22 처마 밑 판 2장", TEXTURED, LAST,
     "벽 선을 넓게(0.65 mm) 찍는 첫 판이라 처음 몇 층과 잔줄 벽을 지켜봅니다. 첫 층이 덮개 지붕의 겉면입니다(5절)."),
]
# recommended printing order (plate numbers) inside each group
ORDER_NOW = ["08", "05", "10", "06", "04", "02", "11"]
ORDER_CHECK = ["01", "03"]
ORDER_LAST = ["12", "09"]
BLUE = ["02", "01", "11", "09"]                         # colours (user decision 2026-12-22, two rolls): base and towers blue, head white
HIDDEN = ["05", "06", "07", "08", "10"]                 # inside the head cover: the colour does not show
REMADE = ["01", "02", "03", "04", "05", "09", "10", "11", "12"]   # made again after the first card (design or print settings changed)
SAME_AS_OLD_CARD = ["07", "08"]                         # G-code byte-identical to the 2026-12-15 card
AGAIN = ["01", "02", "09"]                              # made once more after the outside re-review of 2026-12-16
AGAIN_WHAT = "02: 감속기 칸 천장의 다리 선 방향, 09: 받침 돌기 밑 45° 살, 01: 그 살이 들어가는 홈"
OLD_06 = ["06_fins_textured_plate", "06_fins_smooth_plate"]   # the two 06 files of the first 2026-12-16 card, now one file
KEEP_FROM_FIRST_1216 = ["04", "05", "07", "08", "10", "11", "12"]   # unchanged since the first 2026-12-16 card
AFTER_PARTS_REPORT = ["03"]                             # made again after the parts-spec report (2026-12-16, TMC2209 cradle)
AFTER_RATTLE = ["01", "02", "03", "04", "05", "10", "11"]   # made again after the anti-rattle work (2026-12-19 evening/night)
AFTER_SIZES = ["02", "03", "04", "11"]                  # made again for the sizes of the bought parts (2026-12-23)
AFTER_PLUGS = ["03", "04"]                              # made once more that day for the real lengths of the RF connectors
FIRST_1223_TIMES = {"03": "4시간 48분", "04": "2시간 29분"}   # the same two plates before that
CARD_1222_02_TIME = "6시간 27분"                        # 02_deck_towers of the 2026-12-22 card
DRIVE_FIX_02_TIME = "6시간 13분"                        # 02_deck_towers of the 2026-12-19 day card (drive fix only)
TMC_FIX_TIME = "4시간 47분"                             # 03_box_tray after the TMC2209 cradle fix: tells the last 2026-12-16 card
OLD_NAME_OF_PRINTED = "05_P07_column"                   # name of the already printed file on the card before this one
FINS_BEFORE_FLIP = "1시간 02분"                        # 06_fins before the fins were flipped to iron the film face (2026-12-16)
FINS_AFTER_FLIP = "1시간 46분"                         # 06_fins after the flip (cards made later the same day)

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


def build(card, plate):
    """Copy one plate file to its card name with the preview pictures added. Returns the md5 of its G-code."""
    src = GCODE_DIR / f"{plate}.gcode.3mf"
    dst = OUT_DIR / f"{card}.gcode.3mf"
    big, small, pick = pictures(PLATE_DIR / f"{plate}.png")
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


def readme(rows):
    """rows: {card name: (seconds, grams)} for the card files that exist."""
    num = lambda card: card[:2]
    name_of = {num(c): k.split(" ", 1)[1] for c, _, k, *_ in PLATES}
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d")
    out = []
    out.append("DeteCam 수신기 출력 파일 (Bambu Lab X1 Carbon, 노즐 0.4 mm 전용)")
    out.append(f"만든 날: {today}")
    out.append("")
    out.append("1. 번호와 판 종류")
    out.append("- 파일 이름 맨 앞의 번호는 GitHub의 판 번호와 같습니다.")
    out.append("  GitHub 자리: DeteCam/receiver 저장소의 hardware/cad/print/gcode/ (01판 ~ 12판)")
    out.append(f"- 판 {len(PLATES)}개가 모두 들어 있고, 판 하나에 파일 하나입니다(출력 파일 {len(PLATES)}개).")
    out.append("- 모든 파일이 텍스처 PEI 판(Textured PEI Plate)용입니다. 06 날개도 같습니다.")
    out.append("- 예전 카드(2026-12-15)는 번호가 뽑는 차례여서 GitHub 번호와 달랐습니다.")
    out.append(f"  예전 카드의 {OLD_NAME_OF_PRINTED} 이 지금의 07_column 입니다. G-code가 같습니다(12-15에 뽑은 파일).")
    out.append("- " + ", ".join(REMADE) + "번은 설계나 출력 설정을 고쳐 다시 만든 파일입니다. "
               + ", ".join(SAME_AS_OLD_CARD) + "번은 예전 카드와 G-code가 같습니다.")
    out.append("  03번과 06번은 아래 \"2026-12-16에 바뀐 것\"을, " + ", ".join(AFTER_RATTLE) + "번은 \"2026-12-19에 바뀐 것\"도 봅니다.")
    out.append("  " + ", ".join(AFTER_SIZES) + "번은 맨 뒤의 \"2026-12-23에 바뀐 것\"을 꼭 봅니다.")
    out.append("  예전 카드에 있던 같은 판의 파일은 쓰지 않습니다.")
    out.append("")
    out.append("2026-12-16에 바뀐 것")
    out.append("- 바깥 재검토 뒤 " + ", ".join(AGAIN) + "번을 한 번 더 고쳐 다시 만들었습니다(" + AGAIN_WHAT + ").")
    out.append("- 06번은 텍스처 PEI 판용 파일 하나(06_fins)만 남기고, 매끈한 판용 파일은 없앴습니다.")
    out.append("- 그 뒤 06_fins를 다시 만들었습니다. 날개를 뒤집어 필름을 붙일 면이 맨 위에 오게 하고, 그 윗면만 다림질합니다.")
    out.append("  필름은 이 다림질한 윗면에 붙이고, 텍스처 판에 닿았던 무늬 면에는 붙이지 않습니다. 그래서 물사포로 갈지 않습니다.")
    if "06_fins" in rows:
        out.append(f"  다림질 때문에 시간이 {FINS_BEFORE_FLIP}에서 {hm(rows['06_fins'][0])}으로 늘었습니다.")
    out.append("- 부품 실사양 조사 글을 본 뒤 " + ", ".join(AFTER_PARTS_REPORT) + "번을 다시 만들었습니다. TMC2209를 방열판 없이")
    out.append("  받침 살 두 줄에 얹고, 기판 양 끝을 바닥 밖까지 틔워 가변저항을 상자 밑에서 돌리게 했습니다.")
    out.append("- 먼저 받은 2026-12-16 카드를 쓰고 있으면")
    after = ", ".join(c for c, *_ in PLATES if c[:2] in AFTER_PARTS_REPORT)
    out.append("  " + "와 ".join(OLD_06) + "가 있는 카드: " + ", ".join(sorted(AGAIN + AFTER_PARTS_REPORT))
               + "번 파일을 이 폴더의 것으로 바꾸고,")
    out.append("  두 06 파일을 지운 뒤 06_fins를 넣고, 이 글과 md5_list.txt도 바꿉니다.")
    out.append(f"  날개를 뒤집기 전 06_fins(시간 {FINS_BEFORE_FLIP})가 있는 카드: {after}, 06_fins와 이 글, md5_list.txt를 바꿉니다.")
    out.append(f"  날개를 뒤집은 06_fins(시간 {FINS_AFTER_FLIP})가 있는 카드: {after}와 이 글, md5_list.txt만 바꿉니다.")
    out.append(f"  나머지 {len(KEEP_FROM_FIRST_1216)}개(" + ", ".join(KEEP_FROM_FIRST_1216) + "번)는 그대로입니다.")
    out.append("")
    out.append("2026-12-19에 바뀐 것")
    nums = ", ".join(AFTER_RATTLE)
    keep = ", ".join(num(c) for c, *_ in PLATES if num(c) not in AFTER_RATTLE)
    out.append("- 나사를 다 조인 뒤 손으로 흔들어도, 모터가 돌아도 덜컹거리지 않게 고쳐 " + nums + "번을 다시 만들었습니다.")
    out.append("  02: 탑 벽의 감속기 출력축 축받이, 감속기 칸 옆벽 눌림 돌기, 허브 둘째 고정나사 구멍과 볼 플런저 구멍,")
    out.append("      왼쪽 축받이의 V 받침과 뚜껑의 볼 플런저 구멍, 덮개판 밑 배터리 틀 잎 자리. 새로 H23 줄 감는 고리와")
    out.append("      T1 틈 게이지(조립 도구, 수신기에 넣지 않음)가 함께 뽑힙니다.")
    out.append("  01: 받침 안에 숨긴 줄의 도르래 자리 2곳, 인장 스프링 고정 블록, 모터 선 묶는 자리 2곳.")
    out.append("  03: 선반의 스프링 혀 4개와 그 밑 오목 자리, SP16T 모서리 받침.  04: 분배기 홈 눌림 마루, 기둥 구멍 · 처마 판 핀 구멍 눌림 돌기.")
    out.append("  05: 날개 홈 돌기.  10: 잠금 고리 핀 뿌리.  11: 배터리 틀(이제 윗면을 판에 대고 뒤집어 뽑고, 윗판의 잎 4개가 배터리를 누릅니다).")
    out.append(f"- 2026-12-16 저녁 카드(03_box_tray가 {TMC_FIX_TIME})나 2026-12-19 낮 카드(02_deck_towers가 {DRIVE_FIX_02_TIME})를")
    out.append(f"  쓰고 있으면 {nums}번과 이 글, md5_list.txt를 바꿉니다. {keep}번은 그대로입니다.")
    out.append("  그보다 앞선 카드면 위 2026-12-16 줄대로 06을 바꾼 뒤 이 7개도 바꿉니다.")
    out.append("")
    out.append("2026-12-23에 바뀐 것")
    nums = ", ".join(AFTER_SIZES)
    out.append(f"- 산 부품의 제조사 도면과 판매 사진에 맞춰 {nums}번을 다시 만들었습니다.")
    out.append("  02: 감속기가 닿는 면, 모터 옆 커넥터가 들어갈 칸, 출력축 축받이.  11: 탑 덮개의 발(02와 같은 모양).")
    out.append("  04: 분배기 기판(약 0.65 mm)을 누르는 기둥.  03: 모터 드라이버 누름쇠, SP16T 선반의 앞 가장자리.")
    out.append(f"- 2026-12-22 카드(02_deck_towers가 {CARD_1222_02_TIME})를 쓰고 있으면 {nums}번과 이 글, md5_list.txt를 바꿉니다.")
    out.append("  그 카드의 02, 04, 11번으로는 뽑지 않습니다(산 부품과 맞지 않습니다). 나머지 " + str(len(PLATES) - len(AFTER_SIZES)) + "개는 그대로입니다.")
    nums = ", ".join(AFTER_PLUGS)
    out.append(f"- 같은 날 ㄱ자 플러그와 감쇠기의 실제 길이에 맞춰 {nums}번을 한 번 더 만들었습니다.")
    out.append("  03: SP16T 선반 자리와 네 귀퉁이 받침, 피그테일 끝을 눕히는 벽, 모터 선 와고 4개 칸.  04: 선반을 누르는 기둥 4개.")
    out.append("  먼저 만든 것(" + ", ".join(f"{n}번 {FIRST_1223_TIMES[n]}" for n in AFTER_PLUGS) + ")으로는 뽑지 않습니다. 플러그가 상자 앞벽에 닿습니다.")
    out.append("")
    out.append("2. 파일 목록")
    out.append(pad("번호", 6) + pad("파일 이름", 28) + pad("판 이름", 26) + pad("판 종류", 22) + pad("시간", 13) + pad("필라멘트", 10) + pad("색", 10) + "언제 뽑나")
    missing = []
    for card, plate, kname, parts, bed, when, measure in PLATES:
        if card in rows:
            sec, grams = rows[card]
            t, g = hm(sec), "%.1f g" % grams
        else:
            t, g = "-", "-"
            missing.append(card)
        out.append(pad(num(card), 6) + pad(card, 28) + pad(kname, 26) + pad(bed, 22) + pad(t, 13) + pad(g, 10)
                   + pad("파란색" if when == DONE or num(card) in BLUE else "흰색", 10) + when)
    if missing:
        out.append("(시간과 필라멘트가 - 인 파일은 아직 이 폴더에 없습니다: " + ", ".join(missing) + ")")
    out.append("")
    out.append("들어 있는 부품")
    for card, plate, kname, parts, bed, when, measure in PLATES:
        out.append(f"- {num(card)}: {parts}")
    out.append("")
    out.append("3. 뽑는 순서 (권장)")
    arrow = lambda nums: ", ".join(f"{n} {name_of[n]}" for n in nums) + " 순서"
    note = lambda n: next(p[6] for p in PLATES if num(p[0]) == n)
    out.append("(1) 07 기둥은 12-15에 뽑았습니다. 잘 뽑혔으면 다시 뽑지 않습니다.")
    out.append("(2) 지금 뽑아도 되는 판: " + arrow(ORDER_NOW))
    for n in ORDER_NOW:
        if note(n):
            out.append(f"    - {n} {name_of[n]}: {note(n)}")
    out.append("    08, 05, 10, 06, 04는 흰색, 02와 11은 파란색입니다. 04 다음에 필라멘트를 파란색으로 갈아 끼웁니다.")
    out.append("(3) 한 가지를 확인한 뒤에 뽑는 판")
    for n in ORDER_CHECK:
        out.append(f"    - {n} {name_of[n]}({'파란색, 11 다음' if n in BLUE else '흰색, 12 앞'}): {note(n)}")
    out.append("(4) 맨 나중에 뽑는 판: " + arrow(ORDER_LAST))
    for n in ORDER_LAST:
        if note(n):
            out.append(f"    - {n} {name_of[n]}: {note(n)}")
    out.append("판마다 층 검사에서 본 것은 GitHub의 hardware/cad/print/README.md \"뽑기 전에\" 표에 있습니다.")
    out.append("")
    out.append("4. 필라멘트와 시간 (Bambu Studio 계산값이라 실제와 조금 다를 수 있습니다)")
    if missing:
        out.append(f"- 합계는 파일 {len(PLATES)}개가 모두 들어온 뒤에 적습니다.")
    else:
        allc = [c for c, *_ in PLATES]
        g_all = sum(rows[c][1] for c in allc)
        s_all = sum(rows[c][0] for c in allc)
        rest = [c for c in allc if num(c) not in ORDER_LAST]
        g_rest, s_rest = sum(rows[c][1] for c in rest), sum(rows[c][0] for c in rest)
        no_wall = [c for c in allc if num(c) != "09"]
        g_nw, s_nw = sum(rows[c][1] for c in no_wall), sum(rows[c][0] for c in no_wall)
        out.append(f"- 12와 09를 뺀 나머지 10판: {g_rest:,.0f} g, {hm(s_rest)}")
        out.append(f"- 12(머리 덮개)까지: {g_nw:,.0f} g, {hm(s_nw)}")
        out.append(f"- 09(벽 거치대)까지 모두: {g_all:,.0f} g, {hm(s_all)}")
        out.append("- 무게는 Bambu Studio의 Generic PLA 밀도(1.24 g/cm³)로 셈한 값입니다. 가진 PLA의 밀도는 모르고,")
        out.append("  무광 PLA는 더 무거울 수 있어서 실제로는 최대 약 6 % 더 들 수 있습니다(추정, 밀도 1.31 g/cm³일 때).")
        weight = lambda nums: sum(rows[c][1] for c in allc if num(c) in nums)
        order = [n for n in ORDER_NOW + ORDER_CHECK + ORDER_LAST if n not in BLUE]
        blue = [n for n in BLUE if n != "09"]
        out.append("- 1 kg 한 롤로는 모자라서 파란색과 흰색 두 롤로 나눠 뽑습니다. 받침과 탑은 파란색, 머리는 흰색입니다.")
        out.append(f"  파란색: {', '.join(blue)} = {weight(blue):,.0f} g (벽 거치대 09까지 뽑으면 {weight(BLUE):,.0f} g)")
        out.append(f"  흰색: {', '.join(order)} = {weight(order):,.0f} g (07은 12-15에 뽑은 것을 그대로 씁니다)")
        out.append(f"  {', '.join(HIDDEN)}은 머리 덮개 안에 숨어 무슨 색이든 겉에서 보이지 않습니다. 한 판 안에서 색을 바꾸는 일은 없습니다.")
        big = sorted((c for c in rest), key=lambda c: -rows[c][1])[:3]
        out.append("- 큰 판(" + ", ".join(sorted(num(c) for c in big)) + ")을 걸기 전에 스풀을 저울에 달아 봅니다.")
        out.append("  빈 스풀 무게를 뺀 남은 양이 그 판과 뒤에 남은 판에 드는 양보다 넉넉히 많아야 합니다.")
        tail = ["02", "01", "11"]
        if all(any(num(c) == n for c in rows) for n in tail):
            g_tail = sum(rows[c][1] for c in rows if num(c) in tail)
            g_tail_dense = int(round(g_tail * 1.31 / 1.24, -1))
            out.append(f"  예: 02를 걸 때는 02, 01, 11에 {g_tail:,.0f} g(밀도 1.31이면 약 {g_tail_dense} g)이 드니,")
            out.append(f"  {g_tail_dense + 10} g보다 넉넉히 많이 남은 스풀이어야 합니다.")
    out.append("")
    out.append("5. 뽑을 때")
    out.append("- 프린터에 텍스처 PEI 판이 끼워져 있는지 먼저 봅니다. 모든 파일이 이 판용이고, 판 종류가 다르면 프린터가 멈춥니다.")
    out.append("- 06 날개는 필름을 붙일 면이 맨 위에 오게 눕혀 뽑고, 그 윗면만 다림질합니다. 필름은 이 다림질한 윗면에 붙입니다.")
    out.append("  텍스처 판에 닿았던 무늬 면에는 붙이지 않습니다. 붙이기 전에 필름 자리(작은 홈 네 곳이 표시하는 9 × 35 mm)를")
    out.append("  알코올(IPA)로 닦고 말린 뒤 붙여 누릅니다. 다림질한 윗면이 긁히지 않게 다룹니다.")
    out.append("  처음에는 필름 하나만 붙여 하루 두고 들뜨지 않는지 봅니다. 들뜨면 그 자리만 #1000, #2000 물사포로 물을 묻혀")
    out.append("  살짝 문지른 뒤 다시 봅니다(GitHub의 hardware/안테나_부착과_배선.md 2절).")
    out.append("- 필라멘트 색을 바꾼 뒤에는 노즐에서 나오는 실이 새 색으로 완전히 바뀔 때까지 밀어내고 나서 판을 겁니다.")
    out.append("  파일이 시작할 때 저절로 밀어내는 실은 105 mm뿐입니다. 12 머리 덮개는 지붕을 판에 대고 뽑아 첫 층이 곧 겉면이라,")
    out.append("  파란색 다음에 흰색으로 뽑을 때 파란 물이 남으면 지붕에 그대로 보입니다.")
    out.append("- 롤마다 스풀 라벨의 권장 온도를 봅니다. 이 파일들은 노즐 220 °C, 판 55 °C입니다. 라벨 값과 많이 다르면 다시 슬라이스합니다.")
    out.append("- PLA는 닫힌 프린터 안이 더워지면 노즐이 막힐 수 있습니다. 뽑는 동안 앞문을 열고 위 유리 뚜껑도 벗겨 둡니다")
    out.append("  (판 온도가 45 °C를 넘을 때의 Bambu 권장입니다. 이 파일들은 모두 판 55 °C입니다).")
    out.append("- 파일은 카드 맨 위(폴더 없이)에 두어야 프린터가 찾습니다. 이 글 파일은 프린터가 무시합니다.")
    out.append("- 카드는 프린터에서만 포맷합니다(화면의 Settings에서 SD Card 메뉴를 열고 Format). 포맷하면 파일이 지워지니 포맷한 뒤에 파일을 넣습니다.")
    out.append("- 예전 카드의 파일은 노트북에서 지우고 이 폴더의 파일을 넣습니다. md5_list.txt는 복사가 맞는지 볼 때만 씁니다.")
    out.append("- 파일마다 판 그림(미리보기)을 넣었습니다. 그림이 없는 파일은 프린터 목록에 나오지 않았습니다.")
    out.append("  그래서 GitHub의 gcode 파일을 그대로 카드에 넣으면 목록에 나오지 않을 수 있습니다.")
    out.append("- 이 파일들은 설계값으로 만든 것이고, 07 기둥 말고는 아직 뽑아 본 것이 없습니다.")
    out.append("")
    out.append("원본 파일과 설명: github.com/DeteCam/receiver 의 hardware/cad/print/")
    return "\n".join(out) + "\n"


OUT_DIR.mkdir(parents=True, exist_ok=True)
for card, plate, *_ in PLATES:
    if ONLY is not None and card[:2] not in ONLY:
        continue
    gmd5 = build(card, plate)
    print(f"built {card}.gcode.3mf  from {plate}.gcode.3mf  gcode md5 {gmd5}")

rows = {}
for card, plate, *_ in PLATES:
    p = OUT_DIR / f"{card}.gcode.3mf"
    if p.exists():
        sec, grams, gmd5 = facts(p)
        rows[card] = (sec, grams)
        print(f"{p.name:36s} {p.stat().st_size:>10d}  file {hashlib.md5(p.read_bytes()).hexdigest()}  gcode {gmd5}  {hm(sec)}  {grams:.1f} g")
(OUT_DIR / "00_READ_ME.txt").write_text(readme(rows), encoding="utf-8")

known = {f"{card}.gcode.3mf" for card, *_ in PLATES} | {"00_READ_ME.txt", "md5_list.txt"}
other = sorted(p.name for p in OUT_DIR.iterdir() if p.is_file() and p.name not in known)
if other:
    print("other files in the output folder (not made by this script):", ", ".join(other))
with open(OUT_DIR / "md5_list.txt", "w", encoding="utf-8") as f:
    for p in sorted(OUT_DIR.iterdir()):
        if p.is_file() and p.name != "md5_list.txt":
            f.write(f"{hashlib.md5(p.read_bytes()).hexdigest()}  {p.name}\n")
print(f"{len(rows)} of {len(PLATES)} card files are in {OUT_DIR}")
