"""Step-by-step assembly video of the DeteCam receiver (no glue, 15 V, AR markers, head cover).  Design values, not measured.
Printed parts come from hardware/cad/printed_parts.py (CadQuery); electronics, screws and wires are simple shapes drawn here.
VTK renders off screen, PIL writes the Korean captions, ffmpeg encodes one file per step and joins them.
  xvfb-run -a -s "-screen 0 1280x720x24" python3 hardware/assembly_visuals/make_assembly_video.py test   # last frame of every step -> out/test_*.png
  xvfb-run -a -s "-screen 0 1280x720x24" python3 hardware/assembly_visuals/make_assembly_video.py all    # out/assembly.mp4 (1280 x 720, 30 fps)
  xvfb-run -a -s "-screen 0 1280x720x24" python3 hardware/assembly_visuals/make_assembly_video.py C3,C4  # only these steps
"""
import math
import os
import re
import subprocess
import sys

import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cad"))
import printed_parts as P  # noqa: E402
import web_viewer_notes as NOTES  # noqa: E402  (names of the wires and their two ends: one table for the video and the viewer)

OUT = os.path.join(HERE, "out")
W, H, FPS = 1280, 720, 30
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

# ---------------------------------------------------------------- colours
WHITE_PLA = (0.94, 0.94, 0.92)
BASE_PLA = (0.13, 0.19, 0.36)              # 12-02 exterior: navy base and towers (suggested colour)
WALL_PLA = (0.62, 0.65, 0.69)
PCB = (0.10, 0.45, 0.27)
PCB_BLUE = (0.10, 0.25, 0.55)
PCB_RED = (0.75, 0.16, 0.14)
PCB_PURPLE = (0.42, 0.16, 0.55)
PCB_LIGHT = (0.14, 0.56, 0.30)                # 12-21: colours after the seller photos: Raspberry Pi green, Waveshare / GY-291 blue,
BOARD_BLUE = (0.10, 0.24, 0.58)               # the black TMC2209 board with green header strips, the cream splitter board,
BOARD_BLACK = (0.09, 0.09, 0.11)              # metal connector shells, white connector housings
BOARD_CREAM = (0.90, 0.85, 0.66)
HDR_GREEN = (0.16, 0.55, 0.26)
SHELL = (0.78, 0.79, 0.81)
CONN_W = (0.92, 0.92, 0.88)
BLACK = (0.13, 0.13, 0.15)
GOLD = (0.86, 0.69, 0.26)
STEEL = (0.62, 0.64, 0.67)
DARK = (0.22, 0.22, 0.25)
FILM = (0.95, 0.58, 0.10)
NYLON = (0.97, 0.97, 0.95)
ORANGE_W = (0.95, 0.45, 0.10)
WAGO = (0.86, 0.88, 0.90)
CORD = (0.45, 0.85, 0.15)                  # 12-19 night: PE braided line #4 of the bias (drawn bright green, real colour varies)
TOOL = (0.96, 0.80, 0.22)                  # the gap gauge T1 (a printed tool, not part of the receiver)
PEG = (0.86, 0.22, 0.20)                   # a clothes peg that holds the cord end until it is tied (E8-G1)
WIRE = {"red": (0.85, 0.12, 0.10), "black": (0.08, 0.08, 0.08), "orange": (1.0, 0.55, 0.05), "yellow": (0.95, 0.80, 0.10),
        "green": (0.10, 0.65, 0.25), "blue": (0.15, 0.35, 0.85), "white": (0.95, 0.95, 0.95), "purple": (0.55, 0.25, 0.75),
        "grey": (0.55, 0.55, 0.58), "brown": (0.50, 0.30, 0.15), "cable": (0.30, 0.30, 0.32)}
GUIDE = (0.93, 0.22, 0.52)                 # 12-15: marks that show where the cables run (not real parts)
LIFT = 70.0                                # the lid (and from D7 the SP16T shelf) held above the box in D1-D11
HEAD_FRONT = (150.0, P.PL_Z0 - 10.0 - P.Z_BOT)  # 12-16, F1-F3: head offset (x, z) when it stands on the table in front of the base
                                           # (box bottom on the table, its wall-side face 0.7 mm from the front face of the base)

ZP, Z_TOP, Z_RIM, FLOOR = P.ZP, P.Z_TOP, P.Z_RIM, P.FLOOR
BX, BY = P.BX, P.BY


# ---------------------------------------------------------------- geometry helpers (vtkPolyData, world mm)
def box(x0, x1, y0, y1, z0, z1):
    s = vtk.vtkCubeSource()
    s.SetBounds(x0, x1, y0, y1, z0, z1)
    s.Update()
    return s.GetOutput()


def cyl(p0, p1, r, n=18):
    ln = vtk.vtkLineSource()
    ln.SetPoint1(*map(float, p0))
    ln.SetPoint2(*map(float, p1))
    t = vtk.vtkTubeFilter()
    t.SetInputConnection(ln.GetOutputPort())
    t.SetRadius(r)
    t.SetNumberOfSides(n)
    t.CappingOn()
    t.Update()
    return t.GetOutput()


def smooth_pts(pts, k=0.9, step=1.5):
    """12-21: a wire through the given points as a smooth curve, the way a real wire bends (centripetal Catmull-Rom spline,
    tangents scaled by k: 0 = the straight polyline).  Returns the dense points and, for each given point, its index among
    them (grow_seg and the labels name the given points by their index)."""
    q = np.asarray(pts, float)
    n = len(q)
    if n < 3 or k <= 0.0:
        return q.copy(), list(range(n))
    d = np.linalg.norm(np.diff(q, axis=0), axis=1)
    dt = np.maximum(d, 1e-6) ** 0.5
    m = np.zeros_like(q)
    m[0], m[-1] = (q[1] - q[0]) / dt[0], (q[-1] - q[-2]) / dt[-1]
    for i in range(1, n - 1):
        m[i] = (q[i] - q[i - 1]) / dt[i - 1] - (q[i + 1] - q[i - 1]) / (dt[i - 1] + dt[i]) + (q[i + 1] - q[i]) / dt[i]
    out, knots = [q[0]], [0]
    for i in range(n - 1):
        if d[i] > 1e-6:
            ns = int(min(40, max(1, math.ceil(d[i] / step))))
            for j in range(1, ns + 1):
                u = j / ns
                out.append((2 * u ** 3 - 3 * u ** 2 + 1) * q[i] + (u ** 3 - 2 * u ** 2 + u) * dt[i] * k * m[i]
                           + (-2 * u ** 3 + 3 * u ** 2) * q[i + 1] + (u ** 3 - u ** 2) * dt[i] * k * m[i + 1])
        knots.append(len(out) - 1)
    return np.array(out), knots


def paint(pd, rgb):
    """A copy of pd whose points all carry one colour (unsigned char point scalars 'rgb'): parts of several colours can then be
    merged into one item (12-21: chips and connectors on the boards, the plugs on the wire ends)."""
    from vtk.util.numpy_support import numpy_to_vtk
    out = vtk.vtkPolyData()
    out.DeepCopy(pd)
    c = np.clip(np.round(255.0 * np.asarray(rgb, float)), 0, 255).astype(np.uint8)
    a = numpy_to_vtk(np.tile(c, (out.GetNumberOfPoints(), 1)), deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
    a.SetName("rgb")
    out.GetPointData().SetScalars(a)
    return out


def painted(*pairs):
    """merge() of (polydata, colour) pairs, each in its own colour."""
    return merge(*[paint(pd, c) for pd, c in pairs])


def mix(c0, c1, f):
    return tuple((1.0 - f) * np.asarray(c0, float) + f * np.asarray(c1, float))


def tube(pts, r=0.7, n=12):
    pts = np.asarray(pts, float)
    p = vtk.vtkPoints()
    for q in pts:
        p.InsertNextPoint(*q)
    line = vtk.vtkPolyLine()
    line.GetPointIds().SetNumberOfIds(len(pts))
    for i in range(len(pts)):
        line.GetPointIds().SetId(i, i)
    cells = vtk.vtkCellArray()
    cells.InsertNextCell(line)
    pd = vtk.vtkPolyData()
    pd.SetPoints(p)
    pd.SetLines(cells)
    t = vtk.vtkTubeFilter()
    t.SetInputData(pd)
    t.SetRadius(r)
    t.SetNumberOfSides(n)
    t.CappingOn()
    t.Update()
    return t.GetOutput()


def merge(*pds):
    a = vtk.vtkAppendPolyData()
    for pd in pds:
        a.AddInputData(pd)
    a.Update()
    return a.GetOutput()


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def lathe(c, axis, profile, n=28):
    """Surface of revolution about the line through c along axis: profile = [(s along the axis, r), ...] (12-19 night: V-groove
    bearings). Ends are closed with discs."""
    a = unit(axis)
    u = unit(np.cross(a, [1.0, 0.0, 0.0] if abs(a[0]) < 0.9 else [0.0, 1.0, 0.0]))
    v = np.cross(a, u)
    c = np.asarray(c, float)
    prof = [(profile[0][0], 0.0)] + list(profile) + [(profile[-1][0], 0.0)]
    pts = vtk.vtkPoints()
    for s_, r_ in prof:
        for j in range(n):
            t_ = 2.0 * math.pi * j / n
            pts.InsertNextPoint(*(c + a * s_ + r_ * (math.cos(t_) * u + math.sin(t_) * v)))
    cells = vtk.vtkCellArray()
    for i in range(len(prof) - 1):
        for j in range(n):
            q = [i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j]
            cells.InsertNextCell(4, q)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    nm = vtk.vtkPolyDataNormals()
    nm.SetInputData(pd)
    nm.SetFeatureAngle(40)
    nm.SplittingOn()
    nm.ConsistencyOn()
    nm.AutoOrientNormalsOn()
    nm.Update()
    return nm.GetOutput()


def sphere(c, r, n=14):
    s = vtk.vtkSphereSource()
    s.SetCenter(*map(float, c))
    s.SetRadius(r)
    s.SetThetaResolution(n)
    s.SetPhiResolution(n)
    s.Update()
    return s.GetOutput()


def hexnut(c, axis, af=5.5, h=2.4):
    a = unit(axis)
    c = np.asarray(c, float)
    return cyl(c - a * h / 2, c + a * h / 2, af / math.sqrt(3.0), n=6)


def screw_pd(head, axis, length, kind="pan", d=3.0):
    """Screw whose head bears on the point `head`, shank going along `axis`."""
    a = unit(axis)
    h = np.asarray(head, float)
    shank = cyl(h, h + a * length, d / 2.0, n=10)
    if kind == "flat":
        hd = cyl(h + a * 1.7, h, d, n=16)                      # countersunk head drawn as a short disc
    else:
        hd = cyl(h - a * 2.2, h, d * 0.92, n=16)
    slot = box(-0.3, 0.3, -d * 0.7, d * 0.7, -0.5, 0.5)       # cross mark is not drawn (too small to see)
    del slot
    return merge(shank, hd)


def polyline_len(pts):
    pts = np.asarray(pts, float)
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])


def partial(pts, f):
    """First fraction f (0..1) of a polyline."""
    pts = np.asarray(pts, float)
    L = polyline_len(pts)
    s = max(1e-3, f) * L[-1]
    k = int(np.searchsorted(L, s))
    if k >= len(pts):
        return pts
    k = max(1, k)
    t = (s - L[k - 1]) / max(1e-9, L[k] - L[k - 1])
    return np.vstack([pts[:k], pts[k - 1] + t * (pts[k] - pts[k - 1])])


def stretch_w(pts, at_end=True):
    """How much each point of a wire moves when one end is lifted: the plugged end fully, the far end not at all (12-15)."""
    u = polyline_len(pts)
    u = u / max(1e-9, u[-1])
    w = u ** 1.6 if at_end else (1.0 - u) ** 1.6
    if at_end:
        w[-2:] = 1.0
    else:
        w[:2] = 1.0
    return w


def stretch_pts(pts, h, at_end=True, w=None, d=None):
    """The wire with its moving end shifted by h: along z (a lifted plug) or along d, with the weights w when the item has its
    own (12-19 night: the spring and the tied cord move along +y with the nod)."""
    pts = np.asarray(pts, float)
    w = stretch_w(pts, at_end) if w is None else np.asarray(w, float)
    return pts + np.outer(w, [0.0, 0.0, h] if d is None else h * np.asarray(d, float))


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- the scene
class Item:
    def __init__(self, name, pd, color, opacity=1.0, group="", spec=0.25):
        self.name, self.pd, self.color, self.group = name, pd, color, group
        self.mapper = vtk.vtkPolyDataMapper()
        self.mapper.SetInputData(pd)
        self.actor = vtk.vtkActor()
        self.actor.SetMapper(self.mapper)
        pr = self.actor.GetProperty()
        pr.SetColor(*color)
        pr.SetOpacity(opacity)
        pr.SetSpecular(spec)
        pr.SetSpecularPower(25)
        pr.SetDiffuse(0.85)
        pr.SetAmbient(0.18)
        self.base_opacity = opacity
        self.actor.VisibilityOff()
        self.wire = None                       # polyline (for growing wires)
        self.wire_r = 0.7
        self.shown = (1.0, 0.0, 0)             # (grown part, end lift, look) of the wire the mapper shows now
        self.sw = None                         # 12-19 night: own weights of the moving end (else stretch_w) ...
        self.sdir = None                       # ... and the direction it moves in (else +z)
        self.curve, self.knot = None, None     # 12-21: the wire as a smooth curve (dense points), index of each given point
        self.wcol = None                       # ... colour of an electric wire (its plugs are drawn with it, FITTINGS)
        self.ends = (None, None)               # ... what its two ends carry: "dupont", "strip", "xh", "jst", "ufl", "tape"
        self.kids = []                         # ... actors that go with this item (the photo on a board's top face)
        self.face = None                       # ... that photo: (picture path under web_viewer/, its four corners)


SCENE = {}
REN = None


def add(name, pd, color, opacity=1.0, group="", spec=0.25):
    it = Item(name, pd, color, opacity, group, spec)
    SCENE[name] = it
    REN.AddActor(it.actor)
    return it


# 12-21: what sits on the end of a wire, as (from, to, half width, sides, colour) along the way the end points (mm from the
# wire's end point, + = beyond it).  Sizes: Dupont housing 2.54 x 2.54 x 14 mm on a 6 mm pin, WAGO 221 strip length 11 mm,
# JST XH housing about 5.8 mm high, U.FL / MHF4 plug about 2.6 mm across (catalogue sizes, not measured).
# 12-22: "tape" = a stripped end wrapped in masking tape while it waits for a later step (the two red 5 V wires, C9 -> C15)
HOUSING = (0.11, 0.11, 0.12)
COPPER = (0.82, 0.50, 0.24)
TAPE = (0.93, 0.84, 0.60)
FITTINGS = {"dupont": [(-8.0, 6.0, 1.8, 4, HOUSING)],
            "strip": [(-0.3, 9.0, 0.42, 8, COPPER)],
            "xh": [(-6.0, 1.0, 1.75, 4, (0.93, 0.93, 0.90))],
            "jst": [(-5.0, 1.0, 1.0, 4, (0.93, 0.93, 0.90))],
            "ufl": [(-1.6, 0.6, 1.3, 12, GOLD)],
            "tape": [(-2.5, 10.5, 1.3, 8, TAPE)]}
WIRE_DIM = (0.80, 0.81, 0.84)                 # wires already plugged are mixed with this (30 %) while another one is being plugged
WIRE_DIM_F = 0.3


def wire_pd(it, pts, mode=0):
    """The wire item as it is drawn: the tube along pts and what sits on its two ends.  mode 1 = the wire being plugged now
    (thicker), 2 = a wire plugged before (paler), 0 = as it is."""
    pts = np.asarray(pts, float)
    r = it.wire_r * (1.45 if mode == 1 else 1.0)
    if it.wcol is None:
        return tube(pts, r)

    # a wire plugged before: its insulation paler; the plugs keep their colour (a black housing stays black)
    parts = [(tube(pts, r), mix(it.wcol, WIRE_DIM, WIRE_DIM_F) if mode == 2 else it.wcol)]
    for kind, tip, back in ((it.ends[0], pts[0], pts[min(1, len(pts) - 1)]), (it.ends[1], pts[-1], pts[max(0, len(pts) - 2)])):
        d = tip - back
        if kind is None or np.linalg.norm(d) < 1e-9:
            continue
        d = unit(d)
        if kind == "ufl":                                   # the plug snaps on from above, whatever way the cable comes
            d = np.array([0.0, 0.0, -1.0])
        for (u0, u1, hw, sides, c) in FITTINGS[kind]:
            parts.append((cyl(tip + u0 * d, tip + u1 * d, hw, sides), c))
    return painted(*parts)


FACE_ITEMS = []             # items that carry a photo on a face (their extra actor follows them, grab())


def photo_face(name, picture, quad):
    """12-21: a seller photo straightened by make_part_textures.py on a flat face of an item.  quad: the corners of that
    face (world) where the picture's top-left, top-right, bottom-right and bottom-left corners go, counter-clockwise as
    seen from outside when read in the order TL, BL, BR, TR.  The photo is a seller-page photo, not our own part."""
    it = SCENE[name]
    pts = vtk.vtkPoints()
    for q in quad:
        pts.InsertNextPoint(*map(float, q))
    tc = vtk.vtkFloatArray()
    tc.SetNumberOfComponents(2)
    for uv in ((0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)):
        tc.InsertNextTuple2(*uv)
    cells = vtk.vtkCellArray()
    cells.InsertNextCell(4, [0, 3, 2, 1])
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    pd.GetPointData().SetTCoords(tc)
    rd = vtk.vtkJPEGReader()
    rd.SetFileName(os.path.join(HERE, "web_viewer", "images", "textures", picture))
    tex = vtk.vtkTexture()
    tex.SetInputConnection(rd.GetOutputPort())
    tex.InterpolateOn()
    mp = vtk.vtkPolyDataMapper()
    mp.SetInputData(pd)
    ac = vtk.vtkActor()
    ac.SetMapper(mp)
    ac.SetTexture(tex)
    pr = ac.GetProperty()
    pr.SetAmbient(0.35)
    pr.SetDiffuse(0.75)
    pr.SetSpecular(0.05)
    ac.VisibilityOff()
    REN.AddActor(ac)
    it.kids.append(ac)
    it.face = ("images/textures/" + picture, [tuple(map(float, q)) for q in quad])
    FACE_ITEMS.append(it)


def add_wire(name, pts, color, r=0.7, group="", k=None, ends=None):
    """A wire through pts.  ends: what its two ends carry (FITTINGS); giving it makes this an electric wire, drawn as a smooth
    curve and paler while another wire is being plugged.  k: how round (0 = straight pieces, the default for ties, the cord
    and the spring; 0.9 for electric wires)."""
    pts = np.asarray(pts, float)
    it = add(name, tube(pts, r), color, group=group, spec=0.1)
    it.wire, it.wire_r = pts, r
    it.curve, it.knot = smooth_pts(pts, (0.9 if ends is not None else 0.0) if k is None else k)
    if ends is not None:
        it.wcol, it.ends = tuple(color), tuple(ends)
    it.pd = wire_pd(it, it.curve)
    it.mapper.SetInputData(it.pd)
    it.shown = (1.0, 0.0, 0)
    return it


def cad_poly(shape, tol=0.25):
    v, f = shape.tessellate(tol, 0.3)
    pts = vtk.vtkPoints()
    for p in v:
        pts.InsertNextPoint(p.x, p.y, p.z)
    cells = vtk.vtkCellArray()
    for a, b, c in f:
        cells.InsertNextCell(3)
        cells.InsertCellPoint(a)
        cells.InsertCellPoint(b)
        cells.InsertCellPoint(c)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(pd)
    n.SetFeatureAngle(35)
    n.SplittingOn()
    n.Update()
    return n.GetOutput()


# ---- fastener and part positions (world, nod 0) ------------------------------------------------------------
def ring_pt(k, r):
    a = 2.0 * math.pi * k / 16
    return r * math.cos(a), r * math.sin(a)


CORNERS = [(sx * P.LID_SX, sy * P.LID_SY) for sx in (-1, 1) for sy in (-1, 1)]
HUB_PTS = [(17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))) for a in (45, 135, 225, 315)]
TRUN_PTS = [(15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))) for a in (90, 210, 330)]
SLEEVE_PTS = [(19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))) for a in (90, 210, 330)]
BUTTRESS_PTS = [(-45.0, -24.0), (-45.0, 1.5)]
CARRIER_PTS = [tuple(p) for p in P.CARRIER_HOLES]          # 12-02 night: 3 mm further to -x
PICO_PTS = [(42.8, 7.0), (54.2, 7.0), (42.8, 54.0), (54.2, 54.0)]
COVER_PTS = [(-22.6, -101.0), (22.6, -101.0), (-22.6, -150.0), (22.6, -150.0)]
FEET = [tuple(f) for f in P.FEET]
CX0, CX1, CY0, CY1 = P.CARRIER                             # CM4-IO-BASE-A outline (Waveshare drawing)
Z_CARRIER = FLOOR + 9.0               # top of the carrier standoffs
Z_CTOP = Z_CARRIER + 1.6              # top face of the carrier board
Z_PICO = FLOOR + P.PICO_SO            # 12-02 night: 6 mm standoffs
Z_SHELF = P.SP_Z0                     # top of the SP16T shelf (12-12: 2 mm higher)
YC_L = (P.TOWER_L_Y0 + P.TOWER_L_Y1) / 2.0
TW = P.TWIST                          # twist of the lock rings (deg)


def fin_axis(k):
    a = np.array(P.place_ring(P.cq.Vertex.makeVertex(60.0, 0, 1.0), k).toTuple())
    b = np.array(P.place_ring(P.cq.Vertex.makeVertex(60.0, 0, 0.0), k).toTuple())
    return (a - b) / np.linalg.norm(a - b)


def pico_pin(n):
    """Pico H upside down on its standoffs (board x 38..59, y 5..56, USB at y = 5).  Top of pin n."""
    if n <= 20:
        x, y = 57.4, 7.0 + 2.54 * (n - 1)
    else:
        x, y = 39.6, 7.0 + 2.54 * (40 - n)
    return np.array([x, y, Z_PICO + 1.0 + 8.0])


TMC_ROW1 = ["EN", "MS1", "MS2", "PDN", "PDN2", "CLK", "STEP", "DIR"]
TMC_ROW2 = ["VM", "GND_M", "2B", "2A", "1A", "1B", "VDD", "GND_L"]


def tmc_pin(name):
    z = FLOOR + 11.6 + 8.0
    if name in TMC_ROW1:
        return np.array([41.1 + 2.54 * TMC_ROW1.index(name), 72.35, z])
    return np.array([41.1 + 2.54 * TMC_ROW2.index(name), 59.65, z])


ADXL_PINS = ["GND", "VCC", "CS", "INT1", "INT2", "SDO", "SDA", "SCL"]
Z_ADXL = FLOOR + P.ADXL_SO                 # bottom of the GY-291 board on its standoffs
# 12-21: the X arrow printed on the GY-291, where the seller photo on the board shows it (photo_face("adxl") in build())
ADXL_X_ARROW = (P.ADXL_BOARD[0] + 16.9, P.ADXL_BOARD[3] - 5.5, Z_ADXL + 1.7)


def adxl_pin(name):
    """GY-291 header pins up, along the board edge away from the holes (y 50.4)."""
    return np.array([6.1 + 2.54 * ADXL_PINS.index(name), 50.4, Z_ADXL + 1.6 + 8.5])


def sp_pin(row, side):
    """SP16T control header (2 x 8) on the board, row 1..8, side 'L' / 'R' (12-03: 16 mm from the back edge, seller photos)."""
    return np.array([P.SP_HDR_X - 1.27 if side == "L" else P.SP_HDR_X + 1.27, -9.0 + 2.54 * (row - 1), Z_SHELF + 1.6 + 8.5])


SP_CTRL = {1: (2, "L"), 2: (4, "R"), 3: (3, "R"), 4: (3, "L"), 5: (2, "R"), 6: (4, "L"), 7: (5, "R"), 8: (5, "L"), 9: (6, "R")}


def hdr40_pin(n):
    """CM4-IO-BASE-A 40-pin header along the long edge on the room side of the board (Waveshare drawing): pin 1 at the
    USB-C end, inner row. 12-02 night: nothing is plugged here (the dupont plugs would not fit under the shelf)."""
    col, row = (n - 1) // 2, (n - 1) % 2
    return np.array([CX0 + 8.37 + 2.54 * col, CY1 - 3.5 - 1.27 + 2.54 * row, Z_CTOP + 8.5])


# WAGO 221-415 (WAGO datasheet: 30 mm along the 5 poles, 18.6 mm deep, 8.4 mm high) in the printed pockets of H1
WAGO_W, WAGO_D, WAGO_H = P.WAGO_W, P.WAGO_D, P.WAGO_H


def wago_port(w, k):
    """Top of lever k (0..4) of WAGO w; the wire enters at the entry face (+y for A..C, -y for D)."""
    x0, y0, sg = P.WAGO_POS[w]
    return np.array([x0 + 3.0 + 6.0 * k, y0 + WAGO_D / 2.0, FLOOR + WAGO_H + 0.6])


def wago_entry(w, k):
    x0, y0, sg = P.WAGO_POS[w]
    return np.array([x0 + 3.0 + 6.0 * k, y0 + WAGO_D + 0.5 if sg > 0 else y0 - 0.5, FLOOR + 3.5])


# 12-16 (바깥 재검토): the capacitor C1 lies on the floor in front of the facing end ports of WAGO A (+ leg, port 4) and
# WAGO B (- leg, port 0), 8.8 mm apart; its short legs wear sleeves cut from the leftover 22 AWG black wire, so only the
# 11 mm inside the WAGO is bare (hardware/배선표.md 2.4절). Can drawn 8 x 13 mm, leg pitch 3.5 mm (size not measured)
CAP_R, CAP_L, CAP_GAP, CAP_PITCH = 4.0, 13.0, 7.0, 3.5     # can radius, length, can bottom to the WAGO entry face, leg pitch
CAP_PORTS = (("A", 4), ("B", 0))                            # + leg, - leg (stripe)


def cap_axis():
    """(x, y, z) of the middle of C1's leg end (can bottom) on its axis; the can lies along +y, the legs point to -y."""
    (wa, ka), (wb, kb) = CAP_PORTS
    xa, xb = wago_entry(wa, ka)[0], wago_entry(wb, kb)[0]
    return np.array([(xa + xb) / 2.0, P.WAGO_POS[wa][1] + WAGO_D + CAP_GAP, FLOOR + CAP_R])


def sp_ports():
    """The 16 element ports of the SP16T (12-03: positions estimated from the seller photos, see printed_parts.py)."""
    out = []
    for y in P.SP_PORTS_B:
        out.append(((P.SP_X[0], float(y)), (-1.0, 0.0)))
    for x in P.SP_PORTS_S:
        out.append(((float(x), -P.SP_Y), (0.0, -1.0)))
        out.append(((float(x), P.SP_Y), (0.0, 1.0)))
    return out


# 12-22: the XH power socket of the SP16T as the seller photo shows it (the photo is not mirrored: its print reads RF1..RF4,
# +5V, RFC): on the common-port long edge (+x), toward the RF1-RF4 short edge (-y), its body about 1 mm in from the board
# edge, so it seems to open sideways (side entry).  Read off a 360 px photo: +-2 mm, to be checked on the board.
# Body 7.4 x 9.2 x 6.1 mm, pins 2.5 mm apart (JST XH side-entry header, catalogue sizes)
XH_Y, XH_W, XH_D, XH_H = -29.5, 7.4, 9.2, 6.1
XH_IN = 1.0                                   # board edge -> mouth of the socket
XH_AXIS = 3.0                                 # pin axis over the board top
XH_PIN = {"pw_xh": XH_Y + 1.25, "pw_xhg": XH_Y - 1.25}     # the black wire is the outer one of the pair, so it takes the far pin
YS, G = -11.25, (-45.0, -11.25)               # spine line and the bundle (as in hardware/cad/printed_parts.py)
BUNDLE_HOLE = (-48.5, -41.5, -14.5, -8.0)     # bundle hole in the plates, the centre strip and the lid
PMAP = [2, 6, 3, 12, 4, 9, 5, 13, 10, 15, 7, 11, 0, 14, 1, 8]     # element -> port index (simulation/results/cable_length_budget_XT40W40.txt)
PORT_NAME = [f"B{i + 1}" for i in range(8)] + ["R1", "L1", "R2", "L2", "R3", "L3", "R4", "L4"]   # hardware/조립_순서.md section 4
SWEEP = ["R4", "R3", "R2", "R1"] + [f"B{i + 1}" for i in range(8)] + ["L1", "L2", "L3", "L4"]   # around the shelf, -y side first


def spine_x(k):
    """Where the cable of element k meets the spine (x, mm)."""
    x, y = ring_pt(k, 54.0)
    return float(np.clip(5.625 * round((x - abs(y - YS)) / 5.625), -45.0, 45.0))


def port_tip(k):
    """The U.FL end of the adapter on the port of element k (world, shelf in place)."""
    p, d = sp_ports()[PMAP[k]]
    return np.array([p[0], p[1], Z_SHELF + 0.8]) + (P.SMA_UFL[1] + 0.5) * np.array([d[0], d[1], 0.0])


def sma_parts(p0, d, pieces, sides=12):
    """Cylinders (u0, u1, r) along the unit vector d from p0."""
    p0, d = np.asarray(p0, float), np.asarray(d, float)
    return [cyl(p0 + u0 * d, p0 + u1 * d, r, sides) for (u0, u1, r) in pieces]


def marker_cells(mid):
    """6 x 6 cells of ArUco DICT_4X4_50 marker mid (True = black)."""
    import cv2
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    img = cv2.aruco.generateImageMarker(d, mid, 6, borderBits=1)
    return img < 128


# ---------------------------------------------------------------- build everything (hidden at first)
CORD_W = 0.45                     # drawn radius of the cord (the 0.33 mm line itself would not show)
WRAP = (P.DRUM_ARC[0] - 3.0, 180.0 + P.NOD_MAX)   # cord on the drum (drum angles): from the knot, just outside the 112 deg face of
                                                   # the end block, to the tangent point, which is at 180 + nod (deg)


def cord_below(deg=-P.NOD_MAX):
    """The bias cord from the near hook of the spring round pulley 2 and pulley 1 to the right side of pulley 1 (world, the
    hook at nod deg), from printed_parts.cord_path() read backwards."""
    segs = dict(P.cord_path(deg))
    out = []
    for name in ("run -y", "pulley 2", "run -x", "pulley 1"):
        for q in segs[name][::-1]:
            if not out or np.linalg.norm(np.subtract(q, out[-1])) > 1e-6:
                out.append(tuple(q))
    return out


# 12-19 night: the motor cable P4 in the base lies on the floor of the front strip and is tied at the two tie points of the
# tray (printed_parts.TIE_COIL, TIE_P4): 4 wires side by side, its slack coiled round the first tie point (hardware/배선표.md
# 3절, 조립_순서.md F2). Drawn with the length of the cable (sold as 1 m), so the coil shows where the rest goes.
P4_PITCH = 1.1                     # centre distance of the 4 wires lying side by side (drawn r 0.55)
P4_COIL = (61.0, 5.0, 7.0, 9.0)    # coil of the slack: centre x, y, end radius, half the straight; its left straight (x 54)
                                   # lies over the tie block TIE_COIL (the strap runs along x under it)
P4_TURNS = 4                       # turns of the coil (so that the drawn cable is about 1 m: 0.85..0.91 m with 3 turns)
P4_LAYER = 1.15                    # a later turn lies on the one under it
P4_SLOPE = 0.8                     # the cable rises or falls at most this much per mm along its way


def chaikin(pts, n=3):
    """Corner cutting with the two ends kept (the drawn way of the motor cable between its fixed points)."""
    p = np.asarray(pts, float)
    for _ in range(n):
        q = [p[0]]
        for a, b in zip(p[:-1], p[1:]):
            q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        q.append(p[-1])
        p = np.asarray(q)
    return p


def resample(pts, step=1.0):
    p = np.asarray(pts, float)
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    s = np.linspace(0.0, d[-1], max(2, int(round(d[-1] / step)) + 1))
    return np.column_stack([np.interp(s, d, p[:, k]) for k in range(p.shape[1])])


def p4_centre():
    """Centre line (x, y) of the motor cable on the tray floor: from the drop slot of the deck along the room side of the
    front strip (clear of the PD trigger walls, the S6 bosses and the wall-bracket peg boss), the coil round TIE_COIL,
    on past WAGO E and under the power switch, along x over TIE_P4 and up to the motor end of the tray."""
    cx, cy, rr, hl = P4_COIL
    x0 = cx - rr
    a = chaikin([(48.8, -84.0), (53.5, -77.0), (60.3, -66.0), (60.3, -63.0), (61.4, -50.0), (61.4, -21.0), (59.0, -14.0),
                 (x0, cy - hl)])
    coil = []
    for _ in range(P4_TURNS):
        coil += [(x0, y) for y in np.linspace(cy - hl, cy + hl, 19)]
        coil += [(cx + rr * math.cos(t), cy + hl + rr * math.sin(t)) for t in np.linspace(math.pi, 0.0, 23)]
        coil += [(cx + rr, y) for y in np.linspace(cy + hl, cy - hl, 19)]
        coil += [(cx + rr * math.cos(t), cy - hl + rr * math.sin(t)) for t in np.linspace(0.0, -math.pi, 23)]
    coil += [(x0, y) for y in np.linspace(cy - hl, cy + hl, 19)]
    b = chaikin([(x0, cy + hl), (x0, 22.0), (56.0, 29.0), (59.5, 35.0), (59.5, 40.0), (61.0, 47.0), (61.0, 86.0), (60.0, 94.0),
                 (52.0, 102.0), (42.0, 109.5), (37.0, 112.0), (P.TIE_P4[0] - 5.0, P.TIE_P4[1]), (22.0, 112.7), (12.0, 116.0),
                 (4.0, 124.0), (0.0, 131.0), (0.0, 133.0)])
    out = []
    for q in list(resample(a)) + list(resample(coil)) + list(resample(b)):
        if not out or np.linalg.norm(np.subtract(q, out[-1])) > 0.3:
            out.append(np.asarray(q, float))
    return np.asarray(out)


def p4_drape(c, nr, zf0, z_start):
    """z of the centre line: on the floor (or on a tie block where any of the 4 wires is over it), a later pass on top
    of an earlier one, never steeper than P4_SLOPE, starting at the drop end (z_start)."""
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    half = 1.5 * P4_PITCH + 0.55
    base = np.full(len(c), zf0 + 0.55)
    for tx, ty in (P.TIE_COIL, P.TIE_P4):
        on = np.zeros(len(c), bool)
        for i in range(4):
            w = c + (i - 1.5) * P4_PITCH * nr
            on |= (np.abs(w[:, 0] - tx) < 4.5 + 1.15) & (np.abs(w[:, 1] - ty) < 4.5 + 1.15)   # clear of the block edge
        base[on] = zf0 + 3.4 + 0.55
    z = base.copy()
    for _ in range(20):                                  # each pass can lift a turn one layer; stop when nothing moves
        prev = z.copy()
        tgt = base.copy()
        for i in range(len(c)):
            j = np.nonzero(s < s[i] - 12.0)[0]
            if len(j):
                near = j[np.linalg.norm(c[j] - c[i], axis=1) < 2.0 * half + 0.2]
                if len(near):
                    tgt[i] = max(tgt[i], z[near].max() + P4_LAYER)
        tgt[0] = z_start
        z = tgt.copy()
        for i in range(1, len(c)):
            z[i] = max(z[i], z[i - 1] - P4_SLOPE * (s[i] - s[i - 1]))
        for i in range(len(c) - 2, -1, -1):
            z[i] = max(z[i], z[i + 1] - P4_SLOPE * (s[i + 1] - s[i]))
        z[0] = z_start
        if np.abs(z - prev).max() < 1e-6:
            break
    return z


def motor_tails(zf0, z_start):
    """The 4 wires of P4 on the tray floor (wire i = bmot{i}, i = 0 on the -x side at the drop slot), each from just after
    the drop end to under the motor cavity, and the two cable ties round them."""
    c = p4_centre()
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    nr = np.column_stack([t[:, 1], -t[:, 0]])            # right of the way (wire 0 on the left = -x at the start)
    z = p4_drape(c, nr, zf0, z_start)
    wires = []
    for i in range(4):
        o = (i - 1.5) * P4_PITCH
        w = np.column_stack([c + o * nr, z])
        mx = -1.5 + i
        w = list(w[2:]) + [(2 * mx, 136.5, zf0 + 0.55), (2 * mx, 139.5, P.DECK_Z0 - 6.0)]
        wires.append(np.asarray(w, float))
    ties = {}
    # TIE_P4: the strap through the tunnel along y, round the cable that runs along x on the block
    tx, ty = P.TIE_P4
    ztop = max(z[(np.abs(c[:, 0] - tx) < 2.0) & (np.abs(c[:, 1] - ty) < 3.0)]) + 0.55 + 0.6
    ties["tie_p4"] = [(tx, ty - 5.2, zf0 + 1.4), (tx, ty + 5.2, zf0 + 1.4), (tx, ty + 5.2, ztop), (tx, ty - 5.2, ztop),
                      (tx, ty - 5.2, zf0 + 1.4)]
    tx, ty = P.TIE_COIL
    ztop = max(z[(np.abs(c[:, 0] - tx) < 2.0) & (np.abs(c[:, 1] - ty) < 3.0)]) + 0.55 + 0.6
    ties["tie_coil"] = [(tx - 5.2, ty, zf0 + 1.4), (tx + 5.2, ty, zf0 + 1.4), (tx + 5.2, ty, ztop), (tx - 5.2, ty, ztop),
                        (tx - 5.2, ty, zf0 + 1.4)]
    return wires, ties


def bias_items(scr):
    """12-19 night: the ball plungers BP1 BP2 (hub) and BP3 (cap B5), the gap gauge T1, the two 623VV pulleys with S11 S12 S13 and
    their washers, the extension spring and the cord in its four shapes: clipped on the back wall of the tray (E8 to F3),
    clipped on the tower top (F3 to G1), tied (G1 on), and its part on the drum (head group, grown with the nod)."""
    def plunger(name, back, axis, out, group):              # M5 x 8 body, 3 mm ball `out` mm past its end
        a = unit(axis)
        b = np.asarray(back, float)
        it = add(name, merge(cyl(b, b + a * 8.0, 2.5, 16), sphere(b + a * (8.0 + out - 1.5), 1.5)), STEEL, group=group, spec=0.7)
        it.axis, it.length, it.head = a, 8.0, b
        return it
    for i, a_ in enumerate(P.PLUNGER_DEG):                   # bodies flush with the hub face, balls 1.0 mm proud
        x, z = P.PLUNGER_R * math.cos(math.radians(a_)), ZP + P.PLUNGER_R * math.sin(math.radians(a_))
        plunger(f"BP{i + 1}", (x, P.HUB_FACE - 8.0, z), (0, 1, 0), 1.0, "head")
    plunger("BP3", (0.0, YC_L, ZP + 9.8 + 8.0), (0, 0, -1), 0.8, "")    # set back one turn from the bottom: ball 0.2 mm in
    add("T1_gap_gauge", cad_poly(P.gap_gauge(), tol=0.15), TOOL)
    v_ = [(-2.0, 6.0), (-1.5, 6.0), (0.0, 4.5), (1.5, 6.0), (2.0, 6.0), (2.0, 2.6), (2.05, 2.6), (2.05, 1.6)]
    x1, _, z1 = P.PUL1
    x2, y2 = P.PUL2
    cz = P.CORD_Z
    add("pulley1", lathe((x1, P.PUL_Y, z1), (0, 1, 0), [(-2.05, 1.6), (-2.05, 2.6), (-2.0, 2.6)] + v_), STEEL, spec=0.6)
    add("pulley2", lathe((x2, y2, cz), (0, 0, 1), [(-2.05, 1.6), (-2.05, 2.6), (-2.0, 2.6)] + v_), STEEL, spec=0.6)
    scr("S11", (x1, P.BAY_Y1 - P.PUL1_BOSS, z1), (0, 1, 0), 12.0, "flat", STEEL, group="")
    w_ = add("washer_s12", cyl((x2, y2, cz + P.PUL_B / 2.0), (x2, y2, cz + P.PUL_B / 2.0 + 0.5), 3.5, 20), STEEL, spec=0.6)
    w_.axis, w_.head, w_.length = np.array([0.0, 0.0, -1.0]), np.array([x2, y2, cz + P.PUL_B / 2.0 + 0.5]), 0.0   # pulled with S12 on its card
    scr("S12", (x2, y2, cz + P.PUL_B / 2.0 + 0.5), (0, 0, -1), 10.0, "pan", STEEL, group="")
    zh = P.ANCHOR_TOP + P.SPRING[1] / 2.0                   # wire centre of the hooks, on the spring axis
    w_ = add("washer_s13", cyl((P.SPRING_X, P.ANCHOR_Y[0], zh + 0.6), (P.SPRING_X, P.ANCHOR_Y[0], zh + 1.4), 4.5, 20), STEEL, spec=0.6)
    w_.axis, w_.head, w_.length = np.array([0.0, 0.0, -1.0]), np.array([P.SPRING_X, P.ANCHOR_Y[0], zh + 1.4]), 0.0
    scr("S13", (P.SPRING_X, P.ANCHOR_Y[0], zh + 1.4), (0, 0, -1), 10.0, "pan", STEEL, group="")
    # the spring at its free length (the cord is tied at -40 deg so that it just starts to pull there): far hook round S13,
    # close-wound body, near hook where the cord is tied. Weights: how much each point follows the near hook (along +y)
    re_ = (P.SPRING[0] - P.SPRING[1]) / 2.0
    xs_, yf, yn = P.SPRING_X, P.ANCHOR_Y[0], P.spring_hook_y(-P.NOD_MAX)
    pts, w = [], []
    for j in range(25):
        f = 2.0 * math.pi * j / 24
        pts.append((xs_ - re_ * math.sin(f), yf + re_ * math.cos(f), zh))
        w.append(0.0)
    yb0, yb1 = yf + re_ + P.SPRING[1] * 0.5, yn - 2.0 * re_ - P.SPRING[1] * 0.5     # body between the two hooks
    nt =max(1, int(round((yb1 - yb0) / P.SPRING[1])))
    m_ = 12
    for j in range(nt * m_ + 1):
        f = j / (nt * m_)
        a_ = 2.0 * math.pi * nt * f
        pts.append((xs_ + re_ * math.cos(a_), yb0 + (yb1 - yb0) * f, zh + re_ * math.sin(a_)))
        w.append(f)
    for j in range(25):
        f = 2.0 * math.pi * j / 24
        pts.append((xs_ + re_ * math.sin(f), yn - re_ - re_ * math.cos(f), zh))
        w.append(1.0)
    it = add_wire("spring", pts, STEEL, r=P.SPRING[1] / 2.0)
    it.sw, it.sdir = np.array(w), np.array([0.0, 1.0, 0.0])
    it.actor.GetProperty().SetSpecular(0.6)
    # the cord: (a) E8: up from pulley 1 and over the back wall of the tray, clipped there; (b) F3: up through the motor
    # cavity of the deck past the drum, clipped on the tower top; (c) G1: tied, from the drum at 180 deg (world) down
    below = cord_below()
    xr = -P.CORD_R                                           # the cord stands at x -21.77 above pulley 1
    zw = P.DECK_Z0 + 6.0
    add_wire("cord_wall", below + [(xr, P.PUL_Y, zw - 2.0), (xr - 3.0, P.PUL_Y, zw), (-P.PL_X + 1.2, P.PUL_Y, zw),
                                   (-P.PL_X - 1.0, P.PUL_Y, zw - 2.0), (-P.PL_X - 1.0, P.PUL_Y, P.DECK_Z0 - 1.5)], CORD, CORD_W)
    add("clip_wall", merge(box(-P.PL_X - 3.5, -P.PL_X - 1.6, P.PUL_Y - 4.5, P.PUL_Y + 4.5, P.DECK_Z0 - 3.5, P.DECK_Z0 + 7.5),
                           box(-P.PL_X + P.PL_WALL + 0.1, -P.PL_X + P.PL_WALL + 2.0, P.PUL_Y - 4.5, P.PUL_Y + 4.5, P.DECK_Z0 - 3.5,
                               P.DECK_Z0 + 7.5),
                           box(-P.PL_X - 3.5, -P.PL_X + P.PL_WALL + 2.0, P.PUL_Y - 4.5, P.PUL_Y + 4.5, P.DECK_Z0 + 5.0,
                               P.DECK_Z0 + 7.5)), PEG, spec=0.3)
    zt_ = P.TOWER_R_TOP
    add_wire("cord_up", below + [(xr, P.PUL_Y, zt_ + 8.0)], CORD, CORD_W)
    add("clip_top", merge(box(xr - 5.0, xr + 5.0, P.PUL_Y - 2.5, P.PUL_Y - 0.6, zt_ - 4.0, zt_ + 11.0),
                          box(xr - 5.0, xr + 5.0, P.TOWER_R_Y0 + 2.6, P.TOWER_R_Y0 + 4.5, zt_ - 4.0, zt_ + 11.0),
                          box(xr - 5.0, xr + 5.0, P.PUL_Y - 2.5, P.TOWER_R_Y0 + 4.5, zt_ + 8.5, zt_ + 11.0)), PEG, spec=0.3)
    tied = below + [(xr, P.CORD_Y, ZP)]
    it = add_wire("cord_tied", tied, CORD, CORD_W)
    it.sw, it.sdir = np.array([1.0] + [0.0] * (len(tied) - 1)), np.array([0.0, 1.0, 0.0])   # only the spring end moves
    wrap = [(P.CORD_R * math.cos(math.radians(a)), P.CORD_Y, ZP + P.CORD_R * math.sin(math.radians(a)))
            for a in np.linspace(WRAP[0], WRAP[1], 112)]
    add_wire("cord_wrap", wrap, CORD, CORD_W, group="head")
    a0 = math.radians(WRAP[0])
    add("cord_knot", sphere((P.CORD_R * math.cos(a0), P.CORD_Y, ZP + P.CORD_R * math.sin(a0)), 1.2, 10), CORD, group="head")


def build():
    W_ = P.all_world()
    head_print = ["H1_box_tray", "H2_box_lid", "H3_sp16t_bridge", "H4_hub_right", "H5_trunnion_left", "H6_trunnion_clip",
                  "H7_column", "H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H11_column_sleeve", "H12_rail_buttress",
                  "H8_rail_1", "H8_rail_2", "H13_post_1", "H13_post_2", "H13_post_3", "H20_tmc_finger", "H23_drum"]
    for n in head_print:
        add(n, cad_poly(W_[n]), WHITE_PLA, group="head")
    for n in COVER_SET:                                                    # 12-12: head cover and its two soffit strips
        add(n, cad_poly(W_[n], tol=0.12), WHITE_PLA, group="head")
    for n in ("H17_lock_ring_upper", "H18_lock_ring_lower"):              # twist rings turn about the z axis
        it = add(n, cad_poly(W_[n]), (0.86, 0.90, 0.97), group="head")
        it.axis, it.head, it.length = np.array([0.0, 0.0, 1.0]), np.zeros(3), 0.0
    for k in range(17):
        add(f"H10_fin_{k:02d}", cad_poly(W_[f"H10_fin_{k:02d}"]), WHITE_PLA, group="head")
    for n in ["B1_plinth_tray", "B2_deck_towers", "B3_tower_cover", "B5_tower_cap", "B4_battery_door", "B6_bank_sleeve", "B8_groove_cover"]:
        add(n, cad_poly(W_[n]), BASE_PLA, group="base")
    add("W1_wall_bracket", cad_poly(W_["W1_wall_bracket"]), WALL_PLA, group="wall")
    # films on the face of each fin that looks up (12-02 night: upper fins -t, lower fins +t, centre +x)
    for k in range(17):
        if k == 16:
            pd = box(0.9, 1.1, -4.5, 4.5, -17.5, 17.5)
        else:
            t0, t1 = (-1.1, -0.9) if k % 2 == 0 else (0.9, 1.1)
            pd = box(55.5, 64.5, t0, t1, -17.5, 17.5)
            tr = vtk.vtkTransform()                     # applied right to left: lean, lift to the tier, turn
            tr.RotateZ(22.5 * k)
            tr.Translate(0.0, 0.0, P.tier_z(k))
            tr.RotateX(-P.slant(k))
            f = vtk.vtkTransformPolyDataFilter()
            f.SetInputData(pd)
            f.SetTransform(tr)
            f.Update()
            pd = f.GetOutput()
        add(f"film_{k:02d}", pd, FILM, group="head", spec=0.4)
    # ---------- electronics in the box
    zc, zt_ = Z_CARRIER, Z_CTOP
    x0, y1 = CX0, CY1                                   # left edge (USB-C end) and the header edge of the carrier
    # 12-21: colours and shapes after the seller photos (web_viewer/images/parts/): the Waveshare carrier is blue with metal
    # connector shells, the heat sink is black with pin fins, the CM4 carries its photo on the top face
    add("carrier", painted((box(CX0, CX1, CY0, CY1, zc, zt_), BOARD_BLUE),
                           (box(x0 - 2.0, x0 + 6.0, y1 - 15.3, y1 - 6.2, zt_, zt_ + 3.3), SHELL),                # USB-C (power in)
                           (box(x0 + 67.8, x0 + 89.6, y1 - 18.4, y1 - 0.5, zt_, zt_ + 13.5), SHELL),             # RJ45
                           (box(x0 + 70.0, x0 + 90.0, y1 - 35.8, y1 - 20.3, zt_, zt_ + 16.0), SHELL),            # USB-A x 2 (stacked)
                           (box(x0 + 74.7, x0 + 89.0, CY0 + 0.5, CY0 + 17.5, zt_, zt_ + 6.5), SHELL),            # HDMI
                           (box(x0 + 6.6, x0 + 29.6, CY0 + 0.5, CY0 + 6.0, zt_, zt_ + 2.5), CONN_W),             # CAM0
                           (box(x0 + 36.4, x0 + 58.6, CY0 + 0.5, CY0 + 6.0, zt_, zt_ + 2.5), CONN_W),            # CAM1
                           (box(x0 + 68.6, x0 + 73.2, CY0, CY0 + 9.0, zt_, zt_ + 3.5), BLACK),                   # slide switch
                           (box(x0 + 6.6, x0 + 58.7, y1 - 5.5, y1 - 0.5, zt_, zt_ + 2.5), BLACK)), BOARD_BLUE, group="head")   # header base
    add("hdr40_pins", merge(*[cyl(hdr40_pin(n) - [0, 0, 6.0], hdr40_pin(n), 0.32, 4) for n in range(1, 41)]), GOLD, group="head")
    cm = (x0 + 7.8, x0 + 64.2, y1 - 47.3, y1 - 7.0)
    add("cm4", box(cm[0], cm[1], cm[2], cm[3], zt_ + 3.0, zt_ + 4.4), PCB_LIGHT, group="head")
    # the photo reads upright when the 40-pin header is at the top and the RJ45 at the right (Waveshare's own pictures of
    # the board with a CM4 on it; the two connectors under the module let it go on only one way)
    zf_ = zt_ + 4.4 + 0.06
    photo_face("cm4", "17_라즈베리파이_CM4_윗면.jpg", [(cm[0], cm[3], zf_), (cm[1], cm[3], zf_), (cm[1], cm[2], zf_), (cm[0], cm[2], zf_)])
    nx_, ny_ = 11, 8                                     # pin fins (seller photo: 55 x 40 x 5 mm, black)
    px_, py_ = (cm[1] - cm[0]) / nx_, (cm[3] - cm[2]) / ny_
    add("heatsink", merge(box(cm[0], cm[1], cm[2], cm[3], zt_ + 6.0, zt_ + 7.4),
                          *[box(cm[0] + px_ * (i + 0.22), cm[0] + px_ * (i + 0.78), cm[2] + py_ * (j + 0.22), cm[2] + py_ * (j + 0.78),
                                zt_ + 7.4, zt_ + 11.0) for i in range(nx_) for j in range(ny_)]),
        (0.14, 0.14, 0.15), group="head", spec=0.45)
    # 12-03: M.2 adapter broken at 51 mm (tail on the floor post) with the AX210 hanging under it (drawn flat, 4.2 mm socket)
    u0, mv = P.M2_U0, P.M2_V
    ya_, yb_ = y1 - mv - P.M2_W / 2.0, y1 - mv + P.M2_W / 2.0
    zt_m = FLOOR + P.M2_POST[4]
    add("ax210", painted((box(x0 + u0 - P.M2_LEN, x0 + u0, ya_, yb_, zt_m, zt_m + 0.8), (0.09, 0.09, 0.10)),      # adapter (black board)
                         (box(x0 + u0 - 42.0, x0 + u0 - 11.5, ya_ + 0.25, yb_ - 0.25, zt_m - 2.8, zt_m - 2.0), PCB),   # AX210 card
                         (box(x0 + u0 - 39.0, x0 + u0 - 14.0, ya_ + 2.0, yb_ - 2.0, zt_m - 3.6, zt_m - 2.8), SHELL)),  # its shield
        (0.09, 0.09, 0.10), group="head")
    mhf = [(x0 + u0 - 41.0, y1 - mv + sg * 4.5, FLOOR + 1.5) for sg in (1, -1)]
    pig = []
    for (mx, my, mz), (yb, dy) in zip(mhf, ((P.PIG_Y[0], 0.0), (P.PIG_Y[1], -2.0))):
        pig.append(tube([(mx, my, mz), (mx - 6, my, mz), (-30.0, -50.0 + dy, FLOOR + 1.5), (-44.0, yb, FLOOR + 2.4), (P.PIG_X + 2.0, yb, FLOOR + 2.4),
                         (P.PIG_X, yb, FLOOR + 4.0), (P.PIG_X, yb, FLOOR + 6.0)], 0.45))
    add("pigtails", merge(*pig), DARK, group="head")
    gt = P.PIG_BLOCK[4]
    psma = []
    for yb in P.PIG_Y:
        psma += sma_parts((P.PIG_X, yb, FLOOR + 6.0), (0, 0, 1), [(0.0, 4.0, 2.0), (4.0, 7.0, 4.6), (7.0, 17.0, 3.15)], 8)
        psma += sma_parts((P.PIG_X, yb, FLOOR + gt), (0, 0, 1), [(0.0, 2.5, 4.6)], 6)
    add("pig_sma", merge(*psma), GOLD, group="head", spec=0.6)
    zp = Z_PICO
    add("pico", painted((box(38, 59, 5, 56, zp, zp + 1.0), PCB_LIGHT), (box(44.5, 52.5, 4, 9.5, zp - 3.0, zp), SHELL),   # USB under (upside down)
                        (box(38.3, 40.9, 5.7, 56, zp + 1.0, zp + 3.5), BLACK), (box(56.1, 58.7, 5.7, 56, zp + 1.0, zp + 3.5), BLACK),   # header strips
                        (box(46.5, 50.5, 26, 34, zp + 1.0, zp + 1.15), (0.93, 0.93, 0.90))),             # white mark on the underside
        PCB_LIGHT, group="head")
    add("pico_pins", merge(*[cyl(pico_pin(n) - [0, 0, 6.0], pico_pin(n), 0.32, 4) for n in range(1, 41)]), GOLD, group="head")
    zt = FLOOR + 10.0
    # 12-16: no heat sink (it does not fit the cradle); the trimmer under the board at the EN/VM end (turned from below)
    add("tmc", painted((box(39.85, 60.15, 58.4, 73.6, zt, zt + 1.6), BOARD_BLACK), (box(40.6, 44.1, 61.0, 64.5, zt - 1.5, zt), SHELL),
                       (box(39.85, 60.15, 58.4, 60.9, zt + 1.6, zt + 4.1), HDR_GREEN), (box(39.85, 60.15, 71.1, 73.6, zt + 1.6, zt + 4.1), HDR_GREEN),
                       (box(46.5, 53.5, 62.5, 69.5, zt + 1.6, zt + 1.75), (0.55, 0.45, 0.20))),               # pad under the chip
        BOARD_BLACK, group="head")
    add("tmc_pins", merge(*[cyl(tmc_pin(nm) - [0, 0, 7.0], tmc_pin(nm), 0.32, 4) for nm in TMC_ROW1 + TMC_ROW2]), GOLD, group="head")
    za = Z_ADXL
    ax0, ax1, ay0, ay1 = P.ADXL_BOARD
    add("adxl", painted((box(ax0, ax1, ay0, ay1, za, za + 1.6), BOARD_BLUE),
                        (box(ax0 + 0.2, ax1 - 0.2, ay0 + 0.1, ay0 + 2.6, za + 1.6, za + 4.1), BLACK)),         # header strip (pins up)
        BOARD_BLUE, group="head")
    # 12-21: the seller photo on the top face instead of a drawn sensor and capacitor.  The picture has the header edge at
    # the bottom and GND on the left, the model has the header at y = ay0 and GND at the -x end, so the picture's top-left
    # corner is the corner beside the hole at the GND end.  The photo's two holes then fall on P.ADXL_HOLES within 0.5 mm
    # and its printed X arrow points to +x (the room), as C5 says.  The large white arrow that used to be drawn on the board
    # is gone: the photo shows the printed one (ADXL_X_ARROW, where the C5 label points).
    zq = za + 1.6 + 0.06
    photo_face("adxl", "13_ADXL345_기울기센서_윗면.jpg", [(ax0, ay1, zq), (ax1, ay1, zq), (ax1, ay0, zq), (ax0, ay0, zq)])
    add("adxl_pins", merge(*[cyl(adxl_pin(nm) - [0, 0, 7.0], adxl_pin(nm), 0.32, 4) for nm in ADXL_PINS]), GOLD, group="head")
    # potted buck (12-03: seller drawing 63 x 32 x 18 mm over the ears, body 46 mm) on two pads, N10 through the ear slots
    bcx, bcy = P.BUCK_C
    L_, W_b, H_b, Lb_, sp_ = P.BUCK
    by0 = bcy - W_b / 2.0
    zb_ = FLOOR + P.BUCK_PAD
    add("buck", painted((box(bcx - Lb_ / 2, bcx + Lb_ / 2, bcy - W_b / 2, bcy + W_b / 2, zb_, zb_ + H_b), BLACK),
                        (box(bcx - L_ / 2, bcx - Lb_ / 2, bcy - 7, bcy + 7, zb_, zb_ + P.BUCK_EAR_T), BLACK),
                        (box(bcx + Lb_ / 2, bcx + L_ / 2, bcy - 7, bcy + 7, zb_, zb_ + P.BUCK_EAR_T), BLACK),
                        (box(bcx - 17, bcx + 17, bcy - 9, bcy + 9, zb_ + H_b, zb_ + H_b + 0.15), (0.80, 0.80, 0.78))),   # its label
        BLACK, group="head")
    for w, (wx, wy, sg) in P.WAGO_POS.items():           # 12-21: clear body, orange levers (seller photo of the 221-415)
        add(f"wago_{w}", painted((box(wx, wx + WAGO_W, wy, wy + WAGO_D, FLOOR, FLOOR + WAGO_H - 2.0), WAGO),
                                 *[(box(wx + 0.6 + 6.0 * k, wx + 5.4 + 6.0 * k, wy + 1.0, wy + WAGO_D - 1.0, FLOOR + WAGO_H - 2.0,
                                        FLOOR + WAGO_H), ORANGE_W) for k in range(5)]),
            WAGO, group="head")
    cap0 = cap_axis()                                   # 12-16: C1 lies in front of the facing end ports of WAGO A and B
    add("cap", cyl(cap0, cap0 + [0, CAP_L, 0], CAP_R, 20), (0.10, 0.12, 0.22), group="head")
    add("cap_stripe", box(cap0[0] + CAP_R - 0.3, cap0[0] + CAP_R + 0.12, cap0[1] + 0.8, cap0[1] + CAP_L - 0.8, cap0[2] - 1.3,
                          cap0[2] + 1.3), (0.80, 0.82, 0.88), group="head")    # the - stripe, on the side of the - leg (WAGO B)
    # Wilkinson splitters in the guide rails under the lid (12-02 night), board 65 x 36 mm, 3 SMA
    wk = []
    for i, ((ya, yb), (sx0, sx1)) in enumerate(zip(P.SPLIT_Y, P.SPLIT_XS)):
        zs_ = P.SPLIT_Z
        ym = (ya + yb) / 2.0
        it = add(f"wilk{i + 1}", painted((box(sx0, sx1, ya, yb, zs_ - 0.8, zs_ + 0.8), BOARD_CREAM),      # 12-21: cream board, gold SMA
                                         (cyl((sx1 - 2, ym, zs_), (sx1 + 9, ym, zs_), 3.1, 10), GOLD),
                                         (cyl((sx0 + 2, ya + 9, zs_), (sx0 - 9, ya + 9, zs_), 3.1, 10), GOLD),
                                         (cyl((sx0 + 2, yb - 9, zs_), (sx0 - 9, yb - 9, zs_), 3.1, 10), GOLD)),
                 BOARD_CREAM, group="head")
        wk.append(it)
        # 12-21: the seller photo of the side with the traces, on the face that looks down into the box (the face D5 shows
        # when the lid is held upside down).  No document says which face of the board looks down: this is how the picture
        # draws it (the raised slab that stood for the traces on the other face is gone).  One-port end at +x as in D5; seen
        # from below the picture is not mirrored (its top edge is at -y).
        zq = zs_ - 0.8 - 0.06
        photo_face(f"wilk{i + 1}", "03_윌킨슨_2분배기_선로면.jpg", [(sx0, ya, zq), (sx1, ya, zq), (sx1, yb, zq), (sx0, yb, zq)])
    w1y, w2y = P.SPLIT_Y[0], P.SPLIT_Y[1]
    (x10, x11), (x20, x21) = P.SPLIT_XS
    zs_ = P.SPLIT_Z
    add("wilk1_adp", merge(*sma_parts((x11, (w1y[0] + w1y[1]) / 2, zs_), (1, 0, 0),
                                      [P.SMA_ADP_HEX, P.SMA_ADP_BACK, (P.SMA_UFL[0], P.SMA_UFL[1], 1.0)], 6)), GOLD, group="head", spec=0.6)
    # 12-03: 6 dB attenuator 2 back on the W2 sum port (W2 moved 5 mm toward -x so that it and its plug clear the wall)
    pw2 = (x21, (w2y[0] + w2y[1]) / 2, zs_)
    add("att2", merge(*sma_parts(pw2, (1, 0, 0), [P.ATT_HEX], 6), *sma_parts(pw2, (1, 0, 0), [P.ATT_BODY])),
        STEEL, group="head", spec=0.6)
    zs = Z_SHELF
    zm = zs + 0.8
    ports = sp_ports()
    xb0, xb1 = P.SP_X
    sp = [box(xb0, xb1, -P.SP_Y, P.SP_Y, zs, zs + 1.6), box(P.SP_HDR_X - 2.55, P.SP_HDR_X + 2.55, -10.3, 9.3, zs + 1.6, zs + 4.1),
          box(xb1 - XH_IN - XH_D, xb1 - XH_IN, XH_Y - XH_W / 2, XH_Y + XH_W / 2, zs + 1.6, zs + 1.6 + XH_H),
          box(xb1 - XH_IN - 0.4, xb1 - XH_IN + 0.05, XH_Y - 2.8, XH_Y + 2.8, zs + 1.6 + 0.9, zs + 1.6 + XH_H - 0.9)]
    sma = []
    for (p, d) in ports + [((xb1, 0.0), (1.0, 0.0))]:
        sma += sma_parts((p[0], p[1], zm), (d[0], d[1], 0.0), [(-2.0, P.SMA_JACK[1], P.SMA_JACK[2])], 10)
    add("sp16t", painted((sp[0], PCB_LIGHT), (sp[1], BLACK), (sp[2], CONN_W), (sp[3], DARK)), PCB_LIGHT,
        group="head")                                          # header base, XH socket and its mouth (it opens toward +x)
    add("sp16t_sma", merge(*sma), GOLD, group="head", spec=0.6)
    add("sp_pins", merge(*[cyl(sp_pin(r, s) - [0, 0, 6.0], sp_pin(r, s), 0.32, 4) for r in range(1, 9) for s in "LR"]), GOLD, group="head")
    ad = []
    for (p, d) in ports:
        pp, dd = (p[0], p[1], zm), (d[0], d[1], 0.0)
        ad += sma_parts(pp, dd, [P.SMA_ADP_HEX], 6) + sma_parts(pp, dd, [P.SMA_ADP_BACK, (P.SMA_UFL[0], P.SMA_UFL[1], 1.0)], 10)
    add("adapters", merge(*ad), GOLD, group="head", spec=0.6)
    pc = (xb1, 0.0, zm)
    add("att1", merge(*sma_parts(pc, (1, 0, 0), [P.ATT_HEX], 6), *sma_parts(pc, (1, 0, 0), [P.ATT_BODY])), STEEL, group="head", spec=0.6)
    # SMA jumpers J1..J4, right-angle plugs at both ends (12-03): W1 -> pigtail A (holder), W1 -> W2,
    # attenuator 1 (SP16T common) -> W2, attenuator 2 (W2 sum) -> pigtail B (holder)
    ra = (3.5, 11.5, 4.6)

    def ra_plug(p0, d, h, at=7.5, length=10.0):
        p0, d, h = np.asarray(p0, float), np.asarray(d, float), np.asarray(h, float)
        c = p0 + d * at
        return sma_parts(p0, d, [ra], 6) + [cyl(c, c + h * length, 3.2, 10)], c + h * length
    plugs, plug_att, plugs_pig, ends = [], [], [], {}

    def omega(e1, e2, length, side=(1.0, 0.0, 0.0), dip=7.0, n=10):
        """A cable of the given length between two plugs that face each other: four equal arcs (the shape hardware/cad/check_part_geometry.py
        uses for its bend-radius estimate), bulging toward `side` and lying `dip` mm lower than the plugs."""
        e1, e2 = np.asarray(e1, float), np.asarray(e2, float)
        span = float(np.linalg.norm(e2 - e1))
        lo, hi = 1e-3, math.pi - 1e-3
        for _ in range(60):
            mid = (lo + hi) / 2.0
            lo, hi = (mid, hi) if math.sin(mid) / mid > span / length else (lo, mid)
        a, r = lo, length / (4.0 * lo)
        u = (e2 - e1) / span
        v = np.asarray(side, float) - np.dot(side, u) * u
        v = v / np.linalg.norm(v)
        pts, pos, hd = [], np.zeros(2), 0.0                 # (along u, along v), heading from u toward v
        for sign in (1, -1, -1, 1):
            for _ in range(n):
                h2 = hd + sign * a / n
                pos = pos + r * sign * np.array([math.sin(h2) - math.sin(hd), -(math.cos(h2) - math.cos(hd))])
                hd = h2
                pts.append(pos.copy())
        out = [e1]
        for q in pts[:-1]:
            w = min(1.0, min(q[0], span - q[0]) / 6.0 + abs(q[1]) / 6.0)      # leave the plugs level, then dip
            out.append(e1 + u * q[0] + v * q[1] + np.array([0.0, 0.0, -dip * w]))
        return out + [e2]
    gt = P.PIG_BLOCK[4]
    for key, p0, d, h in (("w1a", (x10, w1y[1] - 9, zs_), (-1, 0, 0), (0, -1, 0)), ("w1b", (x10, w1y[0] + 9, zs_), (-1, 0, 0), (0, -1, 0)),
                          ("w2a", (x20, w2y[1] - 9, zs_), (-1, 0, 0), (0, 1, 0)), ("w2b", (x20, w2y[0] + 9, zs_), (-1, 0, 0), (0, -1, 0)),   # 12-12: the J2 plug on W2 faces W1
                          ("att2", (x21 + P.ATT_BODY[1] - 6.5, (w2y[0] + w2y[1]) / 2, zs_), (1, 0, 0), (0, -1, 0)),
                          ("att1", (xb1 + P.ATT_BODY[1] - 6.5, 0.0, zm), (1, 0, 0), (0, -1, 0)),     # 12-12: the J3 plug lies toward -y (it pointed up)
                          ("pigA", (P.PIG_X, P.PIG_Y[0], FLOOR + gt - 1.0), (0, 0, 1), (1, 0, 0)),
                          ("pigB", (P.PIG_X, P.PIG_Y[1], FLOOR + gt - 1.0), (0, 0, 1), (1, 0, 0))):
        parts_, e = ra_plug(p0, d, h)
        (plug_att if key == "att1" else plugs_pig if key.startswith("pig") else plugs).extend(parts_)
        ends[key] = e
    add("jplugs", merge(*plugs), GOLD, group="head", spec=0.6)            # on the splitters and attenuator 2 (lid)
    add("jplug_att1", merge(*plug_att), GOLD, group="head", spec=0.6)     # on attenuator 1 (rides on the shelf)
    add("jplugs_pig", merge(*plugs_pig), GOLD, group="head", spec=0.6)    # on the two pigtail ends (box corner)
    J = [[ends["w1b"], ends["w1b"] + [0, -6, -1], (-40, -12, -103), (-41, -40, -107), (-42, P.PIG_Y[0] + 6, -112), ends["pigA"] + [4, 0, 6], ends["pigA"]],
         omega(ends["w1a"], ends["w2a"], 150.0 - 24.0),          # J2: plugs face each other, the spare length lies in one loop
         [ends["att1"], ends["att1"] + [0, -6, 0.5], (50, -24, -110.5), (40, -40, -109), (20, -56, -108.5), (-10, -62, -108), (-38, -64, -106),
          (-46, -62, -103), ends["w2b"] + [0, -5, 0], ends["w2b"]],
         [ends["att2"], ends["att2"] + [0, -6, -2], (50, -64, -100), (0, -67, -104), (-38, -70, -112), ends["pigB"] + [4, 0, 6], ends["pigB"]]]
    for i, pts in enumerate(J):
        add_wire(f"jumper{i + 1}", pts, WIRE["cable"], r=1.3, group="head", ends=(None, None))
    # ---------- antenna cables: film -> spine in its tier plane -> bundle -> box -> SP16T port (sim layout "back2")
    node = {k: spine_x(k) for k in range(16)}
    pmap = PMAP
    for k in range(17):
        zt = 0.0 if k == 16 else P.tier_z(k)           # the cable lies on its plate (upper +40, lower -40, centre 0)
        if k == 16:
            pts = [(1.0, -5.0, 0.0), (0.0, YS, 0.0)]
        else:
            x, y = ring_pt(k, 53.0)
            pts = [(x, y, zt), (node[k], YS, zt)]
        pts += [(G[0], YS, zt), (G[0], YS, zt - 1.0), (G[0], YS, Z_TOP - 4.0), (G[0] + 0.5 * (k % 4), YS, -106.0)]
        if k < 16:
            (p, d) = ports[pmap[k]]
            tip = np.array([p[0], p[1], zs + 0.8]) + (P.SMA_UFL[1] + 0.5) * np.array([d[0], d[1], 0.0])
            pts += [(tip[0] * 0.6 + G[0] * 0.4, tip[1] * 0.6 + YS * 0.4, -106.0), tuple(tip)]
        else:
            pts += [(-40, 20, -100), (30, 26, -97), (P.SPLIT_X[1] + P.SMA_UFL[1] + 0.5, (w1y[0] + w1y[1]) / 2, zs_)]
        add_wire(f"ufl_{k:02d}", pts, WIRE["cable"], r=0.55, group="head", k=0.55, ends=(None, "ufl"))
    # ---------- dupont wires (Pico -> SP16T, TMC, ADXL), power wires, USB
    dup = []
    # 12-21: signal wires are never red, orange or black (hardware/배선표.md 0절: red = 15 V or 5 V, orange = 3.3 V, black = GND);
    # every Dupont end leaves its 14 mm housing 8 mm above the pin top, so the wire goes straight up that far
    cols = ["yellow", "green", "blue", "purple", "white", "grey", "brown"]
    up = np.array([0.0, 0.0, 9.0])
    dd = ("dupont", "dupont")
    pico_sp = [(4, 1), (5, 2), (6, 3), (7, 4), (9, 5), (10, 6), (11, 7), (12, 8), (14, 9)]
    for i, (pn, ct) in enumerate(pico_sp):
        a = pico_pin(pn)
        b = sp_pin(*SP_CTRL[ct])
        dup.append((f"dup_sp{ct}", a, b, cols[i % 7]))
    dup.append(("dup_spgnd", pico_pin(3), sp_pin(8, "L"), "black"))
    for nm, a, b, c in dup:
        mid = (a + b) / 2.0
        pts = [a, a + up, [a[0] - 4, a[1], -104.0], [mid[0], mid[1], -96.5], b + up, b]
        add_wire(nm, pts, WIRE[c], r=0.65, group="head", ends=dd)
        f = (a[1] - 26.05) / 2.54                             # 12-21: standing up in a loose fan (a row of colours), the far plug free
        park = [a, a + up, a + [-1.5, 0.5 * f, 23], a + [-3.5, 1.3 * f, 38]]
        add_wire(nm + "_park", park, WIRE[c], r=0.65, group="head", ends=dd)
    tmc_w = [("dup_en", 15, "EN", "yellow"), ("dup_step", 16, "STEP", "green"), ("dup_dir", 17, "DIR", "blue"),
             ("dup_tgnd", 18, "GND_L", "black")]
    for nm, pn, tp, c in tmc_w:
        a, b = pico_pin(pn), tmc_pin(tp)
        add_wire(nm, [a, a + up, [(a[0] + b[0]) / 2 - 3, (a[1] + b[1]) / 2, b[2] + 12.5], b + up, b], WIRE[c], 0.65, "head", ends=dd)
    a, b1, b2 = pico_pin(36), tmc_pin("VDD"), adxl_pin("VCC")
    y = a + [-4, 0, 15]
    add_wire("dup_3v3", [a, a + up, y, b1 + up, b1], WIRE["orange"], 0.65, "head", ends=dd)
    add_wire("dup_3v3b", [y, y + [-14, -2, 0], b2 + up, b2], WIRE["orange"], 0.65, "head", ends=(None, "dupont"))
    for nm, pn, ap, c in [("dup_sda", 19, "SDA", "green"), ("dup_scl", 20, "SCL", "yellow"), ("dup_agnd", 38, "GND", "black")]:
        a, b = pico_pin(pn), adxl_pin(ap)
        add_wire(nm, [a, a + up, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, a[2] + 13.5], b + up, b], WIRE[c], 0.65, "head", ends=dd)
    # U1: angled USB-A at the carrier's room-side edge -> micro-USB under the Pico (y 5 end)
    ua = np.array([CX1 + 5.0, (CY1 - 35.8 + CY1 - 20.3) / 2.0, Z_CTOP + 4.0])
    add_wire("usb_pico", [(48.5, 4.0, Z_PICO - 1.4), (48.5, -8.0, Z_PICO - 1.4), (56, -16, FLOOR + 8), (58, -26, Z_CTOP + 4.0),
                          ua + [6.0, 0, 0], ua + [6.0, 0, 0]], WIRE["black"], 1.6, "head", ends=(None, None))
    add("usb_plug_a", painted((box(ua[0], ua[0] + 11.0, ua[1] - 6.5, ua[1] + 6.5, ua[2] - 3.0, ua[2] + 3.0), BLACK),
                              (box(ua[0] - 4.0, ua[0], ua[1] - 6.0, ua[1] + 6.0, ua[2] - 2.2, ua[2] + 2.2), SHELL)), BLACK, group="head")
    add("usb_plug_micro", painted((box(44.5, 52.5, -10.0, 1.5, Z_PICO - 4.2, Z_PICO + 1.2 - 2.6), BLACK),
                                  (box(45.2, 51.8, 1.5, 4.0, Z_PICO - 3.6, Z_PICO - 1.9), SHELL)), BLACK, group="head")

    # power
    def wp(w, k):
        return wago_port(w, k)

    def we(w, k):
        return wago_entry(w, k)

    # 12-21: the power wires of the box are laid so that they do not tangle (hardware/배선표.md 2.4절 says which port, not which
    # way; these ways are a suggestion): the four buck leads lie on the floor of the alley between the WAGO row and the
    # buck, side by side without crossing; the two wires to the TMC2209 run 9 mm above them along the WAGO row and then
    # between WAGO D and the Pico; U2 runs behind the WAGO row (between it and the carrier) and comes through the gap
    # between WAGO B and C.  fz(x, y, dz): a point dz above the floor
    def fz(x, y, dz):
        return np.array([x, y, FLOOR + dz])

    def into(w, k):                  # the last two points of a wire that ends in port k of WAGO w (it enters level)
        e = we(w, k)
        return [e + [0, 3.0 * P.WAGO_POS[w][2], 0.3], e]
    red, blk, bare = WIRE["red"], WIRE["black"], (None, "strip")
    add_wire("buck_in", [fz(bcx - 8, by0 + 0.5, 6), fz(bcx - 8.3, 25.0, 6.5), fz(-47.0, 16.0, 6.5), fz(-53.5, 9.5, 5.0)] + into("A", 1),
             red, 0.9, "head", ends=bare)
    add_wire("buck_in_g", [fz(bcx - 4, by0 + 0.5, 6), fz(-35.0, 26.0, 8.5), fz(-29.5, 25.0, 10.0), fz(-24.5, 19.0, 9.0),
                           fz(-21.0, 10.5, 5.5)] + into("B", 1), blk, 0.9, "head", ends=bare)
    add_wire("buck_out", [fz(bcx + 4, by0 + 0.5, 6), fz(-26.6, 26.0, 5.0), fz(-20.0, 22.5, 4.5), fz(-2.0, 19.5, 4.5), fz(4.5, 15.5, 4.5),
                          fz(6.1, 9.5, 4.0)] + into("C", 0), red, 0.9, "head", ends=bare)
    add_wire("buck_out_g", [fz(bcx + 8, by0 + 0.5, 6), fz(-22.5, 26.2, 5.5), fz(-12.0, 24.0, 5.0), fz(1.0, 22.8, 4.5), fz(5.5, 22.6, 4.0)]
             + into("D", 0), blk, 0.9, "head", ends=bare)
    bv, bg = tmc_pin("VM"), tmc_pin("GND_M")
    e = we("A", 2)
    add_wire("pw_vm", [e, e + [0, 3, 0.5], fz(-45.5, 11.0, 9.0), fz(-38.0, 13.8, 12.5), fz(-10.0, 13.8, 12.5), fz(22.0, 13.8, 12.5),
                       fz(32.3, 14.8, 12.5), fz(35.2, 19.5, 12.0), fz(35.2, 42.0, 12.0), fz(35.8, 53.0, 15.0), fz(37.8, 58.6, 24.0),
                       bv + up, bv], red, 0.7, "head", ends=("strip", "dupont"))
    e = we("B", 2)
    add_wire("pw_vmg", [e, e + [0, 3, 0.5], fz(-13.0, 9.8, 8.5), fz(-7.0, 11.0, 12.5), fz(22.0, 11.0, 12.5), fz(33.8, 11.8, 12.5),
                        fz(36.9, 16.0, 12.0), fz(36.9, 42.0, 12.0), fz(37.3, 51.0, 14.5), fz(40.0, 56.0, 23.0), bg + up, bg],
             blk, 0.7, "head", ends=("strip", "dupont"))
    # U2: USB-C power cable from the carrier's USB-C (back wall end) to WAGO C / D
    uc = np.array([CX0 - 2.0, CY1 - 10.75, Z_CTOP + 1.6])
    add("usbc_plug", painted((box(uc[0] - 16.0, uc[0] - 5.0, uc[1] - 5.0, uc[1] + 5.0, uc[2] - 3.4, uc[2] + 3.4), BLACK),
                             (box(uc[0] - 5.0, uc[0] + 1.5, uc[1] - 4.2, uc[1] + 4.2, uc[2] - 1.3, uc[2] + 1.3), STEEL)),
        BLACK, group="head")
    u2_way = [uc + [-16.0, -0.8, 0], fz(-59.8, -28.8, 11.5), fz(-60.6, -23.0, 9.0), fz(-57.0, -17.4, 7.4), fz(-30.0, -17.2, 7.4),
              fz(-4.0, -17.2, 7.4), fz(0.7, -16.2, 7.3), fz(1.7, -12.5, 7.2), fz(1.7, 1.5, 7.2), fz(2.3, 7.2, 7.6)]
    add_wire("pw_usbc", u2_way + [fz(6.8, 10.4, 8.4), fz(10.9, 9.6, 6.8)] + into("C", 1), red, 0.8, "head", ends=bare)
    # 12-22 (circuit design review): the two red 5 V wires to the boards, U2(+) and X1(+), go into WAGO C only after the buck
    # output has been measured in the first power test (C15).  Until then their stripped ends are wrapped in masking tape
    # and stand up beside the +x edge of the shelf, one on each side of the place of attenuator 1 (y -4..4, C11), clear of
    # the shelf while it is lowered 3.5 mm further to +x (C10), of the Pico and of the two wires to the TMC2209.  U2(+)
    # waits as pw_usbc_park (past the ports of WAGO C, under the wire to the TMC2209 GND); X1(+) as pw_xh_loose_park while
    # its plug is parked too (C9) and as pw_xh_loose once the plug is in the XH socket (C10).  The exact places are a
    # suggestion: hardware/조립_순서.md C9 only says "taped, standing between the +x edge of the shelf and the Pico"
    add_wire("pw_usbc_park", u2_way + [fz(8.0, 8.6, 9.2), fz(20.0, 8.2, 9.6), fz(28.5, 7.6, 11.0), fz(32.8, 7.0, 16.0), fz(34.4, 7.4, 27.0),
                                       fz(34.6, 7.5, 38.0)], red, 0.8, "head", ends=(None, "tape"))
    add_wire("pw_usbcg", [uc + [-16.0, 0.8, 0], fz(-59.0, -26.8, 10.5), fz(-59.3, -22.5, 7.5), fz(-56.0, -17.4, 5.6), fz(-30.0, -17.2, 5.6),
                          fz(-4.0, -17.2, 5.6), fz(0.7, -16.2, 5.6), fz(1.7, -12.5, 5.6), fz(1.7, 1.5, 5.6), fz(2.8, 8.5, 7.6),
                          fz(7.6, 13.6, 9.0), fz(11.6, 18.2, 8.0), fz(13.0, 22.5, 5.0)] + into("D", 1), blk, 0.8, "head", ends=bare)
    # 12-16: C1's legs in their sleeves (1.6 mm, from the leftover black 22 AWG wire) from the can straight into the facing
    # end ports: + to WAGO A port 4 (B-side end), - (stripe) to WAGO B port 0 (A-side end)
    for nm, sg, (w, k) in zip(("pw_cap", "pw_capg"), (-1.0, 1.0), CAP_PORTS):
        e = we(w, k)
        lx = cap0[0] + sg * CAP_PITCH / 2.0
        add_wire(nm, [(lx, cap0[1] + 0.5, cap0[2]), (lx, cap0[1] - 1.5, cap0[2]), (e[0], e[1] + 1.5, e[2]), e], WIRE["black"], 0.8, "head",
                 k=0.5, ends=bare)
    # 12-22: X1 to the XH socket of the SP16T at its seller-photo place (XH_Y): the red wire turns back over WAGO C (its
    # ports face +y), the black one comes straight from WAGO D; both pass under the two wires to the TMC2209 and under
    # attenuator 1, climb beside the +x edge of the shelf (clear of the shelf while it is lowered 3.5 mm further to +x, C10)
    # over the tall sockets of the CM4 board, and the plug goes in sideways, toward -x
    xz = zs + 1.6 + XH_AXIS
    xm = P.SP_X[1] - XH_IN                                     # mouth of the socket
    for nm, w, k, c, low, up, park in [
            ("pw_xh", "C", 3, "red", [fz(24.3, 10.2, 7.5), fz(24.9, 7.4, 11.4), fz(26.5, 0.0, 13.2), fz(29.5, -8.0, 18.2)],
             [(31.5, -14.5, -116.0), (31.8, -22.0, xz - 2.4), (29.3, -26.3, xz - 0.2)],
             [(31.5, -14.5, -116.0), (32.2, -20.5, -110.0), (33.4, -23.5, -103.5)]),
            ("pw_xhg", "D", 3, "black", [fz(25.6, 18.0, 4.3), fz(26.6, 12.0, 5.1), fz(27.7, 5.0, 9.2), fz(28.6, -1.0, 12.7), fz(31.3, -8.5, 18.2)],
             [(33.2, -14.5, -116.0), (33.6, -23.0, xz - 2.4), (30.6, -29.2, xz - 0.2)],
             [(33.2, -14.5, -116.0), (34.2, -20.0, -110.0), (35.6, -22.5, -103.5)])]:
        e = we(w, k)
        sg = P.WAGO_POS[w][2]
        low = [e, e + [0, 3 * sg, 0.3]] + low
        y = XH_PIN[nm]
        add_wire(nm, low + up + [(xm + 3.5, y, xz), (xm - 2.5, y, xz)], WIRE[c], 0.7, "head", ends=("strip", "xh"))
        add_wire(nm + "_park", low + park, WIRE[c], 0.7, "head", ends=("strip", "xh"))
        if nm == "pw_xh":                        # 12-22: its WAGO end waits, taped (see pw_usbc_park): it leaves the way of
            # the pair at the shelf edge, crosses over X1(-) and stands up on the -y side of the place of attenuator 1
            wait = [fz(35.6, -8.4, 38.0), fz(35.5, -8.8, 31.0), fz(34.7, -10.2, 28.4), fz(33.1, -12.2, 27.6)]
            add_wire(nm + "_loose", wait + up + [(xm + 3.5, y, xz), (xm - 2.5, y, xz)], WIRE[c], 0.7, "head", ends=("tape", "xh"))
            add_wire(nm + "_loose_park", wait + park, WIRE[c], 0.7, "head", ends=("tape", "xh"))
    # wires that cross the axis: inside the box (head) and in the base (static). 12-16: they leave the hollow trunnion
    # downward through the slot in its underside, inside the bearing (printed_parts.WIRE_SLOT_Y), straight into the tower
    # groove (before, the drawing took them out past the end of the trunnion, through the place of the groove cover B8)
    out_end = np.array([0.0, -86.5, ZP - 11.0])

    def cross(e, dx):                # 12-21: up and back over its own WAGO (in front of the two wires to the TMC2209)
        return [e, e + [0, 3, 0.3], e + [0.1, 4.3, 4.5], e + [1.5, 2.4, 9.5], [dx, -14, -115.5], [dx, -60, -115.5],
                [dx, -78, ZP - 1.0 + 0.3 * dx], [dx * 0.4, -84.5, ZP - 3.5], out_end + [dx * 0.3, 0, 0]]
    add_wire("x9v", cross(we("A", 0), -2.0), WIRE["red"], 0.9, "head", ends=("strip", None))
    add_wire("xgnd", cross(we("B", 3), 2.0), WIRE["black"], 0.9, "head", ends=("strip", None))      # 12-16: port 0 is the capacitor's (C1 -)
    mcol = ["black", "green", "red", "blue"]
    for i, pn in enumerate(["2B", "2A", "1A", "1B"]):
        a = tmc_pin(pn)
        add_wire(f"xmot{i}", [a, a + [0, 0, 6], [48, 50, -116], [-1.5 + i, -40, -116.5], [-1.5 + i, -78, ZP + 1.5 - i],
                              [-1 + 0.6 * i, -84.5, ZP - 3.5], out_end + [-1 + 0.6 * i, 0, 0.5]], WIRE[mcol[i]], 0.55, "head",
                 ends=(None, None))
    # 12-21: the 4-pin plug of the motor cable sits on 2B 2A 1A 1B (it was drawn two pins to the side, over VM and GND)
    # ... and four dark windows near its open end (where the latches of the pins show), so that the white housing is told
    # from the white printed parts
    mx, mzb, win = [tmc_pin(pn)[0] for pn in ("2B", "2A", "1A", "1B")], tmc_pin("2B")[2] - 6.0, (0.24, 0.24, 0.27)
    add("motor_plug_tmc", painted((box(mx[0] - 1.4, mx[3] + 1.4, 58.3, 61.0, mzb, mzb + 14.0), WHITE_PLA),
                                  *[(box(x - 0.65, x + 0.65, y0, y0 + 0.06, mzb + 2.0, mzb + 5.5), win) for x in mx for y0 in (58.24, 61.0)]),
        WHITE_PLA, group="head")
    # 12-21: C14 lays the motor cable out through the hollow shaft, but its plug goes onto the TMC2209 only after the first
    # power test (C15).  Until then the plug lies flat on the +y end of the shelf plate, 12 mm beside the TMC2209 (not on the
    # pins), and the four wires end in it (name_loose): from the plug they turn back over the Pico and take the same way to
    # the shaft.  C15 takes these away and shows the wires and the plug on the pins.
    lx0, lx1, ly0, lz0 = P.SH_X[1] - 13.5, P.SH_X[1] + 0.5, 54.8, P.SH_Z1
    for i in range(4):
        e = np.array([lx1, ly0 + 1.4 + 2.54 * i, lz0 + 1.35])
        add_wire(f"xmot{i}_loose", [e - [6.0, 0, 0], e, e + [6.0, -0.5, 0.2], [42.5 + 0.6 * i, 57.0 - 0.8 * i, -115.3],
                                    [47.5 + 0.4 * i, 50.5, -115.8], [43.0, 43.0 - 0.6 * i, -116.0], [-1.5 + i, -40, -116.5],
                                    [-1.5 + i, -78, ZP + 1.5 - i], [-1 + 0.6 * i, -84.5, ZP - 3.5], out_end + [-1 + 0.6 * i, 0, 0.5]],
                 WIRE[mcol[i]], 0.55, "head", ends=(None, None))
    add("motor_plug_tmc_loose", painted((box(lx0, lx1, ly0, ly0 + 10.4, lz0, lz0 + 2.7), WHITE_PLA),
                                        *[(box(lx0 + 2.0, lx0 + 5.5, ly0 + 1.4 + 2.54 * i - 0.65, ly0 + 1.4 + 2.54 * i + 0.65,
                                               lz0 + 2.7, lz0 + 2.76), win) for i in range(4)]),
        WHITE_PLA, group="head")
    add_wire("tie_bundle", [(-48, -16, -100), (-41, -16, -100), (-41, -6, -100), (-48, -6, -100), (-48, -16, -100)], WHITE_PLA, 0.6, "head")
    # base: 12-16 each of the 6 wires is drawn in parts, so that the steps can lay them one part at a time (E/F order of
    # hardware/조립_순서.md): name = groove part (from the trunnion slot down the tower groove, along the run, into the
    # drop slot of the deck, F4), name_lo = loose part while the head stands on the table in front of the base (F1-F3),
    # name_drop = through the drop hole of the deck into the front strip (F1), name_tail = along the front strip to its
    # end (F2), bmot*_end = the motor cable's last part up the motor cavity to the motor (F6)
    zf0 = P.PL_Z0 + P.PL_FLOOR                         # wires run inside the tray's front strip, under the deck
    hx, hz = HEAD_FRONT
    sx0 = P.PL_X - P.PL_WALL - 21.0

    # the 6 wires side by side: x in the tower groove and the drop slot (gx), place (y, z) in the run (2 rows of 3, between
    # the plugs of the groove cover B8 at y -89.5 and the inner wall at y -84)
    gx = {"b9v": -3.4, "bgnd": -1.5, "bmot0": 0.0, "bmot1": 1.2, "bmot2": 2.4, "bmot3": 3.6}
    run = {"b9v": (-88.5, -161.0), "bgnd": (-86.6, -161.0), "bmot0": (-84.7, -161.2), "bmot1": (-88.7, -158.9),
           "bmot2": (-87.3, -158.9), "bmot3": (-85.9, -158.9)}
    hy, hz0 = DECK_HINGE[1], DECK_HINGE[2]               # centre of the drop hole in the deck plate
    slant = np.array([0.0, math.sin(math.radians(50.0)), -math.cos(math.radians(50.0))])   # 50 deg from vertical: the wire
    # passes the hole on this line, so it goes through the hole both with the deck flat and with the deck stood up (F2, F3)
    zt = P.PL_Z0 + 23.0                                # under the hole: above the USB-C cable P1 and the PD trigger

    def groove(nm, dx):
        ry, rz = run[nm]
        return [out_end + [dx, 0, 0], (dx, -87.5, -150), (dx, ry, rz), (50 + dx, ry, rz), (50 + dx, -87.5, P.DECK_Z1 + 6.0),
                (50 + dx, hy, hz0)]

    def loose(dx):
        h = np.array([50 + dx, hy, hz0])
        return [out_end + [hx + 0.3 * dx, 0, hz], (hx - 4 + dx, -93.0, ZP - 21.0 + hz), (hx - 30, -101 + 0.6 * dx, P.PL_Z0 - 6.0),
                (88, -101 + 0.6 * dx, P.PL_Z0 - 4.0), (50 + dx, -101 + 0.6 * dx, P.DECK_Z1 - 18.0), (50 + dx, -98.5, P.DECK_Z1 + 5.0),
                h - 6.0 * slant, h]

    def drop(dx):
        h = np.array([50 + dx, hy, hz0])
        return [h, h + 5.0 * slant, (47 + dx, -84, zt)]

    def base_wire(name, tail, color, r, end=None):
        dx = gx[name]
        add_wire(name, groove(name, dx), color, r, k=0.25, ends=(None, None))     # in the printed groove: straight runs
        add_wire(name + "_lo", loose(dx), color, r, ends=(None, None))
        add_wire(name + "_drop", drop(dx), color, r, k=0.4, ends=(None, None))
        add_wire(name + "_tail", [(47 + dx, -84, zt)] + tail, color, r, k=0.5, ends=(None, end))
    # in the front strip: P2 (red) over the PD trigger to WAGO E (221-412 in its pocket, entries toward -y; it comes down
    # between the wall-bracket peg boss and WAGO E); switch lead A joins it there, switch lead B goes to the PD trigger +
    # screw; P3 (black) to the PD trigger - screw; the motor cable on the room side of the strip, past the bay end wall to
    # the motor end of the tray (12-16: laid so that no wire passes through a part)
    e_port = [np.array([P.WAGO_E[0] + 3.3 + 6.5 * k, P.WAGO_E[2] - 0.5, zf0 + 3.5]) for k in range(2)]
    pdp = np.array([P.PD_C[0], P.PD_ROOM[3] - 4.0, zf0 + 10.0])    # PD trigger output screw terminal (+ / -), 12-03: +y end
    pd_in = [pdp + [k, 4.4, 0] for k in (-1.5, 1.5)]               # where the wires enter it (its +y face)
    sw_a, sw_b = (sx0 - 1.0, P.SW_Y + 2.6, P.SW_Z + 4.0), (sx0 - 1.0, P.SW_Y - 2.6, P.SW_Z - 4.0)
    base_wire("b9v", [(44, -60, zf0 + 18.5), (44, 60, zf0 + 16.5), e_port[0] + [0, -1, 9], e_port[0] + [0, -1, 2.5], e_port[0]],
              WIRE["red"], 0.9, "strip")
    add_wire("bsw_a", [e_port[1], e_port[1] + [0, -1, 2.5], e_port[1] + [0, -1, 11], (52.8, 96, zf0 + 14.5), (55.6, 105, zf0 + 19.5), sw_a],
             WIRE["red"], 0.8, k=0.5, ends=("strip", None))
    add_wire("b9v_sw", [sw_b, (51, 98, zf0 + 17.5), (50.5, 66, zf0 + 18), (50.5, -8, zf0 + 18), (48, -13, zf0 + 16), pd_in[0] + [0, 3, 1.5],
                        pd_in[0]], WIRE["red"], 0.8, k=0.5, ends=(None, "strip"))
    base_wire("bgnd", [(46, -52, zf0 + 16.5), (46, -30, zf0 + 15.5), (51, -13, zf0 + 15.5), pd_in[1] + [0, 3, 1.5], pd_in[1]],
              WIRE["black"], 0.9, "strip")
    # 12-19 night: the motor cable on the floor, its slack coiled round TIE_COIL, tied there and at TIE_P4 (motor_tails)
    p4_wires, p4_ties = motor_tails(zf0, zt)
    for i in range(4):
        mx = -1.5 + i
        base_wire(f"bmot{i}", [tuple(q) for q in p4_wires[i]], WIRE[mcol[i]], 0.55)
        add_wire(f"bmot{i}_end", [(2 * mx, 139.5, P.DECK_Z0 - 6.0), (2 * mx, 140.2, -201.0), (2 * mx, 137.9, -196.0)], WIRE[mcol[i]], 0.55,
                 k=0.5, ends=(None, "jst"))
    for nm, pts in p4_ties.items():
        add_wire(nm, pts, WHITE_PLA, 0.6)
    # ---------- base: PD trigger, power bank, motor + gearbox, feet, AR markers
    zf = zf0
    px0, px1, py0, py1 = P.PD_ROOM                    # 12-03: 11 x 28 mm board between two walls, USB-C toward the door end
    add("pdtrig", painted((box(px0 + 0.5, px1 - 0.5, py0 + 0.5, py1 - 0.5, zf + 1.5, zf + 3.1), BOARD_BLUE),
                          (box(px0 + 1.0, px1 - 1.0, py0, py0 + 7.5, zf + 3.1, zf + 6.3), SHELL),                # USB-C (door end)
                          (box(px0 + 1.0, px1 - 1.0, py1 - 8.0, py1 - 0.5, zf + 3.1, zf + 13.1), (0.18, 0.58, 0.28))),   # green screw terminal
        BOARD_BLUE)
    add("dip", box(px0 + 2, px1 - 2, P.PD_C[1] - 4.5, P.PD_C[1] + 4.5, zf + 3.1, zf + 6.6), (0.85, 0.15, 0.20))
    add_wire("tie_pd", [(px0 - 2.3, P.PD_TIE_Y, zf - 0.8), (px0 - 2.3, P.PD_TIE_Y, zf + 7.2), (px1 + 2.3, P.PD_TIE_Y, zf + 7.2),
                        (px1 + 2.3, P.PD_TIE_Y, zf - 0.8), (px0 - 2.3, P.PD_TIE_Y, zf - 0.8)], WHITE_PLA, 0.7)
    add("wago_E", painted((box(P.WAGO_E[0], P.WAGO_E[1], P.WAGO_E[2], P.WAGO_E[3], zf, zf + 6.4), WAGO),
                          *[(box(P.WAGO_E[0] + 0.6 + 6.5 * k, P.WAGO_E[0] + 6.0 + 6.5 * k, P.WAGO_E[2] + 1.0, P.WAGO_E[3] - 1.0,
                                 zf + 6.4, zf + 8.4), ORANGE_W) for k in range(2)]), WAGO)
    xs, ys, zs = P.PL_X, P.SW_Y, P.SW_Z
    add("pswitch", merge(box(xs - 0.2, xs + 2.0, ys - 7.5, ys + 7.5, zs - 10.5, zs + 10.5),
                         box(xs + 2.0, xs + 5.5, ys - 5.5, ys + 5.5, zs - 1.0, zs + 8.5),
                         box(xs - P.PL_WALL - 13.0, xs - P.PL_WALL, ys - 6.2, ys + 6.2, zs - 9.5, zs + 9.5)), BLACK)
    add("pswitch_tabs", merge(box(xs - P.PL_WALL - 21.0, xs - P.PL_WALL - 13.0, ys - 3.0, ys - 2.2, zs - 6.5, zs - 1.5),
                              box(xs - P.PL_WALL - 21.0, xs - P.PL_WALL - 13.0, ys + 2.2, ys + 3.0, zs + 1.5, zs + 6.5)), GOLD)
    by0_ = P.BANK_Y0
    add("usbc_cable", merge(box(P.PD_C[0] - 4.5, P.PD_C[0] + 4.5, py0 - 24.0, py0 + 0.5, zf + 2.4, zf + 7.2),     # straight plug
                            tube([(P.PD_C[0], py0 - 24.0, zf + 4.8), (P.PD_C[0], py0 - 30.0, zf + 6.0), (46, -82, zf + 8),
                                  (40, -86, zf + 9), (0, -88, zf + 12), (-8, by0_ - 6, zf + 14), (0, by0_ - 1.5, zf + 14)], 1.6)),
        WIRE["black"])
    add("bank", box(-P.BANK[0] / 2, P.BANK[0] / 2, by0_, by0_ + P.BANK[1], zf, zf + P.BANK[2]), (0.10, 0.10, 0.11), spec=0.4)
    # the seller photo of its front face on the top face: the end with the sockets (the photo's top) is the door end, where P1
    # is plugged.  Which face lies up in the bay is free; the picture only shows what the part looks like
    zb2 = zf + P.BANK[2] + 0.5
    photo_face("bank", "21_보조배터리_20000mAh_윗면.jpg", [(P.BANK[0] / 2, by0_, zb2), (-P.BANK[0] / 2, by0_, zb2),
                                                    (-P.BANK[0] / 2, by0_ + P.BANK[1], zb2), (P.BANK[0] / 2, by0_ + P.BANK[1], zb2)])
    add("bank_label", box(-20, 20, by0_ + 30, by0_ + 80, zf + P.BANK[2], zf + P.BANK[2] + 0.2), (0.35, 0.65, 0.95))
    gb = merge(box(-20, 20, P.GB_PLANE, P.GB_PLANE + 30.8, P.GB_BOT, P.GB_TOP),
               box(-12, 12, P.GB_PLANE - 2.6, P.GB_PLANE, ZP - 23.0, ZP + 6.0))
    add("gearbox", gb, (0.70, 0.72, 0.75), group="drive", spec=0.5)
    add("dshaft", merge(cyl((0, P.GB_PLANE - 2.6, ZP), (0, 79.5, ZP), 4.0, 20)), STEEL, group="drive", spec=0.7)
    add("motor", merge(box(-21, 21, 88.9, 130.9, P.GB_BOT - 48.0, P.GB_BOT - 8.0),
                       box(-21, 21, 88.9, 130.9, P.GB_BOT - 8.0, P.GB_BOT), box(-8, 8, 130.9, 137.4, -200.5, -191.5)), DARK, group="drive")   # connector on the +y face (cavity to y 141)
    add("motor_caps", merge(box(-21.2, 21.2, 88.7, 131.1, P.GB_BOT - 48.0, P.GB_BOT - 44.0),
                            box(-21.2, 21.2, 88.7, 131.1, P.GB_BOT - 8.0, P.GB_BOT - 4.0)), STEEL, group="drive", spec=0.5)
    feet = []
    for (x, y) in FEET:                                                      # rubber "radio" feet 18 x 10 mm
        feet.append(cyl((x, y, P.PL_Z0 - 10.0), (x, y, P.PL_Z0), 9.0, 24))
    add("feet", merge(*feet), BLACK)
    for i, mid in enumerate((10, 11)):                                       # AR marker cards in their holders
        y = P.MARK_Y[i]
        h = P.MARK_CARD / 2.0
        xc = P.PL_X + 0.3
        cells = marker_cells(mid)
        blk = []
        s_ = 18.0 / 6.0
        for r_ in range(6):
            for c_ in range(6):
                if cells[r_, c_]:
                    yy0 = y - 9.0 + s_ * c_
                    zz1 = P.MARK_Z + 9.0 - s_ * r_
                    blk.append(box(xc + 0.25, xc + 0.35, yy0, yy0 + s_, zz1 - s_, zz1))
        add(f"marker_{mid}", box(xc, xc + 0.25, y - h, y + h, P.MARK_Z - h, P.MARK_Z + h), (0.99, 0.99, 0.99), spec=0.05)
        add(f"marker_{mid}_ink", merge(*blk), (0.05, 0.05, 0.06), spec=0.05)
    # ---------- fasteners
    def scr(name, head, axis, length, kind, color, group="head"):
        it = add(name, screw_pd(head, axis, length, kind), color, group=group, spec=0.5)
        it.axis, it.length, it.head = unit(axis), length, np.asarray(head, float)
        return it

    def nut(name, c, axis, color, af=5.5, group="head"):
        it = add(name, hexnut(c, axis, af), color, group=group, spec=0.5)
        it.axis, it.length, it.head = unit(axis), 0.0, np.asarray(c, float)
        return it

    for i, (x, y) in enumerate(CORNERS):
        scr(f"N1_{i}", (x, y, Z_TOP), (0, 0, -1), 15.0, "pan", NYLON)
        scr(f"N1c_{i}", (x, y, Z_TOP + P.COV_SEAT), (0, 0, -1), 15.0, "pan", NYLON)      # the same screw through the cover (G2)
        nut(f"N1n_{i}", (x, y, Z_RIM - 7.8), (0, 0, 1), NYLON)
    for i, (x, y) in enumerate(SLEEVE_PTS + BUTTRESS_PTS):
        scr(f"N2_{i}", (x, y, Z_TOP + 2.5), (0, 0, -1), 10.0, "pan", NYLON)
        nut(f"N2n_{i}", (x, y, Z_RIM - 1.2), (0, 0, 1), NYLON)
    scr("N3", (-8.0, 0.0, Z_TOP - 5.5), (1, 0, 0), 20.0, "pan", NYLON)
    nut("N3n", (9.2, 0.0, Z_TOP - 5.5), (1, 0, 0), NYLON)
    for i in range(3):                                                       # N4: posts (foot, shoulder, head)
        (fx, fy), (sx_, sy_), (tx, ty) = P.post_screws(i)
        scr(f"N4f_{i}", (fx, fy, Z_RIM), (0, 0, 1), 10.0, "flat", NYLON)
        nut(f"N4fn_{i}", (fx, fy, Z_TOP + 3.9), (0, 0, 1), NYLON)
        scr(f"N4s_{i}", (sx_, sy_, P.LO_Z1), (0, 0, -1), 10.0, "flat", NYLON)
        nut(f"N4sn_{i}", (sx_, sy_, P.LO_Z0 - 3.9), (0, 0, 1), NYLON)
        scr(f"N4h_{i}", (tx, ty, P.UP_Z1), (0, 0, -1), 10.0, "flat", NYLON)
        nut(f"N4hn_{i}", (tx, ty, P.UP_Z0 - 3.9), (0, 0, 1), NYLON)
    for tier, tag in ((1, "u"), (-1, "l")):                                  # N5: twist rings
        zr = P.RING_TOP[tier]
        for i, a in enumerate(P.BOSS_A[tier]):
            x, y = P.BOSS_RAD * math.cos(math.radians(a)), P.BOSS_RAD * math.sin(math.radians(a))
            scr(f"N5{tag}_{i}", (x, y, zr - P.RING_T), (0, 0, 1), 10.0, "pan", NYLON)
            nut(f"N5{tag}n_{i}", (x, y, zr + 3.8), (0, 0, 1), NYLON)
    scr("N6", (-8.5, 0.0, P.CPIN_Z), (1, 0, 0), 20.0, "pan", NYLON)
    nut("N6n", (9.7, 0.0, P.CPIN_Z), (1, 0, 0), NYLON)
    for i, sx in enumerate((-1, 1)):                                         # N10: buck ears (12-03; N7 no longer used)
        x = P.BUCK_C[0] + sx * P.BUCK[4] / 2.0
        scr(f"N10_{i}", (x, P.BUCK_C[1], FLOOR + P.BUCK_PAD + P.BUCK_EAR_T), (0, 0, -1), 10.0, "pan", NYLON)
        nut(f"N10n_{i}", (x, P.BUCK_C[1], FLOOR + 1.2), (0, 0, 1), NYLON)
    lx0, ly = P.TMC_LUG
    scr("N8", (lx0 + 3.5, ly, FLOOR + 14.6), (0, 0, -1), 10.0, "pan", NYLON)
    nut("N8n", (lx0 + 3.5, ly, FLOOR + 6.4), (0, 0, 1), NYLON)
    for i, (x, y) in enumerate(P.ADXL_HOLES):
        scr(f"N9_{i}", (x, y, Z_ADXL + 1.6), (0, 0, -1), 6.0, "pan", NYLON)
        nut(f"N9n_{i}", (x, y, P.Z_BOT + 1.25), (0, 0, 1), NYLON)
    for i, (x, z) in enumerate(HUB_PTS):
        scr(f"S1_{i}", (x, BY + 4.0, z), (0, -1, 0), 12.0, "pan", STEEL)
        nut(f"S1n_{i}", (x, 74.5, z), (0, 1, 0), STEEL)
    scr("S2", (0.0, 85.6, ZP + 15.0), (0, 0, -1), 12.0, "pan", STEEL)              # 12-19: M3 x 12, tip on the shaft flat (3.0 mm)
    a2 = math.radians(P.HUB_S2B_DEG)                                          # 12-19: S2b, M3 x 10 from the front, tip on the round (4.0 mm)
    scr("S2b", (14.0 * math.cos(a2), 85.6, ZP + 14.0 * math.sin(a2)), (-math.cos(a2), 0, -math.sin(a2)), 10.0, "pan", STEEL)
    for i, (x, z) in enumerate(TRUN_PTS):
        scr(f"S3_{i}", (x, -BY - 3.0, z), (0, 1, 0), 10.0, "flat", STEEL)
        nut(f"S3n_{i}", (x, -BY + 3.7, z), (0, 1, 0), STEEL)
    for i, (x, y) in enumerate(CARRIER_PTS):
        scr(f"S4_{i}", (x, y, Z_CTOP), (0, 0, -1), 6.0, "pan", STEEL)
    for i, (x, y) in enumerate(PICO_PTS):
        scr(f"S5_{i}", (x, y, Z_PICO + 1.0), (0, 0, -1), 5.0, "pan", STEEL)
    for i, (x, y) in enumerate(P.BOSS_PTS):
        scr(f"S6_{i}", (x, y, P.DECK_Z1), (0, 0, -1), 12.0, "flat", STEEL, group="")
        nut(f"S6n_{i}", (x, y, P.DECK_Z0 - 7.65), (0, 0, 1), STEEL, group="")
    for i, (x, z) in enumerate(COVER_PTS):
        scr(f"S7_{i}", (x, P.COVER_Y1, z), (0, -1, 0), 12.0, "pan", STEEL, group="")
    for i, x in enumerate((-16.0, 16.0)):
        scr(f"S8_{i}", (x, YC_L, ZP + 6.0), (0, 0, -1), 20.0, "pan", STEEL, group="")
        nut(f"S8n_{i}", (x, YC_L, ZP - 8.15), (0, 0, 1), STEEL, group="")
    for i, (x, y) in enumerate(FEET):                                        # S9: rubber feet
        scr(f"S9_{i}", (x, y, P.PL_Z0 - 5.0), (0, 0, 1), 12.0, "pan", STEEL, group="")
        nut(f"S9n_{i}", (x, y, zf + 1.85), (0, 0, 1), STEEL, group="")
    # ---------- 12-19 night: what keeps the head from rattling (printed_parts: DRUM_*, PUL*, SPRING*, PLUNGER_*, gap_gauge)
    bias_items(scr)
    for n in DECK_SET:                                                       # 12-16: F2 stands the deck up about its drop hole
        it = SCENE[n]
        it.axis, it.head, it.length = np.array([1.0, 0.0, 0.0]), np.array(DECK_HINGE), 0.0
    # ---------- wall
    add("wall", box(P.WALL_X - 12.0, P.WALL_X, -160, 210, -420, 60), (0.90, 0.91, 0.93), group="wallplane", spec=0.0)
    yc = (P.PL_Y0 + P.PL_Y1) / 2.0
    dz = -P.BASE_DROP - P.BASE_DEEPER
    for i, z in enumerate((-140.0 + dz, -250.0 + dz)):
        add(f"cup_{i}", merge(cyl((P.WALL_X - 0.5, yc, z), (P.WALL_X + 9.0, yc, z), 32.0, 36),
                              cyl((P.WALL_X + 9.0, yc, z), (P.WALL_X + 20.0, yc, z), 6.0, 16)), (0.55, 0.75, 0.95), opacity=0.85,
            group="wall")
    add_wire("lanyard", [(P.WALL_X + 7, yc, -118 + dz), (P.WALL_X + 9, yc, -95), (P.WALL_X + 2, yc, -40), (P.WALL_X + 1, yc + 10, 0)],
             WIRE["blue"], 1.2, "wall", k=0.9)
    # temporary power bank + PD trigger for the first power test (C15), outside the box
    # 12-22: on the table the box stands on (z = P.Z_BOT), in a row with the left axle the wires come out of
    add("test_bank", box(TEST_BANK[0][0], TEST_BANK[1][0], TEST_BANK[0][1], TEST_BANK[1][1], TEST_BANK[0][2], TEST_BANK[1][2]), (0.20, 0.22, 0.26))
    add("test_pd", box(-10, 10, -130, -113, P.Z_BOT, P.Z_BOT + 1.6), PCB_RED)
    add_wire("test_9v", [(0, -114, P.Z_BOT + 2.0), (0, -104, -140), (0, -95, -131), out_end], WIRE["red"], 0.9, ends=(None, None))
    # ---------- 12-15: marks for the wiring steps (spine band, bundle holes) - drawn only in D7 and D10
    def frame(x0, x1, y0, y1, z, w=1.3, h=0.7):
        return merge(box(x0 - w, x1 + w, y0 - w, y0, z, z + h), box(x0 - w, x1 + w, y1, y1 + w, z, z + h),
                     box(x0 - w, x0, y0, y1, z, z + h), box(x1, x1 + w, y0, y1, z, z + h))
    hole = BUNDLE_HOLE
    for tag, k0 in (("lo", 1), ("up", 0)):
        zt = P.tier_z(k0)
        x1 = max(spine_x(k) for k in range(k0, 16, 2)) + 3.0
        add(f"guide_spine_{tag}", box(G[0] - 1.0, x1, YS - 2.6, YS + 2.6, zt - 0.95, zt - 0.4), GUIDE, opacity=0.7, group="head", spec=0.0)
        add(f"guide_hole_{tag}", frame(*hole, zt - 0.95), GUIDE, group="head", spec=0.0)
    add("guide_hole_mid", frame(*hole, -1.0), GUIDE, group="head", spec=0.0)
    add("guide_hole_lid", frame(*hole, Z_TOP), GUIDE, group="head", spec=0.0)
    gx, gy = G[0], YS                                       # the way the bundle goes down, through the holes and between the rails
    add("guide_drop_lo", box(gx - 2.4, gx + 2.4, gy - 2.4, gy + 2.4, Z_TOP - 6.0, P.tier_z(1) - 1.0), GUIDE, opacity=0.4, group="head", spec=0.0)
    add("guide_drop_up", box(gx - 2.4, gx + 2.4, gy - 2.4, gy + 2.4, P.tier_z(1) - 1.0, P.tier_z(0) - 1.0), GUIDE, opacity=0.4, group="head",
        spec=0.0)



# ---------------------------------------------------------------- step script
def cam(focal, az, el, dist):
    f = np.asarray(focal, float)
    a, e = math.radians(az), math.radians(el)
    return (f + dist * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)]), f)


def corners(lo, hi):
    """The eight corners of a box (points for fit_view)."""
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def ring(centre, r, z0, z1, n=12):
    """Points on two circles round a vertical axis: what a camera that turns round that axis has to keep in the picture."""
    return [(centre[0] + r * math.cos(2 * math.pi * i / n), centre[1] + r * math.sin(2 * math.pi * i / n), z) for i in range(n) for z in (z0, z1)]


def fit_view(pts, az, el, rect=(40, 92, 1240, 585)):
    """12-22: a view from the direction (az, el) that shows the points as large as they fit inside a rectangle of the picture
    (pixels: left, top, right, bottom = the part that the title, the lists on the right and the caption leave free).
    Before this the wide views were set by hand and the caption covered the bottom of the receiver.
    The same pinhole camera as set_cam: view angle 30 degrees, up = +z, the focal point in the middle of the picture."""
    pts = np.asarray(pts, float)
    a, e = math.radians(az), math.radians(el)
    u = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])     # focal point -> camera
    right = np.array([-math.sin(a), math.cos(a), 0.0])
    up = np.array([-math.sin(e) * math.cos(a), -math.sin(e) * math.sin(a), math.cos(e)])
    k = (H / 2.0) / math.tan(math.radians(15.0))
    foc, dist = (pts.min(0) + pts.max(0)) / 2.0, 1000.0
    for _ in range(40):
        v = pts - foc
        depth = dist - v @ u
        px, py = W / 2.0 + k * (v @ right) / depth, H / 2.0 - k * (v @ up) / depth
        foc = foc + ((px.min() + px.max()) / 2.0 - (rect[0] + rect[2]) / 2.0) * dist / k * right \
            - ((py.min() + py.max()) / 2.0 - (rect[1] + rect[3]) / 2.0) * dist / k * up
        dist *= max((px.max() - px.min()) / (rect[2] - rect[0]), (py.max() - py.min()) / (rect[3] - rect[1])) ** 0.7
    return (foc + dist * u, foc)


# the finished receiver without the wall parts (bounds of the drawn parts, read from the scene on 12-22) and the table of the C15 test
RX_LO, RX_HI = (-80.0, -96.0, -250.0), (86.0, 146.0, 62.0)
TEST_BANK = ((-35.0, -250.0, P.Z_BOT), (35.0, -141.0, P.Z_BOT + 28.0))      # the power bank beside the left (hollow) axle, on the table

V_TITLE = fit_view(corners(RX_LO, RX_HI), 30, 14)                           # 12-22, first picture: the whole receiver above the caption
V_NOD = fit_view(corners((-125.0, RX_LO[1], RX_LO[2]), (125.0, RX_HI[1], RX_HI[2])), 8, 12, (40, 92, 1240, 552))   # G1a, G1c: the base too
V_DONE = fit_view(ring((3.0, 25.0), 147.0, RX_LO[2], RX_HI[2]), 32, 20, (40, 92, 1240, 552))                    # G3: all of it, all the way round
V_TEST = fit_view(corners(*TEST_BANK) + corners((-BX - 3.0, -94.0, P.Z_BOT), (BX + 3.0, 100.0, Z_TOP + 4.0)), 10, 45,
                  (40, 92, 935, 490))                                       # C15: power bank, PD trigger and the open box in one picture
V_RING = cam((0, 0, 0), 28, 26, 440)
V_FINS = fit_view(ring((0.0, 0.0), 70.0, -56.0, 56.0), 28, 26, (40, 92, 1240, 553))   # 12-22, B1: all 17 fins over the caption of three lines
V_RING5 = fit_view(ring((0.0, 0.0), 70.0, -70.0, 56.0), 28, 26)             # 12-22, B5: both plates, and the lock ring under the lower one over the caption
V_BOX = cam((0, -5, -132), 205, 68, 440)
V_BOXLOW = cam((5, 5, -128), 205, 60, 330)
V_CARRIER = cam((6, -46, -132), 125, 62, 270)
V_PICO = cam((42, 40, -132), 205, 64, 250)
V_WAGO = cam((-12, 6, -136), 25, 62, 300)                     # 12-02 night: from the room side (USB-C plug at the back)
V_POWER = cam((-2, 17, -136), -90, 60, 312)                    # 12-21, C9: from the left wall side, the WAGO row across the picture
V_SP = cam((0, 0, -114), 205, 58, 340)
V_SP10 = cam((-13, 0, -114), 205, 58, 340)                   # 12-22, C10: 40 px higher, so that the catch lip by the wall is over the caption
V_HUB = cam((0, 84, -117), 75, 18, 230)
V_HUBF = cam((10, 86, -114), 14, 26, 185)                       # 12-19: hub from the front, right and above (S2 from above, S2b from the front)
V_TRUN = cam((0, -86, -117), -75, 15, 230)
V_LID = cam((0, -10, -15), 30, 24, 560)
V_LIDTOP = fit_view(corners((-P.LID_SX, -P.LID_SY, Z_TOP + 70.0), (P.LID_SX, P.LID_SY, Z_TOP + 70.0)) + ring((0.0, 0.0), 70.0, 85.0, 132.0), 30, 24)
#          12-22, D9: the lifted lid up to the fins of the upper plate and the screws above it (before, the upper plate was behind the title)
V_COVER = fit_view(corners((-74.5, -79.2, Z_TOP - 26.0), (74.5, 79.2, 61.2)), 30, 24, (40, 92, 1240, 560))
#          12-22, G2: the head cover (bounds read from the scene) and the top of the box, so that the lid corners with N1 are over the caption
V_TOPC = cam((-20, -10, 15), 25, 52, 390)
V_TOPC2 = cam((-20, -10, 95), 20, 60, 380)
V_TRAY = fit_view(corners((-80.0, -94.0, P.PL_Z0 - 12.0), (82.0, 143.5, P.PL_Z0 + 37.5)), 35, 42, (40, 92, 940, 585))
#          12-22, E1: the whole tray and the feet under it, left of the card of the parts
#          (before, with cam((0, 25, -190), 35, 42, 560) for E1 and E7, the caption hid the near corner and a foot)
V_DECKON = fit_view(corners((-80.0, -94.0, P.PL_Z0), (82.0, 143.5, -93.6)), 35, 42)
#          12-22, E7: the tray with the deck and its towers laid on it (before, the caption hid the near corner)
V_BASEL = fit_view(corners((-45.0, -155.6, P.PL_Z0), (45.0, 29.4, P.PL_Z0 + 45.0)), -40, 30, (40, 100, 1240, 545))
#          12-22, F10: the power bank in its place, the way in and the door taken off, all over the caption (before, the caption hid the bank)
V_BASER = cam((0, 110, -150), 50, 26, 460)
V_DRIVEIN = fit_view(corners((-21.2, 79.5, -202.8), (21.2, 277.4, -96.8)) + [(-P.CORD_R, P.PUL_Y, -172.0)], 50, 26, (240, 92, 1240, 488))
#          12-22, F7: the gearbox and the motor from where they start (140 mm out) to their place, over the legend of the wire colours
#          (the rectangle starts at x 240 because the head box and the base, which are not among the points, go on to the left)
#          (before, with V_BASER, the lower end of the motor and its connector were behind the legend and the caption)
V_STRIP = cam((48, 18, -222), -18, 52, 360)                   # 12-02: front strip (PD trigger, switch, WAGO E)
V_FRONT = cam((0, 25, -88), 8, 12, 880)
V_WALL = cam((-60, 25, -140), 38, 12, 1080)
V_PRINT = cam((210, 150, 0), 30, 55, 900)
V_RINGLOW = cam((20, 0, 14), 25, -32, 330)                   # 12-02 night: twist ring seen from below
V_LIDLOW = cam((0, 0, -32), 30, -28, 440)                    # lid underside (lid group lifted 70 mm)
V_LEGS = fit_view(corners((-67.5, -78.8, Z_TOP + 67.0), (67.5, 78.8, Z_TOP + 70.0)) + ring((0.0, 0.0), 32.0, Z_TOP + 40.0, 108.0), 30, -28)
#          12-22, D1: from below as before, but the three legs up to their heads and the screws that come from below (before, the heads were out of the picture)
V_MARK = cam((65, 12, -218), 0, 8, 340)                       # front face of the base, AR marker cards


def S(code, title, text, dur, view, parts=None, ops=(), labels=(), note=None):
    return dict(code=code, title=title, text=text, dur=dur, view=view, parts=parts or [], ops=list(ops), labels=list(labels), note=note)


def out_end_pt():
    """Where the 6 wires leave the hollow trunnion (the slot in its underside, inside the bearing), as drawn in build()."""
    return (0.0, -86.5, ZP - 11.0)


def screws(prefix, n, t0, t1):
    """Ops for screws prefix_0..prefix_{n-1}, one after another between t0 and t1 (seconds), with their nuts first."""
    ops = []
    dt = (t1 - t0) / max(1, n)
    for i in range(n):
        ops.append(("screw", f"{prefix}_{i}", t0 + i * dt, t0 + (i + 0.9) * dt))
    return ops


def nuts(prefix, n, t0, t1, off=(0, 0, 0)):
    ops = []
    dt = (t1 - t0) / max(1, n)
    for i in range(n):
        ops.append(("fly", f"{prefix}_{i}", off, t0 + i * dt, t0 + (i + 0.9) * dt))
    return ops


def grow(names, t0, t1):
    dt = (t1 - t0) / max(1, len(names))
    return [("grow", n, t0 + i * dt, t0 + (i + 0.95) * dt) for i, n in enumerate(names)]


def review(t0, sec=4.5, shell="H1_box_tray"):
    """12-21: the end of a wiring step: the box turns translucent and the camera goes once round it, so that every wire of
    the step is seen from all sides."""
    return [("opacity_at", shell, 0.35, t0), ("review", t0, t0 + sec), ("opacity_at", shell, 1.0, t0 + sec)]


FINS = [f"H10_fin_{k:02d}" for k in range(17)]
FILMS = [f"film_{k:02d}" for k in range(17)]
UFL = [f"ufl_{k:02d}" for k in range(17)]
UFL_LO = [f"ufl_{k:02d}" for k in range(1, 16, 2)]
UFL_UP = [f"ufl_{k:02d}" for k in range(0, 16, 2)]
FINS_LO = [f"H10_fin_{k:02d}" for k in range(1, 16, 2)]
FINS_UP = [f"H10_fin_{k:02d}" for k in range(0, 16, 2)]
FILMS_LO = [f"film_{k:02d}" for k in range(1, 16, 2)]
FILMS_UP = [f"film_{k:02d}" for k in range(0, 16, 2)]
POSTS = ["H13_post_1", "H13_post_2", "H13_post_3"]
PLATES = ["H9_plate_upper", "H16_plate_lower", "H15_centre_strip"]
RINGS = ["H17_lock_ring_upper", "H18_lock_ring_lower"]
N5U = [f"N5u_{i}" for i in range(3)]
N5L = [f"N5l_{i}" for i in range(3)]
UP_SET = ["H9_plate_upper", "H17_lock_ring_upper"] + FINS_UP + FILMS_UP + N5U + [f"N5un_{i}" for i in range(3)]
LO_SET = ["H16_plate_lower", "H18_lock_ring_lower"] + FINS_LO + FILMS_LO + N5L + [f"N5ln_{i}" for i in range(3)]
SPW = [f"dup_sp{c}" for c in range(1, 10)] + ["dup_spgnd"]
BOX_IN = ["carrier", "hdr40_pins", "cm4", "heatsink", "ax210", "pigtails", "pico", "pico_pins", "tmc", "tmc_pins", "adxl",
          "adxl_pins", "buck", "wago_A", "wago_B", "wago_C", "wago_D", "cap"]
XMOT = [f"xmot{i}" for i in range(4)]                                   # the motor cable, its plug on the TMC2209 (from C15 on)
XMOT_LOOSE = [n + "_loose" for n in XMOT]                               # ... while its plug lies beside the TMC2209 (C14, C15)
XWIRES = ["x9v", "xgnd"] + XMOT_LOOSE                                   # the 6 wires laid through the hollow shaft in C14
BWIRES = ["b9v", "bgnd", "bmot0", "bmot1", "bmot2", "bmot3"]            # the 6 wires from the head: their parts in the tower groove (F4)
BW_LO = [n + "_lo" for n in BWIRES]                                     # ... from the head on the table to the deck's drop hole (F1-F3)
BW_DROP = [n + "_drop" for n in BWIRES]                                 # ... through the drop hole into the front strip (F1)
BW_TAIL = [n + "_tail" for n in BWIRES]                                 # ... along the front strip (F2)
BW_END = [f"bmot{i}_end" for i in range(4)]                             # the motor cable's last part, to the motor (F7)
SWIRES = ["bsw_a", "b9v_sw"]                                            # the switch's own two leads (F2)
DECK_SET = ["B2_deck_towers", "S8n_0", "S8n_1"]                         # the deck with the nuts already in its left tower
DECK_UP = 90.0                                                          # E5-F1: the deck in hand above the tray
DECK_HINGE = (0.0, (P.TOWER_L_Y0 - 0.1 + P.GROOVE_Y1) / 2.0, (P.DECK_Z0 + P.DECK_Z1) / 2.0)   # centre of the drop hole:
DECK_TURN = 100.0          # F2, F3: the deck stands up on its left end, turned about the line through the hole (x axis) by this much
DRIVE = ["gearbox", "dshaft", "motor", "motor_caps"]
COVER_SET = ["H21_head_cover", "H22_cover_soffit", "H22_cover_soffit_back"]
LID_SET = ["H2_box_lid", "H7_column", "N3", "N3n", "H11_column_sleeve", "H8_rail_1", "H8_rail_2", "H12_rail_buttress"] + POSTS \
    + [f"N2_{i}" for i in range(5)] + [f"N2n_{i}" for i in range(5)] + [f"N4f_{i}" for i in range(3)] + [f"N4fn_{i}" for i in range(3)] \
    + ["wilk1", "wilk2", "wilk1_adp", "att2", "jplugs"]
SPG = ["H3_sp16t_bridge", "sp16t", "sp16t_sma", "sp_pins", "adapters", "att1"]     # the SP16T shelf with what sits on it
SPW_ALL = SPW + ["pw_xh", "pw_xhg"]                                                  # wires from the box up to the shelf
# 12-22: C14 -> C15: the shelf is taken off its lips and held 3 cm up (on two rulers across the box walls, say), with the
# loose motor plug that lies on its end: under it are WAGO B and four of the five ports of WAGO C (plate x -40..27, board
# x -37..23), which take P3 (C14) and the two red 5 V wires (C15)
SHELF_UP = SPG + ["motor_plug_tmc_loose"]
SHELF_HOLD = 30.0
# 12-15: wires whose one end rides on a lifted part: name -> (the part, True if the moving end is the wire's last point)
STRETCH = {**{n: ("sp16t", True) for n in SPW_ALL}, "pw_xh_loose": ("sp16t", True),        # 12-22: C14, C15 (shelf held up)
           **{n: ("sp16t", False) for n in XMOT_LOOSE},                                      # ... their plug lies on the shelf end
           "jumper1": ("H2_box_lid", False), "jumper4": ("H2_box_lid", False),
           **{n: ("B2_deck_towers", True) for n in BW_LO}, **{n: ("B2_deck_towers", False) for n in BW_DROP},
           "spring": ("@nod", True), "cord_tied": ("@nod", True)}     # 12-19 night: they follow the nod once the cord is tied
GUIDES_LO = ["guide_spine_lo", "guide_hole_lo", "guide_hole_lid", "guide_drop_lo"]
GUIDES_UP = ["guide_spine_up", "guide_hole_up", "guide_hole_mid", "guide_hole_lo", "guide_hole_lid", "guide_drop_lo", "guide_drop_up"]
SPINE_LAB = "등뼈: 선이 모여 함께 가는 길 (선끼리 잇는 곳 아님)"


def lifted(p, h=LIFT):
    return np.asarray(p, float) + [0.0, 0.0, h]


def tier_cables(k0):
    """Elements of one tier (k0 = 1 lower, 0 upper) in the order their ports come around the shelf (R side, back, L side)."""
    ks = list(range(k0, 16, 2))
    return sorted(ks, key=lambda k: SWEEP.index(PORT_NAME[PMAP[k]]))


def wire_steps(k0):
    """D7 (lower tier, k0 = 1) and D10 (upper tier, k0 = 0): the cables in three short steps, with marks for the spine and
    the bundle holes.  The cable of element k: film -> its spine node -> the bundle point (vertex 2) -> down through the
    bundle holes and between the rails (vertex 4 is the lid hole, vertex 5 under the lid) -> its port adapter (end)."""
    lower = k0 == 1
    tier = "아래" if lower else "위"
    code = "D7" if lower else "D10"
    zt = P.tier_z(k0) + LIFT
    names = [f"ufl_{k:02d}" for k in range(k0, 16, 2)]
    guides = GUIDES_LO if lower else GUIDES_UP
    spine_end = (max(spine_x(k) for k in range(k0, 16, 2)) + 3.0, YS, zt)
    hole = (G[0], G[1], zt)
    # (a) on the plate: from each film to the spine, then along the spine to the bundle point
    drops = ["guide_drop_lo"] if lower else ["guide_drop_lo", "guide_drop_up"]
    ops_a = [("lift", names + guides, LIFT), ("show", [g for g in guides if g not in drops])]
    labs_a = [(SPINE_LAB, spine_end), ("묶음 구멍 (판 뒤)", hole)]
    order = sorted(range(k0, 16, 2), key=lambda k: -spine_x(k))           # the far end of the spine first
    for i, k in enumerate(order):
        ops_a.append(("grow_seg", f"ufl_{k:02d}", 0, 2, 1.0 + 0.8 * i, 1.0 + 0.8 * i + 1.5))
        x, y = ring_pt(k, 53.0)
        labs_a.append((f"{k}", (x, y, zt + 1.0), dict(t0=1.0 + 0.8 * i, tag=True)))
    a = S(f"{code}a", f"{code} ① {tier} 단 케이블 8가닥: 판 위에서 등뼈로 모으기",
          ("뚜껑을 같은 높이(약 7 cm) 물건 4개 위에 얹어 상자 위에 둡니다. " if lower else "")
          + f"필름 케이블을 {tier} 판 위에서 벽 쪽으로 비스듬히 끌어 기둥 옆 한 줄(등뼈)에 모으고, 그 줄을 따라 판 뒤 묶음 구멍까지 보냅니다. "
          "등뼈는 선끼리 잇는 곳이 아니라 8가닥이 함께 지나가는 길입니다(분홍 띠는 화면에만 있는 표시).", 8.5,
          cam((8.0, -8.0, zt), -10, 64, 390),
          ops=ops_a, labels=labs_a)
    # (b) the bundle goes down: bundle hole(s), between the rails, the lid hole; the lower tier also lifts the shelf
    ops_b = [("show", drops)] + [("grow_seg", n, 2, 5, 0.6, 3.4) for n in names]
    labs_b = [("묶음 구멍", hole), ("두 레일 사이로", lifted((G[0], YS, -66.0))), ("뚜껑 묶음 구멍", lifted((G[0], YS, Z_TOP)))]
    if not lower:
        labs_b.insert(1, ("가운데 띠 구멍", lifted((G[0], YS, -1.0))))
    text_b = ("8가닥을 한 묶음으로 판 뒤 묶음 구멍에 넣어, 두 레일 사이를 따라 내리고 뚜껑의 묶음 구멍으로 뺍니다. "
              if lower else "8가닥 묶음을 위 판의 묶음 구멍 → 가운데 띠 구멍 → 아래 판 구멍 → 두 레일 사이 → 뚜껑 구멍으로 내립니다(아래 단 묶음 옆으로). ")
    if lower:
        ops_b += [("lift_to", SPG, 0.0, LIFT, 4.2, 6.6)]
        labs_b.append(("SP16T 선반을 뚜껑 바로 밑까지 올림", lifted((-37.0, -30.0, Z_SHELF + 8.0)), dict(t0=4.4)))
        text_b += ("그다음 SP16T 선반을 걸림 턱에서 빼서 뚜껑 바로 밑(닫았을 때 자리)까지 들어 올려 받쳐 둡니다. 케이블 여유가 2 cm가 안 되어(약 19 mm, 계산값) "
                   "선반이 뚜껑에서 멀면 닿지 않습니다. 꽂아 둔 제어선 · 전원선은 그대로 둡니다.")
    else:
        text_b += "선반은 D7에서 들어 올려 둔 자리 그대로입니다."
    b = S(f"{code}b", f"{code} ② 묶음을 아래로: 묶음 구멍 → 레일 사이 → 뚜껑 구멍", text_b, 7.2 if lower else 5.0,
          cam((-40.0, -10.0, -12.0), 204, 10, 430) if lower else cam((-40.0, -10.0, 30.0), 204, 10, 520), ops=ops_b, labels=labs_b)
    # (c) each cable to its own port, going round the shelf
    ks = tier_cables(k0)
    dt = 1.05
    ops_c, labs_c, notes = [], [], []
    for i, k in enumerate(ks):
        t0 = 0.8 + dt * i
        port = PORT_NAME[PMAP[k]]
        ops_c.append(("grow_seg", f"ufl_{k:02d}", 5, -1, t0, t0 + 0.9))
        tip = lifted(port_tip(k))
        labs_c.append((f"소자 {k} → {port}", tip, dict(t0=t0, t1=t0 + dt)))
        d_ = sp_ports()[PMAP[k]][1]
        labs_c.append((port, tip, dict(t0=t0 + dt, tag=True, n=(d_[0], d_[1], 0.0))))
        notes.append((t0 + 0.9, f"✓ 소자 {k} → {port}"))
    ops_c.append(("hide_at", guides, 0.8 + dt * len(ks) + 0.3))
    if lower:
        ops_c.append(("orbit", -150.0))
        view_c = cam((-8.0, 0.0, Z_SHELF + LIFT + 2.0), 255, 9, 300)
    else:
        ops_c.append(("orbit", -80.0))
        view_c = cam((-14.0, -8.0, Z_SHELF + LIFT + 2.0), 222, 9, 290)
    c = S(f"{code}c", f"{code} ③ 가닥마다 제 포트에 꽂기 ({tier} 단)",
          "필름 번호(소자)마다 4절 표의 포트 어댑터에 U.FL을 눈으로 보며 수직으로 눌러 딸깍 꽂습니다. 포트 이름: 벽 쪽 긴 변 B1~B8(속 빈 축 쪽 끝이 B1), "
          "속 빈 축 쪽 짧은 변 R1~R4, 허브 쪽 짧은 변 L1~L4(둘 다 벽 쪽부터 1).", round(0.8 + dt * len(ks) + 1.2, 2), view_c,
          ops=ops_c, labels=labs_c, note=notes)
    return [a, b, c]


def fin_fly(names_fins, t0, dt, dist=60.0):
    """Fins (with their films) slide in from above along their own slanted axis, one after another."""
    ops = []
    for i, fn in enumerate(names_fins):
        k = int(fn[-2:])
        off = tuple(fin_axis(k) * dist)
        ops.append(("fly", fn, off, t0 + dt * i, t0 + dt * i + 0.9))
        ops.append(("fly", f"film_{k:02d}", off, t0 + dt * i, t0 + dt * i + 0.9))
    return ops


STEPS = [
    S("0", "DeteCam 수신기 조립", "나사 하나, 선 하나씩 순서대로 보여 줍니다. 설계값으로 그린 그림이며 실물 사진이 아닙니다. 접착제 없이 나사 · 끼움으로 고정합니다.", 4.5, V_TITLE,
      ops=[("show_final", None)]),
    S("A1", "A. 출력 부품 (PLA)", "Bambu Studio에서 판별로 출력합니다. 서포트 없이 출력되도록 눕혀 둔 STL입니다(hardware/cad/stl). 판 12개 모두 텍스처 PEI 판에서 뽑습니다. 날개는 필름 붙일 면이 위로 오게 눕혀 그 윗면을 다림질합니다.", 7.0, V_PRINT,
      ops=[("hide_all", None), ("print_bed", None)]),
    S("B1", "B1. 날개의 다림질한 윗면에 필름 17장 붙이기", "필름은 날개를 출력할 때 맨 위에 있던 면(다림질한 매끈한 면, 설치하면 위를 보는 면)에 붙입니다. 텍스처 판에 닿았던 무늬 면에는 붙이지 않습니다. 필름 자리(작은 홈 네 곳 사이 9 × 35 mm)를 알코올(IPA)로 닦고 말린 뒤, 필름 모서리를 홈 네 곳에 맞추고 케이블은 고리 안쪽으로, 30초씩 눌러 줍니다.", 10.0, V_FINS,
      ops=[("show", FINS)] + [("fly", f, (0, 0, 25), 0.4 + 0.35 * i, 0.9 + 0.35 * i) for i, f in enumerate(FILMS)]),
    S("B2", "B2. 위 판에 잠금 고리 매달기 · N5 (M3 × 10 나일론) 3개", "위 판(H9) 아래 기둥 3개의 홈에 나일론 너트를 넣고, 잠금 고리(H17)를 아래에 대어 N5를 2~3바퀴만 넣습니다. 고리는 위에서 볼 때 반시계 방향 끝(연 자리)에 둡니다.", 8.0, V_RING,
      ops=[("hide", FINS + FILMS), ("fly", "H9_plate_upper", (0, 0, 60), 0.2, 1.4), ("ring_set", "H17_lock_ring_upper", TW),
           ("fly", "H17_lock_ring_upper", (0, 0, -50), 1.6, 2.8)] + nuts("N5un", 3, 3.0, 4.2, (40, 0, 0))
      + [("screw_part", n, 4.4 + 0.9 * i, 5.2 + 0.9 * i, 0.35) for i, n in enumerate(N5U)],
      labels=[("잠금 고리(연 자리)", (55, 25, 15)), ("판 아래 기둥 · 너트", (P.BOSS_RAD * math.cos(math.radians(145.5)), P.BOSS_RAD * math.sin(math.radians(145.5)), 26))]),
    S("B3", "B3. 위 날개 8장을 위에서 비스듬히 끼우기", "필름 면이 위를 보게 들고, 판 홈이 기운 방향 그대로 밀어 내립니다. 필름은 홈의 1.5 mm 오목한 쪽으로 지나 긁히지 않고, 바깥 끝 귀가 판 윗면에 닿으면 멈춥니다.", 8.0, V_RING,
      ops=fin_fly(FINS_UP, 0.4, 0.8), labels=[("귀가 판 위에 얹힘", (69, 1, 40))]),
    S("B4", "B4. 위 고리 잠그기 (시계 방향) · N5 조이기", "판을 잡고 잠금 고리를 위에서 볼 때 시계 방향으로 끝까지 돌립니다(핀 자리에서 4.6 mm). 핀 8개가 날개 꼬리의 비스듬한 구멍에 들어갑니다. 판을 기울여 N5 3개를 조입니다.", 7.0, V_RINGLOW,
      ops=[("ring_turn", "H17_lock_ring_upper", TW, 0.0, 0.5, 3.0)] + [("screw_part", n, 3.4 + 1.1 * i, 4.3 + 1.1 * i, 1.0, 0.35) for i, n in enumerate(N5U)],
      labels=[("핀 → 날개 꼬리 구멍", (59.5, -16.0, 21.6))]),
    S("B5", "B5. 아래 판도 같게 (반시계 방향으로 잠금)", "아래 판(H16)에 잠금 고리(H18)를 매달아 시계 방향 끝에 열어 두고, 아래 날개 8장(꼬리 모서리가 잘린 것)을 위에서 끼운 뒤 반시계 방향으로 돌려 잠그고 N5 3개를 조입니다.", 9.0, V_RING5,
      ops=[("fly", "H16_plate_lower", (0, 0, -60), 0.2, 1.2), ("ring_set", "H18_lock_ring_lower", -TW),
           ("fly", "H18_lock_ring_lower", (0, 0, -50), 1.0, 2.0)] + nuts("N5ln", 3, 2.0, 2.6, (40, 0, 0))
      + [("screw_part", n, 2.6 + 0.3 * i, 3.0 + 0.3 * i, 0.35) for i, n in enumerate(N5L)] + fin_fly(FINS_LO, 3.6, 0.35)
      + [("ring_turn", "H18_lock_ring_lower", -TW, 0.0, 6.9, 7.7)] + [("screw_part", n, 7.8 + 0.35 * i, 8.1 + 0.35 * i, 1.0, 0.35) for i, n in enumerate(N5L)]),
    S("C1", "C1. 상자 통에 너트 넣기", "네 모서리 홈에 나일론 너트 4개(N1), 오른쪽 패드에 M3 너트 4개(S1), TMC 귀(N8)에 나일론 너트, 바닥 밑 육각 홈 4곳(N9 2개 · 벅용 N10 2개)에 나일론 너트를 눌러 넣습니다. 선반 나사(N7)는 12-03부터 쓰지 않습니다.", 8.0, V_BOX,
      parts=["H1_box_tray"], ops=[("hide", PLATES + FINS + FILMS + RINGS + N5U + N5L + [f"N5un_{i}" for i in range(3)] + [f"N5ln_{i}" for i in range(3)]),
                                  ("fly", "H1_box_tray", (0, 0, -60), 0.0, 1.0)]
      + nuts("N1n", 4, 1.2, 3.0, (0, 0, 30)) + nuts("S1n", 4, 3.1, 4.9, (0, 0, 30))
      + [("fly", "N8n", (0, -20, 0), 5.0, 5.6)] + nuts("N9n", 2, 5.7, 6.6, (0, 0, -20)) + nuts("N10n", 2, 6.7, 7.6, (0, 0, -20)),
      labels=[("N1 너트(나일론)", (P.LID_SX, P.LID_SY, Z_RIM - 7.8)), ("벅 너트(N10, 바닥 밑)", (P.BUCK_C[0], P.BUCK_C[1], FLOOR + 3.0)),
              ("피그테일 받침", (P.PIG_X, P.PIG_Y[1], FLOOR + 18.0))]),
    S("C2", "C2. CM4 보드 준비 (M.2 어댑터는 51 mm 선에서 꺾음)", "어댑터를 첫 점선(‘2242’ 고리, 51 mm)에서 꺾어 끊고 뒷면 M.2에 꽂습니다(흰 USB 2핀 단자는 비워 둠). AX210을 어댑터 기둥에 M2 나사로, 두 단자에 MHF4 피그테일(딸깍). microSD와 앞면의 CM4를 꽂고 1.0 mm 열전도 패드, 방열판을 얹습니다.", 8.0, V_CARRIER,
      ops=[("fly", "carrier", (0, 0, 90), 0.0, 1.0), ("fly", "hdr40_pins", (0, 0, 90), 0.0, 1.0), ("fly", "ax210", (-60, 0, 0), 1.2, 2.4),
           ("fly", "cm4", (0, 0, 40), 2.6, 3.8), ("fly", "heatsink", (0, 0, 40), 4.0, 5.0), ("grow", "pigtails", 5.2, 7.0)],
      labels=[("어댑터 꼬리 → 바닥 받침", (CX0 + P.M2_U0 - P.M2_LEN, CY1 - P.M2_V, FLOOR + 4.0))]),
    S("C3", "C3. CM4 보드 고정 · S4 4개 · 피그테일 끝 2개를 구석 받침에", "보드를 기둥 4개에 얹어 S4(M2.5 × 6 둥근머리)로 살살 조입니다(기둥 구멍에 스스로 나사산이 남, 어댑터 꼬리는 바닥 받침에 얹힘). 피그테일 SMA 끝을 왼쪽 뒤 구석 받침의 홈에 옆에서 밀어 넣고 위에서 너트를 조입니다(앞 = 체인 A, 벽 쪽 = 체인 B).", 8.0, V_CARRIER,
      ops=screws("S4", 4, 0.5, 4.5) + [("fly", "pig_sma", (25, 0, 0), 5.0, 6.8)],
      labels=[("USB-C(전원)", (CX0 - 2.0, CY1 - 10.75, Z_CTOP + 3.0)), ("피그테일 A · B", (P.PIG_X, P.PIG_Y[0], FLOOR + 20.0))]),
    S("C4", "C4. Pico H 고정 · S5 (M2 × 5 태핑) 4개 · USB", "핀이 위로 오게 거꾸로 6 mm 기둥에 올려 4개를 조이고, 기판 아래 마이크로 USB 단자에서 ㄱ자 USB-A 쪽을 CM4 보드의 아래 USB-A 단자에 꽂습니다. USB-A 쪽 선은 RJ45 · Pico 쪽(+y)으로 나가야 합니다(벽까지 14 mm라 곧은 플러그나 HDMI 쪽으로 꺾인 플러그는 안 들어감).", 7.0, V_PICO,
      ops=[("fly", "pico", (0, 0, 50), 0.0, 1.0), ("fly", "pico_pins", (0, 0, 50), 0.0, 1.0)] + screws("S5", 4, 1.2, 4.0)
      + [("fly", "usb_plug_micro", (0, -20, 0), 4.2, 4.8), ("grow", "usb_pico", 4.8, 6.2), ("fly", "usb_plug_a", (20, 0, 0), 6.0, 6.6)],
      labels=[("Pico 1번 핀", pico_pin(1)), ("ㄱ자 USB-A", (CX1 + 10.0, CY1 - 28.0, Z_CTOP + 8.0))]),
    S("C5", "C5. TMC2209 · 누름쇠 N8, ADXL345 · N9 (M3 × 6) 2개", "넣기 전에 책상 위에서 PD 트리거만, Vref(15 V 먼저, 그다음 Pico), 벅만 차례로 재 두고(배선표 2.5절), VM 핀 옆 구석에 빨간 점을 찍습니다. 드라이버는 방열판 없이 뒤집어(가변저항 면이 아래, 핀이 위) EN · VM 끝을 벽 쪽으로 해 살 두 줄에 얹고, 누름쇠(H20)를 대어 N8로 조입니다. 센서는 핀이 위, x 화살표가 방 쪽을 보게 2 mm 기둥에 얹어 N9 2개로 조입니다.", 7.5, V_PICO,
      ops=[("fly", "tmc", (0, 0, 40), 0.3, 1.3), ("fly", "tmc_pins", (0, 0, 40), 0.3, 1.3), ("fly", "H20_tmc_finger", (0, 0, 30), 1.5, 2.3),
           ("screw", "N8", 2.4, 3.4), ("fly", "adxl", (0, 0, 40), 3.8, 4.8), ("fly", "adxl_pins", (0, 0, 40), 3.8, 4.8)]
      + screws("N9", 2, 5.0, 7.0),
      labels=[("TMC2209 + 누름쇠", (50, 66, FLOOR + 14)), ("ADXL345", (15, 57, Z_ADXL + 2)), ("x → 방 쪽", ADXL_X_ARROW)]),
    S("C6", "C6. 와고 A~D 끼우기 · 벅 + N10 (M3 × 10 나일론) 2개 · 콘덴서", "와고를 바닥 홈 4개에 레버가 위로 눌러 끼웁니다(A · B · C는 선 구멍이 오른쪽 벽 쪽, D는 반대로). 벅은 받침 둘 위에 선 나오는 쪽이 와고 쪽을 보게 놓고, 귀 홈에 N10을 넣어 바닥 밑 너트에 조입니다. 콘덴서는 와고 A · B가 마주 보는 끝 구멍 앞에 눕혀 둡니다(다리는 C9에서 꽂음).", 7.5, V_WAGO,
      ops=[("fly", f"wago_{w}", (0, 0, 40), 0.3 + 0.6 * i, 1.0 + 0.6 * i) for i, w in enumerate("ABCD")]
      + [("fly", "buck", (0, 0, 40), 3.0, 4.0)] + screws("N10", 2, 4.2, 5.8) + [("fly", "cap", (0, 0, 40), 6.0, 6.8), ("fly", "cap_stripe", (0, 0, 40), 6.0, 6.8)],
      labels=[("A 15V", wago_port("A", 4) + [0, 4, 6]), ("B GND", wago_port("B", 2) + [0, 4, 6]), ("C 5V", wago_port("C", 4) + [0, 4, 6]),
              ("D GND", wago_port("D", 4) + [0, -4, 6]), ("벅 15→5 V(귀 나사 2개)", (-31.5, 44, FLOOR + 22))]),
    S("C7", "C7. 신호선 ① Pico → SP16T 제어선 10가닥", "GP2~GP10(핀 4·5·6·7·9·10·11·12·14) → CTRL1~9, 핀 3 → GND. SP16T가 아직 없으니 끝을 위로 빼 둡니다.", 7.0, V_PICO,
      ops=grow([n + "_park" for n in SPW], 0.3, 6.5)),
    S("C8", "C8. 신호선 ② TMC2209 · ADXL345", "핀 15 EN · 16 STEP · 17 DIR · 18 GND → TMC, 핀 36 3.3 V(Y 갈래) → TMC VDD · ADXL VCC, 19 SDA · 20 SCL · 38 GND → ADXL.", 12.6, V_PICO,
      ops=grow(["dup_en", "dup_step", "dup_dir", "dup_tgnd", "dup_3v3", "dup_3v3b", "dup_sda", "dup_scl", "dup_agnd"], 0.3, 7.5)
      + review(8.0, 4.4)),
    S("C9", "C9. 전원선 (와고 A · B · C · D, CM4는 USB-C로)", "벅 입·출력(이름표대로), TMC VM · GND(와고에 넣기 전에 검정 끝이 Pico GND와 통하는지 봄). U2와 X1은 검정만 D에 꽂고, 빨강 둘은 끝을 테이프로 감싸 빼 둡니다(벅 출력을 잰 뒤 C15에서 C에). 콘덴서는 다리마다 피복 관을 씌워 끝 11 mm만 드러내고, 와고 A · B가 마주 보는 끝 구멍에 꽂습니다(띠 무늬 − 다리가 B). 40핀 헤더에는 꽂지 않습니다.", 14.8, V_POWER,
      ops=[("fly", "usbc_plug", (-20, 0, 0), 0.2, 1.0)] + grow(["buck_in", "buck_in_g", "buck_out", "buck_out_g", "pw_vm", "pw_vmg", "pw_usbcg", "pw_usbc_park",
                                                              "pw_xhg_park", "pw_xh_loose_park", "pw_cap", "pw_capg"], 1.0, 9.0) + review(9.9, 4.7),
      labels=[("40핀: 비워 둠", hdr40_pin(4)),
              ("U2 빨강 끝: 테이프로 감싸 둠", (34.6, 7.5, FLOOR + 38.5), dict(t0=6.4, side="left")),       # 12-22: they wait for C15
              ("X1 + 끝: 테이프로 감싸 둠", (35.6, -8.4, FLOOR + 38.5), dict(t0=7.7, side="left")),
              ("콘덴서: + 다리 A · − 다리 B (피복 관)", cap_axis() + [0, CAP_L / 2.0, CAP_R], dict(t0=8.4))]),
    S("C10", "C10. SP16T 선반: 3.5 mm 앞에 내려놓고 뒤로 밀기 (나사 없음)", "SP16T를 선반 네 모서리 기둥 위에 놓고 모서리 턱에 딸깍 끼웁니다(8포트 긴 변이 벽 쪽). 선반을 방 쪽으로 3.5 mm 밀어 둔 채 내려놓고 뒤로 밀어 걸림 턱 밑에 넣습니다(앞 끝은 뚜껑 기둥이 누름). 헤더의 +5V · +3.3V 핀을 테이프로 막은 뒤 빼 둔 선을 헤더와 XH 소켓(옆에서 밀어 넣음, − 핀 확인)에 꽂습니다. X1 + 선 끝은 그대로 둡니다.", 13.4, V_SP10,
      ops=[("fly2", ["H3_sp16t_bridge", "sp16t", "sp_pins", "sp16t_sma"], (3.5, 0, 70), (3.5, 0, 0), 0.2, 1.8, 2.6)]
      + [("swap", n + "_park", n, 4.6 + 0.35 * i) for i, n in enumerate(SPW)]
      + [("swap", "pw_xh_loose_park", "pw_xh_loose", 8.3), ("swap", "pw_xhg_park", "pw_xhg", 8.5)] + review(9.1, 4.1),
      labels=[("걸림 턱", (-31.5, -75.0, -113.6)), ("CTRL 헤더", sp_pin(1, "L") + [0, 0, 4]), ("XH 5 V", (P.SP_X[1] - XH_IN - XH_D / 2.0, XH_Y, Z_SHELF + 1.6 + XH_H))]),
    S("C11", "C11. 어댑터 16개 · 6 dB 감쇠기 1", "포트 16개에 SMA–U.FL 어댑터, 공통 포트에 6 dB 감쇠기 1을 손으로 돌려 끼웁니다. 감쇠기 2는 뚜껑의 윌킨슨 2에 답니다(D5).", 6.0, V_SP,
      ops=[("fly", "adapters", (0, 0, 40), 0.3, 2.3), ("fly", "att1", (30, 0, 0), 2.6, 3.8)]),
    S("C12a", "C12a. 허브에 볼 플런저 BP1 · BP2 (허브 뒤에서)", "허브를 상자에 달기 전에, 탑 벽 쪽 면의 작은 구멍 2개(축 중심에서 8.5 mm, 앞 위와 뒤 아래)에 볼 플런저 BP1 · BP2를 허브 뒤(상자 쪽 면)에서 2.5 mm 육각 렌치로 돌려 넣습니다. 구멍에 스스로 나사산이 나므로 곧게 세워 천천히 돌리고, 몸 앞 끝이 허브 바깥 면과 같은 높이가 되면 멈춥니다(볼만 약 1 mm 나옴).", 8.0,
      cam((10, 118, ZP), -35, 30, 270),
      ops=[("carry", ["H4_hub_right"], (0, 70, 0), 0.2, 5.8, 7.2), ("screw_carry", "BP1", (0, 70, 0), 1.2, 3.0, 5.8, 7.2),
           ("screw_carry", "BP2", (0, 70, 0), 3.2, 5.0, 5.8, 7.2)],
      labels=[("BP1 (앞 위)", (P.PLUNGER_R * 0.866, P.HUB_FACE + 62.0, ZP + P.PLUNGER_R * 0.5), dict(t0=1.2, t1=5.8)),
              ("BP2 (뒤 아래)", (-P.PLUNGER_R * 0.866, P.HUB_FACE + 62.0, ZP - P.PLUNGER_R * 0.5), dict(t0=3.2, t1=5.8, side="left")),
              ("허브를 상자 오른쪽 벽에 댐 (볼은 바깥 면 쪽)", (0.0, P.HUB_FACE - 6.0, ZP + 14.0), dict(t0=7.2))],
      note=[(5.2, "✓ 몸 끝이 허브 면과 같은 높이")]),
    S("C12b", "C12b. 오른쪽 허브 · S1 (M3 × 12) 4개 · 고정나사 S2 · S2b", "허브를 오른쪽 바깥 패드에 대고 S1 4개를 안쪽 너트에 조입니다. 위 구멍의 S2(M3 × 12)와 앞쪽 조금 아래 구멍의 S2b(M3 × 10)는 2~3바퀴만 넣어 둡니다(F8에서 조임). 줄 감는 고리(H23)는 F4a에서 머리를 얹기 직전에 끼웁니다.", 6.8, V_HUB,
      ops=screws("S1", 4, 0.4, 4.0) + [("screw_part", "S2", 4.2, 5.1, 0.6), ("screw_part", "S2b", 5.4, 6.3, 0.6)],
      labels=[("D 구멍(감속기 축)", (0, 88.5, ZP)), ("S2", (0, 85.6, ZP + 16), dict(t0=4.2)), ("S2b", (14.5, 85.6, ZP - 4.0), dict(t0=5.4)),
              ("BP1 · BP2 (볼만 약 1 mm 나옴)", (P.PLUNGER_R * 0.866, P.HUB_FACE + 1.0, ZP + P.PLUNGER_R * 0.5), dict(t0=0.3, t1=4.2))]),
    S("C13", "C13. 왼쪽 속 빈 축 · S3 (M3 × 10 접시머리) 3개", "넓은 판을 왼쪽 바깥에 대고 바깥에서 3개를 넣어 안쪽 너트에 조입니다.", 6.0, V_TRUN,
      ops=[("fly", "H5_trunnion_left", (0, -50, 0), 0.2, 1.4)] + nuts("S3n", 3, 1.5, 2.4, (0, 30, 0)) + screws("S3", 3, 2.5, 5.6)),
    S("C14", "C14. 축을 건너는 선 6가닥", "선반이 와고 B · C를 덮으니 먼저 방 쪽으로 3.5 mm 당겨 턱에서 빼고 3 cm쯤 들어 괴어 둡니다(선은 꽂힌 채, C15에서 다시 걸기). 와고 A · B에 15 V(빨강) · GND(검정)를 꽂고 모터 선 4가닥과 함께 속 빈 축으로 뺍니다(커넥터는 길게 세워서).", 11.4, V_BOX,
      ops=[("lift_to", SHELF_UP, 0.0, SHELF_HOLD, 0.2, 1.0),       # 12-22: the shelf covers WAGO B and four ports of WAGO C
           ("fly", "motor_plug_tmc_loose", (0, 0, 18), 2.3, 3.0)] + grow(XWIRES, 1.1, 6.9) + review(7.3, 3.9),
      labels=[("속 빈 축", (0, -86, ZP + 12)),
              ("선반을 3 cm쯤 들어 둠 (와고 B · C가 드러남)", ("on", "H3_sp16t_bridge", (-37.0, 30.0, Z_SHELF + 8.0)), dict(t0=0.4, t1=3.4))]),
    S("C15", "C15. 뚜껑 닫기 전 첫 전원 시험 (15 V)", "PD 트리거(딥 스위치 15 V)에 잠시 잇고 먼저 전압만 잽니다: 와고 A–B 14.3~15.7 V, C–D 5.0~5.25 V. 맞으면 보조배터리를 빼고 U2 빨강과 X1 + 선을 와고 C에 꽂은 뒤, 선반을 다시 걸고 켭니다. 이어서 TMC2209 EN 전압(펌웨어 전 약 2.4~2.6 V, 뒤 약 3.3 V), get_throttled 0x0, I2C 0x53, Vref(책상에서 맞춘 값. 0.42 N·m · 1.5 A면 0.73 V, 상한 0.78 V. 고칠 때는 바닥 밑 구멍으로)를 봅니다. 끈 뒤 모터 선을 TMC에 꽂습니다.", 11.5, V_TEST,
      ops=[("show", ["test_bank", "test_pd"]), ("grow", "test_9v", 0.3, 1.5),
           ("swap", "pw_usbc_park", "pw_usbc", 3.3), ("swap", "pw_xh_loose", "pw_xh", 4.1),   # 12-22: after the buck output is measured
           ("lift_to_at", SHELF_UP, SHELF_HOLD, 0.0, 4.7, 5.5),                              # ... and the shelf goes back (held up since C14)
           ("hide_at", XMOT_LOOSE + ["motor_plug_tmc_loose"], 9.5),
           ("show_at", XMOT, 9.5), ("fly", "motor_plug_tmc", (0, 0, 10), 9.5, 10.3)],    # 12-21: the plug goes on after the test
      note=[(1.5, "✓ 15 V (A–B)"), (2.2, "✓ 5 V (C–D)"), (3.0, "→ 끄고 빨강 2개 꽂기 · 선반 걸기"), (5.7, "→ 다시 켜기"),
            (6.3, "✓ CM4 · Pico 켜짐"), (6.9, "✓ TMC EN 전압"), (7.5, "✓ get_throttled 0x0"), (8.1, "✓ ADXL345 0x53"),
            (8.7, "✓ Vref(모터 라벨 값)"), (9.5, "→ 끄고 모터 선 꽂기")]),
    S("D1", "D1. 다리 3개를 뚜껑에 · N4 (M3 × 10 플라스틱 접시머리) 3개", "다리 발의 홈에 나일론 너트를 넣고 다리를 뚜껑 위 제자리에 세운 뒤, 뚜껑 아래에서 접시머리 나사를 조입니다. 머리는 뚜껑 아랫면과 같은 높이로 들어갑니다.", 7.0, V_LEGS,
      ops=[("hide", ["test_bank", "test_pd", "test_9v"]), ("lift", LID_SET + [f"N4f_{i}" for i in range(3)], 70.0),
           ("fly", "H2_box_lid", (0, 0, 120), 0.2, 1.2)] + [("fly", n, (0, 0, 120), 1.3 + 0.4 * i, 2.1 + 0.4 * i) for i, n in enumerate(POSTS)]
      + nuts("N4fn", 3, 2.9, 3.6, (12, 0, 0)) + screws("N4f", 3, 3.8, 6.6)),
    S("D2", "D2. 기둥 · 가로 핀 N3 (M3 × 20 나일론)", "기둥 아래 돌기를 뚜껑 가운데 구멍에 꽂고, 뚜껑 아래 가로 구멍에 나일론 나사 + 너트.", 5.5, V_LID,
      ops=[("fly", "H7_column", (0, 0, 120), 0.2, 1.4), ("screw", "N3", 1.8, 3.4), ("fly", "N3n", (12, 0, 0), 3.5, 4.4)]),
    S("D3", "D3. 기둥 덧대 · N2 (M3 × 10 나일론) 3개", "덧대를 기둥 위로 씌워 내리고, 위에서 3개를 넣어 뚜껑 아래 너트에 조입니다. 덧대는 고리 면 70 mm 아래까지만(아래 단 필름에서 15 mm 넘게).", 6.0, V_LID,
      ops=[("fly", "H11_column_sleeve", (0, 0, 90), 0.2, 1.4)] + nuts("N2n", 3, 1.5, 2.4, (0, 0, -20)) + screws("N2", 3, 2.5, 5.6)),
    S("D4", "D4. 레일 2개 · 레일 받침 · N2 2개", "레일 아래 돌기를 뚜껑 뒤 홈에 꽂고 받침을 씌워 2개로 조입니다. 레일 윗끝은 나중에 위 판이 잡습니다(접착 없음).", 6.0, V_LID,
      ops=[("fly", "H8_rail_1", (0, 0, 120), 0.2, 1.2), ("fly", "H8_rail_2", (0, 0, 120), 0.6, 1.6),
           ("fly", "H12_rail_buttress", (0, 0, 80), 1.9, 2.9), ("fly", "N2n_3", (0, 0, -20), 3.0, 3.4), ("fly", "N2n_4", (0, 0, -20), 3.2, 3.6),
           ("screw", "N2_3", 3.7, 4.7), ("screw", "N2_4", 4.8, 5.8)]),
    S("D5", "D5. 분배기 2개 · 감쇠기 2 · 점퍼 4개의 뚜껑 쪽 끝", "뚜껑을 뒤집어 들고 홈 레일 두 쌍에 윌킨슨 분배기를 방 쪽에서 밀어 넣습니다(딸깍). 1번(기준용)은 오른쪽 벽 쪽, 2번(합치기)은 왼쪽. 2번의 합친 단자에 6 dB 감쇠기 2를 돌려 끼우고, 점퍼 넷의 ㄱ자 끝을 분배기 · 감쇠기 2에 미리 꽂아 둡니다. 분배기 1과 2를 잇는 J2는 두 끝이 다 뚜껑 쪽이라 여기서 바로 잇습니다(두 플러그가 서로 마주 보게).", 9.0, V_LIDLOW,
      ops=[("fly", "wilk1", (90, 0, 0), 0.4, 2.4), ("fly", "wilk2", (90, 0, 0), 2.2, 4.2), ("fly", "wilk1_adp", (40, 0, 0), 4.4, 5.2),
           ("fly", "att2", (40, 0, 0), 5.2, 6.2), ("fly", "jplugs", (0, 0, -25), 6.2, 7.2), ("lift", ["jumper2"], LIFT),
           ("grow", "jumper2", 7.3, 8.6)],
      labels=[("윌킨슨 1", (0, 32.5, P.SPLIT_Z + 70.0)), ("윌킨슨 2", (0, -34.5, P.SPLIT_Z + 70.0))]),
    S("D6", "D6. 아래 고리 판(날개 · 고리 달린 것) 얹기 · N4 3개", "다리 턱의 홈에 나일론 너트를 넣고, B5에서 만든 아래 판을 기둥 · 다리 · 레일에 맞춰 내려 다리 턱에 얹은 뒤 판 위에서 접시머리 나사 3개를 조입니다.", 7.0, V_LID,
      ops=[("lift", LO_SET + [f"N4s_{i}" for i in range(3)] + [f"N4sn_{i}" for i in range(3)], 70.0),
           ("show_fly", LO_SET, (0, 0, 120), 0.3, 2.8)] + nuts("N4sn", 3, 3.0, 3.8, (12, 0, 0)) + screws("N4s", 3, 4.0, 6.8)),
    *wire_steps(1),
    S("D8", "D8. 가운데 띠 · 기준 안테나 · 가로 나사 N6 (M3 × 20 나일론)", "가운데 띠(H15)를 기둥 윗 돌기와 레일에 끼우고, 가운데 날개(필름 면이 방 쪽)를 띠와 기둥의 홈에 세워 꽂은 뒤 기둥과 날개 구멍에 N6를 꿰어 너트로 잠급니다.", 7.5, V_LID,
      ops=[("lift", ["H15_centre_strip", "H10_fin_16", "film_16", "ufl_16", "N6", "N6n"], 70.0),
           ("show_fly", ["H15_centre_strip"], (0, 0, 120), 0.3, 1.6), ("show_fly", ["H10_fin_16", "film_16"], (0, 0, 60), 1.8, 3.0),
           ("screw", "N6", 3.3, 4.8), ("fly", "N6n", (14, 0, 0), 4.9, 5.6)] + grow(["ufl_16"], 5.8, 7.3)),
    S("D9", "D9. 위 고리 판(날개 · 고리 달린 것) 얹기 · N4 3개", "다리 머리의 홈에 나일론 너트를 넣고, B4에서 만든 위 판을 다리 윗끝과 레일 윗 돌기에 맞춰 얹은 뒤 판 위에서 접시머리 나사 3개를 조입니다.", 7.0, V_LIDTOP,
      ops=[("lift", UP_SET + [f"N4h_{i}" for i in range(3)] + [f"N4hn_{i}" for i in range(3)], 70.0),
           ("show_fly", UP_SET, (0, 0, 120), 0.3, 2.8)] + nuts("N4hn", 3, 3.0, 3.8, (12, 0, 0)) + screws("N4h", 3, 4.0, 6.8)),
    *wire_steps(0),
    S("D11", "D11. 점퍼 잇기 · 뚜껑과 선반을 함께 3 cm까지 내리기", "J3(감쇠기 1 → 분배기 2)을 먼저 잇습니다(감쇠기 1의 ㄱ자 플러그는 옆으로 눕혀 꽂음). 그다음 뚜껑과 선반을 함께 상자 위 3 cm쯤까지 내리고, J1(분배기 1 → 피그테일 A) · J4(감쇠기 2 → 피그테일 B)를 구석 받침에 꽂습니다(뚜껑이 높으면 점퍼가 닿지 않음, 계산값). 점퍼는 접지 말고 둥글게(굽힘 반지름 15 mm 이상), 묶음은 케이블 타이로 느슨히 묶습니다.", 11.0,
      cam((-28.0, -30.0, -88.0), 222, 26, 470),
      ops=[("lift", ["jumper3", "jplug_att1", "tie_bundle"], LIFT), ("opacity", "H1_box_tray", 0.3), ("fly", "jplug_att1", (0, -25, 0), 0.3, 1.2),
           ("grow", "jumper3", 1.2, 3.0),
           ("lift_to", None, LIFT, 30.0, 3.6, 6.0), ("fly", "jplugs_pig", (0, 0, 25), 6.2, 7.0), ("grow", "jumper1", 7.0, 8.4),
           ("grow", "jumper4", 8.5, 9.9), ("grow", "tie_bundle", 10.0, 10.7)],
      labels=[("J3: 감쇠기 1 → 분배기 2", ("pt", "jumper3", 4, LIFT), dict(t0=1.2, t1=3.6)),
              ("뚜껑 + 선반을 함께 내림 (7 cm → 3 cm)", ("on", "H2_box_lid", (P.LID_SX, -P.LID_SY, Z_TOP)), dict(t0=3.8, t1=6.4)),
              ("J1: 분배기 1 → 피그테일 A", ("pt", "jumper1", -1, 0.0), dict(t0=7.0, side="left")),
              ("J4: 감쇠기 2 → 피그테일 B", ("pt", "jumper4", -1, 0.0), dict(t0=8.5)),
              ("케이블 타이(느슨히)", ("pt", "tie_bundle", 1, 30.0), dict(t0=10.0))]),
    S("D12", "D12. 마저 내리며 선반 끼우기 · 뚜껑 닫기 · N1 (M3 × 15 나일론) 4개", "받침 물건을 치우고 뚜껑과 선반을 함께 천천히 내립니다. 뚜껑이 1.5 cm쯤 위일 때 선반을 방 쪽으로 3.5 mm 밀어 네 귀퉁이 턱에 내려놓고 뒤로 밀어 걸림 턱 밑에 넣습니다. 선이 끼지 않았는지 보며 덮고 네 모서리를 조입니다. 뚜껑 아래 기둥 2개가 선반 앞 끝을 누릅니다(선반 나사 없음).", 10.5,
      cam((-28.0, -30.0, -96.0), 222, 30, 430),
      ops=[("opacity", "H1_box_tray", 0.3),
           ("lift_to", None, 30.0, 15.0, 0.3, 2.0),            # lid + shelf together down to 1.5 cm
           ("lift_to_at", SPG, 15.0, 0.0, 2.4, 3.8),           # then the shelf alone onto its corner ledges
           ("lift_to_at", None, 15.0, 0.0, 4.2, 5.4),          # then the lid closes
           ("opacity_at", "H1_box_tray", 1.0, 5.6)] + screws("N1", 4, 5.8, 10.2),
      labels=[("뚜껑 + 선반을 함께 1.5 cm까지 내림", ("on", "H2_box_lid", (P.LID_SX, -P.LID_SY, Z_TOP)), dict(t0=0.3, t1=2.3)),
              ("선반을 방 쪽으로 3.5 mm 밀어 턱에 놓고 뒤로 밀어 걸기", ("on", "H3_sp16t_bridge", (-37.0, -30.0, Z_SHELF + 8.0)), dict(t0=2.4, t1=4.1)),
              ("선이 끼지 않았는지 보며 뚜껑 닫기", ("on", "H2_box_lid", (P.LID_SX, -P.LID_SY, Z_TOP)), dict(t0=4.2, t1=5.7)),
              ("N1 4개 (M3 × 15 나일론)", (-P.LID_SX, -P.LID_SY, Z_TOP + 2.0), dict(t0=5.8))]),
    S("E1", "E1. 받침 통 · 고무발 4개(S9) · 너트 6개", "안쪽 고무발 자리 육각 홈에 M3 너트를 넣고, 바닥에서 고무발을 S9(M3 × 12)로 조입니다. 안쪽 기둥 6개의 옆 홈에 M3 너트(S6용)를 넣습니다.", 8.0, V_TRAY,
      ops=[("away_head", 260.0), ("fly", "B1_plinth_tray", (0, 0, -60), 0.2, 1.2)] + nuts("S9n", 4, 1.3, 2.3, (0, 0, 25))
      + [("fly", "feet", (0, 0, -25), 2.4, 3.2)] + screws("S9", 4, 3.3, 5.3) + nuts("S6n", 6, 5.4, 7.8, (0, 0, 25))),
    S("E2", "E2. PD 트리거(15 V) · 케이블 타이 · USB-C 케이블(P1)", "딥 스위치를 15 V로 맞춥니다. 트리거를 앞쪽 칸의 낮은 벽 둘 사이에 USB-C가 배터리 문 쪽을 보게 놓고, 케이블 타이를 벽 홈과 바닥 타이 길로 지나게 해 한 바퀴 감아 조입니다. P1의 곧은 플러그를 꽂고 선을 배터리 칸 문 쪽 홈으로 넘깁니다.", 6.0, V_STRIP,
      ops=[("opacity", "B1_plinth_tray", 0.5), ("fly", "pdtrig", (0, 0, 40), 0.3, 1.3), ("fly", "dip", (0, 0, 40), 0.3, 1.3),
           ("grow", "tie_pd", 1.6, 2.8), ("fly", "usbc_cable", (0, 0, 30), 3.2, 4.4)],
      labels=[("PD 트리거(딥 스위치 15 V)", (P.PD_C[0], P.PD_C[1], P.PL_Z0 + 18), "base"),
              ("P1 곧은 플러그", (P.PD_C[0], P.PD_ROOM[2] - 12.0, P.PL_Z0 + 10), dict(base=True, t0=3.4))]),
    S("E3", "E3. 전원 스위치 · 와고 E", "스위치를 끈 쪽(O)으로 두고 앞면 오른쪽 끝 구멍에 밖에서 눌러 끼웁니다(딸깍). 와고 E(221-412)는 스위치 앞쪽 바닥 홈에 선 구멍이 배터리 문 쪽을 보게 눌러 끼웁니다. 스위치 선은 아직 꽂지 않습니다(F2).", 5.5, V_STRIP,
      ops=[("fly", "pswitch", (40, 0, 0), 0.3, 1.5), ("fly", "pswitch_tabs", (40, 0, 0), 0.3, 1.5), ("fly", "wago_E", (0, 0, 40), 2.2, 3.4)],
      labels=[("전원 스위치(O)", (P.PL_X - 4, P.SW_Y, P.SW_Z + 12), "base"), ("와고 E", (50, 79, P.PL_Z0 + 12), dict(base=True, t0=2.2))]),
    S("E4", "E4. AR 표식 카드 2장 끼우기", "hardware/ar_markers의 PDF를 100 %로 인쇄해 28 × 28 mm로 자르고, 받침 앞면 표식 받침에 위에서 끼웁니다. 방 쪽에서 볼 때 왼쪽 = ID 10, 오른쪽 = ID 11. 폰 AR이 이 두 장으로 수신기의 자리 · 방향 · 기울기를 잽니다.", 7.0, V_MARK,
      ops=[("opacity", "B1_plinth_tray", 1.0), ("fly", "marker_10", (0, 0, 45), 0.6, 2.2), ("fly", "marker_10_ink", (0, 0, 45), 0.6, 2.2),
           ("fly", "marker_11", (0, 0, 45), 2.6, 4.2), ("fly", "marker_11_ink", (0, 0, 45), 2.6, 4.2)],
      labels=[("ID 10", (P.PL_X, P.MARK_Y[0], P.MARK_Z + 16), "base"), ("ID 11", (P.PL_X, P.MARK_Y[1], P.MARK_Z + 16), "base")]),
    S("E5", "E5. 덮개판 왼쪽 탑에 S8 너트 2개", "덮개판(B2)을 손에 들고, 왼쪽 탑 축받이의 너트 홈 2곳(머리 쪽 면에서 열림)에 M3 너트(S8용)를 밀어 넣습니다. 축받이 뚜껑을 조일 때(F5) 이 너트를 씁니다.", 5.5,
      cam((0, -86, ZP + DECK_UP - 12), 70, 30, 340),
      ops=[("lift", DECK_SET, DECK_UP), ("fly", "B2_deck_towers", (0, 0, 70), 0.2, 1.4),
           ("fly", "S8n_0", (0, 25, 0), 2.0, 2.9), ("fly", "S8n_1", (0, 25, 0), 2.8, 3.7)],
      labels=[("S8 너트 홈 2곳", ("on", "B2_deck_towers", (16.0, YC_L + 4.0, ZP - 8.15)), dict(base=True, t0=1.8))]),
    S("E6", "E6. 감속기 · 모터를 입구에 대 보기 (모터 커넥터 방향)", "감속기 + 모터를 구동 탑 칸의 열린 쪽(+y) 입구에 대 보고 모터 커넥터가 어느 쪽을 보는지 적어 둡니다(그림의 모터는 탑 덮개 쪽). 칸 옆벽의 눌림 돌기를 지나도록 끝까지 밀어 넣지는 않습니다(돌기는 F7에서 한 번만 눌려야 감속기를 꽉 잡습니다). 모터 칸은 방 쪽 · 벽 쪽 틈이 2 mm뿐이라 커넥터는 탑 덮개 쪽이나 배터리 칸 쪽을 봐야 합니다.", 7.0,
      cam((0, 125, ZP + DECK_UP - 40), 40, 22, 470),
      ops=[("lift", DRIVE, DECK_UP), ("drive_set", 140.0), ("show", DRIVE),
           ("drive_to", 140.0, 36.0, 0.6, 2.4, "감속기 + 모터를 구동 탑 입구에 대 보기(눌림 돌기 앞까지만)"),
           ("drive_to", 36.0, 140.0, 4.4, 5.9, "커넥터 방향을 적고 다시 빼기"), ("hide_at", DRIVE, 6.6)],
      labels=[("모터 커넥터(탑 덮개 쪽, +y)", ("on", "motor", (0.0, 137.4, -196.0)), dict(base=True, t0=0.4, t1=4.4)),
              ("눌림 돌기 앞에서 멈춤 (F7에서 처음 지남)", ("on", "B2_deck_towers", (P.GB_POCKET_X - P.GB_RIB_H, 126.0, P.GB_RIB_Z[0])),
               dict(base=True, t0=2.4, t1=4.4)),
              ("모터 칸: 방 쪽 · 벽 쪽 틈 2 mm", ("on", "B2_deck_towers", (-23.0, 112.0, -186.0)), dict(base=True, t0=3.0, t1=4.4, side="left"))],
      note=[(2.8, "✓ 돌기 앞에서 멈춤"), (3.6, "✓ 커넥터 방향 적기")]),
    S("E7", "E7. 덮개판을 얹어 보기만 (S6은 아직)", "덮개판을 받침 통에 얹어 나사 자리 6곳이 맞는지 보고 다시 듭니다. 덮개판은 막힌 판이라 조이고 나면 받침 안에 손이 닿지 않으므로, 받침 안 선을 잇고 전압을 잰 뒤(F2 · F3)에 S6을 조입니다.", 6.0, V_DECKON,
      ops=[("lift_to", DECK_SET, DECK_UP, 0.0, 0.4, 2.0), ("lift_to_at", DECK_SET, 0.0, DECK_UP, 3.6, 5.2)],
      labels=[("나사 자리 6곳이 맞는지", (P.BOSS_PTS[1][0], P.BOSS_PTS[1][1], P.DECK_Z1), dict(base=True, t0=2.0, t1=3.6))]),
    S("E8", "E8. 줄 · 도르래 2개 · 스프링 · 배터리 틀(B6)", "덮개판을 덮기 전에 넣습니다. 배터리 칸 끝 벽 바깥에 623VV를 세워 S11(M3 × 12 접시머리)로, 뒤쪽 띠 기둥 위에 623VV를 눕혀 평와셔와 S12(M3 × 10)로 답니다. 스프링 먼 고리를 고정 블록 첫째 구멍에 큰 와셔와 S13(M3 × 10)으로 조이고, PE 4호 줄을 가까운 고리에 묶어 도르래 2 뒤 · 도르래 1 밑으로 감아 올린 뒤 끝을 받침 벽에 집게로 물려 둡니다. 배터리 틀을 칸에 넣습니다.", 15.5,
      cam((-28, 30, -222), 18, 58, 430),
      ops=[("hide", DECK_SET), ("fly", "pulley1", (0, 0, 60), 0.3, 1.4), ("screw", "S11", 1.5, 3.0),
           ("fly", "pulley2", (0, 0, 60), 3.2, 4.2), ("fly", "washer_s12", (0, 0, 60), 4.3, 5.0), ("screw", "S12", 5.1, 6.4),
           ("fly", "spring", (0, 0, 60), 6.6, 7.6), ("fly", "washer_s13", (0, 0, 60), 7.7, 8.3), ("screw", "S13", 8.4, 9.6),
           ("grow", "cord_wall", 9.8, 11.8), ("fly", "clip_wall", (0, 0, 40), 11.9, 12.7),
           ("fly", "B6_bank_sleeve", (0, 0, 120), 13.0, 14.6)],
      labels=[("도르래 1 (623VV, 세워서) · S11", (P.PUL1[0], P.PUL1[1], P.PUL1[2] + 7.0), dict(base=True, t0=0.6, t1=3.2)),
              ("도르래 2 (623VV, 눕혀서) · 와셔 · S12", (P.PUL2[0], P.PUL2[1], P.CORD_Z + 6.0), dict(base=True, t0=3.4, t1=6.6)),
              ("스프링 먼 고리 · 큰 와셔 · S13 (첫째 구멍)", (P.SPRING_X, P.ANCHOR_Y[0], P.ANCHOR_TOP + 6.0), dict(base=True, t0=6.8, t1=9.8)),
              ("줄: 스프링 → 도르래 2 뒤 → 도르래 1 밑 → 위", (P.SPRING_X + 4.0, 60.0, P.CORD_Z + 2.0), dict(base=True, t0=9.9, t1=12.8)),
              ("줄 끝: 받침 벽 위에 집게로", (-P.PL_X - 1.0, P.PUL_Y, P.DECK_Z0 + 8.0), dict(base=True, t0=12.0, t1=13.2, side="left")),
              ("배터리 틀(B6): 판스프링 면이 위", (0.0, 0.0, P.PL_Z0 + 24.0), dict(base=True, t0=13.6))],
      note=[(3.0, "✓ 도르래 1이 부드럽게 돎"), (6.4, "✓ 도르래 2가 돎"), (11.8, "✓ 줄이 V홈 안"), (14.8, "✓ 배터리 틀")]),
    S("F1", "F1. 머리를 받침 바로 앞에 세우고 선 6가닥을 내림 구멍에 꿰기", "머리를 받침 통 바로 앞에 같은 방향으로 붙여 세웁니다(속 빈 축이 배터리 문 쪽 끝). 덮개판을 손에 들고, 속 빈 축 아래 틈에서 나온 6가닥의 끝을 내림 구멍(10 × 7.1 mm)에 위에서 아래로 꿰어 받침 앞 칸으로 내립니다. 모터 선의 커넥터를 먼저 넣습니다. 축 끝에서 구멍까지 약 17 cm를 남깁니다.", 9.5,
      cam((60, -30, -160), -62, 20, 820),
      ops=[("show", DECK_SET), ("head_path", [(0.3, 0.0, 260.0), (2.2, HEAD_FRONT[0], 200.0), (3.9, HEAD_FRONT[0], HEAD_FRONT[1])],
            "머리를 받침 통 바로 앞에 같은 방향으로 붙여 세우기"), ("opacity", "B2_deck_towers", 0.55)]
      + grow(BW_LO[2:], 4.2, 6.0) + grow(BW_LO[:2], 4.6, 6.4) + grow(BW_DROP[2:], 6.4, 7.6) + grow(BW_DROP[:2], 6.8, 8.0),
      labels=[("속 빈 축 아래 틈에서 나온 6가닥", out_end_pt(), dict(t0=4.0)),
              ("덮개판 내림 구멍(판은 둘레가 막힘, 위에서 꿰기)", ("on", "B2_deck_towers", (50.0, -91.0, P.DECK_Z1 + 2.0)), dict(base=True, t0=5.6))]),
    S("F2", "F2. 덮개판을 세워 둔 채 받침 안 선 잇기 · 모터 선 묶기", "덮개판의 왼쪽 끝을 받침 통 왼쪽 끝 벽에 걸쳐 세워 기대어 둡니다. 스위치가 꺼져(O) 있고 보조배터리가 빠져 있는지 본 뒤, 검정(P3)은 PD 트리거 출력 −에, 빨강(P2)은 와고 E에, SW1은 와고 E(P2 옆)에, SW2는 PD 트리거 출력 +에 잇습니다. 모터 선은 앞 칸 바닥을 따라 보내 모터 칸 앞 묶음 자리에 타이로 묶고, 남는 길이는 앞 칸 가운데 묶음 자리에 둥글게 감아 묶습니다.", 14.0,
      cam((35, 20, -222), 160, 58, 470),
      ops=[("opacity", "B1_plinth_tray", 0.6), ("lift_to", DECK_SET, DECK_UP, 0.0, 0.3, 2.2),
           ("deck_turn", DECK_SET, 0.0, DECK_TURN, 0.3, 2.2, "덮개판의 왼쪽 끝을 받침 통 왼쪽 끝 벽에 걸쳐 세우고 조금 젖혀 기대어 두기"),
           ("grow", "bgnd_tail", 2.6, 4.0), ("grow", "b9v_tail", 4.1, 5.5), ("grow", "bsw_a", 5.7, 6.6), ("grow", "b9v_sw", 6.8, 8.2)]
      + [("grow", n, 8.4, 11.8) for n in BW_TAIL[2:]] + [("fly", "tie_p4", (0, 0, 25), 12.0, 12.6), ("fly", "tie_coil", (0, 0, 25), 12.8, 13.4)],
      labels=[("P3 → PD 트리거 출력 −", (P.PD_C[0] + 1.5, P.PD_ROOM[3] - 4.0, P.PL_Z0 + 13.0), dict(base=True, t0=2.6, t1=4.1)),
              ("P2 → 와고 E", (P.WAGO_E[0] + 3.3, P.WAGO_E[2], P.PL_Z0 + 7.0), dict(base=True, t0=4.1, t1=5.7)),
              ("SW1 → 와고 E", (P.WAGO_E[0] + 9.8, P.WAGO_E[2], P.PL_Z0 + 7.0), dict(base=True, t0=5.7, t1=6.8)),
              ("SW2 → PD 트리거 출력 +", (P.PD_C[0] - 1.5, P.PD_ROOM[3] - 4.0, P.PL_Z0 + 13.0), dict(base=True, t0=6.8, t1=8.4)),
              ("모터 선: 앞 칸 바닥을 따라", (61.0, -40.0, P.PL_Z0 + P.PL_FLOOR + 1.0), dict(base=True, t0=8.6, t1=12.0)),
              ("묶음 자리 1: 모터 칸 앞 바닥", (P.TIE_P4[0], P.TIE_P4[1], P.PL_Z0 + P.PL_FLOOR + 8.0), dict(base=True, t0=12.0)),
              ("묶음 자리 2: 남는 길이를 감아 묶기", (P.TIE_COIL[0], P.TIE_COIL[1], P.PL_Z0 + P.PL_FLOOR + 12.0), dict(base=True, t0=12.8, side="left"))],
      note=[(4.0, "✓ P3 → PD −"), (5.5, "✓ P2 → 와고 E"), (6.6, "✓ SW1 → 와고 E"), (8.2, "✓ SW2 → PD +"), (13.4, "✓ 모터 선 묶음 2곳")]),
    S("F3", "F3. 전압 재기 · 줄 끝 위로 · 덮개판 덮고 S6 6개", "보조배터리를 배터리 틀에 잠시 넣고 P1을 꽂습니다. 스위치를 끈 채(O) 와고 E와 PD 트리거 출력 − 사이가 0 V인지 잽니다(아니면 켜지 않고 P3 · SW2를 다시 봄). 켠 전압 14.3~15.7 V는 P1을 뺀 뒤 스위치를 켜고(I) P1을 다시 꽂아 잽니다. 끄고 P1과 배터리를 뺀 뒤, 줄 끝을 덮개판 모터 칸 뒤쪽으로 꿰면서 덮고 탑 위에 다시 물린 다음 S6 6개로 조입니다.", 12.5,
      fit_view(corners((-80.0, -94.0, P.PL_Z0), (82.0, 143.5, P.DECK_Z1)) + [(-P.CORD_R, P.PUL_Y, P.TOWER_R_TOP + 12.0)], 160, 60, (40, 92, 940, 520)),
      # 12-22: the whole deck with its six S6 and the clip on the tower, left of the list and over the caption of four lines (before: cam((10, 25, -218), 160, 60, 540), one S6 behind the caption)
      ops=[("fly", "bank", (0, -200, 0), 0.3, 1.5), ("fly", "bank_label", (0, -200, 0), 0.3, 1.5),
           ("fly_out", "bank", (0, -200, 0), 3.6, 4.4), ("fly_out", "bank_label", (0, -200, 0), 3.6, 4.4),
           ("deck_turn", DECK_SET, DECK_TURN, 0.0, 4.6, 6.2, "덮개판을 받침 통에 내려 덮기(줄 끝은 모터 칸 뒤쪽 가장자리로 위로 꿰기)"),
           ("reshape", ["cord_wall", "clip_wall"], ["cord_up", "clip_top"], 5.4),
           ("opacity_at", "B1_plinth_tray", 1.0, 6.2), ("opacity_at", "B2_deck_towers", 1.0, 6.2)] + screws("S6", 6, 6.8, 12.0),
      labels=[("와고 E", (P.WAGO_E[0] + 6.5, P.WAGO_E[2] + 9.0, P.PL_Z0 + 9.0), dict(base=True, t0=1.6, t1=4.4)),
              ("PD 트리거 출력 −", (P.PD_C[0] + 1.5, P.PD_ROOM[3] - 4.0, P.PL_Z0 + 13.0), dict(base=True, t0=1.6, t1=4.4)),
              ("줄 끝: 탑 위에 집게로", (-P.CORD_R, P.PUL_Y, P.TOWER_R_TOP + 12.0), dict(base=True, t0=6.2, t1=8.6))],
      note=[(2.0, "✓ 스위치 O: 0 V"), (2.9, "✓ 스위치 I: 14.3~15.7 V"), (3.8, "✓ 끄고 P1 · 배터리 빼기")]),
    S("F4a", "F4a. 줄 감는 고리(H23)를 허브 보스에", "머리를 얹기 직전에 줄 감는 고리(H23)를 허브 보스에 바깥에서 밀어 끼웁니다. 고리 안쪽의 홈을 보스의 키 돌기(축 뒤쪽, 수평에서 20° 위)에 맞추고, 트인 쪽이 위와 앞을 보게 해서 S2 · S2b 구멍과 S1 머리 하나가 트인 곳에 오게 합니다. 고리가 허브 턱에 닿을 때까지 밉니다.", 5.0,
      cam((HEAD_FRONT[0], 88.0, ZP + HEAD_FRONT[1]), 55, 22, 260),
      ops=[("fly", "H23_drum", (0, 45, 0), 0.4, 2.2)],
      labels=[("줄 감는 고리(H23)", (-P.CORD_R, P.CORD_Y + 40.0, ZP), dict(t0=0.5, t1=2.2, side="left")),
              ("트인 쪽: 위 · 앞 (S2 · S2b가 보임)", (6.0, P.CORD_Y, ZP + 22.0), dict(t0=2.4))],
      note=[(3.0, "✓ 고리가 허브 턱에 닿음")]),
    S("F4b", "F4b. 머리를 탑에 얹고 선을 홈에 · 선 홈 덮개(B8)", "머리를 두 손으로 들어, 선이 당겨지지 않게 받침 쪽으로 가져오며 탑 위로 옮깁니다. 속 빈 축을 왼쪽 탑의 반달 축받이에, 허브를 오른쪽 탑 벽 앞에 내려놓습니다(오른쪽은 손으로 받침). 6가닥을 탑 바깥 면의 홈, 아래 가로 홈, 내림 구멍 쪽 세로 홈에 차례로 눌러 넣고, 축 아래에 3 cm쯤 여유를 둔 뒤 선 홈 덮개(B8)를 눌러 끼웁니다. 줄이 고리 밑에 깔리지 않게 합니다.", 9.0,
      cam((40, -50, -150), -58, 20, 640),
      ops=[("hide_at", BW_LO, 0.3), ("head_path", [(0.3, HEAD_FRONT[0], HEAD_FRONT[1]), (1.7, HEAD_FRONT[0], 120.0), (3.2, 0.0, 120.0), (4.6, 0.0, 0.0)],
                                             "머리를 들어 탑 위로 옮겨 내려놓기: 속 빈 축은 왼쪽 탑 축받이에, 허브는 오른쪽 탑 벽 앞에"),
           ("press_in", BWIRES, (0, -22, 0), 4.9, 6.1, "선 6가닥을 탑 바깥 면의 홈, 아래 가로 홈, 내림 구멍 쪽 세로 홈에 눌러 넣기"),
           ("fly", "B8_groove_cover", (0, -30, 0), 6.5, 7.7)],
      labels=[("탑 홈", (0, -91, -140), dict(base=True, t0=4.9, t1=7.0)), ("아래 가로 홈", (26, -91, -160), dict(base=True, t0=5.2, t1=7.0)),
              ("내림 구멍 쪽 세로 홈", (50, -91, -185), dict(base=True, t0=5.5, t1=7.0)),
              ("선 홈 덮개(B8)", (0, -93, -150), dict(base=True, t0=7.0))]),
    S("F5", "F5. 축받이 뚜껑 · S8 (M3 × 20) 2개 · 볼 플런저 BP3 · 축 고리(H6)", "축받이 뚜껑(B5)을 덮고 S8 2개를 위에서 넣어 E5의 너트에 조입니다. 뚜껑 위 구멍에 볼 플런저 BP3을 2.5 mm 육각 렌치로 돌려 넣어, 볼이 축에 닿아 렌치가 무거워지는 자리에서 멈추고 한 바퀴 되돌려 풉니다(볼 0.2 mm 눌림, 약 7 N). 축 끝 홈에 축 고리(H6)를 벌어진 쪽이 아래로 가게 끼우고, 감속기를 넣기 전에 머리를 앞뒤로 40°까지 천천히 기울여 선이 당겨지지 않는지 봅니다.", 9.8, V_TRUN,
      ops=[("fly", "B5_tower_cap", (0, 0, 50), 0.2, 1.4)] + screws("S8", 2, 1.6, 4.6)
      + [("screw_part", "BP3", 4.8, 6.6, 1.031), ("screw_part", "BP3", 6.8, 7.6, 1.0, 1.031), ("fly", "H6_trunnion_clip", (0, -30, 0), 8.0, 9.4)],
      labels=[("BP3: 끝까지 → 한 바퀴 풀기", (0.0, YC_L, ZP + 21.0), dict(base=True, t0=4.8, t1=8.0)),
              ("축 고리: 벌어진 쪽이 아래", (0.0, -92.2, ZP + 13.0), dict(base=True, t0=8.0)),
              ("선 홈 덮개의 혀", (0.0, -92.0, ZP - 12.0), dict(base=True, t0=9.4, side="left"))],
      note=[(6.6, "✓ 볼이 축에 닿음"), (7.6, "✓ 한 바퀴 풀기 (0.2 mm 눌림)")]),
    S("F6", "F6. 모터 선 (커넥터 방향 보기)", "스위치가 꺼져 있고 보조배터리가 빠져 있는지 봅니다. 모터 커넥터가 배터리 칸 쪽을 보는 모터는 감속기 + 모터를 탑 입구에 걸쳐 든 채 지금 꽂습니다. 그림처럼 탑 덮개 쪽을 보는 모터는 감속기를 다 넣은 뒤(F7) 받침 오른쪽 끝의 열린 곳으로 손을 넣어 꽂습니다.", 5.5,
      cam((5, 170, -165), 45, 24, 560),
      ops=[("lift", DRIVE, 0.0), ("drive_set", 140.0)] + [("fly", n, (0, 60, 0), 0.3, 1.6) for n in DRIVE]
      + [("opacity", "B2_deck_towers", 0.35), ("opacity", "B1_plinth_tray", 0.55)],
      labels=[("모터 커넥터(탑 덮개 쪽)", (0.0, 277.0, -196.0), dict(base=True, t0=1.6)),
              ("모터 선 끝: 탑 덮개 자리 앞", (0.0, 139.5, P.DECK_Z0 - 6.0), dict(base=True, t0=2.2))]),
    S("F7", "F7. 감속기 · 모터 밀어 넣기 · 모터 선 꽂기", "열린 쪽에서 밀어 넣습니다(모터는 아래 모터 칸으로). 넣는 동안 탑 위에 물려 둔 줄을 살짝 당겨 칸 끝 벽에 붙여 둡니다(모터와 약 2 mm). 칸 옆벽의 눌림 돌기(양쪽 2줄씩)부터는 감속기를 벽에 나란히 대고 단단히 밉니다. 출력축이 탑 벽 축받이(8.2 mm)를 지나면 머리를 천천히 앞뒤로 돌려 D축 평면을 허브 구멍에 맞춥니다. 모터 선이 끼지 않는지 보고, 다 넣은 뒤 받침 오른쪽 끝의 열린 곳으로 손을 넣어 모터 선을 모터에 꽂습니다.", 10.0, V_DRIVEIN,
      ops=[("slide_drive", 140.0, 0.3, 6.0)] + grow(BW_END, 6.4, 8.0),
      labels=[("눌림 돌기(양쪽 2줄씩)", (P.GB_POCKET_X - P.GB_RIB_H, 110.0, P.GB_RIB_Z[0]), dict(base=True, t0=3.0, t1=6.4)),
              ("축받이 8.2 mm", (0.0, 90.5, ZP - 4.1), dict(base=True, t0=4.6, t1=8.0, side="left")),
              ("줄: 칸 끝 벽에 붙여 곧게 (모터와 약 2 mm)", (-P.CORD_R, P.PUL_Y, -172.0), dict(base=True, t0=0.6, t1=3.0, side="left")),
              ("모터 선을 모터에 꽂기", (0.0, 134.5, -199.0), dict(base=True, t0=6.4))]),
    S("F8", "F8. 틈 게이지(T1)로 허브 자리 맞추고 S2 · S2b 조이기", "머리를 0°로 두고 틈 게이지(T1, 0.8 mm)를 허브 면과 탑 벽 사이에 위에서 끼웁니다. 머리를 탑 쪽으로 지그시 밀어 허브 면이 게이지에 닿게 한 채(플런저 2개 약 15 N), 위에서 S2(M3 × 12)를 먼저, 앞에서 S2b(M3 × 10)를 조입니다. 게이지를 뽑으면 플런저 볼이 탑 벽을 0.2 mm 눌러 축이 옆으로 놀지 않습니다. 머리 끝을 밀어 허브에서 딸깍 소리가 없는지 봅니다.", 10.0, V_HUBF,
      ops=[("opacity", "B2_deck_towers", 1.0), ("opacity", "B1_plinth_tray", 1.0), ("fly", "T1_gap_gauge", (0, 0, 60), 0.3, 1.5),
           ("screw_part", "S2", 2.0, 4.4, 1.0, 0.6), ("screw_part", "S2b", 4.8, 7.2, 1.0, 0.6), ("fly_out", "T1_gap_gauge", (0, 0, 60), 7.8, 9.0)],
      labels=[("틈 게이지 T1 (0.8 mm)", (-8.0, P.HUB_FACE + 0.4, P.TOWER_R_TOP + 14.0), dict(base=True, t0=0.6, t1=2.0)),
              ("머리를 탑 쪽으로 지그시 밀기", (30.0, 60.0, ZP + 30.0), dict(t0=1.5, t1=7.4)),
              ("S2 (위에서)", (0, 85.6, ZP + 16), dict(t0=2.0)), ("S2b (앞에서)", (14.5, 85.6, ZP - 4.0), dict(t0=4.8))],
      note=[(7.4, "✓ S2 · S2b 단단히"), (9.2, "✓ 게이지 뽑기: 틈 0.8 mm")]),
    S("F9", "F9. 탑 덮개 · S7 (M3 × 12) 4개", "덮개를 대고 4개를 조입니다(구멍에 스스로 나사산을 냅니다).", 6.0, V_BASER,
      ops=[("fly", "B3_tower_cover", (0, 60, 0), 0.2, 1.4)] + screws("S7", 4, 1.6, 5.6)),
    S("F10", "F10. 보조배터리 · P1 · 문", "배터리 문(B4)을 열고 보조배터리를 배터리 틀(E8에서 넣어 둠) 안으로 밀어 넣습니다(USB-C 단자가 문 쪽). 판스프링 기둥 4개가 배터리 윗면을 눌러 조금 빡빡합니다. 안쪽 끝 막대에 닿을 때까지 밀고 P1 케이블을 꽂은 뒤 문을 끼워 닫습니다. 받침을 들고 흔들어 배터리가 덜컹거리지 않는지 봅니다(누르는 힘 6~18 N, 계산값).", 6.5, V_BASEL,
      ops=[("opacity", "B2_deck_towers", 0.35), ("opacity", "B1_plinth_tray", 0.55),
           ("fly", "bank", (0, -200, 0), 0.3, 2.3), ("fly", "bank_label", (0, -200, 0), 0.3, 2.3), ("fly", "B4_battery_door", (0, -60, 0), 2.7, 3.9),
           ("opacity_at", "B2_deck_towers", 1.0, 4.4), ("opacity_at", "B1_plinth_tray", 1.0, 4.4)],
      labels=[("판스프링 기둥 4개가 배터리 윗면을 누름", (P.BANK_LEAF_X, -20.0, P.PL_Z0 + P.PL_FLOOR + P.BANK[2]), dict(base=True, t0=1.6, t1=4.4))],
      note=[(5.2, "✓ 흔들어도 덜컹거리지 않음")]),
    S("G1a", "G1a. 켜기 · 켤 때 튐 보기 · 0° → +5° → 0°", "스위치를 켜 둔 채(I) 보조배터리 케이블을 꽂아 켭니다(드라이버 전원이 오르는 빠르기를 재서 권고 안인 것을 본 뒤에는 스위치로 켭니다, 배선표 2.4절). 켤 때 머리가 튀지 않는지 세 번 보고(ADXL345 각도가 0.1° 안에서 같아야 함), 모터를 0° → +5° → 0°로 조금 돌려 본 뒤 SP16T 17상태 시험을 합니다(배선표 4절 7 · 8단계).", 6.5, V_NOD,
      ops=[("nod_path", [(0.5, 0.0), (2.0, 5.0), (3.6, 5.0), (5.0, 0.0)])],
      note=[(1.0, "✓ 켤 때 튐 없음 (세 번)"), (5.2, "✓ 0° · +5° · 0°"), (6.0, "✓ SP16T 17상태")]),
    S("G1b", "G1b. 줄 묶기 (−40°에서)", "머리를 −40°(위를 보는 쪽 끝)로 보내고 드라이버를 켠 채 둡니다. 탑 위에 물려 둔 줄 끝을 풀어 위로 곧게 살짝 당기고(0.5 kg보다 약하게), 고리 끝 블록의 트인 쪽 면에 맞춰 줄에 표시합니다. 표시 자리에 8자 매듭을 두 번 겹쳐 짓고, 줄을 고리 홈에 감아 매듭 앞의 줄을 블록 틈에 밀어 넣습니다. 머리를 +40°까지 천천히 보내면 줄이 고리에 약 30 mm 더 감기며 스프링을 늘입니다.", 16.8,
      cam((-35, 40, -168), 150, 26, 520),
      ops=[("opacity", "B2_deck_towers", 0.35), ("opacity", "B1_plinth_tray", 0.5), ("opacity", "B3_tower_cover", 0.35),
           ("nod_path", [(0.4, 0.0), (3.0, -40.0), (8.5, -40.0), (12.0, 40.0), (14.5, -40.0), (16.3, 0.0)]),
           ("reshape", ["cord_up", "clip_top"], ["cord_tied", "cord_wrap", "cord_knot"], 5.0),
           ("opacity_at", "B2_deck_towers", 1.0, 16.4), ("opacity_at", "B1_plinth_tray", 1.0, 16.4), ("opacity_at", "B3_tower_cover", 1.0, 16.4)],
      labels=[("줄 끝을 풀어 위로 곧게 (0.5 kg보다 약하게)", (-P.CORD_R, P.PUL_Y, P.TOWER_R_TOP + 10.0), dict(base=True, t0=3.0, t1=5.0)),
              ("8자 매듭 두 번 → 끝 블록 틈에", (P.CORD_R * math.cos(math.radians(WRAP[0])), P.CORD_Y, ZP + P.CORD_R * math.sin(math.radians(WRAP[0]))),
               dict(t0=5.0, t1=8.6)),
              ("+40°: 줄이 약 30 mm 더 감기고 스프링이 늘어남", (P.SPRING_X, 30.0, P.CORD_Z + 6.0), dict(base=True, t0=9.0, t1=14.6))],
      note=[(8.6, "✓ 줄 묶음 (−40°)"), (12.2, "✓ +40°: 스프링 30 mm 늘어남"), (16.4, "✓ 줄이 홈 · 틈에 그대로")]),
    S("G1c", "G1c. 끄덕여 보기 −40° · 0° · +40° · 밀어 보기", "앱으로 끄덕여 날개 · 잠금 고리 · 상자가 받침에 닿지 않는지(계산 3 mm 넘게 떨어짐), 선이 당겨지지 않는지, 줄이 고리 홈에 그대로 있는지, U.FL이 빠지지 않는지 봅니다. 드라이버를 끈 채 −40° · 0° · +40°에서 머리 끝을 밀었다 놓아 0.1° 안으로 돌아오는지, 1분 두어 0.1° 넘게 밀리지 않는지 봅니다. 0°에는 양쪽에서 들어와 선 각도의 차가 0.1° 안인지 봅니다.", 13.0, V_NOD,
      ops=[("nod", None)]),
    S("G2", "G2. 머리 덮개 씌우기 · 처마 밑 판 2장 · N1 다시 조이기", "뚜껑의 N1 4개를 풀고, 처마 밑 판(H22) 2장의 핀을 뚜껑 앞뒤 구멍에 꽂습니다. 덮개(H21)를 위에서 씌워 네 모서리를 맞추고, 같은 N1 4개를 덮개 모서리 구멍으로 넣어 조입니다. 한 번 더 끄덕여 보고, 보정표는 덮개를 씌운 채로 만듭니다.", 11.0, V_COVER,
      ops=[("screw", f"N1_{i}", 0.3 + 0.25 * i, 1.2 + 0.25 * i, 0.0, 1.0) for i in range(4)] + [("hide_at", [f"N1_{i}" for i in range(4)], 2.1),
           ("fly", "H22_cover_soffit", (45, 0, 30), 2.3, 3.4), ("fly", "H22_cover_soffit_back", (-45, 0, 30), 2.7, 3.8),
           ("fly", "H21_head_cover", (0, 0, 210), 4.2, 6.8)] + screws("N1c", 4, 7.2, 10.4),
      labels=[("처마 밑 판(핀 2개)", (66.0, 0.0, Z_TOP + 1.0), dict(side="left")), ("N1 (덮개 모서리 구멍으로)", (P.LID_SX, P.LID_SY, Z_TOP + 6.0))]),
    S("G3", "완성  가로 23.8 × 세로 16 × 높이 31.1 cm, 약 2.5 kg(계산값)", "보조배터리(고리 면에서 200 mm 넘게 아래)와 모터가 받침 안에 들어갑니다. 받침 안에 숨긴 줄과 스프링이 머리를 늘 뒤로 당겨 기어 틈이 한쪽에 붙어 있습니다. 받침 앞뒤 아래 모서리의 홈을 잡고 듭니다. 가구 위에 세우면 폰 AR이 앞면 표식 2장으로 자리와 방향을 잽니다. 끌 때는 앱에서 먼저 끈 뒤 스위치를 내립니다.", 8.0, V_DONE,
      ops=[("orbit", 70.0)]),
    S("H1", "H. 벽에 걸 때: 벽 거치대 + 흡착판 2개 + 안전끈", "매끈한 타일 · 유리는 레버식 흡착판 2개(M6 × 10 볼트로 닮), 페인트 · 벽지는 떼어지는 접착 띠, 자기 시설은 키홀에 나사. 받침은 앞면(AR 표식)이 방 쪽을 볼 때만 거치대 돌기 2개에 끼워집니다(돌기 밑 45° 살이 구멍 입구 홈에 들어감). 축은 벽에서 175 mm(−40°에서 덮개가 벽과 10 mm).", 8.0, V_WALL,
      ops=[("show", ["wall"]), ("fly", "W1_wall_bracket", (0, 0, 80), 0.3, 1.8), ("fly", "cup_0", (-40, 0, 0), 2.0, 3.0),
           ("fly", "cup_1", (-40, 0, 0), 2.3, 3.3), ("whole_fly", (0, 0, 120), 3.6, 6.0), ("grow", "lanyard", 6.0, 7.6)]),
    S("H2", "큰 흡착판 하나는 권하지 않습니다", "약 2.5 kg이 벽에서 17 cm 넘게 떨어져 있어 위쪽 흡착판이 벽에서 떨어지려는 힘(계산 약 36 N)을 받습니다. 한 점이면 돌아가거나 바람이 빠질 때 통째로 떨어집니다.", 6.0, V_WALL,
      ops=[]),
]

INTRO_TEXT = ("조립에 쓰는 부품을 하나씩 봅니다. 왼쪽 3D 모양은 설계값으로 그린 그림이고, 사진은 판매 페이지 사진입니다(우리 부품 사진이 아님). "
              "CM4 · 기울기 센서 · 분배기 · 보조배터리는 3D 모양의 한 면에도 그 사진을 붙였습니다. 수량은 수신기 1대 기준입니다.")
INTRO_TEXT_PRINT = ("직접 출력하는 부품을 하나씩 봅니다. 왼쪽 3D 모양은 설계값으로 그린 그림입니다. 출력 부품은 사진 대신 출력 판과 크기를 적었습니다. "
                    "수량은 수신기 1대 기준입니다.")


def intro_steps():
    """P1..P6: the parts introduction (parts_intro_cards.py), one card per part."""
    import parts_intro_cards as IP
    out = []
    for code, title, kind, entries, dur in IP.steps():
        st_ = S(code, title, INTRO_TEXT_PRINT if kind == IP.PRINT else INTRO_TEXT, dur, V_FRONT)
        st_["intro"] = True
        out.append(st_)
    return out


STEPS[1:1] = intro_steps()


def measure_steps():
    """M1..M6 (12-16): what to measure on the bought parts before the plates drawn around them are printed
    (measure_cards.py), one card per part, between the parts introduction and A1. The step list is made here, at import;
    the points of the dimension lines come from the scene after build() (measure_intro())."""
    import measure_cards as MC
    out = []
    for code, title, text, cards, dur in MC.steps(sys.modules[__name__]):
        st_ = S(code, title, text, dur, V_FRONT)
        st_["intro"] = True
        st_["measure"] = True
        out.append(st_)
    return out


def measure_intro():
    """code -> dict(title, kind, dur, cards) of the M steps, with the dimension lines on the parts (after build())."""
    import measure_cards as MC
    return {code: dict(title=title, kind=MC.MEASURE, dur=dur, cards=cards)
            for code, title, text, cards, dur in MC.steps(sys.modules[__name__])}


_A1 = next(i for i, st_ in enumerate(STEPS) if st_["code"] == "A1")
STEPS[_A1:_A1] = measure_steps()


# ---------------------------------------------------------------- runtime state
class State:
    def __init__(self):
        self.visible = set()
        self.opacity = {}
        self.lift = {}            # name -> z offset (exploded lid group)
        self.head_dz = 0.0        # head away from the base (E steps)
        self.head_dx = 0.0        # 12-16: head toward the room (F1-F3: it stands on the table in front of the base)
        self.whole = np.zeros(3)  # whole receiver offset (H1)
        self.nod = 0.0
        self.swapped = set()
        self.drive_dy = 0.0
        self.persist = {}         # name -> offset kept after a step (screws left half way)
        self.spin = {}            # name -> turn kept after a step (twist rings)
        self.grow = {}            # wire name -> grown part (0..1), kept between steps (12-15: a cable grows over D7a-c)


def head_names():
    return [n for n, it in SCENE.items() if it.group == "head"]


def place(it, st, extra=(0, 0, 0), spin=0.0):
    """Set the user transform of an item: nod (head), lifts, offsets."""
    t = vtk.vtkTransform()
    t.PostMultiply()
    if spin and getattr(it, "axis", None) is not None:
        t.Translate(*(-it.head))
        t.RotateWXYZ(spin, *it.axis)
        t.Translate(*it.head)
    off = np.array(extra, float) + np.array([0, 0, st.lift.get(it.name, 0.0)])
    if it.group == "drive":
        off = off + np.array([0, st.drive_dy, 0])
    t.Translate(*off)
    if it.group == "head":
        t.Translate(0, 0, -ZP)
        t.RotateY(st.nod)
        t.Translate(0, 0, ZP)
        t.Translate(st.head_dx, 0, st.head_dz)
    if it.group != "wallplane" and it.group != "wall":
        t.Translate(*st.whole)
    it.actor.SetUserTransform(t)


def apply(st, t, step, frames_t):
    """Draw the state of `step` at time t (s).  Ops that started before t are applied."""
    extras = {}
    spins = {}
    for op in step["ops"]:
        k = op[0]
        if k == "fly":
            _, n, off, t0, t1 = op
            if t >= t0:
                st.visible.add(n)
            f = ease((t - t0) / max(1e-6, t1 - t0))
            extras[n] = (1 - f) * np.array(off, float)
            if t < t0:
                SCENE[n].actor.VisibilityOff()
        elif k == "ring_set":
            st.spin[op[1]] = op[2]
        elif k == "ring_turn":
            _, n, a0, a1, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            spins[n] = a0 + (a1 - a0) * f
            if t >= t1:
                st.spin[n] = a1
        elif k == "fly2":
            _, ns, off0, off1, t0, t1, t2 = op
            for n in ns:
                if t >= t0:
                    st.visible.add(n)
                if t < t1:
                    f = ease((t - t0) / max(1e-6, t1 - t0))
                    extras[n] = (1 - f) * np.array(off0, float) + f * np.array(off1, float)
                else:
                    f = ease((t - t1) / max(1e-6, t2 - t1))
                    extras[n] = (1 - f) * np.array(off1, float)
                if t < t0:
                    SCENE[n].actor.VisibilityOff()
        elif k == "show_fly":
            _, ns, off, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                st.visible.add(n)
                extras[n] = (1 - f) * np.array(off, float)
        elif k == "screw" or k == "screw_part":
            n, t0, t1 = op[1], op[2], op[3]
            frac_end = op[4] if len(op) > 4 else 1.0
            frac_start = op[5] if len(op) > 5 else 0.0
            it = SCENE[n]
            if t < t0 and n in extras:            # 12-19 night: a second op on the same screw waits for its start (BP3)
                continue
            if t >= t0:
                st.visible.add(n)
            f = frac_start + (frac_end - frac_start) * ease((t - t0) / max(1e-6, t1 - t0))
            dist = (it.length + 18.0) * (1.0 - f)
            extras[n] = -it.axis * dist
            spins[n] = -720.0 * f if f > 0.4 else 0.0
            if k == "screw_part":
                st.persist[n] = extras[n] if frac_end < 1.0 else np.zeros(3)
        elif k == "carry":                    # 12-19 night: parts held in the hand at an offset from ts, brought in between t0 and t1
            _, ns, off, ts, t0, t1 = op[:6]
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                if t >= ts:
                    st.visible.add(n)
                    extras[n] = (1 - f) * np.array(off, float)
        elif k == "screw_carry":              # ... a screw turned into such a held part (t0..t1), then carried in with it (tm0..tm1)
            _, n, off, t0, t1, tm0, tm1 = op[:7]
            it = SCENE[n]
            if t >= t0:
                st.visible.add(n)
            f = ease((t - t0) / max(1e-6, t1 - t0))
            g = ease((t - tm0) / max(1e-6, tm1 - tm0))
            extras[n] = -it.axis * (it.length + 18.0) * (1.0 - f) + (1 - g) * np.array(off, float)
            spins[n] = -720.0 * f if f > 0.4 else 0.0
        elif k == "fly_out":                  # ... a part taken away (the gap gauge T1 after F8)
            _, n, off, t0, t1 = op[:5]
            if t >= t0:
                f = ease((t - t0) / max(1e-6, t1 - t0))
                if t < t1:
                    st.visible.add(n)
                    extras[n] = f * np.array(off, float)
                else:
                    st.visible.discard(n)
        elif k == "nod_path":                 # ... the head nodded through (t, deg) points (G1a, G1b)
            pts_ = op[1]
            if t <= pts_[0][0]:
                st.nod = pts_[0][1]
            elif t >= pts_[-1][0]:
                st.nod = pts_[-1][1]
            else:
                for (ta, da), (tb, db) in zip(pts_[:-1], pts_[1:]):
                    if ta <= t <= tb:
                        st.nod = da + (db - da) * ease((t - ta) / max(1e-6, tb - ta))
                        break
        elif k == "reshape":                  # ... one shape of an item for another at t0 (the cord: clipped, threaded up, tied)
            _, olds, news, t0 = op[:4]
            if t >= t0:
                for n in olds:
                    st.visible.discard(n)
                for n in news:
                    st.visible.add(n)
        elif k == "show_at":
            if t >= op[2]:
                for n in op[1]:
                    st.visible.add(n)
        elif k == "grow":
            _, n, t0, t1 = op
            if t >= t0:
                st.visible.add(n)
                if SCENE[n].wire is not None:
                    st.grow[n] = min(1.0, (t - t0) / max(1e-6, t1 - t0))
        elif k == "grow_seg":                 # 12-15: grow a wire from one of its points to another (v1 = -1: to its end)
            _, n, v0, v1, t0, t1 = op
            if t >= t0:
                st.visible.add(n)
                L, kn = polyline_len(SCENE[n].curve), SCENE[n].knot
                f0, f1 = L[kn[v0]] / L[-1], (1.0 if v1 == -1 else L[kn[v1]] / L[-1])
                st.grow[n] = f0 + (f1 - f0) * min(1.0, (t - t0) / max(1e-6, t1 - t0))
        elif k == "show":
            for n in op[1]:
                st.visible.add(n)
        elif k == "drive_set":
            st.drive_dy = op[1]
        elif k == "hide_all":
            st.visible.clear()
        elif k == "hide":
            for n in op[1]:
                st.visible.discard(n)
        elif k == "hide_at":
            if t >= op[2]:
                for n in op[1]:
                    st.visible.discard(n)
        elif k == "swap":
            _, a, b, t0 = op
            if t >= t0:
                st.visible.discard(a)
                st.visible.add(b)
        elif k == "opacity":
            SCENE[op[1]].actor.GetProperty().SetOpacity(op[2])
        elif k == "opacity_at":
            if t >= op[3]:
                SCENE[op[1]].actor.GetProperty().SetOpacity(op[2])
        elif k == "lift":
            for n in op[1]:
                st.lift[n] = op[2]
        elif k == "unlift":
            _, _, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in list(st.lift):
                st.lift[n] = 70.0 * (1 - f)
            if f >= 1.0:
                st.lift = {}
        elif k == "lift_to":                  # 12-15: move lifted parts (None: all of them) from h0 to h1 between t0 and t1
            _, ns, h0, h1, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in (list(st.lift) if ns is None else ns):
                st.lift[n] = h0 + (h1 - h0) * f
                if f >= 1.0 and h1 == 0.0:
                    st.lift.pop(n, None)
        elif k == "lift_to_at":               # 12-15: lift_to that waits for t0 (D12: shelf first, then the lid)
            _, ns, h0, h1, t0, t1 = op
            if t >= t0:
                f = ease((t - t0) / max(1e-6, t1 - t0))
                for n in (list(st.lift) if ns is None else ns):
                    st.lift[n] = h0 + (h1 - h0) * f
                    if f >= 1.0 and h1 == 0.0:
                        st.lift.pop(n, None)
        elif k == "away_head":
            st.head_dz = op[1]
        elif k == "head_down":
            _, _, t0, t1 = op
            st.head_dz = 260.0 * (1 - ease((t - t0) / max(1e-6, t1 - t0)))
        elif k == "head_path":                # 12-16: the head goes through (t, x offset, z offset) points (F1, F4)
            pts_ = op[1]
            for (ta, xa, za), (tb, xb, zb) in zip(pts_[:-1], pts_[1:]):
                if t <= tb or tb == pts_[-1][0]:
                    f = ease((t - ta) / max(1e-6, tb - ta))
                    st.head_dx, st.head_dz = xa + (xb - xa) * f, za + (zb - za) * f
                    break
        elif k == "drive_to":                 # 12-16: gearbox + motor from d0 to d1 (no nod), from t0 on (E6 test fit)
            _, d0, d1, t0, t1 = op[:5]
            if t >= t0:
                st.drive_dy = d0 + (d1 - d0) * ease((t - t0) / max(1e-6, t1 - t0))
        elif k == "deck_turn":                # 12-16: items turned together about their axis (F2: the deck stood up, F3: laid down)
            _, ns, a0, a1, t0, t1 = op[:6]
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                spins[n] = a0 + (a1 - a0) * f
                if t >= t1:
                    st.spin[n] = a1
        elif k == "press_in":                 # 12-16: items that come in together from an offset at t0 (F4: wires into the groove)
            _, ns, off, t0, t1 = op[:5]
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                if t >= t0:
                    st.visible.add(n)
                    extras[n] = (1 - f) * np.array(off, float)
        elif k == "slide_drive":
            _, d0, t0, t1 = op
            st.drive_dy = d0 * (1 - ease((t - t0) / max(1e-6, t1 - t0)))
            st.nod = 4.0 * math.sin(2 * math.pi * min(1.0, max(0.0, (t - t0) / (t1 - t0))) * 2) * (1 if t < t1 else 0)
        elif k == "nod":
            T = step["dur"]
            u = t / T
            st.nod = P.NOD_MAX * math.sin(2 * math.pi * u) if u < 1.0 else 0.0
        elif k == "orbit" or k == "review":   # 12-21 review: the camera goes once round between t0 and t1 (render())
            pass
        elif k == "whole_fly":
            _, off, t0, t1 = op
            st.whole = (1 - ease((t - t0) / max(1e-6, t1 - t0))) * np.array(off, float)
        elif k == "show_final":
            for n, it in SCENE.items():
                if not n.endswith(("_park", "_loose", "_lo")) and not n.startswith("test_") and it.group not in ("wall", "wallplane") \
                        and not n.startswith(("tie_bundle", "N1_", "guide_", "cord_wall", "cord_up", "clip_", "T1_")):
                    # N1_*: the lid screws before the cover goes on; the cord before it is tied, its pegs and the gap gauge
                    st.visible.add(n)
        elif k == "print_bed":
            pass
    if "cord_wrap" in st.visible:                 # 12-19 night: the cord on the drum, from the knot to the tangent point at 180 + nod
        st.grow["cord_wrap"] = min(1.0, max(0.0, (180.0 + st.nod - WRAP[0]) / (WRAP[1] - WRAP[0])))
    now = wires_now(step, t)                       # 12-21: the wires being plugged at t (None: no wire is being plugged)
    for n, it in SCENE.items():
        if n in st.visible:
            it.actor.VisibilityOn()
            place(it, st, extras.get(n, st.persist.get(n, (0, 0, 0))), spins.get(n, st.spin.get(n, 0.0)))
            if it.wire is not None:
                look = 0 if now is None or it.wcol is None else (1 if n in now else 2)
                shape = (round(st.grow.get(n, 1.0), 4), round(stretch_of(st, n), 3), look)
                if shape != it.shown:
                    pts = stretch_pts(it.curve, shape[1], STRETCH[n][1], it.sw, it.sdir) if shape[1] else it.curve
                    it.mapper.SetInputData(it.pd if shape == (1.0, 0.0, 0) else wire_pd(it, partial(pts, shape[0]), look))
                    it.shown = shape
        else:
            it.actor.VisibilityOff()


WIRE_HOLD = 0.6                                    # a wire stays "the wire being plugged" this long after it is in (s)


def wire_events(step):
    """12-21: when each electric wire of a step goes in: [(t0, t1, name)], from its grow / grow_seg / swap / press_in ops."""
    if "_wev" not in step:
        ev = []
        for op in step["ops"]:
            if op[0] == "grow":
                ev.append((op[2], op[3], op[1]))
            elif op[0] == "grow_seg":
                ev.append((op[4], op[5], op[1]))
            elif op[0] == "swap":
                ev.append((op[3], op[3] + 0.3, op[2]))
            elif op[0] == "press_in":
                ev += [(op[3], op[4], n) for n in op[1]]
        step["_wev"] = [e for e in ev if SCENE[e[2]].wcol is not None]
    return step["_wev"]


def wires_now(step, t):
    """The electric wires being plugged at time t of a step; None before the first and after the last one (then every wire
    is drawn as it is)."""
    ev = wire_events(step)
    if not ev or not min(e[0] for e in ev) <= t < max(e[1] for e in ev) + WIRE_HOLD:
        return None
    return {e[2] for e in ev if e[0] <= t < e[1] + WIRE_HOLD}


def stretch_of(st, n):
    """How far the moving end of a wire is lifted now (the lift of the part it is plugged into). 12-19 night: the spring and the
    tied cord: how far the spring is stretched at this nod (0 at -40 deg, where the cord is tied, 30.4 mm at +40 deg)."""
    if n not in STRETCH:
        return 0.0
    if STRETCH[n][0] == "@nod":
        return P.spring_stretch(st.nod) if "cord_tied" in st.visible else 0.0
    return st.lift.get(STRETCH[n][0], 0.0)


# ---------------------------------------------------------------- rendering
RW = None
FONTS = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in FONTS:
        FONTS[key] = ImageFont.truetype(FONT_B if bold else FONT_R, size, index=1)
    return FONTS[key]


def project(p):
    c = vtk.vtkCoordinate()
    c.SetCoordinateSystemToWorld()
    c.SetValue(*map(float, p))
    x, y = c.GetComputedDoubleDisplayValue(REN)
    return x, H - y


def wrap(text, fnt, width, draw):
    text = re.sub(r"(\d) (?=(mm|cm|kg|m|g|V|A|N)(?![A-Za-z]))", "\\1\u00a0", text)   # 12-15: "3 cm" stays on one line
    words, lines, cur = text.split(" "), [], ""
    for w_ in words:
        trial = (cur + " " + w_).strip()
        if draw.textlength(trial, font=fnt) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w_
    lines.append(cur)
    return lines


def lab_point(p, st=None):
    """A label point: world (x, y, z); ("pt", wire, index, dz) for a point of a wire (resolved after build());
    ("on", item, (x, y, z)) for a point that rides on a lifted item."""
    if isinstance(p, tuple) and p and isinstance(p[0], str):
        if p[0] == "on":
            q = np.asarray(p[2], float) + [0.0, 0.0, st.lift.get(p[1], 0.0) if st is not None else 0.0]
            if st is not None and SCENE[p[1]].group == "drive":          # 12-16: a point on the gearbox or motor (E6)
                q = q + [0.0, st.drive_dy, 0.0]
            return q
        _, n, i, dz = p
        return np.asarray(SCENE[n].wire[i], float) + [0.0, 0.0, dz]
    return np.asarray(p, float)


def overlay(img, step, t, idx, n_steps, head_pos=None, st=None):
    d = ImageDraw.Draw(img, "RGBA")
    # title
    ft, fb = font(30, True), font(22)
    tw = d.textlength(step["title"], font=ft)
    d.rounded_rectangle((24, 20, 24 + tw + 36, 74), 12, fill=(255, 255, 255, 228), outline=(40, 70, 120, 255), width=2)
    d.text((42, 26), step["title"], font=ft, fill=(20, 30, 50, 255))
    # instruction
    lines = wrap(step["text"], fb, W - 120, d)
    hh = 18 + 32 * len(lines)
    d.rounded_rectangle((24, H - 40 - hh, W - 24, H - 34), 12, fill=(255, 255, 255, 232), outline=(200, 205, 215, 255), width=1)
    for i, ln in enumerate(lines):
        d.text((44, H - 40 - hh + 8 + 32 * i), ln, font=fb, fill=(25, 30, 40, 255))
    # progress
    f = (idx + min(1.0, t / step["dur"])) / n_steps
    d.rectangle((24, H - 22, W - 24, H - 16), fill=(210, 215, 225, 255))
    d.rectangle((24, H - 22, 24 + (W - 48) * f, H - 16), fill=(45, 110, 200, 255))
    if st is not None and wire_events(step):                  # 12-21: what the wire colours mean, in every step that lays a wire
        wire_legend(d, H - 40 - hh)
    # labels: (text, point[, "base" | options]); options t0 / t1 (when shown), tag (a small chip on the point), base
    fl, ftag = font(18, True), font(16, True)
    i = 0
    boxes = []                                                # where the labels stand (the card of this step's parts keeps off them)
    placed = []
    later = []                                                # 12-22: where the labels that come later in the step will stand
    rv = next((op for op in step["ops"] if op[0] == "review"), None)
    for lab in ([] if rv is not None and t > rv[1] else step["labels"]):     # no labels while the camera goes round the box
        txt, p = lab[0], lab[1]
        opt = lab[2] if len(lab) > 2 else {}
        if isinstance(opt, str):
            opt = dict(base=opt == "base")
        shown = opt.get("t0", 0.6) <= t < opt.get("t1", 1e9)
        if not shown and (t >= opt.get("t0", 0.6) or "_pcard" in step or opt.get("tag")):
            continue                                          # gone, or the card of the parts already has its place
        q = lab_point(p, st)
        if head_pos is not None and not opt.get("base"):     # base labels do not move with the head
            q = head_pos(q)
        if opt.get("n") is not None and np.dot(opt["n"], np.array(REN.GetActiveCamera().GetPosition()) - q) <= 0.0:
            continue                                          # a port that faces away from the camera
        x, y = project(q)
        if not shown:                                         # 12-22: not drawn yet; the card of the parts keeps off it (F10: the
            lw = d.textlength(txt, font=fl)                   # card came at 1.3 s and covered the label that came at 1.6 s)
            lx = x - 40 - lw if (x + 40 + lw + 12 > W or opt.get("side") == "left") else x + 40
            later += [(lx - 6, y - 98, lx + lw + 8, y - 20), (x - 12, y - 12, x + 12, y + 12)]
            continue
        if opt.get("tag"):
            lw = d.textlength(txt, font=ftag)
            d.ellipse((x - 2.5, y - 2.5, x + 2.5, y + 2.5), fill=(180, 30, 90, 255))
            d.rounded_rectangle((x - lw / 2 - 5, y - 27, x + lw / 2 + 5, y - 6), 5, fill=(255, 255, 255, 235), outline=(180, 30, 90, 255), width=1)
            d.text((x - lw / 2, y - 27), txt, font=ftag, fill=(120, 15, 60, 255))
            boxes.append((x - lw / 2 - 5, y - 27, x + lw / 2 + 5, y + 4))
            continue
        lx, ly = x + 40, y - 46 - 26 * (i % 3)
        i += 1
        lw = d.textlength(txt, font=fl)
        if lx + lw + 12 > W or opt.get("side") == "left":    # keep the label on the screen
            lx = x - 40 - lw
        for _ in range(4):                                    # 12-21: not on top of a label drawn before: one row higher
            if not any(lx - 6 < b[2] and lx + lw + 8 > b[0] and ly < b[3] and ly + 26 > b[1] for b in placed):
                break
            ly -= 30
        placed.append((lx - 6, ly, lx + lw + 8, ly + 26))
        d.line((x, y, lx, ly + 12), fill=(30, 60, 120, 230), width=2)
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(30, 60, 120, 255))
        d.rounded_rectangle((lx - 6, ly, lx + lw + 8, ly + 26), 6, fill=(255, 250, 225, 238), outline=(30, 60, 120, 255), width=1)
        d.text((lx + 1, ly + 1), txt, font=fl, fill=(20, 25, 35, 255))
        boxes += [(lx - 6, ly, lx + lw + 8, ly + 26), (x - 12, y - 12, x + 12, y + 12)]
    y_right = 100
    if step.get("note"):                                      # a check list on the right: strings one by one, or (time, text)
        fn = font(22, True)
        k = int(min(len(step["note"]), max(0, (t - 1.5) / 0.75)))
        shown = [n[1] for n in step["note"] if t >= n[0]] if isinstance(step["note"][0], tuple) else step["note"][:k]
        y0 = 100
        every = [n[1] if isinstance(n, tuple) else n for n in step["note"]]
        wn = max(300.0, max(d.textlength(s, font=fn) for s in every) + 28)     # 12-21: as wide as the longest line
        for j, s in enumerate(shown):
            d.rounded_rectangle((W - 30 - wn, y0 + 40 * j, W - 30, y0 + 40 * j + 34), 8, fill=(255, 255, 255, 235),
                                outline=(40, 140, 80, 255), width=2)
            d.text((W - 16 - wn, y0 + 40 * j + 3), s, font=fn, fill=(20, 90, 40, 255))
        y_right = y0 + 40 * len(step["note"]) + 8
    elif wire_list(step):                                     # 12-21: the wires of this step, each one added when it is in
        fn = font(17, True)
        rows = wire_list(step)
        wd = max(d.textlength(s, font=fn) for _, s, _ in rows) + 46
        for j, (t1, s, c) in enumerate(rows):
            if t < t1:
                continue
            yy = 100 + 31 * j
            d.rounded_rectangle((W - 30 - wd, yy, W - 30, yy + 27), 7, fill=(255, 255, 255, 236), outline=(40, 140, 80, 255), width=2)
            d.rounded_rectangle((W - 30 - wd + 8, yy + 8, W - 30 - wd + 26, yy + 19), 3, fill=rgb255(c), outline=(60, 60, 60, 255))
            d.text((W - 30 - wd + 34, yy + 1), s, font=fn, fill=(20, 90, 40, 255))
        y_right = 100 + 31 * len(rows) + 8
    if st is not None and wire_events(step):
        wire_overlay(d, step, t, head_pos, st, boxes)
    part_cards(img, d, step, t, y_right, H - 40 - hh - (44 if wire_events(step) else 8), boxes + later)
    return img


def rgb255(c, a=255):
    return tuple(int(round(255 * v)) for v in c) + (a,)


WIRE_ENDS = ("C7", "C8", "C9", "C10", "C14")     # steps whose wires get a label on both ends and a list on the right
LEGEND = [("빨강 15 V · 5 V", [WIRE["red"]]), ("주황 3.3 V", [WIRE["orange"]]), ("검정 GND", [WIRE["black"]]),
          ("그 밖의 색: 신호선", [WIRE["yellow"], WIRE["green"], WIRE["blue"]]), ("진회색: 동축 RF (안테나 케이블 · 점퍼)", [WIRE["cable"]])]


def wire_name(n):
    """(label, end a, end b) of an electric wire from web_viewer_notes.WIRES, or None (antenna cables and the parts of the
    6 wires that are only threaded or pressed in have their own labels in their steps)."""
    w = NOTES.WIRES.get(re.sub(r"_(park|loose|tail)$", "", n))
    if w is None or n.endswith(("_lo", "_drop", "_end")) or SCENE[n].wcol is None:
        return None
    return w[0], w[1], w[2]


def loose_text(kind, n):
    """12-21: the words for a wire whose first end waits for a later step (name_loose, web_viewer_notes.LOOSE_TEXT)."""
    base = n[:-len("_loose")]
    lab, a, b = NOTES.WIRES[base][:3]
    return NOTES.LOOSE_TEXT[kind].format(label=lab, a=a, b=b, step=NOTES.LOOSE_STEP[base], at=NOTES.LOOSE_AT[base])


def wire_list(step):
    """Rows (time, text, colour) of the list on the right of a wiring step: one row for every wire, shown once it is in."""
    if "_wlist" not in step:
        rows = []
        if step["code"] in WIRE_ENDS:
            for t0, t1, n in wire_events(step):
                w = wire_name(n)
                if w is None:
                    continue
                if n.endswith("_loose"):                      # laid in this step, the plug on its first end in a later one
                    s = "✓ " + loose_text("row", n)
                    rows.append((t1, re.sub(r" \([^)]*\)", "", s) if len(s) > 40 else s, SCENE[n].wcol))
                    continue
                if n.endswith("_park"):                       # only its first end is plugged in this step
                    s = f"✓ {w[0]} · {w[1]}"
                elif any(op[0] == "swap" and op[2] == n for op in step["ops"]):
                    s = f"✓ {w[0]} → {w[2]}"
                else:
                    s = f"✓ {w[0]} · {w[1]} → {w[2]}"
                if len(s) > 40:
                    s = re.sub(r" \([^)]*\)", "", s)
                rows.append((t1, s, SCENE[n].wcol))
        step["_wlist"] = rows
    return step["_wlist"]


def wire_legend(d, y_cap):
    """12-21: what the wire colours mean (hardware/배선표.md 0절), in a strip above the instruction."""
    fl = font(15, True)
    x = 24 + 12
    wd = sum(d.textlength(s, font=fl) + 16 * len(cs) + 22 for s, cs in LEGEND) + 58
    d.rounded_rectangle((24, y_cap - 36, 24 + wd, y_cap - 7), 8, fill=(255, 255, 255, 226), outline=(200, 205, 215, 255), width=1)
    d.text((x, y_cap - 33), "선 색", font=fl, fill=(70, 80, 100, 255))
    x += d.textlength("선 색", font=fl) + 14
    for s, cs in LEGEND:
        for c in cs:
            d.rounded_rectangle((x, y_cap - 27, x + 13, y_cap - 16), 3, fill=rgb255(c), outline=(60, 60, 60, 255))
            x += 16
        d.text((x + 2, y_cap - 33), s, font=fl, fill=(25, 30, 40, 255))
        x += d.textlength(s, font=fl) + 22


def wire_overlay(d, step, t, head_pos, st, avoid=()):
    """12-21: the name of the wire being plugged, under the title, and (in the steps of WIRE_ENDS) a label on each of its
    two ends.  An end label moves a row up or down when it would stand on a label of the step (avoid: their boxes) or on
    the label of the other end."""
    avoid = list(avoid)
    ev = [e for e in wire_events(step) if e[0] <= t < e[1] + WIRE_HOLD and wire_name(e[2])]
    if not ev:
        return
    n = max(ev, key=lambda e: e[0])[2]                        # the one that started last
    it = SCENE[n]
    lab, a, b = wire_name(n)
    fb, fc = font(20, True), font(15, True)
    txt = f"{lab} · {a} → {b}" if not n.endswith("_park") else f"{lab} · {a}  (다른 끝 {b}: 나중에)"
    if n.endswith("_loose"):
        txt = loose_text("chip", n)
    cw = d.textlength("지금 꽂는 선", font=fc)
    tw = d.textlength(txt, font=fb)
    d.rounded_rectangle((24, 84, 24 + cw + tw + 78, 120), 10, fill=(255, 255, 255, 238), outline=(205, 120, 20, 255), width=2)
    d.rounded_rectangle((32, 90, 32 + cw + 16, 114), 6, fill=(205, 120, 20, 255))
    d.text((40, 91), "지금 꽂는 선", font=fc, fill=(255, 255, 255, 255))
    d.rounded_rectangle((32 + cw + 26, 95, 32 + cw + 48, 109), 4, fill=rgb255(it.wcol), outline=(60, 60, 60, 255))
    d.text((32 + cw + 58, 87), txt, font=fb, fill=(20, 30, 50, 255))
    if step["code"] not in WIRE_ENDS:
        return
    ends = [(a, it.curve[0], 0), (b, it.curve[-1], 1)]
    if n.endswith("_loose"):                                  # its first end is not plugged yet: say when it will be
        ends[0] = (loose_text("end", n), it.curve[0], 0)
    if n.endswith("_park"):
        ends = ends[:1]
    elif any(op[0] == "swap" and op[2] == n for op in step["ops"]):
        ends = ends[1:]
    pts = []
    for s, q, at in ends:
        q = np.array(q, float) + [0.0, 0.0, st.lift.get(n, 0.0)]
        if n in STRETCH and bool(at) == STRETCH[n][1]:
            q = q + [0.0, 0.0, stretch_of(st, n)]
        if head_pos is not None and it.group == "head":
            q = head_pos(q)
        pts.append((s, project(q)))
    left = min(range(len(pts)), key=lambda i: pts[i][1][0]) if len(pts) > 1 else (0 if pts[0][1][0] < W / 2 else -1)
    fe = font(17, True)
    for i, (s, (x, y)) in enumerate(pts):
        lw = d.textlength(s, font=fe)
        lx = x - 34 - lw if i == left else x + 34
        ly = y - 62 if i == left else y - 34
        lx, ly = min(max(8, lx), W - lw - 16), max(126, ly)
        for dy in (0, -32, 32, -64, 64, -96, 96):
            if ly + dy >= 126 and not any(lx - 7 < b[2] and lx + lw + 8 > b[0] and ly + dy < b[3] and ly + dy + 27 > b[1]
                                          for b in avoid):
                ly += dy
                break
        avoid.append((lx - 7, ly, lx + lw + 8, ly + 27))
        d.line((x, y, lx + (lw if lx + lw < x else 0), ly + 13), fill=(205, 120, 20, 255), width=2)
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(205, 120, 20, 255), outline=(255, 255, 255, 255))
        d.rounded_rectangle((lx - 7, ly, lx + lw + 8, ly + 27), 6, fill=(255, 244, 222, 244), outline=(205, 120, 20, 255), width=2)
        d.text((lx, ly + 1), s, font=fe, fill=(60, 30, 0, 255))


STEP_PARTS = {}             # code -> [(name, photo, kind)]: bought parts put in for the first time in that step (render())


def step_parts():
    """12-21: plays the steps once without drawing and notes, for every bought part that has a photo (the cards of P3..P6),
    the step in which its first item comes into the picture."""
    owner, done, seen, out = {}, set(), set(), {}
    for v in INTRO.values():
        for c in v["cards"]:
            if c.get("photo") and not c.get("dims"):
                for n in c["items"]:
                    owner.setdefault(n, c)
    saved = {n: it.actor.GetProperty().GetOpacity() for n, it in SCENE.items()}
    st = State()
    for step in STEPS:
        if step.get("intro") or any(op[0] == "show_final" for op in step["ops"]):
            continue
        apply(st, step["dur"] + 1.0, step, None)
        st.nod = 0.0
        for n in SCENE:
            c = owner.get(n) or owner.get(re.sub(r"_(park|loose|lo|drop|tail|end)$", "", n))
            if n in st.visible and n not in seen and c is not None and id(c) not in done:
                done.add(id(c))
                out.setdefault(step["code"], []).append((c["name"], c["photo"][0], c["kind"]))
        seen |= st.visible
    for n, it in SCENE.items():
        it.actor.GetProperty().SetOpacity(saved[n])
        it.actor.VisibilityOff()
    return out


def part_cards(img, d, step, t, y0, y_max, avoid=()):
    """12-21: a small card with the photo and the name of each bought part that is put in for the first time in this step.
    It comes once the camera has arrived (1.3 s) and then stays where it is: on the right under the check list, or, when it
    does not fit there or would cover a label (avoid: their boxes), on the left under the title, else in a bottom corner."""
    parts = STEP_PARTS.get(step["code"], [])[:3]
    if not parts or t < 1.3:
        return
    fn, fh, fs = font(16, True), font(15, True), font(12)
    wd, ph = 300, 66
    rows = [(nm, wrap(nm, fn, wd - ph - 34, d)[:3], pth, kind) for nm, pth, kind in parts]
    hgt = 34 + sum(ph + 10 for _ in rows) + 16
    if "_pcard" not in step:
        def covered(c):
            if c[1] + hgt > y_max or (c[0] > W / 2 and c[1] < y0):     # over the instruction, or on the list on the right
                return 1e9
            return sum(max(0.0, min(c[0] + wd, b[2]) - max(c[0], b[0])) * max(0.0, min(c[1] + hgt, b[3]) - max(c[1], b[1]))
                       for b in avoid)
        cands = [(W - 30 - wd, y0), (24, 130 if wire_events(step) else 86), (W - 30 - wd, y_max - hgt), (24, y_max - hgt)]
        best = min(cands, key=covered)
        step["_pcard"] = best if covered(best) < 1e9 else cands[1]
    x0, y0 = step["_pcard"]
    d.rounded_rectangle((x0, y0, x0 + wd, y0 + hgt), 10, fill=(255, 255, 255, 240), outline=(30, 135, 75, 255), width=2)
    d.text((x0 + 12, y0 + 6), "이번 단계 부품", font=fh, fill=(30, 135, 75, 255))
    y = y0 + 32
    for nm, lines, pth, kind in rows:
        im = photo(pth, ph)
        img.paste(im, (int(x0 + 12), int(y)))
        d.rectangle((x0 + 11, y - 1, x0 + 12 + im.width, y + im.height), outline=(200, 205, 215, 255))
        for j, ln in enumerate(lines):
            d.text((x0 + 12 + ph + 10, y + 1 + 21 * j + (10 if len(lines) == 1 else 0)), ln, font=fn, fill=(20, 30, 50, 255))
        y += ph + 10
    d.text((x0 + 12, y - 4), "사진: 판매 페이지 사진 (우리 부품 사진이 아님)", font=fs, fill=(120, 125, 140, 255))


WIRE_WIN = (0.30, -0.05)      # 12-21: in the steps of WIRE_ENDS the picture stands this much to the left (window centre), the list of
                              # wires on the right


def win_centre(step, prev, t):
    """Window centre of a step at time t: it glides from the centre of the step before (prev, None = a cut), like the camera."""
    wc = np.array(WIRE_WIN if step["code"] in WIRE_ENDS else (0.0, 0.0))
    f = ease(t / 1.2) if prev is not None else 1.0
    return (1 - f) * np.asarray(prev if prev is not None else wc, float) + f * wc


def set_cam(view, prev_view, t, step, extra_az=0.0):
    f = ease(t / 1.2) if prev_view is not None else 1.0
    pos0, foc0 = prev_view if prev_view is not None else view
    pos1, foc1 = view
    pos = (1 - f) * np.asarray(pos0) + f * np.asarray(pos1)
    foc = (1 - f) * np.asarray(foc0) + f * np.asarray(foc1)
    if extra_az:
        v = pos - foc
        a = math.radians(extra_az)
        v = np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2]])
        pos = foc + v
    c = REN.GetActiveCamera()
    c.SetFocalPoint(*foc)
    c.SetPosition(*pos)
    c.SetViewUp(0, 0, 1)
    c.SetViewAngle(30)
    REN.ResetCameraClippingRange()


def grab():
    for it in FACE_ITEMS:                           # 12-21: the photo on a face goes where its item goes
        for ac in it.kids:
            ac.SetVisibility(it.actor.GetVisibility())
            ac.SetUserTransform(it.actor.GetUserTransform())
            ac.GetProperty().SetOpacity(it.actor.GetProperty().GetOpacity())
    RW.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(RW)
    w2i.ReadFrontBufferOff()
    w2i.Update()
    im = w2i.GetOutput()
    from vtk.util.numpy_support import vtk_to_numpy
    a = vtk_to_numpy(im.GetPointData().GetScalars()).reshape(H, W, -1)[::-1, :, :3]
    return Image.fromarray(np.ascontiguousarray(a))


# ---------------------------------------------------------------- parts introduction (P1..P6)
INTRO = {}                  # code -> dict(title, kind, dur, cards), filled in render() after build()
KIND_COL = {"출력 부품": (45, 110, 200), "산 부품 · 전자": (30, 135, 75), "산 부품 · 무선": (205, 110, 15), "산 부품 · 선": (150, 60, 170),
            "나사 · 너트": (85, 92, 110), "산 부품 · 기타": (20, 125, 135), "받으면 잴 것": (200, 30, 110)}
DIM_COL = (200, 30, 110)    # 12-16: dimension lines of the measuring cards (M1..M6)
PHOTOS = {}
LIGHT = []                  # the head light (brighter for the cards: one part at a time, seen from the side)
CARD_X0 = 806
WIN_C = (0.383, -0.05)       # the part stands in the left part of the frame, the card on the right


def photo(path, size):
    key = (path, size)
    if key not in PHOTOS:
        im = Image.open(os.path.join(HERE, "web_viewer", path)).convert("RGB")
        im.thumbnail((size, size))
        PHOTOS[key] = im
    return PHOTOS[key]


def intro_scene(c):
    """Only the parts of card c, where they sit when the receiver is built (screws pulled out of their holes), and the
    parts around them faint."""
    show, ctx = set(c["items"]), set(c["ctx"]) - set(c["items"])
    for n, it in SCENE.items():
        if n not in show and n not in ctx:
            it.actor.VisibilityOff()
            continue
        it.actor.VisibilityOn()
        tr = vtk.vtkTransform()
        if n in c["pull"] and getattr(it, "axis", None) is not None:
            tr.Translate(*(-it.axis * c["pull"][n]))
        it.actor.SetUserTransform(tr)
        it.actor.GetProperty().SetOpacity(it.base_opacity if n in show else (0.45 if not show else 0.16))
        if it.wire is not None and it.shown != (1.0, 0.0, 0):
            it.mapper.SetInputData(it.pd)
            it.shown = (1.0, 0.0, 0)


def card_box(c):
    """Box of what a card frames: its parts (screws pulled out) or, for a measuring card, its frame items and dimension lines."""
    names = c.get("frame") or c["items"] or c["ctx"]
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for n in names:
        b = np.array(SCENE[n].pd.GetBounds()).reshape(3, 2)
        off = -SCENE[n].axis * c["pull"][n] if n in c["pull"] else np.zeros(3)
        lo, hi = np.minimum(lo, b[:, 0] + off), np.maximum(hi, b[:, 1] + off)
    for dm in c.get("dims", []):
        for k in ("a", "b", "p", "q"):
            lo, hi = np.minimum(lo, dm[k]), np.maximum(hi, dm[k])
    return lo, hi


def intro_pose(c, u):
    lo, hi = card_box(c)
    ctr = (lo + hi) / 2.0
    r = max(6.0, 0.5 * float(np.linalg.norm(hi - lo)))
    return cam(tuple(ctr), c["az"] + c.get("sweep", 40.0) * (u - 0.5), c["el"], 6.4 * r)


def intro_card(img, c, i, n):
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0, x1, pad = CARD_X0, 92, W - 24, 22
    col = KIND_COL.get(c["kind"], (45, 110, 200))
    tw = x1 - x0 - 2 * pad
    ops, y = [], y0 + pad
    ops.append(("chip", y))
    y += 46
    fn = font(28, True)
    for ln in wrap(c["name"], fn, tw, d)[:3]:
        ops.append(("text", (x0 + pad, y), ln, fn, (20, 30, 50, 255)))
        y += 37
    y += 4
    ops.append(("text", (x0 + pad, y), "수량  " + c["count"], font(20, True), (60, 70, 90, 255)))
    y += 36
    ops.append(("text", (x0 + pad, y), "용도", font(18, True), col + (255,)))
    y += 27
    fu = font(21)
    for ln in wrap(c["use"], fu, tw, d)[:4]:
        ops.append(("text", (x0 + pad, y), ln, fu, (25, 30, 40, 255)))
        y += 30
    y += 8
    fs = font(17)
    for lab, key in (("출력", "plate"), ("크기", "size")):
        if c.get(key):
            for ln in wrap(f"{lab}  " + c[key] + (" (설계값)" if key == "size" else ""), fs, tw, d)[:2]:
                ops.append(("text", (x0 + pad, y), ln, fs, (80, 88, 105, 255)))
                y += 24
    if c["photo"]:
        y += 10
        ph = int(max(96, min(150, 590 - pad - 24 - y)))
        ops.append(("photos", y, ph))
        y += ph + 26
    y1 = y + pad - 6
    d.rounded_rectangle((x0, y0, x1, y1), 14, fill=(255, 255, 255, 242), outline=col + (255,), width=2)
    for op in ops:
        if op[0] == "chip":
            fk = font(18, True)
            kw = d.textlength(c["kind"], font=fk)
            d.rounded_rectangle((x0 + pad, op[1], x0 + pad + kw + 20, op[1] + 30), 8, fill=col + (255,))
            d.text((x0 + pad + 10, op[1] + 2), c["kind"], font=fk, fill=(255, 255, 255, 255))
            cnt = f"{i + 1} / {n}"
            cw = d.textlength(cnt, font=font(18))
            d.text((x1 - pad - cw, op[1] + 4), cnt, font=font(18), fill=(90, 100, 120, 255))
        elif op[0] == "text":
            d.text(op[1], op[2], font=op[3], fill=op[4])
        else:
            yy, ph = op[1], op[2]
            xs = x0 + pad
            for pth in c["photo"][:2]:
                im = photo(pth, ph)
                img.paste(im, (int(xs), int(yy)))
                d.rectangle((xs - 1, yy - 1, xs + im.width, yy + im.height), outline=(200, 205, 215, 255))
                xs += im.width + 12
            d.text((x0 + pad, yy + ph + 4), "판매 페이지 사진", font=font(15), fill=(120, 125, 140, 255))
    return img


def text_at(d, xy, txt, fnt, fill):
    """Text whose box (not its baseline) starts at xy."""
    l_, t_, _, _ = d.textbbox((0, 0), txt, font=fnt)
    d.text((xy[0] - l_, xy[1] - t_), txt, font=fnt, fill=fill)


def measure_card(img, c, i, n):
    """12-16: the card beside a part to measure (M1..M6): what to measure, numbered like the lines on the part, the print
    plate drawn around it, and what to do when the part is different. The letters get smaller until the card fits above
    the caption."""
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0, x1, pad = CARD_X0, 92, W - 24, 20
    col = KIND_COL.get(c["kind"], DIM_COL)
    tw = x1 - x0 - 2 * pad
    ymax = H - 40 - (18 + 32 * 2) - 12

    def layout(sz):
        ops, y = [("chip", y0 + pad)], y0 + pad + 42
        fn = font(sz + 6, True)
        for ln in wrap(c["name"], fn, tw, d)[:2]:
            ops.append(("text", (x0 + pad, y), ln, fn, (20, 30, 50, 255)))
            y += sz + 13
        fh, fb_ = font(sz - 2, True), font(sz)
        for head, lines in (("잴 곳", c["what"]), ("영향 받는 판", [c["aff"]]), ("다르면", [c["fix"]])):
            y += 8
            ops.append(("text", (x0 + pad, y), head, fh, col + (255,)))
            y += sz + 6
            for item in lines:
                for ln in wrap(item, fb_, tw, d):
                    ops.append(("text", (x0 + pad, y), ln, fb_, (25, 30, 40, 255)))
                    y += round(sz * 1.42)
                y += 3
        return ops, y + pad - 8

    for sz in (20, 19, 18, 17, 16):
        ops, y1 = layout(sz)
        if y1 <= ymax:
            break
    d.rounded_rectangle((x0, y0, x1, y1), 14, fill=(255, 255, 255, 242), outline=col + (255,), width=2)
    for op in ops:
        if op[0] == "chip":
            fk = font(18, True)
            kw = d.textlength(c["kind"], font=fk)
            d.rounded_rectangle((x0 + pad, op[1], x0 + pad + kw + 20, op[1] + 30), 8, fill=col + (255,))
            d.text((x0 + pad + 10, op[1] + 2), c["kind"], font=fk, fill=(255, 255, 255, 255))
            cnt = f"{i + 1} / {n}"
            cw = d.textlength(cnt, font=font(18))
            d.text((x1 - pad - cw, op[1] + 4), cnt, font=font(18), fill=(90, 100, 120, 255))
        else:
            d.text(op[1], op[2], font=op[3], fill=op[4])
    return img


def draw_dims(img, c, t):
    """12-16: the dimension lines of a measuring card (measure_cards.py) on the picture of the part: thin extension lines from
    the part, the line with an arrow head at each end (outside, pointing in, when the line is short) and its words in a box
    beside the middle of the line, on the side away from the middle of the part."""
    d = ImageDraw.Draw(img, "RGBA")
    lo, hi = card_box(dict(c, dims=[]))
    mid_part = np.array(project((lo + hi) / 2.0))
    col = DIM_COL + (255,)
    fl = font(19, True)
    for dm in c["dims"]:
        if t < dm["t0"]:
            continue
        a, b, p, q = (np.array(project(dm[k])) for k in ("a", "b", "p", "q"))
        for s_, e_ in ((a, p), (b, q)):
            v = e_ - s_
            L = float(np.linalg.norm(v))
            if L > 3.0:
                u_ = v / L
                d.line([tuple(s_ + 2.0 * u_), tuple(e_ + 5.0 * u_)], fill=DIM_COL + (210,), width=1)
        v = q - p
        L = float(np.linalg.norm(v))
        u_ = v / L if L > 1e-6 else np.array([1.0, 0.0])
        nrm = np.array([-u_[1], u_[0]])
        ah, aw = 10.0, 4.0
        if L >= 2.4 * ah:
            d.line([tuple(p), tuple(q)], fill=col, width=2)
            heads = ((p, -u_), (q, u_))
        else:
            d.line([tuple(p - 18.0 * u_), tuple(q + 18.0 * u_)], fill=col, width=2)
            heads = ((p, u_), (q, -u_))
        for tip, dr in heads:
            base = tip - dr * ah
            d.polygon([tuple(tip), tuple(base + nrm * aw), tuple(base - nrm * aw)], fill=col)
        txt = dm["t"]
        l_, t_, r_, b_ = d.textbbox((0, 0), txt, font=fl)
        bw, bh = r_ - l_ + 16, b_ - t_ + 10
        m = (p + q) / 2.0
        side = nrm if np.dot(m - mid_part, nrm) >= 0.0 else -nrm
        cx, cy = m + side * (abs(side[0]) * bw / 2.0 + abs(side[1]) * bh / 2.0 + 5.0)
        cx = min(max(cx, bw / 2.0 + 4), W - bw / 2.0 - 4)
        d.rounded_rectangle((cx - bw / 2.0, cy - bh / 2.0, cx + bw / 2.0, cy + bh / 2.0), 6, fill=(255, 255, 255, 240), outline=col, width=2)
        text_at(d, (cx - bw / 2.0 + 8, cy - bh / 2.0 + 5), txt, fl, (130, 10, 60, 255))
    return img


def intro_card_at(step, t):
    cards = INTRO[step["code"]]["cards"]
    ci = max([j for j, c in enumerate(cards) if c["t0"] <= t + 1e-9] or [0])
    c = cards[ci]
    return ci, c, min(1.0, max(0.0, (t - c["t0"]) / max(1e-6, c["t1"] - c["t0"])))


PRINT_ACTORS = []
PRINT_BOUNDS = []                                       # corners of the parts on the beds (for the view of A1)


def print_bed(on):
    """A1: the STL files laid out on two print beds."""
    if not PRINT_ACTORS and on:
        files = ["B1_plinth_tray", "B2_deck_towers", "H1_box_tray", "H2_box_lid", "H21_head_cover", "H3_sp16t_bridge", "H9_plate_upper", "H16_plate_lower",
                 "H17_lock_ring_upper", "H18_lock_ring_lower", "H10a_fins_upper_x8", "H10b_fins_lower_x8", "H10c_fin_centre",
                 "W1_wall_bracket", "B6_bank_sleeve", "H7_column", "H13_posts_x3", "H15_centre_strip", "H11_column_sleeve",
                 "H12_rail_buttress", "B3_tower_cover", "B4_battery_door", "B8_groove_cover", "H4_hub_right", "H5_trunnion_left",
                 "B5_tower_cap", "H6_trunnion_clip", "H22_cover_soffits_x2", "H8_rails_x2", "H20_tmc_finger"]
        x, y, rowh, col = 0.0, 0.0, 0.0, 0
        for f in files:
            r = vtk.vtkSTLReader()
            r.SetFileName(os.path.join(HERE, "..", "cad", "stl", f + ".stl"))
            r.Update()
            pd = r.GetOutput()
            b = pd.GetBounds()
            w_, h_ = b[1] - b[0], b[3] - b[2]
            if x + w_ > 1250:                           # 12-22: three wide rows (five rows of 720 mm did not fit above the caption)
                x, y, rowh = 0.0, y + rowh + 60, 0.0
            m = vtk.vtkPolyDataMapper()
            m.SetInputData(pd)
            a = vtk.vtkActor()
            a.SetMapper(m)
            col_ = BASE_PLA if f[0] == "B" else (WALL_PLA if f[0] == "W" else WHITE_PLA)
            a.GetProperty().SetColor(*col_)
            a.GetProperty().SetSpecular(0.25)
            a.SetPosition(x - b[0], y - b[2], -b[4])
            REN.AddActor(a)
            PRINT_ACTORS.append((a, f.split("_")[0], (x + w_ / 2, y + h_ / 2, min(40.0, b[5] - b[4]))))
            PRINT_BOUNDS.extend(corners((x, y, 0.0), (x + w_, y + h_, b[5] - b[4])))
            x += w_ + 30
            rowh = max(rowh, h_)
    for a, _, _ in PRINT_ACTORS:
        a.SetVisibility(1 if on else 0)


def render(which):
    global REN, RW
    os.makedirs(OUT, exist_ok=True)
    REN = vtk.vtkRenderer()
    REN.SetBackground(0.97, 0.98, 1.0)
    REN.SetBackground2(0.83, 0.87, 0.93)
    REN.GradientBackgroundOn()
    RW = vtk.vtkRenderWindow()
    RW.SetOffScreenRendering(1)
    RW.AddRenderer(REN)
    RW.SetSize(W, H)
    RW.SetMultiSamples(8)
    light = vtk.vtkLight()
    light.SetLightTypeToHeadlight()
    light.SetIntensity(0.55)
    REN.AddLight(light)
    LIGHT.append(light)
    REN.LightFollowCameraOn()
    REN.AutomaticLightCreationOn()
    build()
    import assembly_tables
    INTRO.update(assembly_tables.intro_cards(SCENE, assembly_tables.build_info(SCENE, *assembly_tables.docs())[0]))
    INTRO.update(measure_intro())
    STEP_PARTS.update(step_parts())
    st = State()
    prev = None
    files = []
    n = len(STEPS)
    snaps = {}                                              # "snap:D7a@3,D7a@8": pictures at those times of those steps
    if which.startswith("snap:"):
        for it_ in which[5:].split(","):
            c_, t_ = it_.split("@")
            snaps.setdefault(c_, []).append(float(t_))
    prev_wc = None
    for idx, step in enumerate(STEPS):
        last_view, last_wc = prev, prev_wc
        prev_wc = None if step.get("intro") else win_centre(step, None, 9.0)
        run = which == "all" or which == "test" or step["code"] in which.split(",") or (which == "intro" and step.get("intro")) \
            or step["code"] in snaps
        nf = int(round(step["dur"] * FPS))
        frames = [nf - 1] if which == "test" else range(nf)
        if step["code"] in snaps:
            frames = sorted(min(nf - 1, int(round(t_ * FPS))) for t_ in snaps[step["code"]])
        if which == "intro" and step.get("intro"):             # one picture of every card
            frames = [int(round((c["t0"] + c["t1"]) / 2 * FPS)) for c in INTRO[step["code"]]["cards"]]
        # steps not rendered still have to change the state
        if not run:
            for k in (step["dur"] + 1.0,):
                apply(st, k, step, None)
            prev = None if step.get("intro") else step["view"]
            continue
        out = os.path.join(OUT, f"s{idx:02d}_{step['code']}.mp4")
        if which == "all" and os.path.exists(out):          # already rendered (restart after a stop)
            apply(st, step["dur"] + 1.0, step, None)
            st.nod = 0.0
            prev = None if step.get("intro") else step["view"]
            files.append(out)
            continue
        print_bed(any(op[0] == "print_bed" for op in step["ops"]))
        if any(op[0] == "print_bed" for op in step["ops"]) and PRINT_ACTORS:
            step["view"] = fit_view(PRINT_BOUNDS, -90, 62, (40, 100, 1240, 588))
        out = os.path.join(OUT, f"s{idx:02d}_{step['code']}.mp4")
        proc = None
        if which not in ("test", "intro") and not snaps:
            tmp = out[:-4] + ".tmp.mp4"
            proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                     "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                                     "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
        if step.get("intro"):
            saved = {nm: it.actor.GetProperty().GetOpacity() for nm, it in SCENE.items()}
            camo = REN.GetActiveCamera()
            LIGHT[0].SetIntensity(0.95)
            for fi in frames:
                t = fi / FPS
                ci, c, u = intro_card_at(step, t)
                intro_scene(c)
                set_cam(intro_pose(c, u), None, 1.0, step)
                camo.SetWindowCenter(*WIN_C)
                img = grab()
                if c.get("dims"):
                    draw_dims(img, c, t)
                img = (measure_card if c.get("dims") else intro_card)(overlay(img, step, t, idx, n), c, ci,
                                                                       len(INTRO[step["code"]]["cards"]))
                if snaps:
                    img.save(os.path.join(OUT, f"snap_{idx:02d}_{step['code']}_{t:05.2f}.png"))
                elif which in ("test", "intro"):
                    img.save(os.path.join(OUT, f"test_{idx:02d}_{step['code']}_{ci:02d}.png"))
                else:
                    proc.stdin.write(img.tobytes())
            camo.SetWindowCenter(0.0, 0.0)
            LIGHT[0].SetIntensity(0.55)
            for nm, op_ in saved.items():
                SCENE[nm].actor.GetProperty().SetOpacity(op_)
            frames = []
        for fi in frames:
            t = fi / FPS
            apply(st, t, step, None)
            orbit = next((op[1] for op in step["ops"] if op[0] == "orbit"), 0.0) * ease(t / step["dur"])
            rv = next((op for op in step["ops"] if op[0] == "review"), None)
            if rv is not None and t > rv[1]:                # 12-21: once round the box at the end of a wiring step
                orbit += 360.0 * ease((t - rv[1]) / (rv[2] - rv[1]))
            set_cam(step["view"], last_view, t, step, extra_az=orbit)
            REN.GetActiveCamera().SetWindowCenter(*win_centre(step, last_wc if last_view is not None else None, t))
            img = grab()
            hp = None
            if st.nod or st.head_dz or st.head_dx:
                def hp(q, st=st):
                    q = np.array(q, float) - [0, 0, ZP]
                    a = math.radians(st.nod)
                    q = np.array([q[0] * math.cos(a) + q[2] * math.sin(a), q[1], -q[0] * math.sin(a) + q[2] * math.cos(a)])
                    return q + [st.head_dx, 0, ZP + st.head_dz]
            if any(op[0] == "print_bed" for op in step["ops"]):
                d = ImageDraw.Draw(img, "RGBA")
                for a, lab, c in PRINT_ACTORS:
                    x, y = project(c)
                    tw = d.textlength(lab, font=font(20, True))
                    d.rounded_rectangle((x - tw / 2 - 6, y - 30, x + tw / 2 + 6, y - 4), 6, fill=(255, 255, 255, 230))
                    d.text((x - tw / 2, y - 29), lab, font=font(20, True), fill=(20, 30, 50, 255))
            img = overlay(img, step, t, idx, n, hp, st)
            if snaps:
                img.save(os.path.join(OUT, f"snap_{idx:02d}_{step['code']}_{t:05.2f}.png"))
            elif which in ("test", "intro"):
                img.save(os.path.join(OUT, f"test_{idx:02d}_{step['code']}.png"))
            else:
                proc.stdin.write(img.tobytes())
        if proc is not None:
            proc.stdin.close()
            if proc.wait() == 0:
                os.replace(out[:-4] + ".tmp.mp4", out)
                files.append(out)
            else:
                raise SystemExit(f"ffmpeg failed on {step['code']}")
        apply(st, step["dur"] + 1.0, step, None)
        st.nod = 0.0
        prev = None if step.get("intro") else step["view"]          # after the cards: cut to the next view
        print(f"{step['code']:4s} {nf:4d} frames", flush=True)
    if which == "all":
        lst = os.path.join(OUT, "list.txt")
        with open(lst, "w") as f:
            for p in files:
                f.write(f"file '{os.path.basename(p)}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                        os.path.join(OUT, "assembly.mp4")], check=True)
        print("wrote", os.path.join(OUT, "assembly.mp4"))


if __name__ == "__main__":
    render(sys.argv[1] if len(sys.argv) > 1 else "test")
