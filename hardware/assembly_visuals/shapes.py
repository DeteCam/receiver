"""Shape helpers of the assembly pictures: simple solids as vtkPolyData (world mm), coloured point by point, and flat faces
that carry a photo.  Used by make_assembly_video.py (screws, wires, printed parts) and bought_parts.py (the bought parts)."""
import math

import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray


# ---------------------------------------------------------------- polydata from arrays
def polydata(points, faces, normals=None, uv=None):
    """Points (n x 3) and faces (lists of point numbers, any number of corners) as polydata, with point normals and texture
    coordinates when given."""
    pd = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(points, np.float32), deep=True))
    pd.SetPoints(pts)
    flat = np.concatenate([np.r_[len(f), f] for f in faces]).astype(np.int64)
    cells = vtk.vtkCellArray()
    cells.ImportLegacyFormat(numpy_to_vtkIdTypeArray(flat, deep=True))
    pd.SetPolys(cells)
    if normals is not None:
        n = numpy_to_vtk(np.ascontiguousarray(normals, np.float32), deep=True)
        n.SetName("Normals")
        pd.GetPointData().SetNormals(n)
    if uv is not None:
        t = numpy_to_vtk(np.ascontiguousarray(uv, np.float32), deep=True)
        t.SetName("uv")
        pd.GetPointData().SetTCoords(t)
    return pd


def with_normals(pd, angle=35.0):
    """Point normals; edges sharper than angle (deg) stay sharp."""
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(pd)
    n.SetFeatureAngle(angle)
    n.SplittingOn()
    n.ConsistencyOn()
    n.AutoOrientNormalsOn()
    n.Update()
    return n.GetOutput()


def merge(*pds):
    a = vtk.vtkAppendPolyData()
    for pd in pds:
        a.AddInputData(pd)
    a.Update()
    return a.GetOutput()


def moved(pd, *steps):
    """pd after the given steps, first to last: ("t", x, y, z) shift, ("x" | "y" | "z", deg) turn about that axis."""
    t = vtk.vtkTransform()
    t.PostMultiply()
    for s in steps:
        if s[0] == "t":
            t.Translate(*s[1:])
        else:
            {"x": t.RotateX, "y": t.RotateY, "z": t.RotateZ}[s[0]](s[1])
    f = vtk.vtkTransformPolyDataFilter()
    f.SetInputData(pd)
    f.SetTransform(t)
    f.Update()
    return f.GetOutput()


# ---------------------------------------------------------------- colour
def paint(pd, rgb):
    """A copy of pd whose points all carry one colour (unsigned char point scalars 'rgb'): parts of several colours can then be
    merged into one item (chips and connectors on the boards, the plugs on the wire ends)."""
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


# ---------------------------------------------------------------- solids
def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def box(x0, x1, y0, y1, z0, z1):
    s = vtk.vtkCubeSource()
    s.SetBounds(x0, x1, y0, y1, z0, z1)
    s.Update()
    return s.GetOutput()


def soft_box(x0, x1, y0, y1, z0, z1, c=0.3):
    """A box with small rounded edges (c mm): they catch the light, as the edges of real parts do.  Every face is flat, the
    strips between them are shaded from one face to the next."""
    lo, hi = np.array([x0, y0, z0], float), np.array([x1, y1, z1], float)
    c = min(c, 0.45 * float((hi - lo).min()))
    pts, nrm, at = [], [], {}
    for s in [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]:
        corner = np.where(np.array(s) == 1, hi, lo)
        out = np.where(np.array(s) == 1, 1.0, -1.0)
        for a in range(3):                                # the point of this corner that lies on the face across axis a
            p = corner - c * out
            p[a] = corner[a]
            n = np.zeros(3)
            n[a] = out[a]
            at[s, a] = len(pts)
            pts.append(p)
            nrm.append(n)
    faces = []

    def put(ids):                                         # corners in the order that looks outward
        q = np.array([pts[i] for i in ids])
        n = np.cross(q[1] - q[0], q[2] - q[0])
        faces.append(ids if np.dot(n, q.mean(0) - (lo + hi) / 2.0) > 0 else ids[::-1])
    for a in range(3):
        b, d = [k for k in range(3) if k != a]
        for e in (0, 1):
            ring = []
            for (u, v) in ((0, 0), (1, 0), (1, 1), (0, 1)):
                s = [0, 0, 0]
                s[a], s[b], s[d] = e, u, v
                ring.append(at[tuple(s), a])
            put(ring)
        for u in (0, 1):                                  # the four edges along axis a
            for v in (0, 1):
                s0, s1 = [0, 0, 0], [0, 0, 0]
                s0[b], s0[d], s1[b], s1[d], s1[a] = u, v, u, v, 1
                put([at[tuple(s0), b], at[tuple(s1), b], at[tuple(s1), d], at[tuple(s0), d]])
    for s in {k[0] for k in at}:
        put([at[s, 0], at[s, 1], at[s, 2]])
    return polydata(pts, faces, nrm)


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


def across(axis):
    """Two unit vectors square to an axis and to each other."""
    a = unit(axis)
    u = unit(np.cross(a, [1.0, 0.0, 0.0] if abs(a[0]) < 0.9 else [0.0, 1.0, 0.0]))
    return u, np.cross(a, u)


def lathe(c, axis, profile, n=28, angle=40.0, ends=True, turn=0.0):
    """Surface of revolution about the line through c along axis: profile = [(s along the axis, r), ...] (V-groove
    bearings).  Ends are closed with discs unless ends is False.  n = 6: a hexagon (r = half its width across corners);
    turn: where its first corner stands (deg)."""
    a = unit(axis)
    u, v = across(a)
    c = np.asarray(c, float)
    prof = [(profile[0][0], 0.0)] + list(profile) + [(profile[-1][0], 0.0)] if ends else list(profile)
    t = 2.0 * math.pi * np.arange(n) / n + math.radians(turn)
    rim = np.outer(np.cos(t), u) + np.outer(np.sin(t), v)
    pts = np.vstack([c + a * s_ + r_ * rim for s_, r_ in prof])
    faces = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j]
             for i in range(len(prof) - 1) for j in range(n)]
    return with_normals(polydata(pts, faces), angle)


def sphere(c, r, n=14):
    s = vtk.vtkSphereSource()
    s.SetCenter(*map(float, c))
    s.SetRadius(r)
    s.SetThetaResolution(n)
    s.SetPhiResolution(n)
    s.Update()
    return s.GetOutput()


def rounded(x0, x1, y0, y1, r, n=6):
    """Outline of a rectangle with round corners, counter-clockwise."""
    out = []
    for cx, cy, a0 in ((x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 90.0), (x0 + r, y0 + r, 180.0), (x1 - r, y0 + r, 270.0)):
        for a in np.radians(np.linspace(a0, a0 + 90.0, n + 1)):
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def disc(cx, cy, r, n=20):
    return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in 2.0 * math.pi * np.arange(n) / n]


def flat_face(outline, holes=(), z=0.0, up=True):
    """The flat face inside an outline and outside its holes (lists of (x, y)), at height z, looking up (+z) or down."""
    loops = [np.asarray(outline, float)] + [np.asarray(h, float) for h in holes]
    pts = np.vstack(loops)
    pd = vtk.vtkPolyData()
    p = vtk.vtkPoints()
    for x, y in pts:
        p.InsertNextPoint(x, y, 0.0)
    pd.SetPoints(p)
    cells, k = vtk.vtkCellArray(), 0
    for lp in loops:
        cells.InsertNextCell(len(lp) + 1)
        for i in list(range(len(lp))) + [0]:
            cells.InsertCellPoint(k + i)
        k += len(lp)
    pd.SetLines(cells)
    f = vtk.vtkContourTriangulator()
    f.SetInputData(pd)
    f.Update()
    ids = vtk.vtkIdList()
    tri, out = f.GetOutput().GetPolys(), []
    q = np.array([f.GetOutput().GetPoint(i)[:2] for i in range(f.GetOutput().GetNumberOfPoints())])
    tri.InitTraversal()
    while tri.GetNextCell(ids):
        c = [ids.GetId(i) for i in range(3)]
        (ax, ay), (bx, by), (cx, cy) = q[c[0]], q[c[1]], q[c[2]]
        ccw = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0
        out.append(c if ccw == up else c[::-1])
    return polydata(np.column_stack([q, np.full(len(q), z)]), out, np.tile([0.0, 0.0, 1.0 if up else -1.0], (len(q), 1)))


def wall_face(outline, holes, z0, z1):
    """The side walls between z0 and z1 of a plate with this outline and these holes (round parts shaded smooth)."""
    out = []
    for k, lp in enumerate([outline] + list(holes)):
        q = np.asarray(lp, float)
        area = 0.5 * float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))
        if (area > 0) != (k == 0):                        # outline counter-clockwise, holes clockwise: walls look out of the material
            q = q[::-1]
        n = len(q)
        pts = np.vstack([np.column_stack([q, np.full(n, z)]) for z in (z0, z1)])
        faces = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        nm = vtk.vtkPolyDataNormals()
        nm.SetInputData(polydata(pts, faces))
        nm.SetFeatureAngle(40)
        nm.SplittingOn()
        nm.ConsistencyOff()
        nm.Update()
        out.append(nm.GetOutput())
    return merge(*out)


def plate(outline, holes, z0, z1):
    """A flat plate with holes, closed all round."""
    return merge(flat_face(outline, holes, z1, True), flat_face(outline, holes, z0, False), wall_face(outline, holes, z0, z1))


def hexnut(c, axis, af=5.5, h=2.4, bore=0.0, flat=None):
    """A nut across flats af and h high about c; bore: diameter of its hole (0: none, closed by the screw anyway);
    flat: the way one of its flat sides looks (None: any)."""
    r = af / math.sqrt(3.0)
    turn = 0.0
    if flat is not None:
        u, v = across(axis)
        turn = math.degrees(math.atan2(np.dot(flat, v), np.dot(flat, u))) + 30.0
    e = 0.28 * (r - af / 2.0) + 0.12                      # the corners are chamfered on both faces
    body = lathe(c, axis, [(-h / 2, r - 2.2 * e), (-h / 2 + e, r), (h / 2 - e, r), (h / 2, r - 2.2 * e)] if bore <= 0 else
                 [(h / 2, bore / 2), (-h / 2, bore / 2), (-h / 2, r - 2.2 * e), (-h / 2 + e, r), (h / 2 - e, r), (h / 2, r - 2.2 * e),
                  (h / 2, bore / 2)], n=6, angle=25.0, ends=bore <= 0, turn=turn)
    return body


def cross_recess(c, axis, r, deep):
    """The cross slot of a screw head as four dark notches standing in its face: thin plates a little proud of the head."""
    a = unit(axis)
    u, v = across(a)
    c = np.asarray(c, float)
    w = 0.24 * r
    out = []
    for p, q in ((u, v), (v, -u)):
        pts = [c + a * h + s * r * p + t * w * q for h in (0.0, deep) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append(with_normals(polydata(pts, [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]), 30.0))
    return merge(*out)


def shank_pd(h, a, length, d):
    """The threaded shank of a screw, from the point h along the unit vector a."""
    r = d / 2.0
    pitch = 0.5 * max(1.0, d / 3.0)
    k = max(2, int(round((length - 0.6) / pitch)))
    prof = []
    for i in range(k):                                    # rings instead of a helix: at this size they look the same
        s = 0.3 + i * (length - 0.6) / k
        prof += [(s, r - 0.24), (s + 0.5 * pitch, r)]
    return lathe(h, a, [(0.0, r - 0.1)] + prof + [(length - 0.3, r - 0.24), (length, r - 0.55)], n=12, angle=70.0)


def hex_bolt(head, axis, length, d=6.0, af=10.0, k=4.0):
    """Hexagon bolt whose head (af across flats, k high) bears on the point `head`, shank going along `axis`."""
    a = unit(axis)
    h = np.asarray(head, float)
    return merge(shank_pd(h, a, length, d), hexnut(h - a * k / 2.0, a, af, k))


def screw_pd(head, axis, length, kind="pan", d=3.0):
    """Screw whose head bears on the point `head`, shank going along `axis`: threaded shank, pan or countersunk head."""
    a = unit(axis)
    h = np.asarray(head, float)
    r = d / 2.0
    shank = shank_pd(h, a, length, d)
    if kind == "flat":
        rh = d                                            # countersunk head, its top flush with `head`
        hd = lathe(h, a, [(0.0, rh - 0.15), (0.15, rh), (1.65, r)], n=22, angle=30.0)
    else:
        rh = d * 0.92
        hd = lathe(h, -a, [(0.0, rh - 0.05), (0.1, rh), (1.05, rh), (1.6, 0.86 * rh), (2.0, 0.60 * rh), (2.2, 0.32 * rh)], n=22, angle=50.0)
    return merge(shank, hd)


def screw_mark(head, axis, kind="pan", d=3.0):
    """The dark cross slot of screw_pd's head."""
    a = unit(axis)
    if kind == "flat":
        return cross_recess(np.asarray(head, float) - 0.02 * a, a, 0.52 * d, 0.02)
    return cross_recess(np.asarray(head, float) - 2.215 * a, a, 0.44 * d, 0.4)


# ---------------------------------------------------------------- faces that carry a photo
def with_photo(pd, corners):
    """pd (a flat face, or several at the same place) with texture coordinates for a picture whose top-left, top-right,
    bottom-right and bottom-left corners lie at the given world points (a rectangle or a parallelogram)."""
    tl, tr, _, bl = [np.asarray(c, float) for c in corners]
    e1, e2 = tr - tl, bl - tl
    q = np.array([pd.GetPoint(i) for i in range(pd.GetNumberOfPoints())]) - tl
    g = np.linalg.inv([[e1 @ e1, e1 @ e2], [e1 @ e2, e2 @ e2]])
    s = np.column_stack([q @ e1, q @ e2]) @ g.T
    out = vtk.vtkPolyData()
    out.DeepCopy(pd)
    t = numpy_to_vtk(np.ascontiguousarray(np.column_stack([s[:, 0], 1.0 - s[:, 1]]), np.float32), deep=True)
    t.SetName("uv")
    out.GetPointData().SetTCoords(t)
    return out


def quad_face(corners):
    """A flat four-corner face, its corners given as the picture on it has them: top-left, top-right, bottom-right,
    bottom-left (it looks toward the side from which they run clockwise)."""
    q = np.asarray(corners, float)
    n = unit(np.cross(q[3] - q[0], q[1] - q[0]))
    return polydata(q, [[0, 3, 2, 1]], np.tile(n, (4, 1)))


# ---------------------------------------------------------------- lines
def smooth_pts(pts, k=0.9, step=1.5):
    """A wire through the given points as a smooth curve, the way a real wire bends (centripetal Catmull-Rom spline,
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


def polyline_len(pts):
    pts = np.asarray(pts, float)
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])


def partial(pts, f):
    """First fraction f (0..1) of a polyline; f < 0: its last -f."""
    pts = np.asarray(pts, float)
    if f < 0:
        return partial(pts[::-1], -f)[::-1]
    L = polyline_len(pts)
    s = max(1e-3, f) * L[-1]
    k = int(np.searchsorted(L, s))
    if k >= len(pts):
        return pts
    k = max(1, k)
    t = (s - L[k - 1]) / max(1e-9, L[k] - L[k - 1])
    return np.vstack([pts[:k], pts[k - 1] + t * (pts[k] - pts[k - 1])])
