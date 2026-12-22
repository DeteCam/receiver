"""Bake the assembly steps of make_assembly_video.py into one data file for the web viewer in hardware/assembly_visuals/web_viewer/.  Design values.

Geometry: every item that make_assembly_video.build() draws, as triangles (positions as uint16 inside the item's box, uint16 or
uint32 indices; an item painted in several colours also gets one colour per point).  Wires keep their polyline and radius;
the viewer makes the tube, grows it and bends it, and puts on its two ends what make_assembly_video.FITTINGS says (plug
housing, stripped end).  A photo on a part's face (make_assembly_video.photo_face()) goes along as a picture and four corners.
Wires of a step: when each electric wire goes in (the viewer draws that one thicker and the others paler, as the video
does), the list of wires plugged so far, the bought parts that come in first in the step (photo and name).  A wire whose
one end rides on a lifted part (make_assembly_video.STRETCH) also gets the weights make_assembly_video.stretch_w() gives its points.
Motion: each step is sampled RATE times a second through make_assembly_video.apply(), with make_assembly_video.place() replaced by a
recorder.  For each item the viewer gets what place() was given (offset, turn about the screw or ring axis), whether it is
shown, its opacity, how far its wire has grown (State.grow, also part by part: grow_seg) and how far its plugged end is
lifted (stretch_of).  Samples that the viewer gets back by drawing straight lines between the kept ones are dropped.
The head's nod, lift and x offset and the offset of the whole receiver form one more track per step.
Labels: text, timing (t0 / t1), tag chips, the facing direction of port tags and the point, resolved to 3-D (a point
that rides on a lifted part becomes a track).  Notes: the check list of a step with the time each line appears.
Parts introduction (P1..P6): for every card the items make_assembly_video.intro_scene() shows (and at which opacity, screws
pulled out), the camera of make_assembly_video.intro_pose() at the start and end of the card, and the card's words and photo
paths from assembly_tables.intro_cards() (parts_intro_cards.py).
Measuring the bought parts (M1..M6, 12-16): the same for every card of make_assembly_video.measure_intro() (measure_cards.py),
with its dimension lines in 3-D (the two points measured between, the two ends of the line drawn, the words and the time
the line appears), the box the camera frames (make_assembly_video.card_box()) and the middle of the part (the words of a
line go on the side away from it), and the card's lines: what to measure, the plate drawn around the part, what to do.
Words: step titles and captions come from make_assembly_video.STEPS; printed parts, screws and cable lengths from the tables of
hardware/조립_순서.md, the print plates from hardware/cad/print/README.md; electronics and wires from web_viewer_notes.py (taken from hardware/배선표.md).
  python3 hardware/assembly_visuals/export_web_viewer_data.py  # -> hardware/assembly_visuals/web_viewer/assembly_data.js  (needs vtk and cadquery, like make_assembly_video.py)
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
import make_assembly_video as M  # noqa: E402  (puts hardware/cad on the path too)
import web_viewer_notes as I  # noqa: E402
from assembly_tables import SCREW_RE, VARIANT_RE, base_name, build_info, docs, intro_cards, sd_files  # noqa: E402

RATE = 24                                   # samples per second of step time
OUT = os.path.join(HERE, "web_viewer", "assembly_data.js")
# a sample is dropped when the straight line between its kept neighbours passes this close to it
# (item: grown part of the wire, offset x y z in mm, turn in degrees, lifted end in mm;  rig: nod, head lift, whole x y z,
# head x offset)
TOL_ITEM = (0.0015, 0.1, 0.1, 0.1, 0.5, 0.1)
TOL_RIG = (0.1, 0.1, 0.1, 0.1, 0.1, 0.1)
TOL_POINT = (0.1, 0.1, 0.1)
# ops that only change the state (no action of their own in the list of the step)
STATE_OPS = {"ring_set", "show", "hide", "hide_all", "hide_at", "drive_set", "opacity", "opacity_at", "lift", "away_head",
             "orbit", "review", "show_final", "print_bed", "show_at"}


def num(x, nd=2):
    """A number for the JSON: rounded, and without '.0' when whole."""
    x = round(float(x), nd)
    return int(x) if x == int(x) else x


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
    rgb = o.GetPointData().GetArray("rgb")                 # 12-21: make_assembly_video.paint(): one colour per point
    col = None if rgb is None else np.ascontiguousarray(vtk_to_numpy(rgb)[used, :3].astype(np.uint8))
    return pts[used], remap[tri], col


def geometry():
    blob = bytearray()
    items = []
    for n, it in M.SCENE.items():
        d = dict(n=n, c=[num(x, 3) for x in it.color], o=num(it.base_opacity, 3), g=it.group,
                 sp=num(it.actor.GetProperty().GetSpecular(), 2))
        if getattr(it, "axis", None) is not None:
            d["ax"] = [num(x, 4) for x in it.axis]
            d["hd"] = [num(x, 3) for x in it.head]
            d["len"] = num(it.length, 3)
        if it.wire is not None:
            d["w"] = [[num(x) for x in p] for p in it.curve]        # 12-21: the smooth curve the video draws
            if base_name(n) in I.BASE_WIRES:                # 12-16: one part of a base wire: what its two ends are
                m = VARIANT_RE.search(n)
                v = m.group(1) if m else ""
                ea, eb = I.PART_ENDS[v + "_motor" if n.startswith("bmot") and v + "_motor" in I.PART_ENDS else v]
                d["ea"] = ea
                if eb:
                    d["eb"] = eb
            d["r"] = num(it.wire_r, 3)
            if n.endswith("_loose"):                        # 12-21: its first end waits for a later step: the viewer says so
                d["ea"] = M.loose_text("end", n)
            if it.wcol is not None:                         # 12-21: an electric wire: what sits on its two ends (FITTINGS)
                d["en"] = [e or "" for e in it.ends]
            if n in M.STRETCH:
                part, at_end = M.STRETCH[n]
                w = it.sw if it.sw is not None else M.stretch_w(it.curve, at_end)   # 12-19 night: own weights (spring, cord)
                d["sw"] = [num(x, 4) for x in w]
                if it.sdir is not None:                     # ... and the way the moving end goes (else +z)
                    d["sd"] = [num(x, 4) for x in it.sdir]
        else:
            pts, tri, col = mesh_arrays(it.pd)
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
            d.update(nv=int(len(pts)), ni=int(idx.size), iw=4 if wide else 2, lo=[num(x, 4) for x in lo],
                     hi=[num(x, 4) for x in hi])
            if col is not None:
                d["co"] = len(blob)
                blob += col.tobytes()
        if it.face is not None:                             # 12-21: a seller photo on a flat face (in the file itself, so that
            pic, quad = it.face                             # the page also works when opened from the disk)
            with open(os.path.join(HERE, "web_viewer", pic), "rb") as f:
                src = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")
            d["face"] = dict(src=src, q=[[num(x) for x in q] for q in quad])
        items.append(d)
    return items, bytes(blob)


# ---------------------------------------------------------------- motion
def simplify(ts, rows, disc, tol):
    """Indices of the samples to keep.  The viewer draws straight lines between kept samples and holds the first `disc`
    fields (shown, opacity) of a kept sample until the next one, so a run of samples is dropped when they hold the same
    first fields and lie within `tol` of the line between the samples at its two ends."""
    a = np.asarray(rows, float)
    t = np.asarray(ts, float)
    tol = np.asarray(tol, float)
    n = len(a)
    if n <= 2:
        return list(range(n))

    def fits(i, j):
        inner = a[i + 1:j]
        if disc and not np.all(inner[:, :disc] == a[i, :disc]):
            return False
        u = (t[i + 1:j] - t[i]) / (t[j] - t[i])
        line = a[i, disc:] + u[:, None] * (a[j, disc:] - a[i, disc:])
        return bool(np.all(np.abs(inner[:, disc:] - line) <= tol))
    keep, i = [0], 0
    while i < n - 1:
        j = i + 1
        while j + 1 < n and fits(i, j + 1):
            j += 1
        keep.append(j)
        i = j
    return keep


def track(ts, rows, disc, tol):
    """{b: the values at the start, f: the fields that change, k: [[t, value of each changing field], ...]}."""
    keep = simplify(ts, rows, disc, tol)
    first = rows[keep[0]]
    f = [c for c in range(len(first)) if any(rows[j][c] != first[c] for j in keep)]
    return dict(b=[num(x, 4) for x in first], f=f, k=[[num(ts[j], 4)] + [num(rows[j][c], 4) for c in f] for j in keep])


def is_on(p):
    return isinstance(p, tuple) and len(p) == 3 and p[0] == "on"


def label_opts(lab):
    opt = lab[2] if len(lab) > 2 else {}
    return dict(base=opt == "base") if isinstance(opt, str) else dict(opt)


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
    cur = {n: (0, round(float(M.SCENE[n].base_opacity), 3), 1.0, 0.0, 0.0, 0.0, 0.0, 0.0) for n in names}
    rig_cur = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    out = []
    for step in M.STEPS:
        dur = float(step["dur"])
        times = [i / RATE for i in range(int(math.floor(dur * RATE + 1e-9)) + 1)]
        if times[-1] > dur - 1e-9:
            times = times[:-1]
        times.append(dur + 1.0)                            # the state after the step, shown from t = dur on
        movers = [j for j, lab in enumerate(step["labels"]) if is_on(lab[1])]
        samples, rigs, pts = {n: [] for n in names}, [], {j: [] for j in movers}
        for t in times:
            rec.clear()
            M.apply(st, t, step, None)
            for n in names:
                it = M.SCENE[n]
                vis = n in rec
                if vis:
                    last[n] = rec[n]
                off, spin = last[n]
                g = st.grow.get(n, 1.0) if it.wire is not None else 1.0
                samples[n].append((int(vis), round(float(it.actor.GetProperty().GetOpacity()), 3), round(float(g), 4),
                                   round(float(off[0]), 2), round(float(off[1]), 2), round(float(off[2]), 2), round(spin, 1),
                                   round(float(M.stretch_of(st, n)), 2)))
            rigs.append((round(float(st.nod), 3), round(float(st.head_dz), 2), round(float(st.whole[0]), 2),
                         round(float(st.whole[1]), 2), round(float(st.whole[2]), 2), round(float(st.head_dx), 2)))
            for j in movers:
                pts[j].append(tuple(round(float(x), 2) for x in M.lab_point(step["labels"][j][1], st)))
        st.nod = 0.0
        ts = [round(t, 4) for t in times[:-1]] + [dur]
        tracks = {}
        for i, n in enumerate(names):
            s = samples[n]
            if all(x == cur[n] for x in s):
                continue
            tracks[i] = track(ts, s, 2, TOL_ITEM)
            cur[n] = s[-1]
        rig = None
        if not all(x == rig_cur for x in rigs):
            rig = track(ts, rigs, 0, TOL_RIG)
            rig_cur = rigs[-1]
        out.append(dict(tracks=tracks, rig=rig, points={j: track(ts, p, 0, TOL_POINT) for j, p in pts.items()}))
    return out


# ---------------------------------------------------------------- labels and notes
def labels(step, points):
    """The labels of make_assembly_video.overlay(): shown while t0 <= t < t1 (t0 is 0.6 s when not given, as in overlay()); a tag
    is a small chip on its point; a port tag (n) only while its port faces the camera; base labels do not move with the
    head; side 'left' puts the label left of its point."""
    out = []
    for j, lab in enumerate(step["labels"]):
        opt = label_opts(lab)
        e = dict(t=lab[0], t0=num(opt.get("t0", 0.6), 3))
        if opt.get("t1") is not None:
            e["t1"] = num(opt["t1"], 3)
        if j in points:
            e["k"] = points[j]
        else:
            e["p"] = [num(x) for x in M.lab_point(lab[1])]
        if opt.get("base"):
            e["base"] = 1
        if opt.get("tag"):
            e["tag"] = 1
        if opt.get("n") is not None:
            e["n"] = [num(x, 3) for x in opt["n"]]
        if opt.get("side"):
            e["side"] = opt["side"]
        out.append(e)
    return out


def notes(step):
    """[[time it appears, text], ...]: strings one by one from 1.5 s, every 0.75 s (make_assembly_video.overlay()), or (time, text)."""
    note = step.get("note") or []
    if note and isinstance(note[0], tuple):
        return [[num(t, 3), s] for t, s in note]
    return [[num(1.5 + 0.75 * (j + 1), 3), s] for j, s in enumerate(note)]


# ---------------------------------------------------------------- what happens in each step, one action at a time
def lift_text(op, info, of):
    """lift_to: the parts that were held up (all of them: None) go from one height to another."""
    _, ns, h0, h1, t0, t1 = op
    what = I.LIFT_ALL if ns is None else I.LIFT_NAME.get(ns[0]) or info[of[ns[0]]]["name"]
    how = "들어 올리기" if h1 > h0 else ((I.LIFT_DOWN.get(ns[0], "내려 닫기") if ns else "내려 닫기") if h1 == 0 else "함께 내리기")
    return f"{what}: {num(h0 / 10.0, 1)} cm → {num(h1 / 10.0, 1)} cm 높이로 {how}"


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
            if fe > 1.0:                                   # 12-19 night: a ball plunger in to the bottom (BP3) ...
                how = "bottom"
            elif fs > 1.0 and fe == 1.0:                   # ... and one turn back
                how = "back"
            else:
                how = "out" if fe < fs else ("part" if fe < 1.0 else ("finish" if fs > 0 else "full"))
            acts.append(dict(k="screw", items=[op[1]], t0=op[2], t1=op[3], how=how))
        elif k == "carry":                                 # 12-19 night: a part held aside, then put in place (C12a)
            acts.append(dict(k="move", items=list(op[1]), t0=op[4], t1=op[5],
                             text=f"제자리에 대기: {names_text(list(op[1]), info, of)}"))
        elif k == "screw_carry":                           # ... a ball plunger turned into it while it is held
            acts.append(dict(k="screw", items=[op[1]], t0=op[3], t1=op[4], how="flush"))
        elif k == "fly_out":                               # ... a part taken away again (the power bank in F3, T1 in F8)
            acts.append(dict(k="move", items=[op[1]], t0=op[3], t1=op[4], text=f"{names_text([op[1]], info, of)} 빼내기"))
        elif k == "nod_path":                              # ... the head turned through some angles (G1a, G1b)
            degs = []
            for _, d_ in op[1]:
                if not degs or abs(d_ - degs[-1]) > 1e-9:
                    degs.append(d_)
            txt = " → ".join(("+" if d_ > 0 else "") + f"{d_:g}°" for d_ in degs)
            acts.append(dict(k="move", items=[], t0=op[1][0][0], t1=op[1][-1][0], text=f"머리를 {txt}로 돌리기"))
        elif k == "reshape":                               # ... the cord laid another way (F3: up to the tower top, G1b: tied)
            if op[2][0] not in I.RESHAPE_TEXT:
                raise SystemExit(f"no words for the cord shape {op[2][0]} ({step['code']}): add it to web_viewer_notes.RESHAPE_TEXT")
            acts.append(dict(k="wire", items=list(op[2]), t0=op[3], t1=op[3] + 0.4, text=I.RESHAPE_TEXT[op[2][0]]))
        elif k == "fly":
            acts.append(dict(k=kind_of_fly(op[1]), items=[op[1]], t0=op[3], t1=op[4]))
        elif k == "fly2":
            acts.append(dict(k="part", items=list(op[1]), t0=op[4], t1=op[6]))
        elif k == "show_fly":
            acts.append(dict(k="part", items=list(op[1]), t0=op[3], t1=op[4]))
        elif k == "grow":
            acts.append(dict(k="wire" if info[of[op[1]]]["kind"] == "선" else "part", items=[op[1]], t0=op[2], t1=op[3]))
        elif k == "grow_seg":                              # one part of a cable: from its point v0 to v1 (-1: its end)
            _, n, v0, v1, t0, t1 = op
            if (v0, v1) not in I.SEG_TEXT:
                raise SystemExit(f"no words for the cable part {v0} -> {v1} ({step['code']}): add it to web_viewer_notes.SEG_TEXT")
            acts.append(dict(k="wire", items=[n], t0=t0, t1=t1, seg=[v0, v1]))
        elif k == "ring_turn":
            acts.append(dict(k="turn", items=[op[1]], t0=op[4], t1=op[5]))
        elif k == "swap":
            acts.append(dict(k="plug", items=[op[2]], t0=op[3], t1=op[3] + 0.35, frm=op[1]))
        elif k == "head_down":
            acts.append(dict(k="move", items=[], t0=op[2], t1=op[3], text="머리를 받침 위로 내려놓기: 속 빈 축은 왼쪽 탑 축받이에, 허브는 오른쪽 탑 벽 앞에"))
        elif k == "slide_drive":
            acts.append(dict(k="move", items=["gearbox", "dshaft", "motor", "motor_caps"], t0=op[2], t1=op[3],
                             text="감속기 · 모터를 열린 쪽에서 밀어 넣으며 머리를 천천히 앞뒤로 돌려 D축 평면을 허브 구멍에 맞추기"))
        elif k == "unlift":
            acts.append(dict(k="move", items=[], t0=op[2], t1=op[3], text="받쳐 둔 물건을 치우고 뚜껑을 상자 위로 내리기"))
        elif k in ("lift_to", "lift_to_at"):
            if any(o[0] == "deck_turn" and list(o[1]) == list(op[1] or []) and (o[4], o[5]) == (op[4], op[5]) for o in step["ops"]):
                continue                                   # lifted and turned at once (F2): the turn says what happens
            acts.append(dict(k="move", items=[], t0=op[4], t1=op[5], text=lift_text(op, info, of)))
        elif k == "head_path":                             # 12-16: the head through (t, x, z) points, op[2] says what
            acts.append(dict(k="move", items=[], t0=op[1][0][0], t1=op[1][-1][0], text=op[2]))
        elif k == "drive_to":                              # 12-16: gearbox + motor in or out (E6 test fit)
            acts.append(dict(k="move", items=list(M.DRIVE), t0=op[3], t1=op[4], text=op[5]))
        elif k == "deck_turn":                             # 12-16: the deck stood up or laid down (F2, F3)
            acts.append(dict(k="move", items=list(op[1]), t0=op[4], t1=op[5], text=op[6]))
        elif k == "press_in":                              # 12-16: the 6 wires pressed into the tower groove (F4)
            acts.append(dict(k="wire", items=list(op[1]), t0=op[3], t1=op[4], text=op[5]))
        elif k == "whole_fly":
            acts.append(dict(k="move", items=[], t0=op[2], t1=op[3], text="수신기를 거치대 선반에 얹기(받침 바닥 구멍 2개가 선반 돌기에 끼워짐)"))
        elif k == "nod":
            acts.append(dict(k="move", items=[], t0=0.0, t1=float(step["dur"]), text="−40° · 0° · +40°로 끄덕이며 닿는 곳 · 당기는 선이 없는지 보기"))
        elif k not in STATE_OPS:
            raise SystemExit(f"op '{k}' in step {step['code']} is new to export_web_viewer_data.py: say what the viewer shows for it")
    acts.sort(key=lambda a: (a["t0"], a["t1"]))
    merged = []
    for a in acts:                                         # e.g. a fin and its film, a board and its pins, a cable bundle
        b = merged[-1] if merged else None
        if b and b["k"] == a["k"] and a["k"] in ("part", "move", "wire") and abs(b["t0"] - a["t0"]) < 1e-6 \
                and abs(b["t1"] - a["t1"]) < 1e-6 and b.get("seg") == a.get("seg") and (a["k"] != "wire" or a.get("seg")):
            b["items"] += [n for n in a["items"] if n not in b["items"]]
        else:
            merged.append(a)
    # the n-th screw or nut of the same symbol in this step
    count = {}

    def group(a):
        m = SCREW_RE.match(a["items"][0])
        return (a["k"], m.group(1) + m.group(2) + m.group(3)) if m else (a["k"], a["text"] if "text" in a else of[a["items"][0]])
    for a in merged:                                       # 12-19 night: count items, not actions (BP3 is turned in, then back)
        if a["k"] in ("screw", "nut") and a["items"][0] not in count.setdefault(group(a), []):
            count[group(a)].append(a["items"][0])
    for a in merged:
        a["t0"], a["t1"] = num(a["t0"], 3), num(a["t1"], 3)
        if a["k"] in ("screw", "nut"):
            n = a["items"][0]
            g = group(a)
            a["i"], a["of"] = count[g].index(n) + 1, len(count[g])
            m = SCREW_RE.match(n)
            where = I.SCREW_WHERE.get(m.group(1) + m.group(2)) if m else None
            if where:
                a["where"] = where
        if a.get("seg"):
            d = info[of[a["items"][0]]]
            who = d["label"] if len(a["items"]) == 1 else f"안테나 케이블 {len(a['items'])}가닥 묶음"
            a["text"] = f"{who} · {I.SEG_TEXT[tuple(a['seg'])].format(**d)}"
        a["text"] = a.get("text") or action_text(a, info, of)
        a.pop("frm", None)                                 # only action_text needs it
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
        how = {"part": "2~3바퀴만 넣어 둡니다", "finish": "마저 조입니다", "out": "풉니다", "full": "조입니다",
               "flush": "몸 끝이 면과 같아질 때까지 돌려 넣습니다", "bottom": "볼이 닿아 렌치가 무거워질 때까지 돌려 넣습니다",
               "back": "한 바퀴 되돌려 풉니다"}[a["how"]]
        return f"{d['name']} {a['i']}/{a['of']} · {d['spec']} · {how}"
    if k == "nut":
        return f"{d['name']} {a['i']}/{a['of']} 넣기 · {d['spec']}"
    if k == "wire":
        if "label" not in d:                                # 12-22: a wire drawn under a name of its own (X1 + while neither
            return d["name"]                                # end is plugged, C9): its name says what is done
        if n.endswith("_park"):
            if base_name(n) in I.TAPED_STEP:                # 12-22: its other end waits wrapped in tape (U2 +, C9)
                where = re.sub(r" \([^)]*\)", "", d["b"])
                return f"{d['label']} · {d['a']} 쪽만 꽂고 다른 끝은 테이프로 감싸 빼 두기 ({where}에는 {I.TAPED_STEP[base_name(n)]}에서)"
            return f"{d['label']} · {d['a']} 쪽만 꽂고 다른 끝은 위로 빼 두기"
        if n.endswith("_loose"):                            # 12-21: laid now, the plug on its first end in a later step
            return M.loose_text("act", n)
        m = VARIANT_RE.search(n)
        if m and m.group(1) in I.VARIANT_TEXT:              # one part of a base wire (F1-F7)
            key = m.group(1) + ("_motor" if n.startswith("bmot") and m.group(1) + "_motor" in I.VARIANT_TEXT else "")
            return I.VARIANT_TEXT[key].format(**d)
        return f"{d['label']} · {d['a']} → {d['b']}"
    if k == "plug":
        if n.endswith("_loose"):                            # 12-22: its second end is plugged now, the first one still waits (X1 +, C10)
            return f"{d['label']} · 플러그를 {d['b']}에 꽂기 ({d['a']} 쪽 끝은 테이프로 감싼 채 {I.LOOSE_STEP[base_name(n)]}까지 둠)"
        if a.get("frm", "").endswith("_loose"):             # ... and now the end that waited (X1 +, C15)
            return f"{d['label']} · 테이프로 감싸 둔 끝을 {d['a']}에 꽂기"
        if base_name(n) in I.TAPED_STEP:                    # ... or its second end (U2 +, C15)
            return f"{d['label']} · 테이프로 감싸 둔 끝을 {d['b']}에 꽂기"
        return f"{d['label']} · 빼 둔 끝을 {d['b']}에 꽂기"
    if k == "turn":
        if n.startswith("H17"):
            return "위 잠금 고리를 위에서 볼 때 시계 방향으로 끝까지 돌려 잠그기(핀 8개가 날개 꼬리 구멍에)"
        return "아래 잠금 고리를 위에서 볼 때 반시계 방향으로 돌려 잠그기"
    return names_text(a["items"], info, of)


def names_text(ns, info, of):
    """'벅 컨버터' or 'A + B' or 'A 묶음(B, C 2개)' for a set of items."""
    names, cnt = [], {}
    many = len(ns) > 3
    for x in ns:
        if x in I.SUB and len(ns) > 1:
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
            cnt.setdefault(key, set()).add(re.sub(r"^N1c_", "N1_", base_name(n) if key == base_name(n) else n))
    return {k: len(v) for k, v in cnt.items()}


# ---------------------------------------------------------------- the parts introduction (P1..P6) and measuring (M1..M6)
def pt(p):
    return [num(x) for x in p]


def intro(info, names):
    """code -> cards: what make_assembly_video.intro_scene() and intro_pose() show for every card, and the card's words."""
    idx = {n: i for i, n in enumerate(names)}
    out = {}
    secs = dict(intro_cards(M.SCENE, info))
    secs.update(M.measure_intro())
    for code, sec in secs.items():
        cards = []
        for c in sec["cards"]:
            M.intro_scene(c)
            show, ctx, ctx_op, pull = [], [], set(), {}
            for n in names:
                it = M.SCENE[n]
                if not it.actor.GetVisibility():
                    continue
                op = round(float(it.actor.GetProperty().GetOpacity()), 3)
                if n in c["items"]:
                    if op != round(float(it.base_opacity), 3):
                        raise SystemExit(f"card {c['key']}: {n} is not drawn at its own opacity")
                    show.append(idx[n])
                else:
                    ctx.append(idx[n])
                    ctx_op.add(op)
                tr = it.actor.GetUserTransform()
                pos = tr.GetPosition() if tr is not None else (0.0, 0.0, 0.0)
                if max(abs(x) for x in pos) > 1e-9:
                    pull[idx[n]] = [num(x) for x in pos]
            if len(ctx_op) > 1:
                raise SystemExit(f"card {c['key']}: the parts around it are drawn at more than one opacity")
            (p0, foc), (p1, foc1) = M.intro_pose(c, 0.0), M.intro_pose(c, 1.0)
            e = dict(key=c["key"], kind=c["kind"], name=c["name"], t0=num(c["t0"], 3), t1=num(c["t1"], 3), show=show, ctx=ctx,
                     pull=pull, cam=[[num(x) for x in p0], [num(x) for x in p1], [num(x) for x in foc]])
            if ctx:
                e["co"] = num(ctx_op.pop(), 3)
            if c.get("dims"):                            # a measuring card (M1..M6)
                lo, hi = M.card_box(c)
                plo, phi = M.card_box(dict(c, dims=[]))
                e.update(photo=[], what=list(c["what"]), aff=c["aff"], fix=c["fix"], fb=[pt(lo), pt(hi)], mid=pt((plo + phi) / 2.0),
                         dims=[dict(a=pt(d["a"]), b=pt(d["b"]), p=pt(d["p"]), q=pt(d["q"]), t=d["t"], t0=num(d["t0"], 3))
                               for d in c["dims"]])
            else:
                e.update(count=c["count"], use=c["use"], photo=list(c["photo"]))
                for k in ("plate", "size"):
                    if c.get(k):
                        e[k] = c[k]
            for p in e["photo"]:
                if not os.path.exists(os.path.join(HERE, "web_viewer", p)):
                    raise SystemExit(f"card {c['key']}: photo {p} is not in web_viewer/")
            cards.append(e)
        out[code] = cards
    return out


# ---------------------------------------------------------------- write
def main():
    M.REN = vtk.vtkRenderer()
    M.build()
    parts, screws, ports, plates = docs()
    info, of = build_info(M.SCENE, parts, screws, ports, plates)
    items, blob = geometry()
    for d in items:
        d["k"] = of[d["n"]]
    M.INTRO.update(intro_cards(M.SCENE, info))           # 12-21: as make_assembly_video.render() does, for the parts of each step
    M.INTRO.update(M.measure_intro())
    M.STEP_PARTS.update(M.step_parts())
    names = list(M.SCENE)
    motion = sample_steps()
    cards = intro(info, list(M.SCENE))                   # after the sampling: intro_scene() changes the actors
    steps, first = [], {}
    for idx, (step, mo) in enumerate(zip(M.STEPS, motion)):
        acts = actions(step, info, of)
        use = uses(acts, info, of)
        if step["code"] not in ("0", "A1") and not step.get("intro"):
            for key in use:
                first.setdefault(key, step["code"])
        pos, foc = step["view"]
        e = dict(code=step["code"], title=step["title"], text=step["text"], dur=num(step["dur"], 3),
                 view=[[num(x) for x in pos], [num(x) for x in foc]],
                 orbit=num(next((op[1] for op in step["ops"] if op[0] == "orbit"), 0.0)),
                 labels=labels(step, mo["points"]), note=notes(step), acts=acts, uses=use, tracks=mo["tracks"], rig=mo["rig"])
        if step.get("intro"):
            e["intro"] = 1
            e["cards"] = cards[step["code"]]
        if step.get("measure"):
            e["measure"] = 1
        wev = [[num(t0, 3), num(t1, 3), names.index(n)] for t0, t1, n in M.wire_events(step)]
        if wev:                                           # 12-21: when each electric wire goes in, the list of those plugged
            e["wev"] = wev
            rows = M.wire_list(step)
            if rows and not e["note"]:
                e["wl"] = [[num(t, 3), txt, [num(x, 3) for x in c]] for t, txt, c in rows]
        rv = next((op for op in step["ops"] if op[0] == "review"), None)
        if rv is not None:                                # ... the look around at the end of a wiring step
            e["rv"] = [num(rv[1], 3), num(rv[2], 3)]
        if M.STEP_PARTS.get(step["code"]):                # ... the bought parts that come in first in this step
            e["parts"] = [[nm, ph] for nm, ph, _ in M.STEP_PARTS[step["code"]][:3]]
            for _, ph in e["parts"]:
                if not os.path.exists(os.path.join(HERE, "web_viewer", ph)):
                    raise SystemExit(f"step {step['code']}: photo {ph} is not in web_viewer/")
        steps.append(e)
    for key, code in first.items():
        info[key]["first"] = code
    sd = sd_files()
    plate_list = []                                      # in print order, as in hardware/cad/print/README.md
    for p in plates:
        e = dict(p)
        if p["key"] in sd:
            e["order"], e["sd"] = sd[p["key"]][0], sd[p["key"]][1]
        else:
            e["later"] = dict(I.LATER).get(p["key"], "")
        plate_list.append(e)
    video = dict(w=M.W, h=M.H, win=[num(x, 4) for x in M.WIN_C], card=M.CARD_X0,
                 kinds={k: "#%02x%02x%02x" % tuple(v) for k, v in M.KIND_COL.items()})
    wires = dict(fit={k: [[u0, u1, hw, sides, [num(x, 3) for x in c]] for u0, u1, hw, sides, c in v] for k, v in M.FITTINGS.items()},
                 dim=[num(x, 3) for x in M.WIRE_DIM], dimf=M.WIRE_DIM_F, hold=M.WIRE_HOLD,
                 legend=[[txt, [[num(x, 3) for x in c] for c in cs]] for txt, cs in M.LEGEND])
    data = dict(made=datetime.date.today().isoformat(), rate=RATE, zp=num(M.ZP, 3), fov=30, video=video, wires=wires, items=items,
                info=info, steps=steps, plates=plate_list, bin=base64.b64encode(blob).decode("ascii"))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("// made by hardware/assembly_visuals/export_web_viewer_data.py from make_assembly_video.py and the hardware documents (design values). Do not edit by hand.\n")
        f.write("window.DETECAM_SCENE = ")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    nk = sum(len(tr["k"]) for s in steps for tr in s["tracks"].values())
    nc = sum(len(s.get("cards", [])) for s in steps)
    print(f"wrote {OUT}: {os.path.getsize(OUT) / 1e6:.2f} MB, {len(items)} items, geometry {len(blob) / 1e6:.2f} MB, "
          f"{len(steps)} steps, {nk} keyframes, {sum(len(s['acts']) for s in steps)} actions, {nc} cards "
          f"({sum(len(s['cards']) for s in steps if s.get('measure'))} of them measuring), "
          f"{sum(len(s['labels']) for s in steps)} labels")


if __name__ == "__main__":
    main()
