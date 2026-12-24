"""What the bought-part files (parts_boards.py, parts_power.py, parts_radio.py, parts_drive.py) share.

A part is a Body: surfaces sorted by how they reflect light (LOOKS) with a colour for every point, and flat faces with a photo.
Flat faces carry the straightened seller photos (web_viewer/images/textures/, made by make_part_textures.py); what stands on
them (pin headers, sockets, chips, plugs, screws) is modelled in 3-D, in the colours and with the shine of the photos.
Here are the colours, the Body itself, the places of the parts in the receiver (world millimetres at nod 0, as in
printed_parts.py) and the small pieces that more than one part uses."""
import math
import os
import sys

import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cad"))
import printed_parts as P  # noqa: E402
from shapes import (box, cross_recess, disc, flat_face, lathe, plate, quad_face, rounded, soft_box, unit, wall_face, with_normals,  # noqa: E402
                    with_photo)
from studio import LOOKS  # noqa: E402

# colours as they are seen (sRGB)
GOLD = (0.93, 0.76, 0.40)
SILVER = (0.80, 0.80, 0.79)
STEEL = (0.70, 0.71, 0.72)
CAST = (0.72, 0.73, 0.74)
PTFE = (0.94, 0.94, 0.91)
BLACK = (0.085, 0.085, 0.095)
DARK = (0.17, 0.17, 0.19)
RUBBER = (0.07, 0.07, 0.075)
CREAM = (0.93, 0.89, 0.78)
NYLON = (0.95, 0.95, 0.92)
HOLE = (0.02, 0.02, 0.022)
EDGE_BLUE, EDGE_GREEN, EDGE_FR4 = (0.09, 0.22, 0.40), (0.10, 0.42, 0.26), (0.80, 0.74, 0.52)
HDR = {"green": (0.13, 0.58, 0.27), "black": (0.10, 0.10, 0.11), "yellow": (0.93, 0.76, 0.10), "red": (0.80, 0.13, 0.12),
       "blue": (0.12, 0.40, 0.78)}
LEVER = (0.96, 0.42, 0.10)
RG316 = (0.74, 0.52, 0.44)                     # RG316 jumpers: the brown-pink FEP jacket of the seller photo


# ---------------------------------------------------------------- bodies
def arrays(pd):
    """Points, point normals and triangles of a polydata."""
    def tri(q):
        t = vtk.vtkTriangleFilter()
        t.SetInputData(q)
        t.PassLinesOff()
        t.PassVertsOff()
        t.Update()
        return t.GetOutput()
    q = tri(pd)
    if q.GetPointData().GetNormals() is None:
        q = tri(with_normals(q))
    return (vtk_to_numpy(q.GetPoints().GetData()).astype(float), vtk_to_numpy(q.GetPointData().GetNormals()).astype(float),
            vtk_to_numpy(q.GetPolys().GetConnectivityArray()).reshape(-1, 3).astype(np.int64))


def frame(origin, x, z=(0.0, 0.0, 1.0)):
    """A place for a body made in its own coordinates: where its origin goes and which way its x and z axes point."""
    x = unit(x)
    z = np.asarray(z, float)
    z = unit(z - (z @ x) * x)
    return np.column_stack([x, np.cross(z, x), z]), np.asarray(origin, float)


class Body:
    def __init__(self):
        self.shapes = {}                       # look -> [(points, normals, triangles, colour)]
        self.photos = {}                       # picture -> [(points, normals, triangles, texture coordinates)]

    def add(self, look, colour, *pds):
        self.shapes.setdefault(look, []).extend(arrays(pd) + (tuple(colour),) for pd in pds)
        return self

    def photo(self, picture, *pds):
        """Flat faces that carry a photo (polydata with texture coordinates, shapes.with_photo)."""
        for pd in pds:
            p, n, t = arrays(pd)
            t0 = vtk.vtkTriangleFilter()
            t0.SetInputData(pd)
            t0.Update()
            uv = vtk_to_numpy(t0.GetOutput().GetPointData().GetTCoords()).astype(float)
            self.photos.setdefault(picture, []).append((p, n, t, uv))
        return self

    def put(self, other, at=None):
        """Take over the surfaces of another body, moved to a place (frame())."""
        r, o = (np.eye(3), np.zeros(3)) if at is None else at
        for mine, theirs in ((self.shapes, other.shapes), (self.photos, other.photos)):
            for key, parts in theirs.items():
                mine.setdefault(key, []).extend((p @ r.T + o, n @ r.T, t, c) for (p, n, t, c) in parts)
        return self

    def surfaces(self):
        """[(look, points, normals, triangles, colours 0..255)]: one surface per look."""
        out = []
        for look in LOOKS:
            parts = self.shapes.get(look)
            if parts:
                k = np.cumsum([0] + [len(p[0]) for p in parts[:-1]])
                rgb = np.vstack([np.tile(np.clip(np.round(255.0 * np.array(c)), 0, 255), (len(p), 1)) for (p, _, _, c) in parts])
                out.append((look, np.vstack([p[0] for p in parts]), np.vstack([p[1] for p in parts]),
                            np.vstack([p[2] + d for p, d in zip(parts, k)]), rgb.astype(np.uint8)))
        return out

    def pictures(self):
        """[(picture, points, normals, triangles, texture coordinates)]"""
        out = []
        for pic, parts in self.photos.items():
            k = np.cumsum([0] + [len(p[0]) for p in parts[:-1]])
            out.append((pic, np.vstack([p[0] for p in parts]), np.vstack([p[1] for p in parts]),
                        np.vstack([p[2] + d for p, d in zip(parts, k)]), np.vstack([p[3] for p in parts])))
        return out


def surface_polydata(p, n, t, rgb=None, uv=None):
    pd = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(p, np.float32), deep=True))
    pd.SetPoints(pts)
    cells = vtk.vtkCellArray()
    cells.ImportLegacyFormat(numpy_to_vtkIdTypeArray(np.column_stack([np.full(len(t), 3), t]).astype(np.int64).ravel(), deep=True))
    pd.SetPolys(cells)
    a = numpy_to_vtk(np.ascontiguousarray(n, np.float32), deep=True)
    a.SetName("Normals")
    pd.GetPointData().SetNormals(a)
    if rgb is not None:
        c = numpy_to_vtk(np.ascontiguousarray(rgb), deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
        c.SetName("rgb")
        pd.GetPointData().SetScalars(c)
    if uv is not None:
        c = numpy_to_vtk(np.ascontiguousarray(uv, np.float32), deep=True)
        c.SetName("uv")
        pd.GetPointData().SetTCoords(c)
    return pd


# ---------------------------------------------------------------- faces with a photo
class Face:
    """A flat rectangle that carries a photo.  Places on it are given as in the picture: u mm from its left edge, v mm down
    from its top edge; h mm out of the face.  corners: where the picture's top-left, top-right and bottom-left corners are."""
    def __init__(self, picture, tl, tr, bl):
        self.picture = picture
        self.o = np.asarray(tl, float)
        eu, ev = np.asarray(tr, float) - self.o, np.asarray(bl, float) - self.o
        self.w, self.h = float(np.linalg.norm(eu)), float(np.linalg.norm(ev))
        self.eu, self.ev = eu / self.w, ev / self.h
        self.n = np.cross(self.eu, -self.ev)

    def at(self, u, v, h=0.0):
        return self.o + u * self.eu + v * self.ev + h * self.n

    def place(self, u=0.0, v=0.0, h=0.0):
        """The frame of a body that stands on the face: x to the right and y up in the picture, z out of the face."""
        return np.column_stack([self.eu, -self.ev, self.n]), self.at(u, v, h)

    def corners(self, h=0.0):
        return [self.at(0, 0, h), self.at(self.w, 0, h), self.at(self.w, self.h, h), self.at(0, self.h, h)]

    def sheet(self, body, holes=(), r=0.0, colour=None, look="board"):
        """The whole face with its round corners (radius r) and holes [(u, v, radius)]: with the photo, or in one colour."""
        flat = flat_face(rounded(0.0, self.w, -self.h, 0.0, r) if r > 0 else [(0, -self.h), (self.w, -self.h), (self.w, 0), (0, 0)],
                         [disc(u, -v, rr) for (u, v, rr) in holes], 0.0, True)
        t = with_photo(flat, [(0, 0, 0), (self.w, 0, 0), (self.w, -self.h, 0), (0, -self.h, 0)])
        one = Body()
        if colour is None:
            one.photo(self.picture, t)
        else:
            one.add(look, colour, flat)
        body.put(one, self.place())

    def raised(self, body, u0, u1, v0, v1, h, colour, look="plastic", base=0.0):
        """What stands on the board at this place of the picture: its photo lifted h mm, with side walls in one colour."""
        c = self.corners(h)
        body.photo(self.picture, with_photo(quad_face([self.at(u0, v0, h), self.at(u1, v0, h), self.at(u1, v1, h), self.at(u0, v1, h)]), c))
        one = Body().add(look, colour, wall_face([(u0, -v1), (u1, -v1), (u1, -v0), (u0, -v0)], [], base, h - 0.01))
        body.put(one, self.place())


def board(body, rect, z0, z1, holes, r, edge, top=None, under=None):
    """A horizontal circuit board: rect (x0, x1, y0, y1) with corner radius r, holes [(x, y, radius)], the walls in the colour
    edge.  top, under: the Face of its two sides (the photo) or a colour."""
    x0, x1, y0, y1 = rect
    out, hh = rounded(x0, x1, y0, y1, r) if r > 0 else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [disc(*h) for h in holes]
    body.add("board", edge, wall_face(out, hh, z0, z1))
    for face, z, up in ((top, z1, True), (under, z0, False)):
        f = flat_face(out, hh, z, up)
        if isinstance(face, Face):
            body.photo(face.picture, with_photo(f, face.corners()))
        elif face is not None:
            body.add("board", face, f)


def along_x(outline, holes, x0, x1):
    """A bar along x with this outline (y, z) and these holes through it."""
    b = plate(outline, holes, x0, x1)
    t = vtk.vtkTransform()
    t.SetMatrix([0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1])          # (y, z, x) -> (x, y, z)
    f = vtk.vtkTransformPolyDataFilter()
    f.SetInputData(b)
    f.SetTransform(t)
    f.Update()
    return f.GetOutput()


# ---------------------------------------------------------------- places of the parts (world, nod 0)
ZP, FLOOR = P.ZP, P.FLOOR
CX0, CX1, CY0, CY1 = P.CARRIER                             # CM4-IO-BASE-A outline (Waveshare drawing)
Z_CARRIER = FLOOR + 9.0               # top of the carrier standoffs
Z_CTOP = Z_CARRIER + 1.6              # top face of the carrier board
Z_PICO = FLOOR + P.PICO_SO            # 6 mm standoffs
Z_SHELF = P.SP_Z0                     # top of the SP16T shelf
Z_ADXL = FLOOR + P.ADXL_SO            # bottom of the GY-291 board on its standoffs
Z_TMC = FLOOR + 10.0                  # bottom of the TMC2209 board in its seat
CM4 = (-30.9, 24.1, -65.4, -25.4)     # the 55 x 40 mm module: over the two sockets of the carrier (its real outline)
Z_CM4 = Z_CTOP + 1.5                  # its underside: the sockets of the bought carrier are 1.5 mm high (photo of the board)
SINK_TOP = Z_CTOP + 11.0              # top of the heat sink on the processor (photos of the board, +-0.3 mm) ...
SINK_AT = (0.2, -47.9)                # ... and its middle
CARD = (P.PIG_MHF["A"][0], P.PIG_MHF["A"][1] + 15.2, FLOOR + P.PIG_MHF["A"][2] + 0.6)      # a corner of the AX210 (30 mm toward +x,
CARD_SCREW = (CARD[0], CARD[1] - 11.0)            # 22 toward -y, its label looks down), its screw in the middle of that end ...
SOCKETS = {nm: (CARD[0] + 1.8, P.PIG_MHF[nm][1], CARD[2]) for nm in "AB"}      # ... and its antenna sockets: PIG_MHF is where the cables leave the plugs


def pico_pin(n):
    """Pico H upside down on its standoffs (board x 38..59, y 5..56, USB at y = 5).  Top of pin n."""
    if n <= 20:                       # upside down, so pins 1..20 are the -x row
        x, y = 39.61, 6.37 + 2.54 * (n - 1)
    else:
        x, y = 57.39, 6.37 + 2.54 * (40 - n)
    return np.array([x, y, Z_PICO + 1.0 + 8.0])


TMC_ROW1 = ["EN", "MS1", "MS2", "PDN", "PDN2", "CLK", "STEP", "DIR"]
TMC_ROW2 = ["VM", "GND_M", "2B", "2A", "1A", "1B", "VDD", "GND_L"]


TMC_X = sum(P.TMC_SEAT[:2]) / 2.0                          # x of the middle of the TMC2209 in its seat


def tmc_pin(name):
    row = TMC_ROW1 if name in TMC_ROW1 else TMC_ROW2
    return np.array([TMC_X - 8.9 + 2.54 * row.index(name), 72.35 if row is TMC_ROW1 else 59.65, FLOOR + 11.6 + 8.0])


ADXL_PINS = ["GND", "VCC", "CS", "INT1", "INT2", "SDO", "SDA", "SCL"]


def adxl_pin(name):
    """GY-291 header pins up, along the board edge away from the holes (y 50.4)."""
    return np.array([6.1 + 2.54 * ADXL_PINS.index(name), 50.4, Z_ADXL + 1.6 + 8.5])


def sp_pin(row, side):
    """SP16T control header (2 x 8) on the board, 16 mm from the back edge.  Rows and columns are named as in the seller's list of
    the pins, with RF1 to RF4 at the top and the common port on the left: row 1 is at the top, column 'L' next to the common port."""
    return np.array([P.SP_HDR_X + 1.27 if side == "L" else P.SP_HDR_X - 1.27, -9.0 + 2.54 * (row - 1), Z_SHELF + 1.6 + 8.5])


def hdr40_pin(n):
    """CM4-IO-BASE-A 40-pin header along the long edge on the room side of the board (Waveshare drawing): pin 1 at the
    USB-C end, inner row.  Nothing is plugged here (the dupont plugs would not fit under the shelf)."""
    col, row = (n - 1) // 2, (n - 1) % 2
    return np.array([CX0 + 8.21 + 2.54 * col, CY1 - 4.66 + 2.54 * row, Z_CTOP + 9.0])


def sp_ports():
    """The 16 element ports of the SP16T (read off a photo taken from right above, see printed_parts.py)."""
    out = []
    for y in P.SP_PORTS_B:
        out.append(((P.SP_X[0], float(y)), (-1.0, 0.0)))
    for x in P.SP_PORTS_S:
        out.append(((float(x), -P.SP_Y), (0.0, -1.0)))
        out.append(((float(x), P.SP_Y), (0.0, 1.0)))
    return out


# the XH power socket of the SP16T (photos of the board that came): cream, its mouth level with the common-port long
# edge (+x), so the plug goes in sideways, toward -x; pins 2.5 mm apart
XH_Y, XH_W, XH_D, XH_H = P.SP_PWR_Y, 7.4, 7.3, 6.6
XH_IN = 0.0                                   # board edge -> mouth of the socket
XH_AXIS = 3.0                                 # pin axis over the board top


# ---------------------------------------------------------------- small pieces
def pin(top, length, w=0.64):
    """A square header pin that ends at top (its point), length long, straight down."""
    x, y, z = top
    r = w / math.sqrt(2.0)
    return lathe((x, y, z - length), (0, 0, 1), [(0.0, r), (length - 0.7, r), (length, 0.35 * r)], n=4, angle=20.0, turn=45.0)


def pin_block(x, y, z0, h=2.5, a=1.25):
    """One 2.54 mm cell of a header strip, its corners cut off so that the strip shows its notches."""
    c = 0.45
    q = [(x - a, y - a + c), (x - a + c, y - a), (x + a - c, y - a), (x + a, y - a + c), (x + a, y + a - c), (x + a - c, y + a),
         (x - a + c, y + a), (x - a, y + a - c)]
    return plate(q, [], z0, z0 + h)


def thread(s0, s1, r, deep=0.32, pitch=0.7):
    """Profile of a thread from s0 to s1 along an axis, drawn as rings."""
    k = max(1, int(round((s1 - s0) / pitch)))
    h = (s1 - s0) / k
    return [q for i in range(k) for q in ((s0 + i * h, r - deep), (s0 + (i + 0.5) * h, r))] + [(s1, r - deep)]


O, X, Z = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)


def jack_mouth(b, s, metal, r=2.9):
    """The open end of a female SMA jack whose end face is at x = s: rim, white insulator, gold contact with its hole."""
    b.add("metal", metal, lathe(O, X, [(s - 0.35, r), (s - 0.1, r), (s, r - 0.12), (s, 2.32), (s - 0.5, 2.28)], n=28, ends=False))
    b.add("plastic", PTFE, lathe(O, X, [(s - 0.4, 2.3), (s - 0.4, 0.62)], n=28, ends=False))
    b.add("metal", GOLD, lathe(O, X, [(s - 0.45, 0.64), (s - 0.25, 0.62), (s - 0.25, 0.42), (s - 1.2, 0.40)], n=14, ends=False))
    b.add("matte", HOLE, lathe(O, X, [(s - 0.6, 0.41), (s - 0.6, 0.02)], n=14, ends=False))


JACK_UP = 0.5                         # axis of an edge jack over the face of the board that carries its pin (the CAD's SP_ZM, SPLIT_JACK)


def edge_jack(metal, t):
    """SMA jack on the edge of a board t mm thick: x out of the board, z out of the face with the traces, where its pin lies;
    origin on the axis of the jack at the edge of the board."""
    b, top = Body(), -JACK_UP
    b.add("metal", metal, soft_box(0.0, 1.65, -4.75, 4.75, -4.0, 4.0, 0.18))
    b.add("metal", metal, lathe(O, X, [(1.6, 2.72), (3.9, 2.72)] + thread(3.9, 8.8, 3.17) + [(9.15, 2.9)], n=28, ends=False))
    jack_mouth(b, P.SMA_JACK[1], metal)
    for lo, hi in ((top, top + 0.95), (top - t - 0.95, top - t)):
        for y in (-3.9, 3.9):
            b.add("metal", metal, soft_box(-4.0, 0.3, y - 0.5, y + 0.5, lo, hi, 0.12))
    b.add("metal", GOLD, soft_box(-2.0, 0.2, -0.42, 0.42, top, 0.42, 0.1))
    return b


def hex_body(s0, s1, r=4.62, c=0.55, turn=0.0):
    return lathe(O, X, [(s0, r - c), (s0 + 0.6 * c, r), (s1 - 0.6 * c, r), (s1, r - c)], n=6, angle=25.0, turn=turn)


def ufl_adapter():
    """SMA plug - U.FL adapter on an edge jack (origin and x as in edge_jack): gold nut, back disc, the small U.FL socket."""
    b = Body()
    (h0, h1, _), (d0, d1, rd) = P.SMA_ADP_HEX, P.SMA_ADP_BACK
    b.add("metal", GOLD, lathe(O, X, [(h0, 3.3), (h0, 3.95), (h0 + 1.3, 4.0)], n=28, ends=False), hex_body(h0 + 1.2, h1),
          lathe(O, X, [(d0 - 0.05, rd + 0.35), (d0 + 0.35, rd + 0.3), (d0 + 0.45, rd - 0.2), (d1 - 0.15, rd - 0.2), (d1, rd - 0.4)], n=28),
          lathe(O, X, [(d1 - 0.1, 1.25), (d1 + 0.35, 1.25), (d1 + 0.35, 0.95), (d1 + 1.3, 1.0), (d1 + 1.3, 0.75), (d1 + 0.5, 0.75)], n=18,
                ends=False), lathe(O, X, [(d1, 0.22), (d1 + 1.1, 0.22)], n=8))
    b.add("plastic", PTFE, lathe(O, X, [(d1 + 0.55, 0.74), (d1 + 0.55, 0.2)], n=18, ends=False))
    return b


def attenuator():
    """6 dB attenuator on a jack (origin and x as in edge_jack): polished nut, grooved body, its own jack at the far end."""
    b = Body()
    j = P.SMA_JACK[1]
    b.add("metal", SILVER, lathe(O, X, [(j - 2.6, 3.3), (j - 2.6, 3.9), (j - 2.3, 4.0), (j, 4.0)], n=32, ends=False), hex_body(j - 0.05, j + 5.8),
          lathe(O, X, [(j + 5.7, 3.3), (j + 6.95, 3.3), (j + 6.95, 3.65), (j + 7.1, 3.8), (j + 14.5, 3.8), (j + 14.7, 3.65), (j + 14.7, 2.65),
                       (j + 19.05, 2.65)] + thread(j + 19.05, j + 22.45, 3.12) + [(j + 23.0, 2.75)], n=32, ends=False))
    jack_mouth(b, j + P.ATT_LEN, SILVER, 2.72)
    return b


def angle_plug():
    """Right-angle SMA plug: x out of the jack it sits on (origin at the end face of that jack), z the way its cable leaves."""
    b = Body()
    (n0, n1, _), (k0, k1, rk), (b0, b1), w = P.RA_NUT, P.RA_NECK, P.RA_BODY, P.RA_W / 2.0
    b.add("metal", GOLD, lathe(O, X, [(n0, 3.3), (n0, 3.95), (n0 + 1.4, 4.0)], n=28, ends=False), hex_body(n0 + 1.3, n1),
          lathe(O, X, [(k0 - 0.1, rk), (k1 + 0.1, rk)], n=24), soft_box(b0, b1 - 0.35, -w, w, -w, w, 0.45),
          lathe(O, X, [(b1 - 0.5, 2.75), (b1 - 0.1, 2.75), (b1, 2.6)], n=28),
          lathe((P.RA_AT, 0, 0), Z, [(w - 0.1, 2.35), (w + 1.2, 2.35), (w + 1.3, 1.9)], n=20))
    s0, s1, r = w + 0.7, P.RA_TUBE[0], P.RA_TUBE[1]
    b.add("plastic", BLACK, lathe((P.RA_AT, 0, 0), Z, [(s0, r + 0.42), (s0 + 1.6, r + 0.42), (s0 + 2.8, r - 0.1), (s1 - 0.5, r - 0.25),
                                                       (s1, r - 0.45)], n=20, angle=60.0))
    return b


def usb_a_shell(b, x0, x1, wy, wz, metal=SILVER):
    """The metal shell of a USB-A plug from x0 (in the housing) to its open end x1, with its two square windows."""
    t = 0.35
    b.add("metal", metal, along_x(rounded(-wy, wy, -wz, wz, 0.5, 3), [[(-wy + t, -wz + t), (wy - t, -wz + t), (wy - t, wz - t), (-wy + t, wz - t)]], x0, x1))
    b.add("plastic", (0.93, 0.93, 0.92), box(x0, x1 - 0.4, -wy + 0.6, wy - 0.6, -wz + 0.5, -0.1))
    for y in (-0.52 * wy, 0.52 * wy):
        xm = x0 + 0.45 * (x1 - x0)
        for s in (-1, 1):
            z = s * (wz + 0.02)
            b.add("matte", HOLE, box(xm - 1.2, xm + 1.2, y - 1.1, y + 1.1, min(z, z - s * 0.05), max(z, z - s * 0.05)))


def usb_c_shell(b, x0, x1, metal=STEEL, male=True):
    """A USB-C shell with its flat-oval outline from x0 to the open end x1: male (8.25 x 2.4 mm) or female (8.94 x 3.2 mm)."""
    wy, wz, t = (4.13, 1.2, 0.3) if male else (4.47, 1.6, 0.3)
    b.add("metal", metal, along_x(rounded(-wy, wy, -wz, wz, wz - 0.02, 6), [rounded(-wy + t, wy - t, -wz + t, wz - t, wz - t - 0.02, 6)], x0, x1))
    d = 1.0 if x1 > x0 else -1.0
    e = sorted((x0, x1 - d * (0.35 if male else 5.5)))    # the dark inside: right behind the rim of a plug, deep in a socket
    b.add("matte", HOLE, box(e[0], e[1], -wy + t, wy - t, -wz + t, wz - t))
    if not male:
        e = sorted((x0, x1 - d * 0.6))
        b.add("plastic", BLACK, box(e[0], e[1], -3.3, 3.3, -0.35, 0.35))


def relief_rings(p, d, r, n=4, pitch=1.6):
    """The ribbed strain relief behind a moulded plug: rings along d from p."""
    d = unit(d)
    prof = []
    for i in range(n):
        s = i * pitch
        prof += [(s, r - 0.45), (s + 0.12, r), (s + 0.55 * pitch, r - 0.06 * i), (s + 0.6 * pitch, r - 0.45)]
    return lathe(p, d, prof + [(n * pitch, r - 0.55)], n=18, angle=30.0)


def block(body, face, look, colour, u0, u1, v0, v1, h0, h1, c=0.25):
    """A block with small round edges on a Face: its place as in the picture (mm), its heights over the face."""
    body.put(Body().add(look, colour, soft_box(u0, u1, -v1, -v0, h0, h1, c)), face.place())


def lettering(text, high, colour=BLACK):
    """Printed letters `high` mm high, centred on the origin, along x, looking to +z."""
    t = vtk.vtkVectorText()
    t.SetText(text)
    t.Update()
    x0, x1, y0, y1, _, _ = t.GetOutput().GetBounds()
    k = high / (y1 - y0)
    p = np.array([t.GetOutput().GetPoint(i) for i in range(t.GetOutput().GetNumberOfPoints())])
    tri = arrays(t.GetOutput())[2]
    a, b, c = (p[tri[:, i]] for i in range(3))
    turned = np.cross(b - a, c - a)[:, 2] < 0.0
    tri[turned] = tri[turned][:, ::-1]
    q = (p - [(x0 + x1) / 2.0, (y0 + y1) / 2.0, 0.0]) * k
    return Body().add("matte", colour, surface_polydata(q, np.tile([0.0, 0.0, 1.0], (len(q), 1)), tri))


def screw_slot(at, r, look="metal", colour=STEEL):
    """A pan-head screw seen from outside: at = frame() of the middle of its seat, z out of the face."""
    b = Body().add(look, colour, lathe(O, Z, [(0.0, r), (0.3 * r, 0.96 * r), (0.55 * r, 0.7 * r), (0.62 * r, 0.3 * r)], n=16, angle=50.0))
    b.add("matte", HOLE, cross_recess((0, 0, 0.6 * r), Z, 0.55 * r, 0.06 * r + 0.02))
    return Body().put(b, at)


# ---------------------------------------------------------------- pieces that several parts share
PIN = (0.90, 0.84, 0.66)                       # header pins: gold flash, paler than the SMA parts


def pins(tops, length):
    return Body().add("metal", PIN, *[pin(p, length) for p in tops])


def header(body, cells, z0, colour, h=2.5):
    """The plastic of a pin header, one cell per pin."""
    body.add("plastic", HDR.get(colour, BLACK), *[pin_block(x, y, z0, h) for (x, y) in cells])


def loft(outline, inset, z0, z1, e, look, colour, steps=5):
    """A slab with this outline whose upper and lower edges are rounded with radius e.  inset(d): the outline moved in by d."""
    rows = [(z0 + e * (1.0 - math.cos(a)), e * (1.0 - math.sin(a))) for a in np.radians(np.linspace(0.0, 90.0, steps + 1))]
    rows += [(z0 + z1 - z, d) for (z, d) in rows[::-1]]
    ring = [np.column_stack([np.array(inset(d)), np.full(len(outline), z)]) for (z, d) in rows]
    n, p, tri = len(outline), np.vstack(ring), []
    for i in range(len(ring) - 1):
        for j in range(n):
            a, b, c, d = i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j
            tri += [(a, b, c), (a, c, d)]
    side = with_normals(surface_polydata(p, np.zeros_like(p), np.array(tri)), 60.0)
    return Body().add(look, colour, side, flat_face([tuple(q) for q in np.array(inset(e))], [], z0, False),
                      flat_face([tuple(q) for q in np.array(inset(e))], [], z1, True))


def pillow(x0, x1, y0, y1, z0, z1, r, e, look, colour):
    """A box with corner radius r in plan and edges rounded with radius e (the power bank)."""
    return loft(rounded(x0, x1, y0, y1, r, 6), lambda d: rounded(x0 + d, x1 - d, y0 + d, y1 - d, max(r - d, 0.3), 6), z0, z1, e, look, colour)


def moved_body(body, d):
    return Body().put(body, (np.eye(3), np.asarray(d, float)))
