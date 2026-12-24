"""How warm the air in the electronics box gets, with the vents of dimensions.py (VENT_*).  [calculation, not measured]
One lump of air at one temperature. The heat of the boards leaves in two ways:
- through the walls, the floor and the lid (the head cover stands on the lid, so the lid counts half);
- with the air that rises through the vents: the warm air in the box is lighter than the room air, so cool air comes in
  low and warm air goes out high. The height between the two where no air moves is found from "as much in as out".
  Each slot loses pressure to friction in the slot (laminar) and to its two ends (LOSS).
Not in it: hot spots (the air next to the CM4 is warmer than the mean), a wall close behind the receiver, wind.
Run:  python3 hardware/cad/estimate_box_temperature.py [--room 25] [--power 6 8 10]"""
import argparse
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dimensions as D  # noqa: E402

G0, RHO, CP, MU = 9.80665, 1.184, 1007.0, 1.9e-5    # gravity; air at 25 deg C: density, heat capacity, viscosity (SI)
ROOM = 25.0                         # deg C
H_IN, H_OUT = 8.5, 10.0             # W/m2K, still air plus radiation on the two faces of a wall
K_PLA = 0.16                        # W/mK, printed PLA
LID_SHARE = 0.5                     # the head cover stands over the lid
LOSS = 2.0                          # pressure loss at the two ends of a slot, in units of rho v2 / 2 (1.5 .. 2.8 changes
                                    # the result by less than 1 deg C)
POWERS = (6.0, 8.0, 10.0)           # W: CM4 with its board and the AX210, SP16T, Pico, losses of the buck (estimate)


def wall_conductance():
    """Heat that goes through the shell of the box, W per deg C of difference between the air inside and the room."""
    def u(t):
        return 1.0 / (1.0 / H_IN + t / 1000.0 / K_PLA + 1.0 / H_OUT)
    lx, ly = 2.0 * D.BX, 2.0 * D.BY
    side = 2.0 * (lx + ly) * (D.Z_RIM - D.Z_BOT) * 1e-6
    flat = lx * ly * 1e-6
    return side * u(D.WALL_T) + flat * u(D.WALL_T) + LID_SHARE * flat * u(D.LID_T)


def vent_rows():
    """The vents as rows (z0, z1, open length along the wall, slot width, wall thickness), mm. The round ends of the
    upright slots are taken off as height of the same area. The slots of the window cover (WIN_VENT) are left out: the
    USB plugs stand behind some of them."""
    cut = (1.0 - math.pi / 4.0) * D.VENT_W / 2.0
    low = len(D.VENT_LOW_Y) + len(D.VENT_LEFT_X)
    high = len(D.VENT_HIGH_Y) + 2 * len(D.VENT_SIDE_X)
    rows = [(z0 + cut, z1 - cut, n * D.VENT_W, D.VENT_W, D.WALL_T)
            for n, (z0, z1) in ((low, D.VENT_LO), (high, D.VENT_HI))]
    (x0, x1), ys, w = D.VENT_FLOOR                      # the floor rows have no height, their third value is the area
    (y0, y1), xs, wm = D.VENT_FLOOR_MID
    return rows + [(D.Z_BOT, D.Z_BOT, len(ys) * (x1 - x0) * w, w, D.WALL_T - D.AX_POCKET[4]),
                   (D.Z_BOT, D.Z_BOT, len(xs) * (y1 - y0) * wm, wm, D.WALL_T)]


def open_area(row):
    """Free area of a row of vent_rows(), mm2."""
    z0, z1, length, _, _ = row
    return length * (z1 - z0) if z1 > z0 else length


def air_flow(rise, rows, room=ROOM):
    """Air that goes through the box when it is rise deg C warmer than the room, kg/s."""
    warm = RHO * (room + 273.15) / (room + 273.15 + rise)
    z, a, w, t = [], [], [], []
    for row in rows:
        z0, z1, _, width, thick = row
        n = max(1, int(round(z1 - z0)))
        z += [(z0 + (k + 0.5) * (z1 - z0) / n) / 1000.0 for k in range(n)]
        a += [open_area(row) * 1e-6 / n] * n
        w += [width / 1000.0] * n
        t += [thick / 1000.0] * n
    z, a, w, t = (np.array(v) for v in (z, a, w, t))

    def mass(z_still):
        """Mass flow of every piece of slot (kg/s), out of the box counted positive."""
        dp = (RHO - warm) * G0 * (z - z_still)
        rho = np.where(dp > 0.0, warm, RHO)
        lin, quad = 12.0 * MU * (t + 0.85 * w) / w ** 2, LOSS * rho / 2.0
        v = (np.sqrt(lin ** 2 + 4.0 * quad * np.abs(dp)) - lin) / (2.0 * quad)
        return np.sign(dp) * v * rho * a
    lo, hi = z.min(), z.max()
    for _ in range(60):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if mass(mid).sum() > 0.0 else (lo, mid)
    m = mass((lo + hi) / 2.0)
    return m[m > 0.0].sum()


def box_air(power, room=ROOM, rows=None):
    """Temperature of the air in the box (deg C) and the air that goes through it (L/s) with power W of heat inside."""
    rows = rows or vent_rows()
    walls, lo, hi = wall_conductance(), 0.0, 200.0
    for _ in range(60):
        rise = (lo + hi) / 2.0
        lo, hi = (lo, rise) if (walls + air_flow(rise, rows, room) * CP) * rise > power else (rise, hi)
    return room + rise, air_flow(rise, rows, room) / RHO * 1000.0


def main():
    ap = argparse.ArgumentParser(description="Air temperature in the electronics box (calculation, nothing measured)")
    ap.add_argument("--room", type=float, default=ROOM, help="room temperature, deg C")
    ap.add_argument("--power", type=float, nargs="+", default=POWERS, help="heat in the box, W")
    a = ap.parse_args()
    rows = vent_rows()
    print("open area: low row %.0f, high row %.0f, floor %.0f + %.0f mm2; walls, floor and lid %.2f W/K"
          % (*(open_area(r) for r in rows), wall_conductance()))
    for p in a.power:
        t, flow = box_air(p, a.room)
        shut, _ = box_air(p, a.room, [(z0, z1, 1e-3 * n, w, th) for z0, z1, n, w, th in rows])
        print("%4.1f W: box air %.1f deg C, %.2f L/s of air (%.1f deg C with the vents taped shut)"
              % (p, t, flow, shut))


if __name__ == "__main__":
    main()
