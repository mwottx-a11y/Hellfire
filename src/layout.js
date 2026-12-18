// Player-arranged touch controls: where the five action buttons sit and how big they are, kept separately for
// portrait and landscape. The movement stick follows automatically: it takes the half of the screen the attack
// button is not on, so the whole layout can be mirrored for left-handed play just by dragging.
import { G } from './state.js';
import { saveMeta } from './meta.js';
import { clamp } from './util.js';

const ACTS = ['attack', 'dash', 'special', 'cast', 'wrath'];
const BASE = { attack: 88, dash: 66, special: 62, cast: 62, wrath: 56 };     // default diameters, matching style.css
const MIN_SCALE = 0.75, MAX_SCALE = 1.4, EDGE = 4;
const btn = (a) => document.getElementById('btn-' + a);
const orient = () => (window.innerHeight > window.innerWidth ? 'portrait' : 'landscape');

let editing = false;
let bar = null;
let onDone = null;
const drags = new Map();       // pointerId -> { act, dx, dy }

/** True while the arrange-controls screen is up; game input ignores the buttons and the stick meanwhile. */
export const layoutEditing = () => editing;

function store(create) {
  const s = G.meta.settings;
  if (!s.layout && create) s.layout = {};
  const all = s.layout;
  if (!all) return null;
  const o = orient();
  if (!all[o] && create) all[o] = { scale: 1, pos: {} };
  return all[o] || null;
}

/** Stored anchor -> centre on the current screen. Positions are kept as a distance from the nearer edge on each
 *  axis, so a layout survives the browser bars appearing, a notch, or a slightly different screen. */
function centre(p) {
  return { x: p.h === 'l' ? p.x : window.innerWidth - p.x, y: p.v === 't' ? p.y : window.innerHeight - p.y };
}
function anchor(cx, cy) {
  const W = window.innerWidth, H = window.innerHeight;
  return {
    h: cx < W / 2 ? 'l' : 'r', x: Math.round(cx < W / 2 ? cx : W - cx),
    v: cy < H / 2 ? 't' : 'b', y: Math.round(cy < H / 2 ? cy : H - cy),
  };
}
function place(el, cx, cy, size) {
  const r = size / 2;
  cx = clamp(cx, r + EDGE, window.innerWidth - r - EDGE);
  cy = clamp(cy, r + EDGE, window.innerHeight - r - EDGE);
  el.style.left = (cx - r) + 'px'; el.style.top = (cy - r) + 'px';
  el.style.right = 'auto'; el.style.bottom = 'auto';
  return [cx, cy];
}

/** Put the buttons where the player left them for this orientation (or back on the stylesheet defaults). */
export function applyLayout() {
  const L = G.meta && store(false);
  const scale = L ? clamp(L.scale || 1, MIN_SCALE, MAX_SCALE) : 1;
  for (const a of ACTS) {
    const el = btn(a);
    if (!el) continue;
    const size = Math.round(BASE[a] * scale);
    const custom = scale !== 1;
    el.style.width = custom ? size + 'px' : ''; el.style.height = custom ? size + 'px' : '';
    const p = L && L.pos && L.pos[a];
    if (p) { const c = centre(p); place(el, c.x, c.y, size); }
    else { el.style.left = ''; el.style.top = ''; el.style.right = ''; el.style.bottom = ''; }
  }
  placeStick();
}

/** The stick zone takes the side of the screen opposite the attack button. */
function placeStick() {
  const zone = document.getElementById('stick-zone'), a = btn('attack');
  if (!zone || !a) return;
  const r = a.getBoundingClientRect();
  const leftHanded = r.width > 0 && r.left + r.width / 2 < window.innerWidth / 2;
  zone.classList.toggle('right', leftHanded);
}

// ------------------------------------------------------------------------------------------------ editing
function down(e) {
  if (!editing) return;
  const el = e.currentTarget, r = el.getBoundingClientRect();
  e.preventDefault(); e.stopImmediatePropagation();
  try { el.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
  drags.set(e.pointerId, { act: el.dataset.act, dx: e.clientX - (r.left + r.width / 2), dy: e.clientY - (r.top + r.height / 2) });
  el.classList.add('dragging');
}
function move(e) {
  const d = drags.get(e.pointerId);
  if (!editing || !d) return;
  e.preventDefault();
  const el = btn(d.act), L = store(true);
  const [cx, cy] = place(el, e.clientX - d.dx, e.clientY - d.dy, el.getBoundingClientRect().width);
  L.pos[d.act] = anchor(cx, cy);
  if (d.act === 'attack') placeStick();
}
function up(e) {
  const d = drags.get(e.pointerId);
  if (!d) return;
  drags.delete(e.pointerId);
  btn(d.act).classList.remove('dragging');
  if (editing) saveMeta();
}

function setScale(v) {
  const L = store(true);
  // keep every button centred where it is while it grows or shrinks
  for (const a of ACTS) {
    if (L.pos[a]) continue;
    const r = btn(a).getBoundingClientRect();
    L.pos[a] = anchor(r.left + r.width / 2, r.top + r.height / 2);
  }
  L.scale = clamp(v, MIN_SCALE, MAX_SCALE);
  applyLayout();
}

function refreshBar() {
  if (!bar) return;
  const L = store(false);
  bar.querySelector('#lb-size').value = Math.round((L ? L.scale || 1 : 1) * 100);
  bar.querySelector('#lb-orient').textContent = orient() === 'portrait' ? 'This is your portrait layout; landscape keeps its own.' : 'This is your landscape layout; portrait keeps its own.';
}

/** Open the arrange-controls screen. `done` runs when the player leaves it. */
export function editLayout(done) {
  if (editing) return;
  editing = true; onDone = done || null;
  document.body.classList.add('layout-edit');
  bar = document.createElement('div');
  bar.id = 'layout-bar';
  bar.innerHTML = `<div class="lb-title">Arrange your controls</div>
    <div class="lb-note">Drag each button to where your thumb rests. <span id="lb-orient"></span></div>
    <div class="slider"><label>Size</label><input id="lb-size" type="range" min="${MIN_SCALE * 100}" max="${MAX_SCALE * 100}" step="5"></div>
    <div class="lb-row"><button class="btn small ghost" id="lb-reset">Reset</button><button class="btn small" id="lb-done">Done</button></div>`;
  document.getElementById('controls').appendChild(bar);
  const size = bar.querySelector('#lb-size');
  size.addEventListener('input', () => setScale(size.value / 100));
  size.addEventListener('change', saveMeta);
  bar.querySelector('#lb-reset').addEventListener('click', (e) => {
    e.preventDefault();
    const all = G.meta.settings.layout;
    if (all) delete all[orient()];
    saveMeta(); applyLayout(); refreshBar();
  });
  bar.querySelector('#lb-done').addEventListener('click', (e) => { e.preventDefault(); endEdit(); });
  refreshBar();
}

function endEdit() {
  if (!editing) return;
  editing = false; drags.clear();
  for (const a of ACTS) btn(a).classList.remove('dragging', 'down');
  document.body.classList.remove('layout-edit');
  if (bar) { bar.remove(); bar = null; }
  saveMeta();
  const cb = onDone; onDone = null;
  if (cb) cb();
}

export function initLayout() {
  for (const a of ACTS) {
    const el = btn(a);
    // capture phase, so an edit drag never reaches the game's own button handlers
    el.addEventListener('pointerdown', down, true);
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  }
  window.addEventListener('resize', () => { applyLayout(); refreshBar(); });
  applyLayout();
}
