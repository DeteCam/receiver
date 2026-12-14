/* DeteCam receiver: interactive assembly viewer.  Data: scene.js (made by hw/anim/export_web.py from make_video.py). */
{
'use strict';
const D = window.DETECAM_SCENE;
const $ = (s) => document.querySelector(s);
const DEG = Math.PI / 180;
const ease = (t) => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const REDUCE = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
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
else if (!D) fail('장면 자료(scene.js)를 읽지 못했습니다. index.html과 같은 폴더에 scene.js가 있어야 합니다.');
else start();

function start() {
const KIND_TAG = { screw: '나사', nut: '너트', wire: '선', plug: '꽂기', part: '부품', turn: '돌리기', move: '움직임' };
const PACE = {                          // detailed mode: seconds to move the camera, least time to show, time to read
  screw: { a: 0.6, min: 2.4, r: 0.35 }, nut: { a: 0.45, min: 1.4, r: 0.25 }, wire: { a: 0.6, min: 2.8, r: 0.4 },
  plug: { a: 0.45, min: 1.4, r: 0.3 }, part: { a: 0.55, min: 1.8, r: 0.3 }, turn: { a: 0.6, min: 2.8, r: 0.4 }, move: { a: 0, min: 0, r: 0.3 },
};
const NEAR = { screw: 150, nut: 140, plug: 150, wire: 180, part: 210, turn: 280 };
const SECTIONS = { 0: '시작', A: 'A. 출력', B: 'B. 고리(안테나 틀)', C: 'C. 머리 상자', D: 'D. 뚜껑과 고리', E: 'E. 받침', F: 'F. 머리 얹기', G: 'G. 확인과 덮개', H: 'H. 벽에 걸기' };
const KIND_ORDER = ['출력', '전자', '안테나', '받침', '나사', '너트', '선', '시험', '벽'];
const A1_TEXT = '출력 부품을 판별로 뽑습니다(Bambu Lab X1 Carbon, PLA, 서포트 없음). 오른쪽 목록에서 판을 누르면 그 판의 부품이 조립된 자리에서 빛납니다. '
  + '날개 판은 매끈한 판(Smooth PEI)에서 뽑습니다. 시간 · 무게는 Bambu Studio 계산값입니다.';
const ZP = D.zp;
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
const headLight = new THREE.DirectionalLight(0xffffff, 0.58);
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
controls.minDistance = 30;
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

const items = D.items.map((d, i) => {
  const it = { d, i, k: d.k, group: d.g };
  const nf = info[d.k] || {};
  it.kind = nf.kind || '';
  it.printed = nf.kind === '출력';
  let geom;
  if (d.w) {
    it.pts = d.w.map((q) => new THREE.Vector3(q[0], q[1], q[2]));
    it.cum = [0];
    for (let j = 1; j < it.pts.length; j++) it.cum.push(it.cum[j - 1] + it.pts[j].distanceTo(it.pts[j - 1]));
    geom = tubeGeom(it.pts, d.r);
    it.full = geom;
    it.grown = 1;
  } else {
    const q = new Uint16Array(raw, d.po, d.nv * 3), pos = new Float32Array(d.nv * 3);
    const lo = d.lo, sp = [d.hi[0] - lo[0], d.hi[1] - lo[1], d.hi[2] - lo[2]];
    for (let j = 0; j < d.nv; j++) for (let a = 0; a < 3; a++) pos[3 * j + a] = lo[a] + q[3 * j + a] / 65535 * sp[a];
    const ix = d.iw === 4 ? new Uint32Array(raw, d.io, d.ni) : new Uint16Array(raw, d.io, d.ni);
    geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geom.setIndex(new THREE.BufferAttribute(ix, 1));
    geom.computeVertexNormals();
  }
  geom.computeBoundingBox();
  it.box = geom.boundingBox.clone();
  const s = d.sp * 0.55;
  it.mat = new THREE.MeshPhongMaterial({ color: new THREE.Color(d.c[0], d.c[1], d.c[2]), specular: new THREE.Color(s, s, s), shininess: 28,
    side: THREE.DoubleSide, transparent: d.o < 0.999, opacity: d.o, depthWrite: d.o >= 0.999 });
  it.mesh = new THREE.Mesh(geom, it.mat);
  it.mesh.matrixAutoUpdate = false;
  it.mesh.visible = false;
  it.mesh.userData.i = i;
  scene.add(it.mesh);
  if (d.ax) { it.ax = new THREE.Vector3(d.ax[0], d.ax[1], d.ax[2]); it.hd = new THREE.Vector3(d.hd[0], d.hd[1], d.hd[2]); }
  return it;
});
const NI = items.length;
const byKey = {};
items.forEach((it) => { (byKey[it.k] = byKey[it.k] || []).push(it.i); });

function partial(it, f) {
  const L = it.cum, total = L[L.length - 1], s = Math.max(1e-3, f) * total;
  let k = 1;
  while (k < L.length && L[k] < s) k++;
  if (k >= L.length) return it.pts;
  const t = (s - L[k - 1]) / Math.max(1e-9, L[k] - L[k - 1]);
  return it.pts.slice(0, k).concat([it.pts[k - 1].clone().lerp(it.pts[k], t)]);
}
function setGrow(it, g) {
  if (!it.pts) return;
  g = Math.round(g * 200) / 200;
  if (g === it.grown) return;
  if (it.mesh.geometry !== it.full) it.mesh.geometry.dispose();
  it.mesh.geometry = g >= 1 ? it.full : tubeGeom(partial(it, g), it.d.r);
  if (it.ghost) it.ghost.geometry = it.mesh.geometry;
  it.grown = g;
}

// ------------------------------------------------------------------ step states (snapshot at the start of every step)
{
  let cur = items.map((it) => [0, it.d.o, 1, 0, 0, 0, 0]);
  let rig = [0, 0, 0, 0, 0];
  for (const s of steps) {
    s.snap = cur.map((a) => a.slice());
    s.rig0 = rig.slice();
    s.trk = Object.keys(s.tracks).map((k) => ({ i: +k, kf: s.tracks[k] }));
    for (const tr of s.trk) cur[tr.i] = tr.kf[tr.kf.length - 1].slice(1);
    if (s.rig) rig = s.rig[s.rig.length - 1].slice(1);
    s.short = s.title.replace(/^[A-H]\d*\.\s*/, '');
    s.sec = s.code === '0' ? '0' : s.code[0];
  }
}
const A1 = steps.findIndex((s) => s.code === 'A1');
const FINAL = steps[A1 >= 0 ? A1 : 1].snap;          // everything in place (after step 0)
const VIEW_ALL = (steps.find((s) => s.code === 'G3') || steps[0]).view;

function interp(kf, t, out) {
  const n = kf.length;
  if (t <= kf[0][0]) { for (let a = 0; a < 7; a++) out[a] = kf[0][a + 1]; return out; }
  if (t >= kf[n - 1][0]) { for (let a = 0; a < 7; a++) out[a] = kf[n - 1][a + 1]; return out; }
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (kf[m][0] <= t) lo = m; else hi = m; }
  const A = kf[lo], Bk = kf[hi], u = (t - A[0]) / (Bk[0] - A[0]);
  out[0] = A[1]; out[1] = A[2];
  for (let a = 2; a < 7; a++) out[a] = A[a + 1] + (Bk[a + 1] - A[a + 1]) * u;
  return out;
}
function interpRig(rk, t, out) {
  const n = rk.length;
  if (t <= rk[0][0]) { for (let a = 0; a < 5; a++) out[a] = rk[0][a + 1]; return out; }
  if (t >= rk[n - 1][0]) { for (let a = 0; a < 5; a++) out[a] = rk[n - 1][a + 1]; return out; }
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (rk[m][0] <= t) lo = m; else hi = m; }
  const A = rk[lo], Bk = rk[hi], u = (t - A[0]) / (Bk[0] - A[0]);
  for (let a = 0; a < 5; a++) out[a] = A[a + 1] + (Bk[a + 1] - A[a + 1]) * u;
  return out;
}
function makeState() { return { S: items.map(() => [0, 1, 1, 0, 0, 0, 0]), R: [0, 0, 0, 0, 0] }; }
function evalState(si, t, st) {
  const s = steps[si];
  for (let i = 0; i < NI; i++) { const a = s.snap[i], o = st.S[i]; for (let j = 0; j < 7; j++) o[j] = a[j]; }
  for (const tr of s.trk) interp(tr.kf, t, st.S[tr.i]);
  if (s.rig) interpRig(s.rig, t, st.R); else for (let j = 0; j < 5; j++) st.R[j] = s.rig0[j];
  return st;
}

const _t = new THREE.Matrix4(), _r = new THREE.Matrix4(), _ax = new THREE.Vector3();
function rigMatrix(group, R, out) {
  if (group === 'wall' || group === 'wallplane') return out.identity();
  out.makeTranslation(R[2], R[3], R[4]);
  if (group === 'head') {
    out.multiply(_t.makeTranslation(0, 0, R[1] + ZP));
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

// ------------------------------------------------------------------ timeline of a step (detailed mode slows down every action)
function timeline(si, detail) {
  const s = steps[si], segs = [];
  let d = 0;
  const push = (dur, t0, t1, cam, act) => { if (dur <= 1e-6) return; segs.push({ d0: d, d1: d + dur, t0, t1, cam, act }); d += dur; };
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
  if (orbit) off.applyAxisAngle(new THREE.Vector3(0, 0, 1), orbit * DEG);
  return { pos: foc.clone().add(off.multiplyScalar(aspectK())), foc };
}
const scratch = makeState();
const _m = new THREE.Matrix4(), _b = new THREE.Box3();
function focusBox(si, names, t, st) {
  evalState(si, t, st);
  const box = new THREE.Box3();
  for (const n of names) {
    const i = nameIndex[n];
    if (i == null) continue;
    const it = items[i];
    worldMatrix(it, st.S[i], st.R, _m);
    _b.copy(it.box).applyMatrix4(_m);
    box.union(_b);
  }
  return box;
}
function closePose(tl, ai) {
  const a = tl.acts[ai];
  const key = 'c' + ai + ':' + camera.aspect.toFixed(3);
  if (tl.cache && tl.cache[key]) return tl.cache[key];
  const box = focusBox(tl.si, a.items, a.e, scratch);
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
const nameIndex = {};
items.forEach((it) => { nameIndex[it.d.n] = it.i; });

// ------------------------------------------------------------------ player state
const ui = {
  si: 0, x: 0, tl: null, playing: false, speed: +store.get('speed', 1), detail: store.get('detail', true), auto: store.get('auto', true),
  follow: true, entry: null, dirty: true, wait: 0, act: -2, hlKey: null, hlUntil: 0, plateHl: null, tab: 'act',
};
const live = makeState();

function goStep(si, opt) {
  opt = opt || {};
  si = clamp(si, 0, steps.length - 1);
  const fromPose = { pos: camera.position.clone(), foc: controls.target.clone() };
  ui.si = si;
  ui.tl = timeline(si, ui.detail);
  ui.x = opt.x || 0;
  ui.act = -2;
  ui.wait = 0;
  ui.plateHl = null;
  ui.follow = true;
  $('#follow').hidden = true;
  ui.entry = opt.instant || REDUCE ? null : { from: fromPose, t0: performance.now() };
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
  if (e.className !== c) e.className = c;
  const t = e.lastChild;
  if (t.textContent !== text) { t.textContent = text; e._w = 0; }
  labQ.push({ e, x: (v.x + 1) / 2 * stage.clientWidth, y: (1 - v.y) / 2 * stage.clientHeight, pri: cls ? 1 : 0, end: !!cls && cls.indexOf('end') >= 0 });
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
// tags go above-right of their point unless that covers another tag or a card; then the next free place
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
    const c = L.end ? [[g, dn], [left, dn], [g, up], [left, up]] : [[g, up], [left, up], [g, dn], [left, dn]];
    for (let k = 1; k <= 3; k++) {
      const d = k * (bh + 6);
      if (L.end) c.push([g, dn + d], [left, dn + d], [g, up - d], [left, up - d]);
      else c.push([g, up - d], [left, up - d], [g, dn + d], [left, dn + d]);
    }
    let best = null, bestS = Infinity;
    for (const [dx, dy] of c) {
      const r = { x: clamp(L.x + dx, 4, W - bw - 4), y: clamp(L.y + dy, 4, H - bh - 4), w: bw, h: bh };
      const sc = overlap(r, taken) + 2 * (Math.abs(r.x - L.x - dx) + Math.abs(r.y - L.y - dy));
      if (sc < bestS) { bestS = sc; best = r; if (sc === 0) break; }
    }
    taken.push(best);
    const bx = best.x - L.x, by = best.y - L.y;
    e.style.transform = `translate(${L.x.toFixed(1)}px, ${L.y.toFixed(1)}px)`;
    t.style.transform = `translate(${bx.toFixed(1)}px, ${by.toFixed(1)}px)`;
    const nx = clamp(0, bx, bx + bw), ny = clamp(0, by, by + bh), len = Math.hypot(nx, ny), ln = e.children[1];
    ln.style.display = len < 3 ? 'none' : '';
    ln.style.width = len.toFixed(1) + 'px';
    ln.style.transform = `rotate(${Math.atan2(ny, nx).toFixed(4)}rad)`;
  }
  labQ = [];
}

// parts that stand between the close-up camera and the part at hand fade while the camera is near
function camFocus(tl, x) {
  if (tl.plain) return null;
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
  const box = focusBox(tl.si, a.items, a.e, scratch);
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
function update(now) {
  const tl = ui.tl, s = steps[ui.si];
  const seg = segAt(tl, ui.x);
  const t = stepTime(seg, ui.x);
  const isA1 = s.code === 'A1';
  evalState(ui.si, t, live);
  const S = live.S, R = live.R;
  const act = actAt(tl, ui.x, t);
  const a = act >= 0 ? tl.acts[act] : null;
  const focusSet = new Set();
  if (a && a.k !== 'move') a.items.forEach((n) => { if (nameIndex[n] != null) focusSet.add(nameIndex[n]); });
  const hl = new Set();
  if (ui.hlKey && (byKey[ui.hlKey] || []).length && now < ui.hlUntil) byKey[ui.hlKey].forEach((i) => hl.add(i));
  if (ui.hlKey && now >= ui.hlUntil) ui.hlKey = null;
  let plateSet = null;
  if (isA1 && ui.plateHl) {
    plateSet = new Set();
    items.forEach((it) => { if (ui.plateHl.includes(codeOf(it.k))) plateSet.add(it.i); });
  }
  const pulse = 0.26 + 0.14 * Math.sin(now / 180);
  const cf = !isA1 && ui.follow ? camFocus(tl, ui.x) : null;
  const occ = cf && cf.f > 0.01 ? occluders(tl, cf.i) : null;
  for (let i = 0; i < NI; i++) {
    const it = items[i];
    let st = S[i];
    let vis = st[0] > 0.5, op = st[1];
    if (isA1) {
      const show = it.printed && (!['H21', 'H22', 'W1'].includes(it.k) || (plateSet && plateSet.has(i)));
      st = it.k === 'W1' ? [1, 1, 1, 0, 0, 0, 0] : FINAL[i];
      vis = show;
      op = plateSet && !plateSet.has(i) ? 0.16 : 1;
    }
    if (occ && occ.has(i) && !focusSet.has(i)) op *= 1 - 0.6 * cf.f;
    it.mesh.visible = vis;
    if (!vis) { if (it.ghost) it.ghost.visible = false; continue; }
    worldMatrix(it, st, R, it.mesh.matrix);
    it.mesh.matrixWorldNeedsUpdate = true;
    if (it.pts) setGrow(it, st[2]);
    const tr = op < 0.999;
    if (it.mat.opacity !== op || it.mat.transparent !== tr) { it.mat.opacity = op; it.mat.transparent = tr; it.mat.depthWrite = !tr; it.mat.needsUpdate = true; }
    const lit = focusSet.has(i) || hl.has(i) || (plateSet && plateSet.has(i));
    it.mat.emissive.setRGB(lit ? HL.r * 0.28 : 0, lit ? HL.g * 0.28 : 0, lit ? HL.b * 0.28 : 0);
    if (lit) {
      const g = ghostOf(it);
      g.geometry = it.mesh.geometry;
      g.matrix.copy(it.mesh.matrix);
      g.matrixWorldNeedsUpdate = true;
      g.visible = true;
    } else if (it.ghost) it.ghost.visible = false;
  }
  ghostMat.opacity = pulse;

  // camera
  if (ui.follow) {
    let pose = poseAt(tl, ui.x);
    if (ui.entry) {
      const w = ease((now - ui.entry.t0) / 1200);
      pose = lerpPose(ui.entry.from, pose, w);
      if (w >= 1) ui.entry = null;
    }
    camera.position.copy(pose.pos);
    controls.target.copy(pose.foc);
    camera.lookAt(pose.foc);
  }
  camera.updateMatrixWorld();

  // labels: the step's own (as in the video), then the action at hand
  let li = 0;
  if (!isA1 && t >= 0.6) {
    const hm = rigMatrix('head', R, new THREE.Matrix4());
    for (const lab of s.labels) {
      const p = V(lab.p);
      if (!lab.base) p.applyMatrix4(hm);
      label(li++, lab.t, p, '');
    }
  }
  if (a && a.k !== 'move') {
    const first = items[nameIndex[a.items[0]]];
    if (first && first.mesh.visible) {
      if (first.pts && (a.k === 'wire' || a.k === 'plug')) {
        const nf = info[first.k];
        const m = first.mesh.matrix;
        const p0 = first.pts[0].clone().applyMatrix4(m);
        const p1 = first.pts[first.pts.length - 1].clone().applyMatrix4(m);
        const park = first.d.n.endsWith('_park');
        label(li++, nf.a, a.k === 'plug' ? p1 : p0, 'act');
        label(li++, park ? '끝은 위로 빼 둠' : nf.b, a.k === 'plug' ? p0 : p1, 'act end');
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

  // notes (C15 check list), current action card, timeline
  renderNotes(t);
  if (act !== ui.act) { ui.act = act; renderAct(a, act); markAct(act); }
  const tlEl = $('#tl');
  if (document.activeElement !== tlEl) tlEl.value = String(Math.round(ui.x / tl.total * 1000));
  $('#time').textContent = `${ui.x.toFixed(1)} / ${tl.total.toFixed(1)}초`;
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
function renderNotes(t) {
  const s = steps[ui.si], box = $('#notes');
  if (box.dataset.si !== String(ui.si)) {
    box.textContent = '';
    box.dataset.si = String(ui.si);
    for (const n of s.note) box.append(el('div', 'n', n));
  }
  const k = Math.min(s.note.length, Math.max(0, Math.floor((t - 1.5) / 0.75)));
  [...box.children].forEach((c, i) => c.classList.toggle('on', i < k || t >= s.dur - 0.01));
}
function renderAct(a, i) {
  const box = $('#actnow');
  if (!a) { box.hidden = true; return; }
  box.hidden = false;
  box.textContent = '';
  const tl = ui.tl;
  box.append(el('div', 'k', `동작 ${i + 1} / ${tl.acts.length} · ${KIND_TAG[a.k] || ''}`));
  box.append(el('div', 'm', a.text));
  const sub = actSub(a);
  if (sub) box.append(el('div', 's', sub));
}
function actSub(a) {
  const first = a.items.length ? items[nameIndex[a.items[0]]] : null;
  const nf = first ? info[first.k] : null;
  if (!nf) return '';
  if (a.k === 'screw') return [a.where || nf.note, nf.tight].filter(Boolean).join(' · ');
  if (a.k === 'nut') return a.where ? `${a.where} 자리` : nf.note.split('. ')[0];
  if (a.k === 'wire' || a.k === 'plug') return nf.cable || '';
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
    ['재생', '을 누르면(스페이스 키) A1 출력부터 H2 벽에 걸기까지 조립 순서대로 움직입니다. 한 단계가 끝나면 다음 단계로 넘어갑니다.'],
    ['자세히', '를 켜 두면 나사 · 너트 · 선 하나마다 카메라가 가까이 가서 천천히 보여 줍니다. 끄면 조립 영상과 같은 빠르기입니다.'],
    ['이 단계', ' 탭에는 지금 단계의 동작이 차례대로 있습니다. 줄을 누르면 그 동작부터 다시 봅니다.'],
    ['부품을 누르면', ' 이름, 하는 일, 나사 규격과 조이는 정도가 나옵니다. 준비물 탭은 이 단계에서 쓰는 것, 부품 사전은 전체 목록입니다.'],
    ['화면을 끌면', ' 돌려 볼 수 있고, 휠이나 두 손가락으로 크기를 바꿉니다. 카메라 다시 따라가기를 누르면 원래대로 돌아옵니다.'],
    ['← →', ' 키로 이전 · 다음 단계로 갑니다.'],
  ].forEach(([b, t]) => { const li = el('li'); li.append(el('b', '', b), document.createTextNode(t)); ol.append(li); });
  p.append(ol);
}
function renderActs() {
  const p = $('#p-act'), s = steps[ui.si];
  p.textContent = '';
  if (s.code === 'A1') { renderPlates(p); return; }
  if (!s.acts.length) {
    if (s.code === '0') { renderGuide(p); return; }
    p.append(el('p', 'hint', '이 단계에는 따로 움직이는 부품이 없습니다.'));
    return;
  }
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
    s.note.forEach((n) => ul.append(el('li', '', n)));
    p.append(ul);
  }
}
function jumpAct(i) {
  const tl = ui.tl;
  ui.x = tl.plain ? Math.max(0, tl.acts[i].t0 - 0.2) : tl.starts[i];
  ui.follow = true;
  $('#follow').hidden = true;
  ui.entry = REDUCE ? null : { from: { pos: camera.position.clone(), foc: controls.target.clone() }, t0: performance.now() };
  setPlaying(true);
}
function renderPlates(p) {
  p.append(el('p', 'hint', '판을 누르면 그 판의 부품이 조립된 자리에서 빛납니다. 순서는 SD 카드 파일 번호와 같습니다(01부터).'));
  const ol = el('ol', 'rows');
  let tot = 0;
  for (const pl of D.plates) {
    const li = el('li');
    const b = el('button', 'row plate' + (pl.order ? '' : ' later'));
    b.type = 'button';
    b.append(el('span', 'no', pl.order ? String(pl.order).padStart(2, '0') : '나중'));
    const tx = el('span', 'tx', pl.name.replace(/^(\d+판)_/, '$1 · ').replace(/_/g, ' '));
    tx.append(el('small', '', `${pl.what}`));
    tx.append(el('small', '', `${pl.sheet}${pl.sd ? ' · SD ' + pl.sd : ''}${pl.later ? ' · ' + pl.later : ''}`));
    b.append(tx, el('span', 'end', `${pl.time}\n${pl.grams}`));
    b.querySelector('.end').style.whiteSpace = 'pre';
    b.addEventListener('click', () => {
      const same = ui.plateHl === pl.parts;
      ui.plateHl = same ? null : pl.parts;
      p.querySelectorAll('.row').forEach((r) => r.setAttribute('aria-current', 'false'));
      if (!same) b.setAttribute('aria-current', 'true');
      ui.dirty = true;
    });
    if (pl.order) tot += parseFloat(pl.grams);
    li.append(b);
    ol.append(li);
  }
  p.append(ol);
  const note = el('p', 'hint', `01~10판 합계 ${tot.toFixed(1)} g(Bambu Studio 계산값. 무광 PLA 밀도 1.31이면 약 6 % 더 무겁습니다). 머리 덮개와 벽 거치대는 둘째 롤에서 뽑습니다.`);
  note.style.marginTop = '10px';
  p.append(note);
  const link = el('a', '', '출력 설정 · 판 그림: hw/cad/print/README.md');
  link.href = 'https://github.com/DeteCam/receiver/blob/main/hw/cad/print/README.md';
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
    if (dicKind !== '전체' && n.kind !== dicKind) return false;
    if (!q) return true;
    return (n.name + ' ' + k + ' ' + (n.spec || '') + ' ' + (n.note || '') + ' ' + (n.a || '') + ' ' + (n.b || '') + ' ' + (n.label || '')).toLowerCase().includes(q);
  });
  const g = useRows(Object.fromEntries(keys.map((k) => [k, 1])));
  if (!keys.length) { box.append(el('p', 'hint', '찾는 부품이 없습니다.')); return; }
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
      b.append(el('span', 'end', s.acts.length ? `동작 ${s.acts.length}` : ''));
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
  camera.updateProjectionMatrix();
  if (ui.tl) ui.tl.cache = {};
  ui.dirty = true;
}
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
window.__asm = { ui, steps, items, goStep, setPlaying, info };
}
}
