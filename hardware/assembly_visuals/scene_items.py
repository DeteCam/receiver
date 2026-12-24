"""The items of the assembly scene: one name, one place, one or more surfaces.  SCENE holds them all; add() makes an item from
one surface, add_body() from a bought part (parts_common.Body), add_wire() from the points of a wire.  Everything is drawn in
world millimetres at nod 0 and moved by assembly_play.py."""
import numpy as np
import vtk

from parts_common import GOLD, surface_polydata
from scene_style import COPPER, CREAM, HOUSING, WIRE_DIM, WIRE_DIM_F
from shapes import cyl, merge, mix, painted, polyline_len, smooth_pts, tube, unit
from studio import LOOKS, material

REN = vtk.vtkRenderer()                        # the one renderer of the scene (make_assembly_video.render() opens its window)
SCENE = {}


def stretch_w(pts, at_end=True):
    """How much each point of a wire moves when one end is lifted: the plugged end fully, the far end not at all."""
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
    own (the spring and the tied cord move along +y with the nod)."""
    pts = np.asarray(pts, float)
    w = stretch_w(pts, at_end) if w is None else np.asarray(w, float)
    return pts + np.outer(w, [0.0, 0.0, h] if d is None else h * np.asarray(d, float))


class Item:
    """One thing of the scene.  Its first surface is its actor; the other surfaces (kids) follow it (follow())."""

    def __init__(self, name, pd, color, opacity=1.0, group="", look="plastic", photo=None):
        self.name, self.pd, self.color, self.group, self.look = name, pd, color, group, look
        self.mapper = vtk.vtkPolyDataMapper()
        self.mapper.SetInputData(pd)
        self.actor = vtk.vtkActor()
        self.actor.SetMapper(self.mapper)
        self.actor.GetProperty().SetColor(*color)
        material(self.actor, look, photo)
        self.base_opacity = opacity * LOOKS[look][2]
        self.actor.GetProperty().SetOpacity(self.base_opacity)
        self.actor.VisibilityOff()
        self.kids = []                         # the other surfaces that go with it: (actor, its opacity)
        self.body = None                       # a bought part: its parts_common.Body
        self.wire = None                       # polyline (for growing wires)
        self.wire_r = 0.7
        self.shown = (1.0, 0.0, 0)             # (grown part, end lift, look) of the wire the mapper shows now
        self.sw = None                         # own weights of the moving end (else stretch_w) ...
        self.sdir = None                       # ... and the direction it moves in (else +z)
        self.keys = None                       # a loose jumper: the shapes it goes through (loose_jumpers.key_shapes)
        self.curve, self.knot = None, None     # the wire as a smooth curve (dense points), index of each given point
        self.wcol = None                       # ... colour of an electric wire (its plugs are drawn with it, FITTINGS)
        self.ends = (None, None)               # ... what its two ends carry: "dupont", "strip", "xh", "ph", "ufl"
        self.plug = None                       # ... way the U.FL plug on its end goes on (else along the end of the wire)

    def kid(self, pd, color=(1.0, 1.0, 1.0), look="plastic", photo=None):
        """One more surface that goes with this item."""
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(pd)
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*color)
        material(actor, look, photo)
        actor.VisibilityOff()
        REN.AddActor(actor)
        self.kids.append((actor, LOOKS[look][2]))

    def follow(self):
        """The kids are shown, moved and faded as the item itself."""
        f = self.actor.GetProperty().GetOpacity() / LOOKS[self.look][2]
        for actor, own in self.kids:
            actor.SetVisibility(self.actor.GetVisibility())
            actor.SetUserTransform(self.actor.GetUserTransform())
            actor.GetProperty().SetOpacity(own * f)


def add(name, pd, color, opacity=1.0, group="", look="plastic"):
    it = Item(name, pd, color, opacity, group, look)
    SCENE[name] = it
    REN.AddActor(it.actor)
    return it


def add_body(name, body, group=""):
    """A bought part as one item: every surface in its own material, the flat faces with the seller photos."""
    shapes = [(look, surface_polydata(p, n, t, rgb=rgb), None) for look, p, n, t, rgb in body.surfaces()]
    shapes += [("board", surface_polydata(p, n, t, uv=uv), pic) for pic, p, n, t, uv in body.pictures()]
    look, pd, pic = shapes[0]
    it = Item(name, pd, (1.0, 1.0, 1.0), 1.0, group, look, pic)
    SCENE[name] = it
    REN.AddActor(it.actor)
    for look, pd, pic in shapes[1:]:
        it.kid(pd, look=look, photo=pic)
    it.body = body
    it.pd = merge(*[pd for _, pd, _ in shapes])            # all of it, for its bounds
    return it


# what sits on the end of a wire, as (from, to, half width, sides, colour) along the way the end points (mm from the
# wire's end point, + = beyond it).  Sizes: Dupont housing 2.54 x 2.54 x 14 mm on a 6 mm pin, WAGO 221 strip length 11 mm,
# JST XH housing about 5.8 mm high, JST PH housing 4.5 mm, U.FL / MHF4 plug about 2.6 mm across (catalogue sizes)
FITTINGS = {"dupont": [(-8.0, 6.0, 1.8, 4, HOUSING)],
            "pin": [(-14.0, 0.0, 1.8, 4, HOUSING), (0.0, 6.0, 0.36, 6, COPPER)],
            "strip": [(-0.3, 9.0, 0.42, 8, COPPER)],
            "xh": [(-6.0, 1.0, 1.75, 4, CREAM)],
            "ph": [(-5.5, 1.5, 1.35, 4, CREAM)],
            "ufl": [(-1.5, 0.7, 1.45, 16, GOLD)]}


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
        if kind == "ufl" and it.plug is not None:           # the plug snaps on along the axis of its socket, the cable leaves sideways
            d = it.plug
        for (u0, u1, hw, sides, c) in FITTINGS[kind]:
            parts.append((cyl(tip + u0 * d, tip + u1 * d, hw, sides), c))
    return painted(*parts)


def add_wire(name, pts, color, r=0.7, group="", k=None, ends=None, look="plastic", plug=None):
    """A wire through pts.  ends: what its two ends carry (FITTINGS); giving it makes this an electric wire, drawn as a smooth
    curve and paler while another wire is being plugged.  k: how round (0 = straight pieces, the default for ties, the cord
    and the spring; 0.9 for electric wires).  plug: the way a U.FL plug on its last end goes on."""
    pts = np.asarray(pts, float)
    it = add(name, tube(pts, r), color, group=group, look=look)
    it.wire, it.wire_r = pts, r
    it.curve, it.knot = smooth_pts(pts, (0.9 if ends is not None else 0.0) if k is None else k)
    if ends is not None:
        it.wcol, it.ends = tuple(color), tuple(ends)
    if plug is not None:
        it.plug = unit(plug)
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
