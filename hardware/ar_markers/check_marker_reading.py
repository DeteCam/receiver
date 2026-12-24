"""How well can a phone read the heading of the receiver from its two paper markers?  A calculation, not a measurement.

  python3 hardware/ar_markers/check_marker_reading.py                  the table in the app plan, about a minute
  python3 hardware/ar_markers/check_marker_reading.py --refine none    with OpenCV's settings as they come

It draws photos of the front face the way a phone takes them (23 mm lens, looking down at the receiver, a little out
of focus, a shaking hand, noise), finds the markers with OpenCV's own detector, works the pose out of the eight
corners and compares the heading with the true one.  Left out: lens distortion, curled paper, glare, and the drift of
the phone's own tracking.  Expect a real phone to do worse."""
import argparse
import json
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DISTANCES_M, HEADINGS_DEG = (0.3, 0.5, 0.7, 1.0), (0, 15, 30, 45)
LENS_MM = 23.0                  # the main camera of a phone, as on 36 mm film
SHAKE_PX = {640: 0.5, 1280: 1.0, 1920: 1.5}         # length of the streak: the same movement of the hand
BLUR_PX, NOISE, FOCAL_ERROR = 0.6, 3.0, 0.004       # out of focus (sigma), grey levels, the phone's own lens value
TEXTURE = 24.0                  # pixels per mm in the drawing of the front face
FINE = 4                        # a photo is drawn this much finer, then averaged down to its pixels
VIEW = np.diag([1.0, -1.0, -1.0])       # face (x right, y up, z to the viewer) -> camera (x right, y down, z ahead)

REFINE = {                      # method, window as a share of one marker cell, largest window in pixels
    "none": None,
    "default": (cv2.aruco.CORNER_REFINE_SUBPIX, 0.3, 5),        # refinement on, OpenCV's own window
    "wide": (cv2.aruco.CORNER_REFINE_SUBPIX, 0.7, 10),          # what the app should use
}


def front_face():
    """Drawing of the front face, the matrix from mm on the face to its pixels, and the corners of the markers by ID."""
    with open(os.path.join(HERE, "ar_marker_layout.json"), encoding="utf-8") as f:
        layout = json.load(f)
    size, card = layout["marker_length_mm"], layout["card_mm"]
    middle = np.mean([m["centre_mm"][1] for m in layout["markers"]])
    places = {m["id"]: m["centre_mm"][1] - middle for m in layout["markers"]}        # seen from the room, +y is right
    width, height = 2 * max(places.values()) + card + 20, card + 20
    face = np.full((int(height * TEXTURE), int(width * TEXTURE)), 120, np.uint8)
    dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, layout["dictionary"]))
    corners = {}
    for marker, x in places.items():
        for side, picture in ((card, None), (size, dictionary)):
            n = int(round(side * TEXTURE))
            left, top = (int(round((v - side / 2) * TEXTURE)) for v in (x + width / 2, height / 2))
            ink = 215 if picture is None else np.where(cv2.aruco.generateImageMarker(picture, marker, n) > 0, 215, 35)
            face[top:top + n, left:left + n] = ink
        s = size / 2
        corners[marker] = np.array([[x - s, s, 0], [x + s, s, 0], [x + s, -s, 0], [x - s, -s, 0]])
    to_pixels = np.array([[TEXTURE, 0, width / 2 * TEXTURE], [0, -TEXTURE, height / 2 * TEXTURE], [0, 0, 1.0]])
    return face, to_pixels, corners


def rotation(heading, pitch, roll):
    ch, sh, cp, sp, cr, sr = (f(np.radians(a)) for a in (heading, pitch, roll) for f in (np.cos, np.sin))
    turn = np.array([[ch, 0, sh], [0, 1, 0], [-sh, 0, ch]])
    nod = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    lean = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return lean @ nod @ turn


def photo(face, to_pixels, camera, pose, place, shake, rng):
    """The part of the photo with the receiver in it, and where its first pixel is in the whole photo."""
    whole = camera @ np.column_stack([pose[:, 0], pose[:, 1], place]) @ np.linalg.inv(to_pixels)
    h, w = face.shape
    edge = cv2.perspectiveTransform(np.array([[[0, 0], [w, 0], [w, h], [0, h]]], float), whole)[0]
    first = np.floor(edge.min(0)) - 12
    size = np.ceil(edge.max(0)).astype(int) + 12 - first.astype(int)
    shift = (FINE - 1) / 2 - FINE * first
    fine = np.array([[FINE, 0, shift[0]], [0, FINE, shift[1]], [0, 0, 1.0]])
    big = cv2.warpPerspective(face, fine @ whole, tuple(int(v) for v in size * FINE), borderValue=90)
    n = max(1, int(round(shake * FINE)))
    way = rng.uniform(0, np.pi)
    half = n / 2 * np.array([np.cos(way), np.sin(way)])
    streak = np.zeros((2 * n + 1, 2 * n + 1), np.float32)
    cv2.line(streak, *(tuple(int(round(v)) for v in n + s * half) for s in (-1, 1)), 1.0)
    big = cv2.GaussianBlur(cv2.filter2D(big, -1, streak / streak.sum()), (0, 0), BLUR_PX * FINE)
    small = cv2.resize(big, tuple(int(v) for v in size), interpolation=cv2.INTER_AREA).astype(np.float32)
    return np.clip(small + rng.normal(0, NOISE, small.shape), 0, 255).astype(np.uint8), first


def detector(refine):
    p = cv2.aruco.DetectorParameters()
    p.minMarkerPerimeterRate = 0.01             # small markers in a big photo
    if REFINE[refine]:
        p.cornerRefinementMethod, p.relativeCornerRefinmentWinSize, p.cornerRefinementWinSize = REFINE[refine]
    return cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), p)


def heading_of(seen, corners, camera):
    """Heading in degrees from the corners in the photo: the better of the two poses of a flat target, made exact."""
    seen, corners = seen.astype(np.float64), corners.astype(np.float64)
    turns, moves = cv2.solvePnPGeneric(corners, seen, camera, None, flags=cv2.SOLVEPNP_IPPE)[1:3]
    turn, _ = cv2.solvePnPRefineLM(corners, seen, camera, None, turns[0], moves[0])
    face = VIEW @ cv2.Rodrigues(turn)[0]
    return np.degrees(np.arctan2(-face[2, 0], face[2, 2]))


def errors(width, distance, heading, photos, find, drawn):
    """Errors of the heading in degrees, one for every photo in which both markers were read."""
    face, to_pixels, corners = drawn
    rng = np.random.default_rng([width, int(distance * 1000), heading])
    focal, out = width * LENS_MM / 36, []
    for _ in range(photos):
        true = heading + rng.uniform(-4, 4)
        pose = VIEW @ rotation(true, rng.normal(-25, 8), rng.normal(0, 4))
        aside = rng.uniform(-0.15, 0.15, 2) * (width / 2, width * 9 / 32) / focal       # not quite in the middle
        camera = np.array([[focal, 0, width / 2], [0, focal, width * 9 / 32], [0, 0, 1.0]])
        place = np.append(aside, 1.0) * distance * 1000
        picture, first = photo(face, to_pixels, camera, pose, place, SHAKE_PX[width], rng)
        quads, ids = find.detectMarkers(picture)[:2]
        read = {} if ids is None else dict(zip(ids.ravel().tolist(), quads))
        if not set(corners) <= set(read):
            continue
        camera[[0, 1], [0, 1]] *= 1 + rng.normal(0, FOCAL_ERROR)
        seen = np.concatenate([read[m][0] for m in corners]) + first
        out.append(heading_of(seen, np.concatenate(list(corners.values())), camera) - true)
    return np.array(out)


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("--refine", choices=REFINE, default="wide")
    ask.add_argument("--width", type=int, choices=SHAKE_PX, nargs="+", default=list(SHAKE_PX))
    ask.add_argument("--photos", type=int, default=40, help="photos for every distance and heading")
    a = ask.parse_args()
    drawn, find = front_face(), detector(a.refine)
    print(f"refine {a.refine}: heading error (degrees, rms) and photos read, the worst of {HEADINGS_DEG} degrees")
    for width in a.width:
        cells = []
        for distance in DISTANCES_M:
            tries = [errors(width, distance, h, a.photos, find, drawn) for h in HEADINGS_DEG]
            read = min(len(e) for e in tries) / a.photos
            worst = max((np.sqrt(np.mean(e ** 2)) for e in tries if len(e)), default=np.nan)
            cells.append(f"{distance} m: {worst:4.1f} ({read:4.0%})")
        print(f"photo {width:4d} px wide   " + "   ".join(cells), flush=True)


if __name__ == "__main__":
    main()
