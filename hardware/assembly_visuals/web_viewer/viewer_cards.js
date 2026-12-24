/* The cards that introduce the parts (P1..P6) and the cards with where to measure a part that does not fit (M1..M6): camera, words, dimension lines. */
'use strict';
// ------------------------------------------------------------------ parts introduction (P1..P6): one card per part
function cardAt(s, t) {
  let ci = 0;
  for (let j = 0; j < s.cards.length; j++) if (s.cards[j].t0 <= t + 1e-9) ci = j;
  return ci;
}
// assembly_cards.intro_pose(): the camera turns about the part while the card is shown (start, end and focal point exported)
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
// how much nearer or farther than in the video the camera stands: the part fills the free part of this stage, all the way round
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
  const full = c.fb ? 0.8 : 0.84;                      // a measuring card leaves room for its words
  for (let pass = 0; pass < 6; pass++) {
    let need = 0;
    for (const u of [0, 0.5, 1]) {
      const pose = introCam(c, u, k);
      const fwd = pose.foc.clone().sub(pose.pos).normalize(), right = fwd.clone().cross(UP).normalize(), up = right.clone().cross(fwd);
      for (const q of corners) {
        const v = q.clone().sub(pose.pos), z = Math.max(1, v.dot(fwd));
        need = Math.max(need, Math.abs(v.dot(right) / z / (tanH * asp)) / hx, Math.abs(v.dot(up) / z / tanH) / hy);
      }
    }
    if (Math.abs(need - full) < 0.01) break;
    k = Math.max(0.2, k * need / full);
  }
  c.fit[L.key] = k;
  return k;
}
let viewOff = '';
function setViewOffset(L) {
  if (!L) { if (viewOff) { camera.clearViewOffset(); viewOff = ''; } return; }
  // the middle of the free part of the stage; beside the card a little above the middle, as in the video (assembly_cards.WIN_C)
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
    box.setAttribute('aria-label', `안 맞으면 잴 곳 ${ci + 1} / ${s.cards.length}: ${c.name}`);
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
// as assembly_cards.draw_dims(): thin extension lines from the part, the line with an arrow head at each end (outside,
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
