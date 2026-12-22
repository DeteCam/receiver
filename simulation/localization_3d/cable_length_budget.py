"""Cable length budget of the head XT40W40 (wiring of localization_3d/head_antenna_nec2.py layout "xrk2j").  [geometry, not measured]
Output: length of every element cable and the margin to 300 and 250 mm cables, on the screen.
Element cable = run inside its tier plane (film -> slanted rib -> spine -> bundle) + bundle down to the box top + run
inside the box to the U.FL plug point of its SP16T port (straight distance + 30 mm for the drop to the board, the plug
and slack).  Elements alternately 40 mm above (even k) / below (odd k) the centre plane; the bundle runs from the upper
tier past the centre plane and the lower tier to the box top.
SP16T as placed in the CAD (hardware/cad): PCB 60 x 100 mm, back edge 43.5 mm behind the axis,
port positions from the seller photos (8 at y -36.75..36.75 on the back edge, 4 per short edge 14.8..46.0 mm from the back
edge), U.FL plug points 19.2 mm out from the board edge (jack 9.5 + adapter 7.2 + U.FL 2.5, read on the photos).
Run: python3 localization_3d/cable_length_budget.py [layout, default xt2] [box top in mm below the centre plane, default 88.9]
Saved output: simulation/results/cable_length_budget_XT40W40.txt"""
import sys
import numpy as np

YS = -11.25
PLUG = 19.2               # board edge -> U.FL plug point (jack, adapter, plug)
PORT_B = (5.25, 15.75, 26.25, 36.75)      # 8-port edge, +-y
PORT_S = (14.8, 25.2, 35.6, 46.0)         # short edges, from the back edge
HALF_Y = 50.0             # half length of the board
# layout: (bundle x, plug line of the 8-port edge behind the bundle [mm])
LAYOUTS = {"xt2": (-45.0, 43.5 + PLUG - 45.0)}
TIER = 40.0               # tier height (even k up, odd k down)


def elem_xy(k):
    a = 2.0 * np.pi * k / 16
    return 54.0 * np.cos(a), 54.0 * np.sin(a)


def nodes():
    """Spine node of every rib (same rule as head_antenna_nec2.py kind "back2": 45 deg, 5.625 mm steps)."""
    return {k: float(np.clip(5.625 * round((elem_xy(k)[0] - abs(elem_xy(k)[1] - YS)) / 5.625), -45.0, 45.0)) for k in range(16)}


def in_plane(k, node, gx):
    x, y = elem_xy(k)
    return 6.0 + float(np.hypot(x - node[k], y - YS)) + abs(node[k] - gx)     # 6 mm from the film to the rib


def ports(gx, back, slack=30.0):
    """Run from the bundle entry (gx, YS) to the U.FL plug point of every SP16T port (plug points PLUG out from the edge)."""
    xp = gx - back                     # plug line of the 8-port edge
    xb = xp + PLUG
    pts = [(xp, y) for y in sorted([-v for v in PORT_B] + list(PORT_B))]
    for x in PORT_S:
        pts += [(xb + x, -HALF_Y - PLUG), (xb + x, HALF_Y + PLUG)]
    return [float(np.hypot(px - gx, py - YS)) + slack for px, py in pts]


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "xt2"
    if name not in LAYOUTS:
        raise SystemExit(f"unknown layout {name} | possible: {', '.join(LAYOUTS)}")
    z_top = float(sys.argv[2]) if len(sys.argv) > 2 else 88.9
    gx, back = LAYOUTS[name]
    node = nodes()
    dz = TIER
    elem = np.array([in_plane(k, node, gx) + z_top + (dz if k % 2 == 0 else -dz) for k in range(16)])
    port = np.array(ports(gx, back))
    eo = np.argsort(-elem)             # longest cables to the nearest ports minimises the longest total
    po = np.argsort(port)
    tot = elem[eo] + port[po]
    print(f"# layout {name}: bundle {abs(gx):.2f} mm behind the axis, box top {z_top:.1f} mm below the ring plane; mm")
    print("# element  spine node  in-plane+down  port  in-box  total")
    for e, p, t in zip(eo, po, tot):
        print(f"  {e:2d}      {node[e]:7.2f}      {elem[e]:6.1f}      {p:2d}   {port[p]:6.1f}  {t:6.1f}")
    print(f"longest {tot.max():.1f} mm, shortest {tot.min():.1f} mm; margin to 300 mm: {300 - tot.max():+.1f} mm,"
          f" to 250 mm: {250 - tot.max():+.1f} mm")
    ref = 6.0 + abs(YS) + abs(0.0 - gx) + z_top + 60.0
    print(f"reference antenna cable about {ref:.0f} mm (centre -> spine -> bundle -> box, + 60 mm to the divider)")


if __name__ == "__main__":
    if "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
