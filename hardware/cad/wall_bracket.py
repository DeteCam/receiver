"""Wall bracket W1: back plate, shelf under the base, two pegs into the holes of the tray."""
import math

import cadquery as cq

from dimensions import BASE_DEEPER, BASE_DROP, LEVER_NOTCH, PEG_H, PEG_PTS, PEG_R, PEG_RIB_T, PEG_TIP, PL_Y0, PL_Y1, PL_Z0, WALL_X
from solids import B, C, D, U, XY, XZ, hexnut


def _peg_outline(n=24):
    """Section of a wall-bracket peg about its axis: circle r PEG_R cut by the lines y = +-(x + PEG_TIP)."""
    xi = (-PEG_TIP + math.sqrt(2.0 * PEG_R ** 2 - PEG_TIP ** 2)) / 2.0           # where the lines leave the circle
    a0 = math.atan2(math.sqrt(PEG_R ** 2 - xi ** 2), xi)                        # ... and at which angle (about 93 deg)
    arc = [(PEG_R * math.cos(a0 - 2.0 * a0 * i / n), PEG_R * math.sin(a0 - 2.0 * a0 * i / n)) for i in range(n + 1)]
    return [(-PEG_TIP, 0.0)] + arc


def wall_bracket():
    """W1: wall bracket. Back on the wall (x = WALL_X), shelf under the base, pegs into the base, holes for two lever
    suction cups (the cups have an M6 female thread, so an M6 x 10 hex bolt goes in from the front with its head
    in the hex seat), two keyholes for screws / a hook, flat back (removable strips only if the wall needs them).
    The lever of a cup turns about a pin 21 mm beside the bolt, and locked its cam stands 5 .. 9 mm proud of the plane the
    plate rests on (seller photos). So the levers point away from each other: the lower one below the plate, the upper one
    through a notch in the top edge (LEVER_NOTCH).
    The base stands on the shelf with its own bottom (the rubber feet are outside the shelf). It is 160 mm deep and ends 11 mm in
    front of the shelf. The two pegs keep it from sliding; a front lip instead would make the part 259 mm tall on the bed."""
    yc = (PL_Y0 + PL_Y1) / 2.0
    y0, y1 = yc - 55.0, yc + 55.0
    z_shelf = PL_Z0                                         # base bottom on the shelf; feet hang beyond its ends
    dz = -BASE_DROP - BASE_DEEPER                           # every height below follows the lowered base
    plate = B(WALL_X, WALL_X + 6.0, y0, y1, -262.0 + dz, -112.0 + dz)
    try:
        plate = cq.Workplane(obj=plate).edges("|X").fillet(10.0).val()
    except Exception:
        pass
    shelf = U(B(WALL_X, 69.0, y0, y1, z_shelf - 6.0, z_shelf, rz=8.0), B(WALL_X, WALL_X + 14.0, y0, y1, z_shelf - 6.0, z_shelf))
    gus = [XZ([(WALL_X + 5.0, -262.0 + dz), (WALL_X + 5.0, z_shelf - 5.0), (10.0, z_shelf - 5.0)], y, y + 5.0)
           for y in (y0 + 6.0, y1 - 11.0)]
    # the pegs lie horizontal in the print (world -x is down), where a round underside droops. So they have a teardrop
    # section: the round r PEG_R on the upper side, and on the lower side two 45 deg faces that meet PEG_TIP from the
    # axis (inside the unchanged r 4.2 hole of the tray)
    pegs = [XY([(x + px, y + py) for (px, py) in _peg_outline()], z_shelf - 0.1, z_shelf + PEG_H) for (x, y) in PEG_PTS]
    ribs = [XZ([(x - PEG_TIP + 0.4, z_shelf - 0.1), (x - PEG_TIP - PEG_H - 0.1, z_shelf - 0.1), (x - PEG_TIP - PEG_H, z_shelf),
                (x - PEG_TIP, z_shelf + PEG_H), (x - PEG_TIP + 0.4, z_shelf + PEG_H)], y - PEG_RIB_T / 2, y + PEG_RIB_T / 2)
            for (x, y) in PEG_PTS]                          # 45 deg rib under the tip line (see PEG_RIB_T)
    s = U(plate, shelf, *gus, *pegs, *ribs)
    cut = []
    for y in (yc - 30.0, yc + 30.0):                                             # keyholes
        cut.append(C(4.5, (WALL_X - 1, y, -128.0 + dz), (WALL_X + 7, y, -128.0 + dz)))
        cut.append(B(WALL_X - 1, WALL_X + 7, y - 2.25, y + 2.25, -128.0 + dz, -120.0 + dz))
        cut.append(C(2.25, (WALL_X - 1, y, -120.0 + dz), (WALL_X + 7, y, -120.0 + dz)))
    for z in (-140.0 + dz, -250.0 + dz):                                         # suction-cup bolts (M6 x 10) + head seat
        cut.append(C(3.3, (WALL_X - 1, yc, z), (WALL_X + 7, yc, z)))
        cut.append(hexnut(WALL_X + 6.0 - 4.0, yc, z, "x", 4.1, af=10.2))
    w, z0 = LEVER_NOTCH                                                          # room for the lever of the upper cup
    notch = B(WALL_X - 1, WALL_X + 7, yc - w / 2.0, yc + w / 2.0, -140.0 + dz + z0, -100.0 + dz)
    cut.append(cq.Workplane(obj=notch).edges("|X and <Z").fillet(4.0).val())
    for y in (yc - 44.0, yc + 44.0):                                             # lanyard, one hole in each upper corner
        cut.append(C(2.5, (WALL_X - 1, y, -121.0 + dz), (WALL_X + 7, y, -121.0 + dz)))
    return D(s, *cut)
