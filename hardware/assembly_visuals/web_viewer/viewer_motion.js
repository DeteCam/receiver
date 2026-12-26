/* Where every item is at a time of a step, the timeline of a step (detailed mode slows down every action) and the camera poses.
   Data of a step: tracks sampled from assembly_play.apply() by export_web_viewer_data.py. */
'use strict';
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
    s.short = s.title.replace(/^[A-Z]\d+[a-z]?( · [A-Z]\d+)?( \(\d\/\d\))?\.\s*|^완성:\s*/, '');    // the code stands beside it
    s.sec = /^[0-9A-Z]/.test(s.code) ? s.code[0] : s.code === '시작' ? 'S' : 'G';              // '완성' ends part G
    if (s.intro) for (const c of s.cards) { c.showSet = new Set(c.show); c.ctxSet = new Set(c.ctx); }
    if (s.wev) { s.w0 = Math.min(...s.wev.map((e) => e[0])); s.w1 = Math.max(...s.wev.map((e) => e[1])) + WIRES.hold; }
  }
}
// the electric wires being plugged at time t of a step (assembly_play.wires_now()); null before the first and after
// the last one: then every wire is drawn as it is
function wiresNow(s, t) {
  if (!s.wev || t < s.w0 || t >= s.w1) return null;
  const now = new Set();
  if (s.one) {                    // one wire, or the leads of one plug, until the next one starts
    let last = -1;
    for (const e of s.wev) if (e[0] <= t && e[0] > last) last = e[0];
    for (const e of s.wev) if (e[0] <= t && e[0] > last - WIRES.together) now.add(e[2]);
    return now;
  }
  for (const e of s.wev) if (t >= e[0] && t < e[1] + WIRES.hold) now.add(e[2]);
  return now;
}
const FINAL = steps[1].snap;                                           // everything in place (after step 0)
const VIEW_ALL = (steps.find((s) => s.code === '완성') || steps[0]).view;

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
  if (s.plates) {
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
  if (s.rv && s.rv[0] >= prevE - 1e-6) {   // the look around at the end of a wiring step is seen from the step's own view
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
const WIDE_K = 0.8;                       // the video keeps room for its title and caption round the whole receiver; the stage need not
function aspectK() { const a = camera.aspect; return a >= 16 / 9 ? 1 : Math.pow((16 / 9) / a, 0.8); }
function V(a) { return new THREE.Vector3(a[0], a[1], a[2]); }
// a value that goes through [t, value] points, slowly at each of them (assembly_play.along)
function along(pts, t) {
  for (let j = 1; j < pts.length; j++) {
    const [ta, a] = pts[j - 1], [tb, b] = pts[j];
    if (t <= tb) return a + (b - a) * ease(Math.min(1, Math.max(0, (t - ta) / Math.max(1e-6, tb - ta))));
  }
  return pts[pts.length - 1][1];
}
function viewPose(si, t) {
  const s = steps[si];
  const v = s.plates ? VIEW_ALL : s.view;
  const foc = V(v[1]), off = V(v[0]).sub(foc);
  let orbit = Array.isArray(s.orbit) ? along(s.orbit, t) : s.orbit ? s.orbit * ease(t / s.dur) : 0;
  if (s.plates) orbit = 60 * t / s.dur;
  if (s.rv && t > s.rv[0]) orbit += 360 * ease((t - s.rv[0]) / (s.rv[1] - s.rv[0]));   // once round the wires of the step
  if (orbit) off.applyAxisAngle(new THREE.Vector3(0, 0, 1), orbit * DEG);
  return { pos: foc.clone().add(off.multiplyScalar(aspectK() * (s.wide ? WIDE_K : 1))), foc };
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
