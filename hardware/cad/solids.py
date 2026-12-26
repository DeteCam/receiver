"""Tools that make the simple solids the parts are built from (CadQuery): boxes, cylinders, prisms, screw and nut pockets, text."""
import math

import cadquery as cq

from dimensions import COL_RIB, CS_R, ZP


def B(x0, x1, y0, y1, z0, z1, rz=0.0, rbot=0.0, rtop=0.0):
    w = cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0)
    if rz:
        w = w.edges("|Z").fillet(rz)
    if rbot:
        w = w.faces("<Z").edges().fillet(rbot)
    if rtop:
        w = w.faces(">Z").edges().fillet(rtop)
    return w.val().translate(cq.Vector((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def C(r, p0, p1):
    a = cq.Vector(*p0)
    d = cq.Vector(*p1) - a
    return cq.Solid.makeCylinder(r, d.Length, a, d.normalized())


def K(r0, r1, p0, p1):
    a = cq.Vector(*p0)
    d = cq.Vector(*p1) - a
    return cq.Solid.makeCone(r0, r1, d.Length, a, d.normalized())


def XZ(pts, y0, y1):
    """Prism of a polygon given in (x, z), from y0 to y1."""
    return cq.Workplane("XZ").polyline(pts).close().extrude(y1 - y0).val().translate(cq.Vector(0, y1, 0))


def YZ(pts, x0, x1):
    """Prism of a polygon given in (y, z), from x0 to x1."""
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).val().translate(cq.Vector(x0, 0, 0))


def XY(pts, z0, z1):
    """Prism of a polygon given in (x, y), from z0 to z1."""
    return cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0).val().translate(cq.Vector(0, 0, z0))


def U(a, *bs):
    return a.fuse(*bs).clean() if bs else a


def D(a, *bs):
    return a.cut(*bs) if bs else a


def lead_hole(x0, x1, y0, y1, z0, z1, top=None, bottom=None):
    """Cutter of a rectangular hole through a plate z0..z1. top, bottom = (dx, dy, dz): a lead-in at that face, where the hole is
    wider by dx on both x edges and by dy on both y edges, over a depth of dz. No sharp edge for a cable or its plug."""
    out = [B(x0, x1, y0, y1, z0 - 1.0, z1 + 1.0)]
    for z, up, lead in ((z1, 1.0, top), (z0, -1.0, bottom)):
        if lead:
            dx, dy, dz = lead
            wires = [cq.Wire.makePolygon([cq.Vector(x, y, z + up * dz * (f - 1.0)) for (x, y) in (
                (x0 - f * dx, y0 - f * dy), (x1 + f * dx, y0 - f * dy), (x1 + f * dx, y1 + f * dy), (x0 - f * dx, y1 + f * dy))], close=True)
                for f in (0.0, 1.02)]
            out.append(cq.Solid.makeLoft(wires, True))
    return U(*out)


def rotz(shape, deg):
    return shape.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), deg)


def hexnut(x, y, z, axis, depth, af=5.7):
    """Hexagonal pocket for an M3 nut (across flats af), axis 'x' | 'y' | 'z', starting at the point, depth along +axis."""
    r = af / math.sqrt(3.0)
    pts = [(r * math.cos(math.radians(30 + 60 * k)), r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
    if axis == "z":
        return cq.Workplane("XY").polyline(pts).close().extrude(depth).val().translate(cq.Vector(x, y, z))
    if axis == "y":
        s = cq.Workplane("XZ").polyline(pts).close().extrude(-depth).val()
        return s.translate(cq.Vector(x, y, z))
    s = cq.Workplane("YZ").polyline(pts).close().extrude(depth).val()
    return s.translate(cq.Vector(x, y, z))


def csink(x, y, z, down=True, r_hole=1.7, depth=8.0):
    """Hole for a plastic M3 flat-head screw entering at the surface z: countersink + through hole.
    down=True: the head is on the top surface (screw goes down), False: head on a bottom surface (screw goes up)."""
    s = -1.0 if down else 1.0
    return U(C(r_hole, (x, y, z - s * 0.1), (x, y, z + s * depth)),
             K(CS_R, r_hole, (x, y, z - s * 0.01), (x, y, z + s * (CS_R - r_hole))))


def ring_xy(k, r):
    a = 2.0 * math.pi * k / 16
    return r * math.cos(a), r * math.sin(a)


def text(s, size, depth, at, plane="YZ", rot=0.0):
    """Raised text on a face: plane 'YZ' (front face, reading along +y) or 'XY'."""
    w = cq.Workplane(plane).text(s, size, depth, kind="bold", halign="center", valign="center")
    v = w.val()
    if rot:
        v = v.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), rot)
    return v.translate(cq.Vector(*at))


def about_axis(shape, deg):
    """Turn a shape about the nod axis (y through x 0, z ZP) so that a feature built at angle 0 (+x) lands at angle deg
    (0 = +x, 90 = up, in the x-z plane seen with x to the right)."""
    return shape.rotate(cq.Vector(0, 0, ZP), cq.Vector(0, 1, ZP), -deg)


def sector(a0, a1, y0, y1, r=40.0):
    """Pie slice about the nod axis from angle a0 to a1 (deg, a1 > a0), y0..y1: used to cut rings to an arc."""
    n = max(2, int(math.ceil((a1 - a0) / 4.0)))
    pts = [(0.0, ZP)] + [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), ZP + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
                         for i in range(n + 1)]
    return XZ(pts, y0, y1)


def col_ribs(r_hole, z0, z1, rr=0.6):
    """Three vertical crush ribs (0, 120, 240 deg) that reach COL_RIB into a column hole of radius r_hole."""
    rc = r_hole - COL_RIB + rr
    return [C(rr, (rc * math.cos(math.radians(a)), rc * math.sin(math.radians(a)), z0),
              (rc * math.cos(math.radians(a)), rc * math.sin(math.radians(a)), z1)) for a in (0.0, 120.0, 240.0)]
