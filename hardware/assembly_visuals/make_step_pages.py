"""Makes hardware/assembly_steps/: one Markdown page for every step of the assembly, which GitHub shows by itself.  Design values.

A page has the moving picture of the step, what to have at hand (parts with a picture, tools), what to mind, the actions one by
one (each with a picture of the moment it is done), what to look at in the end, and links to the step before and after it.
Nothing is written twice.  The words come from the data of the web viewer (web_viewer/assembly_data.js, made by
export_web_viewer_data.py), so a page says what the film and the viewer say; the headings of the parts of the assembly come from
hardware/조립_순서.md.  The pictures are taken out of the pieces of the film (out/<step>.mp4, made by make_assembly_video.py).
Make those two first, both from the same code (times and order of the actions have to agree), then the pages:
  python3 hardware/assembly_visuals/make_step_pages.py               # pictures that are older than their piece, and all pages
  python3 hardware/assembly_visuals/make_step_pages.py --only C9,D7d # the pictures of these steps, and all pages
Needs ffmpeg with libwebp, numpy and pillow.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

from assembly_tables import together
from web_viewer_notes import TEST_STEPS

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.normpath(os.path.join(HERE, ".."))
ORDER_DOC = "조립_순서.md"
WALL_DOC = "벽에_걸기.md"

WIDE = 960                      # width of the moving picture: its words can still be read, and GitHub shows about 1000 at most
TRIES = ((8, 50), (6, 45), (5, 35))   # pictures a second (the film is drawn at 15) and quality: the first that is small enough
LIMIT = 1.5e6                   # bytes of one moving picture
HOLD = 2.0                      # seconds the last picture stands before it starts again
STILL_W, STILL_Q = 800, 62      # a picture of one action
THUMB_W, THUMB_Q = 240, 60      # in the table of contents
PART_W, PART_Q = 300, 70        # a part on its own
MEASURE_W = 700                 # a part with the places to measure
TOP, CARD_X = 82.0, 800.0       # layout of the film (1280 x 720): under the title, left of the card of the parts introduction

# the letter a step starts with -> the part of the assembly it belongs to; the names of A to H come from 조립_순서.md
FIRST = ("P", "부품 알아보기")
LAST = ("M", "안 맞는 부품이 있을 때만")
MORE = {"시작": "A", "완성": "G", "랜선": "G"}

KIND = {"part": "부품 놓기", "nut": "너트 넣기", "screw": "나사 조이기", "wire": "선 잇기", "plug": "꽂기", "turn": "돌려 잠그기", "move": "움직이기"}
# drawn as a line in the film, but not an electric wire: how the item's name starts -> the word
LINE_KIND = {"tie_": "묶기", "cord_": "줄 걸기"}
SORTS = ("출력", "전자", "안테나", "받침", "벽", "선", "나사", "너트", "시험", "안내")

# tools: a pattern in the words of a step (or an item the film brings, "@prop_...") -> its name on the page
TOOLS = (
    (r"@prop_driver_", "십자 드라이버(축 지름 5 mm, 축 길이 100 mm)"),
    (r"@prop_thin_|가는 드라이버|정밀 드라이버|4 mm보다 가는", "축이 4 mm보다 가는 십자 드라이버"),
    (r"@prop_key_|육각 렌치", "2.5 mm 육각 렌치"),
    (r"핀셋", "핀셋"), (r"긴 코 플라이어", "긴 코 플라이어"), (r"펜치", "펜치"), (r"니퍼", "니퍼"),
    (r"칼로|칼 ", "칼"), (r"줄로 다듬|줄로 갈", "줄(다듬는 도구)"), (r"이쑤시개|@prop_pick", "이쑤시개"),
    (r"(?<!절연 )테이프|이름표 붙이기", "마스킹 테이프"), (r"절연 테이프", "절연 테이프"),
    (r"번호를 적|이름표 붙이기", "펜"),
    (r"알코올|IPA", "알코올 솜(IPA)"), (r"유성펜|빨간 펜", "빨간 유성펜"), (r"연필", "연필"),
    (r"수평자", "수평자"), (r"직각자", "직각자"), (r"노트북", "노트북"), (r"온도계", "온도계(빌렸을 때만)"),
    (r"책 몇 권|책을|책 위|책으로", "책 몇 권"), (r"8 mm 스패너", "8 mm 스패너"), (r"나무젓가락", "나무젓가락"),
    (r"빵 끈|벨크로", "빵 끈이나 벨크로"), (r"자 두 자루", "자 2자루"), (r"@prop_cell_", "AA 건전지 4개(뚜껑을 받침)"),
    (r"@prop_thread_0_lo", "실 60 cm쯤 2가닥"), (r"@clip_wall", "빨래집게"), (r"@prop_weight", "370 g짜리 물건"),
    (r"@prop_block", "5.5 cm 높이의 물건"), (r"@prop_lan_plug", "랜선"),
)
# ... and what the words of a step do not name: step -> tools
TERMINAL = "작은 드라이버(축 3 mm쯤, 십자나 일자): PD 트리거의 나사 단자"
MORE_TOOLS = {"A3": ("알코올 솜(IPA)",), "C2a": ("축이 4 mm보다 가는 십자 드라이버",), "C14": (TERMINAL,), "F2": (TERMINAL,),
              "D12a": ("니퍼나 가위",)}
# what a wire is made from -> the card of the parts introduction that shows it
MADE_FROM = (("듀폰 Y", "dup_3v3"), ("듀폰", "dup_sp1"), ("XH2.54", "pw_xh"), ("USB-C", "pw_usbc"),
             ("RG316", "jumper1"), ("실리콘선", "x9v"), ("케이블 타이", "tie_pd"), ("모터에 딸린", "xmot0"), ("PE 합사", "cord_wall"))
# ... and for the parts that have no card of their own: the card with the same thing, or with the set it comes in
SHOWN_BY = {"test_bank": "bank", "test_bank_door": "bank", "test_pd": "pdtrig", "test_p1": "usbc_cable",
            "wilk1_adp": "adapters", "gearbox": "motor"}
# ... and where the film shows fewer of them than the step needs
FEWER = {"B1": "그림에는 3장만 보인다. 나머지 14장도 똑같이 붙인다"}


# ---------------------------------------------------------------- the data
def load(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    start = text.index("window.DETECAM_SCENE = ") + len("window.DETECAM_SCENE = ")
    return json.loads(text[start:text.rindex(";")])


def headings():
    """'B' -> ('B. 고리', the file it is in, its anchor), from the headings of the assembly order."""
    out = {}
    with open(os.path.join(HW, ORDER_DOC), encoding="utf-8") as f:
        for line in f:
            m = re.match(r"## ([A-Z])\. (.+)", line)
            if m:
                head = f"{m.group(1)}. {m.group(2).strip()}"
                anchor = re.sub(r"[^\w\- ]", "", head.lower()).replace(" ", "-")
                out[m.group(1)] = (head, ORDER_DOC, anchor)
    return out


def file_name(code):
    """The name of a step in file names: 'A1+A2' has a sign that addresses read as a space."""
    return code.replace("+", "_")


def link(path):
    """A path as the address of a link: spaces and brackets would end it."""
    return urllib.parse.quote(path, safe="/#_-.~가-힣") if re.search(r"[ ()]", path) else path


def group_of(step):
    code = step["code"]
    if step.get("measure"):
        return LAST[0]
    return MORE.get(code, code[0])


def ordered(steps):
    """The steps in the order of the pages: the film's, with the two things that are not for everybody (the wall, the LAN cable)
    and the pages for parts that do not fit at the end.  The title picture of the film goes to the table of contents."""
    rank = {"랜선": 2}
    keyed = [(3 if s.get("measure") else rank.get(s["code"], 1 if group_of(s) == "H" else 0), i, s)
             for i, s in enumerate(steps) if not (s.get("final") and s["code"] == "0")]
    return [s for _, _, s in sorted(keyed, key=lambda k: k[:2])]


def brought_items(step, items):
    """Names of the items that are not there when the step begins and are on the picture later (drivers and keys)."""
    out = set()
    for i, tr in step["tracks"].items():
        seen = [k[1 + tr["f"].index(0)] for k in tr["k"]] if 0 in tr["f"] else [0]
        if not seen[0] and any(seen):
            out.add(items[int(i)]["n"])
    return out


# ---------------------------------------------------------------- words
def words_of(step, info):
    parts = [step["text"], *step["care"], *(n[1] for n in step["note"]), *(a["text"] for a in step["acts"])]
    parts += [info[k].get("tight", "") for k in step["uses"] if k in info]
    return "\n".join(parts)


def tools_of(step, data):
    # a sentence that says what not to do ("테이프로 고정하지 않기") names no tool
    text = " ".join(w for w in re.split(r"(?<=[.:,)]) |\n", words_of(step, data["info"])) if "지 않" not in w)
    shown = brought_items(step, data["items"])
    out = []
    for pattern, name in TOOLS:
        for one in pattern.split("|"):
            if (any(n.startswith(one[1:]) for n in shown) if one.startswith("@") else re.search(one, text)):
                out.append(name)
                break
    return out + [t for t in MORE_TOOLS.get(step["code"], ()) if t not in out]


NUMBERED = re.compile(r"(소자|번호표) (\d+)")


def bare(act):
    """What an action says without its number, so that equal ones that follow each other become one line."""
    text = re.sub(r" · \d+/\d+ · ", " · ", act["text"])
    text = re.sub(r" \d+/\d+$", "", text)
    if is_lead(act):
        text = text.partition(" · ")[2]                      # the same words for another lead: P2, then P3
    return act["k"], NUMBERED.sub(r"\1", text)


def is_lead(act):
    """An action that says 'P2 · ...': one electric wire (the antenna cables have a number instead)."""
    return act["k"] in ("wire", "plug") and " · " in act["text"] and not NUMBERED.search(act["text"])


def lines_of(step):
    """[(kind, words, how many, start, end)]: the actions of a step, equal ones in a row as one line."""
    out = []
    for act in step["acts"]:
        key = bare(act)
        if out and out[-1]["key"] == key:
            out[-1]["acts"].append(act)
        else:
            out.append(dict(key=key, acts=[act]))
    for row in out:
        acts, (kind, text) = row["acts"], row["key"]
        many = len(acts)
        row["t0"], row["t1"] = min(a["t0"] for a in acts), max(a["t1"] for a in acts)
        found = [NUMBERED.search(a["text"]) for a in acts]
        if all(found):
            text = text.replace(found[0].group(1), f"{found[0].group(1)} {', '.join(m.group(2) for m in found)}번", 1)
        elif many == 1:
            text = re.sub(r" · 1/1 · ", " · ", acts[0]["text"])
        elif is_lead(acts[0]):
            text = f"{together([a['text'].partition(' · ')[0] for a in acts])} · {text}"
        elif kind in ("screw", "nut"):
            name, _, how = text.partition(" · ")
            text = f"{name} {many}개 · {how}"
        else:
            text = f"{text} {many}개"
        row["kind"], row["text"] = kind, text
        row["where"] = next((a["where"] for a in acts if a.get("where")), "")
    return out


def kind_of(row):
    """The word in front of an action."""
    first = row["acts"][0]["items"][0] if row["acts"][0]["items"] else ""
    return LINE_KIND.get(first[:first.find("_") + 1], KIND["wire"]) if row["kind"] == "wire" else KIND[row["kind"]]


def keys_of(act, data):
    """The entries of the parts list that an action moves."""
    return [data["key_of"].get(n, "") for n in act["items"]]


def first_words(note):
    """(the first sentence of a note, the rest).  One that is only a name or a size ('221-415 5구') takes the next with it."""
    said = note.rstrip(".").split(". ")
    n = 1 if said[0].endswith("다") else 2
    return ". ".join(said[:n]), ". ".join(said[n:])


def more_words(row, step, data):
    """The second line of an action: what a part is for, where a screw goes and how hard, which cable a wire is."""
    act = row["acts"][0]
    d = data["info"].get(keys_of(act, data)[0], {}) if act["items"] else {}
    if row["kind"] == "part":                                # what it is; the rest of its note can be opened
        first, rest = first_words(d.get("note", ""))
        first += ". " + FEWER[step["code"]] if step["code"] in FEWER else ""
        fold = f"\n\n<details><summary>이 부품 더 알아보기</summary>\n\n{rest}.\n\n</details>" if rest else ""
        return first + "." + fold if first else ""
    if row["kind"] == "screw":
        where = f"자리: {row['where']}" if row["where"] else d.get("note", "").rstrip(".")
        return " ".join(x for x in (where and where + ".", d.get("tight", "")) if x)
    if row["kind"] == "nut":                                 # what they hold; where they go is in the line itself
        held = [data["info"][k]["note"].partition("에 쓰는 너트")[0] for a in row["acts"] for k in keys_of(a, data)]
        return f"{', '.join(dict.fromkeys(held))}에 쓰는 너트."
    if row["kind"] in ("wire", "plug"):                      # ... if all of them are the same
        cables = {data["info"].get(k, {}).get("cable", "") for a in row["acts"] for k in keys_of(a, data)}
        cable = cables.pop() if len(cables) == 1 else ""
        return cable + "." if cable.endswith("다") else cable
    return ""


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ")


# ---------------------------------------------------------------- pictures
class Film:
    """The pieces of the film, and the pictures taken out of them."""

    def __init__(self, pieces, out):
        self.pieces, self.out = pieces, out
        os.makedirs(os.path.join(out, "images"), exist_ok=True)

    def piece(self, code):
        return os.path.join(self.pieces, f"{code}.mp4")

    def path(self, name):
        return os.path.join(self.out, "images", name)

    def has(self, name):
        return os.path.exists(self.path(name + ".webp"))

    def frames(self, step, times):
        """The pictures of a step at some times (s), as arrays.  One pass through the piece."""
        code = step["code"]
        info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                               "stream=width,height,nb_frames,r_frame_rate", "-of", "json", self.piece(code)],
                              capture_output=True, text=True, check=True).stdout
        s = json.loads(info)["streams"][0]
        w, h, n = int(s["width"]), int(s["height"]), int(s["nb_frames"])
        a, b = map(int, s["r_frame_rate"].split("/"))
        if abs(n * b / a - step["dur"]) > 0.1:
            print(f"{code}: the piece is {n * b / a:.1f} s, the data says {step['dur']} s. Make both again from the same code.")
        want = [min(n - 1, max(0, int(t * a / b + 1e-6))) for t in times]
        pick = "+".join(f"eq(n\\,{i})" for i in sorted(set(want)))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-i", self.piece(code), "-vf", f"select='{pick}'",
                              "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        pics = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
        return [pics[sorted(set(want)).index(i)] for i in want]

    def moving(self, code):
        """The whole step as a moving WebP that starts again by itself."""
        name = self.path(f"{file_name(code)}.webp")
        for fps, quality in TRIES:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-i", self.piece(code), "-an", "-vf",
                            f"fps={fps},scale={WIDE}:-2:flags=lanczos,tpad=stop_mode=clone:stop_duration={HOLD}",
                            "-c:v", "libwebp_anim", "-lossless", "0", "-q:v", str(quality), "-compression_level", "4",
                            "-loop", "0", "-vsync", "0", name], check=True)
            if os.path.getsize(name) <= LIMIT:
                break

    def save(self, pic, box, width, quality, name):
        """Part of a picture (x0, y0, x1, y1 in the layout of 1280 x 720), made `width` wide."""
        k = pic.shape[1] / 1280.0
        x0, y0, x1, y1 = (round(v * k) for v in box)
        im = Image.fromarray(pic[y0:y1, x0:x1])
        im.resize((width, round(im.height * width / im.width)), Image.LANCZOS).save(self.path(name), quality=quality, method=5)


def under(pic):
    """How far down the picture of a step goes: the top of the boxes with the words (layout of 1280 x 720).  They are white or
    amber, begin 24 from the left, and stand on each other with gaps of a few pixels; words in them break the colour too."""
    k = pic.shape[1] / 1280.0
    strip = pic[:, round(36 * k):round(40 * k)].astype(int)
    white = (strip.min(2) >= 236).mean(1) > 0.8              # the background is 228, a box over a blue part 243
    amber = ((strip[..., 0] > 185) & (strip[..., 0] - strip[..., 2] > 22)).mean(1) > 0.8
    top = y = round(674 * k)
    while y > pic.shape[0] // 3 and top - y < 15 * k:
        y -= 1
        if white[y] or amber[y]:
            top = y
    return top / k - 6.0


def around(pic, box):
    """The part of a picture inside `box` that is not background, with some room and the shape 3 : 2."""
    k = pic.shape[1] / 1280.0
    x0, y0, x1, y1 = (round(v * k) for v in box)
    view = pic[y0:y1, x0:x1].astype(int)
    on = np.abs(view - view[4, 4]).max(2) > 14
    xs, ys = np.nonzero(on.sum(0) > 2)[0], np.nonzero(on.sum(1) > 2)[0]
    if not len(xs) or not len(ys):
        return box
    cx, cy = (xs[0] + xs[-1]) / 2.0, (ys[0] + ys[-1]) / 2.0
    w = min(1.15 * max(xs[-1] - xs[0], 1.5 * (ys[-1] - ys[0]), 90 * k), x1 - x0, 1.5 * (y1 - y0))
    cx, cy = min(max(cx, w / 2.0), x1 - x0 - w / 2.0), min(max(cy, w / 3.0), y1 - y0 - w / 3.0)
    return ((x0 + cx - w / 2.0) / k, (y0 + cy - w / 3.0) / k, (x0 + cx + w / 2.0) / k, (y0 + cy + w / 3.0) / k)


def card_times(step):
    return [(c["t0"] + c["t1"]) / 2.0 if not c.get("dims") else c["t1"] - 0.4 for c in step["cards"]]


def draw(step, film):
    """All pictures of one step."""
    code, name = step["code"], file_name(step["code"])
    if step.get("intro"):                                    # one picture for each part: easier to read than a film
        pics = film.frames(step, card_times(step))
        low = under(pics[0])
        for i, pic in enumerate(pics):
            if step.get("measure"):
                film.save(pic, (0.0, TOP, CARD_X, low), MEASURE_W, STILL_Q, f"{name}_{i + 1}.webp")
            else:
                film.save(pic, around(pic, (0.0, TOP, CARD_X, low)), PART_W, PART_Q, f"{name}_{i + 1}.webp")
        film.save(pics[0], (0.0, TOP, CARD_X, low), THUMB_W, THUMB_Q, f"small/{name}.webp")
        return
    film.moving(code)
    rows = lines_of(step)
    review = step.get("rv")
    after = [r["t0"] for r in rows[1:]] + [step["dur"]]      # the picture is taken before the next action begins
    ends = [max(min(r["t1"] + 0.2, nxt - 0.034), r["t1"] - 0.034) for r, nxt in zip(rows, after)]
    pics = film.frames(step, ends + [step["dur"] - 0.05, (review[0] - 0.1) if review else step["dur"] - 0.05])
    low = under(pics[-2])
    if len(rows) > 1:
        for i, pic in enumerate(pics[:-2]):
            film.save(pic, (0.0, TOP, 1280.0, low), STILL_W, STILL_Q, f"{name}_{i + 1}.webp")
    if len(rows) > 1 and np.abs(pics[-1].astype(int) - pics[-3]).mean() < 0.4:   # the last action looks the same
        if film.has(f"{name}_end"):
            os.remove(film.path(f"{name}_end.webp"))
    else:
        film.save(pics[-1], (0.0, TOP, 1280.0, low), STILL_W, STILL_Q, f"{name}_end.webp")
    film.save(pics[-2], (0.0, TOP, 1280.0, low), THUMB_W, THUMB_Q, f"small/{name}.webp")


# ---------------------------------------------------------------- pages
def nav(step, order):
    """The line with the step before, the table of contents and the step after."""
    i = order.index(step)
    out = []
    if i:
        out.append(f"이전: [{order[i - 1]['title']}]({link(file_name(order[i - 1]['code']) + '.md')})")
    out.append("[차례](README.md)")
    if i + 1 < len(order):
        out.append(f"다음: [{order[i + 1]['title']}]({link(file_name(order[i + 1]['code']) + '.md')})")
    return " · ".join(out)


ALIKE = re.compile(r"(필름 안테나|모터 와고)(?: ·)? (소자 \d+|\d[AB])$")   # one row for all of them, with their numbers
LEAD = re.compile(r"(\w+) ?\([^)]+\)$")                                    # 'U2(+)', 'P4 (2B)': one lead of a cable


def few_words(labels):
    """The labels of wires, the numbers of films: 'D1 ~ D10, P2', '소자 1, 3, 5번'."""
    if labels and all(re.match(r"소자 \d+$", x) for x in labels):
        return f"소자 {', '.join(sorted((x[3:] for x in labels), key=int))}번" if len(labels) > 1 else ""
    if not all(re.match(r"[A-Z]\d+$", x) for x in labels):
        return ", ".join(labels)
    runs = []
    for letter, n in sorted((x[0], int(x[1:])) for x in labels):
        if runs and runs[-1][0] == letter and runs[-1][-1] == n - 1:
            runs[-1].append(n)
        else:
            runs.append([letter, n])
    return ", ".join(f"{c}{ns[0]} ~ {c}{ns[-1]}" if len(ns) > 2 else ", ".join(f"{c}{n}" for n in ns) for c, *ns in runs)


class Parts:
    """The picture of every part: the seller's photo of a bought part, the drawing of a printed one."""

    def __init__(self, data):
        self.info, self.pic = data["info"], {}
        look = {}                                            # for the parts without a card: one that looks the same
        for step in data["steps"]:
            for i, card in enumerate(step.get("cards", []) if not step.get("measure") else []):
                d = self.info.get(card["key"], {"name": card["name"]})
                pic = f"images/{file_name(step['code'])}_{i + 1}.webp"
                if card["photo"] and d_kind(d) not in ("나사", "너트"):
                    pic = f"../assembly_visuals/web_viewer/{card['photo'][0]}"
                self.pic[card["key"]] = pic
                look.setdefault(d["name"], pic)
                look.setdefault(self.stem(card["key"], d), pic)
        for key, d in self.info.items():
            card = next((c for word, c in MADE_FROM if word in d.get("cable", "")), None)
            self.pic.setdefault(key, look.get(d["name"]) or self.pic.get(card) or look.get(self.stem(key, d), ""))
        for key, card in SHOWN_BY.items():
            self.pic[key] = self.pic[key] or self.pic[card]

    @staticmethod
    def stem(key, d):
        """wago_B and wago_A, film_07 and film_00 look the same.  Printed parts and screws stand for themselves."""
        return key if d_kind(d) in ("출력", "나사", "너트") else re.sub(r"_?(\d+|\d?[A-F])$", "", key) + "_"

    def rows(self, step, data):
        """[picture, name, how many, words] of everything the step takes out of the bag.  What a part is for stands with
        its action, so the words are here only for a part without one; wires are listed by the cable they are cut from.
        All films are the same until they are in the ring: no numbers here."""
        told = {k for a in step["acts"] for k in keys_of(a, data)}
        out = []
        for key, d, many in self.in_hand(step, lambda n, had: n - had):
            name, film = re.subn(r" · 소자 \d+$", "", d["name"])
            text = "" if film or key in told or step["code"] in TEST_STEPS else first_words(d.get("note", ""))[0]
            if d["kind"] == "선" and d.get("cable"):
                name, text = re.split(r"\. |, 계산한 길이", d["cable"])[0], d["label"]
            out.append((self.pic[key], *counted(name, many), text))
        return self.merged(out)

    def ready(self, step):
        """What an earlier step has put together, in a few words.  Screws and nuts are in it already, without a word."""
        rows = []
        for _, d, many in self.in_hand(step, lambda n, had: had):
            if d["kind"] == "선" and re.match(r"[A-Z]\d", d["label"]):
                rows.append(("", "선", 1, d["label"]))
            elif d["kind"] not in ("나사", "너트"):
                rows.append(("", *counted(d["name"], many), ""))
        out = []
        for _, name, many, which in self.merged(rows):
            if name == "선":
                out.append(f"선 {which}")
            else:
                out.append(name + (f" {many}개" if many > 1 else "") + (f"({which})" if which else ""))
        return out

    def in_hand(self, step, share):
        """[(key, entry, how many)] of a step; share(all, those from earlier steps) says how many count."""
        had = step.get("had", {})
        out = [(key, d, share(n, had.get(key, 0)))
               for key, n in step["uses"].items() for d in [self.info.get(key)] if d and d["kind"] != "안내"]
        rank = {kind: i for i, kind in enumerate(SORTS)}
        return sorted((r for r in out if r[2] > 0), key=lambda r: rank.get(r[1]["kind"], 99))

    @staticmethod
    def merged(rows):
        """Films, motor WAGOs and the leads of one cable that differ in their number only stand in one row."""
        out = {}
        for pic, name, many, text in rows:
            m, lead = ALIKE.match(name), LEAD.match(text)
            key, which = m.groups() if m else (name, lead.group(1) if lead else text)
            e = out.setdefault(key, [pic, key, 0, []])
            e[0] = e[0] or pic
            e[2] += 0 if lead and which in e[3] else many
            if which and which not in e[3] and which not in key:
                e[3].append(which)
        return [[*e[:3], few_words(e[3])] for e in out.values()]


def counted(name, many):
    """'SMA–U.FL 어댑터 16개' is one thing in the scene, and 16 on the table."""
    m = re.match(r"(.*?) (\d+)(?:개|가닥)(\(.*\))?$", name) if many == 1 else None
    return (m.group(1) + (m.group(3) or ""), int(m.group(2))) if m else (name, many)


def d_kind(d):
    return d["kind"] if d else ""


# GitHub makes the columns of a table as narrow as their words allow, pictures too: these headings cannot be broken
PICTURE, COUNT = "{0}그림{0}", "수&#8288;량"


def part_table(rows):
    """Columns that would be empty in every row are left out."""
    full = [[f'<img src="{link(pic)}" width="110" alt="">' if pic else "", cell(name), str(many), cell(text)]
            for pic, name, many, text in rows]
    keep = [i for i in range(4) if i in (1, 2) or any(r[i] for r in full)]
    head = (PICTURE.format("&nbsp;" * 8), "부품", COUNT, "설명")
    return ["| " + " | ".join(r[i] for i in keep) + " |" for r in (head, ["---"] * 4, *full)]


def page(step, order, data, heads, parts, film):
    name = file_name(step["code"])
    head = heads.get(group_of(step), (dict([FIRST, LAST]).get(group_of(step), ""), "", ""))
    out = [f"# {step['title']}", "", nav(step, order), ""]
    where = f"{head[0]} · 자세한 글은 [{head[1][:-3].replace('_', ' ')}]({'../' + head[1]}#{head[2]})" if head[1] else head[0]
    out += [f"{order.index(step) + 1}번째 / 모두 {len(order)}단계 · {where}", ""]
    if step.get("intro"):
        return "\n".join(out + cards(step, name) + ["", "---", "", nav(step, order), ""])
    out += [f"![{step['title']}](images/{link(name)}.webp)", "", step["text"], ""]
    rows, ready = parts.rows(step, data), parts.ready(step)
    tools = [t for t in tools_of(step, data) if t not in [r[1] for r in rows]]
    if rows or ready or tools:
        out += ["## 손에 둘 것", ""]
        if rows:
            out += part_table(rows) + [""]
        if ready:
            out += [f"**앞에서 조립해 둔 것**: {', '.join(ready)}", ""]
        if tools:
            out += [f"**도구**: {', '.join(tools)}", ""]
    if step.get("plates"):
        out += plate_table(data["plates"])
    if step["care"]:
        out += ["## 꼭 지킬 것", ""] + [f"- {c}" for c in step["care"]] + [""]
    acts = lines_of(step)
    if acts:
        out += ["## 하나씩 하기", ""]
        said = ""
        for i, row in enumerate(acts):
            out.append(f"**{i + 1}. {kind_of(row)}** · {row['text']}")
            more = more_words(row, step, data)
            if more and more != said:                        # the same cable four times is told once
                out += ["", more]
            said = more
            if len(acts) > 1:
                out += ["", f"![{i + 1}번을 마친 모습](images/{link(name)}_{i + 1}.webp)"]
            out.append("")
    out += ["## 끝나고 볼 것", ""]
    checks = [f"- [ ] {n[1].removeprefix('✓ ')}" for n in step["note"]]
    if film.has(f"{name}_end"):
        checks += [""] * bool(checks) + [f"![단계를 마친 모습: {step['title']}](images/{link(name)}_end.webp)"]
    else:                                                    # the last action already shows it
        checks.append("- [ ] 손에 든 것이 바로 위 그림과 같다.")
    out += checks + ["", "---", "", nav(step, order), ""]
    return "\n".join(out)


def cards(step, name):
    """The parts introduction and the places to measure: a picture and the words of every card."""
    out = [step["text"], ""]
    if step.get("measure"):
        for i, c in enumerate(step["cards"]):
            out += [f"## {c['name']}", "", f"![{c['name']}](images/{link(name)}_{i + 1}.webp)", ""]
            out += [f"- {w}" for w in c["what"]] + [f"- 영향을 받는 판: {c['aff']}", f"- 다르면: {c['fix']}", ""]
        return out
    out += [f"| {PICTURE.format('&nbsp;' * 16)} | 부품 | {COUNT} | 쓰는 곳 |", "|---|---|---|---|"]
    for i, c in enumerate(step["cards"]):
        img = f'<img src="images/{link(name)}_{i + 1}.webp" width="180" alt="">'
        if c["photo"]:
            img += f'<br><img src="../assembly_visuals/web_viewer/{link(c["photo"][0])}" width="110" alt="">'
        name_of = "<br>".join(x for x in (f"**{c['name']}**", c.get("plate", ""), f"크기 {c['size']}" if c.get("size") else "") if x)
        out.append(f"| {img} | {cell(name_of)} | {cell(c['count'])} | {cell(c['use'])} |")
    return out


def plate_table(plates):
    out = ["## 출력할 판", "", "| 판 | 카드에 든 파일 | 색 | 시간 | 무게 | 올리는 부품 |", "|---|---|---|---|---|---|"]
    for p in plates:
        file = f"`{p['sd']}`" if p.get("sd") else p.get("later", "")
        out.append(f"| {p['name'].replace('_', ' ')} | {file} | {p['color']} | {p['time']} | {p['grams']} | {cell(p['what'])} |")
    return out + [""]


INTRO = """# 단계별 조립 안내

> **이 문서로 알 수 있는 것**: 수신기를 한 단계씩 따라 조립하는 법. 단계마다 한 쪽이고, 그림이 저절로 움직인다.
> **상태**: 설계값으로 그린 그림이다. 아직 실물로 끝까지 조립해 보지 않았다.

![완성된 수신기](images/{cover}.webp)

## 이렇게 보면 됩니다

1. 아래 차례에서 지금 할 단계를 누릅니다. 처음이면 [{first}]({first_file})부터 차례대로 합니다.
2. 쪽마다 맨 위에 그 단계 전체가 움직이는 그림으로 나옵니다. 끝까지 가면 처음부터 다시 나옵니다.
3. "손에 둘 것"의 부품과 도구를 먼저 꺼내 놓습니다.
4. "하나씩 하기"를 1번부터 따라 합니다. 번호마다 그 일을 마친 모습이 그림으로 있습니다.
5. "끝나고 볼 것"의 그림과 손에 든 것이 같으면 맨 아래의 "다음"을 누릅니다.

앞은 방 쪽, 뒤는 벽 쪽입니다. 왼쪽과 오른쪽은 방 쪽에서 수신기를 마주 본 것입니다. 글이 서로 다르면 [조립 순서](../{order_doc})가 맞습니다.
"""


def index(order, heads):
    first = next(s for s in order if s["code"] == "시작")
    out = [INTRO.format(cover="0", first=first["title"], first_file=link(file_name(first["code"]) + ".md"), order_doc=ORDER_DOC)]
    groups = []
    for step in order:
        letter = group_of(step) if step["code"] != "랜선" else "랜선"
        if not groups or groups[-1][0] != letter:
            groups.append((letter, []))
        groups[-1][1].append(step)
    names = dict([FIRST, LAST], 랜선="조립한 뒤에 개발할 때만")
    for letter, steps in groups:
        out += [f"## {heads[letter][0] if letter in heads else names[letter]}", "", "| | | | |", "|---|---|---|---|"]
        row = []
        for s in steps:
            name = link(file_name(s["code"]))
            row.append(f"[![](images/small/{name}.webp)]({name}.md)<br>[{cell(s['title'])}]({name}.md)")
        for i in range(0, len(row), 4):
            out.append("| " + " | ".join(row[i:i + 4] + [""] * (4 - len(row[i:i + 4]))) + " |")
        out.append("")
    out += ["---", "", "이 폴더는 [make_step_pages.py](../assembly_visuals/make_step_pages.py)가 만듭니다. 글을 고치려면 "
            "[어디를 고치나](../assembly_visuals/README.md#무엇을-고치려면-어디를-보나)를 봅니다. 여기 파일은 손으로 고치지 않습니다.", ""]
    return "\n".join(out)


def tidy(out, pages):
    """A step or an action that is gone leaves no page and no picture behind."""
    shown = {urllib.parse.unquote(m) for text in pages.values() for m in re.findall(r"images/([^\s)\"]+\.webp)", text)}
    for f in os.listdir(out):
        if f.endswith(".md") and f not in pages:
            os.remove(os.path.join(out, f))
    for folder in ("", "small/"):
        for f in os.listdir(os.path.join(out, "images", folder)):
            if f.endswith(".webp") and folder + f not in shown:
                os.remove(os.path.join(out, "images", folder + f))


def stale(film, step):
    """True when the pictures of a step are missing or older than its piece."""
    mark = film.path(f"small/{file_name(step['code'])}.webp")
    return not os.path.exists(mark) or os.path.getmtime(mark) < os.path.getmtime(film.piece(step["code"]))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--pieces", default=os.path.join(HERE, "out"), help="folder with <step>.mp4")
    p.add_argument("--data", default=os.path.join(HERE, "web_viewer", "assembly_data.js"))
    p.add_argument("--out", default=os.path.join(HW, "assembly_steps"))
    p.add_argument("--only", default="", help="steps whose pictures are made again (comma), else those older than their piece")
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    data, heads = load(a.data), headings()
    data["key_of"] = {it["n"]: it["k"] for it in data["items"]}
    order = ordered(data["steps"])
    film = Film(a.pieces, a.out)
    os.makedirs(film.path("small"), exist_ok=True)
    missing = [s["code"] for s in data["steps"] if not os.path.exists(film.piece(s["code"]))]
    if missing:
        sys.exit(f"no film piece for: {', '.join(missing)} (make them with make_assembly_video.py)")
    only = set(filter(None, a.only.split(",")))
    todo = [s for s in order if (s["code"] in only if only else stale(film, s))]
    with ThreadPoolExecutor(a.jobs) as pool:
        for s, _ in zip(todo, pool.map(lambda s: draw(s, film), todo)):
            print(s["code"], flush=True)
    cover = next(s for s in data["steps"] if s["code"] == "0")
    if not os.path.exists(film.path("0.webp")) or "0" in only:
        film.moving(cover["code"])
    parts = Parts(data)
    pages = {file_name(s["code"]) + ".md": page(s, order, data, heads, parts, film) for s in order}
    pages["README.md"] = index(order, heads)
    for name, text in pages.items():
        with open(os.path.join(a.out, name), "w", encoding="utf-8") as f:
            f.write(text)
    tidy(a.out, pages)
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(a.out) for f in fs)
    print(f"{len(order)} pages in {a.out}, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
