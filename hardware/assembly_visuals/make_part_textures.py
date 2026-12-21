"""Cut the flat top face of a bought part out of its seller photo and straighten it, for the 3-D part's top face.

  python3 hardware/assembly_visuals/make_part_textures.py      # web_viewer/images/parts/*.jpg -> web_viewer/images/textures/*_윗면.jpg

The photos in web_viewer/images/parts/ are seller-page photos (not photos of our own parts) and stay as they are.  For each
entry of FACES the four corners of the part's top face are picked in the photo (pixels, in the order top-left, top-right,
bottom-right, bottom-left of the face as the photo shows it) and the face is warped to a rectangle (homography).  Only
photos that look at a flat face almost straight on are used: an oblique photo of a board with tall parts on it (headers,
SMA jacks) smears them over the board, so those parts are drawn as coloured 3-D shapes instead (make_assembly_video.build()).
make_assembly_video.py puts each picture on its part with photo_face(); export_web_viewer_data.py hands the same to the viewer.
To use a photo of our own part: put it in web_viewer/images/parts/, set `src` and `corners` here, run this file, then
make the pictures and the viewer data again.
"""
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "web_viewer", "images", "parts")
OUT = os.path.join(HERE, "web_viewer", "images", "textures")
# out: (photo, corners of the face in the photo (TL, TR, BR, BL), size of the picture in pixels (8 per mm of the face),
# where to take the colour that fills the white left outside the part's rounded corners (in the straightened picture))
FACES = {
    "17_라즈베리파이_CM4_윗면.jpg": ("17_라즈베리파이_CM4.jpg", [(2, 51), (357, 51), (357, 308), (2, 308)], (440, 320), (60, 20)),   # 55 x 40 mm
    "21_보조배터리_20000mAh_윗면.jpg": ("21_보조배터리_20000mAh.jpg", [(94, 44), (243, 74), (249, 325), (96, 294)], (280, 436), None),   # 70 x 109 mm
}


def read(path):
    """cv2.imread() that also takes a path with Korean letters."""
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def main():
    os.makedirs(OUT, exist_ok=True)
    for out, (src, corners, (w, h), fill) in FACES.items():
        img = read(os.path.join(SRC, src))
        m = cv2.getPerspectiveTransform(np.float32(corners), np.float32([(0, 0), (w, 0), (w, h), (0, h)]))
        face = cv2.warpPerspective(img, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if fill is not None:                                # the photo's white background outside the rounded corners
            colour = tuple(int(v) for v in face[fill[1], fill[0]])
            for x, y in ((0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)):
                if face[y, x].min() > 200:
                    cv2.floodFill(face, None, (x, y), colour, loDiff=(45, 45, 45), upDiff=(45, 45, 45),
                                  flags=4 | cv2.FLOODFILL_FIXED_RANGE)
        ok, buf = cv2.imencode(".jpg", face, [cv2.IMWRITE_JPEG_QUALITY, 90])
        buf.tofile(os.path.join(OUT, out))
        print(f"{out}: {w} x {h} px from {src}")


if __name__ == "__main__":
    main()
