#!/usr/bin/env python3
"""Layer check: reads the G-code of a Bambu .gcode.3mf layer by layer and finds lines printed in mid-air, where the layer below does not
carry them (the file is only read).

    python3 hardware/cad/slicing/check_gcode_support.py hardware/cad/print/gcode/02판_덮개판과탑.gcode.3mf --out 02.json [--img folder] [--res 0.05]

The extruded lines of each layer are drawn with their width on a grid (0.1 mm, --res changes it) and compared with the layer below. A line
more than 0.3 mm outside the layer below (an overhang of more than about 56 deg at a layer height of 0.2 mm) counts as mid-air. Sparse
infill below counts as closed (closing distance 3 mm), so normal bridges over infill are not reported. For each patch in mid-air: its
size, its part, how far it reaches from the nearest carried place of the same layer (reach), and the number of carried edges that hold it
(anchors). anchors 0 = the patch is printed without touching anything that is carried. The screen shows the patches with the longest
reach, the JSON file of --out holds all of them. Needs numpy and opencv-python (cv2).
"""
import argparse, json, math, re, sys, zipfile
from pathlib import Path
import numpy as np
import cv2

RES = 0.1          # size of a grid cell (mm), changed by --res
STEP = 0.3         # allowed distance outside the layer below (mm)
INFILL_CLOSE = 3.0 # closing distance that makes sparse infill below count as closed (mm)
MIN_AREA = 0.3     # smaller patches are skipped (mm^2)

NUM = re.compile(r'([A-Z])(-?\d*\.?\d+)')


def parse(gcode):
    layers, cur = [], None
    x = y = 0.0
    rel_xy = False
    feature, width = None, 0.42
    st = dict(extruded_mm=0.0, retracted_mm=0.0, retract_events=0, wipes=0, zhops=0)
    neg_run = False
    for line in gcode.splitlines():
        if not line:
            continue
        if line[0] == ';':
            if line.startswith('; CHANGE_LAYER'):
                cur = {'z': None, 'h': None, 'runs': [], 'feat_len': {}}
                layers.append(cur)
            elif line.startswith('; Z_HEIGHT:') and cur is not None:
                cur['z'] = float(line.split(':')[1])
            elif line.startswith('; LAYER_HEIGHT:') and cur is not None:
                cur['h'] = float(line.split(':')[1])
            elif line.startswith('; FEATURE:'):
                feature = line.split(':', 1)[1].strip()
            elif line.startswith('; LINE_WIDTH:'):
                width = float(line.split(':')[1])
            elif line.startswith('; WIPE_START'):
                st['wipes'] += 1
            continue
        code = line.split(';', 1)[0].strip()
        if not code:
            continue
        cmd = code.split(' ', 1)[0]
        if cmd == 'G90':
            rel_xy = False; continue
        if cmd == 'G91':
            rel_xy = True; continue
        if cmd not in ('G0', 'G1', 'G2', 'G3'):
            continue
        p = {k: float(v) for k, v in NUM.findall(code[len(cmd):])}
        if rel_xy:
            nx, ny = x + p.get('X', 0.0), y + p.get('Y', 0.0)
        else:
            nx, ny = p.get('X', x), p.get('Y', y)
        e = p.get('E', 0.0)
        if e < 0:
            st['retracted_mm'] += -e
            if not neg_run:
                st['retract_events'] += 1
            neg_run = True
        elif e > 0:
            st['extruded_mm'] += e
            neg_run = False
        if 'Z' in p and 'X' not in p and 'Y' not in p and 'E' not in p and cur is not None and cur['z'] is not None and p['Z'] > cur['z'] + 0.05:
            st['zhops'] += 1
        if e > 0 and cur is not None and cur['z'] is not None and feature not in (None, 'Custom'):
            pts = [(x, y)]
            if cmd in ('G2', 'G3') and ('I' in p or 'J' in p):
                cx, cy = x + p.get('I', 0.0), y + p.get('J', 0.0)
                r = math.hypot(x - cx, y - cy)
                a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                if cmd == 'G2' and a1 >= a0:
                    a1 -= 2 * math.pi
                if cmd == 'G3' and a1 <= a0:
                    a1 += 2 * math.pi
                n = max(2, int(abs(a1 - a0) * r / 0.3) + 1)
                pts += [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(1, n + 1)]
                seglen = abs(a1 - a0) * r
            else:
                pts.append((nx, ny))
                seglen = math.hypot(nx - x, ny - y)
            runs = cur['runs']
            if runs and runs[-1][0] == feature and runs[-1][1] == width and runs[-1][2][-1] == (x, y):
                runs[-1][2].extend(pts[1:])
            else:
                runs.append([feature, width, pts])
            cur['feat_len'][feature] = cur['feat_len'].get(feature, 0.0) + seglen
        x, y = nx, ny
    return [l for l in layers if l['z'] is not None], st


def main():
    global RES
    ap = argparse.ArgumentParser(description='층마다 허공에 찍히는 선을 찾는다')
    ap.add_argument('gcode_3mf', help='Bambu Studio가 만든 .gcode.3mf')
    ap.add_argument('--out', required=True, help='결과 JSON 파일')
    ap.add_argument('--img', default=None, help='허공 길이가 긴 곳의 그림을 넣을 폴더')
    ap.add_argument('--top', type=int, default=12, help='화면에 보일 개수')
    ap.add_argument('--res', type=float, default=RES, help='격자 한 칸(mm), 기본 0.1')
    a = ap.parse_args()
    RES = a.res
    src = Path(a.gcode_3mf)
    with zipfile.ZipFile(src) as z:
        g = z.read('Metadata/plate_1.gcode').decode('utf-8', 'replace')
        pj = json.loads(z.read('Metadata/plate_1.json'))
    layers, st = parse(g)
    objs = [(o['name'], o['bbox']) for o in pj.get('bbox_objects', [])]

    # draw only the range that holds the lines of all layers
    xs, ys = [], []
    for l in layers:
        for _, _, pts in l['runs']:
            arr = np.asarray(pts)
            xs += [arr[:, 0].min(), arr[:, 0].max()]
            ys += [arr[:, 1].min(), arr[:, 1].max()]
    x0, y0 = min(xs) - 2, min(ys) - 2
    W = int((max(xs) + 2 - x0) / RES) + 1
    H = int((max(ys) + 2 - y0) / RES) + 1

    def draw(layer, want=None):
        img = np.zeros((H, W), np.uint8)
        for feat, w, pts in layer['runs']:
            if want is not None and not want(feat):
                continue
            arr = np.round((np.asarray(pts) - (x0, y0)) / RES).astype(np.int32)
            cv2.polylines(img, [arr.reshape(-1, 1, 2)], False, 1, max(1, int(round(w / RES))), cv2.LINE_8)
        return img

    k_step = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(STEP / RES) + 1,) * 2)
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(INFILL_CLOSE / RES) + 1,) * 2)
    k1 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    def obj_at(xm, ym):
        for name, (bx0, by0, bx1, by1) in objs:
            if bx0 - 1 <= xm <= bx1 + 1 and by0 - 1 <= ym <= by1 + 1:
                return name
        return '?'

    patches = []
    prev = prev_sparse = None
    for i, l in enumerate(layers):
        cur = draw(l)
        if prev is not None:
            support = cv2.dilate(prev, k_step)
            if prev_sparse is not None and prev_sparse.any():
                support |= cv2.morphologyEx(prev_sparse, cv2.MORPH_CLOSE, k_close)
            uns = cur & (1 - support)
            uns = cv2.morphologyEx(uns, cv2.MORPH_OPEN, k1)
            if uns.any():
                ok = cur & support
                dist = cv2.distanceTransform((1 - ok).astype(np.uint8), cv2.DIST_L2, 5) * RES
                n, lab, stats, cents = cv2.connectedComponentsWithStats(uns, connectivity=8)
                for c in range(1, n):
                    area = stats[c, cv2.CC_STAT_AREA] * RES * RES
                    if area < MIN_AREA:
                        continue
                    m = lab == c
                    reach = float(dist[m].max())
                    bx, by, bw, bh = stats[c, :4]
                    # anchors: number of separate carried places that touch this patch
                    ring = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) & ok
                    na, _ = cv2.connectedComponents(ring, connectivity=8)
                    mm8 = m.astype(np.uint8)
                    edge = mm8 & (1 - cv2.erode(mm8, k1))
                    near_ok = cv2.dilate(ok, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
                    contact = float((edge & near_ok).sum()) / max(1, int(edge.sum()))
                    cx, cy = cents[c]
                    xm, ym = x0 + cx * RES, y0 + cy * RES
                    feats = {}
                    for feat, w, pts in l['runs']:
                        arr = np.round((np.asarray(pts) - (x0, y0)) / RES).astype(np.int32)
                        inside = (arr[:, 0] >= bx) & (arr[:, 0] < bx + bw) & (arr[:, 1] >= by) & (arr[:, 1] < by + bh)
                        if inside.any():
                            feats[feat] = feats.get(feat, 0) + int(inside.sum())
                    patches.append(dict(layer=i + 1, z=l['z'], area=round(area, 2), reach=round(reach, 2), anchors=na - 1, contact=round(contact, 2),
                                        x=round(xm, 1), y=round(ym, 1), w=round(bw * RES, 1), h=round(bh * RES, 1),
                                        obj=obj_at(xm, ym), feats=sorted(feats, key=feats.get, reverse=True)[:3],
                                        box=[int(bx), int(by), int(bw), int(bh)]))
        prev = cur
        prev_sparse = draw(l, lambda f: f == 'Sparse infill')

    # patches of the same part, close together and in following layers, are one event
    events = []
    for p in patches:
        for ev in events:
            if ev['obj'] == p['obj'] and p['layer'] - ev['last'] <= 2 and abs(p['x'] - ev['x']) < 10 and abs(p['y'] - ev['y']) < 10:
                ev['last'] = p['layer']; ev['z1'] = p['z']; ev['n'] += 1
                ev['area'] += p['area']
                if p['reach'] > ev['reach']:
                    ev.update(reach=p['reach'], worst=p)
                break
        else:
            events.append(dict(obj=p['obj'], x=p['x'], y=p['y'], z0=p['z'], z1=p['z'], first=p['layer'], last=p['layer'], n=1,
                               area=p['area'], reach=p['reach'], worst=p))
    events.sort(key=lambda e: (-e['reach'], -e['area']))
    feat_tot = {}
    for l in layers:
        for f, v in l['feat_len'].items():
            feat_tot[f] = feat_tot.get(f, 0.0) + v
    res = dict(file=src.name, layers=len(layers), top_z=layers[-1]['z'], stats={k: round(v, 2) if isinstance(v, float) else v for k, v in st.items()},
               feature_mm={k: round(v, 1) for k, v in sorted(feat_tot.items(), key=lambda kv: -kv[1])},
               events=[{k: (round(v, 2) if isinstance(v, float) else v) for k, v in e.items()} for e in events])
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"{src.name}: 층 {len(layers)}, 리트랙션 {st['retract_events']}번 ({st['retracted_mm']/1000:.2f} m), 압출 {st['extruded_mm']/1000:.2f} m, 닦기 {st['wipes']}번, 격자 {RES} mm")
    for e in events[:a.top]:
        w = e['worst']
        print(f"  허공 길이 {e['reach']:5.2f} mm  anchors {w['anchors']} 닿은 비율 {w['contact']:.2f}  z {e['z0']:.1f}-{e['z1']:.1f} ({e['n']}층)  넓이 {e['area']:.1f} mm2  자리 ({e['x']},{e['y']}) {e['obj']}  덩어리 {w['w']}x{w['h']} mm  선 종류 {w['feats']}")
    if a.img:
        # pictures of the longest ones: layer below grey, carried lines blue, lines in mid-air red
        Path(a.img).mkdir(parents=True, exist_ok=True)
        for j, e in enumerate(events[:min(a.top, 6)]):
            w = e['worst']
            li = w['layer'] - 1
            cur, below = draw(layers[li]), draw(layers[li - 1])
            support = cv2.dilate(below, k_step)
            bx, by, bw, bh = w['box']
            pad = int(15 / RES)
            xa, ya, xb, yb = max(0, bx - pad), max(0, by - pad), min(W, bx + bw + pad), min(H, by + bh + pad)
            rgb = np.full((yb - ya, xb - xa, 3), 255, np.uint8)
            rgb[below[ya:yb, xa:xb] > 0] = (190, 190, 190)
            okm = (cur & support)[ya:yb, xa:xb] > 0
            rgb[okm] = (200, 120, 40)
            badm = (cur & (1 - support))[ya:yb, xa:xb] > 0
            rgb[badm] = (0, 0, 230)
            rgb = cv2.flip(rgb, 0)
            scale = max(1, int(600 / max(rgb.shape[:2])))
            rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
            cv2.putText(rgb, f"{src.name.split('.')[0]}  z={w['z']:.1f}  reach {w['reach']} mm", (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
            name = f"{src.name.split('.')[0]}_z{w['z']:.1f}.png"
            cv2.imwrite(str(Path(a.img) / name), rgb)


if __name__ == '__main__':
    main()
