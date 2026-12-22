"""Step 1 of the cover calculation: far field of a current source at an antenna position of the head in use (XT40W40:
two-tier zig-zag ring, localization_3d/head_config.py) with and without a thin PLA cover (Meep FDTD).   [simulation]
Next: make_cover_tables.py reads <COVER_OUT>/<case>_<elem>_<src>.npz.
Units: mm.  World frame = hardware/cad/receiver_geometry.py (origin = ring centre, z up).  Time convention of the output: engineering
(exp(+j w t), as the NEC2 tables), i.e. the complex conjugate of Meep's fields.
Usage: python cover_far_field_fdtd.py <case> <elem: up|lo|ref> <src: line|point|edge> <out.npz> [res_px_per_mm=0.5]
Cases: see CASES; a name with "e" at its end puts the wall on the grid as an effective medium (every number in the results).
Results: simulation/결과_머리_덮개.md"""
import os
import sys
import time
import math
import numpy as np
import meep as mp
from thin_wall_medium import Wall

F_MHZ = float(os.environ.get("F_MHZ", "2437"))      # 5500 for the added 5 GHz estimate
LAM = 299.792458 / (F_MHZ * 1e-3)
FCEN = 1.0 / LAM
ZP = -117.025
NOD = math.radians(40.0)
REACH = 165.0
Z_FOOT, Z_TOP_BOX = -90.5, -88.9
# name: (r_in, wall, eps, tand, roof_in, frame, cover)
CASES = {
    "FREE": (None, None, 1.0, 0.0, None, False, False),
    "T12": (71.5, 1.2, 2.75, 0.011, 56.0, False, True),
    "T08": (71.5, 0.8, 2.75, 0.011, 56.0, False, True),
    "T16": (71.5, 1.6, 2.75, 0.011, 56.0, False, True),
    "T20": (71.5, 2.0, 2.75, 0.011, 56.0, False, True),
    "T12h": (71.5, 1.2, 3.2, 0.02, 56.0, False, True),
    "T16h": (71.5, 1.6, 3.2, 0.02, 56.0, False, True),
    "W12": (81.0, 1.2, 2.75, 0.011, 67.4, False, True),
    "FR": (None, None, 2.75, 0.011, None, True, False),
    "FR+T12": (71.5, 1.2, 2.75, 0.011, 56.0, True, True),
    "T12s": (71.5, 1.2, 2.75, 0.011, 56.0, False, True),      # early idea with a centre stem under the roof (dropped)
    "T16hs": (71.5, 1.6, 3.2, 0.02, 56.0, False, True),
}
STEM = ("T12s", "T16hs")                    # every other cover case has no stem
# final design (hardware/cad): inside radius 72.5, roof underside z 60, the top bevel on
# the 10.2 mm wall line with its own thickness, the foot on the lid top (z -88.9) with the flange
FINAL = {"F12": dict(bevel_t=0.8, roof=1.2), "F16h": dict(bevel_t=1.07, roof=1.6), "F08": dict(bevel_t=0.8, roof=0.8),
         "F16": dict(bevel_t=1.07, roof=1.6), "F20": dict(bevel_t=1.33, roof=2.0), "F12h": dict(bevel_t=0.8, roof=1.2),
         # the big cover that keeps 15 mm from the films (breaks the wall-bracket rule; comparison only): the same shape,
         # 8.5 mm wider and 7.4 mm higher (reach = 164.8 + 8.5 cos 40 + 7.4 sin 40)
         "W12": dict(bevel_t=0.8, roof=1.2, reach=176.07, fl_r=85.0)}
CASES.update({"F12": (72.5, 1.2, 2.75, 0.011, 60.0, False, True), "F16h": (72.5, 1.6, 3.2, 0.02, 60.0, False, True),
              "F08": (72.5, 0.8, 2.75, 0.011, 60.0, False, True), "F16": (72.5, 1.6, 2.75, 0.011, 60.0, False, True),
              "F20": (72.5, 2.0, 2.75, 0.011, 60.0, False, True), "F12h": (72.5, 1.2, 3.2, 0.02, 60.0, False, True)})
# "A12" is the design cover made of air (eps 1).  "FR+A12e" = the frame inside the same
# material-function object as in "FR+F12e", so that both runs put the frame on the grid in the same way: Meep does not
# subpixel-average an object's faces where the object behind it is a material function, so the frame of "FR+F12e" is
# stair-cased while the frame of "FR" (no cover object) is averaged.  The cover's part with the frame present is
# therefore "FR+F12e" against "FR+A12e", not against "FR".
FINAL["A12"] = dict(bevel_t=0.8, roof=1.2)
CASES["A12"] = (72.5, 1.2, 1.0, 0.0, 60.0, False, True)
# The cover with the skirt, as in the CAD.  Above the belt line (z -56.9)
# it is the drum of F12; below it a 1.2 mm shell flares at 45 deg to a rounded-rectangle foot (half sizes 74.5 x 79.25,
# farthest corner 102 mm) and there is no flange.  The foot is not a body of revolution, so two bodies of revolution
# stand in for it: "S12" flares to the circle of the same area as the foot (outer radius 86.3) and then drops
# straight to the lid; "S12n" drops straight at the distance of the nearest faces (74.5).
FINAL["S12"] = dict(bevel_t=0.8, roof=1.2, skirt=(-56.9, 86.3))
FINAL["S12n"] = dict(bevel_t=0.8, roof=1.2, skirt=(-56.9, 74.5))
CASES["S12"] = CASES["S12n"] = (72.5, 1.2, 2.75, 0.011, 60.0, False, True)
# A case name with "e" at its end (F12e, F16he, ...) is the same cover with its wall put
# on the grid as an effective medium (thin_wall_medium.py).  The first construction (a PLA body with an air body inside) made
# the wall up to (wall + cell) / 2 thick wherever one grid cell held both of its faces (check_slab_oblique_incidence.py).
# "FR+F12e": the printed frame (plates, fins: Meep objects thicker than... see frame_objects) with the cover F12e.
ELEMS = {"up": ((60.0, 0.0, 40.0), (0.0, math.sin(math.radians(45)), math.cos(math.radians(45)))),
         "lo": ((60.0, 0.0, -40.0), (0.0, -math.sin(math.radians(45)), math.cos(math.radians(45)))),
         "ref": ((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))}
HX, Z_LO, Z_HI = 92.0, -98.0, 76.0          # near-to-far box (world)
PAD, PML = 8.0, 40.0
Z0 = 0.5 * (Z_LO + Z_HI)                    # world z of the cell centre


def V(x, y, z):
    return mp.Vector3(x, y, z - Z0)


def bevel_z(r, lim=REACH):
    return (lim - r * math.cos(NOD)) / math.sin(NOD) + ZP


def bevel_r(z, lim=REACH):
    return (lim - (z - ZP) * math.sin(NOD)) / math.cos(NOD)


def cover_objects(r_in, wall, med, roof_in, tight=True, stem=True):
    r_out, z_roof = r_in + wall, roof_in + wall
    air = mp.Medium(epsilon=1.0)
    if tight:
        zc1, rt = bevel_z(r_out), bevel_r(z_roof)
        zi1, ri2 = bevel_z(r_in, REACH - wall), bevel_r(roof_in, REACH - wall)
    else:                                   # wide comparison cover: a 4 mm x 45 deg bevel
        zc1, rt = z_roof - 4.0, r_out - 4.0
        zi1, ri2 = zc1 - 0.41 * wall, rt - 0.41 * wall
    o = [mp.Cylinder(radius=r_out, height=zc1 - Z_FOOT, center=V(0, 0, 0.5 * (zc1 + Z_FOOT)), material=med),
         mp.Cone(radius=r_out, radius2=rt, height=z_roof - zc1, center=V(0, 0, 0.5 * (zc1 + z_roof)), material=med),
         mp.Cylinder(radius=r_in, height=zi1 - Z_FOOT + 10.0, center=V(0, 0, 0.5 * (zi1 + Z_FOOT - 10.0)), material=air),
         mp.Cone(radius=r_in, radius2=ri2, height=roof_in - zi1, center=V(0, 0, 0.5 * (zi1 + roof_in)), material=air),
         mp.Cylinder(radius=5.5, height=roof_in - 39.4, center=V(0, 0, 0.5 * (roof_in + 39.4)), material=med)]
    return o if stem else o[:-1]


def final_objects(r_in, wall, med, roof_in, bevel_t, roof, reach=164.8, z_foot=-88.9, fl_r=76.5, fl_h=3.0):
    """The cover as built in hardware/cad/head_cover.py (plain skin; the ribs keep the mean wall thickness)."""
    r_out, z_roof = r_in + wall, roof_in + roof
    air = mp.Medium(epsilon=1.0)
    zc1, rt = bevel_z(r_out, reach), bevel_r(z_roof, reach)
    zi1, ri2 = bevel_z(r_in, reach - bevel_t), bevel_r(roof_in, reach - bevel_t)
    return [mp.Cylinder(radius=r_out, height=zc1 - z_foot, center=V(0, 0, 0.5 * (zc1 + z_foot)), material=med),
            mp.Cone(radius=r_out, radius2=rt, height=z_roof - zc1, center=V(0, 0, 0.5 * (zc1 + z_roof)), material=med),
            mp.Cylinder(radius=fl_r, height=fl_h, center=V(0, 0, z_foot + 0.5 * fl_h), material=med),
            mp.Cone(radius=fl_r, radius2=r_in, height=fl_r - r_in, center=V(0, 0, z_foot + fl_h + 0.5 * (fl_r - r_in)), material=med),
            mp.Cylinder(radius=r_in, height=zi1 - z_foot + 10.0, center=V(0, 0, 0.5 * (zi1 + z_foot - 10.0)), material=air),
            mp.Cone(radius=r_in, radius2=ri2, height=roof_in - zi1, center=V(0, 0, 0.5 * (zi1 + roof_in)), material=air)]


def final_polygon(r_in, wall, roof_in, bevel_t, roof, reach=164.8, z_foot=-88.9, fl_r=76.5, fl_h=3.0, h=2.0, skirt=None):
    """Cross-section (r, z) of the cover of final_objects, one outline: foot, flange, wall, bevel, roof, and back inside.
    Edge 6 is the axis (not a face; r = -h so that the cell on the axis is filled like its neighbours).
    skirt = (z of the belt line, outer radius of the foot): no flange; below the belt line the shell flares at 45 deg
    (wall thickness kept across the shell) to that radius and then drops straight to the foot."""
    r_out, z_roof = r_in + wall, roof_in + roof
    zc1, rt = bevel_z(r_out, reach), bevel_r(z_roof, reach)
    zi1, ri2 = bevel_z(r_in, reach - bevel_t), bevel_r(roof_in, reach - bevel_t)
    if skirt is not None:
        zs, rs = skirt
        rc = r_out - wall * math.sqrt(2.0)          # the inner cone surface is r = rc + (zs - z)
        rsi = rs - wall
        return [(rsi, z_foot), (rs, z_foot), (rs, zs - (rs - r_out)), (r_out, zs), (r_out, zc1), (rt, z_roof),
                (-h, z_roof), (-h, roof_in), (ri2, roof_in), (r_in, zi1), (r_in, zs - (r_in - rc)), (rsi, zs - (rsi - rc))]
    zf = z_foot + fl_h
    return [(r_in, z_foot), (fl_r, z_foot), (fl_r, zf), (r_out, zf + (fl_r - r_out)), (r_out, zc1), (rt, z_roof),
            (-h, z_roof), (-h, roof_in), (ri2, roof_in), (r_in, zi1)]


def final_effective(r_in, wall, eps, tand, roof_in, bevel_t, roof, res, reach=164.8, z_foot=-88.9, fl_r=76.5, skirt=None):
    """The same cover as one Meep object whose material is the effective-medium function of thin_wall_medium.py."""
    h = 1.0 / res
    w = Wall([final_polygon(r_in, wall, roof_in, bevel_t, roof, reach, z_foot, fl_r, h=h, skirt=skirt)], [], eps, tand, FCEN, h, skip={(0, 6)})
    if skirt is not None:
        fl_r = skirt[1]
    lim_in = reach - bevel_t

    def inside(r, z):                 # the far corner (r, z) of a cell is still in the empty inside of the cover
        return r < r_in and z < roof_in and r * math.cos(NOD) + (z - ZP) * math.sin(NOD) < lim_in
    z_roof = roof_in + roof
    body = mp.Cylinder(radius=fl_r + 2 * h, height=(z_roof + h) - (z_foot - h), center=V(0, 0, 0.5 * (z_roof + z_foot)),
                       material=w.revolved(z_shift=Z0, inner_air=inside))
    return body, w


def frame_objects(med, rot_deg=0.0):
    """Ring plates (r 70, 3 mm) and the 16 fins (15 x 1.8 x 50 mm blades) of the printed head.
    Fin k sits at 22.5 k + rot_deg: even k on the upper tier, odd k on the lower tier.  The sources of ELEMS are both at
    azimuth 0, so the run of the lower element turns the frame by -22.5 deg (rot_deg): its film then lies on a lower
    fin, and turning that solution to the odd positions (make_cover_tables.elem_fields) maps the frame onto itself."""
    o = [mp.Cylinder(radius=70.0, height=3.0, center=V(0, 0, 37.5), material=med),
         mp.Cylinder(radius=70.0, height=3.0, center=V(0, 0, -42.5), material=med)]
    for k in range(16):
        tier = 40.0 if k % 2 == 0 else -40.0
        a = -math.radians(45.0 if k % 2 == 0 else -45.0)
        ph = math.radians(22.5 * k + rot_deg)
        c = np.array([59.5, 5.0 * math.sin(a), -5.0 * math.cos(a)])
        e2 = np.array([0.0, math.cos(a), math.sin(a)])
        e3 = np.array([0.0, -math.sin(a), math.cos(a)])
        Rz = np.array([[math.cos(ph), -math.sin(ph), 0], [math.sin(ph), math.cos(ph), 0], [0, 0, 1]])
        c, e1, e2, e3 = Rz @ c, Rz @ np.array([1.0, 0, 0]), Rz @ e2, Rz @ e3
        o.append(mp.Block(size=mp.Vector3(15.0, 1.8, 50.0), center=V(c[0], c[1], c[2] + tier), e1=mp.Vector3(*e1),
                          e2=mp.Vector3(*e2), e3=mp.Vector3(*e3), material=med))
    return o


def sources(elem, kind):
    if elem not in ELEMS or kind not in ("line", "point", "edge"):
        raise SystemExit(f"unknown element {elem!r} or source {kind!r} | elements: {', '.join(ELEMS)} | sources: line, point, edge")
    p0, u = ELEMS[elem]
    p0, u = np.array(p0), np.array(u)
    if kind == "edge" and elem != "ref":
        p0 = p0 + np.array([4.5, 0.0, 0.0])       # outer long edge of the film (r 64.5)
    if kind == "point":
        pts, w = [p0], [1.0]
    else:
        s = np.linspace(-17.5, 17.5, 11)[1:-1]
        pts, w = [p0 + si * u for si in s], [math.cos(math.pi * si / 35.0) for si in s]
    src = []
    t = mp.GaussianSource(FCEN, fwidth=0.6 * FCEN)
    for p, wi in zip(pts, w):
        for comp, ui in ((mp.Ex, u[0]), (mp.Ey, u[1]), (mp.Ez, u[2])):
            if abs(ui) > 1e-9:
                src.append(mp.Source(t, component=comp, center=V(*p), amplitude=wi * ui))
    return src


def run(case, elem, kind, out, res=0.5, dth=5.0, dph=2.5):
    eff = case.endswith("e") and case[:-1].split("+")[-1] in FINAL          # F12e, F16he, FR+F12e
    base = case[:-1].split("+")[-1] if eff else case
    if base not in CASES or (eff and case[:-1] not in FINAL and not case.startswith("FR+")):
        raise SystemExit(f"unknown case {case} | possible: {', '.join(CASES)}, and with the effective wall: "
                         f"{', '.join(c + 'e' for c in FINAL)}, FR+<one of these>")
    r_in, wall, eps, tand, roof_in, frame, cov = CASES[base]
    frame = frame or case.startswith("FR+")
    med = mp.Medium(epsilon=eps, D_conductivity=2 * math.pi * FCEN * tand / 1.0) if eps > 1 else None
    geo, eff_wall = [], None
    if eff:                            # first in the list: the frame objects, where there are any, lie in front of it
        body, eff_wall = final_effective(r_in, wall, eps, tand, roof_in, res=res, **FINAL[base])
        geo.append(body)
    if frame:
        geo += frame_objects(mp.Medium(epsilon=2.75, D_conductivity=2 * math.pi * FCEN * 0.011) if eff else med,
                             rot_deg=-22.5 if elem == "lo" else 0.0)
    if cov and not eff and case in FINAL:
        geo += final_objects(r_in, wall, med, roof_in, **FINAL[case])
    elif cov and not eff:
        geo += cover_objects(r_in, wall, med, roof_in, tight=(case != "W12"), stem=(case in STEM))
    sx = 2 * (HX + PAD + PML)
    sz = (Z_HI - Z_LO) + 2 * (PAD + PML)
    sim = mp.Simulation(cell_size=mp.Vector3(sx, sx, sz), resolution=res, geometry=geo, sources=sources(elem, kind),
                        boundary_layers=[mp.PML(PML)], eps_averaging=True, Courant=0.5,
                        extra_materials=[med] if eff and med is not None else [])         # a material function with loss must be announced
    hz = 0.5 * (Z_HI - Z_LO)
    n2f = sim.add_near2far(FCEN, 0, 1,
                           mp.Near2FarRegion(center=mp.Vector3(HX, 0, 0), size=mp.Vector3(0, 2 * HX, 2 * hz), weight=+1),
                           mp.Near2FarRegion(center=mp.Vector3(-HX, 0, 0), size=mp.Vector3(0, 2 * HX, 2 * hz), weight=-1),
                           mp.Near2FarRegion(center=mp.Vector3(0, HX, 0), size=mp.Vector3(2 * HX, 0, 2 * hz), weight=+1),
                           mp.Near2FarRegion(center=mp.Vector3(0, -HX, 0), size=mp.Vector3(2 * HX, 0, 2 * hz), weight=-1),
                           mp.Near2FarRegion(center=mp.Vector3(0, 0, hz), size=mp.Vector3(2 * HX, 2 * HX, 0), weight=+1),
                           mp.Near2FarRegion(center=mp.Vector3(0, 0, -hz), size=mp.Vector3(2 * HX, 2 * HX, 0), weight=-1))
    t0 = time.time()
    sim.run(until_after_sources=500)
    t_run = time.time() - t0
    th = np.radians(np.arange(0.0, 180.0 + 1e-6, dth))
    ph = np.radians(np.arange(0.0, 360.0 - 1e-6, dph))
    R = 1.0e5
    k = 2 * math.pi * FCEN
    eth = np.zeros((len(ph), len(th)), dtype=np.complex128)
    eph = np.zeros_like(eth)
    for i, p in enumerate(ph):
        for j, t in enumerate(th):
            u = np.array([math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t)])
            pt = mp.Vector3(R * u[0], R * u[1], R * u[2] - Z0)          # world origin is at sim z = -Z0
            ff = np.array(sim.get_farfield(n2f, pt))[:3] * R * np.exp(-1j * k * R)
            tb = np.array([math.cos(t) * math.cos(p), math.cos(t) * math.sin(p), -math.sin(t)])
            pb = np.array([-math.sin(p), math.cos(p), 0.0])
            eth[i, j], eph[i, j] = np.conj(ff @ tb), np.conj(ff @ pb)
    np.savez(out, eth=eth, eph=eph, th=th, ph=ph, case=case, elem=elem, kind=kind, res=res, f_mhz=F_MHZ, t_run=t_run,
             t_ff=time.time() - t0 - t_run)
    print(f"DONE {case} {elem} {kind} res {res} run {t_run:.0f}s far {time.time() - t0 - t_run:.0f}s"
          + (f" (effective wall: {eff_wall.n_part} partly filled evaluations)" if eff_wall else ""), flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 5 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    mp.verbosity(0)
    run(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]) if len(sys.argv) > 5 else 0.5)
