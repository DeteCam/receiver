"""thin_wall_medium.py: a thin PLA wall on a coarse FDTD grid as an effective medium.   [simulation]

Why: the cover wall (0.8 .. 1.6 mm) is thinner than the 2 mm grid cell.  Meep's own subpixel averaging is right for a
thin wall that is ONE object (validation 2, check_slab_normal_incidence.py), but the cover was first built as a PLA body with an air
body inside it; a cell that holds both faces then counts the air outside the wall as PLA (validation 2b,
check_slab_oblique_incidence.py: wall up to (d + cell) / 2 thick, depending on where the wall sits in the cell).  This module does the
averaging itself, the same rule Meep applies at a single interface (Kottke, Farjadpour, Johnson 2008):
    f       = part of the cell that is PLA (area of the wall's cross-section inside a cell-sized square)
    eps_par = 1 + f (eps - 1)                 for the field along the wall      (mean of eps)
    eps_nor = 1 / (1 - f + f / eps)           for the field through the wall    (mean of 1 / eps)
    tensor  = eps_par I + (eps_nor - eps_par) n n^T,   n = normal of the nearest face
evaluated at each field component's own grid point (the function is given to Meep as a material function, which Meep
does not average again).  The cross-section is a polygon: in (r, z) for a body of revolution, in (x, y) for a 2-D test.
"""
import math
import meep as mp


def clip_area(poly, u0, u1, v0, v1):
    """Area of polygon (list of (u, v)) inside the rectangle u0..u1 x v0..v1 (Sutherland-Hodgman; the polygon may be
    non-convex: the signed area of the clipped outline is still right)."""
    pts = poly
    for axis, val, ge in ((0, u0, True), (0, u1, False), (1, v0, True), (1, v1, False)):
        n = len(pts)
        if n == 0:
            return 0.0
        out = []
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            ia = (a[axis] >= val) if ge else (a[axis] <= val)
            ib = (b[axis] >= val) if ge else (b[axis] <= val)
            if ia != ib:
                t = (val - a[axis]) / (b[axis] - a[axis])
                x = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                if ia:
                    out.append(a)
                    out.append(x)
                else:
                    out.append(x)
            elif ia:
                out.append(a)
        pts = out
    s = 0.0
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        s += a[0] * b[1] - b[0] * a[1]
    return abs(s) * 0.5


class Wall:
    """Cross-section = plus polygons minus minus polygons (lists of (u, v)).  skip: edges (as index pairs (polygon
    number among plus + minus, edge number)) that are not real faces (the axis of a body of revolution)."""

    def __init__(self, plus, minus, eps, tand, fcen, h, skip=()):
        self.plus, self.minus = [list(p) for p in plus], [list(p) for p in minus]
        self.eps, self.tand, self.fcen, self.h = eps, tand, fcen, h
        self.edges = []
        for k, poly in enumerate(self.plus + self.minus):
            for i in range(len(poly)):
                if (k, i) in skip:
                    continue
                a, b = poly[i], poly[(i + 1) % len(poly)]
                du, dv = b[0] - a[0], b[1] - a[1]
                ln = math.hypot(du, dv)
                if ln > 1e-9:
                    self.edges.append((a[0], a[1], du, dv, ln * ln, dv / ln, -du / ln))
        us = [p[0] for poly in self.plus for p in poly]
        vs = [p[1] for poly in self.plus for p in poly]
        self.box = (min(us) - h, max(us) + h, min(vs) - h, max(vs) + h)
        self.air = mp.Medium(epsilon=1.0)
        self.full = mp.Medium(epsilon=eps, D_conductivity=2 * math.pi * fcen * tand)
        self.n_part = 0

    def fill(self, u, v):
        hh = 0.5 * self.h
        a = sum(clip_area(p, u - hh, u + hh, v - hh, v + hh) for p in self.plus)
        if a > 0.0 and self.minus:
            a -= sum(clip_area(p, u - hh, u + hh, v - hh, v + hh) for p in self.minus)
        return min(1.0, max(0.0, a / (self.h * self.h)))

    def normal(self, u, v):
        best, nu, nv = 1e30, 1.0, 0.0
        for (au, av, du, dv, l2, eu, ev) in self.edges:
            t = ((u - au) * du + (v - av) * dv) / l2
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            d2 = (u - au - t * du) ** 2 + (v - av - t * dv) ** 2
            if d2 < best:
                best, nu, nv = d2, eu, ev
        return nu, nv

    def tensor(self, u, v):
        """(f, eps_par, eps_nor, n_u, n_v) at the cross-section point (u, v); None where there is only air."""
        b = self.box
        if u < b[0] or u > b[1] or v < b[2] or v > b[3]:
            return None
        f = self.fill(u, v)
        if f <= 1e-9:
            return None
        if f >= 1.0 - 1e-9:
            return (1.0, self.eps, self.eps, 1.0, 0.0)
        nu, nv = self.normal(u, v)
        return (f, 1.0 + f * (self.eps - 1.0), 1.0 / (1.0 - f + f / self.eps), nu, nv)

    def medium3(self, f, e_par, e_nor, nx, ny, nz):
        if f >= 1.0 - 1e-9:
            return self.full
        self.n_part += 1
        d = e_nor - e_par
        cond = 2 * math.pi * self.fcen * (f * self.eps * self.tand / e_par)
        return mp.Medium(epsilon_diag=mp.Vector3(e_par + d * nx * nx, e_par + d * ny * ny, e_par + d * nz * nz),
                         epsilon_offdiag=mp.Vector3(d * nx * ny, d * nx * nz, d * ny * nz), D_conductivity=cond)

    # --- as Meep material functions
    def revolved(self, z_shift=0.0, inner_air=None):
        """Body of revolution about z: (u, v) = (r, z + z_shift).  inner_air(r, z): quick test for the empty inside."""
        hh = 0.5 * self.h

        def fun(p):
            r = math.hypot(p.x, p.y)
            z = p.z + z_shift
            if inner_air is not None and inner_air(r + hh, z + hh):
                return self.air
            t = self.tensor(r, z)
            if t is None:
                return self.air
            f, e_par, e_nor, nu, nv = t
            if r < 1e-9:
                return self.medium3(f, e_par, e_nor, 0.0, 0.0, 1.0 if abs(nv) > 0.5 else 0.0) if abs(nv) > 0.5 else self.medium3(f, e_par, e_par, 0.0, 0.0, 1.0)
            return self.medium3(f, e_par, e_nor, nu * p.x / r, nu * p.y / r, nv)
        return fun

    def planar(self):
        """2-D test in the x-y plane: (u, v) = (x, y)."""
        def fun(p):
            t = self.tensor(p.x, p.y)
            if t is None:
                return self.air
            f, e_par, e_nor, nu, nv = t
            return self.medium3(f, e_par, e_nor, nu, nv, 0.0)
        return fun
