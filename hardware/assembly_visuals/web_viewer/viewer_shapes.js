/* Shapes of the viewer.  assembly_data.js holds every solid once (web_viewer_meshes.py); an item of the scene is a run of places:
   which solid, its look and colour (or photo), how it is turned and shifted.  Wires are curves: their tubes are made here. */
'use strict';
const raw = (() => { const s = atob(D.bin); const u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; })();

// ------------------------------------------------------------------ solids
const PALETTE = D.mesh.palette.map((c) => c.map((v) => lin(v / 255)));
const LOOK_NAMES = D.mesh.looks.map((l) => l[0]);
const solidCache = [];
function solid(k) {
  if (solidCache[k]) return solidCache[k];
  const [pAt, nAt, uAt, iAt, nv, ni, wide, x0, y0, z0, sx, sy, sz] = D.mesh.solids[k];
  const q = new Uint16Array(raw, pAt, nv * 3), o = new Uint8Array(raw, nAt, nv * 2), lo = [x0, y0, z0], size = [sx, sy, sz];
  const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3);
  for (let j = 0; j < nv; j++) {
    for (let a = 0; a < 3; a++) pos[3 * j + a] = lo[a] + q[3 * j + a] / 65535 * size[a];
    let x = o[2 * j] / 127 - 1, y = o[2 * j + 1] / 127 - 1;          // the way it looks: two bytes, a sphere folded onto a square
    const z = 1 - Math.abs(x) - Math.abs(y);
    if (z < 0) { const t = x; x = (1 - Math.abs(y)) * (t >= 0 ? 1 : -1); y = (1 - Math.abs(t)) * (y >= 0 ? 1 : -1); }
    const l = Math.hypot(x, y, z);
    nor[3 * j] = x / l; nor[3 * j + 1] = y / l; nor[3 * j + 2] = z / l;
  }
  const uv = uAt < 0 ? null : Float32Array.from(new Uint16Array(raw, uAt, nv * 2), (v) => v / 65535);
  return (solidCache[k] = { nv, ni, pos, nor, uv, idx: wide ? new Uint32Array(raw, iAt, ni) : new Uint16Array(raw, iAt, ni) });
}
function placeOf(j) {
  const v = new DataView(raw, D.mesh.places[0] + 24 * j, 24), lk = v.getUint8(2), c = v.getUint8(3);
  const q = new THREE.Quaternion(v.getInt16(4, true), v.getInt16(6, true), v.getInt16(8, true), v.getInt16(10, true)).normalize();
  const m = new THREE.Matrix4().compose(new THREE.Vector3(v.getFloat32(12, true), v.getFloat32(16, true), v.getFloat32(20, true)), q, new THREE.Vector3(1, 1, 1));
  return { s: solid(v.getUint16(0, true)), look: LOOK_NAMES[lk & 127], pic: lk & 128 ? c : null, color: lk & 128 ? [1, 1, 1] : PALETTE[c], e: m.elements };
}
// all solids of an item as one shape, one group of triangles for every surface (look or photo)
function itemShape([first, count]) {
  const P = [];
  let nv = 0, ni = 0;
  for (let j = first; j < first + count; j++) { const p = placeOf(j); P.push(p); nv += p.s.nv; ni += p.s.ni; }
  const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), col = new Float32Array(nv * 3), idx = nv > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
  const uv = P.some((p) => p.pic != null) ? new Float32Array(nv * 2) : null, geom = new THREE.BufferGeometry(), mats = [];
  let v = 0, k = 0, run = null, from = 0;
  const close = () => { if (run) { geom.addGroup(from, k - from, mats.length); mats.push(surface(run.look, run.pic)); } };
  for (const p of P) {
    if (!run || run.look !== p.look || run.pic !== p.pic) { close(); run = p; from = k; }
    const s = p.s, e = p.e;
    for (let j = 0; j < s.nv; j++) {
      const x = s.pos[3 * j], y = s.pos[3 * j + 1], z = s.pos[3 * j + 2], a = s.nor[3 * j], b = s.nor[3 * j + 1], c = s.nor[3 * j + 2], w = 3 * (v + j);
      for (let r = 0; r < 3; r++) {
        pos[w + r] = e[r] * x + e[4 + r] * y + e[8 + r] * z + e[12 + r];
        nor[w + r] = e[r] * a + e[4 + r] * b + e[8 + r] * c;
        col[w + r] = p.color[r];
      }
    }
    if (s.uv) uv.set(s.uv, 2 * v);
    for (let j = 0; j < s.ni; j++) idx[k++] = s.idx[j] + v;
    v += s.nv;
  }
  close();
  geom.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geom.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  geom.setAttribute('color', new THREE.BufferAttribute(col, 3));
  if (uv) geom.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  geom.setIndex(new THREE.BufferAttribute(idx, 1));
  return { geom, mats };
}

// ------------------------------------------------------------------ wires
function tubeGeom(P, r, sides) {
  sides = sides || 10;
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
// several shapes, each in one colour, as one shape with a colour on every point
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
    const cl = c.map(lin);
    for (let j = v; j < v + n; j++) { col[3 * j] = cl[0]; col[3 * j + 1] = cl[1]; col[3 * j + 2] = cl[2]; }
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
// an electric wire as scene_items.wire_pd() draws it: the tube and what sits on its two ends (Dupont housing, stripped end, XH / PH
// plug, U.FL plug).  look 1 = the wire being plugged now (thicker), 2 = a wire plugged before (paler), 0 = as it is
const WIRES = D.wires;
const BARE = ['strip', 'ufl'];           // ends of bare metal
function wireGeom(it, P, look) {
  const dim = WIRES.dim, f = WIRES.dimf, c0 = it.d.c;   // a wire plugged before: its insulation paler, the plugs keep their colour
  const body = look === 2 ? c0.map((v, k) => v + (dim[k] - v) * f) : c0;
  const parts = [[tubeGeom(P, it.d.r * (look === 1 ? 1.45 : 1)), body]], metal = [];
  const n = P.length;
  for (const [kind, tip, back] of [[it.d.en[0], P[0], P[Math.min(1, n - 1)]], [it.d.en[1], P[n - 1], P[Math.max(0, n - 2)]]]) {
    if (!kind || !WIRES.fit[kind]) continue;
    const d = tip.clone().sub(back);
    if (d.lengthSq() < 1e-12) continue;
    d.normalize();
    if (kind === 'ufl' && it.d.pg) d.set(...it.d.pg);      // the plug snaps on along its socket, the cable leaves sideways
    for (const [u0, u1, hw, sides, c] of WIRES.fit[kind]) {
      const g = tubeGeom([tip.clone().addScaledVector(d, u0), tip.clone().addScaledVector(d, u1)], hw, sides);
      if (BARE.includes(kind)) { metal.push([g, c]); continue; }
      const flat = g.toNonIndexed();        // a housing with flat sides
      flat.computeVertexNormals();
      g.dispose();
      parts.push([flat, c]);
    }
  }
  const count = (list) => list.reduce((k, [g]) => k + (g.index ? g.index.count : g.attributes.position.count), 0);
  const n0 = count(parts), n1 = count(metal), geom = mergeParts(parts.concat(metal));
  geom.addGroup(0, n0, 0);
  if (n1) geom.addGroup(n0, n1, 1);
  return geom;
}
function plainWire(it, P) {
  const geom = mergeParts([[tubeGeom(P, it.d.r), it.d.c]]);
  geom.addGroup(0, geom.index.count, 0);
  return geom;
}
const shapeOf = (it, P, look) => it.elec ? wireGeom(it, P, look) : plainWire(it, P);
const css = (c) => `rgb(${c.map((v) => Math.round(255 * v)).join(',')})`;

// ------------------------------------------------------------------ the items of the scene
const items = D.items.map((d, i) => {
  const it = { d, i, k: d.k, group: d.g };
  const nf = info[d.k] || {};
  it.kind = nf.kind || '';
  it.printed = nf.kind === '출력';
  let geom;
  if (d.w) {
    it.pts = d.w.map((q) => new THREE.Vector3(q[0], q[1], q[2]));
    it.cum = cumLen(it.pts);
    it.sw = d.sw || null;                 // how much each point follows a lifted plugged end (scene_items.stretch_w)
    it.sd = d.sd ? new THREE.Vector3(d.sd[0], d.sd[1], d.sd[2]) : new THREE.Vector3(0, 0, 1);   // the way it moves (spring: +y)
    it.keys = d.ks ? [it.pts, ...d.ks.map((k) => k.map((q) => new THREE.Vector3(q[0], q[1], q[2])))] : null;   // a loose jumper: its shapes
    it.elec = !!d.en;                     // an electric wire (its ends carry plugs, its look follows the step)
    geom = shapeOf(it, it.pts, 0);
    it.mats = [surface(d.lk, null), surface('metal', null)];
    it.fulls = [geom, null, null];        // the whole wire in its three looks (made when first needed)
    it.grown = 1;
    it.bent = 0;
    it.look = 0;
  } else {
    const sh = itemShape(d.s);
    geom = sh.geom;
    it.mats = sh.mats;
  }
  geom.computeBoundingBox();
  it.box = geom.boundingBox.clone();
  it.mesh = new THREE.Mesh(geom, it.mats);
  it.mesh.matrixAutoUpdate = false;
  it.mesh.visible = false;
  it.mesh.userData.i = i;
  it.mesh.castShadow = it.mesh.receiveShadow = true;
  scene.add(it.mesh);
  if (d.ax) { it.ax = new THREE.Vector3(d.ax[0], d.ax[1], d.ax[2]); it.hd = new THREE.Vector3(d.hd[0], d.hd[1], d.hd[2]); }
  return it;
});
const NI = items.length;
const byKey = {};
items.forEach((it) => { (byKey[it.k] = byKey[it.k] || []).push(it.i); });
const nameIndex = {};
items.forEach((it) => { nameIndex[it.d.n] = it.i; });

// the wire's points with its plugged end lifted by h (the far end stays), as scene_items.stretch_pts();
// a loose jumper (keys): between two of its shapes, 100 from one to the next (loose_jumpers.PER_SHAPE)
function bentPts(it, h) {
  if (h && it.keys) {
    const v = h / 100, i = Math.min(Math.floor(v), it.keys.length - 2);
    return it.keys[i].map((p, j) => p.clone().lerp(it.keys[i + 1][j], v - i));
  }
  if (!h || !it.sw) return it.pts;
  return it.pts.map((p, j) => p.clone().addScaledVector(it.sd, it.sw[j] * h));
}
function partialPts(P, L, f) {
  if (f < 0) {                          // its last -f: a wire that was plugged at its last end before (assembly_play: grow_back)
    const Q = P.slice().reverse();
    return partialPts(Q, cumLen(Q), -f).slice().reverse();
  }
  const total = L[L.length - 1], s = Math.max(1e-3, f) * total;
  let k = 1;
  while (k < L.length && L[k] < s) k++;
  if (k >= L.length) return P;
  const t = (s - L[k - 1]) / Math.max(1e-9, L[k] - L[k - 1]);
  return P.slice(0, k).concat([P[k - 1].clone().lerp(P[k], t)]);
}
// grown part g (0..1 of its length, 0..-1 from its last end) and lifted end h (mm): the shape assembly_play.apply() gives the tube
// look (electric wires only): 1 = the wire being plugged now, 2 = a wire plugged before, 0 = as it is
function setShape(it, g, h, look) {
  if (!it.pts) return;
  look = it.elec ? look || 0 : 0;
  g = Math.round(g * 400) / 400;
  h = it.sw || it.keys ? Math.round(h * 4) / 4 : 0;
  if (g === it.grown && h === it.bent && look === it.look) return;
  if (!it.fulls.includes(it.mesh.geometry)) it.mesh.geometry.dispose();
  if (Math.abs(g) >= 1 && !h) it.mesh.geometry = it.fulls[look] || (it.fulls[look] = shapeOf(it, it.pts, look));
  else {
    const P = bentPts(it, h);
    it.mesh.geometry = shapeOf(it, partialPts(P, h ? cumLen(P) : it.cum, g), look);
  }
  if (it.ghost) it.ghost.geometry = it.mesh.geometry;
  it.grown = g;
  it.bent = h;
  it.look = look;
}
