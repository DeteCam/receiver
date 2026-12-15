"""Reference geometry of the DeteCam receiver head (design values, not measured).  mm, origin = ring centre, +x = room side, z up.
Head = XT40W40 (2026-12-01, simulation/localization_3d/head_antenna_nec2.py layout "xrk2j"): 16 film antennas on a 120 mm circle, element k
at z = +40 (even k) / -40 (odd k), its long axis leaning +45 (even) / -45 (odd) deg in its tangential plane; the
reference film upright at the centre; cables in the two tier planes to the spine y = -11.25 and down at G.
hardware/cad/check_part_geometry.py compares the printed parts with these values."""
import numpy as np

Z_TOP = -88.9                 # box top below the ring plane
LAYOUT = "k2i"                # k2i: bundle inside the back rim of the ring; k2n: bundle just outside the ring
DX = 0.0 if LAYOUT == "k2i" else -11.25     # the box (and everything in it, and the base) sits this far behind the ring axis
BOX = (-67.5 + DX, 67.5 + DX, -78.75, 78.75, 56.25)       # x0, x1, y0, y1, height
Z_BOT = Z_TOP - BOX[4]
PIVOT = (DX, 0.0, Z_TOP - BOX[4] / 2.0)          # nod axis (along y) through the middle of the box
G = (-45.0, -11.25) if LAYOUT == "k2i" else (-67.5, -11.25)     # where the cable bundle goes down
PLATE_R = 70.0 if LAYOUT == "k2i" else 66.0
YS = -11.25                   # spine of the wiring in each tier plane
ELEM_R = 60.0                 # film centres (element feed points) on a 120 mm circle
TIER_DZ = 40.0                # element k at z = +40 (even k) / -40 (odd k)
SLANT = 45.0                  # lean of the long axis in the tangential plane, + for even k, - for odd k
NOD = (-40.0, 0.0, 40.0)      # nod poses (deg), + = top toward the room


def tier_z(k):
    return TIER_DZ if k % 2 == 0 else -TIER_DZ


def slant(k):
    return SLANT if k % 2 == 0 else -SLANT


def place(k, pts):
    """Local points of element k (built along +x, long axis = local z) -> world: lean about the radial axis,
    lift to the tier, turn to the element angle.  Same transform as hardware/cad/printed_parts.py place_ring()."""
    a = np.radians(-slant(k))
    p = np.asarray(pts, dtype=float)
    y = p[:, 1] * np.cos(a) - p[:, 2] * np.sin(a)
    z = p[:, 1] * np.sin(a) + p[:, 2] * np.cos(a) + tier_z(k)
    phi = 2.0 * np.pi * k / 16
    return np.stack([p[:, 0] * np.cos(phi) - y * np.sin(phi), p[:, 0] * np.sin(phi) + y * np.cos(phi), z], axis=1)


def elem_axis(k):
    """Unit long axis of element k (ring_antenna_nec2: cos(sl) z + sin(sl) t)."""
    c = place(k, [[0.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    return c[1] - c[0]


def ring_xy(k, r=60.0):
    a = 2.0 * np.pi * k / 16
    return r * np.cos(a), r * np.sin(a)


def film_corners(k, t=0.0):
    """Corners of film k (9 x 35 mm, centre r 60 on the fin face at offset t)."""
    if k == 16:
        return np.array([(t, -4.5, -17.5), (t, 4.5, -17.5), (t, 4.5, 17.5), (t, -4.5, 17.5)])
    return place(k, [(55.5, t, -17.5), (64.5, t, -17.5), (64.5, t, 17.5), (55.5, t, 17.5)])


def _spine_nodes():
    """Slanted ribs (45 deg towards the back), same rule as simulation/localization_3d/head_antenna_nec2.py kind "back2" (no centre fin in the
    tier planes, so no clearance step)."""
    return {k: float(np.clip(5.625 * round((ring_xy(k, 54.0)[0] - abs(ring_xy(k, 54.0)[1] - YS)) / 5.625), -45.0, 45.0))
            for k in range(16)}


SPINE_NODE = _spine_nodes()


def rib(k):
    """Cable of ring element k in its tier plane: film -> spine."""
    x, y = ring_xy(k, 54.0)
    z = tier_z(k)
    return np.array([[x, y, z], [SPINE_NODE[k], YS, z]])


def spine(tier):
    z = tier * TIER_DZ
    ks = [k for k in range(16) if (k % 2 == 0) == (tier > 0)]
    return np.array([[max(SPINE_NODE[k] for k in ks), YS, z], [G[0], YS, z]])


def ref_cable():
    return np.array([[1.3, -5.0, 0.0], [0.0, YS, 0.0], [G[0], YS, 0.0]])


def trunk():
    """Bundle at the back rim: upper tier -> centre plane -> lower tier -> box top."""
    return np.array([[G[0], YS, TIER_DZ], [G[0], YS, 0.0], [G[0], YS, -TIER_DZ], [G[0], YS, Z_TOP - 6.0]])
