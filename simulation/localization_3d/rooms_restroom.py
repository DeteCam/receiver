"""Public restrooms.  Not a program: used by realistic_rooms.py.

Every function puts the walls, furniture and people of one room into the scene builder `b`.  It returns the
camera candidates as a list of (weight, type, fn(rng) -> xyz).
The order of the random draws is part of the room: changing it moves every camera after it.
"""
from room_parts import shell_mixed


def restroom_d(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="tile", xl="tile", y0="tile", yw="tile", floor="tile")
    b.box((0.2, 0.0, 0.0), (1.1, 0.04, 2.05), "metal", "door")
    b.box((0.0, 1.5, 0.0), (1.6, 1.6, H), "tile", "baffle")
    ys = [1.2 + 0.95 * k for k in range(7)]
    for yk in ys:
        b.box((L - 1.5, yk - 0.012, 0.15), (L, yk + 0.012, 2.0), "chipboard", "stall")
        b.box((L - 1.55, yk - 0.02, 0.0), (L - 1.49, yk + 0.02, 2.05), "metal", "stallpost")
    b.box((L - 1.53, ys[0], 0.15), (L - 1.50, ys[-1], 2.0), "chipboard", "stall_front")
    for yk in ys[:-1]:
        b.box((L - 0.7, yk + 0.25, 0.0), (L - 0.15, yk + 0.7, 0.42), "tile", "toilet")
    b.box((L - 0.10, 1.25, 0.0), (L - 0.02, 6.85, 0.9), "metal", "pipes")
    for k in range(4):
        b.box((0.0, 2.4 + 0.8 * k, 0.4), (0.35, 2.8 + 0.8 * k, 1.1), "tile", "urinal")
    for k in range(5):
        b.box((0.0, 2.3 + 0.8 * k, 0.5), (0.45, 2.32 + 0.8 * k, 1.4), "metal", "urinal_div")
    b.box((1.2, W - 0.55, 0.0), (4.0, W, 0.85), "tile", "sinks")
    b.box((1.2, W - 0.02, 1.0), (4.0, W, 2.0), "metal", "mirror")
    refl.append((1, W - 0.02, [1.2, W - 0.02, 1.0], [4.0, W, 2.0], 0.92))
    b.box((0.02, 6.4, 1.0), (0.2, 6.75, 1.35), "metal", "hand_dryer")
    b.box((4.1, 6.7, 0.0), (4.45, 7.05, 0.6), "metal", "bin")
    b.box((2.0, 3.0, H - 0.05), (2.4, 3.4, H - 0.01), "metal", "vent")
    b.box((2.0, 5.2, H - 0.05), (2.4, 5.6, H - 0.01), "metal", "vent")
    for _ in range(3):
        ppl.standing(U(1.8, 3.6), U(1.9, 6.2))
    st = lambda r: ys[int(r.integers(6))]  # noqa: E731
    return [
        (20, "stall_tp", lambda r: [L - r.uniform(0.9, 1.4), st(r) + r.choice([0.06, 0.89]), r.uniform(0.6, 0.8)]),
        (10, "stall_hook", lambda r: [L - 1.44, st(r) + r.uniform(0.3, 0.65), r.uniform(1.6, 1.8)]),
        (12, "stall_vent", lambda r: [L - r.uniform(0.2, 1.3), r.uniform(1.3, 6.8), H - 0.06]),
        (8, "stall_floor", lambda r: [L - r.uniform(0.12, 0.2), st(r) + r.uniform(0.75, 0.9), r.uniform(0.15, 0.35)]),
        (15, "ceiling_vent", lambda r: [r.uniform(0.3, L - 1.7), r.uniform(0.3, W - 0.3), H - 0.06]),
        (10, "mirror_frame", lambda r: [r.choice([1.12, 4.08]) + r.uniform(-0.03, 0.03), W - 0.06, r.uniform(1.0, 2.05)]),
        (5, "dryer", lambda r: [0.24, r.uniform(6.4, 6.75), r.uniform(1.0, 1.4)]),
        (10, "urinal_top", lambda r: [0.06, r.uniform(2.4, 5.6), r.uniform(1.45, 1.8)]),
        (5, "bin", lambda r: [r.uniform(4.12, 4.43), r.uniform(6.72, 7.03), r.uniform(0.62, 0.7)]),
        (5, "sink_top", lambda r: [r.uniform(1.3, 3.9), W - r.uniform(0.1, 0.5), r.uniform(0.87, 0.95)]),
    ]


def restroom_e(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="tile", xl="tile", y0="tile", yw="tile", floor="tile")
    b.box((0.9, 0.0, 0.0), (1.7, 0.04, 2.05), "metal", "door")
    b.box((1.29, 2.6, 0.15), (1.31, W, 2.0), "metal", "stall")
    b.box((0.0, 2.58, 0.15), (L, 2.62, 2.0), "metal", "stall_front")
    b.box((0.4, 3.7, 0.0), (0.9, 4.3, 0.42), "tile", "toilet")
    b.box((1.7, 3.7, 0.0), (2.2, 4.3, 0.42), "tile", "toilet")
    b.box((L - 0.35, 1.4, 0.4), (L, 1.8, 1.1), "tile", "urinal")
    b.box((0.0, 0.6, 0.0), (0.5, 1.4, 0.85), "tile", "sinks")
    b.box((0.0, 0.6, 1.0), (0.02, 1.4, 1.8), "metal", "mirror")
    refl.append((0, 0.02, [0.0, 0.6, 1.0], [0.02, 1.4, 1.8], 0.92))
    b.box((L - 0.4, 0.2, 1.6), (L - 0.02, 0.6, 2.2), "metal", "heater")
    b.box((0.8, W - 0.02, 1.6), (1.8, W, 2.1), "glass", "window")
    b.box((L - 0.5, 2.0, 0.0), (L - 0.02, 2.5, 1.8), "metal", "cabinets")
    b.box((1.1, 1.4, H - 0.05), (1.5, 1.8, H - 0.01), "metal", "vent")
    ppl.standing(U(0.9, 1.6), U(0.9, 2.2))
    return [
        (20, "stall_tp", lambda r: [r.choice([0.06, 1.24, 1.36, L - 0.06]), r.uniform(3.0, 3.9), r.uniform(0.6, 0.8)]),
        (10, "stall_hook", lambda r: [r.uniform(0.2, 2.4), 2.68, r.uniform(1.6, 1.8)]),
        (10, "stall_floor", lambda r: [r.choice([r.uniform(0.2, 0.35), r.uniform(2.25, 2.4)]), r.uniform(4.2, 4.33), r.uniform(0.15, 0.35)]),
        (20, "ceiling_vent", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 0.3), H - 0.07]),
        (8, "heater", lambda r: [L - r.uniform(0.44, 0.5), r.uniform(0.2, 0.6), r.uniform(1.6, 2.2)]),
        (10, "mirror_frame", lambda r: [0.05, r.choice([0.55, 1.45]) + r.uniform(-0.03, 0.03), r.uniform(1.0, 1.8)]),
        (10, "cabinet_top", lambda r: [L - r.uniform(0.08, 0.45), r.uniform(2.05, 2.45), r.uniform(1.82, 1.9)]),
        (12, "window_sill", lambda r: [r.uniform(0.85, 1.75), W - 0.06, r.uniform(1.5, 1.58)]),
    ]


def restroom_f(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="tile", xl="tile", y0="tile", yw="tile", floor="tile")
    b.box((0.3, 0.0, 0.0), (1.2, 0.04, 2.05), "metal", "door")
    ys = [1.6 + 0.95 * k for k in range(5)]     # four stalls along the xl wall: laminate panels on aluminium posts
    for yk in ys:
        b.box((3.1, yk - 0.012, 0.15), (L, yk + 0.012, 2.0), "chipboard", "stall")
        b.box((3.07, yk - 0.02, 0.0), (3.13, yk + 0.02, 2.05), "metal", "stallpost")
    b.box((3.09, ys[0], 0.15), (3.115, ys[-1], 2.0), "chipboard", "stall_front")
    b.box((3.07, ys[0], 2.0), (3.13, ys[-1], 2.05), "metal", "stall_rail")
    for yk in ys[:-1]:
        b.box((L - 0.7, yk + 0.25, 0.0), (L - 0.15, yk + 0.7, 0.42), "tile", "toilet")
    b.box((0.0, 2.0, 0.0), (0.55, 4.8, 0.85), "tile", "sinks")
    b.box((0.0, 2.0, 1.0), (0.02, 4.8, 2.0), "metal", "mirror")
    refl.append((0, 0.02, [0.0, 2.0, 1.0], [0.02, 4.8, 2.0], 0.92))
    b.box((1.6, 0.02, 1.0), (1.95, 0.2, 1.35), "metal", "hand_dryer")
    b.box((0.05, 1.3, 0.0), (0.4, 1.65, 0.6), "metal", "bin")
    b.box((0.0, 5.6, 0.0), (1.2, 5.68, H), "plasterboard", "closet_wall")
    b.box((1.12, 5.68, 0.0), (1.2, W, H), "plasterboard", "closet_wall")
    b.box((2.0, W - 0.02, 1.7), (3.0, W, 2.2), "glass", "window")
    b.box((1.6, 2.6, H - 0.05), (2.0, 3.0, H - 0.01), "metal", "vent")
    b.box((1.6, 4.6, H - 0.05), (2.0, 5.0, H - 0.01), "metal", "vent")
    for _ in range(2):
        ppl.standing(U(1.2, 2.6), U(1.0, 5.2))
    st = lambda r: ys[int(r.integers(4))]  # noqa: E731
    return [
        (20, "stall_tp", lambda r: [L - r.uniform(0.9, 1.3), st(r) + r.choice([0.06, 0.89]), r.uniform(0.6, 0.8)]),
        (10, "stall_hook", lambda r: [3.17, st(r) + r.uniform(0.3, 0.65), r.uniform(1.6, 1.8)]),
        (12, "stall_vent", lambda r: [L - r.uniform(0.2, 1.3), r.uniform(1.7, 5.3), H - 0.06]),
        (8, "stall_floor", lambda r: [L - r.uniform(0.12, 0.2), st(r) + r.uniform(0.75, 0.9), r.uniform(0.15, 0.35)]),
        (15, "ceiling_vent", lambda r: [r.uniform(0.3, 2.9), r.uniform(0.3, W - 0.3), H - 0.06]),
        (10, "mirror_frame", lambda r: [0.06, r.choice([1.94, 4.86]) + r.uniform(-0.03, 0.03), r.uniform(1.0, 2.05)]),
        (5, "dryer", lambda r: [r.uniform(1.6, 1.95), 0.24, r.uniform(1.0, 1.4)]),
        (10, "sink_top", lambda r: [r.uniform(0.1, 0.5), r.uniform(2.1, 4.7), r.uniform(0.87, 0.95)]),
        (5, "bin", lambda r: [r.uniform(0.07, 0.38), r.uniform(1.32, 1.63), r.uniform(0.62, 0.7)]),
        (5, "window_sill", lambda r: [r.uniform(2.05, 2.95), W - 0.06, r.uniform(1.6, 1.68)]),
    ]


def restroom_g(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, x0="tile", xl="tile", y0="tile", yw="tile", floor="tile")
    b.box((5.2, 0.0, 0.0), (6.1, 0.04, 2.05), "metal", "door")
    xs = [0.6 + 1.0 * k for k in range(6)]          # five metal stalls along the yw wall
    for xk in xs:
        b.box((xk - 0.012, W - 1.5, 0.15), (xk + 0.012, W, 2.0), "metal", "stall")
        b.box((xk - 0.03, W - 1.56, 0.0), (xk + 0.03, W - 1.50, 2.05), "metal", "stallpost")
    for k in (0, 1, 3):                              # doors of stalls 0, 1 and 3 closed; 2 and 4 open
        b.box((xs[k] + 0.03, W - 1.53, 0.15), (xs[k + 1] - 0.03, W - 1.50, 2.0), "metal", "stall_door")
    for k in range(5):
        b.box((xs[k] + 0.25, W - 0.7, 0.0), (xs[k] + 0.75, W - 0.15, 0.42), "tile", "toilet")
    b.box((0.6, W - 0.10, 0.0), (5.6, W - 0.02, 0.9), "metal", "pipes")
    for k in range(3):
        b.box((0.8 + 0.8 * k, 0.0, 0.4), (1.2 + 0.8 * k, 0.35, 1.1), "tile", "urinal")
    for k in range(4):
        b.box((0.7 + 0.8 * k, 0.0, 0.5), (0.72 + 0.8 * k, 0.45, 1.4), "metal", "urinal_div")
    b.box((0.0, 1.0, 0.0), (0.5, 2.8, 0.85), "tile", "sinks")
    b.box((0.0, 1.0, 1.0), (0.02, 2.8, 1.9), "metal", "mirror")
    refl.append((0, 0.02, [0.0, 1.0, 1.0], [0.02, 2.8, 1.9], 0.92))
    b.box((0.02, 0.4, 1.0), (0.2, 0.7, 1.3), "metal", "hand_dryer")
    b.box((0.05, 2.9, 0.0), (0.4, 3.0, 0.6), "metal", "bin")
    b.box((L - 0.5, 1.2, 0.0), (L - 0.02, 1.8, 1.8), "metal", "cabinet")
    b.box((L - 0.02, 2.2, 1.7), (L, 3.0, 2.2), "glass", "window")
    b.box((2.0, 1.4, H - 0.05), (2.4, 1.8, H - 0.01), "metal", "vent")
    b.box((4.2, 1.4, H - 0.05), (4.6, 1.8, H - 0.01), "metal", "vent")
    for _ in range(2):
        ppl.standing(U(1.0, 5.4), U(0.9, 2.6))
    st = lambda r: xs[int(r.integers(5))]  # noqa: E731
    return [
        (20, "stall_tp", lambda r: [st(r) + r.choice([0.05, 0.95]), W - r.uniform(0.3, 1.2), r.uniform(0.6, 0.8)]),
        (10, "stall_hook", lambda r: [st(r) + r.uniform(0.3, 0.7), W - 0.14, r.uniform(1.6, 1.8)]),
        (12, "stall_vent", lambda r: [r.uniform(0.8, 5.4), W - r.uniform(0.2, 1.3), H - 0.06]),
        (8, "stall_floor", lambda r: [st(r) + r.uniform(0.75, 0.9), W - r.uniform(0.14, 0.2), r.uniform(0.15, 0.35)]),
        (14, "ceiling_vent", lambda r: [r.uniform(0.3, L - 0.3), r.uniform(0.3, W - 1.7), H - 0.06]),
        (10, "mirror_frame", lambda r: [0.05, r.choice([0.92, 2.88]) + r.uniform(-0.03, 0.03), r.uniform(1.0, 1.95)]),
        (5, "dryer", lambda r: [0.24, r.uniform(0.4, 0.7), r.uniform(1.0, 1.35)]),
        (8, "urinal_top", lambda r: [r.uniform(0.8, 2.8), 0.06, r.uniform(1.45, 1.8)]),
        (4, "sink_top", lambda r: [r.uniform(0.1, 0.45), r.uniform(1.1, 2.7), r.uniform(0.87, 0.95)]),
        (5, "cabinet_top", lambda r: [L - r.uniform(0.08, 0.45), r.uniform(1.25, 1.75), r.uniform(1.82, 1.9)]),
        (4, "window_sill", lambda r: [L - 0.06, r.uniform(2.25, 2.95), r.uniform(1.6, 1.68)]),
    ]
