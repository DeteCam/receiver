"""Air vents of the electronics box: every slot goes through, and the estimated air temperature stays under the goal."""
import estimate_box_temperature as T
import printed_parts as P
from checks.common import ok
from head_box import vent_slots

AIR_MAX, AIR_HOT = 45.0, 50.0       # deg C at 8 W and at 10 W in a room of 25 deg C (PLA softens from about 52 deg C)


def vent_checks(W):
    slots = vent_slots()
    shut = [100.0 * s.intersect(W["H1_box_tray"]).Volume() / s.Volume() for s in slots]
    low, high, *floor = (T.open_area(r) for r in T.vent_rows())
    rib = P.VENT_PITCH - P.VENT_W
    ok(max(shut) < 5.0 and rib >= 2.4, "vents of the box go through",
       f"{len(slots)} slots, low row {low:.0f} mm2, floor {sum(floor):.0f} mm2, high row {high:.0f} mm2; "
       f"at most {max(shut):.1f} % of a slot is covered by a part of the box, ribs of {rib:.1f} mm between the slots")
    warm = [T.box_air(p)[0] for p in T.POWERS]
    ok(warm[1] <= AIR_MAX and warm[2] <= AIR_HOT, "air in the box (estimate, nothing measured)",
       ", ".join(f"{p:.0f} W {t:.1f}" for p, t in zip(T.POWERS, warm))
       + f" deg C in a room of {T.ROOM:.0f} deg C (goal {AIR_MAX:.0f}); measure it after 30 minutes with the finished "
       "receiver, and screw a 40 mm fan on the back wall if it is hotter")
