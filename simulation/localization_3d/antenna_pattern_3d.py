"""NEC2 active-element patterns of a head whose elements are not all in one horizontal plane (the two-tier head and
its nodded poses).  The table's fields are divided by every element's geometric phase (full 3-D element position)
before the bilinear interpolation over direction and multiplied back afterwards, so the phase interpolates smoothly.
The signal synthesiser (synthesize_csi.py) reads the patterns through this class; the estimator has its own copy on the
array backend (grid_estimator.PatX).  load_nec() reads the tables.  Not a program."""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
C0 = 299792458.0


def load_nec():
    """Antenna tables {(layout key, band): fields} of the files named in NEC_FILES (a.npy,b.npy: later files win,
    relative paths start at simulation/).  Default: nec_cab8_2g4_H4.npy, the head in use (XT40W40r)."""
    db = {}
    for f in (os.environ.get("NEC_FILES") or os.path.join(HERE, "nec_cab8_2g4_H4.npy")).split(","):
        f = f if os.path.isabs(f) else os.path.join(os.path.dirname(HERE), f)
        if not os.path.exists(f):
            raise SystemExit(f"antenna table {f} not found: make it with head_antenna_nec2.py and add_front_end_gain.py, "
                             "or name another one in NEC_FILES")
        db.update(np.load(f, allow_pickle=True).item())
    return db


class NEC3DArrayPattern:
    """Interpolator for the switched ring elements (N) and the centre reference of one NEC2 table entry."""
    def __init__(self, pat_dict, fc_hz):
        self.fc = float(fc_hz)
        self.k0 = 2.0 * np.pi * self.fc / C0
        self.n_elem = int(len(pat_dict["eth"]))
        self.xyz = np.asarray(pat_dict["elem_xyz_m"], dtype=np.float64)
        self.xy = self.xyz[:, :2]
        self.ref_dz = float(pat_dict["ref_dz_m"])
        th = np.radians(np.arange(0, 181, 5))
        ph = np.radians(np.arange(0, 360, 5))
        ux = np.sin(th)[None, :] * np.cos(ph)[:, None]
        uy = np.sin(th)[None, :] * np.sin(ph)[:, None]
        uz = np.cos(th)[None, :] * np.ones((72, 1))
        self.eth_env = np.zeros_like(pat_dict["eth"], dtype=np.complex64)
        self.eph_env = np.zeros_like(pat_dict["eph"], dtype=np.complex64)
        for m in range(self.n_elem):
            nom = np.exp(1j * self.k0 * (self.xyz[m, 0] * ux + self.xyz[m, 1] * uy + self.xyz[m, 2] * uz))
            self.eth_env[m] = (pat_dict["eth"][m] / nom).astype(np.complex64)
            self.eph_env[m] = (pat_dict["eph"][m] / nom).astype(np.complex64)
        nom_ref = np.exp(1j * self.k0 * (self.ref_dz * uz))
        self.ref_eth_env = (pat_dict["ref_eth"] / nom_ref).astype(np.complex64)
        self.ref_eph_env = (pat_dict["ref_eph"] / nom_ref).astype(np.complex64)

    @staticmethod
    def _bil(F, th, ph):
        """Bilinear interpolation on (..., 72, 37) grid for arbitrary shaped th, ph (radians)."""
        a = (np.degrees(ph) % 360.0) / 5.0
        i0 = np.floor(a).astype(np.int32) % 72
        fa = a - np.floor(a)
        i1 = (i0 + 1) % 72
        b = np.clip(np.degrees(th) / 5.0, 0.0, 36.0 - 1e-6)
        j0 = np.floor(b).astype(np.int32)
        fb = b - j0
        j1 = j0 + 1
        return (
            (F[..., i0, j0] * (1.0 - fa) + F[..., i1, j0] * fa) * (1.0 - fb)
            + (F[..., i0, j1] * (1.0 - fa) + F[..., i1, j1] * fa) * fb
        )

    def element_responses(self, th, ph, aV=None, aH=None):
        """Ring (N, ...) and reference (...) complex responses at the angles (th, ph).  Without aV, aH: the
        theta-polarised responses; with them: the responses to a wave of polarisation (aV, aH)."""
        th = np.asarray(th, dtype=np.float64)
        ph = np.asarray(ph, dtype=np.float64)
        ux = np.sin(th) * np.cos(ph)
        uy = np.sin(th) * np.sin(ph)
        uz = np.cos(th)
        geo = np.exp(1j * self.k0 * (self.xyz[:, 0:1] * ux.ravel()[None, :] + self.xyz[:, 1:2] * uy.ravel()[None, :]
                                     + self.xyz[:, 2:3] * uz.ravel()[None, :]))
        geo = geo.reshape((self.n_elem,) + th.shape)
        geo_ref = np.exp(1j * self.k0 * (self.ref_dz * uz))
        et = self._bil(self.eth_env, th, ph) * geo
        ep = self._bil(self.eph_env, th, ph) * geo
        rt = self._bil(self.ref_eth_env, th, ph) * geo_ref
        rp = self._bil(self.ref_eph_env, th, ph) * geo_ref
        if aV is None:
            return et, rt
        return et * aV[None, ...] + ep * aH[None, ...], rt * aV + rp * aH


def make_pattern(pat_dict, fc_hz):
    """Pattern object of one table entry (the tables of localization_3d/head_antenna_nec2.py carry the 3-D element positions)."""
    return NEC3DArrayPattern(pat_dict, fc_hz)
