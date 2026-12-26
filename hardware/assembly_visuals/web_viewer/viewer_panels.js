/* The lists beside the picture (this step, what it needs, all parts, all steps), the check list and the action on the picture, the info box. */
'use strict';
// ------------------------------------------------------------------ UI pieces
function renderHead() {
  const s = steps[ui.si];
  $('#scode').textContent = s.code;
  $('#stitle').textContent = s.short;
  $('#stext').textContent = s.plates ? A1_TEXT : s.text;
  $('#carelist').replaceChildren(...s.care.map((c) => el('li', '', c)));      // what to mind in this step (care_notes.py)
  $('#care').hidden = !s.care.length;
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
      if (n[2]) { const sw = el('i', 'sw'); sw.style.background = css(n[2]); e.append(sw); }   // a wire that is in, in its colour
      e.append(document.createTextNode(n[1]));
      box.append(e);
    }
    box.classList.toggle('many', rows.length > 6);
    // the action and the legend keep off a list of wires on the right of a wide stage
    stage.style.setProperty('--listw', s.wl && rows === s.wl && stage.clientWidth >= 700 ? `${box.offsetWidth + 12}px` : '0px');
  }
  const on = rows.map((r) => t >= r[0] || t >= s.dur - 0.01);
  // a long list on a low stage: the newest lines that fit
  const kids = [...box.children];                      // the last line is never taken away, so its height can be read
  const pitch = kids.length ? kids[kids.length - 1].offsetHeight + (rows.length > 6 ? 4 : 6) : 30;
  const fit = Math.max(3, Math.floor((stage.clientHeight - 24) / pitch)), last = on.lastIndexOf(true);
  kids.forEach((c, i) => { c.classList.toggle('on', on[i]); c.style.display = rows.length > fit && i <= last - fit ? 'none' : ''; });
}
function renderAct(a, i) {
  const box = $('#actnow');
  if (!a) { box.hidden = true; return; }
  box.hidden = false;
  box.textContent = '';
  const tl = ui.tl;
  box.append(el('div', 'k', `동작 ${i + 1} / ${tl.acts.length} · ${KIND_TAG[a.k] || ''}`));
  const m = el('div', 'm');
  if (a.k === 'wire' || a.k === 'plug') {   // the wire being plugged, in its colour (the leads that go in together: each once)
    const elec = a.items.map((n) => items[nameIndex[n]]).filter((it) => it && it.elec);
    for (const c of new Set(elec.map((it) => css(it.d.c)))) {
      const sw = el('i', 'sw');
      sw.style.background = c;
      m.append(sw);
    }
  }
  m.append(document.createTextNode(a.text));
  box.append(m);
  const sub = actSub(a);
  if (sub) box.append(el('div', 's', sub));
}
// what the wire colours mean (hardware/배선표.md), for every step that lays a wire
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
    const mm = a.items.map((n) => +(((info[items[nameIndex[n]].k] || {}).cable || '').match(/계산한 길이 (\d+) mm/) || [0, 0])[1]);
    return mm.every((v) => v > 0) ? c.replace(/계산한 길이 \d+ mm/, `계산한 길이 ${Math.min(...mm)}~${Math.max(...mm)} mm`) : c;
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
    ['선 색', '은 배선표를 따랐습니다. 지금 꽂는 선은 굵게, 먼저 꽂은 선은 옅게 보입니다.'],
    ['재생', '을 누르면(스페이스 키) 조립 영상과 같은 순서로 움직입니다. P 부품 소개, M 안 맞으면 잴 곳, A 출력부터 H 벽에 걸기까지 한 단계가 끝나면 다음 단계로 넘어갑니다.'],
    ['부품 소개(P1~P6)', '에서는 부품을 하나씩 따로 보여 주고, 옆 카드에 이름 · 수량 · 용도와 판매 페이지 사진이 나옵니다. 흐리게 보이는 것은 그 부품이 들어가는 자리 둘레입니다.'],
    ['안 맞으면 잴 곳(M1~M6)', '에서는 산 부품 가운데 출력 판 모양을 정하는 곳을 분홍 치수선으로 보여 줍니다. 뽑기 전에 재지 않아도 됩니다. 조립하다 안 맞는 부품만 재고, CAD에 넣은 값과 다르면 CAD를 고쳐 그 판만 다시 뽑습니다.'],
    ['자세히', '를 켜 두면 나사 · 너트 · 선 하나마다 카메라가 가까이 가서 천천히 보여 주고, 부품 카드도 읽을 시간을 줍니다. 끄면 조립 영상과 같은 빠르기입니다.'],
    ['이 단계', ' 탭에는 지금 단계의 동작(부품 소개에서는 카드)이 차례대로 있습니다. 줄을 누르면 그 동작부터 다시 봅니다.'],
    ['부품을 누르면', ' 이름, 하는 일, 나사 규격과 조이는 정도가 나옵니다. 준비물 탭은 이 단계에서 쓰는 것, 부품 사전은 전체 목록입니다.'],
    ['화면을 끌면', ' 돌려 볼 수 있고, 휠이나 두 손가락으로 크기를 바꿉니다. 카메라 다시 따라가기를 누르면 원래대로 돌아옵니다.'],
    ['← →', ' 키로 이전 · 다음 단계로 갑니다.'],
  ].forEach(([b, t]) => { const li = el('li'); li.append(el('b', '', b), document.createTextNode(t)); ol.append(li); });
  p.append(ol);
}
function renderCards(p, s) {
  p.append(el('p', 'hint', s.measure ? `잴 부품 ${s.cards.length}개입니다. 분홍 치수선이 잴 곳이고, 숫자는 CAD에 넣은 값(mm)입니다. 줄을 누르면 그 부품으로 갑니다.`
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
  if (s.plates) { renderPlates(p); return; }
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
  p.append(el('p', 'hint', '판을 누르면 그 판의 부품이 조립된 자리에서 빛납니다. 뽑는 차례(hardware/cad/print/README.md의 판 목록)로 적었습니다. 앞의 번호는 판 번호이고, SD 카드의 파일 번호와 같습니다.'));
  const ol = el('ol', 'rows');
  let white = 0, blue = 0, wall = 0, all = 0;
  for (const pl of D.plates) {
    const li = el('li');
    const b = el('button', 'row plate' + (pl.order ? '' : ' later'));
    b.type = 'button';
    b.append(el('span', 'no', pl.order ? String(pl.order).padStart(2, '0') : '나중'));
    const tx = el('span', 'tx', pl.name.replace(/^(\d+판)_/, '$1 · ').replace(/_/g, ' '));
    tx.append(el('small', '', `${pl.what}`));
    tx.append(el('small', '', `색 ${pl.color} · ${pl.sheet}${pl.sd ? ' · SD ' + pl.sd : ''}${pl.later ? ' · ' + pl.later : ''}`));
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
  const note = el('p', 'hint', `두 롤로 나눠 뽑습니다. 흰색 롤에서 ${gram(white)}, 파란색 롤에서 ${gram(blue)}(벽 거치대 09판까지 ${gram(blue + wall)})이 듭니다. 수신기 11판은 ${gram(all - wall)}, 벽 거치대까지 모두 ${gram(all)}입니다(Bambu Studio 계산값. 무광 PLA는 약 6% 더 들 수 있습니다). "숨음"은 머리 덮개 안에 들어가 겉에서 보이지 않는 판입니다.`);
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
  if (n.total && n.kind === '너트') rows.push(['모두', `${n.total}개`]);
  if (n.mate) rows.push(['같이 쓰는 것', n.mate]);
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
/* "SMA–U.FL 어댑터 16개" is one thing in the scene, and 16 on the table */
function counted(name, n) {
  const m = n === 1 && name.match(/^(.*?) (\d+)(?:개|가닥)(\(.*\))?$/);
  return m ? [m[1] + (m[3] || ''), m[2]] : [name, n];
}
function renderUses() {
  const p = $('#p-use'), s = steps[ui.si];
  p.textContent = '';
  if (s.plates) { p.append(el('p', 'hint', '출력 판은 "이 단계" 탭에 있습니다.')); return; }
  if (s.measure) { p.append(el('p', 'hint', '안 맞으면 잴 곳 단계입니다. 부품은 "이 단계" 탭에 있고, 줄을 누르면 그 부품으로 갑니다. 조립하다 안 맞는 부품이 있을 때만 자로 재 봅니다.')); return; }
  if (s.intro) { p.append(el('p', 'hint', '부품 소개 단계입니다. 부품 목록은 "이 단계" 탭에 있고, 줄을 누르면 그 부품 카드로 갑니다.')); return; }
  // what an earlier step has put together comes in as one piece; its screws and nuts are in it already
  const had = s.had || {}, fresh = {}, ready = {};
  for (const [key, n] of Object.entries(s.uses)) {
    if (n > (had[key] || 0)) fresh[key] = n - (had[key] || 0);
    else if (info[key] && !['나사', '너트'].includes(info[key].kind)) ready[key] = n;
  }
  const g = useRows(fresh), old = useRows(ready).flatMap(([, keys]) => keys);
  if (!g.length && !old.length) { p.append(el('p', 'hint', s.code === '0' ? '완성품입니다. 부품 사전 탭에서 모든 부품을 볼 수 있습니다.' : '이 단계에서 새로 쓰는 부품이 없습니다.')); return; }
  p.append(el('p', 'hint', (g.length ? '이 단계에서 새로 꺼내는 것들입니다.' : '이 단계에서 새로 꺼내는 부품은 없습니다.') + ' 누르면 장면에서 빛나고 설명이 나옵니다.'));
  if (old.length) g.push(['앞에서 조립해 둔 것', old]);
  for (const [kind, keys] of g) {
    p.append(el('h4', '', kind === '출력' ? '출력 부품' : kind));
    const ul = el('ul', 'rows');
    for (const key of keys) {
      const n = info[key];
      const b = el('button', 'row');
      b.type = 'button';
      const [name, count] = counted(n.name, fresh[key] || ready[key]);
      b.append(el('span', 'no', '×' + count));
      const tx = el('span', 'tx', name);
      const sub = n.kind === '선' ? `${n.a} → ${n.b}` : n.kind === '나사' || n.kind === '너트' ? (n.note || '').split('. ')[0] : '';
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
    return (n.name + ' ' + k + ' ' + (n.mate || '') + ' ' + (n.note || '') + ' ' + (n.a || '') + ' ' + (n.b || '') + ' ' + (n.label || '')).toLowerCase().includes(q);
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
      const sub = n.kind === '선' ? `${n.a} → ${n.b}` : (n.note || '').split('. ')[0];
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
