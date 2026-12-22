"""Changing rooms, fitting rooms and one public bath.  Not a program: used by realistic_rooms.py.

Every function puts the walls, furniture and people of one room into the scene builder `b`.  It returns the
camera candidates as a list of (weight, type, fn(rng) -> xyz).
The order of the random draws is part of the room: changing it moves every camera after it.
"""
from room_parts import lights, shell_mixed, wall_point


def fitting_a(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H)
    b.box((0.6, 0.02, 0.0), (5.0, 0.5, 1.85), "metal", "lockers_s")
    refl.append((1, 0.5, [0.6, 0.02, 0.0], [5.0, 0.5, 1.85], 0.85))
    b.box((0.6, W - 0.5, 0.0), (4.2, W - 0.02, 1.85), "metal", "lockers_n")
    b.box((1.5, 2.3, 0.0), (4.3, 3.1, 1.85), "metal", "island_lockers")
    b.box((0.0, 1.2, 0.2), (0.02, 2.6, 2.0), "metal", "full_mirror")
    refl.append((0, 0.02, [0.0, 1.2, 0.2], [0.02, 2.6, 2.0], 0.92))
    b.box((4.6, W - 0.02, 0.9), (6.2, W, 1.9), "metal", "mirror")
    b.box((4.5, W - 0.5, 0.0), (6.3, W, 0.8), "wood", "vanity")
    b.box((4.7, W - 0.4, 0.82), (4.85, W - 0.25, 1.0), "metal", "dryer")
    b.box((5.9, W - 0.4, 0.82), (6.05, W - 0.25, 1.0), "metal", "dryer")
    b.box((5.2, 0.0, 0.0), (5.22, 2.2, 2.0), "glass", "shower_glass")
    b.box((5.2, 2.18, 0.0), (L, 2.22, 2.0), "glass", "shower_glass")
    b.box((L - 0.1, 0.5, 1.0), (L - 0.02, 0.6, 2.1), "metal", "shower")
    b.box((L - 0.1, 1.5, 1.0), (L - 0.02, 1.6, 2.1), "metal", "shower")
    b.box((2.0, 1.2, 0.0), (3.8, 1.6, 0.45), "wood", "bench")
    b.box((2.0, 3.9, 0.0), (3.8, 4.3, 0.45), "wood", "bench")
    b.box((6.3, 3.0, 0.0), (6.7, 3.4, 0.1), "metal", "scale")
    b.box((6.5, 4.4, 0.0), (6.9, 4.8, 1.3), "metal", "fan_dryer")
    lights(b, L, W, H, 3, 2)
    for _ in range(5):
        ppl.standing(U(0.6, 6.4), U(0.8, 4.9))
    rows = [((0.7, 4.9), (0.08, 0.44)), ((0.7, 4.1), (W - 0.44, W - 0.08)), ((1.6, 4.2), (2.36, 3.04))]
    def lock_top(r):
        (xa, xb), (ya, yb) = rows[int(r.integers(3))]
        return [r.uniform(xa, xb), r.uniform(ya, yb), r.uniform(1.87, 1.95)]
    return [
        (25, "locker_top", lock_top),
        (15, "ceiling_vent", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.09]),
        (12, "wall_clock", lambda r: wall_point(r, L, W, 1.95, 2.3)),
        (10, "vanity", lambda r: [r.uniform(4.9, 5.85), W - r.uniform(0.1, 0.45), r.uniform(0.82, 1.0)]),
        (8, "bench_side", lambda r: [r.uniform(1.85, 3.95), r.choice([1.15, 1.65, 3.85, 4.35]), r.uniform(0.1, 0.4)]),
        (8, "mirror_frame", lambda r: [0.05, r.choice([1.15, 2.65]) + r.uniform(-0.03, 0.03), r.uniform(0.3, 2.0)]),
        (10, "shower_shelf", lambda r: [r.uniform(5.4, 6.8), r.uniform(0.15, 2.0), r.uniform(1.2, 1.9)]),
        (5, "fan", lambda r: [r.uniform(6.45, 6.95), r.uniform(4.35, 4.85), r.uniform(1.32, 1.4)]),
        (7, "locker_gap", lambda r: [r.choice([0.55, 5.05]), r.uniform(0.08, 0.45), r.uniform(0.5, 1.5)]),
    ]


def sauna_locker(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H)
    b.box((0.02, 1.0, 0.0), (0.5, 7.0, 1.8), "metal", "lockers")
    refl.append((0, 0.5, [0.02, 1.0, 0.0], [0.5, 7.0, 1.8], 0.85))
    b.box((2.5, 1.5, 0.0), (3.4, 6.5, 1.8), "metal", "island_lockers")
    b.box((5.2, 1.5, 0.0), (6.1, 6.5, 1.8), "metal", "island_lockers")
    b.box((7.0, 0.02, 0.0), (10.5, 0.5, 1.8), "metal", "lockers_s")
    b.box((7.3, 2.5, 0.0), (9.8, 4.5, 0.4), "wood", "platform")
    b.box((7.0, W - 0.55, 0.0), (10.6, W, 0.8), "wood", "vanity")
    b.box((7.0, W - 0.02, 0.9), (10.6, W, 1.9), "metal", "mirror")
    refl.append((1, W - 0.02, [7.0, W - 0.02, 0.9], [10.6, W, 1.9], 0.92))
    b.box((10.3, 5.0, 0.0), (10.95, 5.8, 1.85), "metal", "vending")
    b.box((6.6, 7.0, 0.0), (6.95, 7.4, 0.1), "metal", "scale")
    b.box((0.8, 7.2, 0.0), (2.2, 7.8, 1.0), "wood", "counter")
    b.box((L - 0.08, 2.8, 1.6), (L - 0.02, 4.2, 2.3), "metal", "tv")
    b.box((6.5, 0.6, 0.0), (6.9, 1.0, 1.3), "metal", "fan_dryer")
    b.box((4.0, 7.3, 0.0), (4.4, 7.7, 1.3), "metal", "fan_dryer")
    lights(b, L, W, H, 4, 3)
    for _ in range(8):
        ppl.standing(U(0.8, 10.2), U(0.8, 7.0))
    rows = [((0.08, 0.44), (1.1, 6.9)), ((2.56, 3.34), (1.6, 6.4)), ((5.26, 6.04), (1.6, 6.4)), ((7.1, 10.4), (0.08, 0.44))]
    def lock_top(r):
        (xa, xb), (ya, yb) = rows[int(r.integers(4))]
        return [r.uniform(xa, xb), r.uniform(ya, yb), r.uniform(1.82, 1.9)]
    return [
        (25, "locker_top", lock_top),
        (15, "ceiling_vent", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.09]),
        (10, "wall_clock", lambda r: wall_point(r, L, W, 1.95, 2.4)),
        (10, "vanity", lambda r: [r.uniform(7.1, 10.5), W - r.uniform(0.1, 0.5), r.uniform(0.82, 1.0)]),
        (5, "vending_side", lambda r: [10.24, r.uniform(5.0, 5.8), r.uniform(0.5, 1.8)]),
        (5, "platform_edge", lambda r: [r.choice([7.24, 9.86]), r.uniform(2.5, 4.5), r.uniform(0.1, 0.35)]),
        (5, "tv", lambda r: [L - 0.14, r.uniform(2.75, 4.25), r.uniform(1.5, 2.35)]),
        (5, "fan", lambda r: [r.uniform(6.45, 6.95), r.uniform(0.55, 1.05), r.uniform(1.32, 1.4)]),
        (5, "counter", lambda r: [r.uniform(0.9, 2.1), r.uniform(7.25, 7.75), r.uniform(1.02, 1.15)]),
        (15, "locker_gap", lambda r: [r.choice([2.56, 3.34, 5.26, 6.04]), r.choice([1.44, 6.56]), r.uniform(0.5, 1.7)]),
    ]


def pool_locker(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, floor="tile")
    b.box((0.02, 0.8, 0.0), (0.5, 5.4, 1.8), "metal", "lockers")
    refl.append((0, 0.5, [0.02, 0.8, 0.0], [0.5, 5.4, 1.8], 0.85))
    b.box((3.0, 1.2, 0.0), (3.9, 5.0, 1.8), "metal", "island_lockers")
    b.box((4.6, W - 0.5, 0.0), (8.0, W - 0.02, 1.8), "metal", "lockers_n")
    b.box((1.4, 1.5, 0.42), (2.0, 4.5, 0.46), "wood", "bench")
    b.box((5.2, 2.0, 0.42), (5.8, 4.4, 0.46), "wood", "bench")
    b.box((L - 0.55, 0.8, 0.0), (L, 3.4, 0.8), "wood", "vanity")
    b.box((L - 0.02, 0.8, 0.9), (L, 3.4, 1.9), "metal", "mirror")
    refl.append((0, L - 0.02, [L - 0.02, 0.8, 0.9], [L, 3.4, 1.9], 0.92))
    b.box((7.2, 3.8, 0.0), (L, 3.9, H), "tile", "shower_baffle")
    b.box((6.6, 0.1, 0.0), (7.1, 0.6, 0.9), "metal", "spin_dryer")
    b.box((4.6, 0.05, 0.0), (5.0, 0.45, 1.2), "metal", "dispenser")
    b.box((1.0, 0.0, 0.0), (1.9, 0.04, 2.05), "metal", "door")
    lights(b, L, W, H, 3, 2)
    for _ in range(6):
        ppl.standing(U(0.8, 7.8), U(0.6, 5.4))
    rows = [((0.08, 0.44), (0.9, 5.3)), ((3.06, 3.84), (1.3, 4.9)), ((4.7, 7.9), (W - 0.44, W - 0.08))]
    def lock_top(r):
        (xa, xb), (ya, yb) = rows[int(r.integers(3))]
        return [r.uniform(xa, xb), r.uniform(ya, yb), r.uniform(1.82, 1.9)]
    return [
        (25, "locker_top", lock_top),
        (15, "ceiling_vent", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.09]),
        (10, "wall_clock", lambda r: wall_point(r, L, W, 1.95, 2.3)),
        (10, "vanity", lambda r: [L - r.uniform(0.1, 0.5), r.uniform(0.9, 3.3), r.uniform(0.82, 1.0)]),
        (6, "dispenser_top", lambda r: [r.uniform(4.62, 4.98), r.uniform(0.08, 0.42), r.uniform(1.22, 1.3)]),
        (6, "dryer_top", lambda r: [r.uniform(6.65, 7.05), r.uniform(0.15, 0.55), r.uniform(0.92, 1.0)]),
        (8, "bench_under", lambda r: [r.choice([r.uniform(1.45, 1.95), r.uniform(5.25, 5.75)]), r.uniform(2.1, 4.3), r.uniform(0.3, 0.39)]),
        (15, "locker_gap", lambda r: [r.choice([2.96, 3.94]), r.choice([1.14, 5.06]), r.uniform(0.5, 1.7)]),
        (5, "baffle_top", lambda r: [r.uniform(7.3, 8.3), r.choice([3.74, 3.96]), r.uniform(1.9, 2.3)]),
    ]


def fitting_b(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="plasterboard", xl="plasterboard", yw="plasterboard")
    xs = [0.8, 2.0, 3.2, 4.4]                   # three booths along the yw wall, wooden partitions
    for xk in xs:
        b.box((xk - 0.015, 2.7, 0.1), (xk + 0.015, W, 2.1), "chipboard", "booth_wall")
    b.box((0.8, 2.69, 2.05), (4.4, 2.73, 2.1), "wood", "booth_header")
    b.box((0.82, 2.70, 0.1), (1.98, 2.73, 2.05), "chipboard", "booth_door")    # booths 1 and 3 closed, booth 2 open
    b.box((3.22, 2.70, 0.1), (4.38, 2.73, 2.05), "chipboard", "booth_door")
    for k in range(3):
        xc = xs[k] + 0.6
        b.box((xc - 0.35, W - 0.02, 0.3), (xc + 0.35, W, 1.9), "metal", "booth_mirror")
        refl.append((1, W - 0.02, [xc - 0.35, W - 0.02, 0.3], [xc + 0.35, W, 1.9], 0.92))
        b.box((xs[k] + 0.08, 3.5, 0.40), (xs[k] + 0.43, 3.85, 0.44), "wood", "stool")
    b.box((1.5, 0.9, 0.42), (3.5, 1.3, 0.46), "wood", "bench")
    b.box((4.3, 0.4, 1.60), (4.9, 1.9, 1.63), "metal", "rack_bar")
    for py in (0.4, 1.86):
        b.box((4.58, py, 0.0), (4.62, py + 0.04, 1.6), "metal", "rack_post")
    b.box((0.0, 1.0, 0.2), (0.02, 1.8, 2.0), "metal", "mirror")
    refl.append((0, 0.02, [0.0, 1.0, 0.2], [0.02, 1.8, 2.0], 0.92))
    b.box((0.1, 0.05, 0.0), (1.2, 0.5, 0.95), "wood", "counter")
    b.box((2.0, 0.0, 0.0), (2.9, 0.04, 2.05), "wood", "door")
    lights(b, L, W, H, 2, 2, sx=0.6, sy=0.6)
    b.box((2.4, 3.2, H - 0.05), (2.8, 3.6, H - 0.01), "metal", "vent")
    for _ in range(2):
        ppl.standing(U(1.0, 4.0), U(0.6, 2.4))
    bk = lambda r: xs[int(r.integers(3))]  # noqa: E731
    return [
        (16, "booth_hook", lambda r: [bk(r) + r.choice([0.05, 1.15]), r.uniform(3.0, 3.8), r.uniform(1.5, 1.9)]),
        (10, "booth_mirror_edge", lambda r: [bk(r) + 0.6 + r.choice([-0.39, 0.39]), W - 0.05, r.uniform(0.4, 1.9)]),
        (8, "booth_stool", lambda r: [bk(r) + r.uniform(0.1, 0.4), r.uniform(3.52, 3.83), r.uniform(0.28, 0.37)]),
        (10, "booth_ceiling", lambda r: [r.uniform(0.9, 4.3), r.uniform(2.9, 3.8), H - 0.06]),
        (12, "ceiling", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, 2.5), H - 0.09]),
        (8, "rack", lambda r: [r.uniform(4.35, 4.85), r.uniform(0.5, 1.8), r.uniform(1.65, 1.75)]),
        (8, "counter", lambda r: [r.uniform(0.2, 1.1), r.uniform(0.1, 0.45), r.uniform(0.97, 1.1)]),
        (8, "wall_clock", lambda r: wall_point(r, L, W, 1.9, 2.3, walls=(1, 2), xr=(3.1, 4.6), yr=(0.3, 2.5))),
        (10, "outlet", lambda r: wall_point(r, L, W, 0.25, 0.45, walls=(0, 1), yr=(0.3, 2.5))),
        (10, "header", lambda r: [r.uniform(0.9, 4.3), 2.66, r.uniform(1.95, 2.1)]),
    ]


def locker_h(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H)
    b.box((1.2, 0.02, 0.0), (7.5, 0.5, 1.85), "metal", "lockers_s")
    refl.append((1, 0.5, [1.2, 0.02, 0.0], [7.5, 0.5, 1.85], 0.85))
    b.box((0.6, W - 0.5, 0.0), (5.0, W - 0.02, 1.85), "metal", "lockers_n")
    b.box((2.2, 2.3, 0.0), (5.2, 3.2, 1.85), "metal", "island_lockers")
    b.box((6.4, 2.0, 0.0), (7.3, 4.0, 1.85), "metal", "island_lockers")
    b.box((2.4, 1.2, 0.0), (5.0, 1.6, 0.45), "wood", "bench")
    b.box((2.4, 3.9, 0.0), (5.0, 4.3, 0.45), "wood", "bench")
    b.box((5.6, W - 0.5, 0.0), (8.4, W, 0.8), "wood", "vanity")
    b.box((5.6, W - 0.02, 0.9), (8.4, W, 1.9), "metal", "mirror")
    refl.append((1, W - 0.02, [5.6, W - 0.02, 0.9], [8.4, W, 1.9], 0.92))
    b.box((5.9, W - 0.4, 0.82), (6.05, W - 0.25, 1.0), "metal", "dryer")
    b.box((8.0, W - 0.4, 0.82), (8.15, W - 0.25, 1.0), "metal", "dryer")
    b.box((0.0, 2.0, 0.2), (0.02, 3.2, 2.0), "metal", "full_mirror")
    refl.append((0, 0.02, [0.0, 2.0, 0.2], [0.02, 3.2, 2.0], 0.92))
    b.box((L - 0.04, 0.6, 0.0), (L, 1.5, 2.05), "metal", "door")
    b.box((8.0, 0.05, 0.0), (8.9, 0.4, 1.1), "wood", "shoe_rack")
    b.box((8.5, 4.6, 0.0), (8.95, 5.1, 1.5), "metal", "dispenser")
    b.box((0.3, 0.3, 0.0), (0.7, 0.7, 1.3), "metal", "fan_dryer")
    b.box((7.8, 2.6, 0.0), (8.2, 3.0, 0.1), "metal", "scale")
    b.box((4.0, 4.6, H - 0.25), (4.9, 5.4, H - 0.02), "metal", "ac_cassette")
    lights(b, L, W, H, 3, 2)
    for _ in range(6):
        ppl.standing(U(0.8, 8.4), U(0.8, 5.2))
    rows = [((1.3, 7.4), (0.08, 0.44)), ((0.7, 4.9), (W - 0.44, W - 0.08)), ((2.3, 5.1), (2.36, 3.14)),
            ((6.46, 7.24), (2.1, 3.9))]

    def lock_top(r):
        (xa, xb), (ya, yb) = rows[int(r.integers(4))]
        return [r.uniform(xa, xb), r.uniform(ya, yb), r.uniform(1.87, 1.95)]
    return [
        (25, "locker_top", lock_top),
        (14, "ceiling_vent", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.09]),
        (10, "wall_clock", lambda r: wall_point(r, L, W, 1.95, 2.4)),
        (10, "vanity", lambda r: [r.uniform(5.7, 8.3), W - r.uniform(0.1, 0.45), r.uniform(0.82, 1.0)]),
        (8, "bench_side", lambda r: [r.uniform(2.3, 5.1), r.choice([1.15, 1.65, 3.85, 4.35]), r.uniform(0.1, 0.4)]),
        (8, "mirror_frame", lambda r: [0.05, r.choice([1.95, 3.25]) + r.uniform(-0.03, 0.03), r.uniform(0.3, 2.0)]),
        (5, "fan", lambda r: [r.uniform(0.32, 0.68), r.uniform(0.32, 0.68), r.uniform(1.32, 1.4)]),
        (10, "locker_gap", lambda r: [r.choice([2.16, 5.24]), r.choice([2.36, 3.14]), r.uniform(0.5, 1.7)]),
        (5, "shoe_rack", lambda r: [r.uniform(8.05, 8.85), r.uniform(0.08, 0.37), r.uniform(1.12, 1.2)]),
        (5, "dispenser_top", lambda r: [r.uniform(8.55, 8.9), r.uniform(4.65, 5.05), r.uniform(1.52, 1.6)]),
    ]


def bathhouse_h(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    # public bath: tiled everywhere, two tubs of water, a low island wall with mirrors and taps on both sides,
    # a wooden sauna box with a glass door, standing showers along the far wall
    shell_mixed(b, L, W, H, x0="tile", xl="tile", y0="tile", yw="tile", floor="tile", ceil="plasterboard")
    b.box((3.6, 0.0, 0.0), (4.5, 0.04, 2.05), "metal", "door")
    b.box((5.5, 4.4, 0.0), (8.6, 6.6, 0.50), "water", "hot_tub")
    b.box((5.4, 4.3, 0.0), (5.5, 6.7, 0.60), "tile", "tub_rim")
    b.box((5.5, 4.3, 0.0), (8.7, 4.4, 0.60), "tile", "tub_rim")
    b.box((8.6, 4.4, 0.0), (8.7, 6.7, 0.60), "tile", "tub_rim")
    b.box((5.5, 0.4, 0.0), (7.4, 2.0, 0.50), "water", "cold_tub")
    b.box((5.4, 0.3, 0.0), (7.5, 0.4, 0.60), "tile", "tub_rim")
    b.box((5.4, 2.0, 0.0), (7.5, 2.1, 0.60), "tile", "tub_rim")
    b.box((5.4, 0.4, 0.0), (5.5, 2.0, 0.60), "tile", "tub_rim")
    b.box((7.4, 0.4, 0.0), (7.5, 2.0, 0.60), "tile", "tub_rim")
    # seated shower stations along the x0 wall: shelf, mirror strip, taps
    b.box((0.02, 0.8, 0.45), (0.25, 6.2, 0.50), "tile", "shower_shelf")
    b.box((0.0, 0.8, 0.55), (0.02, 6.2, 1.50), "metal", "mirror")
    refl.append((0, 0.02, [0.0, 0.8, 0.55], [0.02, 6.2, 1.50], 0.92))
    for k in range(6):
        b.box((0.03, 1.2 + 0.9 * k, 0.55), (0.12, 1.26 + 0.9 * k, 1.05), "metal", "tap")
    # island wall with stations on both sides
    b.box((2.6, 1.2, 0.0), (2.75, 5.2, 1.30), "tile", "island")
    b.box((2.58, 1.3, 0.55), (2.60, 5.1, 1.25), "metal", "island_mirror")
    b.box((2.75, 1.3, 0.55), (2.77, 5.1, 1.25), "metal", "island_mirror")
    for k in range(4):
        b.box((2.50, 1.7 + 0.9 * k, 0.55), (2.58, 1.76 + 0.9 * k, 1.0), "metal", "tap")
        b.box((2.77, 1.7 + 0.9 * k, 0.55), (2.85, 1.76 + 0.9 * k, 1.0), "metal", "tap")
    # sauna box (hollow): three wooden walls + glass front with a wooden frame, roof, bench
    b.box((7.0, 2.6, 0.0), (9.0, 2.65, 2.2), "wood", "sauna_wall")
    b.box((7.0, 3.95, 0.0), (9.0, 4.0, 2.2), "wood", "sauna_wall")
    b.box((7.0, 2.65, 0.0), (7.05, 3.0, 2.2), "wood", "sauna_wall")
    b.box((7.0, 3.6, 0.0), (7.05, 3.95, 2.2), "wood", "sauna_wall")
    b.box((7.01, 3.0, 0.0), (7.02, 3.6, 2.0), "glass", "sauna_door")
    b.box((7.0, 3.0, 2.0), (7.05, 3.6, 2.2), "wood", "sauna_wall")
    b.box((7.0, 2.6, 2.2), (9.0, 4.0, 2.25), "wood", "sauna_roof")
    b.box((8.3, 2.7, 0.0), (8.95, 3.9, 0.45), "wood", "sauna_bench")
    b.box((7.2, 2.7, 0.0), (7.5, 2.95, 0.5), "metal", "sauna_heater")
    # standing showers along the far wall
    for k in range(5):
        xs_ = 0.8 + 0.9 * k
        b.box((xs_ - 0.03, W - 0.12, 1.0), (xs_ + 0.03, W - 0.02, 2.15), "metal", "shower")
    b.box((4.8, 0.3, 0.0), (5.2, 0.9, 0.9), "chipboard", "basins")
    b.box((1.2, 0.05, 1.5), (2.6, 0.3, 1.55), "metal", "towel_rail")
    b.box((2.0, 3.0, H - 0.05), (2.4, 3.4, H - 0.01), "metal", "vent")
    b.box((6.0, 3.2, H - 0.05), (6.4, 3.6, H - 0.01), "metal", "vent")
    lights(b, L, W, H, 3, 2)
    for _ in range(6):
        ppl.standing(U(0.9, 5.0), U(0.6, 6.4))
    return [
        (15, "ceiling_vent", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.09]),
        (14, "shower_shelf", lambda r: [r.uniform(0.05, 0.22), r.uniform(0.9, 6.1), r.uniform(0.52, 0.60)]),
        (8, "mirror_frame", lambda r: [0.05, r.choice([0.75, 6.25]) + r.uniform(-0.03, 0.03), r.uniform(0.6, 1.5)]),
        (12, "island_top", lambda r: [r.uniform(2.62, 2.73), r.uniform(1.3, 5.1), r.uniform(1.32, 1.40)]),
        (10, "sauna_in", lambda r: [r.uniform(7.15, 8.9), r.choice([2.70, 3.90]), r.uniform(1.6, 2.1)]),
        (6, "sauna_bench", lambda r: [r.uniform(8.35, 8.9), r.uniform(2.75, 3.85), r.uniform(0.47, 0.55)]),
        (10, "wall_clock", lambda r: wall_point(r, L, W, 2.0, 2.6)),
        (8, "shower_head", lambda r: [0.8 + 0.9 * int(r.integers(5)) + r.uniform(-0.03, 0.03), W - 0.16, r.uniform(1.9, 2.2)]),
        (7, "tub_rim", lambda r: [r.uniform(5.42, 5.48), r.uniform(4.4, 6.6), r.uniform(0.62, 0.70)]),
        (5, "basins", lambda r: [r.uniform(4.85, 5.15), r.uniform(0.35, 0.85), r.uniform(0.92, 1.0)]),
        (5, "towel_rail", lambda r: [r.uniform(1.3, 2.5), r.uniform(0.08, 0.27), r.uniform(1.57, 1.65)]),
    ]
