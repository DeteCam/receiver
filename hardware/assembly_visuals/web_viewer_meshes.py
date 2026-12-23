"""Packs the shapes of the assembly scene for the web viewer (used by export_web_viewer_data.py): every solid is stored once.

A solid is one piece as it was modelled: a screw, one jack, a chip, a printed part.  The same solid at another place (the screws,
the jacks, the fins) is found by its points and stored as a place only.  An item of the scene is a run of places.
  solid: points as uint16 inside its box, point normals in two bytes (octahedral), texture coordinates as uint16 when it carries
         a seller photo, triangles as uint16 or uint32
  place: 24 bytes: number of the solid (uint16), look (uint8, studio.LOOKS), colour (uint8, the palette), turn (quaternion,
         4 x int16), shift (3 x float32, mm)
The seller photos on the flat faces are made as small as the viewer can show them (PX_MM) and go into the data file."""
import base64
import io
import os
import struct

import numpy as np
from PIL import Image

from parts_common import arrays
from studio import LOOKS, ROOM, SOFT_BOXES, TEXTURES

LOOK_NAMES = list(LOOKS)
SAME = 0.004                 # mm: two solids are the same when every point of one lies this close to the other, moved
PX_MM = 9.0                  # pixels of a photo per mm of the face: a close-up in the viewer shows about 9 (720 px high stage)
PX_MIN, PX_MAX, QUALITY = 220, 820, 80


# ---------------------------------------------------------------- the surfaces of an item
def look_of(actor):
    """Name of the look that studio.material() gave an actor."""
    p = actor.GetProperty()
    for name, (metal, rough, _) in LOOKS.items():
        if abs(p.GetMetallic() - metal) < 1e-6 and abs(p.GetRoughness() - rough) < 1e-6:
            return name
    raise SystemExit("an actor of the scene has a look that is not in studio.LOOKS")


def solids_of(it):
    """[(look, points, normals, triangles, colour, texture coordinates or None, picture or None)] of an item of the scene."""
    if it.body is not None:
        out = [(look, p, n, t, c, None, None) for look in LOOK_NAMES for p, n, t, c in it.body.shapes.get(look, [])]
        return out + [("board", p, n, t, (1.0, 1.0, 1.0), uv, pic) for pic, parts in it.body.photos.items() for p, n, t, uv in parts]
    out = [(it.look, *arrays(it.pd), tuple(it.color), None, None)]
    for actor, _ in it.kids:
        out.append((look_of(actor), *arrays(actor.GetMapper().GetInput()), actor.GetProperty().GetColor(), None, None))
    return out


# ---------------------------------------------------------------- one solid at several places
def turn_to(p0, p):
    """Rotation r and shift o with p = p0 @ r.T + o, as well as it can be done."""
    c0, c = p0.mean(0), p.mean(0)
    if np.abs((p - c) - (p0 - c0)).max() < SAME:
        return np.eye(3), c - c0
    u, _, vt = np.linalg.svd((p0 - c0).T @ (p - c))
    r = vt.T @ np.diag([1.0, 1.0, np.sign(np.linalg.det(vt.T @ u.T))]) @ u.T
    return r, c - r @ c0


def quaternion(r):
    """x, y, z, w of a rotation matrix."""
    k = np.array([[r[0, 0] - r[1, 1] - r[2, 2], 0, 0, 0], [r[0, 1] + r[1, 0], r[1, 1] - r[0, 0] - r[2, 2], 0, 0],
                  [r[0, 2] + r[2, 0], r[1, 2] + r[2, 1], r[2, 2] - r[0, 0] - r[1, 1], 0],
                  [r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1], np.trace(r)]]) / 3.0
    return np.linalg.eigh(k)[1][:, -1]                     # (eigh reads the lower half)


def octahedral(n):
    """Unit vectors as two bytes: the sphere folded onto a square; the six axis directions come out exact."""
    n = n / np.maximum(1e-12, np.abs(n).sum(1, keepdims=True))
    xy = n[:, :2].copy()
    low = n[:, 2] < 0
    xy[low] = (1.0 - np.abs(xy[low][:, ::-1])) * np.where(xy[low] >= 0, 1.0, -1.0)
    return np.round((xy * 0.5 + 0.5) * 254.0).astype(np.uint8)


class Pack:
    """The binary part of the data file: solids, places and the palette."""

    def __init__(self):
        self.blob = bytearray()
        self.solids, self.places, self.palette, self.pictures = [], [], [], {}
        self.known = {}                                    # (corners, triangles, picture) -> [(number, corners, mean normal, uv)]
        self.drawn = [0, 0]                                # points and triangles of all places

    def put(self, a, align):
        while len(self.blob) % align:
            self.blob.append(0)
        at = len(self.blob)
        self.blob += np.ascontiguousarray(a).tobytes()
        return at

    def colour(self, c):
        c = [int(x) for x in np.clip(np.round(255.0 * np.asarray(c, float)), 0, 255)]
        if c not in self.palette:
            self.palette.append(c)
        if len(self.palette) > 256:
            raise SystemExit("more than 256 colours in the scene")
        return self.palette.index(c)

    def picture(self, name, p, t, uv):
        """Number of a photo; remembers the largest size (mm) at which a face shows it."""
        e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
        area = np.linalg.norm(np.cross(e1, e2), axis=1).sum()
        d1, d2 = uv[t[:, 1]] - uv[t[:, 0]], uv[t[:, 2]] - uv[t[:, 0]]
        part = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum()       # of the picture's area
        k, mm2 = self.pictures.get(name, (len(self.pictures), 0.0))
        self.pictures[name] = (k, max(mm2, area / max(part, 1e-9)))
        return k

    def solid(self, p, n, t, uv, pic):
        """(number, rotation, shift) of a solid; stored when it is a new one."""
        _, first = np.unique(np.round(p, 5), axis=0, return_index=True)
        first.sort()                                       # its corners once, in their order: the same however its edges were split
        c, look_way, w = p[first], n.mean(0), None if uv is None else uv[first]
        for k, c0, way0, w0 in self.known.setdefault((len(c), len(t), pic), []):
            r, o = turn_to(c0, c)
            if np.abs(c0 @ r.T + o - c).max() < SAME and np.abs(r @ way0 - look_way).max() < 0.1 and (uv is None or np.abs(w - w0).max() < 1e-3):
                return k, r, o
        self.known[len(c), len(t), pic].append((len(self.solids), c, look_way, w))
        self.solids.append(self.store(p, n, t, uv))
        return len(self.solids) - 1, np.eye(3), np.zeros(3)

    def store(self, p, n, t, uv):
        lo, hi = p.min(0), p.max(0)
        size = np.where(hi - lo > 1e-9, hi - lo, 1.0)
        q = np.round((p - lo) / size * 65535.0).astype(np.uint16)
        o = octahedral(n)
        w = None if uv is None else np.round(np.clip(uv, 0.0, 1.0) * 65535.0).astype(np.uint16)
        row = np.column_stack([q, o] + ([] if w is None else [w])).astype(np.uint16)
        _, first, back = np.unique(row, axis=0, return_index=True, return_inverse=True)
        order = np.argsort(first)                          # equal points once, in the order they came
        rank = np.empty(len(order), np.int64)
        rank[order] = np.arange(len(order))
        keep = first[order]
        t = rank[back.ravel()][t]
        t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]        # too small to have an area
        p, n = p[keep], n[keep]
        face = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        turn = np.einsum("ij,ij->i", face, n[t].sum(1)) < 0                              # corners run the way the normals look
        t[turn] = t[turn][:, ::-1]
        wide = len(p) > 65535
        at = [self.put(q[keep], 2), self.put(o[keep], 1), -1 if w is None else self.put(w[keep], 2),
              self.put(t.astype(np.uint32 if wide else np.uint16), 4 if wide else 2)]
        return dict(at=at, nv=len(p), ni=int(t.size), wide=int(wide), lo=[round(float(x), 4) for x in lo], size=[round(float(x), 4) for x in size])

    def item(self, it):
        """[first place, number of places] of an item, and its box."""
        first, lo, hi = len(self.places), np.full(3, 1e9), np.full(3, -1e9)
        for look, p, n, t, c, uv, pic in solids_of(it):
            if not len(t):
                continue
            lo, hi = np.minimum(lo, p.min(0)), np.maximum(hi, p.max(0))
            col = self.colour(c) if pic is None else self.picture(pic, p, t, uv)         # a photo: its number in place of the colour
            k, r, o = self.solid(p, n, t, uv, pic)
            q = np.round(quaternion(r) * 32767.0).astype(int)
            self.places.append(struct.pack("<HBB4h3f", k, LOOK_NAMES.index(look) + (128 if pic is not None else 0), col, *q, *o))
            self.drawn[0] += len(p)
            self.drawn[1] += len(t)
        if len(self.solids) > 65535:
            raise SystemExit("more than 65535 solids in the scene")
        return [first, len(self.places) - first]

    def finish(self):
        """What the data file needs besides the blob."""
        at = self.put(np.frombuffer(b"".join(self.places), np.uint8), 4)
        pics = [pic_data(name, mm2) for name, (_, mm2) in sorted(self.pictures.items(), key=lambda e: e[1][0])]
        rows = [s["at"] + [s["nv"], s["ni"], s["wide"]] + s["lo"] + s["size"] for s in self.solids]
        return dict(solids=rows, places=[at, len(self.places)], palette=self.palette, pics=pics,
                    looks=[[name, *LOOKS[name]] for name in LOOK_NAMES], studio=dict(room=ROOM, boxes=SOFT_BOXES))


def pic_data(name, mm2):
    """A photo as a data URL (so that the page also works when it is opened from the disk), as large as it is needed."""
    im = Image.open(os.path.join(TEXTURES, name)).convert("RGB")
    f = min(1.0, PX_MM * (mm2 / (im.width * im.height)) ** 0.5)          # mm per pixel of the original x pixels per mm wanted
    long = max(im.size)
    f = min(1.0, max(f, PX_MIN / long), PX_MAX / long)
    if f < 0.97:
        im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
