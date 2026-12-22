"""Lodging rooms: two motel rooms, a pension, a goshiwon, a studio, a hotel room and a guesthouse dormitory.  Not a program: used by realistic_rooms.py.

Every function puts the walls, furniture and people of one room into the scene builder `b`.  It returns the
camera candidates as a list of (weight, type, fn(rng) -> xyz).
The order of the random draws is part of the room: changing it moves every camera after it.
"""
from room_parts import shell_mixed, wall_point


def motel_a(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, y0="plasterboard")
    # glass-walled bathroom in the entrance corner
    b.box((1.69, 0.0, 0.0), (1.71, 2.3, 2.2), "glass", "bath_glass")
    b.box((0.0, 2.28, 0.0), (1.71, 2.33, H), "plasterboard", "bath_wall")
    b.box((0.0, 0.5, 1.0), (0.02, 1.5, 1.9), "metal", "bath_mirror")
    b.box((0.02, 0.5, 0.0), (0.5, 1.5, 0.85), "tile", "sinks")
    b.box((0.2, 1.7, 0.0), (0.7, 2.2, 0.45), "tile", "toilet")
    b.box((1.55, 0.1, 1.0), (1.62, 0.2, 2.1), "metal", "shower")
    b.box((2.2, 0.0, 0.0), (3.1, 0.04, 2.05), "metal", "door")
    b.box((L - 0.6, 0.2, 0.0), (L - 0.02, 1.6, 2.1), "wood", "wardrobe")
    b.box((L - 0.62, 0.3, 0.3), (L - 0.60, 1.1, 1.9), "metal", "mirror")
    refl.append((0, L - 0.62, [L - 0.62, 0.3, 0.3], [L - 0.60, 1.1, 1.9], 0.92))
    b.box((L - 2.15, 3.2, 0.0), (L - 0.15, 4.9, 0.55), "wood", "bed")
    b.box((L - 0.5, 2.7, 0.0), (L - 0.05, 3.15, 0.5), "wood", "bedside")
    b.box((L - 0.5, 4.95, 0.0), (L - 0.05, 5.4, 0.5), "wood", "bedside")
    b.box((0.03, 3.4, 1.0), (0.09, 4.7, 1.75), "metal", "tv")
    b.box((0.02, 3.2, 0.0), (0.45, 4.9, 0.6), "wood", "tvcab")
    b.box((0.05, 5.0, 0.0), (0.55, 5.5, 0.85), "metal", "fridge")
    b.box((0.02, 2.45, 0.72), (0.5, 3.1, 0.76), "wood", "vanity")
    b.box((0.0, 2.5, 0.9), (0.02, 3.05, 1.7), "metal", "vanity_mirror")
    b.box((0.9, W - 0.03, 0.9), (3.3, W, 2.1), "glass", "window")
    b.box((0.85, W - 0.05, 0.85), (3.35, W - 0.02, 0.92), "metal", "winframe")
    b.box((2.6, W - 0.25, 2.05), (3.5, W - 0.03, 2.33), "metal", "aircon")
    b.box((1.0, 5.3, 0.45), (1.6, 5.9, 0.5), "wood", "table")
    b.box((0.1, 2.6, 0.77), (0.22, 2.72, 0.95), "metal", "kettle")
    ppl.standing(U(2.0, 3.0), U(1.0, 2.0))
    ppl.standing(U(1.0, 1.8), U(3.6, 4.6))
    return [
        (15, "smoke_alarm", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.05]),
        (12, "tv_box", lambda r: [r.uniform(0.10, 0.42), r.uniform(3.25, 4.85), r.uniform(0.62, 0.95)]),
        (15, "charger", lambda r: [L - r.uniform(0.07, 0.45), r.choice([2.92, 5.18]) + r.uniform(-0.2, 0.2), r.uniform(0.52, 0.75)]),
        (12, "wall_clock", lambda r: wall_point(r, L, W, 1.7, 2.1, yr=(2.5, W - 0.3))),
        (8, "aircon", lambda r: [r.uniform(2.5, 3.6), W - r.uniform(0.27, 0.34), r.uniform(1.95, 2.3)]),
        (10, "table_top", lambda r: [r.uniform(1.05, 1.55), r.uniform(5.35, 5.85), r.uniform(0.52, 0.65)]),
        (8, "mirror_edge", lambda r: [0.05, r.choice([2.45, 3.1]) + r.uniform(-0.03, 0.03), r.uniform(0.9, 1.7)]),
        (10, "bath_vent", lambda r: [r.uniform(0.2, 1.5), r.uniform(0.2, 2.1), r.uniform(2.0, 2.35)]),
        (5, "bath_shelf", lambda r: [r.uniform(0.06, 0.45), r.uniform(0.3, 2.2), r.uniform(1.2, 1.6)]),
        (5, "wardrobe_top", lambda r: [L - r.uniform(0.1, 0.5), r.uniform(0.3, 1.5), r.uniform(2.12, 2.2)]),
    ]


def pension_a(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H)
    b.box((4.3, 3.5, 0.0), (L, W, H), "concrete", "block")          # L-shaped room: this corner is not part of it
    b.box((0.05, 0.05, 0.0), (0.75, 0.75, 1.8), "metal", "fridge")
    b.box((0.8, 0.02, 0.0), (3.0, 0.6, 0.86), "wood", "counter")
    b.box((1.4, 0.05, 0.86), (2.2, 0.55, 0.89), "metal", "sink")
    b.box((2.3, 0.02, 1.7), (2.9, 0.5, 1.9), "metal", "hood")
    b.box((0.8, 0.02, 1.5), (2.3, 0.35, 2.2), "wood", "cabinet_up")
    b.box((3.0, 0.02, 0.0), (3.6, 0.5, 0.9), "wood", "shelf")
    b.box((3.05, 0.05, 0.9), (3.5, 0.45, 1.2), "metal", "microwave")
    b.box((1.6, 1.8, 0.72), (2.8, 2.6, 0.76), "wood", "table")
    for tx, ty in ((1.65, 1.85), (2.71, 1.85), (1.65, 2.51), (2.71, 2.51)):
        b.box((tx, ty, 0.0), (tx + 0.04, ty + 0.04, 0.72), "metal", "tableleg")
    b.box((0.1, 3.6, 0.0), (0.9, 5.3, 0.75), "wood", "sofa")
    b.box((1.6, W - 0.08, 0.9), (3.0, W - 0.02, 1.7), "metal", "tv")
    b.box((1.5, W - 0.45, 0.0), (3.1, W - 0.02, 0.5), "wood", "tvstand")
    b.box((0.0, 1.2, 0.0), (0.02, 3.4, 2.1), "glass", "window")
    for yy in (1.2, 2.3, 3.4):
        b.box((0.0, yy - 0.03, 0.0), (0.05, yy + 0.03, 2.1), "metal", "winframe")
    b.box((4.6, 1.2, 0.0), (6.4, 3.2, 0.5), "wood", "bed")
    b.box((5.0, 0.02, 0.0), (6.48, 0.6, 2.0), "wood", "wardrobe")
    b.box((5.2, 0.6, 0.3), (6.0, 0.62, 1.9), "metal", "mirror")
    refl.append((1, 0.62, [5.2, 0.6, 0.3], [6.0, 0.62, 1.9], 0.92))
    b.box((4.8, 3.25, 2.0), (5.7, 3.48, 2.3), "metal", "aircon")
    ppl.standing(U(1.0, 3.8), U(1.0, 1.6))
    ppl.standing(U(1.2, 3.8), U(3.0, 4.6))
    return [
        (15, "smoke_alarm", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.05]),
        (12, "wall_clock", lambda r: wall_point(r, L, W, 1.7, 2.1, xr=(0.3, 4.1))),
        (12, "tv_stand", lambda r: [r.uniform(1.55, 3.05), W - r.uniform(0.1, 0.4), r.uniform(0.52, 0.85)]),
        (12, "kitchen_shelf", lambda r: [r.uniform(0.85, 3.55), r.uniform(0.08, 0.5), r.uniform(0.91, 1.45)]),
        (8, "plant_floor", lambda r: [r.uniform(0.2, 4.0), r.uniform(0.9, 5.2), r.uniform(0.25, 0.5)]),
        (6, "aircon", lambda r: [r.uniform(4.75, 5.75), r.uniform(3.15, 3.22), r.uniform(1.95, 2.3)]),
        (10, "charger", lambda r: [r.uniform(4.35, 4.55), r.uniform(1.0, 3.3), r.uniform(0.3, 0.6)]),
        (8, "wardrobe_top", lambda r: [r.uniform(5.1, 6.4), r.uniform(0.1, 0.5), r.uniform(2.02, 2.1)]),
        (7, "sofa_side", lambda r: [r.uniform(0.95, 1.1), r.uniform(3.6, 5.3), r.uniform(0.3, 0.8)]),
        (10, "fridge_top", lambda r: [r.uniform(0.1, 0.7), r.uniform(0.1, 0.7), r.uniform(1.82, 1.9)]),
    ]


def goshiwon_a(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="plasterboard", xl="plasterboard", y0="plasterboard", yw="concrete")
    b.box((0.02, 1.5, 0.0), (0.95, 3.55, 0.45), "wood", "bed")
    b.box((1.4, 2.2, 0.70), (2.28, 3.4, 0.74), "wood", "desk_top")
    b.box((1.42, 2.22, 0.0), (1.46, 2.26, 0.70), "metal", "deskleg")
    b.box((1.42, 3.34, 0.0), (1.46, 3.38, 0.70), "metal", "deskleg")
    b.box((1.6, 2.2, 1.30), (2.28, 3.4, 1.33), "wood", "shelf")
    b.box((1.6, 2.2, 1.70), (2.28, 3.4, 1.73), "wood", "shelf")
    b.box((1.75, 1.6, 0.0), (2.25, 2.1, 0.85), "metal", "fridge")
    b.box((2.22, 0.9, 1.3), (2.28, 1.5, 1.7), "metal", "tv")
    b.box((0.05, 0.2, 1.8), (1.0, 0.24, 1.84), "metal", "rail")
    b.box((0.5, W - 0.02, 1.0), (1.7, W, 1.9), "glass", "window")
    b.box((0.45, W - 0.05, 0.95), (1.75, W - 0.02, 1.0), "metal", "winframe")
    b.box((1.3, 0.0, 0.0), (2.1, 0.04, 2.0), "wood", "door")
    b.box((1.0, 2.5, 0.42), (1.4, 2.9, 0.45), "wood", "chair")
    ppl.standing(U(1.1, 1.3), U(0.8, 1.3))
    return [
        (25, "desk_shelf", lambda r: [r.uniform(1.65, 2.2), r.uniform(2.3, 3.3), r.choice([r.uniform(0.76, 1.0), r.uniform(1.35, 1.65)])]),
        (15, "smoke_alarm", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.05]),
        (15, "charger", lambda r: wall_point(r, L, W, 0.25, 0.5, yr=(0.3, 1.4))),
        (15, "wall_hook", lambda r: wall_point(r, L, W, 1.6, 2.0)),
        (10, "tv", lambda r: [2.16, r.uniform(0.85, 1.55), r.uniform(1.2, 1.8)]),
        (10, "fridge_top", lambda r: [r.uniform(1.8, 2.2), r.uniform(1.65, 2.05), r.uniform(0.87, 0.95)]),
        (10, "rail", lambda r: [r.uniform(0.1, 0.95), r.uniform(0.27, 0.35), r.uniform(1.75, 1.9)]),
    ]


def studio_b(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H)
    # bathroom box in the corner x in [3.7, 5.4], y in [0, 1.9]: tile walls, wooden door
    b.box((3.65, 0.0, 0.0), (3.75, 0.9, H), "tile", "bath_wall")
    b.box((3.67, 0.9, 0.0), (3.71, 1.7, 2.05), "wood", "bath_door")
    b.box((3.65, 0.9, 2.05), (3.75, 1.7, H), "tile", "bath_wall")
    b.box((3.65, 1.7, 0.0), (3.75, 1.95, H), "tile", "bath_wall")
    b.box((3.75, 1.85, 0.0), (L, 1.95, H), "tile", "bath_wall")
    b.box((L - 0.02, 0.4, 1.0), (L, 1.2, 1.8), "metal", "bath_mirror")
    b.box((L - 0.5, 0.4, 0.0), (L - 0.02, 1.2, 0.85), "tile", "sinks")
    b.box((3.9, 0.1, 0.0), (4.4, 0.6, 0.45), "tile", "toilet")
    b.box((2.4, 0.0, 0.0), (3.3, 0.04, 2.05), "metal", "door")
    b.box((0.02, 0.3, 0.0), (0.6, 2.0, 0.86), "wood", "counter")
    b.box((0.05, 0.9, 0.86), (0.55, 1.5, 0.89), "metal", "sink")
    b.box((0.02, 2.05, 0.0), (0.65, 2.7, 1.7), "metal", "fridge")
    b.box((0.02, 0.3, 1.5), (0.35, 2.0, 2.2), "wood", "cabinet_up")
    b.box((0.6, W - 0.6, 0.0), (3.0, W - 0.02, 2.3), "wood", "wardrobe")
    b.box((0.7, W - 0.62, 0.1), (2.9, W - 0.60, 2.2), "metal", "mirror")
    refl.append((1, W - 0.62, [0.7, W - 0.62, 0.1], [2.9, W - 0.60, 2.2], 0.92))
    b.box((3.3, 2.3, 0.0), (5.3, 3.8, 0.5), "wood", "bed")
    b.box((3.4, W - 0.6, 0.72), (4.9, W - 0.02, 0.76), "wood", "desk_top")
    b.box((3.9, W - 0.2, 0.85), (4.5, W - 0.15, 1.25), "metal", "monitor")
    b.box((L - 0.02, 2.3, 0.9), (L, 4.2, 2.1), "glass", "window")
    b.box((L - 0.05, 2.25, 0.85), (L - 0.02, 4.25, 0.92), "metal", "winframe")
    b.box((L - 0.25, 2.6, 2.05), (L - 0.02, 3.5, 2.33), "metal", "aircon")
    ppl.standing(U(1.2, 3.0), U(1.0, 3.4))
    return [
        (15, "smoke_alarm", lambda r: [r.uniform(0.3, 3.5), r.uniform(0.3, W - 0.8), H - 0.05]),
        (10, "wall_clock", lambda r: wall_point(r, L, W, 1.7, 2.1, walls=(0, 2), xr=(0.8, 2.3), yr=(2.8, 3.9))),
        (15, "charger", lambda r: [L - r.uniform(0.06, 0.12), r.uniform(2.3, 4.2), r.uniform(0.55, 0.8)]),
        (12, "desk", lambda r: [r.uniform(3.5, 4.8), W - r.uniform(0.25, 0.55), r.uniform(0.78, 1.0)]),
        (8, "mirror_edge", lambda r: [r.choice([0.66, 2.94]) + r.uniform(-0.02, 0.02), W - 0.66, r.uniform(0.5, 2.1)]),
        (10, "kitchen_shelf", lambda r: [r.uniform(0.08, 0.5), r.uniform(0.35, 1.95), r.uniform(0.91, 1.45)]),
        (8, "fridge_top", lambda r: [r.uniform(0.08, 0.6), r.uniform(2.1, 2.65), r.uniform(1.72, 1.85)]),
        (7, "aircon", lambda r: [L - r.uniform(0.27, 0.34), r.uniform(2.55, 3.55), r.uniform(1.95, 2.3)]),
        (10, "bath_vent", lambda r: [r.uniform(3.9, 5.2), r.uniform(0.2, 1.7), r.uniform(2.1, 2.35)]),
        (5, "bath_shelf", lambda r: [r.uniform(3.8, 5.3), r.uniform(1.72, 1.8), r.uniform(1.2, 1.6)]),
    ]


def hotel_c(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="plasterboard", xl="plasterboard")
    # bathroom box x in [0, 1.8], y in [0, 2.4]: tile walls, wooden door on the corridor side
    b.box((1.75, 0.0, 0.0), (1.85, 0.5, H), "tile", "bath_wall")
    b.box((1.78, 0.5, 0.0), (1.82, 1.3, 2.05), "wood", "bath_door")
    b.box((1.75, 0.5, 2.05), (1.85, 1.3, H), "tile", "bath_wall")
    b.box((1.75, 1.3, 0.0), (1.85, 2.45, H), "tile", "bath_wall")
    b.box((0.0, 2.35, 0.0), (1.75, 2.45, H), "tile", "bath_wall")
    b.box((0.02, 0.5, 1.0), (0.04, 1.4, 1.9), "metal", "bath_mirror")
    b.box((0.02, 0.5, 0.0), (0.5, 1.4, 0.85), "tile", "sinks")
    b.box((0.6, 1.8, 0.0), (1.1, 2.3, 0.42), "tile", "toilet")
    b.box((1.2, 0.9, H - 0.05), (1.5, 1.2, H - 0.01), "metal", "bath_vent")
    b.box((2.2, 0.0, 0.0), (3.1, 0.04, 2.05), "metal", "door")
    b.box((2.85, 0.5, 0.0), (3.38, 1.9, 2.1), "wood", "wardrobe")
    b.box((2.83, 0.55, 0.1), (2.85, 1.85, 2.0), "metal", "mirror")
    refl.append((0, 2.83, [2.83, 0.55, 0.1], [2.85, 1.85, 2.0], 0.92))
    b.box((0.02, 2.9, 0.0), (2.0, 3.9, 0.5), "wood", "bed")
    b.box((0.02, 4.5, 0.0), (2.0, 5.5, 0.5), "wood", "bed")
    b.box((0.02, 2.8, 0.5), (0.08, 5.6, 1.1), "wood", "headboard")
    b.box((0.08, 4.0, 0.0), (0.5, 4.4, 0.55), "wood", "nightstand")
    b.box((2.85, 3.2, 0.72), (3.38, 5.6, 0.76), "wood", "desk_top")
    b.box((3.32, 3.9, 1.1), (3.38, 4.9, 1.7), "metal", "tv")
    b.box((2.9, 5.1, 0.0), (3.35, 5.55, 0.6), "metal", "minibar")
    b.box((0.6, W - 0.02, 0.9), (2.8, W, 2.1), "glass", "window")
    b.box((0.55, W - 0.05, 0.84), (2.85, W - 0.02, 0.9), "metal", "winframe")
    b.box((1.3, 4.2, H - 0.08), (2.1, 5.0, H - 0.01), "metal", "aircon")
    b.box((2.5, 6.3, 0.0), (3.1, 6.9, 0.45), "wood", "armchair")
    ppl.standing(U(2.2, 2.7), U(2.8, 6.0))
    return [
        (14, "smoke_alarm", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(2.8, W - 0.3), H - 0.05]),
        (10, "tv", lambda r: [3.27, r.uniform(3.85, 4.95), r.choice([r.uniform(1.02, 1.08), r.uniform(1.72, 1.78)])]),
        (12, "desk", lambda r: [r.uniform(2.9, 3.3), r.uniform(3.3, 5.0), r.uniform(0.78, 1.0)]),
        (8, "nightstand", lambda r: [r.uniform(0.12, 0.45), r.uniform(4.05, 4.35), r.uniform(0.57, 0.72)]),
        (10, "wall_art", lambda r: [0.06, r.uniform(2.9, 5.5), r.uniform(1.3, 1.8)]),
        (8, "aircon", lambda r: [r.choice([1.26, 2.14]), r.uniform(4.2, 5.0), H - r.uniform(0.04, 0.1)]),
        (8, "wardrobe_top", lambda r: [r.uniform(2.9, 3.3), r.uniform(0.6, 1.8), r.uniform(2.12, 2.2)]),
        (10, "charger", lambda r: wall_point(r, L, W, 0.25, 0.5, walls=(0, 1), yr=(2.7, 7.0))),
        (8, "window_sill", lambda r: [r.uniform(0.7, 2.7), W - 0.08, r.uniform(0.92, 1.0)]),
        (8, "bath_vent", lambda r: [r.uniform(0.3, 1.5), r.uniform(0.3, 2.1), H - 0.07]),
        (4, "bath_shelf", lambda r: [0.08, r.uniform(0.5, 1.4), r.uniform(1.92, 2.0)]),
    ]


def guesthouse_d(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="plasterboard")
    for y0b in (0.8, 3.0):                      # two bunk beds along the x0 wall: wooden decks, metal posts
        b.box((0.02, y0b, 0.35), (1.0, y0b + 2.0, 0.45), "wood", "bunk_low")
        b.box((0.02, y0b, 1.45), (1.0, y0b + 2.0, 1.55), "wood", "bunk_up")
        for px in (0.02, 0.96):
            for py in (y0b, y0b + 1.96):
                b.box((px, py, 0.0), (px + 0.04, py + 0.04, 1.9), "metal", "bunk_post")
        b.box((0.98, y0b, 1.75), (1.0, y0b + 2.0, 1.79), "metal", "bunk_rail")
    b.box((3.9, 0.6, 0.0), (4.38, 2.6, 1.8), "metal", "lockers")
    refl.append((0, 3.9, [3.9, 0.6, 0.0], [4.38, 2.6, 1.8], 0.85))
    b.box((2.2, 3.6, 0.72), (3.4, 4.6, 0.76), "wood", "table_top")
    for px in (2.22, 3.34):
        for py in (3.62, 4.54):
            b.box((px, py, 0.0), (px + 0.04, py + 0.04, 0.72), "metal", "deskleg")
    b.box((3.8, 4.5, 0.0), (4.38, 5.1, 1.2), "metal", "fridge")
    b.box((1.6, W - 0.02, 1.0), (3.4, W, 2.0), "glass", "window")
    b.box((1.55, W - 0.05, 0.94), (3.45, W - 0.02, 1.0), "metal", "winframe")
    b.box((2.0, W - 0.25, 2.15), (3.0, W - 0.02, 2.42), "metal", "aircon")
    b.box((1.6, 0.0, 0.0), (2.5, 0.04, 2.05), "wood", "door")
    b.box((2.7, 0.02, 0.0), (3.5, 0.35, 0.9), "metal", "shoe_rack")
    b.box((2.0, 2.2, H - 0.07), (3.2, 2.5, H - 0.01), "metal", "light")
    for _ in range(3):
        ppl.standing(U(1.4, 3.4), U(0.8, 3.2))
    return [
        (16, "bunk_frame", lambda r: [r.choice([0.08, 0.94]), r.choice([0.8, 3.0]) + r.choice([0.1, 1.9]), r.uniform(1.6, 1.9)]),
        (10, "bunk_under", lambda r: [r.uniform(0.1, 0.9), r.choice([0.8, 3.0]) + r.uniform(0.2, 1.8), r.uniform(1.36, 1.42)]),
        (12, "locker_top", lambda r: [r.uniform(3.95, 4.33), r.uniform(0.7, 2.5), r.uniform(1.82, 1.9)]),
        (8, "locker_gap", lambda r: [3.86, r.choice([0.56, 2.64]), r.uniform(0.5, 1.7)]),
        (12, "smoke_alarm", lambda r: [r.uniform(1.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.05]),
        (8, "wall_clock", lambda r: wall_point(r, L, W, 1.8, 2.2, walls=(1, 2), xr=(0.3, 1.4), yr=(2.8, 4.3))),
        (10, "power_strip", lambda r: [r.uniform(2.3, 3.3), r.uniform(3.7, 4.5), r.uniform(0.78, 0.9)]),
        (8, "fridge_top", lambda r: [r.uniform(3.85, 4.3), r.uniform(4.55, 5.05), r.uniform(1.22, 1.32)]),
        (8, "aircon", lambda r: [r.uniform(2.0, 3.0), W - r.uniform(0.27, 0.33), r.uniform(2.1, 2.4)]),
        (8, "shoe_rack", lambda r: [r.uniform(2.75, 3.45), r.uniform(0.38, 0.42), r.uniform(0.3, 0.85)]),
    ]


def motel_e(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, y0="plasterboard")
    b.box((0.3, 0.0, 0.0), (1.2, 0.04, 2.05), "metal", "door")
    # tiled bathroom box in the corner x in [3.4, 5.2], y in [0, 2.0], wooden door
    b.box((3.35, 0.0, 0.0), (3.45, 0.6, H), "tile", "bath_wall")
    b.box((3.37, 0.6, 0.0), (3.41, 1.4, 2.05), "wood", "bath_door")
    b.box((3.35, 0.6, 2.05), (3.45, 1.4, H), "tile", "bath_wall")
    b.box((3.35, 1.4, 0.0), (3.45, 2.05, H), "tile", "bath_wall")
    b.box((3.45, 1.95, 0.0), (L, 2.05, H), "tile", "bath_wall")
    b.box((L - 0.02, 0.5, 1.0), (L, 1.3, 1.8), "metal", "bath_mirror")
    b.box((L - 0.5, 0.5, 0.0), (L - 0.02, 1.3, 0.85), "tile", "sinks")
    b.box((3.6, 0.15, 0.0), (4.1, 0.65, 0.45), "tile", "toilet")
    b.box((4.9, 1.7, 1.0), (5.0, 1.8, 2.1), "metal", "shower")
    b.box((0.02, 1.4, 0.0), (0.6, 2.6, 2.1), "wood", "wardrobe")
    b.box((0.0, 2.8, 0.3), (0.02, 3.4, 1.9), "metal", "mirror")
    refl.append((0, 0.02, [0.0, 2.8, 0.3], [0.02, 3.4, 1.9], 0.92))
    b.box((2.9, 3.0, 0.0), (5.0, 4.9, 0.55), "wood", "bed")
    b.box((4.6, 2.5, 0.0), (5.15, 2.95, 0.5), "wood", "bedside")
    b.box((4.6, 4.95, 0.0), (5.15, 5.4, 0.5), "wood", "bedside")
    b.box((0.03, 3.7, 1.0), (0.09, 4.9, 1.7), "metal", "tv")
    b.box((0.02, 3.6, 0.0), (0.45, 5.0, 0.55), "wood", "tvcab")
    b.box((0.05, 5.1, 0.0), (0.55, 5.6, 0.85), "metal", "fridge")
    b.box((1.4, W - 0.5, 0.72), (2.6, W - 0.02, 0.76), "wood", "desk_top")
    b.box((1.42, W - 0.48, 0.0), (1.46, W - 0.44, 0.72), "metal", "deskleg")
    b.box((2.54, W - 0.48, 0.0), (2.58, W - 0.44, 0.72), "metal", "deskleg")
    b.box((1.5, W - 0.25, 0.77), (1.62, W - 0.13, 0.95), "metal", "kettle")
    b.box((3.0, W - 0.03, 0.9), (4.8, W, 2.1), "glass", "window")
    b.box((2.95, W - 0.05, 0.85), (4.85, W - 0.02, 0.92), "metal", "winframe")
    b.box((L - 0.25, 3.4, 2.05), (L - 0.02, 4.3, 2.33), "metal", "aircon")
    b.box((1.6, 2.6, H - 0.07), (2.2, 3.2, H - 0.01), "metal", "light")
    ppl.standing(U(1.2, 2.8), U(0.8, 2.4))
    ppl.standing(U(1.0, 2.5), U(3.2, 4.8))
    return [
        (15, "smoke_alarm", lambda r: [r.uniform(0.3, 3.2), r.uniform(0.3, W - 0.3), H - 0.05]),
        (12, "tv_box", lambda r: [r.uniform(0.10, 0.42), r.uniform(3.65, 4.95), r.uniform(0.57, 0.95)]),
        (14, "charger", lambda r: [L - r.uniform(0.07, 0.5), r.choice([2.72, 5.18]) + r.uniform(-0.2, 0.2), r.uniform(0.52, 0.75)]),
        (12, "wall_clock", lambda r: wall_point(r, L, W, 1.7, 2.1, yr=(2.3, W - 0.3))),
        (7, "aircon", lambda r: [L - r.uniform(0.27, 0.34), r.uniform(3.35, 4.35), r.uniform(1.95, 2.3)]),
        (10, "desk", lambda r: [r.uniform(1.7, 2.5), W - r.uniform(0.1, 0.45), r.uniform(0.78, 0.95)]),
        (8, "mirror_edge", lambda r: [0.05, r.choice([2.75, 3.45]) + r.uniform(-0.03, 0.03), r.uniform(0.4, 1.9)]),
        (10, "bath_vent", lambda r: [r.uniform(3.6, 5.0), r.uniform(0.2, 1.8), r.uniform(2.1, 2.42)]),
        (5, "bath_shelf", lambda r: [r.uniform(3.5, 3.6), r.uniform(1.45, 1.9), r.uniform(1.2, 1.6)]),
        (5, "wardrobe_top", lambda r: [r.uniform(0.08, 0.55), r.uniform(1.5, 2.5), r.uniform(2.12, 2.2)]),
        (5, "plant_floor", lambda r: [r.uniform(0.8, 2.6), r.uniform(0.6, 5.0), r.uniform(0.25, 0.5)]),
    ]
