"""Tables of the 20 rooms (sets, kinds, sizes, receiver spots, spot combinations that are scored) and the check of
every name a user can type (known, scenes_of).  Not a program: the other scripts import it.

The sets were fixed before any result on the rooms.  Set A was used to tune the head and the estimator, set C was
the first check, sets B and D were opened only for the final check.  The exam rooms belong to sets A and B.
"""
import os
import zlib


SET_A = ["motel_a", "restroom_d", "fitting_a", "pension_a", "exam_s"]
SET_B = ["goshiwon_a", "studio_b", "restroom_e", "sauna_locker", "lecture_c", "seminar_g"]
SET_C = ["hotel_c", "guesthouse_d", "restroom_f", "pool_locker", "fitting_b"]     # first check
# final check: a public bath (a kind of room no other set has) and one more room of each other kind
SET_D = ["bathhouse_h", "motel_e", "restroom_g", "locker_h"]
ROOM_SETS = {"A": SET_A, "B": SET_B, "C": SET_C, "D": SET_D}
REAL_SCENES = SET_A + SET_B + SET_C + SET_D
EXAM = ("exam_s", "lecture_c", "seminar_g")
VARIANTS = ("base", "nop", "op1")                # people as designed | nobody | nobody but one operator
BANDS = {"2g4": 2.437e9, "5g": 5.220e9}          # carrier frequency (Hz)
DENSE_HEIGHTS = (0.6, 1.25, 1.9)                 # ring-centre heights of the dense grid (m), raytrace_dense_spots.py
KIND = {"motel_a": "lodging", "pension_a": "lodging", "goshiwon_a": "lodging", "studio_b": "lodging",
        "restroom_d": "restroom", "restroom_e": "restroom", "fitting_a": "locker", "sauna_locker": "locker",
        "exam_s": "exam", "lecture_c": "exam", "seminar_g": "exam",
        "hotel_c": "lodging", "guesthouse_d": "lodging", "restroom_f": "restroom", "pool_locker": "locker",
        "fitting_b": "locker",
        "bathhouse_h": "bath", "motel_e": "lodging", "restroom_g": "restroom", "locker_h": "locker"}
# names in the figures and in the Korean tables
NAME_KO = {"motel_a": "모텔 A", "pension_a": "펜션 A", "restroom_d": "화장실 D", "fitting_a": "탈의실 A",
           "hotel_c": "호텔 C", "guesthouse_d": "게스트하우스 D", "restroom_f": "화장실 F", "pool_locker": "수영장 탈의실",
           "fitting_b": "옷 갈아입는 방 B", "goshiwon_a": "고시원 A", "studio_b": "원룸 B", "restroom_e": "화장실 E",
           "sauna_locker": "사우나 탈의실", "bathhouse_h": "목욕탕 H", "motel_e": "모텔 E", "restroom_g": "화장실 G",
           "locker_h": "사물함 탈의실 H", "exam_s": "시험 교실 S", "lecture_c": "계단식 강의실 C",
           "seminar_g": "유리벽 세미나실 G"}
DIMS = {"motel_a": (4.2, 6.6, 2.4), "restroom_d": (5.6, 7.2, 2.6), "fitting_a": (7.0, 5.5, 2.6),
        "pension_a": (6.5, 5.5, 2.4), "exam_s": (9.0, 7.5, 2.7), "goshiwon_a": (2.3, 3.6, 2.3),
        "studio_b": (5.4, 4.6, 2.4), "restroom_e": (2.6, 4.4, 2.5), "sauna_locker": (11.0, 8.0, 2.8),
        "lecture_c": (12.0, 9.0, 3.2), "seminar_g": (7.2, 6.0, 2.7),
        "hotel_c": (3.4, 7.4, 2.5), "guesthouse_d": (4.4, 5.2, 2.5), "restroom_f": (4.6, 6.4, 2.6),
        "pool_locker": (8.4, 6.2, 2.7), "fitting_b": (5.0, 4.0, 2.6),
        "bathhouse_h": (9.0, 7.0, 3.0), "motel_e": (5.2, 5.8, 2.5), "restroom_g": (6.4, 4.6, 2.7),
        "locker_h": (9.0, 6.0, 2.8)}

# receiver spots: (label, x, y, z, yaw_deg of the head's +x, type).  z = centre of the ring.
# furniture tops: top + 0.12 m; wall hooks: 0.10 m off the wall.
SPOTS = {
    "motel_a": [("W_entr", 3.6, 0.10, 2.0, 90, "W"), ("W_win", 3.7, 6.50, 2.0, -90, "W"),
                ("W_bedwall", 4.10, 4.05, 2.0, 180, "W"), ("F_wardrobe", 3.9, 0.9, 2.22, 180, "F"),
                ("T_tvcab", 0.25, 4.05, 0.72, 0, "T"), ("T_table", 1.3, 5.6, 0.62, 0, "T"),
                ("T_bedside", 3.92, 2.92, 0.62, 180, "T"), ("B_bath", 0.85, 2.15, 2.0, -90, "B")],
    "restroom_d": [("W_entr", 3.5, 0.10, 2.0, 90, "W"), ("W_urinal", 0.10, 3.6, 2.0, 0, "W"),
                   ("F_stalltop", 4.07, 4.0, 2.14, 180, "F"), ("W_mirror", 4.9, 7.10, 2.2, -90, "W"),
                   ("T_sink", 2.6, 6.9, 0.97, -90, "T"), ("W_x0far", 0.10, 5.9, 2.0, 0, "W")],
    "fitting_a": [("F_island", 2.9, 2.7, 1.97, 0, "F"), ("W_xl", 6.90, 3.8, 2.0, 180, "W"),
                  ("W_x0", 0.10, 4.0, 2.0, 0, "W"), ("F_lock_y0", 2.8, 0.26, 1.97, 90, "F"),
                  ("F_lock_yw", 2.4, 5.24, 1.97, -90, "F"), ("T_vanity", 5.4, 5.25, 0.92, -90, "T"),
                  ("T_bench", 2.9, 1.4, 0.57, 0, "T")],
    "pension_a": [("W_x0", 0.10, 4.4, 2.0, 0, "W"), ("W_block", 4.20, 4.5, 2.0, 180, "W"),
                  ("W_xl", 6.40, 2.2, 2.0, 180, "W"), ("F_fridge", 0.4, 0.4, 1.92, 45, "F"),
                  ("F_wardrobe", 5.7, 0.3, 2.12, 90, "F"), ("T_table", 2.2, 2.2, 0.88, 0, "T"),
                  ("T_tvstand", 2.3, 5.25, 0.62, -90, "T")],
    "exam_s": [("W_frontL", 0.6, 0.10, 2.0, 90, "W"), ("W_frontR", 8.4, 0.10, 2.0, 90, "W"),
               ("W_backL", 0.6, 7.40, 2.0, -90, "W"), ("W_backR", 8.4, 7.40, 2.0, -90, "W"),
               ("T_podium", 4.5, 0.95, 1.17, 90, "T"), ("T_teacher", 1.2, 0.8, 0.87, 90, "T"),
               ("F_lockers", 4.5, 7.27, 1.32, -90, "F"), ("T_sill", 0.30, 3.75, 1.02, 0, "T")],
    "goshiwon_a": [("W_door", 0.6, 0.10, 1.9, 90, "W"), ("W_xl", 2.20, 0.5, 1.95, 180, "W"),
                   ("W_x0", 0.10, 1.0, 1.9, 0, "W"), ("T_desk", 1.85, 2.8, 0.86, 180, "T"),
                   ("T_fridge", 2.0, 1.85, 0.97, 180, "T"), ("T_bed", 0.5, 2.5, 0.57, 0, "T")],
    "studio_b": [("W_entr", 1.5, 0.10, 2.0, 90, "W"), ("W_x0", 0.10, 3.6, 2.0, 0, "W"),
                 ("W_xl", 5.30, 4.4, 2.0, 180, "W"), ("F_fridge", 0.33, 2.38, 1.82, 0, "F"),
                 ("T_desk", 4.6, 4.3, 0.88, -90, "T"), ("T_bed", 4.3, 3.0, 0.62, 180, "T"),
                 ("B_bath", 4.5, 1.0, 1.4, 180, "B")],
    "restroom_e": [("W_door", 2.1, 0.10, 2.0, 90, "W"), ("W_x0", 0.10, 2.1, 2.0, 0, "W"),
                   ("F_cabinet", 2.34, 2.25, 1.92, 180, "F"), ("F_stalltop", 0.65, 2.60, 2.14, 90, "F"),
                   ("T_sink", 0.25, 1.0, 0.97, 0, "T")],
    "sauna_locker": [("F_island1", 2.95, 4.0, 1.92, 0, "F"), ("F_island2", 5.65, 4.0, 1.92, 0, "F"),
                     ("W_xl", 10.90, 6.5, 2.1, 180, "W"), ("W_y0", 4.5, 0.10, 2.1, 90, "W"),
                     ("F_lock_x0", 0.26, 4.0, 1.92, 0, "F"), ("T_vanity", 8.8, 7.72, 0.92, -90, "T"),
                     ("T_platform", 8.5, 3.5, 0.52, 0, "T"), ("T_counter", 1.5, 7.5, 1.12, -90, "T")],
    "lecture_c": [("W_frontL", 0.10, 0.6, 2.0, 0, "W"), ("W_frontR", 0.10, 8.4, 2.0, 0, "W"),
                  ("W_backL", 11.90, 0.6, 2.6, 180, "W"), ("W_backR", 11.90, 8.4, 2.6, 180, "W"),
                  ("T_lectern", 1.3, 6.9, 1.22, 0, "T"), ("W_side", 6.0, 0.10, 2.3, 90, "W")],
    "seminar_g": [("W_frontL", 0.10, 0.5, 2.0, 0, "W"), ("W_frontR", 0.10, 5.5, 2.0, 0, "W"),
                  ("W_backR", 7.10, 5.4, 2.0, 180, "W"), ("W_backL", 7.10, 0.6, 2.0, 180, "W"),
                  ("T_teacher", 0.9, 3.0, 0.86, 0, "T"), ("T_tvcart", 0.8, 5.25, 1.82, 0, "F")],
    # set C: eight spots per room.  type S = on a hook inside a stall / booth
    "hotel_c": [("W_entr", 2.0, 0.10, 2.0, 90, "W"), ("W_win", 0.3, 7.30, 2.0, -90, "W"),
                ("W_x0", 0.10, 6.3, 2.0, 0, "W"), ("F_wardrobe", 3.1, 1.2, 2.22, 180, "F"),
                ("T_desk", 3.1, 3.5, 0.88, 180, "T"), ("T_night", 0.28, 4.2, 0.67, 0, "T"),
                ("W_xl", 3.30, 6.4, 2.0, 180, "W"), ("B_bath", 0.9, 2.25, 2.0, -90, "B")],
    "guesthouse_d": [("W_door", 1.2, 0.10, 2.0, 90, "W"), ("W_win", 3.7, 5.10, 2.0, -90, "W"),
                     ("W_xl", 4.30, 3.5, 2.0, 180, "W"), ("F_locker", 4.14, 1.6, 1.92, 180, "F"),
                     ("T_table", 2.8, 4.1, 0.88, 0, "T"), ("T_shoe", 3.1, 0.19, 1.02, 90, "T"),
                     ("F_fridge", 4.09, 4.8, 1.32, 180, "F"), ("W_y0b", 3.9, 0.10, 2.1, 90, "W")],
    "restroom_f": [("W_entr", 2.4, 0.10, 2.0, 90, "W"), ("W_far", 1.6, 6.30, 2.0, -90, "W"),
                   ("W_x0", 0.10, 1.0, 2.0, 0, "W"), ("F_stalltop", 3.10, 3.5, 2.17, 180, "F"),
                   ("T_sink", 0.3, 3.4, 0.97, 0, "T"), ("W_x0far", 0.10, 5.2, 2.0, 0, "W"),
                   ("S_stall1", 3.25, 2.07, 1.7, 0, "S"), ("S_stall3", 3.25, 3.97, 1.7, 0, "S")],
    "pool_locker": [("F_island", 3.45, 3.1, 1.92, 0, "F"), ("W_y0", 5.8, 0.10, 2.1, 90, "W"),
                    ("W_xl", 8.30, 4.9, 2.1, 180, "W"), ("F_lock_x0", 0.26, 3.1, 1.92, 0, "F"),
                    ("F_lock_n", 6.3, 5.94, 1.92, -90, "F"), ("T_vanity", 8.1, 2.1, 0.92, 180, "T"),
                    ("T_bench", 1.7, 3.0, 0.58, 0, "T"), ("W_y0b", 2.6, 0.10, 2.1, 90, "W")],
    "fitting_b": [("W_y0", 3.6, 0.10, 2.0, 90, "W"), ("W_x0", 0.10, 2.3, 2.1, 0, "W"),
                  ("F_header", 2.6, 2.71, 2.22, -90, "F"), ("W_xl", 4.90, 2.3, 2.1, 180, "W"),
                  ("T_bench", 2.5, 1.1, 0.58, 90, "T"), ("T_counter", 0.65, 0.28, 1.07, 90, "T"),
                  ("S_booth1", 1.4, 2.85, 1.8, 90, "S"), ("S_booth3", 3.8, 2.85, 1.8, 90, "S")],
    # set D
    "bathhouse_h": [("W_entr", 5.2, 0.10, 2.0, 90, "W"), ("W_x0", 0.10, 6.6, 2.1, 0, "W"),
                    ("W_xl", 8.90, 1.2, 2.1, 180, "W"), ("W_yw", 5.0, 6.90, 2.2, -90, "W"),
                    ("F_sauna", 8.0, 3.3, 2.37, 180, "F"), ("T_island", 2.675, 3.2, 1.42, 0, "T"),
                    ("T_shelf", 0.14, 3.5, 0.62, 0, "T"), ("T_tubrim", 5.38, 5.4, 0.72, 0, "T")],
    "motel_e": [("W_entr", 2.2, 0.10, 2.0, 90, "W"), ("W_win", 2.4, 5.70, 2.0, -90, "W"),
                ("W_x0", 0.10, 3.55, 2.05, 0, "W"), ("W_xl", 5.10, 2.55, 2.0, 180, "W"),
                ("F_wardrobe", 0.31, 2.0, 2.22, 0, "F"), ("T_tvcab", 0.25, 4.3, 0.67, 0, "T"),
                ("T_desk", 2.0, 5.55, 0.88, -90, "T"), ("T_bedside", 4.87, 2.72, 0.62, 180, "T"),
                ("B_bath", 4.3, 1.85, 2.0, -90, "B")],
    "restroom_g": [("W_entr", 4.6, 0.10, 2.0, 90, "W"), ("W_mirror", 0.10, 1.9, 2.2, 0, "W"),
                   ("W_xl", 6.30, 2.0, 2.0, 180, "W"), ("F_stalltop", 3.1, 3.085, 2.14, -90, "F"),
                   ("T_sink", 0.3, 1.4, 0.97, 0, "T"), ("W_y0", 3.6, 0.10, 2.0, 90, "W"),
                   ("S_stall2", 2.75, 3.8, 1.7, 0, "S")],
    "locker_h": [("F_island", 3.7, 2.75, 1.97, 0, "F"), ("W_x0", 0.10, 4.2, 2.0, 0, "W"),
                 ("W_xl", 8.90, 3.0, 2.1, 180, "W"), ("F_lock_y0", 4.3, 0.26, 1.97, 90, "F"),
                 ("F_lock_yw", 2.8, 5.74, 1.97, -90, "F"), ("F_island2", 6.85, 3.0, 1.97, 0, "F"),
                 ("T_vanity", 7.0, 5.72, 0.92, -90, "T"), ("T_bench", 3.7, 1.4, 0.57, 0, "T")],
}
# pre-registered combinations (indices into SPOTS[scene]); "low" = table-height only (what happens if nobody
# bothers to put the unit high)
COMBO = {
    "motel_a": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4, 5, 6)),
    "restroom_d": dict(single=0, pair=(0, 3), four=(0, 1, 2, 3), low=(4,)),
    "fitting_a": dict(single=0, pair=(1, 2), four=(0, 1, 2, 3), low=(5, 6)),
    "pension_a": dict(single=0, pair=(0, 2), four=(0, 1, 2, 3), low=(5, 6)),
    "exam_s": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4, 5, 7)),
    "goshiwon_a": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(3, 4, 5)),
    "studio_b": dict(single=0, pair=(0, 2), four=(0, 1, 2, 3), low=(4, 5)),
    "restroom_e": dict(single=0, pair=(0, 2), four=(0, 1, 2, 3), low=(4,)),
    "sauna_locker": dict(single=0, pair=(0, 2), four=(0, 1, 2, 3), low=(5, 6, 7)),
    "lecture_c": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4,)),
    "seminar_g": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4,)),
    "hotel_c": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4, 5)),
    "guesthouse_d": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4, 5)),
    "restroom_f": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4,)),
    "pool_locker": dict(single=0, pair=(0, 2), four=(0, 1, 2, 3), low=(5, 6)),
    "fitting_b": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4, 5)),
    "bathhouse_h": dict(single=0, pair=(0, 3), four=(0, 1, 2, 3), low=(5, 6, 7)),
    "motel_e": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(5, 6, 7)),
    "restroom_g": dict(single=0, pair=(0, 1), four=(0, 1, 2, 3), low=(4,)),
    "locker_h": dict(single=0, pair=(1, 2), four=(0, 1, 2, 3), low=(6, 7)),
}


def known(what, names, allowed, error=SystemExit):
    """Stop and list the possible names when one of `names` (one name or a list) is not among them; returns a list.
    error=ValueError inside functions a worker process may call: SystemExit there would hang the pool."""
    names = [names] if isinstance(names, str) else list(names)
    wrong = [n for n in names if n not in allowed]
    if wrong:
        raise error(f"unknown {what}: {', '.join(map(repr, wrong))} | possible: {', '.join(map(str, allowed))}")
    return names


def flag(name):
    """Switch in the environment: 1 = on; 0, empty or not set = off; any other text stops."""
    return known(name, os.environ.get(name) or "0", ("0", "1"))[0] == "1"


def scenes_of(text, exam=True):
    """"A" | "B" | "C" | "D" | "all" | room names separated by commas -> list of room names.
    exam=False leaves the exam rooms out of a set or "all" (they have their own runner); typed names are kept."""
    if text != "all" and text not in ROOM_SETS:
        return known("room", text.split(","), list(DIMS) + list(ROOM_SETS) + ["all"])
    return [s for s in (REAL_SCENES if text == "all" else ROOM_SETS[text]) if exam or s not in EXAM]


def crc(*a):
    """Seed of the rooms.  signal_model.crc keeps one bit less; the two must stay different, because every stored
    room and every stored signal was drawn with its own one."""
    return zlib.crc32(repr(a).encode()) & 0xFFFFFFFF
