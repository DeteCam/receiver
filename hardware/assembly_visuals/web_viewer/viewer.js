/* The player: which step and time is shown, what is drawn for it, buttons, keys and clicks.  The other files are named in viewer_base.js. */
'use strict';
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
  resize();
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

// ------------------------------------------------------------------ what stands in the way, what glows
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
const ghostMat = new THREE.MeshBasicMaterial({ color: HL, transparent: true, opacity: 0.3, depthTest: false, depthWrite: false });
function ghostOf(it) {
  if (!it.ghost) {
    it.ghost = new THREE.Mesh(it.mesh.geometry, ghostMat);
    it.ghost.matrixAutoUpdate = false;
    it.ghost.renderOrder = 10;
    scene.add(it.ghost);
  }
  return it.ghost;
}
// opacity of an item (its clear parts stay clearer than the rest) and the glow of the parts at hand
function setLook(it, op, lit) {
  const f = op / it.mats[0].userData.own;
  for (const m of it.mats) {
    fade(m, Math.min(1, m.userData.own * f));
    m.emissive.setRGB(lit ? HL.r * 0.14 : 0, lit ? HL.g * 0.14 : 0, lit ? HL.b * 0.14 : 0);
  }
  it.mesh.castShadow = op > 0.6;            // a box drawn translucent does not darken what is in it
  if (lit) {
    const g = ghostOf(it);
    g.geometry = it.mesh.geometry;
    g.matrix.copy(it.mesh.matrix);
    g.matrixWorldNeedsUpdate = true;
    g.visible = true;
  } else if (it.ghost) it.ghost.visible = false;
}
// a step that plugs one wire at a time: all but this wire stands behind a veil of the same paleness at every distance
const VEIL = new THREE.Fog(0xe9edf5, -1.0e6, 0.73e6);
ghostMat.fog = false;
function setVeil(it, on) {
  for (const m of it.mats) if (m.fog !== on) { m.fog = on; m.needsUpdate = true; }
}
// the table under the receiver (or under the box while it is wired): only the shadow on it is drawn
function setTable(stand) {
  table.visible = !!stand;
  if (stand) table.position.z = stand.box.min.z + stand.mesh.matrix.elements[14] - 0.3;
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

// ------------------------------------------------------------------ one frame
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
  ghostMat.opacity = 0.22 + 0.12 * Math.sin(now / 180);
  setTable(null);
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
  shadowsNow(`${ui.si}:${ci}`, controls.target, camera.position.distanceTo(controls.target));
  renderer.render(scene, camera);
}

function update(now) {
  const tl = ui.tl, s = steps[ui.si];
  const seg = segAt(tl, ui.x);
  const t = stepTime(seg, ui.x);
  if (s.intro) { updateIntro(now, s, t); return; }
  const isA1 = !!s.plates;                  // the list of the print plates: the printed parts where they sit when it is built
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
  const wnow = isA1 ? null : wiresNow(s, t);   // the wire being plugged thicker, the wires plugged before paler (as in the video)
  const calm = !!(s.one && wnow);
  scene.fog = calm ? VEIL : null;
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
    if (calm || !it.mats[0].fog) setVeil(it, !(calm && wnow.has(i)));
    // an electric wire keeps its own colour while it is plugged (its thickness marks it); other things glow
    setLook(it, op, (focusSet.has(i) && !(it.elec && wnow)) || hl.has(i) || (plateSet && plateSet.has(i)));
  }
  ghostMat.opacity = 0.22 + 0.12 * Math.sin(now / 180);
  const seen = (n) => (items[nameIndex[n]].mesh.visible ? items[nameIndex[n]] : null);
  setTable(isA1 || seen('wall') ? null : seen('feet') || seen('H1_box_tray'));

  // camera.  Beside the list of wires (on the right of a wide stage) the picture stands in the free part, as in the video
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
    const round = s.rv && t >= s.rv[0] && t < s.rv[1];   // no labels while the camera goes round the wires
    for (const lab of s.labels) {
      if (round || calm || t < lab.t0 || (lab.t1 != null && t >= lab.t1)) continue;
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
  shadowsNow(`${ui.si}:${t.toFixed(3)}:${ui.plateHl || ''}`, controls.target, camera.position.distanceTo(controls.target));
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
  const hits = ray.intersectObjects(items.filter((it) => it.mesh.visible && it.mats[0].opacity > 0.2).map((it) => it.mesh), false);
  if (hits.length) showInfo(items[hits[0].object.userData.i].k, { flash: false });
  else hideInfo();
});
window.addEventListener('hashchange', () => {
  const i = steps.findIndex((s) => '#' + s.code === decodeURIComponent(location.hash));
  if (i >= 0 && i !== ui.si) goStep(i, { play: false });
});

const size = { w: 0, h: 0 };
function resize() {
  $('.view').style.setProperty('--head', $('.stephead').offsetHeight + 'px');     // the text of the step takes its room from the picture
  const w = stage.clientWidth, h = stage.clientHeight;
  if (!w || !h || (w === size.w && h === size.h)) return;
  size.w = w; size.h = h;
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
  if (picLoaded) { picLoaded = false; ui.dirty = true; }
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
window.__asm = { ui, steps, items, goStep, setPlaying, info, camera, renderer, scene, controls, update };
