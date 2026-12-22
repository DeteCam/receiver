"""The three exam rooms, and the cheating cameras worn or carried by the examinees.  Not a program: used by
realistic_rooms.py.  exam_s and seminar_g seat one person at every desk; lecture_c leaves every second seat free.

Every function puts the walls, furniture and people of one room into the scene builder `b`.  It returns the
camera positions and their types.
The order of the random draws is part of the room: changing it moves every camera after it.
"""
import numpy as np

from room_parts import lights, shell_mixed


def exam_s(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H)
    b.box((2.7, 0.0, 0.9), (6.3, 0.03, 2.1), "metal", "blackboard")
    refl.append((1, 0.03, [2.7, 0.0, 0.9], [6.3, 0.03, 2.1], 0.90))
    b.box((6.7, 0.02, 1.2), (7.9, 0.08, 1.9), "metal", "tv")
    b.box((0.6, 0.5, 0.0), (1.8, 1.1, 0.75), "wood", "teacher_desk")
    b.box((3.9, 0.7, 0.0), (5.1, 1.2, 1.05), "wood", "podium")
    b.box((0.0, 1.0, 0.9), (0.02, 6.9, 2.3), "glass", "window")
    for yy in (1.0, 2.5, 4.0, 5.5, 6.9):
        b.box((0.0, yy - 0.025, 0.9), (0.04, yy + 0.025, 2.3), "metal", "winframe")
    b.box((0.05, 1.2, 0.1), (0.2, 6.6, 0.7), "metal", "radiator")
    b.box((L - 0.04, 0.4, 0.0), (L, 1.3, 2.1), "metal", "door")
    b.box((L - 0.04, 6.2, 0.0), (L, 7.1, 2.1), "metal", "door")
    b.box((L - 0.02, 1.6, 1.8), (L, 5.9, 2.4), "glass", "window")
    b.box((1.0, W - 0.45, 0.0), (8.0, W - 0.02, 1.2), "metal", "lockers")
    refl.append((1, W - 0.45, [1.0, W - 0.45, 0.0], [8.0, W - 0.02, 1.2], 0.85))
    lights(b, L, W, H, 2, 4)
    b.box((4.0, 3.3, H - 0.25), (4.9, 4.2, H - 0.02), "metal", "ac_cassette")
    ppl.standing(U(1.0, 8.0), U(1.45, 1.6))
    ppl.standing(U(8.3, 8.6), U(2.0, 5.8))
    seats = []
    for ry in np.linspace(2.3, 6.4, 6):
        for cx in (1.5, 3.5, 5.5, 7.5):
            sx, sy = cx + rng.normal(0, 0.04), ry + rng.normal(0, 0.04)
            lean = U(-0.02, 0.09)
            b.add_desk_metal_legs(sx - 0.325, sx + 0.325, sy - 0.62, sy - 0.17)
            ppl.seated(sx, sy, lean=lean, facing="y-")
            seats.append((sx, sy, 0.0, lean))
    cams, types = exam_cams(rng, seats, "y-")
    return cams, types


def lecture_c(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H)
    b.box((0.0, 2.1, 0.9), (0.03, 6.9, 2.1), "metal", "whiteboard")
    refl.append((0, 0.03, [0.0, 2.1, 0.9], [0.03, 6.9, 2.1], 0.90))
    b.box((3.5, 4.3, H - 0.5), (3.9, 4.7, H - 0.2), "metal", "projector")
    b.box((1.0, 6.5, 0.0), (1.6, 7.3, 1.1), "wood", "podium")
    b.box((2.0, W - 0.02, 1.0), (11.0, W, 2.4), "glass", "window")
    for xx in np.arange(2.0, 11.01, 1.5):
        b.box((xx - 0.025, W - 0.04, 1.0), (xx + 0.025, W, 2.4), "metal", "winframe")
    b.box((0.6, 0.0, 0.0), (1.6, 0.04, 2.1), "metal", "door")
    b.box((10.2, 0.0, 0.0), (11.2, 0.04, 2.9), "metal", "door")
    lights(b, L, W, H, 4, 3)
    row_x = [3.0, 4.2, 5.4, 6.6, 7.8, 9.0, 10.2]
    for k in range(2, 7):                     # gentle tiers from the third row on
        b.box((row_x[k] - 0.9, 0.0, 0.0), (L, W, 0.15 * (k - 1)), "concrete", "riser")
    ppl.standing(U(1.2, 2.2), U(2.0, 5.5))
    ppl.standing(U(4.0, 9.5), U(4.35, 4.65))
    seat_y = [1.2, 1.8, 2.4, 3.0, 3.6, 5.1, 5.7, 6.3, 6.9, 7.5]
    seats = []
    for k, rx in enumerate(row_x):
        z0 = 0.15 * (k - 1) if k >= 2 else 0.0
        for j, cy in enumerate(seat_y):
            sx, sy = rx + rng.normal(0, 0.02), cy + rng.normal(0, 0.03)
            lean = U(-0.02, 0.08)
            b.add_desk_metal_legs(rx - 0.62, rx - 0.22, cy - 0.30, cy + 0.30, z0=z0)   # one segment of the long desk
            if j % 2 == 0:                    # one-seat gaps
                ppl.seated(sx, sy, z0=z0, lean=lean, facing="x-")
                seats.append((sx, sy, z0, lean))
    cams, types = exam_cams(rng, seats, "x-")
    return cams, types


def seminar_g(b, ppl, refl, rng, dims):
    L, W, H = dims
    U = lambda a, c: rng.uniform(a, c)  # noqa: E731
    shell_mixed(b, L, W, H, y0="glass")
    # corridor behind the glass wall
    b.box((-0.15, -1.95, -0.15), (L + 0.15, -0.15, 0.0), "concrete", "corr_floor")
    b.box((-0.15, -1.95, H), (L + 0.15, -0.15, H + 0.15), "ceiling_board", "corr_ceil")
    b.box((-0.15, -2.10, 0.0), (L + 0.15, -1.95, H), "concrete", "corr_wall")
    for xx in np.arange(0.0, L + 0.01, 1.2):
        b.box((xx - 0.025, 0.0, 0.0), (xx + 0.025, 0.05, H), "metal", "mullion")
    b.box((0.0, 1.2, 0.9), (0.03, 4.8, 2.1), "metal", "whiteboard")
    refl.append((0, 0.03, [0.0, 1.2, 0.9], [0.03, 4.8, 2.1], 0.90))
    b.box((0.6, 2.4, 0.71), (1.2, 3.6, 0.74), "wood", "teacher_desk")
    b.box((0.5, 4.9, 0.0), (1.1, 5.6, 1.7), "metal", "tvcart")
    b.box((L - 0.02, 1.5, 1.0), (L, 4.5, 2.2), "glass", "window")
    lights(b, L, W, H, 2, 3)
    ppl.standing(U(1.4, 1.7), U(0.8, 2.0))
    seats = []
    for rx in (2.2, 3.5, 4.8, 6.1):
        for cy in (0.9, 1.95, 3.0, 4.05, 5.1):
            sx, sy = rx + rng.normal(0, 0.04), cy + rng.normal(0, 0.04)
            lean = U(-0.02, 0.09)
            b.add_desk_metal_legs(sx - 0.62, sx - 0.17, sy - 0.30, sy + 0.30)
            ppl.seated(sx, sy, lean=lean, facing="x-")
            seats.append((sx, sy, 0.0, lean))
    cams, types = exam_cams(rng, seats, "x-")
    return cams, types


def exam_cams(rng, seats, facing, n=40):
    """Cheating cameras on candidates: chest button, glasses, pencil case, on the desk.  Seats drawn with replacement
    (each camera is evaluated on its own)."""
    cams, types = [], []
    for _ in range(n):
        sx, sy, z0, lean = seats[int(rng.integers(len(seats)))]
        typ = rng.choice(["chest", "chest", "glasses", "pencil_case", "desk"])
        if facing == "y-":
            p = dict(chest=[sx + rng.uniform(-0.05, 0.05), sy - 0.15 - lean, z0 + 0.98],
                     glasses=[sx, sy - 0.22 - lean, z0 + 1.24],
                     pencil_case=[sx + rng.uniform(-0.18, 0.18), sy - 0.40, z0 + 0.77],
                     desk=[sx + rng.uniform(-0.22, 0.22), sy - 0.50, z0 + 0.76])[typ]
        else:
            p = dict(chest=[sx - 0.15 - lean, sy + rng.uniform(-0.05, 0.05), z0 + 0.98],
                     glasses=[sx - 0.22 - lean, sy, z0 + 1.24],
                     pencil_case=[sx - 0.40, sy + rng.uniform(-0.18, 0.18), z0 + 0.77],
                     desk=[sx - 0.50, sy + rng.uniform(-0.20, 0.20), z0 + 0.76])[typ]
        cams.append(p)
        types.append(str(typ))
    return cams, types


def exam_conceal(rng, b, cams, types):
    """Pencil-case cameras sit inside a small case; the others are open (a button or glasses camera looks out)."""
    out = []
    for p, t in zip(cams, types):
        if t == "pencil_case" and rng.uniform() < 0.7:
            p = np.asarray(p)
            b.box(p - np.array([0.09, 0.04, 0.025]), p + np.array([0.09, 0.04, 0.025]), "chipboard", "camcase")
            out.append("case")
        else:
            out.append("open")
    return out
