"""Parts shared by the room definitions (rooms_*.py): mixed-material shell, ceiling lights, people, wall points.
Not a program."""


def shell_mixed(b, L, W, H, x0="concrete", xl="concrete", y0="concrete", yw="concrete", floor="concrete",
                ceil="ceiling_board", t=0.15):
    b.box((-t, -t, -t), (L + t, W + t, 0.0), floor, "floor")
    b.box((-t, -t, H), (L + t, W + t, H + t), ceil, "ceil")
    b.box((-t, -t, 0.0), (0.0, W + t, H), x0, "wx0")
    b.box((L, -t, 0.0), (L + t, W + t, H), xl, "wxl")
    b.box((0.0, -t, 0.0), (L, 0.0, H), y0, "wy0")
    b.box((0.0, W, 0.0), (L, W + t, H), yw, "wyw")


def lights(b, L, W, H, nx, ny, sx=1.2, sy=0.3):
    """Unmapped metal ceiling light fixtures."""
    for i in range(nx):
        for j in range(ny):
            cx, cy = L * (i + 0.5) / nx, W * (j + 0.5) / ny
            b.box((cx - sx / 2, cy - sy / 2, H - 0.07), (cx + sx / 2, cy + sy / 2, H - 0.01), "metal", "light")


class People:
    """People draws always consume the random stream; boxes are added only when on (keeps cameras identical)."""
    def __init__(self, b, on):
        self.b, self.on = b, on

    def standing(self, x, y, z0=0.0):
        if self.on:
            self.b.add_person_standing(x, y, z0)

    def seated(self, sx, sy, z0=0.0, lean=0.0, facing="y-"):
        if self.on:
            self.b.add_person_seated(sx, sy, z0=z0, lean=lean, facing_axis=facing)


def wall_point(rng, L, W, zlo, zhi, off=0.06, walls=(0, 1, 2, 3), xr=None, yr=None):
    k = int(rng.choice(list(walls)))
    z = rng.uniform(zlo, zhi)
    xr = xr or (0.2, L - 0.2)
    yr = yr or (0.2, W - 0.2)
    return [[off, rng.uniform(*yr), z], [L - off, rng.uniform(*yr), z], [rng.uniform(*xr), off, z],
            [rng.uniform(*xr), W - off, z]][k]
