/* DeteCam receiver, interactive assembly viewer: helpers, the data, and the words that do not come from the data.
   index.html reads these files one after another; they share their top-level names:
     viewer_base.js     helpers, data, words
     viewer_studio.js   renderer, camera, light, how the materials look
     viewer_shapes.js   solids, photos on the parts, wires -> items
     viewer_motion.js   where every item is at a time of a step, timeline, camera poses
     viewer_cards.js    cards of the parts (P1..P6) and dimension lines (M1..M6)
     viewer_labels.js   labels on the picture
     viewer_panels.js   lists beside the picture, info box
     viewer.js          player: what is drawn now, buttons, keys
   Plain scripts, not ES modules: the page is also opened from the disk, where browsers do not load modules.
   Data: assembly_data.js (made by hardware/assembly_visuals/export_web_viewer_data.py). */
'use strict';
const D = window.DETECAM_SCENE;
const $ = (s) => document.querySelector(s);
const DEG = Math.PI / 180;
const ease = (t) => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const REDUCE = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
// as assembly_overlay.wrap(): a number and its unit ("12.6 mm") stay on one line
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
const broken = !window.THREE || !THREE.OrbitControls ? '3D 라이브러리(three.js)를 받지 못했습니다. 인터넷 연결을 확인하고 다시 열어 주세요.'
  : !D ? '장면 자료(assembly_data.js)를 읽지 못했습니다. index.html과 같은 폴더에 assembly_data.js가 있어야 합니다.' : '';
if (broken) { fail(broken); throw new Error(broken); }

const KIND_TAG = { screw: '나사', nut: '너트', wire: '선', plug: '꽂기', part: '부품', turn: '돌리기', move: '움직임', card: '카드' };
const PACE = {                          // detailed mode: seconds to move the camera, least time to show, time to read
  screw: { a: 0.6, min: 2.4, r: 0.35 }, nut: { a: 0.45, min: 1.4, r: 0.25 }, wire: { a: 0.6, min: 2.8, r: 0.4 },
  plug: { a: 0.45, min: 1.4, r: 0.3 }, part: { a: 0.55, min: 1.8, r: 0.3 }, turn: { a: 0.6, min: 2.8, r: 0.4 }, move: { a: 0, min: 0, r: 0.3 },
};
const CARD_MIN = 4;                     // detailed mode: least seconds a parts card stays (the video gives 1.6 to 2.4 s)
const MEASURE_MIN = (c) => 4 + 2 * c.dims.length;   // detailed mode: a measuring card (M1..M6) stays longer, 2 s more for each line
const NEAR = { screw: 150, nut: 140, plug: 150, wire: 180, part: 210, turn: 280 };
const SECTIONS = { 0: '시작', P: 'P. 부품 소개', M: 'M. 안 맞으면 잴 곳', S: '시작하기 전에', A: 'A. 출력과 다듬기', B: 'B. 고리', C: 'C. 머리 상자', D: 'D. 뚜껑과 고리', E: 'E. 받침',
  F: 'F. 받침 배선과 머리 얹기', G: 'G. 확인과 덮개', H: 'H. 벽에 걸기' };
const KIND_ORDER = ['출력', '전자', '안테나', '받침', '나사', '너트', '선', '시험', '벽'];
const A1_TEXT = '출력 부품을 판별로 뽑습니다(Bambu Lab X1 Carbon, PLA, 서포트 없음). 목록에서 판을 누르면 그 판의 부품이 조립된 자리에서 빛납니다. '
  + '판 12개 모두 텍스처 PEI 판에서 뽑습니다. 날개는 필름 붙일 면이 위로 오게 눕혀 그 윗면을 다림질합니다(B1에서 이 면에 필름을 붙임). 시간 · 무게는 Bambu Studio 계산값입니다.';
const NF = 8;                           // an item's state: shown, opacity, grown part, offset x y z, turn, lift of its plugged end
const ZP = D.zp;
const VID = D.video;                    // the video frame: size, where the part sits beside the card, chip colours
const info = D.info;
const steps = D.steps;
