"""Cut the flat faces of the bought parts out of their seller photos and straighten them, for the faces of the 3-D parts.

  python3 hardware/assembly_visuals/make_part_textures.py PHOTOS     # -> web_viewer/images/textures/*.jpg
  python3 hardware/assembly_visuals/make_part_textures.py            # only the pictures made from web_viewer/images/parts/

All photos are pictures of the product pages of the parts (the links are in the purchase list of the docs repository), not
photos of our own parts.  The small ones (360 px) are in web_viewer/images/parts/.  The large ones are not kept in the
repository; PHOTOS is the folder they were saved to, one sub-folder per part (02_sp16t, 03_wilkinson, ...), and `src` gives
the sub-folder and the picture's place on the page ("02_sp16t/11" = 11th picture).
For each entry of FACES four corners of the face are picked in the photo (pixels) and the face is warped to a rectangle that
has the proportion of the real part (homography), so a photo taken at an angle comes out straight.  This is right only for
what lies in the plane of the face: a tall part on the board (pin header, socket) is smeared sideways.  Such places are
painted over (`touch`) and the tall part stands on the board as a 3-D shape (bought_parts.py), which also says which way
round each picture goes on its part.
To use a photo of our own part: put it in web_viewer/images/parts/, set `src` and `corners` here, run this file, then make
the pictures and the viewer data again.
"""
import glob
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "web_viewer", "images", "parts")
OUT = os.path.join(HERE, "web_viewer", "images", "textures")
# out: src = the photo; corners = four points of the face in the photo; size = the picture in pixels (the proportion of the
# real face); to = where the four corners go in the picture (left out: its corners in the order top-left, top-right,
# bottom-right, bottom-left); touch = retouching of the straightened picture, in its pixels, one after another:
#   ("corners", r, x, y)                    what lies outside the round corners (radius r) takes the colour at (x, y)
#   ("fill", x0, y0, x1, y1, u0, v0, u1, v1)  paint a rectangle with the middle colour of another one
#   ("heal", [(x, y), ...], u0, v0, u1, v1)   fill a polygon from its edges inward, with the grain of a plain rectangle
#   ("plain", [(x, y), ...], u0, v0, u1, v1)  the same in the one middle colour of that rectangle
#   ("heal pins", [(x, y), ...])            the same only for the bright grey pins that cross the polygon
#   ("ring", x, y, r, colour)               a round pad (the hole in it is cut in the 3-D board)
WHITE = (238, 238, 236)
BLUE_18 = (98, 60, 26)                     # the solder mask of the CM4-IO-BASE-A in its photo (BGR)
FACES = {
    # SP16T, 60 x 100 mm, the photo looks straight down.  RF1-RF4 at the top, the common port and the +5 V socket on the left
    "02_SP16T_윗면.jpg": dict(src="02_sp16t/11", corners=[(444, 287.5), (975, 289), (979.5, 1169.5), (449, 1174)], size=(600, 1000),
                            touch=[("corners", 30, 60, 28)]),
    # its underside, taken turned: the eight ports of the long side are at the bottom of the picture
    "02_SP16T_밑면.jpg": dict(src="02_sp16t/05", corners=[(702.4, 241.6), (1245.9, 894.4), (855.0, 1213.2), (332.7, 567.8)],
                            size=(1000, 600), touch=[("corners", 30, 60, 28)]),
    # Wilkinson divider, 65 x 36 mm, the side with the traces: the two-port end on the left, the one-port end on the right
    "03_윌킨슨_2분배기_선로면.jpg": dict(src="04_splitter2/02", corners=[(354, 548.7), (1243.4, 524.2), (1271, 958.5), (353, 986.3)],
                                 size=(780, 432), touch=[("corners", 26, 100, 20)]),
    # the copper side: the one-port end on the left
    "03_윌킨슨_2분배기_구리면.jpg": dict(src="03_wilkinson/07", corners=[(604, 354), (1213, 861.3), (877.6, 1166.6), (273, 634)],
                                 size=(780, 432), touch=[("corners", 26, 120, 20)]),
    # AX210NGW, 22 x 30 mm: the two antenna sockets at the top, the contacts at the bottom
    "08_AX210_윗면.jpg": dict(src="08_ax210/03", corners=[(97, 42.7), (623.5, 42), (622.8, 758.4), (97.9, 757.7)], size=(484, 660)),
    # Pico H, 51 x 21 mm, the underside: USB end on the right, pins 21-40 at the top.  The pins of the near row lean over the
    # board in the photo: healed, the header is drawn in 3-D; where they were, the green of the board and the black of the
    # header's cross pieces are painted plain
    "10_Pico_H_밑면.jpg": dict(src="10_pico/04", corners=[(78.4, 417.8), (407.3, 262.1), (495.4, 351.4), (173.7, 518.6)],
                            size=(1020, 420), touch=[
                                ("heal pins", [(40, 335), (90, 228), (1020, 228), (1020, 335)]),
                                *[("plain", [(u0, v0), (u1, v0), (u1, 326), (u0, 326)], 270, 104, 345, 132)
                                  for (u0, u1, v0) in ((64, 127, 272), (172, 452, 240), (575, 884, 236), (936, 1019, 232))],
                                *[("plain", [(u0, 205), (u1, 205), (u1, 326), (u0, 326)], u0 + 8, 90, u1 - 8, 190)
                                  for (u0, u1) in ((126, 172), (450, 576), (886, 938))]]),
    # ... and its upper side, the USB end at the top, pins 1-20 on the left (the photo is of the Pico without the header)
    "10_Pico_윗면.jpg": dict(src="10_pico/07", corners=[(301, 56), (577.5, 56), (577.5, 722), (301, 722)], size=(420, 1020)),
    # worm gearbox, the face the shaft comes out of, 58 x 40 mm: the motor end on the left.  The round boss and the shaft lean
    # over it in the photo: healed, they are drawn in 3-D
    "11_감속기_축쪽면.jpg": dict(src="11_motor/05", corners=[(387.9, 314.5), (747.1, 312.9), (725.7, 526.4), (387.9, 526.4)],
                          size=(725, 500), touch=[("heal", [(330, 190), (400, 90), (520, 100), (600, 200), (605, 300), (605, 440),
                                                             (545, 488), (490, 475), (460, 400), (350, 330)], 215, 385, 440, 480)]),
    # ... the narrow face with the sticker, 26.8 x 58 mm, the motor end at the bottom, and a bare face
    "11_감속기_스티커면.jpg": dict(src="11_motor/04", corners=[(272.5, 138.5), (379.5, 155), (382, 474.5), (277, 435.5)], size=(268, 580)),
    "11_감속기_옆면.jpg": dict(src="11_motor/03", corners=[(114, 98), (258, 128), (260, 478), (121, 448)], size=(320, 464)),
    # label of the stepper motor, 31 x 20.5 mm (the gearbox end on the right)
    "11_모터_라벨.jpg": dict(src="11_motor/05", corners=[(141.5, 373.5), (333.5, 371.5), (333.5, 486), (146, 488)], size=(465, 308),
                        touch=[("corners", 20, 12, 150)]),
    # TMC2209 board, 19.7 x 14.9 mm: the side with the chip (header strips up, the EN row at the top) and the side with the trimmer
    "12_TMC2209_칩면.jpg": dict(src="12_tmc2209/04", corners=[(259, 478), (1333, 478), (1333, 1300), (259, 1300)], size=(591, 447)),
    "12_TMC2209_가변저항면.jpg": dict(src="12_tmc2209/03", corners=[(259.8, 469), (1341.6, 471), (1340.1, 1288.7), (259.2, 1286.9)],
                               size=(591, 447)),
    # ADXL345 board GY-291, 20.4 x 15.8 mm: the header edge at the top, GND on the right; its underside, GND on the left
    "13_ADXL345_기울기센서_윗면.jpg": dict(src="13_adxl345/06", corners=[(150.6, 216.1), (653.3, 214.4), (653.3, 605.4), (152.4, 605.7)],
                                    size=(490, 379)),
    "13_ADXL345_기울기센서_밑면.jpg": dict(src="13_adxl345/05", corners=[(108.1, 370), (543.8, 141.5), (712.1, 495.2), (282.8, 726.5)],
                                    size=(490, 379)),
    # USB-C PD trigger, 28 x 11 mm: the socket on the left, the screw terminal on the right; its underside, the terminal on the left
    "14_PD트리거_윗면.jpg": dict(src="14_pdtrigger/03", corners=[(236, 897), (1326, 897), (1326, 1325), (236, 1325)], size=(672, 264)),
    "14_PD트리거_밑면.jpg": dict(src="14_pdtrigger/03", corners=[(262, 352), (1332, 380), (1332, 803), (262, 793)], size=(672, 264)),
    # potted buck converter, the top of its body 46 x 32 mm: the wires leave at the bottom edge
    "15_벅변환기_윗면.jpg": dict(src="15_buck/02", corners=[(92.8, 300.8), (502, 266.9), (553.4, 421.6), (98.1, 465.2)], size=(552, 384)),
    # Molex 146153 film antenna, 35 x 9 mm: the cable leaves at the bottom edge
    "16_필름안테나.jpg": dict(src="16_Molex_146153_필름안테나.jpg", corners=[(19.5, 177.2), (161, 55.5), (199.8, 82.6), (58.6, 206.4)],
                        size=(420, 108)),
    # CM4, 55 x 40 mm, the photo looks straight down
    "17_라즈베리파이_CM4_윗면.jpg": dict(src="17_라즈베리파이_CM4.jpg", corners=[(2, 51), (357, 51), (357, 308), (2, 308)],
                                  size=(550, 400), touch=[("corners", 34, 75, 25)]),
    # CM4-IO-BASE-A, 85 x 56 mm, the top: the 40-pin header at the top, the RJ45 on the right.  The photo is taken at an angle:
    # the header, the sockets and the screws on the board are painted over (they are drawn in 3-D)
    "18_IO_BASE_윗면.jpg": dict(
        src="18_carrier/02", corners=[(742.6, 409.1), (231.7, 610.7), (61.9, 375.5), (553.2, 202.6)], size=(850, 560), touch=[
            ("fill", 80, 128, 150, 266, 150, 140, 190, 230),
            ("plain", [(0, 0), (850, 0), (850, 560), (0, 560), (0, 498), (596, 498), (596, 138), (64, 138), (64, 498), (0, 498)],
             200, 320, 360, 410),
            ("ring", 116, 109, 31, WHITE), ("ring", 597, 109, 31, WHITE),
            ("ring", 597, 439, 31, WHITE), ("ring", 35, 35, 30, WHITE), ("ring", 615, 35, 30, WHITE), ("ring", 615, 525, 30, WHITE),
            ("ring", 35, 525, 30, WHITE)]),
    # its underside: the header at the top, the RJ45 end on the left
    "18_IO_BASE_밑면.jpg": dict(src="18_carrier/01", corners=[(92, 192.4), (693.2, 192.2), (691.9, 586.6), (94.2, 586.9)], size=(850, 560),
                             touch=[("corners", 30, 40, 20)]),
    # shells of its sockets: top and header-side face of the RJ45, top of the USB-A pair (the mouths on the left)
    "18_IO_BASE_RJ45_윗면.jpg": dict(src="18_carrier/02", corners=[(155, 467.5), (290, 419), (337, 483), (202.5, 536)], size=(326, 240)),
    "18_IO_BASE_RJ45_옆면.jpg": dict(src="18_carrier/02", corners=[(203, 538), (338, 485), (341, 547), (211, 601)], size=(326, 202)),
    "18_IO_BASE_USB_윗면.jpg": dict(src="18_carrier/02", corners=[(107, 389), (216, 353), (250.5, 398), (144, 435)], size=(273, 198)),
    # M.2 M-key to A-key adapter, the 51 mm that stay (broken at the second row of holes) x 22.5 mm: the contacts on the left
    "19_M2어댑터_소켓면.jpg": dict(src="19_m2adapter/06", corners=[(107.9, 462), (735.3, 462), (735.3, 739), (107.9, 739)], size=(765, 338)),
    # ... and the whole of it, 80 x 22.5 mm, as it is in the first bench test
    "19_M2어댑터_자르기_전.jpg": dict(src="19_m2adapter/06", corners=[(107.9, 462), (1092, 462), (1092, 739), (107.9, 739)], size=(1200, 338)),
    # power bank, 70 x 109 mm
    "21_보조배터리_20000mAh_윗면.jpg": dict(src="21_보조배터리_20000mAh.jpg", corners=[(94, 44), (243, 74), (249, 325), (96, 294)],
                                     size=(280, 436)),
    # rocker of the power switch: ON at the top (the photo shows it lying)
    "41_전원스위치_시소.jpg": dict(src="41_switch/01", corners=[(463.5, 293), (462, 236), (541, 221.5), (541, 277.5)], size=(220, 300)),
}


def read(path):
    """cv2.imread() that also takes a path with Korean letters."""
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def find(src, photos):
    """The photo file of an entry, or None when it is a large one and its folder was not given."""
    if "/" not in src:
        return os.path.join(SRC, src)
    hit = sorted(glob.glob(os.path.join(photos, src + "_*"))) if photos else []
    return hit[0] if hit else None


def straighten(img, corners, to, size):
    """The face with these corners as a picture of the given size; a face larger in the photo is averaged down."""
    w, h = size
    m = cv2.getPerspectiveTransform(np.float32(corners), np.float32(to))
    c = np.float32(corners)
    k = int(np.ceil(max(np.linalg.norm(c[1] - c[0]) / w, np.linalg.norm(c[3] - c[0]) / h)))
    if k > 1:
        big = cv2.warpPerspective(img, np.diag([k, k, 1.0]) @ m, (w * k, h * k), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA)
    return cv2.warpPerspective(img, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def round_mask(w, h, r):
    """255 inside a w x h rectangle with round corners."""
    m = np.zeros((h, w), np.uint8)
    cv2.rectangle(m, (r, 0), (w - 1 - r, h - 1), 255, -1)
    cv2.rectangle(m, (0, r), (w - 1, h - 1 - r), 255, -1)
    for x in (r, w - 1 - r):
        for y in (r, h - 1 - r):
            cv2.circle(m, (x, y), r, 255, -1)
    return m


def heal(face, mask, grain=None, plain=False):
    """Fill the mask from its edges inward (plain: with one colour); grain: a plain rectangle (u0, v0, u1, v1) whose fine
    texture is laid over it."""
    h, w = face.shape[:2]
    if grain is None:
        new = cv2.inpaint(face, mask, 4, cv2.INPAINT_TELEA).astype(np.float32)
    else:
        u0, v0, u1, v1 = grain
        if plain:
            low = np.median(face[v0:v1, u0:u1].reshape(-1, 3), axis=0).astype(np.float32)
        else:
            small = cv2.inpaint(cv2.resize(face, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA),
                                (cv2.resize(mask, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA) > 0).astype(np.uint8) * 255, 6,
                                cv2.INPAINT_NS)
            low = cv2.GaussianBlur(cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32), (0, 0), 22)
        p = face[v0:v1, u0:u1].astype(np.float32)
        p = np.vstack([np.hstack([p, p[:, ::-1]]), np.hstack([p[::-1], p[::-1, ::-1]])])      # tiles without seams
        p = np.tile(p, (h // p.shape[0] + 1, w // p.shape[1] + 1, 1))[:h, :w]
        new = low + p - cv2.GaussianBlur(p, (0, 0), 22)
    soft = cv2.GaussianBlur(mask, (0, 0), 1.5 if grain is None else 5.0)[..., None].astype(np.float32) / 255.0
    face[:] = np.clip(face * (1.0 - soft) + new * soft, 0, 255).astype(np.uint8)


def retouch(face, op):
    h, w = face.shape[:2]
    if op[0] == "corners":
        r, x, y = op[1:]
        face[round_mask(w, h, r) == 0] = np.median(face[y - 3:y + 4, x - 3:x + 4].reshape(-1, 3), axis=0)
    elif op[0] == "fill":
        x0, y0, x1, y1, u0, v0, u1, v1 = op[1:]
        patch = face[v0:v1, u0:u1].reshape(-1, 3)
        noise = cv2.GaussianBlur(np.random.default_rng(1).normal(0.0, 6.0, (y1 - y0, x1 - x0)).astype(np.float32), (0, 0), 1.2)
        face[y0:y1, x0:x1] = np.clip(np.median(patch, axis=0) + noise[..., None], 0, 255).astype(np.uint8)
    elif op[0] in ("heal", "plain", "heal pins"):
        mask = np.zeros((h, w), np.uint8)
        cv2.fillPoly(mask, [np.int32(op[1])], 255)
        if op[0] != "heal pins":
            heal(face, mask, op[2:], op[0] == "plain")
        else:
            hsv = cv2.cvtColor(cv2.GaussianBlur(face, (0, 0), 1.0), cv2.COLOR_BGR2HSV)
            pin = ((hsv[..., 1] < 95) & (hsv[..., 2] > 75)).astype(np.uint8) * 255
            pin = cv2.dilate(pin, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
            heal(face, cv2.bitwise_and(pin, mask))
    elif op[0] == "ring":
        x, y, r, colour = op[1:]
        cv2.circle(face, (x * 8, y * 8), r * 8, colour, -1, cv2.LINE_AA, 3)


def main():
    photos = sys.argv[1] if len(sys.argv) > 1 else None
    os.makedirs(OUT, exist_ok=True)
    for out, f in FACES.items():
        path = find(f["src"], photos)
        if path is None:
            print(f"{out}: kept (its photo {f['src']} is not here)")
            continue
        w, h = f["size"]
        face = straighten(read(path), f["corners"], f.get("to", [(0, 0), (w, 0), (w, h), (0, h)]), (w, h))
        for op in f.get("touch", []):
            retouch(face, op)
        ok, buf = cv2.imencode(".jpg", face, [cv2.IMWRITE_JPEG_QUALITY, 88])
        buf.tofile(os.path.join(OUT, out))
        print(f"{out}: {w} x {h} px, {len(buf) / 1000:.0f} kB, from {f['src']}")


if __name__ == "__main__":
    main()
