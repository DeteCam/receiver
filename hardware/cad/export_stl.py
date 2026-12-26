"""Parts table, the assembled receiver, and the STL export.
PARTS lists every printed part with its builder and the turn that puts it flat on the bed.
Run:  python3 hardware/cad/export_stl.py   (writes hardware/cad/stl/*.stl)"""
import os

import cadquery as cq

from dimensions import POST_PTS
from head_box import box_lid, box_tray, sp16t_bridge, tmc_finger, window_cover
from tilt_drive import drum, gap_gauge, hub_right, trunnion_clip, trunnion_left
from antenna_ring import (
    _fin_local, centre_strip, column, column_clip, column_sleeve, fin, lock_ring, lower_plate, post_lower, post_upper,
    rail_buttress, rails, upper_plate)
from head_cover import cover_soffit, head_cover
from base_stand import bank_sleeve, battery_door, deck_towers, groove_cover, plinth_tray, tower_cap, tower_cover
from wall_bracket import wall_bracket

HERE = os.path.dirname(os.path.abspath(__file__))
# how far the flat triangles may stand off the round faces (mm) and turn from one to the next (rad). The wall of H21 is 1.2 mm:
# with the usual triangles its file holds 1.3 % more plastic than the part
TRIANGLES = (0.02, 0.15)
FINE_TRIANGLES = {"H21_head_cover": (0.01, 0.06)}

PARTS = {
    # name: (builder, group, print turn (axis, deg) applied before dropping onto the bed, count)
    "H1_box_tray": (box_tray, "head", None, 1),
    "H2_box_lid": (box_lid, "head", ("x", 180), 1),
    "H3_sp16t_bridge": (sp16t_bridge, "head", None, 1),
    "H4_hub_right": (hub_right, "head", ("x", 90), 1),
    "H23_drum": (drum, "head", ("x", 90), 1),                  # drum of the bias cord on the hub boss
    "H5_trunnion_left": (trunnion_left, "head", ("x", -90), 1),
    "H6_trunnion_clip": (trunnion_clip, "head", ("x", 90), 1),
    "H7_column": (column, "head", ("x", 180), 1),
    "H9_plate_upper": (upper_plate, "head", ("x", 180), 1),
    "H16_plate_lower": (lower_plate, "head", ("x", 180), 1),
    "H15_centre_strip": (centre_strip, "head", None, 1),
    "H11_column_sleeve": (column_sleeve, "head", None, 1),
    "H25_column_clip": (column_clip, "head", None, 1),         # pushed on the column tenon under the lid
    "H12_rail_buttress": (rail_buttress, "head", None, 1),
    "H17_lock_ring_upper": (lambda: lock_ring(1), "head", None, 1),
    "H18_lock_ring_lower": (lambda: lock_ring(-1), "head", None, 1),
    "H20_tmc_finger": (tmc_finger, "head", ("x", 180), 1),     # printed on its flat top
    "H24_window_cover": (window_cover, "head", ("x", 180), 1),  # printed standing on its upper edge
    "H21_head_cover": (head_cover, "head", ("x", 180), 1),     # printed on its roof
    "H22_cover_soffit": (cover_soffit, "head", ("x", 180), 2),  # front strip; the back one is the same part
    "B1_plinth_tray": (plinth_tray, "base", None, 1),
    "B2_deck_towers": (deck_towers, "base", None, 1),
    "B3_tower_cover": (tower_cover, "base", ("x", -90), 1),
    "B5_tower_cap": (tower_cap, "base", ("x", -90), 1),       # its wells open upward
    "B4_battery_door": (battery_door, "base", ("x", 90), 1),
    "B6_bank_sleeve": (bank_sleeve, "base", ("x", 180), 1),   # printed on its top (leaves on the bed)
    "B8_groove_cover": (groove_cover, "base", ("x", 90), 1),
    "W1_wall_bracket": (wall_bracket, "wall", ("y", -90), 1),
    "T1_gap_gauge": (gap_gauge, "tool", ("x", -90), 1),        # tool for assembly step F8, not part of the receiver
}


def flat_for_print(shape, turn):
    if turn:
        ax = {"x": cq.Vector(1, 0, 0), "y": cq.Vector(0, 1, 0), "z": cq.Vector(0, 0, 1)}[turn[0]]
        shape = shape.rotate(cq.Vector(0, 0, 0), ax, turn[1])
    bb = shape.BoundingBox()
    return shape.translate(cq.Vector(-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


def all_world():
    """Every printed part in the world frame at nod 0: {name: shape} (fins, rails, posts, spacers expanded)."""
    out = {n: f() for n, (f, g, t, c) in PARTS.items() if g != "tool"}
    out["H22_cover_soffit_back"] = cover_soffit(-1)
    for i, r in enumerate(rails()):
        out[f"H8_rail_{i + 1}"] = r
    for k in range(17):
        out[f"H10_fin_{k:02d}"] = fin(k)
    for i in range(len(POST_PTS)):
        out[f"H13a_post_{i + 1}"] = post_lower(i)
        out[f"H13b_post_{i + 1}"] = post_upper(i)
    return out


def _sheet(shapes, cols, dx, dy):
    """Lay flat shapes on a grid (row-major) as one compound."""
    out = []
    for i, s in enumerate(shapes):
        row, col = divmod(i, cols)
        bb = s.BoundingBox()
        out.append(s.translate(cq.Vector(dx * col - (bb.xmin + bb.xmax) / 2, dy * row - (bb.ymin + bb.ymax) / 2, -bb.zmin)))
    return cq.Compound.makeCompound(out)


def export(out_dir=os.path.join(HERE, "stl")):
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):                    # only the latest set of files is kept
        if f.endswith(".stl"):
            os.remove(os.path.join(out_dir, f))
    info = {}

    def save(name, s):
        p = os.path.join(out_dir, name + ".stl")
        tol, turn = FINE_TRIANGLES.get(name, TRIANGLES)
        cq.exporters.export(cq.Workplane(obj=s), p, tolerance=tol, angularTolerance=turn)
        bb = s.BoundingBox()
        info[name] = (round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1), round(s.Volume() / 1000.0, 1))
    for name, (f, g, turn, cnt) in PARTS.items():
        if cnt == 1:
            save(name, flat_for_print(f(), turn))
    sof = flat_for_print(cover_soffit(1), PARTS["H22_cover_soffit"][2])        # two soffit strips side by side
    save("H22_cover_soffits_x2", _sheet([sof, sof], 2, 20.0, 0.0))
    r1, r2 = rails()
    rr = [flat_for_print(r, ("x", 90)) for r in (r1, r2)]
    save("H8_rails_x2", _sheet(rr, 2, 13.0, 0.0))                                # side by side (they are 131 mm long along y)
    for name, piece in (("H13a_posts_lower_x3", post_lower), ("H13b_posts_upper_x3", post_upper)):          # lying on the flush
        save(name, _sheet([flat_for_print(piece(i), ("y", -90)) for i in range(len(POST_PTS))], 1, 0.0, 12.0))      # -x face
    # fins lie with their film face up (upper -t, lower +t, centre +x): the film face is the ironed top surface, not the
    # textured plate face. Upper H10a x 8, lower H10b x 8 (corner notch), centre H10c
    save("H10a_fins_upper_x8", _sheet([flat_for_print(_fin_local(False), ("x", -90)) for _ in range(8)], 4, 24.0, 56.0))
    save("H10b_fins_lower_x8", _sheet([flat_for_print(_fin_local(True), ("x", 90)) for _ in range(8)], 4, 24.0, 56.0))
    save("H10c_fin_centre", flat_for_print(fin(16), ("y", -90)))
    return info


def main():
    for k, v in export().items():
        print(f"{k:22s} {v[0]:6.1f} x {v[1]:6.1f} x {v[2]:6.1f} mm   {v[3]:7.1f} cm3")


if __name__ == "__main__":
    main()
