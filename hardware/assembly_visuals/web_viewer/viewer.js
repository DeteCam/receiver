/* DeteCam receiver: interactive assembly viewer.  Data: assembly_data.js (made by hardware/assembly_visuals/export_web_viewer_data.py from make_assembly_video.py). */
{
'use strict';
const D = window.DETECAM_SCENE;
const $ = (s) => document.querySelector(s);
const DEG = Math.PI / 180;
const ease = (t) => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const REDUCE = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
// as make_assembly_video.wrap(): a number and its unit ("12.6 mm") stay on one line
const nb = (t) => t.replace(/(\d) (?=(mm|cm|kg|m|g|V|A|N|W)(?![A-Za-z]))/g, '$1\u00a0');
const KEY = 'detecam-asm-v1';
const store = {
  all() { try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { return {}; } },
  get(k, d) { const v = this.all(); return k in v ? v[k] : d; },
  set(k, val) { try { const v = this.all(); v[k] = val; localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* private mode */ } },
};

function fail(msg) {
  const l = $('#loading');
  l.textContent = msg;
  l.classList.add('err');
}
if (!window.THREE || !THREE.OrbitControls) fail('3D 라이브러리(three.js)를 받지 못했습니다. 인터넷 연결을 확인하고 다시 열어 주세요.');
else if (!D) fail('장면 자료(assembly_data.js)를 읽지 못했습니다. index.html과 같은 폴더에 assembly_data.js가 있어야 합니다.');
else start();

function start() {
const KIND_TAG = { screw: '나사', nut: '너트', wire: '선', plug: '꽂기', part: '부품', turn: '돌리기', move: '움직임', card: '카드' };
const PACE = {                          // detailed mode: seconds to move the camera, least time to show, time to read
  screw: { a: 0.6, min: 2.4, r: 0.35 }, nut: { a: 0.45, min: 1.4, r: 0.25 }, wire: { a: 0.6, min: 2.8, r: 0.4 },
  plug: { a: 0.45, min: 1.4, r: 0.3 }, part: { a: 0.55, min: 1.8, r: 0.3 }, turn: { a: 0.6, min: 2.8, r: 0.4 }, move: { a: 0, min: 0, r: 0.3 },
};
const CARD_MIN = 4;                     // detailed mode: least seconds a parts card stays (the video gives 1.6 to 2.4 s)
const MEASURE_MIN = (c) => 4 + 2 * c.dims.length;   // detailed mode: a measuring card (M1..M6) stays longer, 2 s more for each line
const NEAR = { screw: 150, nut: 140, plug: 150, wire: 180, part: 210, turn: 280 };
const SECTIONS = { 0: '시작', P: 'P. 부품 소개', M: 'M. 받으면 잴 것', A: 'A. 출력', B: 'B. 고리(안테나 틀)', C: 'C. 머리 상자', D: 'D. 뚜껑과 고리', E: 'E. 받침',
  F: 'F. 머리 얹기', G: 'G. 확인과 덮개', H: 'H. 벽에 걸기' };
const KIND_ORDER = ['출력', '전자', '안테나', '받침', '나사', '너트', '선', '시험', '벽'];
const A1_TEXT = '출력 부품을 판별로 뽑습니다(Bambu Lab X1 Carbon, PLA, 서포트 없음). 오른쪽 목록에서 판을 누르면 그 판의 부품이 조립된 자리에서 빛납니다. '
  + '판 12개 모두 텍스처 PEI 판에서 뽑습니다. 날개는 필름 붙일 면이 위로 오게 눕혀 그 윗면을 다림질합니다(B1에서 이 면에 필름을 붙임). 시간 · 무게는 Bambu Studio 계산값입니다.';
const NF = 8;                           // an item's state: shown, opacity, grown part, offset x y z, turn, lift of its plugged end
const ZP = D.zp;
const VID = D.video;                    // the video frame: size, where the part sits beside the card, chip colours
const info = D.info;
const steps = D.steps;

// ------------------------------------------------------------------ three.js scene
const cv = $('#cv'), stage = $('#stage');
const renderer = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(D.fov, 16 / 9, 2, 8000);
camera.up.set(0, 0, 1);
scene.add(camera);
const hemi = new THREE.HemisphereLight(0xffffff, 0x8f97a8, 0.22);   // close to the video: one head light, some ambient
hemi.position.set(0, 0, 1);
scene.add(hemi);
scene.add(new THREE.AmbientLight(0xffffff, 0.2));
const HEAD = 0.58, HEAD_CARD = 0.68;    // the video lights the parts cards a little brighter (one part, seen from the side)
const headLight = new THREE.DirectionalLight(0xffffff, HEAD);
headLight.position.set(-0.35, 0.45, 1);
camera.add(headLight);
camera.add(headLight.target);
headLight.target.position.set(0, 0, -1);
const fill = new THREE.DirectionalLight(0xffffff, 0.12);
fill.position.set(0.4, -0.6, 1);
scene.add(fill);
const controls = new THREE.OrbitControls(camera, cv);
controls.enableDamping = false;
controls.screenSpacePanning = true;
controls.minDistance = 20;
controls.maxDistance = 3000;

const HL = new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue('--hl').trim() || '#0f9bf0');

// ------------------------------------------------------------------ geometry
const raw = (() => { const s = atob(D.bin); const u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; })();

function tubeGeom(P, r, sides) {
  sides = sides || 8;
  const pts = [P[0]];
  for (let i = 1; i < P.length; i++) if (P[i].distanceToSquared(pts[pts.length - 1]) > 1e-8) pts.push(P[i]);
  if (pts.length < 2) pts.push(pts[0].clone().add(new THREE.Vector3(0, 0, 0.01)));
  const m = pts.length, T = [], Nn = [], B = [];
  for (let i = 0; i < m; i++) {
    let t;
    if (i === 0) t = pts[1].clone().sub(pts[0]);
    else if (i === m - 1) t = pts[m - 1].clone().sub(pts[m - 2]);
    else {
      t = pts[i].clone().sub(pts[i - 1]).normalize().add(pts[i + 1].clone().sub(pts[i]).normalize());
      if (t.lengthSq() < 1e-8) t = pts[i + 1].clone().sub(pts[i]);
    }
    T.push(t.normalize());
  }
  const t0 = T[0], ax = Math.abs(t0.x) < 0.9 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 1, 0);
  let n = new THREE.Vector3().crossVectors(t0, ax).normalize();
  for (let i = 0; i < m; i++) {
    if (i > 0) {
      n = n.clone().sub(T[i].clone().multiplyScalar(T[i].dot(n)));
      if (n.lengthSq() < 1e-8) n = new THREE.Vector3().crossVectors(T[i], ax);
      n.normalize();
    }
    Nn.push(n);
    B.push(new THREE.Vector3().crossVectors(T[i], n).normalize());
  }
  const nv = m * sides + 2 * (sides + 1);
  const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), idx = [];
  let v = 0;
  const put = (p, q) => { pos[3 * v] = p.x; pos[3 * v + 1] = p.y; pos[3 * v + 2] = p.z; nor[3 * v] = q.x; nor[3 * v + 1] = q.y; nor[3 * v + 2] = q.z; return v++; };
  const dir = new THREE.Vector3(), p = new THREE.Vector3();
  for (let i = 0; i < m; i++) for (let s = 0; s < sides; s++) {
    const a = 2 * Math.PI * s / sides;
    dir.copy(Nn[i]).multiplyScalar(Math.cos(a)).addScaledVector(B[i], Math.sin(a));
    put(p.copy(pts[i]).addScaledVector(dir, r), dir);
  }
  for (let i = 0; i < m - 1; i++) for (let s = 0; s < sides; s++) {
    const a = i * sides + s, b = i * sides + (s + 1) % sides, c = a + sides, d = b + sides;
    idx.push(a, c, b, b, c, d);
  }
  for (const [i, sg] of [[0, -1], [m - 1, 1]]) {
    const q = T[i].clone().multiplyScalar(sg);
    const c = put(pts[i], q), first = v;
    for (let s = 0; s < sides; s++) {
      const a = 2 * Math.PI * s / sides;
      dir.copy(Nn[i]).multiplyScalar(Math.cos(a)).addScaledVector(B[i], Math.sin(a));
      put(p.copy(pts[i]).addScaledVector(dir, r), q);
    }
    for (let s = 0; s < sides; s++) idx.push(c, first + s, first + (s + 1) % sides);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos.subarray(0, v * 3), 3));
  g.setAttribute('normal', new THREE.BufferAttribute(nor.subarray(0, v * 3), 3));
  g.setIndex(idx);
  return g;
}
function cumLen(P) {
  const c = [0];
  for (let j = 1; j < P.length; j++) c.push(c[j - 1] + P[j].distanceTo(P[j - 1]));
  return c;
}
// 12-21: several shapes, each in one colour, as one shape with a colour on every point
function mergeParts(parts) {
  let nv = 0, ni = 0;
  for (const [g] of parts) { nv += g.attributes.position.count; ni += g.index ? g.index.count : g.attributes.position.count; }
  const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), col = new Float32Array(nv * 3);
  const idx = nv > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
  let v = 0, k = 0;
  for (const [g, c] of parts) {
    const n = g.attributes.position.count;
    pos.set(g.attributes.position.array.subarray(0, n * 3), v * 3);
    nor.set(g.attributes.normal.array.subarray(0, n * 3), v * 3);
    for (let j = v; j < v + n; j++) { col[3 * j] = c[0]; col[3 * j + 1] = c[1]; col[3 * j + 2] = c[2]; }
    if (g.index) { const a = g.index.array; for (let j = 0; j < a.length; j++) idx[k++] = a[j] + v; }
    else for (let j = 0; j < n; j++) idx[k++] = v + j;
    v += n;
    g.dispose();
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  out.setAttribute('color', new THREE.BufferAttribute(col, 3));
  out.setIndex(new THREE.BufferAttribute(idx, 1));
  return out;
}
// an electric wire as make_assembly_video.wire_pd() draws it: the tube and what sits on its two ends (Dupont housing, stripped
// end, XH / JST plug, U.FL plug).  look 1 = the wire being plugged now (thicker), 2 = a wire plugged before (paler), 0 = as it is
const WIRES = D.wires || { fit: {}, dim: [0.8, 0.81, 0.84], dimf: 0.3, hold: 0.6, legend: [] };
function wireGeom(it, P, look) {
  const dim = WIRES.dim, f = WIRES.dimf, c0 = it.d.c;   // a wire plugged before: its insulation paler, the plugs keep their colour
  const body = look === 2 ? [c0[0] + (dim[0] - c0[0]) * f, c0[1] + (dim[1] - c0[1]) * f, c0[2] + (dim[2] - c0[2]) * f] : c0;
  const col = (c) => c;
  const parts = [[tubeGeom(P, it.d.r * (look === 1 ? 1.45 : 1)), body]];
  const n = P.length;
  for (const [kind, tip, back] of [[it.d.en[0], P[0], P[Math.min(1, n - 1)]], [it.d.en[1], P[n - 1], P[Math.max(0, n - 2)]]]) {
    if (!kind || !WIRES.fit[kind]) continue;
    const d = tip.clone().sub(back);
    if (d.lengthSq() < 1e-12) continue;
    d.normalize();
    if (kind === 'ufl') d.set(0, 0, -1);  // the plug snaps on from above, whatever way the cable comes
    for (const [u0, u1, hw, sides, c] of WIRES.fit[kind]) {
      const g = tubeGeom([tip.clone().addScaledVector(d, u0), tip.clone().addScaledVector(d, u1)], hw, sides);
      if (sides > 6) { parts.push([g, col(c)]); continue; }
      const flat = g.toNonIndexed();        // a housing with flat sides
      flat.computeVertexNormals();
      g.dispose();
      parts.push([flat, col(c)]);
    }
  }
  return mergeParts(parts);
}
const shapeOf = (it, P, look) => it.elec ? wireGeom(it, P, look) : tubeGeom(P, it.d.r);
const css = (c) => `rgb(${c.map((v) => Math.round(255 * v)).join(',')})`;

let faceLoaded = false;                   // a photo has come in: draw once more
const items = D.items.map((d, i) => {
  const it = { d, i, k: d.k, group: d.g };
  const nf = info[d.k] || {};
  it.kind = nf.kind || '';
  it.printed = nf.kind === '출력';
  let geom;
  if (d.w) {
    it.pts = d.w.map((q) => new THREE.Vector3(q[0], q[1], q[2]));
    it.cum = cumLen(it.pts);
    it.sw = d.sw || null;                 // how much each point follows a lifted plugged end (make_assembly_video.stretch_w)
    it.sd = d.sd ? new THREE.Vector3(d.sd[0], d.sd[1], d.sd[2]) : new THREE.Vector3(0, 0, 1);   // 12-19: the way it moves (spring: +y)
    it.elec = !!d.en;                     // 12-21: an electric wire (its ends carry plugs, its look follows the step)
    geom = shapeOf(it, it.pts, 0);
    it.fulls = [geom, null, null];        // the whole wire in its three looks (made when first needed)
    it.grown = 1;
    it.bent = 0;
    it.look = 0;
  } else {
    const q = new Uint16Array(raw, d.po, d.nv * 3), pos = new Float32Array(d.nv * 3);
    const lo = d.lo, sp = [d.hi[0] - lo[0], d.hi[1] - lo[1], d.hi[2] - lo[2]];
    for (let j = 0; j < d.nv; j++) for (let a = 0; a < 3; a++) pos[3 * j + a] = lo[a] + q[3 * j + a] / 65535 * sp[a];
    const ix = d.iw === 4 ? new Uint32Array(raw, d.io, d.ni) : new Uint16Array(raw, d.io, d.ni);
    geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geom.setIndex(new THREE.BufferAttribute(ix, 1));
    geom.computeVertexNormals();
    // 12-21: a part painted in several colours (chips and connectors on a board): one colour per point
    if (d.co != null) geom.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(raw, d.co, d.nv * 3), 3, true));
  }
  geom.computeBoundingBox();
  it.box = geom.boundingBox.clone();
  const s = d.sp * 0.55;
  const own = !!geom.attributes.color;    // its points carry their own colours
  it.mat = new THREE.MeshPhongMaterial({ color: own ? new THREE.Color(1, 1, 1) : new THREE.Color(d.c[0], d.c[1], d.c[2]), vertexColors: own,
    specular: new THREE.Color(s, s, s), shininess: 28, side: THREE.DoubleSide, transparent: d.o < 0.999, opacity: d.o, depthWrite: d.o >= 0.999 });
  it.mesh = new THREE.Mesh(geom, it.mat);
  it.mesh.matrixAutoUpdate = false;
  it.mesh.visible = false;
  it.mesh.userData.i = i;
  scene.add(it.mesh);
  if (d.face) {                           // 12-21: a seller photo on a flat face (corners: top-left, top-right, bottom-right, bottom-left)
    const fg = new THREE.BufferGeometry();
    fg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(d.face.q.flat()), 3));
    fg.setAttribute('uv', new THREE.BufferAttribute(new Float32Array([0, 1, 1, 1, 1, 0, 0, 0]), 2));
    fg.setIndex([0, 3, 2, 0, 2, 1]);
    fg.computeVertexNormals();
    const tex = new THREE.TextureLoader().load(d.face.src, () => { faceLoaded = true; });
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    it.faceMat = new THREE.MeshPhongMaterial({ map: tex, specular: new THREE.Color(0.06, 0.06, 0.06), shininess: 12, side: THREE.FrontSide,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    it.mesh.add(new THREE.Mesh(fg, it.faceMat));
  }
  if (d.ax) { it.ax = new THREE.Vector3(d.ax[0], d.ax[1], d.ax[2]); it.hd = new THREE.Vector3(d.hd[0], d.hd[1], d.hd[2]); }
  return it;
});
const NI = items.length;
const byKey = {};
items.forEach((it) => { (byKey[it.k] = byKey[it.k] || []).push(it.i); });
const nameIndex = {};
items.forEach((it) => { nameIndex[it.d.n] = it.i; });

// the wire's points with its plugged end lifted by h (the far end stays), as make_assembly_video.stretch_pts()
function bentPts(it, h) {
  if (!h || !it.sw) return it.pts;
  return it.pts.map((p, j) => p.clone().addScaledVector(it.sd, it.sw[j] * h));
}
function partialPts(P, L, f) {
  const total = L[L.length - 1], s = Math.max(1e-3, f) * total;
  let k = 1;
  while (k < L.length && L[k] < s) k++;
  if (k >= L.length) return P;
  const t = (s - L[k - 1]) / Math.max(1e-9, L[k] - L[k - 1]);
  return P.slice(0, k).concat([P[k - 1].clone().lerp(P[k], t)]);
}
// grown part g (0..1 of its length) and lifted end h (mm): the shape make_assembly_video.apply() gives the tube
// look (electric wires only): 1 = the wire being plugged now, 2 = a wire plugged before, 0 = as it is
function setShape(it, g, h, look) {
  if (!it.pts) return;
  look = it.elec ? look || 0 : 0;
  g = Math.round(g * 400) / 400;
  h = it.sw ? Math.round(h * 4) / 4 : 0;
  if (g === it.grown && h === it.bent && look === it.look) return;
  if (!it.fulls.includes(it.mesh.geometry)) it.mesh.geometry.dispose();
  if (g >= 1 && !h) it.mesh.geometry = it.fulls[look] || (it.fulls[look] = shapeOf(it, it.pts, look));
  else {
    const P = bentPts(it, h);
    it.mesh.geometry = shapeOf(it, partialPts(P, h ? cumLen(P) : it.cum, g), look);
  }
  if (it.ghost) it.ghost.geometry = it.mesh.geometry;
  it.grown = g;
  it.bent = h;
  it.look = look;
}

// ------------------------------------------------------------------ step states (snapshot at the start of every step)
// a track: { b: values at the start, f: the fields that change, k: [[t, value of each changing field], ...] }
function trackEnd(tr) {
  const o = tr.b.slice(), K = tr.k[tr.k.length - 1];
  for (let j = 0; j < tr.f.length; j++) o[tr.f[j]] = K[j + 1];
  return o;
}
// values at time t: straight lines between keys; the first `disc` fields (shown, opacity) hold until the next key
function interp(tr, t, out, disc) {
  const b = tr.b, f = tr.f, kf = tr.k, n = kf.length;
  for (let a = 0; a < b.length; a++) out[a] = b[a];
  if (!f.length) return out;
  let A, Bk, u = 0;
  if (t <= kf[0][0]) A = Bk = kf[0];
  else if (t >= kf[n - 1][0]) A = Bk = kf[n - 1];
  else {
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (kf[m][0] <= t) lo = m; else hi = m; }
    A = kf[lo]; Bk = kf[hi]; u = (t - A[0]) / (Bk[0] - A[0]);
  }
  for (let j = 0; j < f.length; j++) {
    const c = f[j];
    out[c] = c < disc ? A[j + 1] : A[j + 1] + (Bk[j + 1] - A[j + 1]) * u;
  }
  return out;
}
{
  let cur = items.map((it) => [0, it.d.o, 1, 0, 0, 0, 0, 0]);
  let rig = [0, 0, 0, 0, 0, 0];
  for (const s of steps) {
    s.snap = cur.map((a) => a.slice());
    s.rig0 = rig.slice();
    s.trk = Object.keys(s.tracks).map((k) => Object.assign({ i: +k }, s.tracks[k]));
    for (const tr of s.trk) cur[tr.i] = trackEnd(tr);
    if (s.rig) rig = trackEnd(s.rig);
    s.short = s.title.replace(/^[A-H]\d+[a-z]?\.\s*|^[A-H]\d+[a-z]?\s+(?=\S)|^[A-H]\.\s*/, '');
    s.sec = s.code === '0' ? '0' : s.code[0];
    if (s.intro) for (const c of s.cards) { c.showSet = new Set(c.show); c.ctxSet = new Set(c.ctx); }
    if (s.wev) { s.w0 = Math.min(...s.wev.map((e) => e[0])); s.w1 = Math.max(...s.wev.map((e) => e[1])) + WIRES.hold; }
  }
}
// 12-21: the electric wires being plugged at time t of a step (make_assembly_video.wires_now()); null before the first and after
// the last one: then every wire is drawn as it is
function wiresNow(s, t) {
  if (!s.wev || t < s.w0 || t >= s.w1) return null;
  const now = new Set();
  for (const e of s.wev) if (t >= e[0] && t < e[1] + WIRES.hold) now.add(e[2]);
  return now;
}
const A1 = steps.findIndex((s) => s.code === 'A1');
const FINAL = steps[A1 >= 0 ? A1 : 1].snap;          // everything in place (after step 0)
const VIEW_ALL = (steps.find((s) => s.code === 'G3') || steps[0]).view;

function makeState() { return { S: items.map(() => [0, 1, 1, 0, 0, 0, 0, 0]), R: [0, 0, 0, 0, 0, 0] }; }
function evalState(si, t, st) {
  const s = steps[si];
  for (let i = 0; i < NI; i++) { const a = s.snap[i], o = st.S[i]; for (let j = 0; j < NF; j++) o[j] = a[j]; }
  for (const tr of s.trk) interp(tr, t, st.S[tr.i], 2);
  if (s.rig) interp(s.rig, t, st.R, 0); else for (let j = 0; j < 6; j++) st.R[j] = s.rig0[j];
  return st;
}

const _t = new THREE.Matrix4(), _r = new THREE.Matrix4(), _ax = new THREE.Vector3();
function rigMatrix(group, R, out) {
  if (group === 'wall' || group === 'wallplane') return out.identity();
  out.makeTranslation(R[2], R[3], R[4]);
  if (group === 'head') {
    out.multiply(_t.makeTranslation(R[5] || 0, 0, R[1] + ZP));   // head lift, and its x offset (F1-F4: on the table in front)
    out.multiply(_r.makeRotationY(R[0] * DEG));
    out.multiply(_t.makeTranslation(0, 0, -ZP));
  }
  return out;
}
function worldMatrix(it, s, R, out) {
  rigMatrix(it.group, R, out);
  out.multiply(_t.makeTranslation(s[3], s[4], s[5]));
  if (it.ax && Math.abs(s[6]) > 1e-6) {
    out.multiply(_t.makeTranslation(it.hd.x, it.hd.y, it.hd.z));
    out.multiply(_r.makeRotationAxis(_ax.copy(it.ax), s[6] * DEG));
    out.multiply(_t.makeTranslation(-it.hd.x, -it.hd.y, -it.hd.z));
  }
  return out;
}
// the points of a wire's laid part [first, last vertex] in the world (bent like the tube)
function wirePts(it, v, m, seg) {
  const P = bentPts(it, v[7]);
  const j0 = seg ? seg[0] : 0, j1 = seg ? (seg[1] < 0 ? P.length - 1 : seg[1]) : P.length - 1;
  const out = [];
  for (let j = j0; j <= j1; j++) out.push(P[j].clone().applyMatrix4(m));
  return out;
}

// ------------------------------------------------------------------ parts introduction (P1..P6): one card per part
function cardAt(s, t) {
  let ci = 0;
  for (let j = 0; j < s.cards.length; j++) if (s.cards[j].t0 <= t + 1e-9) ci = j;
  return ci;
}
// make_assembly_video.intro_pose(): the camera turns about the part while the card is shown (start, end and focal point exported)
function introCam(c, u, k) {
  const foc = V(c.cam[2]);
  const o0 = V(c.cam[0]).sub(foc), o1 = V(c.cam[1]).sub(foc);
  const a0 = Math.atan2(o0.y, o0.x);
  let da = Math.atan2(o1.y, o1.x) - a0;
  da = Math.atan2(Math.sin(da), Math.cos(da));
  const a = a0 + da * u, rh = Math.hypot(o0.x, o0.y);
  return { pos: new THREE.Vector3(foc.x + rh * Math.cos(a) * k, foc.y + rh * Math.sin(a) * k, foc.z + o0.z * k), foc };
}
// where the part goes: left of the card (as in the video) or, on a narrow screen, above it
function introLayout() {
  const W = stage.clientWidth, H = stage.clientHeight, base = stage.getBoundingClientRect();
  const r = $('#icard').getBoundingClientRect();
  const narrow = stage.classList.contains('narrow');
  const reg = narrow ? { x: 0, y: 0, w: W, h: clamp(r.top - base.top - 4, H * 0.3, H) }
    : { x: 0, y: 0, w: clamp(r.left - base.left - 4, W * 0.35, W), h: H };
  return { W, H, reg, narrow, key: [W, H, Math.round(reg.w), Math.round(reg.h)].join(':') };
}
const UP = new THREE.Vector3(0, 0, 1);
// the video's distance, made longer when the part would not fit in the free part of this stage
function introFit(c, L) {
  c.fit = c.fit || {};
  if (c.fit[L.key]) return c.fit[L.key];
  const box = new THREE.Box3();
  if (c.fb) box.set(V(c.fb[0]), V(c.fb[1]));          // a measuring card: the part and its dimension lines
  else for (const i of (c.show.length ? c.show : c.ctx)) {
    const p = c.pull[i] || [0, 0, 0];
    box.union(_b.copy(items[i].box).applyMatrix4(_m.makeTranslation(p[0], p[1], p[2])));
  }
  const tanH = Math.tan(D.fov / 2 * DEG), asp = L.W / L.H, hx = L.reg.w / L.W, hy = L.reg.h / L.H;
  const corners = [];
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) corners.push(new THREE.Vector3(x, y, z));
  let k = 1;
  for (let pass = 0; pass < 3; pass++) {
    let need = 0;
    for (const u of [0, 0.5, 1]) {
      const pose = introCam(c, u, k);
      const fwd = pose.foc.clone().sub(pose.pos).normalize(), right = fwd.clone().cross(UP).normalize(), up = right.clone().cross(fwd);
      for (const q of corners) {
        const v = q.clone().sub(pose.pos), z = Math.max(1, v.dot(fwd));
        need = Math.max(need, Math.abs(v.dot(right) / z / (tanH * asp)) / hx, Math.abs(v.dot(up) / z / tanH) / hy);
      }
    }
    if (need <= 0.9) break;
    k *= need / 0.9;
  }
  c.fit[L.key] = k;
  return k;
}
let viewOff = '';
function setViewOffset(L) {
  if (!L) { if (viewOff) { camera.clearViewOffset(); viewOff = ''; } return; }
  // the middle of the free part of the stage; beside the card a little above the middle, as in the video (make_assembly_video.WIN_C)
  const nx = (L.reg.x + L.reg.w / 2) / L.W * 2 - 1, ny = 1 - (L.reg.y + L.reg.h / 2) / L.H * 2 - (L.narrow ? 0 : VID.win[1]);
  const ox = -nx * L.W / 2, oy = ny * L.H / 2, key = [L.W, L.H, ox.toFixed(1), oy.toFixed(1)].join(':');
  if (key === viewOff) return;
  camera.setViewOffset(L.W, L.H, ox, oy, L.W, L.H);
  viewOff = key;
}
const preloaded = new Set();
function preloadPhotos(s) {
  for (const c of s.cards) for (const p of c.photo) if (!preloaded.has(p)) { preloaded.add(p); const im = new Image(); im.src = p; }
}
function renderCard(s, ci) {
  const c = s.cards[ci], box = $('#icard');
  box.hidden = false;
  box.style.setProperty('--kc', VID.kinds[c.kind] || '');
  $('#ickind').textContent = c.kind;
  $('#icn').textContent = `${ci + 1} / ${s.cards.length}`;
  $('#icname').textContent = c.name;
  const ms = !!c.dims;
  box.classList.toggle('measure', ms);
  for (const id of ['#iccount', '#icuh', '#icuse']) $(id).hidden = ms;
  $('#icms').hidden = !ms;
  if (ms) {
    const ol = $('#icwhat');
    ol.textContent = '';
    for (const w of c.what) ol.append(el('li', '', nb(w)));
    $('#icaff').textContent = nb(c.aff);
    $('#icfix').textContent = nb(c.fix);
    $('#icmeta').hidden = true;
    $('#icph').hidden = true;
    box.classList.add('nophoto');
    box.setAttribute('aria-label', `받으면 잴 것 ${ci + 1} / ${s.cards.length}: ${c.name}`);
    fitCard();
    return;
  }
  $('#iccount').textContent = c.count ? `수량  ${c.count}` : '';
  $('#icuse').textContent = nb(c.use);
  const meta = $('#icmeta');
  meta.textContent = '';
  if (c.plate) meta.append(el('span', '', `출력  ${c.plate}`));
  if (c.size) meta.append(el('span', '', `크기  ${c.size} (설계값)`));
  meta.hidden = !meta.childElementCount;
  const ph = $('#icph');
  ph.textContent = '';
  if (c.photo.length) {
    const row = el('div', 'ic-imgs');
    c.photo.slice(0, 2).forEach((p, j) => {
      const im = el('img');
      im.src = p;
      im.alt = `${c.name} 판매 페이지 사진${c.photo.length > 1 ? ' ' + (j + 1) : ''}`;
      im.decoding = 'async';
      row.append(im);
    });
    ph.append(row, el('span', 'ic-cap', '판매 페이지 사진'));
  }
  ph.hidden = !c.photo.length;
  box.classList.toggle('nophoto', !c.photo.length);
  box.setAttribute('aria-label', `부품 카드 ${ci + 1} / ${s.cards.length}: ${c.name}`);
  fitCard();
}
// a long card on a low stage: smaller letters and photos before it has to scroll
function fitCard() {
  const box = $('#icard');
  if (box.hidden) return;
  box.classList.remove('tight', 'tighter');
  for (const k of ['tight', 'tighter']) {
    if (box.scrollHeight <= box.clientHeight + 1) break;
    box.classList.add(k);
  }
}

// ------------------------------------------------------------------ measuring cards (M1..M6): dimension lines on the part
// as make_assembly_video.draw_dims(): thin extension lines from the part, the line with an arrow head at each end (outside,
// pointing in, when the line is short) and its words in a box beside the middle of the line, away from the middle of the part
const dimsEl = $('#dims'), dimLabs = $('#dimlabs');
const SVGNS = 'http://www.w3.org/2000/svg';
const svgEl = (tag, cls) => { const e = document.createElementNS(SVGNS, tag); if (cls) e.setAttribute('class', cls); return e; };
let dimCard = null;
function setDims(c) {
  if (dimCard === c) return;
  dimCard = c;
  dimsEl.textContent = '';
  dimLabs.textContent = '';
  dimsEl.style.display = dimLabs.style.display = c ? '' : 'none';
  if (!c) return;
  c.dimEls = c.dims.map((d) => {
    const g = svgEl('g', 'dim');
    const E = { g, e1: svgEl('line', 'ext'), e2: svgEl('line', 'ext'), ln: svgEl('line', 'dl'), h1: svgEl('polygon', 'ah'), h2: svgEl('polygon', 'ah') };
    g.append(E.e1, E.e2, E.ln, E.h1, E.h2);
    dimsEl.append(g);
    E.lab = el('div', 'dimlab', d.t);
    dimLabs.append(E.lab);
    E.w = 0;
    return E;
  });
}
const _q = new THREE.Vector3();
function scr(a, W, H) { _q.set(a[0], a[1], a[2]).project(camera); return [(_q.x + 1) / 2 * W, (1 - _q.y) / 2 * H]; }
function svgLine(e, a, b) {
  e.setAttribute('x1', a[0].toFixed(1)); e.setAttribute('y1', a[1].toFixed(1));
  e.setAttribute('x2', b[0].toFixed(1)); e.setAttribute('y2', b[1].toFixed(1));
}
function drawDims(c, t, L) {
  setDims(c && c.dims ? c : null);
  if (!dimCard) return;
  const W = L.W, H = L.H, mid = scr(c.mid, W, H), AH = 10, AW = 4;
  c.dims.forEach((d, k) => {
    const E = c.dimEls[k], on = t >= d.t0 - 1e-6;
    E.g.style.display = E.lab.style.display = on ? '' : 'none';
    if (!on) return;
    const a = scr(d.a, W, H), b = scr(d.b, W, H), p = scr(d.p, W, H), q = scr(d.q, W, H);
    for (const [e, s0, e0] of [[E.e1, a, p], [E.e2, b, q]]) {
      const vx = e0[0] - s0[0], vy = e0[1] - s0[1], l = Math.hypot(vx, vy);
      e.style.display = l > 3 ? '' : 'none';
      if (l > 3) svgLine(e, [s0[0] + 2 * vx / l, s0[1] + 2 * vy / l], [e0[0] + 5 * vx / l, e0[1] + 5 * vy / l]);
    }
    const l = Math.hypot(q[0] - p[0], q[1] - p[1]);
    const ux = l > 1e-6 ? (q[0] - p[0]) / l : 1, uy = l > 1e-6 ? (q[1] - p[1]) / l : 0, nx = -uy, ny = ux;
    let heads;
    if (l >= 2.4 * AH) { svgLine(E.ln, p, q); heads = [[p, -ux, -uy], [q, ux, uy]]; }
    else { svgLine(E.ln, [p[0] - 18 * ux, p[1] - 18 * uy], [q[0] + 18 * ux, q[1] + 18 * uy]); heads = [[p, ux, uy], [q, -ux, -uy]]; }
    [E.h1, E.h2].forEach((h, j) => {
      const [tip, dx, dy] = heads[j], bx = tip[0] - dx * AH, by = tip[1] - dy * AH;
      h.setAttribute('points', `${tip[0].toFixed(1)},${tip[1].toFixed(1)} ${(bx + nx * AW).toFixed(1)},${(by + ny * AW).toFixed(1)} ${(bx - nx * AW).toFixed(1)},${(by - ny * AW).toFixed(1)}`);
    });
    if (!E.w) { E.w = E.lab.offsetWidth; E.h = E.lab.offsetHeight; }
    const mx = (p[0] + q[0]) / 2, my = (p[1] + q[1]) / 2;
    const sg = (mx - mid[0]) * nx + (my - mid[1]) * ny >= 0 ? 1 : -1, sx = sg * nx, sy = sg * ny;
    const off = Math.abs(sx) * E.w / 2 + Math.abs(sy) * E.h / 2 + 5;
    // the words stay in the free part of the stage (not under the card)
    const cx = clamp(mx + sx * off, L.reg.x + E.w / 2 + 4, L.reg.x + L.reg.w - E.w / 2 - 4);
    const cy = clamp(my + sy * off, L.reg.y + E.h / 2 + 4, L.reg.y + L.reg.h - E.h / 2 - 4);
    E.lab.style.transform = `translate(${(cx - E.w / 2).toFixed(1)}px, ${(cy - E.h / 2).toFixed(1)}px)`;
  });
}

// ------------------------------------------------------------------ timeline of a step (detailed mode slows down every action)
function timeline(si, detail) {
  const s = steps[si], segs = [];
  let d = 0;
  const push = (dur, t0, t1, cam, act) => { if (dur <= 1e-6) return; segs.push({ d0: d, d1: d + dur, t0, t1, cam, act }); d += dur; };
  if (s.intro) {                         // the cards one after another; detailed mode gives each one time to read
    const acts = s.cards.map((c, i) => ({ k: 'card', items: [], t0: c.t0, t1: c.t1, s: c.t0, e: c.t1, text: c.name, card: i }));
    if (!detail) {
      push(s.dur, 0, s.dur, { type: 'card' }, -1);
      return { si, segs, total: d, acts, starts: acts.map((a) => a.t0), plain: true, intro: true };
    }
    const starts = [];
    acts.forEach((a, i) => {
      const c = s.cards[i];
      starts.push(d);
      push(Math.max(c.dims ? MEASURE_MIN(c) : CARD_MIN, a.t1 - a.t0), a.t0, a.t1, { type: 'card' }, i);
    });
    return { si, segs, total: d, acts, starts, intro: true };
  }
  const acts = s.acts.map((a) => Object.assign({}, a));
  if (s.code === 'A1') {
    push(Math.max(s.dur, 9), 0, s.dur, { type: 'view' }, -1);
    return { si, segs, total: d, acts, starts: [] };
  }
  if (!detail || !acts.length) {
    push(s.dur, 0, s.dur, { type: 'view' }, -1);
    const starts = acts.map((a) => a.t0);
    acts.forEach((a) => { a.s = a.t0; a.e = a.t1; });
    return { si, segs, total: d, acts, starts, plain: true };
  }
  let prevE = 0, lastFocus = -1;
  const starts = [];
  acts.forEach((a, i) => {
    const sI = Math.max(a.t0, prevE), eI = Math.max(sI, a.t1);
    a.s = sI; a.e = eI;
    if (sI > prevE + 1e-6) push(sI - prevE, prevE, sI, lastFocus < 0 ? { type: 'view' } : { type: 'act', i: lastFocus }, -1);
    const focus = a.k !== 'move' && a.items.length > 0;
    const P = PACE[a.k] || PACE.part;
    starts.push(d);
    if (focus) push(REDUCE ? 0.05 : P.a, sI, sI, { type: 'to', i }, i);
    else if (lastFocus >= 0) push(0.8, sI, sI, { type: 'toView', i: lastFocus }, i);
    push(Math.max(P.min, eI - sI), sI, eI, focus ? { type: 'act', i } : { type: 'view' }, i);
    push(P.r, eI, eI, focus ? { type: 'act', i } : { type: 'view' }, i);
    lastFocus = focus ? i : -1;
    prevE = eI;
  });
  if (s.rv && s.rv[0] >= prevE - 1e-6) {   // 12-21: the look around at the end of a wiring step is seen from the step's own view
    const rv = s.rv[0];
    if (rv > prevE + 1e-6) push(rv - prevE, prevE, rv, lastFocus < 0 ? { type: 'view' } : { type: 'act', i: lastFocus }, -1);
    if (lastFocus >= 0) push(1.0, rv, rv, { type: 'toView', i: lastFocus }, -1);
    push(s.dur - rv, rv, s.dur, { type: 'view' }, -1);
    return { si, segs, total: d, acts, starts };
  }
  if (s.dur > prevE + 1e-6) push(s.dur - prevE, prevE, s.dur, lastFocus < 0 ? { type: 'view' } : { type: 'act', i: lastFocus }, -1);
  if (lastFocus >= 0) push(1.0, s.dur, s.dur, { type: 'toView', i: lastFocus }, -1);
  return { si, segs, total: d, acts, starts };
}
function segAt(tl, x) {
  const sg = tl.segs;
  if (x <= 0) return sg[0];
  let lo = 0, hi = sg.length - 1;
  while (lo < hi) { const m = (lo + hi) >> 1; if (sg[m].d1 <= x) lo = m + 1; else hi = m; }
  return sg[lo];
}
function stepTime(seg, x) {
  if (seg.t1 <= seg.t0) return seg.t0;
  return seg.t0 + (seg.t1 - seg.t0) * clamp((x - seg.d0) / (seg.d1 - seg.d0), 0, 1);
}
function actAt(tl, x, t) {
  if (tl.intro) return cardAt(steps[tl.si], t);
  if (!tl.plain) return segAt(tl, x).act;
  let cur = -1;
  tl.acts.forEach((a, i) => { if (t >= a.t0 - 0.02 && t <= a.t1 + 0.25) cur = i; });
  return cur;
}

// ------------------------------------------------------------------ camera poses
function aspectK() { const a = camera.aspect; return a >= 16 / 9 ? 1 : Math.pow((16 / 9) / a, 0.8); }
function V(a) { return new THREE.Vector3(a[0], a[1], a[2]); }
function viewPose(si, t) {
  const s = steps[si];
  const v = s.code === 'A1' ? VIEW_ALL : s.view;
  const foc = V(v[1]), off = V(v[0]).sub(foc);
  let orbit = s.orbit ? s.orbit * ease(t / s.dur) : 0;
  if (s.code === 'A1') orbit = 60 * t / s.dur;
  if (s.rv && t > s.rv[0]) orbit += 360 * ease((t - s.rv[0]) / (s.rv[1] - s.rv[0]));   // 12-21: once round the wires of the step
  if (orbit) off.applyAxisAngle(new THREE.Vector3(0, 0, 1), orbit * DEG);
  return { pos: foc.clone().add(off.multiplyScalar(aspectK())), foc };
}
const scratch = makeState();
const _m = new THREE.Matrix4(), _b = new THREE.Box3();
// the box around what an action handles at time t; for a cable laid part by part only the part laid now
function focusBox(si, a, t, st) {
  evalState(si, t, st);
  const box = new THREE.Box3();
  for (const n of a.items) {
    const i = nameIndex[n];
    if (i == null) continue;
    const it = items[i], v = st.S[i];
    worldMatrix(it, v, st.R, _m);
    if (it.pts) {
      const pb = new THREE.Box3().setFromPoints(wirePts(it, v, _m, a.seg));
      box.union(pb.expandByScalar(it.d.r));
    } else box.union(_b.copy(it.box).applyMatrix4(_m));
  }
  return box;
}
function closePose(tl, ai) {
  const a = tl.acts[ai];
  const key = 'c' + ai + ':' + camera.aspect.toFixed(3);
  if (tl.cache && tl.cache[key]) return tl.cache[key];
  const box = focusBox(tl.si, a, a.e, scratch);
  const s = steps[tl.si];
  const foc = box.isEmpty() ? V(s.view[1]) : box.getCenter(new THREE.Vector3());
  const rad = box.isEmpty() ? 50 : box.getSize(new THREE.Vector3()).length() / 2;
  const dir = V(s.view[0]).sub(V(s.view[1]));
  const vd = dir.length();
  dir.normalize();
  let dist = rad / Math.tan(D.fov / 2 * DEG) * 1.3;
  dist = clamp(dist, NEAR[a.k] || 150, vd * 0.9);
  dist = Math.max(dist, vd * 0.4);
  const pose = { pos: foc.clone().addScaledVector(dir, dist * aspectK()), foc };
  tl.cache = tl.cache || {};
  tl.cache[key] = pose;
  return pose;
}
function lerpPose(a, b, w) { return { pos: a.pos.clone().lerp(b.pos, w), foc: a.foc.clone().lerp(b.foc, w) }; }
function poseAt(tl, x, depth) {
  depth = depth || 0;
  if (x < 0 || depth > 4) return viewPose(tl.si, 0);
  const seg = segAt(tl, x);
  const t = stepTime(seg, x);
  const c = seg.cam;
  if (c.type === 'view') return viewPose(tl.si, t);
  if (c.type === 'act') return closePose(tl, c.i);
  const w = ease((x - seg.d0) / (seg.d1 - seg.d0));
  const from = poseAt(tl, seg.d0 - 1e-4, depth + 1);
  return lerpPose(from, c.type === 'to' ? closePose(tl, c.i) : viewPose(tl.si, t), w);
}

// ------------------------------------------------------------------ player state
const ui = {
  si: 0, x: 0, tl: null, playing: false, speed: +store.get('speed', 1), detail: store.get('detail', true), auto: store.get('auto', true),
  follow: true, entry: null, dirty: true, wait: 0, act: -2, hlKey: null, hlUntil: 0, plateHl: null, tab: 'act', card: -1,
};
const live = makeState();

function goStep(si, opt) {
  opt = opt || {};
  si = clamp(si, 0, steps.length - 1);
  const fromPose = { pos: camera.position.clone(), foc: controls.target.clone() };
  const cut = !!(steps[ui.si] && steps[ui.si].intro) || !!steps[si].intro;     // the video cuts into and out of the cards
  ui.si = si;
  ui.tl = timeline(si, ui.detail);
  ui.x = opt.x || 0;
  ui.act = -2;
  ui.wait = 0;
  ui.plateHl = null;
  ui.follow = true;
  ui.card = -1;
  $('#follow').hidden = true;
  ui.entry = opt.instant || REDUCE || cut ? null : { from: fromPose, t0: performance.now() };
  const intro = !!steps[si].intro;
  stage.classList.toggle('intro', intro);
  if (!intro) { $('#icard').hidden = true; setViewOffset(null); setDims(null); headLight.intensity = HEAD; }
  else { preloadPhotos(steps[si]); headLight.intensity = HEAD_CARD; }
  if (opt.play != null) setPlaying(opt.play);
  try { history.replaceState(null, '', '#' + steps[si].code); } catch (e) { /* file:// */ }
  store.set('step', steps[si].code);
  renderHead();
  renderTicks();
  renderActs();
  renderUses();
  renderList();
  ui.dirty = true;
}
function setPlaying(p) {
  ui.playing = p;
  $('#playi').textContent = p ? '❚❚' : '▶';
  $('#playl').textContent = p ? '멈춤' : '재생';
  ui.dirty = true;
}
function rebuildTimeline() {
  const tl = ui.tl;
  const seg = segAt(tl, ui.x);
  const t = stepTime(seg, ui.x);
  ui.tl = timeline(ui.si, ui.detail);
  // keep the same step time
  let x = 0;
  for (const sg of ui.tl.segs) { if (t >= sg.t0 && t <= sg.t1) { x = sg.t1 > sg.t0 ? sg.d0 + (t - sg.t0) / (sg.t1 - sg.t0) * (sg.d1 - sg.d0) : sg.d0; break; } }
  ui.x = x;
  renderTicks();
  ui.dirty = true;
}

// ------------------------------------------------------------------ per-frame update
const labelsEl = $('#labels');
const labelPool = [];
let labQ = [];
function label(i, text, p, cls) {
  let e = labelPool[i];
  if (!e) {
    e = el('div', 'lab');
    e.append(el('i', 'dot'), el('i', 'ln'), el('span', 't'));
    labelsEl.append(e);
    labelPool[i] = e;
  }
  const v = p.clone().project(camera);
  if (v.z > 1 || v.z < -1 || Math.abs(v.x) > 1.02 || Math.abs(v.y) > 1.02) { e.style.display = 'none'; return; }
  e.style.display = '';
  const c = 'lab' + (cls ? ' ' + cls : '');
  if (e.className !== c) { e.className = c; e._w = 0; }
  const t = e.lastChild;
  if (t.textContent !== text) { t.textContent = text; e._w = 0; }
  const has = (k) => !!cls && cls.split(' ').includes(k);
  labQ.push({ e, x: (v.x + 1) / 2 * stage.clientWidth, y: (1 - v.y) / 2 * stage.clientHeight, pri: has('tag') ? 2 : has('act') ? 1 : 0,
    end: has('end'), tag: has('tag'), left: has('left') });
}
function hideLabels(from) { for (let i = from; i < labelPool.length; i++) labelPool[i].style.display = 'none'; }
function boxIn(node, base) {
  if (!node || node.hidden) return null;
  const r = node.getBoundingClientRect();
  return r.width ? { x: r.left - base.left, y: r.top - base.top, w: r.width, h: r.height } : null;
}
function overlap(a, list) {
  let s = 0;
  for (const b of list) {
    const ox = Math.min(a.x + a.w + 3, b.x + b.w) - Math.max(a.x - 3, b.x);
    const oy = Math.min(a.y + a.h + 3, b.y + b.h) - Math.max(a.y - 3, b.y);
    if (ox > 0 && oy > 0) s += ox * oy;
  }
  return s;
}
// tags sit just above their point; labels go above-right of their point (left of it for side 'left') unless that covers
// another label or a card, then the next free place
function layoutLabels() {
  const W = stage.clientWidth, H = stage.clientHeight, base = stage.getBoundingClientRect();
  const taken = [];
  for (const n of [$('#actnow'), $('#info'), $('#follow'), ...$('#notes').children]) {
    if (n.parentNode === $('#notes') && !n.classList.contains('on')) continue;
    const r = boxIn(n, base);
    if (r) taken.push(r);
  }
  labQ.sort((a, b) => b.pri - a.pri);
  for (const L of labQ) {
    const e = L.e, t = e.lastChild;
    if (!e._w) { e._w = t.offsetWidth; e._h = t.offsetHeight; }
    const bw = e._w, bh = e._h, g = 12, up = -14 - bh, dn = 12, left = -g - bw;
    let best = null;
    if (L.tag) {                          // just above the point; when ports sit close (narrow screen), one row higher or below
      let bestS = Infinity;
      for (const dy of [-7 - bh, -10 - 2 * bh, 7, 10 + bh]) {
        const r = { x: clamp(L.x - bw / 2, 4, W - bw - 4), y: clamp(L.y + dy, 4, H - bh - 4), w: bw, h: bh };
        const sc = overlap(r, taken);
        if (sc < bestS) { bestS = sc; best = r; }
        if (sc === 0) break;
      }
    } else {
      const c = L.end ? [[g, dn], [left, dn], [g, up], [left, up]] : L.left ? [[left, up], [left, dn], [g, up], [g, dn]]
        : [[g, up], [left, up], [g, dn], [left, dn]];
      for (let k = 1; k <= 3; k++) {
        const d = k * (bh + 6);
        if (L.end) c.push([g, dn + d], [left, dn + d], [g, up - d], [left, up - d]);
        else if (L.left) c.push([left, up - d], [left, dn + d], [g, up - d], [g, dn + d]);
        else c.push([g, up - d], [left, up - d], [g, dn + d], [left, dn + d]);
      }
      let bestS = Infinity;
      for (const [dx, dy] of c) {
        const r = { x: clamp(L.x + dx, 4, W - bw - 4), y: clamp(L.y + dy, 4, H - bh - 4), w: bw, h: bh };
        const sc = overlap(r, taken) + 2 * (Math.abs(r.x - L.x - dx) + Math.abs(r.y - L.y - dy));
        if (sc < bestS) { bestS = sc; best = r; if (sc === 0) break; }
      }
    }
    taken.push(best);
    const bx = best.x - L.x, by = best.y - L.y;
    e.style.transform = `translate(${L.x.toFixed(1)}px, ${L.y.toFixed(1)}px)`;
    t.style.transform = `translate(${bx.toFixed(1)}px, ${by.toFixed(1)}px)`;
    const nx = clamp(0, bx, bx + bw), ny = clamp(0, by, by + bh), len = Math.hypot(nx, ny), ln = e.children[1];
    ln.style.display = (L.tag && by > -9 - bh && by < 0) || len < 3 ? 'none' : '';
    ln.style.width = len.toFixed(1) + 'px';
    ln.style.transform = `rotate(${Math.atan2(ny, nx).toFixed(4)}rad)`;
  }
  labQ = [];
}

// parts that stand between the close-up camera and the part at hand fade while the camera is near
function camFocus(tl, x) {
  if (tl.plain || tl.intro) return null;
  const seg = segAt(tl, x), c = seg.cam;
  const w = () => ease((x - seg.d0) / Math.max(1e-6, seg.d1 - seg.d0));
  if (c.type === 'act') return { i: c.i, f: 1 };
  if (c.type === 'to') return { i: c.i, f: w() };
  if (c.type === 'toView' && c.i >= 0) return { i: c.i, f: 1 - w() };
  return null;
}
function occluders(tl, ai) {
  const key = 'o' + ai + ':' + camera.aspect.toFixed(3);
  tl.cache = tl.cache || {};
  if (tl.cache[key]) return tl.cache[key];
  const a = tl.acts[ai];
  const pose = closePose(tl, ai);
  const box = focusBox(tl.si, a, a.e, scratch);
  const out = new Set();
  tl.cache[key] = out;
  if (box.isEmpty()) return out;
  const st = scratch, focus = new Set(a.items.map((n) => nameIndex[n]));
  const cand = [];
  for (const it of items) {
    const v = st.S[it.i];
    if (focus.has(it.i) || v[0] < 0.5 || v[1] < 0.3) continue;
    worldMatrix(it, v, st.R, it.mesh.matrix);
    it.mesh.matrixWorld.copy(it.mesh.matrix);
    cand.push(it.mesh);
  }
  const c = box.getCenter(new THREE.Vector3()), h = box.getSize(new THREE.Vector3()).multiplyScalar(0.3);
  const pts = [c];
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) pts.push(c.clone().add(new THREE.Vector3(sx * h.x, sy * h.y, sz * h.z)));
  const count = new Map();
  let blocked = 0;
  for (const p of pts) {
    const dir = p.clone().sub(pose.pos), far = dir.length() - 1;
    ray.set(pose.pos, dir.normalize());
    ray.far = far;
    const hits = ray.intersectObjects(cand, false);
    if (hits.length) blocked++;
    new Set(hits.map((x) => x.object.userData.i)).forEach((i) => count.set(i, (count.get(i) || 0) + 1));
  }
  ray.far = Infinity;
  // fade only when the part at hand is mostly hidden, and only what hides it
  if (blocked / pts.length >= 0.6) count.forEach((n, i) => { if (n / pts.length >= 0.3) out.add(i); });
  return out;
}

const ray = new THREE.Raycaster();
const ghostMat = new THREE.MeshBasicMaterial({ color: HL, transparent: true, opacity: 0.35, depthTest: false, depthWrite: false });
function ghostOf(it) {
  if (!it.ghost) {
    it.ghost = new THREE.Mesh(it.mesh.geometry, ghostMat);
    it.ghost.matrixAutoUpdate = false;
    it.ghost.renderOrder = 10;
    scene.add(it.ghost);
  }
  return it.ghost;
}
function setLook(it, op, lit) {
  const tr = op < 0.999;
  if (it.mat.opacity !== op || it.mat.transparent !== tr) { it.mat.opacity = op; it.mat.transparent = tr; it.mat.depthWrite = !tr; it.mat.needsUpdate = true; }
  it.mat.emissive.setRGB(lit ? HL.r * 0.28 : 0, lit ? HL.g * 0.28 : 0, lit ? HL.b * 0.28 : 0);
  if (it.faceMat && (it.faceMat.opacity !== op || it.faceMat.transparent !== tr)) {
    it.faceMat.opacity = op; it.faceMat.transparent = tr; it.faceMat.depthWrite = !tr; it.faceMat.needsUpdate = true;
  }
  if (lit) {
    const g = ghostOf(it);
    g.geometry = it.mesh.geometry;
    g.matrix.copy(it.mesh.matrix);
    g.matrixWorldNeedsUpdate = true;
    g.visible = true;
  } else if (it.ghost) it.ghost.visible = false;
}
function hlSet(now) {
  const hl = new Set();
  if (ui.hlKey && (byKey[ui.hlKey] || []).length && now < ui.hlUntil) byKey[ui.hlKey].forEach((i) => hl.add(i));
  if (ui.hlKey && now >= ui.hlUntil) ui.hlKey = null;
  return hl;
}
function followCamera(now, pose) {
  if (ui.entry) {
    const w = ease((now - ui.entry.t0) / 1200);
    pose = lerpPose(ui.entry.from, pose, w);
    if (w >= 1) ui.entry = null;
  }
  camera.position.copy(pose.pos);
  controls.target.copy(pose.foc);
  camera.lookAt(pose.foc);
}
function showTime(tl) {
  const tlEl = $('#tl');
  if (document.activeElement !== tlEl) tlEl.value = String(Math.round(ui.x / tl.total * 1000));
  $('#time').textContent = `${ui.x.toFixed(1)} / ${tl.total.toFixed(1)}초`;
}

// a parts card: only that part where it sits in the built receiver (screws pulled out), the parts around it faint
function updateIntro(now, s, t) {
  const tl = ui.tl;
  const ci = cardAt(s, t), c = s.cards[ci];
  if (ui.card !== ci) { ui.card = ci; renderCard(s, ci); }
  const u = clamp((t - c.t0) / Math.max(1e-6, c.t1 - c.t0), 0, 1);
  const hl = hlSet(now);
  for (let i = 0; i < NI; i++) {
    const it = items[i];
    const vis = c.showSet.has(i) || c.ctxSet.has(i);
    it.mesh.visible = vis;
    if (!vis) { if (it.ghost) it.ghost.visible = false; continue; }
    const p = c.pull[i];
    it.mesh.matrix.makeTranslation(p ? p[0] : 0, p ? p[1] : 0, p ? p[2] : 0);
    it.mesh.matrixWorldNeedsUpdate = true;
    if (it.pts) setShape(it, 1, 0, 0);
    setLook(it, c.showSet.has(i) ? it.d.o : c.co, hl.has(i));
  }
  ghostMat.opacity = 0.26 + 0.14 * Math.sin(now / 180);
  const L = introLayout();
  setViewOffset(L);
  if (ui.follow) followCamera(now, introCam(c, u, introFit(c, L)));
  camera.updateMatrixWorld();
  drawDims(c, t, L);
  hideLabels(0);
  labQ = [];
  renderNotes(t);
  if (ci !== ui.act) { ui.act = ci; renderAct(null, ci); markAct(ci); }
  showTime(tl);
  renderer.render(scene, camera);
}

function update(now) {
  const tl = ui.tl, s = steps[ui.si];
  const seg = segAt(tl, ui.x);
  const t = stepTime(seg, ui.x);
  if (s.intro) { updateIntro(now, s, t); return; }
  const isA1 = s.code === 'A1';
  evalState(ui.si, t, live);
  const S = live.S, R = live.R;
  const act = actAt(tl, ui.x, t);
  const a = act >= 0 ? tl.acts[act] : null;
  const focusSet = new Set();
  if (a && a.k !== 'move') a.items.forEach((n) => { if (nameIndex[n] != null) focusSet.add(nameIndex[n]); });
  const hl = hlSet(now);
  let plateSet = null;
  if (isA1 && ui.plateHl) {
    plateSet = new Set();
    items.forEach((it) => { if (ui.plateHl.includes(codeOf(it.k))) plateSet.add(it.i); });
  }
  const cf = !isA1 && ui.follow ? camFocus(tl, ui.x) : null;
  const occ = cf && cf.f > 0.01 ? occluders(tl, cf.i) : null;
  const wnow = isA1 ? null : wiresNow(s, t);   // 12-21: the wire being plugged thicker, the wires plugged before paler (as in the video)
  for (let i = 0; i < NI; i++) {
    const it = items[i];
    let st = S[i];
    let vis = st[0] > 0.5, op = st[1];
    if (isA1) {
      const show = it.printed && (!['H21', 'H22', 'W1'].includes(it.k) || (plateSet && plateSet.has(i)));
      st = it.k === 'W1' ? [1, 1, 1, 0, 0, 0, 0, 0] : FINAL[i];
      vis = show;
      op = plateSet && !plateSet.has(i) ? 0.16 : 1;
    }
    if (occ && occ.has(i) && !focusSet.has(i)) op *= 1 - 0.6 * cf.f;
    it.mesh.visible = vis;
    if (!vis) { if (it.ghost) it.ghost.visible = false; continue; }
    worldMatrix(it, st, R, it.mesh.matrix);
    it.mesh.matrixWorldNeedsUpdate = true;
    if (it.pts) setShape(it, st[2], st[7], wnow ? (wnow.has(i) ? 1 : 2) : 0);
    // an electric wire keeps its own colour while it is plugged (its thickness marks it); other things glow
    setLook(it, op, (focusSet.has(i) && !(it.elec && wnow)) || hl.has(i) || (plateSet && plateSet.has(i)));
  }
  ghostMat.opacity = 0.26 + 0.14 * Math.sin(now / 180);

  // camera.  12-21: beside the list of wires (on the right of a wide stage) the picture stands in the free part, as in the video
  const sw = stage.clientWidth, lw = s.wl && !isA1 && sw >= 700 ? $('#notes').offsetWidth : 0;
  setViewOffset(lw ? { W: sw, H: stage.clientHeight, reg: { x: 0, y: 0, w: sw - lw - 12, h: stage.clientHeight }, narrow: true } : null);
  if (ui.follow) followCamera(now, poseAt(tl, ui.x));
  camera.updateMatrixWorld();

  // labels: the step's own (as in the video: from t0 to t1, port tags only while their port faces the camera),
  // then the action at hand
  let li = 0;
  const said = new Set();
  if (!isA1) {
    const hm = rigMatrix('head', R, new THREE.Matrix4()), cam = camera.position;
    const round = s.rv && t >= s.rv[0] && t < s.rv[1];   // 12-21: no labels while the camera goes round the wires
    for (const lab of s.labels) {
      if (round || t < lab.t0 || (lab.t1 != null && t >= lab.t1)) continue;
      const p = lab.k ? V(interp(lab.k, t, [0, 0, 0], 0)) : V(lab.p);
      if (!lab.base) p.applyMatrix4(hm);
      if (lab.n && lab.n[0] * (cam.x - p.x) + lab.n[1] * (cam.y - p.y) + lab.n[2] * (cam.z - p.z) <= 0) continue;
      label(li++, lab.t, p, lab.tag ? 'tag' : lab.side === 'left' ? 'left' : '');
      said.add(lab.t);
    }
  }
  if (a && a.k !== 'move' && !a.seg) {   // a cable laid in parts (D7, D10): the step's own labels name its ends, as in the video
    const first = items[nameIndex[a.items[0]]];
    if (first && first.mesh.visible) {
      if (first.pts && (a.k === 'wire' || a.k === 'plug')) {
        const nf = info[first.k];
        const P = wirePts(first, S[first.i], first.mesh.matrix);
        const p0 = P[0], p1 = P[P.length - 1];
        const park = first.d.n.endsWith('_park');
        const ta = first.d.ea || nf.a, tb = park ? '끝은 위로 빼 둠' : first.d.eb || nf.b;   // ea, eb: one part of a base wire (F1-F7)
        // an end the step's own label already names is not named twice
        if (!said.has(ta)) label(li++, ta, a.k === 'plug' ? p1 : p0, 'act');
        if (!said.has(tb)) label(li++, tb, a.k === 'plug' ? p0 : p1, 'act end');
      } else {
        const box = new THREE.Box3();
        a.items.forEach((n) => { const j = nameIndex[n]; if (j != null && items[j].mesh.visible) box.union(_b.copy(items[j].box).applyMatrix4(items[j].mesh.matrix)); });
        if (!box.isEmpty()) {
          const c = box.getCenter(new THREE.Vector3());
          c.z = box.max.z;
          label(li++, shortText(a), c, 'act');
        }
      }
    }
  }
  hideLabels(li);
  layoutLabels();

  // notes (check lists), current action card, timeline
  renderNotes(t);
  if (act !== ui.act) { ui.act = act; renderAct(a, act); markAct(act); }
  showTime(tl);
  renderer.render(scene, camera);
}

function shortText(a) {
  const n = info[items[nameIndex[a.items[0]]].k];
  if (a.k === 'screw') return `${n.name} ${a.i}/${a.of}` + ({ part: ' · 2~3바퀴만', finish: ' · 마저 조이기', out: ' · 풀기', full: '' }[a.how] || '');
  if (a.k === 'nut') return `${n.name} ${a.i}/${a.of}`;
  if (a.k === 'turn') return '돌려 잠그기';
  return a.text.length > 34 ? a.text.slice(0, 33) + '…' : a.text;
}
function codeOf(k) { const m = /^([HBW]\d+)/.exec(k); return m ? m[1] : k; }

// ------------------------------------------------------------------ UI pieces
function renderHead() {
  const s = steps[ui.si];
  $('#scode').textContent = s.code;
  $('#stitle').textContent = s.short;
  $('#stext').textContent = s.code === 'A1' ? A1_TEXT : s.text;
  $('#prev').disabled = ui.si === 0;
  $('#next').disabled = ui.si === steps.length - 1;
  renderExtras();
  document.title = `${s.code} ${s.short} · DeteCam 수신기 조립`;
}
function renderTicks() {
  const box = $('#ticks');
  box.textContent = '';
  const tl = ui.tl;
  tl.starts.forEach((x, i) => {
    const e = el('i');
    const pos = tl.plain ? x / steps[ui.si].dur : x / tl.total;
    e.style.left = (pos * 100).toFixed(2) + '%';
    e.dataset.i = i;
    box.append(e);
  });
}
// a check list: each line appears at its time (all of them at the end of the step)
function renderNotes(t) {
  const s = steps[ui.si], box = $('#notes');
  const rows = s.note.length ? s.note : s.wl || [];
  if (box.dataset.si !== String(ui.si)) {
    box.textContent = '';
    box.dataset.si = String(ui.si);
    for (const n of rows) {
      const e = el('div', n[2] ? 'n w' : 'n');
      if (n[2]) { const sw = el('i', 'sw'); sw.style.background = css(n[2]); e.append(sw); }   // 12-21: a wire that is in, in its colour
      e.append(document.createTextNode(n[1]));
      box.append(e);
    }
    box.classList.toggle('many', rows.length > 6);
  }
  [...box.children].forEach((c, i) => c.classList.toggle('on', t >= rows[i][0] || t >= s.dur - 0.01));
}
function renderAct(a, i) {
  const box = $('#actnow');
  if (!a) { box.hidden = true; return; }
  box.hidden = false;
  box.textContent = '';
  const tl = ui.tl;
  box.append(el('div', 'k', `동작 ${i + 1} / ${tl.acts.length} · ${KIND_TAG[a.k] || ''}`));
  const m = el('div', 'm');
  const first = a.items.length ? items[nameIndex[a.items[0]]] : null;
  if (first && first.elec && (a.k === 'wire' || a.k === 'plug')) {   // 12-21: the wire being plugged, in its colour
    const sw = el('i', 'sw');
    sw.style.background = css(first.d.c);
    m.append(sw);
  }
  m.append(document.createTextNode(a.text));
  box.append(m);
  const sub = actSub(a);
  if (sub) box.append(el('div', 's', sub));
}
// 12-21: what the wire colours mean (hardware/배선표.md 0절), for every step that lays a wire
function legendBox() {
  const box = el('div', 'wlegend');
  box.append(el('b', '', '선 색'));
  for (const [text, cols] of WIRES.legend) {
    const e = el('span', 'lg');
    for (const c of cols) { const sw = el('i', 'sw'); sw.style.background = css(c); e.append(sw); }
    e.append(document.createTextNode(text));
    box.append(e);
  }
  return box;
}
// ... and the bought parts that come in first in this step: seller photo and name
function partsBox(s) {
  const box = el('div', 'sparts');
  box.append(el('div', 'h', '이번 단계 부품'));
  for (const [name, photo] of s.parts) {
    const r = el('div', 'r'), im = el('img');
    im.src = photo;
    im.alt = '';
    r.append(im, el('span', '', name));
    box.append(r);
  }
  box.append(el('div', 'f', '사진: 판매 페이지 사진 (우리 부품 사진이 아님)'));
  return box;
}
function renderExtras() {                 // on the stage: the legend only (the parts of the step stand on top of the '이 단계' list)
  const s = steps[ui.si], box = $('#extras');
  box.textContent = '';
  if (s.wev && WIRES.legend.length) box.append(legendBox());
  box.hidden = !box.childElementCount;
}
function actSub(a) {
  const first = a.items.length ? items[nameIndex[a.items[0]]] : null;
  const nf = first ? info[first.k] : null;
  if (!nf) return '';
  if (a.k === 'screw') return [a.where || nf.note, nf.tight].filter(Boolean).join(' · ');
  if (a.k === 'nut') return a.where ? `${a.where} 자리` : nf.note.split('. ')[0];
  if (a.k === 'wire' || a.k === 'plug') {
    const c = nf.cable || '';
    if (a.items.length < 2) return c;
    // a bundle of antenna cables (D7, D10): the computed lengths of all of them, not just the first
    const mm = a.items.map((n) => +(((info[items[nameIndex[n]].k] || {}).cable || '').match(/셈 길이 (\d+) mm/) || [0, 0])[1]);
    return mm.every((v) => v > 0) ? c.replace(/셈 길이 \d+ mm/, `셈 길이 ${Math.min(...mm)}~${Math.max(...mm)} mm`) : c;
  }
  return '';
}
function markAct(i) {
  document.querySelectorAll('#p-act .row[data-a]').forEach((r) => {
    const on = +r.dataset.a === i;
    r.setAttribute('aria-current', on ? 'true' : 'false');
    if (on && ui.tab === 'act' && ui.playing) r.scrollIntoView({ block: 'nearest', behavior: REDUCE ? 'auto' : 'smooth' });
  });
  document.querySelectorAll('#ticks i').forEach((e) => e.classList.toggle('on', +e.dataset.i === i));
}

function renderGuide(p) {
  p.append(el('p', 'hint', '완성된 모습입니다. 쓰는 법:'));
  const ol = el('ol', 'guide');
  [
    ['재생', '을 누르면(스페이스 키) 조립 영상과 같은 순서로 움직입니다. P 부품 소개, M 받으면 잴 것, A1 출력부터 H2 벽에 걸기까지 한 단계가 끝나면 다음 단계로 넘어갑니다.'],
    ['부품 소개(P1~P6)', '에서는 부품을 하나씩 따로 보여 주고, 옆 카드에 이름 · 수량 · 용도와 판매 페이지 사진이 나옵니다. 흐리게 보이는 것은 그 부품이 들어가는 자리 둘레입니다.'],
    ['받으면 잴 것(M1~M6)', '에서는 사서 받은 부품 가운데 출력 판 모양을 정하는 곳을 분홍 치수선으로 보여 줍니다. 숫자는 CAD에 넣은 설계값이고, 잰 값이 다르면 그 판을 뽑기 전에 CAD를 고칩니다. 판을 뽑는 차례(08 · 03 · 04 · 02 · 01 · 11판)로 놓았습니다.'],
    ['자세히', '를 켜 두면 나사 · 너트 · 선 하나마다 카메라가 가까이 가서 천천히 보여 주고, 부품 카드도 읽을 시간을 줍니다. 끄면 조립 영상과 같은 빠르기입니다.'],
    ['이 단계', ' 탭에는 지금 단계의 동작(부품 소개에서는 카드)이 차례대로 있습니다. 줄을 누르면 그 동작부터 다시 봅니다.'],
    ['부품을 누르면', ' 이름, 하는 일, 나사 규격과 조이는 정도가 나옵니다. 준비물 탭은 이 단계에서 쓰는 것, 부품 사전은 전체 목록입니다.'],
    ['화면을 끌면', ' 돌려 볼 수 있고, 휠이나 두 손가락으로 크기를 바꿉니다. 카메라 다시 따라가기를 누르면 원래대로 돌아옵니다.'],
    ['← →', ' 키로 이전 · 다음 단계로 갑니다.'],
  ].forEach(([b, t]) => { const li = el('li'); li.append(el('b', '', b), document.createTextNode(t)); ol.append(li); });
  p.append(ol);
}
function renderCards(p, s) {
  p.append(el('p', 'hint', s.measure ? `잴 부품 ${s.cards.length}개입니다. 분홍 치수선이 잴 곳이고, 숫자는 설계값(mm)입니다. 줄을 누르면 그 부품으로 갑니다.`
    : `부품 ${s.cards.length}개를 하나씩 봅니다. 줄을 누르면 그 부품 카드로 갑니다.`));
  const ol = el('ol', 'rows');
  ui.tl.acts.forEach((a, i) => {
    const c = s.cards[i];
    const li = el('li');
    const b = el('button', 'row');
    b.type = 'button';
    b.dataset.a = i;
    b.append(el('span', 'no', String(i + 1)));
    const tx = el('span', 'tx', c.name);
    tx.append(el('small', '', c.dims ? `영향 받는 판: ${c.aff}` : c.use));
    b.append(tx, el('span', 'end', c.dims ? `${c.dims.length}곳` : c.count || ''));
    b.addEventListener('click', () => jumpAct(i));
    li.append(b);
    ol.append(li);
  });
  p.append(ol);
}
function renderActs() {
  const p = $('#p-act'), s = steps[ui.si];
  p.textContent = '';
  if (s.code === 'A1') { renderPlates(p); return; }
  if (s.intro) { renderCards(p, s); return; }
  if (!s.acts.length) {
    if (s.code === '0') { renderGuide(p); return; }
    p.append(el('p', 'hint', '이 단계에는 따로 움직이는 부품이 없습니다.'));
    return;
  }
  if (s.parts && s.parts.length) p.append(partsBox(s));
  if (s.wev && WIRES.legend.length) p.append(legendBox());
  p.append(el('p', 'hint', `동작 ${s.acts.length}개. 줄을 누르면 그 동작부터 다시 봅니다.`));
  const ol = el('ol', 'rows');
  ui.tl.acts.forEach((a, i) => {
    const li = el('li');
    const b = el('button', 'row');
    b.type = 'button';
    b.dataset.a = i;
    b.append(el('span', 'no', String(i + 1)));
    const tx = el('span', 'tx');
    tx.append(el('span', 'kt ' + a.k, KIND_TAG[a.k] || ''), document.createTextNode(a.text));
    const sub = actSub(a);
    if (sub) tx.append(el('small', '', sub));
    b.append(tx, el('span', 'end', ''));
    b.addEventListener('click', () => jumpAct(i));
    li.append(b);
    ol.append(li);
  });
  p.append(ol);
  if (s.note.length) {
    p.append(el('h4', '', '확인할 것'));
    const ul = el('ul');
    s.note.forEach((n) => ul.append(el('li', '', n[1])));
    p.append(ul);
  }
}
function jumpAct(i) {
  const tl = ui.tl;
  if (tl.intro) {                        // a card: go there and keep playing or standing as before
    ui.x = tl.plain ? tl.acts[i].t0 + 1e-3 : tl.starts[i];
    ui.follow = true;
    $('#follow').hidden = true;
    ui.dirty = true;
    return;
  }
  ui.x = tl.plain ? Math.max(0, tl.acts[i].t0 - 0.2) : tl.starts[i];
  ui.follow = true;
  $('#follow').hidden = true;
  ui.entry = REDUCE ? null : { from: { pos: camera.position.clone(), foc: controls.target.clone() }, t0: performance.now() };
  setPlaying(true);
}
function renderPlates(p) {
  p.append(el('p', 'hint', '판을 누르면 그 판의 부품이 조립된 자리에서 빛납니다. 뽑는 차례(hardware/cad/print/README.md의 판 목록)로 적었고, 앞의 번호는 SD 카드 파일 번호(판 번호)입니다.'));
  const ol = el('ol', 'rows');
  let white = 0, blue = 0, wall = 0, all = 0;
  for (const pl of D.plates) {
    const li = el('li');
    const b = el('button', 'row plate' + (pl.order ? '' : ' later'));
    b.type = 'button';
    b.append(el('span', 'no', pl.order ? String(pl.order).padStart(2, '0') : '나중'));
    const tx = el('span', 'tx', pl.name.replace(/^(\d+판)_/, '$1 · ').replace(/_/g, ' '));
    tx.append(el('small', '', `${pl.what}`));
    tx.append(el('small', '', `추천 색 ${pl.color} · ${pl.sheet}${pl.sd ? ' · SD ' + pl.sd : ''}${pl.later ? ' · ' + pl.later : ''}`));
    b.append(tx, el('span', 'end', `${pl.time}\n${pl.grams}`));
    b.querySelector('.end').style.whiteSpace = 'pre';
    b.addEventListener('click', () => {
      const same = ui.plateHl === pl.parts;
      ui.plateHl = same ? null : pl.parts;
      p.querySelectorAll('.row').forEach((r) => r.setAttribute('aria-current', 'false'));
      if (!same) b.setAttribute('aria-current', 'true');
      ui.dirty = true;
    });
    if (pl.order) {
      const g = parseFloat(pl.grams.replace(/,/g, ''));
      all += g;
      if (pl.key === '09판') wall += g;
      else if (pl.color.startsWith('흰색')) white += g;
      else if (pl.color.startsWith('파란색')) blue += g;
    }
    li.append(b);
    ol.append(li);
  }
  p.append(ol);
  const gram = (x) => `${Math.round(x).toLocaleString('en-US')} g`;
  const note = el('p', 'hint', `두 롤로 나눠 뽑습니다. 흰색 롤에서 ${gram(white)}, 파란색 롤에서 ${gram(blue)}(벽 거치대 09판까지 ${gram(blue + wall)})이 듭니다. 수신기 11판은 ${gram(all - wall)}, 벽 거치대까지 모두 ${gram(all)}입니다(Bambu Studio 계산값. 무광 PLA 밀도 1.31이면 약 6 % 더 무겁습니다). "숨음"은 머리 덮개 안에 들어가 겉에서 보이지 않는 판입니다.`);
  note.style.marginTop = '10px';
  p.append(note);
  const link = el('a', '', '출력 설정 · 판 그림: hardware/cad/print/README.md');
  link.href = 'https://github.com/DeteCam/receiver/blob/main/hardware/cad/print/README.md';
  link.target = '_blank';
  link.rel = 'noopener';
  p.append(link);
}

function infoRows(key) {
  const n = info[key], rows = [];
  if (n.count) rows.push(['수량', n.count]);
  if (n.spec) rows.push(['규격', n.spec]);
  if (n.kind === '선') {
    rows.push(['잇는 곳', `${n.a} → ${n.b}`]);
    if (n.cable) rows.push(['선', n.cable]);
    if (n.note && !n.note.startsWith(n.a)) rows.push(['방법', n.note]);
  } else rows.push([n.kind === '나사' ? '쓰는 곳' : n.kind === '출력' ? '하는 일' : '설명', n.note]);
  if (n.tight) rows.push(['조이기', n.tight]);
  if (n.plate) rows.push(['출력', `${n.plate.replace(/_/g, ' ')}${n.sd ? ' · ' + n.sd : ''}`]);
  if (n.first) rows.push(['처음 쓰는 단계', n.first]);
  return rows;
}
function showInfo(key, opt) {
  opt = opt || {};
  const n = info[key];
  if (!n) return;
  $('#ikind').textContent = n.kind;
  $('#iname').textContent = n.name;
  const dl = $('#ibody');
  dl.textContent = '';
  for (const [k, v] of infoRows(key)) { dl.append(el('dt', '', k), el('dd', '', v)); }
  const go = $('#igo');
  const fi = n.first ? steps.findIndex((s) => s.code === n.first) : -1;
  if (fi >= 0 && fi !== ui.si) {
    go.hidden = false;
    go.textContent = `${n.first} 단계로 가서 보기`;
    go.onclick = () => {
      hideInfo();
      goStep(fi, { play: false });
      const ai = ui.tl.acts.findIndex((a) => a.items.some((x) => items[nameIndex[x]] && items[nameIndex[x]].k === key));
      if (ai >= 0) jumpAct(ai);
      else setPlaying(true);
    };
  } else go.hidden = true;
  $('#info').hidden = false;
  ui.hlKey = key;
  ui.hlUntil = performance.now() + (opt.flash ? 4000 : 1e9);
  ui.dirty = true;
}
function hideInfo() { $('#info').hidden = true; ui.hlKey = null; ui.dirty = true; }

function useRows(map) {
  const groups = {};
  Object.keys(map).forEach((key) => { const n = info[key]; if (n) (groups[n.kind] = groups[n.kind] || []).push(key); });
  return KIND_ORDER.filter((k) => groups[k]).map((k) => [k, groups[k]]);
}
function renderUses() {
  const p = $('#p-use'), s = steps[ui.si];
  p.textContent = '';
  if (s.code === 'A1') { p.append(el('p', 'hint', '출력 판은 "이 단계" 탭에 있습니다.')); return; }
  if (s.measure) { p.append(el('p', 'hint', '받으면 잴 것 단계입니다. 잴 부품은 "이 단계" 탭에 있고, 줄을 누르면 그 부품으로 갑니다. 버니어캘리퍼스(또는 자)를 준비합니다.')); return; }
  if (s.intro) { p.append(el('p', 'hint', '부품 소개 단계입니다. 부품 목록은 "이 단계" 탭에 있고, 줄을 누르면 그 부품 카드로 갑니다.')); return; }
  const g = useRows(s.uses);
  if (!g.length) { p.append(el('p', 'hint', s.code === '0' ? '완성품입니다. 부품 사전 탭에서 모든 부품을 볼 수 있습니다.' : '이 단계에서 새로 쓰는 부품이 없습니다.')); return; }
  p.append(el('p', 'hint', '이 단계에서 손에 드는 것들입니다. 누르면 장면에서 빛나고 설명이 나옵니다.'));
  for (const [kind, keys] of g) {
    p.append(el('h4', '', kind === '출력' ? '출력 부품' : kind === '선' ? '선' : kind));
    const ul = el('ul', 'rows');
    for (const key of keys) {
      const n = info[key];
      const b = el('button', 'row');
      b.type = 'button';
      b.append(el('span', 'no', '×' + s.uses[key]));
      const tx = el('span', 'tx', n.name);
      const sub = n.spec || (n.kind === '선' ? `${n.a} → ${n.b}` : '') || '';
      if (sub) tx.append(el('small', '', sub));
      b.append(tx, el('span', 'end', ''));
      b.addEventListener('click', () => showInfo(key, { flash: false }));
      const li = el('li');
      li.append(b);
      ul.append(li);
    }
    p.append(ul);
  }
}

let dicKind = '전체';
function renderDic() {
  const q = $('#q').value.trim().toLowerCase();
  const box = $('#diclist');
  box.textContent = '';
  const keys = Object.keys(info).filter((k) => {
    const n = info[k];
    if (n.kind === '안내') return false;             // marks drawn only to show where the cables run, not parts
    if (dicKind !== '전체' && n.kind !== dicKind) return false;
    if (!q) return true;
    return (n.name + ' ' + k + ' ' + (n.spec || '') + ' ' + (n.note || '') + ' ' + (n.a || '') + ' ' + (n.b || '') + ' ' + (n.label || '')).toLowerCase().includes(q);
  });
  const g = useRows(Object.fromEntries(keys.map((k) => [k, 1])));
  if (!g.length) { box.append(el('p', 'hint', '찾는 부품이 없습니다.')); return; }
  for (const [kind, ks] of g) {
    box.append(el('div', 'sec', `${kind} (${ks.length})`));
    const ul = el('ul', 'rows');
    ks.sort((a, b) => info[a].name.localeCompare(info[b].name, 'ko', { numeric: true }));
    for (const key of ks) {
      const n = info[key];
      const b = el('button', 'row');
      b.type = 'button';
      b.append(el('span', 'no', ''));
      const tx = el('span', 'tx', n.name);
      const sub = n.spec || (n.kind === '선' ? `${n.a} → ${n.b}` : (n.note || '').split('. ')[0]);
      if (sub) tx.append(el('small', '', sub.length > 90 ? sub.slice(0, 89) + '…' : sub));
      b.append(tx);
      const end = el('span', 'end');
      if (n.first) end.append(el('span', 'stepchip', n.first));
      b.append(end);
      b.addEventListener('click', () => showInfo(key, { flash: false }));
      const li = el('li');
      li.append(b);
      ul.append(li);
    }
    box.append(ul);
  }
}
function renderKinds() {
  const box = $('#kinds');
  for (const k of ['전체', '출력', '나사', '너트', '선', '전자', '안테나', '받침']) {
    const b = el('button', '', k);
    b.type = 'button';
    b.setAttribute('aria-pressed', k === dicKind ? 'true' : 'false');
    b.addEventListener('click', () => {
      dicKind = k;
      box.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b ? 'true' : 'false'));
      renderDic();
    });
    box.append(b);
  }
}
function renderList() {
  const p = $('#p-list');
  if (!p.dataset.done) {
    p.dataset.done = '1';
    let sec = null, ul = null;
    steps.forEach((s, i) => {
      if (s.sec !== sec) {
        sec = s.sec;
        p.append(el('div', 'sec', SECTIONS[sec] || sec));
        ul = el('ul', 'rows');
        p.append(ul);
      }
      const b = el('button', 'row');
      b.type = 'button';
      b.dataset.s = i;
      b.append(el('span', 'no', s.code));
      b.append(el('span', 'tx', s.short));
      b.append(el('span', 'end', s.intro ? `카드 ${s.cards.length}` : s.acts.length ? `동작 ${s.acts.length}` : ''));
      b.addEventListener('click', () => goStep(i, { play: true }));
      const li = el('li');
      li.append(b);
      ul.append(li);
    });
  }
  p.querySelectorAll('.row').forEach((r) => r.setAttribute('aria-current', +r.dataset.s === ui.si ? 'true' : 'false'));
}

function setTab(t) {
  ui.tab = t;
  for (const k of ['act', 'use', 'dic', 'list']) {
    $('#t-' + k).setAttribute('aria-selected', k === t ? 'true' : 'false');
    $('#p-' + k).hidden = k !== t;
  }
  if (t === 'dic' && !$('#diclist').childElementCount) renderDic();
  if (t === 'list') { const r = $('#p-list .row[aria-current="true"]'); if (r) r.scrollIntoView({ block: 'center' }); }
}

// ------------------------------------------------------------------ events
$('#play').addEventListener('click', () => {
  if (!ui.playing && ui.x >= ui.tl.total - 1e-6) {
    if (ui.si < steps.length - 1 && ui.auto) goStep(ui.si + 1, { play: true });
    else { ui.x = 0; setPlaying(true); }
  } else setPlaying(!ui.playing);
});
$('#prev').addEventListener('click', () => goStep(ui.si - 1, { play: ui.playing }));
$('#next').addEventListener('click', () => goStep(ui.si + 1, { play: ui.playing }));
$('#restart').addEventListener('click', () => { goStep(ui.si, { play: true }); });
$('#tl').addEventListener('input', (e) => { ui.x = (+e.target.value / 1000) * ui.tl.total; ui.entry = null; setPlaying(false); ui.dirty = true; });
$('#detail').checked = !!ui.detail;
$('#auto').checked = !!ui.auto;
$('#speed').value = String(ui.speed);
$('#detail').addEventListener('change', (e) => { ui.detail = e.target.checked; store.set('detail', ui.detail); rebuildTimeline(); renderActs(); ui.act = -2; });
$('#auto').addEventListener('change', (e) => { ui.auto = e.target.checked; store.set('auto', ui.auto); });
$('#speed').addEventListener('change', (e) => { ui.speed = +e.target.value; store.set('speed', ui.speed); });
$('#follow').addEventListener('click', () => { ui.follow = true; $('#follow').hidden = true; ui.entry = REDUCE ? null : { from: { pos: camera.position.clone(), foc: controls.target.clone() }, t0: performance.now() }; ui.dirty = true; });
$('#iclose').addEventListener('click', hideInfo);
let grabbing = false;                    // a plain click on a part must not stop the camera from following
controls.addEventListener('start', () => { grabbing = true; });
controls.addEventListener('end', () => { grabbing = false; });
controls.addEventListener('change', () => {
  if (grabbing && ui.follow) { ui.follow = false; ui.entry = null; $('#follow').hidden = false; }
  ui.dirty = true;
});
for (const k of ['act', 'use', 'dic', 'list']) $('#t-' + k).addEventListener('click', () => setTab(k));
$('#q').addEventListener('input', renderDic);
document.addEventListener('keydown', (e) => {
  const tag = (e.target.tagName || '').toLowerCase();
  const type = tag === 'input' ? e.target.type : '';
  if (tag === 'input' && type !== 'range' && type !== 'checkbox' || tag === 'select' || tag === 'textarea') return;
  if (e.key === ' ' && tag !== 'button' && !type) { e.preventDefault(); $('#play').click(); }
  else if (e.key === 'ArrowRight' && type !== 'range') { e.preventDefault(); goStep(ui.si + 1, { play: ui.playing }); }
  else if (e.key === 'ArrowLeft' && type !== 'range') { e.preventDefault(); goStep(ui.si - 1, { play: ui.playing }); }
  else if (e.key === 'Escape') hideInfo();
});
let down = null;
cv.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
cv.addEventListener('pointerup', (e) => {
  if (!down) return;
  const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y), dt = performance.now() - down.t;
  down = null;
  if (moved > 6 || dt > 700) return;
  const r = cv.getBoundingClientRect();
  const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  scene.updateMatrixWorld();
  ray.setFromCamera(ndc, camera);
  const hits = ray.intersectObjects(items.filter((it) => it.mesh.visible && it.mat.opacity > 0.2).map((it) => it.mesh), false);
  if (hits.length) showInfo(items[hits[0].object.userData.i].k, { flash: false });
  else hideInfo();
});
window.addEventListener('hashchange', () => {
  const i = steps.findIndex((s) => '#' + s.code === decodeURIComponent(location.hash));
  if (i >= 0 && i !== ui.si) goStep(i, { play: false });
});

function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  if (viewOff) { camera.clearViewOffset(); viewOff = ''; }
  camera.updateProjectionMatrix();
  stage.classList.toggle('narrow', w < 640 || w / h < 1.15);     // the parts card goes under the part
  fitCard();
  if (ui.tl) ui.tl.cache = {};
  ui.dirty = true;
}
stage.style.setProperty('--cardw', `${((VID.w - VID.card - 24) / VID.w * 100).toFixed(1)}%`);   // the card's share of the video frame
new ResizeObserver(resize).observe(stage);
resize();

let last = performance.now();
function frame(now) {
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  if (ui.playing) {
    if (ui.wait > 0) {
      ui.wait -= dt;
      if (ui.wait <= 0) goStep(ui.si + 1, { play: true });
    } else {
      ui.x += dt * ui.speed;
      if (ui.x >= ui.tl.total) {
        ui.x = ui.tl.total;
        if (ui.auto && ui.si < steps.length - 1) ui.wait = 1.2;
        else setPlaying(false);
      }
    }
    ui.dirty = true;
  }
  if (faceLoaded) { faceLoaded = false; ui.dirty = true; }
  if (ui.dirty || ui.entry || ui.hlKey || ui.plateHl || ui.act >= 0) {
    ui.dirty = false;
    update(now);
  }
  requestAnimationFrame(frame);
}

renderKinds();
const want = decodeURIComponent(location.hash || '').replace('#', '') || store.get('step', '0');
const si0 = Math.max(0, steps.findIndex((s) => s.code === want));
goStep(si0, { play: false, instant: true });
$('#loading').hidden = true;
requestAnimationFrame(frame);
window.__asm = { ui, steps, items, goStep, setPlaying, info, camera };
}
}
