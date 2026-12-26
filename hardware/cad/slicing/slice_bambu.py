"""Makes the print plates with Bambu Studio (command line) and slices them. Printer: Bambu Lab X1 Carbon, 0.4 mm nozzle, PLA.

    BAMBU_STUDIO=<command that starts bambu-studio> python3 slice_bambu.py <STL folder> <output folder> [--only part of a plate name]
    (the command is for example <folder of the unpacked AppImage>/AppRun, or
    "flatpak run --command=bambu-studio com.bambulab.BambuStudio")

Bambu Studio runs twice for every plate, with the same STL files, the same places and the same settings.
  1) project file (.3mf): parts, places and settings; can be opened and changed in Bambu Studio     -> <output>/project/
  2) print file (.gcode.3mf): sliced, ready to send to the printer                                  -> <output>/gcode/
The preview pictures are the ones Bambu Studio draws (only with a display)                          -> <output>/preview/

A plate has one set of print settings (walls, infill). The places are written in PLATES, not left to the automatic arrangement.
After slicing, the G-code is read to check that every part is printed at its place, with the right settings and without support.
settings/ holds the system presets of Bambu Studio 02.09.02.65 (preset bundle 02.09.00.89) for X1C 0.4, 0.20mm Standard and Generic
PLA, written out without inheritance (flatten_bambu_presets.py). To slice with another version, write out its presets again.
"""
import csv
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
import trimesh
from shapely.geometry import MultiPoint, box as sbox

HERE = os.path.dirname(os.path.abspath(__file__))
BS = shlex.split(os.environ.get("BAMBU_STUDIO", "bambu-studio"))
SET = os.path.join(HERE, "settings")
MACHINE = os.path.join(SET, "machine_X1C_0.4.json")
PROC_BASE = os.path.join(SET, "process_0.20_Standard_X1C.json")
FIL = os.path.join(SET, "filament_Generic_PLA.json")
NAVY, WHITE = "#1B2A57", "#F2F2EE"       # colours of the preview only: any PLA colour gives the same part
BED = 256.0
Y_OFF = 2.0                    # on the X1 Carbon the Y of the G-code is 2 mm less than the place of the model (extruder_offset 0x2)
EDGE = 3.0                     # least distance to the edge of the bed
FRONT = 20.0                   # the front strip (y < 20) stays free: the test lines of the start are drawn there (x 18..240, y 0..14)
EXCL = (18.0, 28.0)            # forbidden front left corner (bed_exclude_area)
GAP = 4.0                      # least gap between parts

# sets of print settings: values laid over 0.20mm Standard @BBL X1C
VARIANTS = {
    "기본": dict(wall_loops="3", top_shell_layers="5", bottom_shell_layers="4", sparse_infill_density="20%",
               sparse_infill_pattern="gyroid", enable_support="0", curr_bed_type="Textured PEI Plate"),
    "튼튼": dict(wall_loops="4", top_shell_layers="5", bottom_shell_layers="4", sparse_infill_density="40%",
               sparse_infill_pattern="gyroid", enable_support="0", curr_bed_type="Textured PEI Plate"),
    "튼튼_브림": dict(wall_loops="4", top_shell_layers="5", bottom_shell_layers="4", sparse_infill_density="40%",
                  sparse_infill_pattern="gyroid", enable_support="0", curr_bed_type="Textured PEI Plate",
                  brim_type="outer_only", brim_width="5"),
    # fins: they lie with the film face on top, and only this top face is ironed. The face on the bed takes the texture of the
    # plate, so it is not used for the film. The ironing values (flow 10 %, spacing 0.15 mm, 30 mm/s) are the defaults of
    # Bambu Studio
    "다림질": dict(wall_loops="3", top_shell_layers="5", bottom_shell_layers="4", sparse_infill_density="20%",
                sparse_infill_pattern="gyroid", enable_support="0", curr_bed_type="Textured PEI Plate", ironing_type="top"),
    "꽉참": dict(wall_loops="4", top_shell_layers="5", bottom_shell_layers="4", sparse_infill_density="100%",
               sparse_infill_pattern="zig-zag", enable_support="0", curr_bed_type="Textured PEI Plate"),
    "거치대": dict(wall_loops="4", top_shell_layers="5", bottom_shell_layers="4", sparse_infill_density="30%",
                sparse_infill_pattern="gyroid", enable_support="0", curr_bed_type="Textured PEI Plate"),
    # head cover: a 1.2 mm wall with 120 fine ribs (0.93..1.48 mm thick). The usual wall generator (classic) would make hundreds of
    # thousands of gap-fill lines, so Arachne, which varies the line width, makes the walls.
    # outer_wall_line_width 0.65: with the default 0.42 mm Arachne puts a third line inside every rib, which gives 120 short islands
    # per layer and 69,022 retractions on the plate. With 0.65 mm the ribbed wall is two unbroken lines (0.52..0.78 mm) and there are
    # about 3,500 retractions.
    # min_bead_width 100%: with the wide outer line and the default 85% two 0.27 mm lines run side by side in the middle of the cone
    # wall above the ribs (50 m in all). With 100% it is one 0.50 mm line.
    # min_feature_size 85%: pieces of wall thinner than 0.34 mm are left out instead of widened. With the wide outer line and the
    # default 25% four 1.3 mm pieces beside the corner holes (z 143.4) are printed as lines that touch nothing. With 85% they are
    # left out, and one layer higher short bridges between the two wall ends close the gap, as with the default line width.
    "덮개": dict(wall_loops="3", top_shell_layers="5", bottom_shell_layers="4", sparse_infill_density="20%",
               sparse_infill_pattern="gyroid", enable_support="0", curr_bed_type="Textured PEI Plate", wall_generator="arachne",
               outer_wall_line_width="0.65", min_bead_width="100%", min_feature_size="85%"),
}

# settings for one part only (they go into the object settings of the project file; the other parts keep the settings of the plate)
# B2: the ceiling of the gearbox bay (print height 107 mm) is a 40.5 x 46.5 mm bridge, open on one side (toward the tower cover
# B3). The slicer's own direction runs along the 46.5 mm, so that one end of every line hangs on the open edge of the same layer
# (itself a 40 mm bridge). At 90 deg the lines run along the 40.5 mm and both ends lie on the side walls. The other bridges of B2
# (front wall band at 51 mm, over the seat recess of the gearbox) have this direction anyway, and those over the cover-screw holes
# get shorter because they cross the hole.
# 90 deg for the whole plate would lengthen the small bridges of B5 and H4 to 6..7 mm, so only B2 has it.
B2_BRIDGE = {"bridge_angle": "90"}
# B6: its walls stand across the layers and carry what a hand puts on them, so they are printed solid (8 lines in 3.25 mm).
B6_SOLID = {"wall_loops": "4", "sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag"}
# H24: a 2 mm plate, 31 mm high, stands on its edge, so it gets a brim. Solid, because its hook and spring are small.
H24_BRIM = {"brim_type": "outer_only", "brim_width": "5", "sparse_infill_density": "100%",
            "sparse_infill_pattern": "zig-zag"}

# plate name: (description, set of settings, preview colour, [(STL name, centre x, centre y, turn in deg[, part settings])])
PLATES = {
    "01판_받침통": ("B1 받침 통, B4 배터리 문", "기본", NAVY,
               [("B1_plinth_tray", 128.0, 172.0, 90), ("B4_battery_door", 128.0, 55.0, 0)]),
    "02판_덮개판과탑": ("B2 덮개판 + 두 탑(감속기 · 축 힘을 받아 벽 4겹 · 채움 40%), B5 축받이 뚜껑, H4 오른쪽 허브, H5 왼쪽 속 빈 축, H6 축 고리, "
                  "H23 줄 감는 고리, T1 틈 게이지(조립 도구)",
                  "튼튼", NAVY,
                  [("B2_deck_towers", 128.0, 172.0, 90, B2_BRIDGE), ("B5_tower_cap", 27.0, 56.0, 0), ("H4_hub_right", 76.5, 56.0, 0),
                   ("H5_trunnion_left", 124.5, 56.0, 0), ("H23_drum", 170.5, 56.0, 0), ("H6_trunnion_clip", 209.0, 56.0, 0),
                   ("T1_gap_gauge", 239.0, 56.0, 0)]),
    "03판_상자통": ("H1 상자 통, H3 SP16T 선반, H20 TMC2209 누름쇠, H24 창 덮개(세워서, 브림 5 mm)", "기본", WHITE,
               [("H1_box_tray", 85.0, 140.0, 0), ("H3_sp16t_bridge", 200.0, 140.0, 0),
                ("H20_tmc_finger", 200.0, 45.0, 0), ("H24_window_cover", 85.0, 40.0, 90, H24_BRIM)]),
    "04판_상자뚜껑": ("H2 상자 뚜껑, H15 가운데 띠, H12 레일 받침", "기본", WHITE,
                [("H2_box_lid", 85.0, 140.0, 0), ("H15_centre_strip", 200.0, 175.0, 90), ("H12_rail_buttress", 200.0, 100.0, 0)]),
    "05판_고리판": ("H9 위 고리 판, H16 아래 고리 판(지름 140 mm 둘을 대각선으로)", "기본", WHITE,
               [("H9_plate_upper", 73.0, 90.0, 0), ("H16_plate_lower", 183.0, 183.0, 0)]),
    "06판_날개": ("H10a 위 날개 8장, H10b 아래 날개 8장, H10c 가운데 날개. 필름 면이 위로 오게 눕히고 윗면을 다림질한다(필름은 이 윗면에 붙인다)",
              "다림질", WHITE, [("H10a_fins_upper_x8", 75.0, 140.0, 0), ("H10b_fins_lower_x8", 180.0, 140.0, 0),
                            ("H10c_fin_centre", 128.0, 50.0, 0)]),
    "07판_기둥": ("H7 가운데 기둥(키 96 mm, 브림 5 mm), H11 기둥 덧대", "튼튼_브림", WHITE,
              [("H7_column", 70.0, 140.0, 0), ("H11_column_sleeve", 140.0, 140.0, 0)]),
    "08판_다리_레일": ("H13a 아래 다리 3개, H13b 위 다리 3개, H8 레일 2개, H25 기둥 고정 클립(모두 채움 100%)", "꽉참", WHITE,
                 [("H8_rails_x2", 75.0, 140.0, 0), ("H13a_posts_lower_x3", 128.0, 110.0, 0), ("H13b_posts_upper_x3", 148.0, 160.0, 0),
                  ("H25_column_clip", 175.0, 110.0, 0)]),
    "09판_벽거치대": ("W1 벽 거치대(벽에 걸 때만, 세워서 244 mm)", "거치대", NAVY, [("W1_wall_bracket", 128.0, 140.0, 0)]),
    "10판_잠금고리": ("H17 위 잠금 고리, H18 아래 잠금 고리(날개 꼬리를 거는 돌기 16개, 벽 4겹 · 채움 40%)", "튼튼", WHITE,
                 [("H17_lock_ring_upper", 73.0, 90.0, 0), ("H18_lock_ring_lower", 183.0, 183.0, 0)]),
    "11판_배터리틀_탑덮개": ("B6 보조배터리 틀(이 부품만 벽 4겹 · 채움 100%), B3 탑 덮개, B8 선 홈 덮개", "기본", NAVY,
                     [("B6_bank_sleeve", 130.0, 195.0, 90, B6_SOLID), ("B3_tower_cover", 95.0, 90.0, 90),
                      ("B8_groove_cover", 212.0, 90.0, 0)]),
    "12판_머리덮개": ("H21 머리 덮개(지붕을 판에 대고 뒤집어서, 키 150 mm, 얇은 벽은 Arachne), H22 처마 밑 판 2장", "덮개", WHITE,
                 [("H21_head_cover", 90.0, 140.0, 0), ("H22_cover_soffits_x2", 215.0, 140.0, 0)]),
}
ORDER = list(PLATES)
GAP_EXCEPT = {}


def run(args, cwd, log):
    with open(log, "w") as f:
        r = subprocess.run(BS + ["--debug", "2"] + args, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, timeout=3600)
    return r.returncode


def profiles(variant, tmp):
    """Writes the print settings of a set to a file in the temporary folder."""
    j = json.load(open(PROC_BASE, encoding="utf-8"))
    j.update(VARIANTS[variant])
    j["name"] = "0.20mm Standard @BBL X1C"
    p = os.path.join(tmp, "process.json")
    json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return p


def place(stl_dir, items, tmp):
    """Turns and moves the STL files into the temporary folder: (files, outlines from above, heights, extents of the first layer)."""
    files, shapes, heights, firsts = [], [], [], []
    for i, it in enumerate(items):
        name, cx, cy, rot = it[:4]
        m = trimesh.load(os.path.join(stl_dir, name + ".stl"), force="mesh")
        if rot:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(rot), [0, 0, 1]))
        b = m.bounds
        m.apply_translation([cx - (b[0][0] + b[1][0]) / 2, cy - (b[0][1] + b[1][1]) / 2, -b[0][2]])
        d = os.path.join(tmp, "%02d" % i)
        os.makedirs(d)
        f = os.path.join(d, name + ".stl")
        m.export(f)
        files.append(f)
        shapes.append(MultiPoint(m.vertices[:, :2]).convex_hull)
        heights.append(float(m.bounds[1][2]))
        sec = m.section(plane_origin=[0, 0, 0.2], plane_normal=[0, 0, 1])           # first layer (rounded bottoms grow in it)
        low = np.vstack([m.vertices[m.vertices[:, 2] < 0.01][:, :2]] + ([sec.vertices[:, :2]] if sec is not None else []))
        firsts.append([float(low[:, 0].min()), float(low[:, 1].min()), float(low[:, 0].max()), float(low[:, 1].max())])
    return files, shapes, heights, firsts


def layout_problems(items, shapes):
    """Are the places on the bed, clear of the forbidden areas and apart from each other?"""
    probs, gap_min, edge_min = [], 1e9, 1e9
    for it, s in zip(items, shapes):
        name = it[0]
        x0, y0, x1, y1 = s.bounds
        edge = min(x0, BED - x1, BED - y1)
        edge_min = min(edge_min, edge, y0)
        if edge < EDGE - 1e-6:
            probs.append("%s 가 판 가장자리에서 %.1f mm" % (name, edge))
        if y0 < FRONT - 1e-6:
            probs.append("%s 가 앞쪽 띠에 걸침 (y %.1f)" % (name, y0))
        if s.distance(sbox(0, 0, EXCL[0], EXCL[1])) < 3.0:
            probs.append("%s 가 앞 왼쪽 금지 구역에서 %.1f mm" % (name, s.distance(sbox(0, 0, EXCL[0], EXCL[1]))))
    for i in range(len(shapes)):
        for j in range(i + 1, len(shapes)):
            g = shapes[i].distance(shapes[j])
            gap_min = min(gap_min, g)
            if g < GAP:
                probs.append("%s 와 %s 사이 %.1f mm" % (items[i][0], items[j][0], g))
    return probs, (None if gap_min > 1e8 else round(gap_min, 1)), round(edge_min, 1)


def gcode_facts(text):
    head = text[:6000]

    def g(pat, cast=float):
        m = re.search(pat, head)
        return cast(m.group(1)) if m else None
    d = dict(layers=g(r"total layer number: (\d+)", int), max_z=g(r"max_z_height: ([\d.]+)"),
             weight_g=g(r"total filament weight \[g\] : ([\d.]+)"), length_mm=g(r"total filament length \[mm\] : ([\d.]+)"))
    m = re.search(r"model printing time: (.+?); total estimated time: (.+)", head)
    d["model_time"], d["total_time"] = (m.group(1).strip(), m.group(2).strip()) if m else (None, None)
    feats = {}
    for f in re.findall(r"^; FEATURE: (.+)$", text, re.M):
        feats[f.strip()] = feats.get(f.strip(), 0) + 1
    d["features"] = feats
    d["support_lines"] = sum(v for k, v in feats.items() if "upport" in k)
    body = text[text.index("; MACHINE_START_GCODE_END"):] if "; MACHINE_START_GCODE_END" in text else text
    ext = [1e9, 1e9, -1e9, -1e9, 0.0]
    x = y = None
    z = 0.0
    num = re.compile(r" ([XYZE])(-?\d*\.?\d+)")
    feature = ""
    for line in body.split("\n"):
        if line.startswith("; FEATURE:"):
            feature = line[10:].strip()
            continue
        if not line.startswith(("G1 ", "G0 ", "G2 ", "G3 ")):
            continue
        v = dict(num.findall(line.split(";", 1)[0]))
        nx = float(v["X"]) if "X" in v else x
        ny = float(v["Y"]) if "Y" in v else y
        if "Z" in v:
            z = float(v["Z"])
        if "E" in v and float(v["E"]) > 0 and ("X" in v or "Y" in v) and x is not None and y is not None and feature != "Brim":
            for px, py in ((x, y), (nx, ny)):
                ext[0] = min(ext[0], px)
                ext[1] = min(ext[1], py + Y_OFF)
                ext[2] = max(ext[2], px)
                ext[3] = max(ext[3], py + Y_OFF)
            ext[4] = max(ext[4], z)
        x, y = nx, ny
    d["extent"] = [round(v, 2) for v in ext]

    def t(key):
        m = re.search(r"^; %s = (.+)$" % re.escape(key), text, re.M)
        return m.group(1).strip() if m else None
    d["settings"] = {k: t(k) for k in ("layer_height", "wall_loops", "wall_generator", "sparse_infill_density", "sparse_infill_pattern",
                                       "top_shell_layers", "bottom_shell_layers", "enable_support", "curr_bed_type",
                                       "nozzle_temperature", "printer_model", "filament_type", "brim_type", "brim_width",
                                       "outer_wall_line_width", "min_bead_width", "min_feature_size", "bridge_angle", "ironing_type")}
    return d


def object_settings(proj, items):
    """Writes the part settings (fifth value in PLATES) into the object settings of the project file (Metadata/model_settings.config).
    Returns {STL name: settings that are really in the project file}."""
    want = {it[0] + ".stl": it[4] for it in items if len(it) > 4 and it[4]}
    if not want:
        return {}
    name = "Metadata/model_settings.config"
    zin = zipfile.ZipFile(proj)
    cfg = zin.read(name).decode()
    out = []
    for block in re.split(r"(?=<object id=)", cfg):
        m = re.match(r'<object id="\d+">\s*<metadata key="name" value="([^"]+)"/>', block)
        if m and m.group(1) in want:
            add = "".join('\n    <metadata key="%s" value="%s"/>' % kv for kv in want[m.group(1)].items())
            block = block.replace(m.group(0), m.group(0) + add, 1)
        out.append(block)
    cfg = "".join(out)
    tmpf = proj + ".tmp"
    with zipfile.ZipFile(tmpf, "w") as zout:
        for it in zin.infolist():
            data = cfg.encode() if it.filename == name else zin.read(it.filename)
            zout.writestr(it, data, compress_type=it.compress_type)
    zin.close()
    os.replace(tmpf, proj)
    return read_object_settings(proj, want)


def read_object_settings(proj, want):
    cfg = zipfile.ZipFile(proj).read("Metadata/model_settings.config").decode()
    got = {}
    for block in re.split(r"(?=<object id=)", cfg):
        m = re.match(r'<object id="\d+">\s*<metadata key="name" value="([^"]+)"/>', block)
        if m and m.group(1) in want:
            head = block.split("<part ", 1)[0]
            got[m.group(1)] = {k: v for k, v in re.findall(r'<metadata key="([^"]+)" value="([^"]*)"/>', head) if k in want[m.group(1)]}
    return got


def fix_model_id(gc, model="BL-P001"):
    """Fills an empty printer_model_id with the X1 Carbon (BL-P001); the G-code itself stays as it is."""
    zin = zipfile.ZipFile(gc)
    name = "Metadata/slice_info.config"
    info = zin.read(name).decode()
    if 'key="printer_model_id" value=""' not in info:
        zin.close()
        return False
    tmpf = gc + ".tmp"
    with zipfile.ZipFile(tmpf, "w") as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename == name:
                data = info.replace('key="printer_model_id" value=""', 'key="printer_model_id" value="%s"' % model).encode()
            zout.writestr(it, data, compress_type=it.compress_type)
    zin.close()
    os.replace(tmpf, gc)
    return True


def slice_plate(name, variant, colour, items, stl_dir, out):
    tmp = tempfile.mkdtemp(prefix="bs_", dir=os.path.join(out, "_tmp"))
    files, shapes, heights, firsts = place(stl_dir, items, tmp)
    probs, gap_min, edge_min = layout_problems(items, shapes)
    proc = profiles(variant, tmp)
    proj = os.path.join(tmp, "p.3mf")
    gc = os.path.join(tmp, "g.gcode.3mf")
    common = ["--load-settings", "%s;%s" % (MACHINE, proc), "--load-filaments", FIL, "--filament-colour", colour]
    rc1 = run(common + ["--orient", "0", "--arrange", "0", "--export-3mf", proj] + files, tmp, os.path.join(tmp, "1.log"))
    if rc1 != 0 or not os.path.exists(proj):
        return dict(name=name, ok=False, error="프로젝트 만들기 실패 (%d) %s" % (rc1, probs), log=open(os.path.join(tmp, "1.log")).read()[-1200:])
    obj_set = object_settings(proj, items)
    for it in items:
        if len(it) > 4 and it[4] and obj_set.get(it[0] + ".stl") != it[4]:
            probs.append("%s 부품 설정이 프로젝트 파일에 들어가지 않음 (%s)" % (it[0], obj_set.get(it[0] + ".stl")))
    rc2 = run(common + ["--slice", "0", "--min-save", "--export-3mf", gc, proj], tmp, os.path.join(tmp, "2.log"))
    if rc2 != 0 or not os.path.exists(gc):
        return dict(name=name, ok=False, error="슬라이스 실패 (%d) %s" % (rc2, probs), log=open(os.path.join(tmp, "2.log")).read()[-1200:])
    res = json.load(open(os.path.join(tmp, "result.json")))
    fix_model_id(gc)
    z = zipfile.ZipFile(gc)
    info = z.read("Metadata/slice_info.config").decode()
    sps = res.get("sliced_plates", [])
    if len(sps) != 1:
        probs.append("판이 %d개로 나뉨" % len(sps))
    sp = sps[0]
    i = sp["id"]
    f = gcode_facts(z.read("Metadata/plate_%d.gcode" % i).decode("utf-8", "replace"))
    listed = re.findall(r'<object identify_id="(\d+)" name="([^"]*)"', info)
    warns = re.findall(r'<warning msg="([^"]*)" level="(\d+)" error_code ?="([^"]*)"', info)
    model_id = (re.search(r'key="printer_model_id" value="([^"]*)"', info) or [None, ""])[1]
    support_used = re.findall(r'key="support_used" value="([^"]*)"', info)
    pj = json.loads(z.read("Metadata/plate_%d.json" % i).decode())
    todo = list(range(len(items)))
    placed = []
    for o in pj.get("bbox_objects", []):
        nm = o["name"].replace(".stl", "")
        x0, y0, x1, y1 = o["bbox"]
        cand = [k for k in todo if items[k][0] == nm]
        if not cand:
            probs.append("모르는 개체 %s" % nm)
            continue
        k = min(cand, key=lambda k: abs(items[k][1] - (x0 + x1) / 2) + abs(items[k][2] - (y0 + y1) / 2))
        todo.remove(k)
        dev = max(abs(a - b) for a, b in zip((x0, y0, x1, y1), firsts[k]))
        own = {**VARIANTS[variant], **(items[k][4] if len(items[k]) > 4 else {})}
        brim = float(own.get("brim_width", "0")) if own.get("brim_type") == "outer_only" else 0.0
        if dev > 0.8 + brim:
            probs.append("%s 자리가 %.1f mm 어긋남" % (nm, dev))
        placed.append(dict(name=nm, bbox=[round(v, 2) for v in (x0, y0, x1, y1)], dev=round(dev, 2)))
    if todo:
        probs.append("찍히지 않은 개체: %s" % [items[k][0] for k in todo])
    if len(listed) != len(items):
        probs.append("개체 목록 %d개 (올린 것 %d개)" % (len(listed), len(items)))
    ux0 = min(s_.bounds[0] for s_ in shapes)
    uy0 = min(s_.bounds[1] for s_ in shapes)
    ux1 = max(s_.bounds[2] for s_ in shapes)
    uy1 = max(s_.bounds[3] for s_ in shapes)
    ex0, ey0, ex1, ey1, ez = f["extent"]
    over = max(ux0 - ex0, uy0 - ey0, ex1 - ux1, ey1 - uy1)
    under = max(ex0 - ux0, ey0 - uy0, ux1 - ex1, uy1 - ey1)
    if over > 0.3 or under > 1.2:
        probs.append("G-code 범위 x %.1f~%.1f y %.1f~%.1f 가 부품 범위 x %.1f~%.1f y %.1f~%.1f 와 다름" % (ex0, ex1, ey0, ey1, ux0, ux1, uy0, uy1))
    if abs(ez - max(heights)) > 0.25:
        probs.append("G-code 높이 %.2f (모델 %.2f)" % (ez, max(heights)))
    if min(ex0, ey0, BED - ex1, BED - ey1) < 1.0:
        probs.append("판 밖으로 나감")
    if f["support_lines"] or any(s != "false" for s in support_used):
        probs.append("서포트가 생김")
    if sp.get("warning_message"):
        probs.append("경고: " + sp["warning_message"])
    for msg, level, code in warns:
        if msg != "bed_temperature_too_high_than_filament":    # always shown for PLA in a closed printer (leave the front door open)
            probs.append("경고: %s" % msg)
    if model_id != "BL-P001":
        probs.append("프린터 종류 표시가 비어 있음")
    st = f["settings"]
    want = dict(layer_height="0.2", printer_model="Bambu Lab X1 Carbon", filament_type="PLA")
    for k in ("wall_loops", "sparse_infill_density", "enable_support", "curr_bed_type", "top_shell_layers", "bottom_shell_layers"):
        want[k] = VARIANTS[variant][k]
    want["wall_generator"] = VARIANTS[variant].get("wall_generator", "classic")
    want["ironing_type"] = VARIANTS[variant].get("ironing_type", "no ironing")     # only the plate of the fins (06) is ironed
    for k in ("outer_wall_line_width", "min_bead_width", "min_feature_size"):      # only the plate of the head cover has these
        if k in VARIANTS[variant]:
            want[k] = VARIANTS[variant][k]
    for k, v in want.items():
        if st.get(k) != v:
            probs.append("설정 %s = %s (바란 값 %s)" % (k, st.get(k), v))
    row = dict(name=name, ok=bool(res.get("return_code") == 0), variant=variant, items=[list(it) for it in items],
               sec=round(sp["total_predication"]), model_sec=round(sp["main_predication"]),
               g=round(sum(x["total_used_g"] for x in sp["filaments"]), 2), m=round((f["length_mm"] or 0) / 1000.0, 2),
               layers=f["layers"], max_z=f["max_z"], features=f["features"], settings=st, placed=placed, extent=f["extent"],
               gap_min=gap_min, edge_min=edge_min, notices=[w[0] for w in warns], printer_model_id=model_id, object_settings=obj_set,
               problems=probs)
    shutil.copy(proj, os.path.join(out, "project", name + ".3mf"))
    shutil.copy(gc, os.path.join(out, "gcode", name + ".gcode.3mf"))
    for key, suffix in (("Metadata/plate_%d.png" % i, ""), ("Metadata/top_%d.png" % i, "_위에서")):
        try:
            data = z.read(key)
        except KeyError:
            data = b""
        if data:                                       # without a display (OpenGL) the picture is empty: not written
            open(os.path.join(out, "preview", name + suffix + ".png"), "wb").write(data)
    shutil.rmtree(tmp, ignore_errors=True)
    return row


def hm(s):
    """Seconds to the nearest minute (same rule as print/README.md and 00_READ_ME.txt on the SD card)."""
    m = int((s + 30) // 60)
    return "%d시간 %02d분" % (m // 60, m % 60) if m >= 60 else "%d분" % m


if __name__ == "__main__":
    stl_dir, out = sys.argv[1], sys.argv[2]
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for d in ("project", "gcode", "preview", "_tmp"):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    path = os.path.join(out, "summary.json")
    summary = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else dict(plates={})
    bad = 0
    for name in ORDER:
        desc, variant, colour, items = PLATES[name]
        if only and only not in name:
            continue
        row = slice_plate(name, variant, colour, items, stl_dir, out)
        row["desc"] = desc
        if not row["ok"]:
            summary.setdefault("failed", {})[name] = row.get("error", "")
            json.dump(summary, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            bad += 1
            print("%-18s 실패: %s\n%s" % (name, row["error"], row.get("log", "")), flush=True)
            continue
        summary["plates"][name] = row
        summary.get("failed", {}).pop(name, None)
        bad += bool(row["problems"])
        print("%-18s %s  %6.1f g  개체 %2d  층 %3d  부품 사이 %s  가장자리 %s  %s" % (
            name, hm(row["sec"]), row["g"], len(row["placed"]), row["layers"], row["gap_min"], row["edge_min"],
            ("<== " + "; ".join(row["problems"])) if row["problems"] else "문제 없음"), flush=True)
        json.dump(summary, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for name, row in list(summary["plates"].items()):
        if name not in PLATES:
            summary["plates"].pop(name)
        else:
            row["desc"] = PLATES[name][0]
    json.dump(summary, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(out, "판별_시간과_무게.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["판", "올리는 것", "설정", "출력 시간", "시간(초)", "필라멘트 g", "필라멘트 m", "층 수", "서포트", "확인할 것"])
        for name in ORDER:
            row = summary["plates"].get(name)
            if row and row.get("ok"):
                w.writerow([name, row["desc"], row["variant"], hm(row["sec"]), row["sec"], row["g"], row["m"], row["layers"], "없음",
                            "; ".join(row["problems"])])
    shutil.rmtree(os.path.join(out, "_tmp"), ignore_errors=True)
    print("확인할 것이 있는 판: %d" % bad)
