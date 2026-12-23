/* The photo studio of the viewer, as in the video (assembly_visuals/studio.py): a bright room with soft boxes, a key light that
   casts soft shadows, and physically based materials (metal, plastic, matt PLA, rubber, solder mask, clear plastic). */
'use strict';
const cv = $('#cv'), stage = $('#stage');
const renderer = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
renderer.outputEncoding = THREE.sRGBEncoding;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;       // drawn again only when something has moved (shadowsNow)
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(D.fov, 16 / 9, 2, 8000);
camera.up.set(0, 0, 1);
scene.add(camera);

// ------------------------------------------------------------------ the room, seen only in what it reflects
// brightness of the room in a direction (z is up): brighter toward the ceiling and never darker than room[2] (light from the table);
// soft boxes at [az from, to, el from, to, light]
function roomLight(x, y, z) {
  const S = D.mesh.studio, elv = Math.asin(clamp(z, -1, 1)) / DEG, az = (Math.atan2(y, x) / DEG + 360) % 360;
  let v = Math.max(S.room[0] + S.room[1] * elv / 90, S.room[2]);
  for (const [a0, a1, e0, e1, light] of S.boxes) if (az >= a0 && az <= a1 && elv >= e0 && elv <= e1) v = light;
  return v;
}
scene.environment = (() => {
  const w = 256, h = 128, px = new Float32Array(w * h * 4);
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const lat = ((j + 0.5) / h - 0.5) * Math.PI, lon = ((i + 0.5) / w - 0.5) * 2 * Math.PI;   // three.js: y is the pole of a panorama
    const v = roomLight(Math.cos(lon) * Math.cos(lat), Math.sin(lat), Math.sin(lon) * Math.cos(lat)), k = 4 * (j * w + i);
    px[k] = px[k + 1] = px[k + 2] = v;
    px[k + 3] = 1;
  }
  const t = new THREE.DataTexture(px, w, h, THREE.RGBAFormat, THREE.FloatType);
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.minFilter = t.magFilter = THREE.NearestFilter;
  t.needsUpdate = true;
  const pm = new THREE.PMREMGenerator(renderer), env = pm.fromEquirectangular(t).texture;
  t.dispose();
  pm.dispose();
  return env;
})();

// ------------------------------------------------------------------ lamps
const HEAD = 0.1, HEAD_CARD = 0.22;     // the lamp at the camera; brighter for the cards (one part, seen from the side)
const ROOM_DULL = 0.52, ROOM_METAL = 1;   // how much of the room plastic and metal show: the key light gives the rest
const headLight = new THREE.DirectionalLight(0xffffff, HEAD);
headLight.position.set(-0.35, 0.45, 1);
camera.add(headLight);
camera.add(headLight.target);
headLight.target.position.set(0, 0, -1);
const key = new THREE.DirectionalLight(0xffffff, 0.48);     // from the brightest soft box
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.radius = 2.5;
key.shadow.bias = -0.0006;
key.shadow.normalBias = 0.5;
scene.add(key, key.target);
let keyAt = '';
// the lamp and its shadow around what the camera looks at: close-ups get the whole map for a small piece
function aimKey(foc, dist) {
  const r = clamp(Math.ceil(dist * 0.42 / 40) * 40, 60, 480), g = r / 8;
  const x = Math.round(foc.x / g) * g, y = Math.round(foc.y / g) * g, z = Math.round(foc.z / g) * g, at = [x, y, z, r].join();
  if (at === keyAt) return false;
  keyAt = at;
  key.target.position.set(x, y, z);
  key.position.set(x + 420, y + 330, z + 620);
  const c = key.shadow.camera;
  c.left = c.bottom = -r;
  c.right = c.top = r;
  c.near = 200;
  c.far = 1500;
  c.updateProjectionMatrix();
  key.updateMatrixWorld();
  key.target.updateMatrixWorld();
  return true;
}
let shadowKey = '';
function shadowsNow(what, foc, dist) {   // what: says what stands where; the shadows are drawn again when it changes
  const moved = aimKey(foc, dist);
  if (!moved && what === shadowKey) return;
  shadowKey = what;
  renderer.shadowMap.needsUpdate = true;
}
const table = new THREE.Mesh(new THREE.PlaneGeometry(2400, 2400), new THREE.ShadowMaterial({ opacity: 0.16 }));   // shows only the shadow on it
table.receiveShadow = true;
table.visible = false;
scene.add(table);

const controls = new THREE.OrbitControls(camera, cv);
controls.enableDamping = false;
controls.screenSpacePanning = true;
controls.minDistance = 20;
controls.maxDistance = 3000;

// ------------------------------------------------------------------ materials
const lin = (v) => Math.pow(v, 2.2);         // colours are given as they are seen; light is added up in linear values
const linColor = (c) => new THREE.Color(lin(c[0]), lin(c[1]), lin(c[2]));
const HL = new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue('--hl').trim() || '#0f9bf0').convertSRGBToLinear();
const LOOKS = {};
for (const [name, metal, rough, opacity] of D.mesh.looks) LOOKS[name] = { metal, rough, opacity };
let picLoaded = false;                        // a photo has come in: draw once more
const pics = D.mesh.pics.map((src) => {
  const t = new THREE.TextureLoader().load(src, () => { picLoaded = true; });
  t.encoding = THREE.sRGBEncoding;
  t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  return t;
});
// a surface of an item: its look, a photo on it or its own colours, point by point
function surface(look, pic) {
  const L = LOOKS[look];
  const m = new THREE.MeshStandardMaterial({ metalness: L.metal, roughness: L.rough, side: THREE.DoubleSide, vertexColors: pic == null, map: pic == null ? null : pics[pic],
    envMapIntensity: L.metal ? ROOM_METAL : ROOM_DULL });
  m.userData.own = L.opacity;
  fade(m, L.opacity);
  return m;
}
function fade(m, op) {
  const tr = op < 0.999;
  if (m.opacity === op && m.transparent === tr) return;
  m.opacity = op;
  m.transparent = tr;
  m.depthWrite = !tr;
  m.needsUpdate = true;
}
