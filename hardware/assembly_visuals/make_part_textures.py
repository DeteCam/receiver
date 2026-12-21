"""Cut a flat face of a bought part out of its seller photo and straighten it, for that face of the 3-D part.

  python3 hardware/assembly_visuals/make_part_textures.py      # web_viewer/images/parts/*.jpg -> web_viewer/images/textures/*.jpg

The photos in web_viewer/images/parts/ are seller-page photos (not photos of our own parts) and stay as they are.  For each
entry of FACES four corners of the face are picked in the photo (pixels) and the face is warped to a rectangle that has the
proportion of the real part (homography), so a photo taken at an angle comes out straight.  This is right only for what
lies in the plane of the face: a tall part on the board (pin header, SMA jack, screw terminal) is smeared sideways, so a
photo is used only where the tall parts stay outside the face or are hidden by a drawn 3-D shape, and the other boards are
drawn as coloured 3-D shapes (make_assembly_video.build()).  Which way round a picture goes on its part is fixed where it is
put on: photo_face() in make_assembly_video.build(); export_web_viewer_data.py hands the same to the viewer.
To use a photo of our own part: put it in web_viewer/images/parts/, set `src` and `corners` here, run this file, then
make the pictures and the viewer data again.
"""
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "web_viewer", "images", "parts")
OUT = os.path.join(HERE, "web_viewer", "images", "textures")
# out: src = the photo; corners = four points of the face in the photo; size = the picture in pixels (the proportion of the
# real face); to = where the four corners go in the picture (left out: its corners in the order top-left, top-right,
# bottom-right, bottom-left); corner_fill = where to take the colour that fills the white left outside the part's rounded
# corners; cover = [(x0, y0, x1, y1) to paint, (x0, y0, x1, y1) whose middle colour to paint it with]
FACES = {
    # CM4, 55 x 40 mm, the photo looks straight down
    "17_라즈베리파이_CM4_윗면.jpg": dict(src="17_라즈베리파이_CM4.jpg", corners=[(2, 51), (357, 51), (357, 308), (2, 308)],
                                  size=(440, 320), corner_fill=(60, 20)),
    # power bank, 70 x 109 mm
    "21_보조배터리_20000mAh_윗면.jpg": dict(src="21_보조배터리_20000mAh.jpg", corners=[(94, 44), (243, 74), (249, 325), (96, 294)],
                                     size=(280, 436)),
    # ADXL345 board GY-291, 20.4 x 15.8 mm, 16 px per mm.  The photo looks at the board at an angle from the side of the
    # two holes, so the pin header hides the 2.6 mm strip it stands on.  The corners are those of the part of the board that
    # shows: the GND end of the header's foot line, the corner beside the hole at the GND end, the corner beside the hole at
    # the SCL end, the SCL end of the foot line.  In the picture the header edge is at the bottom, GND on the left.  The
    # strip under the header is painted with the board's colour (the drawn header stands on it).
    "13_ADXL345_기울기센서_윗면.jpg": dict(src="13_ADXL345_기울기센서.jpg",
                                    corners=[(229.7, 103.5), (331.0, 195.3), (188.6, 336.4), (84.7, 241.1)], size=(326, 253),
                                    to=[(0, 211), (0, 0), (326, 0), (326, 211)], cover=[((0, 209, 326, 253), (0, 196, 326, 208))]),
    # Wilkinson divider, 65 x 36 mm, the side with the traces.  In the picture the two-port end is on the left and the
    # one-port end on the right; the seller's dimension lines lie outside the board and are cut away.
    "03_윌킨슨_2분배기_선로면.jpg": dict(src="03_윌킨슨_2분배기.jpg", corners=[(55.1, 106.6), (292.7, 101.0), (298.7, 215.8), (55.6, 223.0)],
                                 size=(512, 284)),
}


def read(path):
    """cv2.imread() that also takes a path with Korean letters."""
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def main():
    os.makedirs(OUT, exist_ok=True)
    for out, f in FACES.items():
        w, h = f["size"]
        img = read(os.path.join(SRC, f["src"]))
        to = f.get("to", [(0, 0), (w, 0), (w, h), (0, h)])
        m = cv2.getPerspectiveTransform(np.float32(f["corners"]), np.float32(to))
        face = cv2.warpPerspective(img, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        fill = f.get("corner_fill")
        if fill is not None:                                # the photo's white background outside the rounded corners
            colour = tuple(int(v) for v in face[fill[1], fill[0]])
            for x, y in ((0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)):
                if face[y, x].min() > 200:
                    cv2.floodFill(face, None, (x, y), colour, loDiff=(45, 45, 45), upDiff=(45, 45, 45),
                                  flags=4 | cv2.FLOODFILL_FIXED_RANGE)
        for (x0, y0, x1, y1), (u0, v0, u1, v1) in f.get("cover", []):
            face[y0:y1, x0:x1] = np.median(face[v0:v1, u0:u1].reshape(-1, 3), axis=0)
        ok, buf = cv2.imencode(".jpg", face, [cv2.IMWRITE_JPEG_QUALITY, 90])
        buf.tofile(os.path.join(OUT, out))
        print(f"{out}: {w} x {h} px, {len(buf) / 1000:.0f} kB, from {f['src']}")


if __name__ == "__main__":
    main()
