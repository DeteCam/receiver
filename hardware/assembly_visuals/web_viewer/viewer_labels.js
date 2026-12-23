/* Labels on the picture: a point of the scene, a line, a word; they keep off each other and off the cards. */
'use strict';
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
    const at = `translate(${L.x.toFixed(1)}px, ${L.y.toFixed(1)}px)`;
    e.firstChild.style.transform = at;
    t.style.transform = `translate(${(L.x + bx).toFixed(1)}px, ${(L.y + by).toFixed(1)}px)`;
    const nx = clamp(0, bx, bx + bw), ny = clamp(0, by, by + bh), len = Math.hypot(nx, ny), ln = e.children[1];
    ln.style.display = (L.tag && by > -9 - bh && by < 0) || len < 3 ? 'none' : '';
    ln.style.width = len.toFixed(1) + 'px';
    ln.style.transform = `${at} rotate(${Math.atan2(ny, nx).toFixed(4)}rad)`;
  }
  labQ = [];
}
