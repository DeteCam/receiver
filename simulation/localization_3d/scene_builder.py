"""Room builder for Sionna RT 2.2.0: SceneBuilder (boxes grouped by radio material into merged meshes), the materials
and the people model.  localization_3d/realistic_rooms.py builds the 17 + 3 realistic rooms from it; localization_3d/raytrace_rooms.py and
localization_3d/raytrace_dense_spots.py ray-trace them.
STRICT SEPARATION (docs AGENTS.md 5.1, receiver AGENTS.md): this module only builds physical rooms.  It never imports
or calls an estimator.
The first set of plain rooms that used to be defined here (classroom_a, lodging_a, ... and their ray-tracing loop) was
removed on 2026-12-13; commit f446f4a has it.
"""
import os
import numpy as np
import mitsuba as mi  # noqa: F401  (kept: same import order as when the stored scenes were traced)
import sionna.rt as rt

KEEP_PATHS = 80


def _box_vf(lo, hi, v_offset):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    V = np.array([
        [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
        [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ], dtype=np.float64)
    F = np.array([
        [0, 2, 1], [0, 3, 2],
        [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4],
        [1, 2, 6], [1, 6, 5],
        [2, 3, 7], [2, 7, 6],
        [3, 0, 4], [3, 4, 7],
    ], dtype=np.int32) + v_offset
    return V, F


def _write_ply(path, V, F):
    with open(path, "w") as f:
        f.write(
            f"ply\nformat ascii 1.0\nelement vertex {len(V)}\n"
            "property float x\nproperty float y\nproperty float z\n"
            f"element face {len(F)}\nproperty list uchar int vertex_indices\nend_header\n"
        )
        for v in V:
            f.write(f"{v[0]:.5f} {v[1]:.5f} {v[2]:.5f}\n")
        for t in F:
            f.write(f"3 {t[0]} {t[1]} {t[2]}\n")


class SceneBuilder:
    """Groups boxes by radio material into merged PLY meshes for fast Embree/Mitsuba BVH ray tracing."""
    def __init__(self, fc, mesh_dir):
        self.fc = float(fc)
        self.mesh_dir = mesh_dir
        self.scene = rt.load_scene()
        self.scene.frequency = self.fc
        self.by_mat = {}
        self.boxes = []  # (lo, hi, mat, tag)
        self.mats = {}

    def _get_mat(self, key):
        if key in self.mats:
            return self.mats[key]
        if key == "body":
            eps, sig = (52.7, 1.74) if self.fc < 4e9 else (49.3, 4.5)
            m = rt.RadioMaterial(
                name="m_body", thickness=0.20,
                relative_permittivity=eps, conductivity=sig, scattering_coefficient=0.35,
            )
        elif key == "water":
            eps, sig = (78.0, 1.5) if self.fc < 4e9 else (73.0, 5.2)
            m = rt.RadioMaterial(
                name="m_water", thickness=0.40,
                relative_permittivity=eps, conductivity=sig, scattering_coefficient=0.05,
            )
        elif key == "tile":
            m = rt.ITURadioMaterial(
                name="m_tile", itu_type="concrete", thickness=0.20, scattering_coefficient=0.10,
            )
        else:
            sc = dict(concrete=0.25, plasterboard=0.25, wood=0.30, glass=0.05, metal=0.10,
                      ceiling_board=0.30, floorboard=0.25, chipboard=0.30)
            th = dict(concrete=0.20, plasterboard=0.025, wood=0.03, glass=0.006, metal=0.002,
                      ceiling_board=0.02, floorboard=0.03, chipboard=0.02)
            m = rt.ITURadioMaterial(
                name="m_" + key, itu_type=key, thickness=th[key], scattering_coefficient=sc[key],
            )
        self.mats[key] = m
        return m

    def box(self, lo, hi, mat, tag="o"):
        lo_a = np.asarray(lo, dtype=np.float64)
        hi_a = np.asarray(hi, dtype=np.float64)
        if np.any(hi_a <= lo_a + 1e-4):
            return
        self.boxes.append((lo_a, hi_a, mat, tag))
        self.by_mat.setdefault(mat, []).append((lo_a, hi_a))

    def shell(self, L, W, H, wall="concrete", floor="concrete", ceil="ceiling_board", t=0.15):
        self.box((-t, -t, -t), (L + t, W + t, 0.0), floor, "floor")
        self.box((-t, -t, H), (L + t, W + t, H + t), ceil, "ceil")
        self.box((-t, -t, 0.0), (0.0, W + t, H), wall, "wx0")
        self.box((L, -t, 0.0), (L + t, W + t, H), wall, "wxl")
        self.box((0.0, -t, 0.0), (L, 0.0, H), wall, "wy0")
        self.box((0.0, W, 0.0), (L, W + t, H), wall, "wyw")

    def add_person_standing(self, x, y, z0=0.0):
        # Cylinder-like torso + legs + head (ITU/Gabriel human dielectric)
        self.box((x - 0.16, y - 0.10, z0), (x + 0.16, y + 0.10, z0 + 0.85), "body", "legs")
        self.box((x - 0.22, y - 0.12, z0 + 0.86), (x + 0.22, y + 0.12, z0 + 1.48), "body", "torso")
        self.box((x - 0.09, y - 0.09, z0 + 1.50), (x + 0.09, y + 0.09, z0 + 1.72), "body", "head")

    def add_person_seated(self, sx, sy, z0=0.0, lean=0.0, facing_axis="y-"):
        w = 0.21
        if facing_axis == "y-":
            self.box((sx - w, sy - 0.11 - lean, z0 + 0.45), (sx + w, sy + 0.11 - lean, z0 + 1.08), "body", "torso")
            self.box((sx - 0.09, sy - 0.19 - lean, z0 + 1.10), (sx + 0.09, sy + 0.01 - lean, z0 + 1.32), "body", "head")
        else:  # facing x-
            self.box((sx - 0.11 - lean, sy - w, z0 + 0.45), (sx + 0.11 - lean, sy + w, z0 + 1.08), "body", "torso")
            self.box((sx - 0.19 - lean, sy - 0.09, z0 + 1.10), (sx + 0.01 - lean, sy + 0.09, z0 + 1.32), "body", "head")

    def add_desk_metal_legs(self, x0, x1, y0, y1, z0=0.0, h=0.73):
        self.box((x0, y0, z0 + h - 0.03), (x1, y1, z0 + h), "wood", "desk")
        # 2 metal side leg frames (compact geometry, authentic metal scattering)
        self.box((x0 + 0.02, y0 + 0.03, z0), (x0 + 0.05, y1 - 0.03, z0 + h - 0.035), "metal", "deskleg")
        self.box((x1 - 0.05, y0 + 0.03, z0), (x1 - 0.02, y1 - 0.03, z0 + h - 0.035), "metal", "deskleg")

    def finalize(self):
        objs = []
        for mat, box_list in self.by_mat.items():
            Vs, Fs = [], []
            off = 0
            for lo, hi in box_list:
                V, F = _box_vf(lo, hi, off)
                Vs.append(V)
                Fs.append(F)
                off += 8
            V_all = np.vstack(Vs)
            F_all = np.vstack(Fs)
            ply_path = os.path.join(self.mesh_dir, f"grp_{mat}.ply")
            _write_ply(ply_path, V_all, F_all)
            objs.append(rt.SceneObject(fname=ply_path, name=f"obj_{mat}", radio_material=self._get_mat(mat)))
        self.scene.edit(add=objs)
        return self.scene


def _inside_any(p, boxes, margin=0.025):
    for lo, hi, mat, tag in boxes:
        if tag in ("floor", "ceil", "wx0", "wxl", "wy0", "wyw"):
            continue
        if np.all(p >= lo - margin) and np.all(p <= hi + margin):
            return True
    return False
