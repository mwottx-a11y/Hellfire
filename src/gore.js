// Cartoon gore. Every foe bleeds its own colour: cinderlings and brutes bleed red, slag hounds bleed magma,
// drowned things leak ectoplasm, the training dummy spills straw. Hits spray droplets; kills burst into
// bouncing gibs (meat, bones, googly eyes, teeth); whatever lands is painted into the room's floor art, so
// a chamber keeps every splat until you leave it. Wick bleeds wax.
//
// Cost model: droplets and gibs are simulated in world space and capped; anything that comes to rest is
// stamped once into room.floorCanvas, after which it costs nothing to draw.
import { G, T } from './state.js';
import { TAU, clamp, rand, randInt, chance, pick } from './util.js';
import { ISO_X, ISO_Y, isoX, isoY, particle, P_SMOKE, P_GLOW, light, shadow, floatText, up } from './gfx.js';
import { tileCR, inHazard, VOID, WALL } from './world.js';
import { audio } from './audio.js';

// --------------------------------------------------------------------------------------- palettes
// c: the fluid, d: its dried rim on the floor, h: the glossy highlight, glow: it lights the floor while fresh
const BLOOD = {
  red: { c: '#e0203a', d: '#7e0a1c', h: '#ff9aa4' },
  magma: { c: '#ff7a1a', d: '#561404', h: '#ffe08a', glow: '#ff6a1a' },
  bile: { c: '#9ae830', d: '#365e0a', h: '#efffb0' },
  lurk: { c: '#4fd85a', d: '#145426', h: '#d0ffb0' },
  ecto: { c: '#62f0e2', d: '#0a5458', h: '#e0fffb', glow: '#5ce8e0' },
  violet: { c: '#b848f0', d: '#380c56', h: '#f2c0ff', glow: '#c060ff' },
  pink: { c: '#f048c8', d: '#560c46', h: '#ffc0f0' },
  amber: { c: '#ffc860', d: '#684210', h: '#fff4c8', glow: '#ffb347' },
  straw: { c: '#efcf7e', d: '#94743c', h: '#fff4c8', dry: true },
  wax: { c: '#fff0c8', d: '#c4a464', h: '#ffffff', glow: '#ffb070' },
  oil: { c: '#4a3e52', d: '#140e18', h: '#c8b8d8' },
  ink: { c: '#3a2a7a', d: '#0c0820', h: '#b8b0ff', glow: '#6a5aff' },
  sand: { c: '#e8c070', d: '#7a5a28', h: '#fff4c8', dry: true },
};
// blood and the bits each foe comes apart into
const FOES = {
  dummy: ['straw', ['straw', 'straw', 'button', 'patch', 'straw']],
  imp: ['red', ['meat', 'horn', 'eye', 'tooth', 'meat', 'bone']],
  wisp: ['amber', ['goo', 'eye', 'goo']],
  hound: ['magma', ['rock', 'bone', 'meat', 'tooth', 'eye', 'rock']],
  brute: ['red', ['meat', 'meat', 'bone', 'eye', 'tooth', 'bone', 'meat']],
  bloat: ['bile', ['goo', 'goo', 'eye', 'meat', 'goo']],
  knight: ['ecto', ['plate', 'plate', 'bone', 'eye', 'goo']],
  cantor: ['ecto', ['goo', 'eye', 'fishbone', 'goo']],
  lurker: ['lurk', ['meat', 'tooth', 'tooth', 'eye', 'goo']],
  seer: ['pink', ['eye', 'eye', 'eye', 'goo', 'meat']],
  priest: ['violet', ['bone', 'bone', 'skull', 'goo', 'bone']],
  exec: ['red', ['meat', 'bone', 'eye', 'tooth', 'meat', 'plate']],
  gorvak: ['magma', ['rock', 'rock', 'meat', 'bone', 'eye', 'tooth', 'plate']],
  seraphine: ['ecto', ['goo', 'eye', 'eye', 'fishbone', 'goo', 'bone']],
  azhkar: ['violet', ['bone', 'skull', 'eye', 'goo', 'plate', 'meat']],
  rat: ['red', ['meat', 'tooth', 'eye', 'bone']],
  snuffer: ['wax', ['wax', 'wax', 'eye', 'wax']],
  puffcap: ['bile', ['goo', 'goo', 'eye', 'goo']],
  gearling: ['oil', ['plate', 'plate', 'rock', 'eye']],
  scarab: ['sand', ['plate', 'rock', 'eye', 'plate']],
  gnasher: ['red', ['meat', 'tooth', 'tooth', 'eye', 'meat']],
  shade: ['ink', ['goo', 'eye', 'goo']],
  tallow: ['wax', ['wax', 'wax', 'wax', 'eye', 'meat', 'wax', 'tooth']],
  bryony: ['lurk', ['goo', 'eye', 'goo', 'bone', 'meat']],
  vigil: ['oil', ['plate', 'plate', 'rock', 'eye', 'plate', 'bone']],
  ossira: ['sand', ['bone', 'skull', 'rock', 'eye', 'plate']],
  gullet: ['red', ['meat', 'meat', 'tooth', 'tooth', 'eye', 'bone']],
  nox: ['ink', ['goo', 'eye', 'eye', 'goo', 'skull']],
  moth: ['amber', ['goo', 'eye']],
};
const MILD_OK = new Set(['bone', 'straw', 'button', 'patch', 'plate', 'rock', 'goo', 'fishbone', 'wax']);
const WORDS = ['SPLAT!', 'SQUELCH!', 'POP!', 'SPLORCH!', 'KA-SPLUT!', 'GLORP!', 'SPLOOSH!'];
// kills in quick succession earn a callout
const STREAK = [[3, 'TRIPLE SPLAT!', '#ffd166'], [5, 'GIBTASTIC!', '#ff8a5a'], [8, 'SPLATPOCALYPSE!', '#ff4d8a'], [12, 'UTTER MESS!', '#c87bff']];

const level = () => (G.meta && G.meta.settings && G.meta.settings.gore) || 'full';
const foeOf = (e) => FOES[e.type] || ['red', ['meat', 'bone', 'eye']];
export const bloodOf = (e) => BLOOD[foeOf(e)[0]];

// --------------------------------------------------------------------------------------- gib art
// Each kind of bit is drawn once per colour (two variants) into a small canvas, outlined in ink like the
// rest of the cast, then spun and scattered.
const RES = 4, BOX = 22, INK = '#1a0a10', BONE = '#f6eedc';
const GIB_K = 1.45;     // bits are drawn chunky so they read on a phone
const gibCache = new Map();
function blob(c, x, y, r, n, j, seed) {
  let s = seed || 1;
  const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const pts = [];
  for (let i = 0; i < n; i++) { const a = (i / n) * TAU; const rr = r * (1 - j + rnd() * j * 2); pts.push([x + Math.cos(a) * rr, y + Math.sin(a) * rr]); }
  c.beginPath();
  for (let i = 0; i <= n; i++) {
    const p = pts[i % n], q = pts[(i + 1) % n], mx = (p[0] + q[0]) / 2, my = (p[1] + q[1]) / 2;
    if (i === 0) c.moveTo(mx, my); else c.quadraticCurveTo(p[0], p[1], mx, my);
  }
  c.closePath();
}
const circ = (c, x, y, r) => { c.beginPath(); c.arc(x, y, r, 0, TAU); };
// fill a set of shapes with one ink outline around their union: stroke them all thick, then fill them all
function inked(c, shapes, fill, w = 2.2) {
  c.strokeStyle = INK; c.lineWidth = w;
  for (const s of shapes) { s(); c.stroke(); }
  c.fillStyle = fill;
  for (const s of shapes) { s(); c.fill(); }
}
const GIB = {
  meat(c, b, _, v) {
    blob(c, 0, 0, 4.4, 7, 0.32, 7 + v * 13); c.fillStyle = b.c; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    blob(c, 0.9, 1.1, 2.3, 5, 0.3, 3 + v); c.fillStyle = b.d; c.fill();
    if (!v) { circ(c, -2.7, -1.6, 1.3); c.fillStyle = BONE; c.fill(); c.stroke(); }
    c.fillStyle = b.h; c.globalAlpha = 0.85; c.beginPath(); c.ellipse(-1, -2.1, 1.5, 0.8, -0.5, 0, TAU); c.fill(); c.globalAlpha = 1;
  },
  bone(c, _, __, v) {
    const L = v ? 4.2 : 5.2;
    const sh = [() => { c.beginPath(); c.rect(-L, -1.15, L * 2, 2.3); }];
    for (const sx of [-1, 1]) for (const sy of [-1, 1]) sh.push(() => circ(c, sx * L, sy * 1.35, 1.65));
    inked(c, sh, BONE);
    c.strokeStyle = 'rgba(160,140,110,0.7)'; c.lineWidth = 0.6; c.beginPath(); c.moveTo(-L + 1, 0.7); c.lineTo(L - 1, 0.7); c.stroke();
  },
  eye(c, b, iris, v) {
    c.lineCap = 'round';
    c.strokeStyle = INK; c.lineWidth = 2.6; c.beginPath(); c.moveTo(2.4, 1.8); c.quadraticCurveTo(5.4, 2.4, 6.4 - v, 6); c.stroke();
    c.strokeStyle = b.c; c.lineWidth = 1.3; c.stroke();
    circ(c, 0, 0, 3.8); c.fillStyle = '#fbf6f0'; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    c.strokeStyle = 'rgba(220,30,60,0.75)'; c.lineWidth = 0.45;
    for (let i = 0; i < 4; i++) { const a = 0.4 + i * 0.5; c.beginPath(); c.moveTo(Math.cos(a) * 3.6, Math.sin(a) * 3.6); c.quadraticCurveTo(Math.cos(a + 0.3) * 2.6, Math.sin(a + 0.3) * 2.6, Math.cos(a) * 2, Math.sin(a) * 2); c.stroke(); }
    const ox = v ? 0.6 : -0.9, oy = v ? -0.8 : -0.4;
    circ(c, ox, oy, 2); c.fillStyle = iris || '#3aa0ff'; c.fill();
    circ(c, ox - 0.15, oy - 0.1, 1); c.fillStyle = '#0a0610'; c.fill();
    circ(c, ox - 0.8, oy - 0.8, 0.55); c.fillStyle = '#ffffff'; c.fill();
  },
  tooth(c, b) {
    c.beginPath();
    c.moveTo(-2.6, -1); c.quadraticCurveTo(-2.8, -3.2, -1.2, -3); c.quadraticCurveTo(0, -2.2, 1.2, -3); c.quadraticCurveTo(2.8, -3.2, 2.6, -1);
    c.lineTo(2, 2.6); c.quadraticCurveTo(1.4, 3.4, 0.8, 2.4); c.lineTo(0, 0.8); c.lineTo(-0.8, 2.4); c.quadraticCurveTo(-1.4, 3.4, -2, 2.6); c.closePath();
    c.fillStyle = '#fbf6ea'; c.fill(); c.strokeStyle = INK; c.lineWidth = 1; c.stroke();
    c.fillStyle = b.c; circ(c, 1.5, 2.6, 0.6); c.fill(); circ(c, -1.5, 2.6, 0.6); c.fill();
  },
  horn(c, b, tint) {
    c.beginPath(); c.moveTo(-2, 3); c.quadraticCurveTo(-2.8, -2.2, 2.6, -4.6); c.quadraticCurveTo(0.2, -0.6, 2, 3); c.closePath();
    c.fillStyle = tint || '#3a1a14'; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    c.strokeStyle = 'rgba(255,220,200,0.35)'; c.lineWidth = 0.6; c.beginPath(); c.moveTo(-1.2, 1.5); c.quadraticCurveTo(-1.4, -1.6, 1.6, -3.4); c.stroke();
    c.beginPath(); c.ellipse(0, 3, 2.1, 0.9, 0, 0, TAU); c.fillStyle = b.c; c.fill();
  },
  goo(c, b, _, v) {
    blob(c, 0, 0, 3.9, 6, 0.25, 11 + v * 5); c.fillStyle = b.c; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    circ(c, 3.4, 2.6, 1.2); c.fill(); c.stroke();
    c.fillStyle = b.h; c.globalAlpha = 0.9; c.beginPath(); c.ellipse(-1.2, -1.5, 1.4, 0.8, -0.6, 0, TAU); c.fill(); c.globalAlpha = 1;
  },
  plate(c, b, tint) {
    c.beginPath(); c.moveTo(-4.4, -2.4); c.lineTo(3.6, -3.4); c.lineTo(4.8, 1); c.lineTo(0.2, 3.4); c.lineTo(-3.8, 1.6); c.closePath();
    c.fillStyle = tint || '#9aa6b0'; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    c.strokeStyle = 'rgba(240,248,255,0.75)'; c.lineWidth = 0.8; c.beginPath(); c.moveTo(-3.8, -1.8); c.lineTo(3.2, -2.7); c.stroke();
    circ(c, 0, 0.2, 0.7); c.fillStyle = '#e8ecf0'; c.fill();
    c.fillStyle = b.c; c.beginPath(); c.ellipse(1.6, 2, 1.6, 0.8, 0.3, 0, TAU); c.fill();
  },
  rock(c, b, _, v) {
    c.beginPath(); c.moveTo(-4, -1.6); c.lineTo(-1.4, -3.8); c.lineTo(2.6, -3); c.lineTo(4.2, 0.4 + v); c.lineTo(1.4, 3.4); c.lineTo(-3, 2.6); c.closePath();
    c.fillStyle = '#2c1a14'; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    c.strokeStyle = b.h; c.lineWidth = 1; c.beginPath(); c.moveTo(-2.6, -0.6); c.lineTo(-0.4, 0.4); c.lineTo(0.6, -2); c.moveTo(-0.4, 0.4); c.lineTo(1.6, 2); c.stroke();
    c.strokeStyle = b.c; c.lineWidth = 0.5; c.stroke();
  },
  skull(c) {
    inked(c, [() => circ(c, 0, -0.8, 3.7), () => { c.beginPath(); c.rect(-2.3, 1.2, 4.6, 2.6); }], BONE);
    c.fillStyle = '#1a0a14';
    c.beginPath(); c.ellipse(-1.35, -0.6, 1.05, 1.3, 0.2, 0, TAU); c.fill();
    c.beginPath(); c.ellipse(1.35, -0.6, 1.05, 1.3, -0.2, 0, TAU); c.fill();
    c.beginPath(); c.moveTo(0, 0.9); c.lineTo(-0.5, 1.7); c.lineTo(0.5, 1.7); c.closePath(); c.fill();
    c.strokeStyle = '#6a5a4a'; c.lineWidth = 0.5; for (const x of [-1.2, 0, 1.2]) { c.beginPath(); c.moveTo(x, 2.4); c.lineTo(x, 3.8); c.stroke(); }
  },
  fishbone(c, b) {
    c.lineCap = 'round';
    const draw = () => {
      c.beginPath(); c.moveTo(-3.2, 0); c.lineTo(3.6, 0);
      for (const x of [-1.6, 0, 1.6]) { c.moveTo(x, -2.2); c.quadraticCurveTo(x + 0.7, 0, x, 2.2); }
      c.moveTo(3.6, 0); c.lineTo(5.2, -1.8); c.moveTo(3.6, 0); c.lineTo(5.2, 1.8);
    };
    c.strokeStyle = INK; c.lineWidth = 2.2; draw(); c.stroke(); c.strokeStyle = BONE; c.lineWidth = 0.9; draw(); c.stroke();
    c.beginPath(); c.moveTo(-3, -2); c.lineTo(-5.6, 0); c.lineTo(-3, 2); c.closePath(); c.fillStyle = BONE; c.fill(); c.strokeStyle = INK; c.lineWidth = 1; c.stroke();
    circ(c, -3.9, -0.3, 0.55); c.fillStyle = b.c; c.fill();
  },
  straw(c, _, __, v) {
    c.lineCap = 'round';
    const ang = [-0.5, -0.25, 0, 0.22, 0.48];
    for (const pass of [0, 1]) {
      c.strokeStyle = pass ? (v ? '#f6dc8a' : '#e8c46a') : INK; c.lineWidth = pass ? 0.9 : 2;
      for (const a of ang) { c.beginPath(); c.moveTo(-Math.cos(a) * 5, -Math.sin(a) * 5); c.lineTo(Math.cos(a) * 5, Math.sin(a) * 5); c.stroke(); }
    }
    c.fillStyle = '#7a4a24'; c.fillRect(-0.7, -1.8, 1.4, 3.6);
  },
  button(c) {
    circ(c, 0, 0, 3); c.fillStyle = '#d8402a'; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    circ(c, 0, 0, 2.1); c.strokeStyle = 'rgba(255,200,180,0.55)'; c.lineWidth = 0.5; c.stroke();
    c.fillStyle = '#2a0a08'; for (const [x, y] of [[-0.8, -0.8], [0.8, -0.8], [-0.8, 0.8], [0.8, 0.8]]) { circ(c, x, y, 0.42); c.fill(); }
  },
  patch(c) {
    c.beginPath(); c.rect(-3.8, -3.2, 7.6, 6.4); c.fillStyle = '#c8a060'; c.fill(); c.strokeStyle = INK; c.lineWidth = 1.1; c.stroke();
    c.setLineDash([1.1, 0.9]); c.strokeStyle = '#6a3a1a'; c.lineWidth = 0.6; c.beginPath(); c.rect(-2.8, -2.2, 5.6, 4.4); c.stroke(); c.setLineDash([]);
  },
  wax(c, b, _, v) {
    blob(c, 0, 0, 3.4, 6, 0.28, 5 + v * 9); c.fillStyle = b.c; c.fill(); c.strokeStyle = b.d; c.lineWidth = 0.9; c.stroke();
    c.fillStyle = '#ffffff'; c.globalAlpha = 0.9; c.beginPath(); c.ellipse(-1, -1.2, 1.2, 0.7, -0.5, 0, TAU); c.fill(); c.globalAlpha = 1;
  },
};
function gibImage(kind, b, tint) {
  const v = (Math.random() * 2) | 0;
  const key = kind + b.c + (tint || '') + v;
  let cv = gibCache.get(key);
  if (cv) return cv;
  cv = document.createElement('canvas'); cv.width = cv.height = BOX * RES;
  const c = cv.getContext('2d');
  c.setTransform(RES, 0, 0, RES, (BOX * RES) / 2, (BOX * RES) / 2);
  c.lineJoin = 'round';
  GIB[kind](c, b, tint, v);
  gibCache.set(key, cv);
  return cv;
}

// --------------------------------------------------------------------------------------- live pieces
const GRAV = 1150, LOOSE_MAX = 36;
const drops = [], gibs = [], stamps = [], hots = [], wets = [], screens = [], ghosts = [];
let dropMax = 260, gibMax = 70, splatSfxT = 0, wordT = 0, streakN = 0, streakT = -9, streakShown = 0, streakText = null;
const feet = { t: 0, b: null, x: 0, y: 0, side: 1, acc: 0 };
export { gibs };

export function clearGore() {
  drops.length = 0; gibs.length = 0; stamps.length = 0; hots.length = 0; wets.length = 0; screens.length = 0; ghosts.length = 0;
  feet.t = 0;
}

function drop(x, y, z, vx, vy, vz, s, b) {
  if (drops.length >= dropMax) drops.shift();
  drops.push({ x, y, z, vx, vy, vz, s, b });
}
/** A spray of droplets from height z, along world angle ang (or all round when ang is null). */
function spray(x, y, z, ang, n, speed, b, size = 1.6, spread = 0.9) {
  for (let i = 0; i < n; i++) {
    const a = ang === null ? rand(TAU) : ang + rand(-spread, spread);
    const sp = speed * rand(0.3, 1.1);
    drop(x, y, z * rand(0.7, 1.1), Math.cos(a) * sp, Math.sin(a) * sp, rand(60, 300), size * rand(0.6, 1.4), b);
  }
}
function gib(x, y, z, ang, speed, kind, b, s, tint, wet = true) {
  if (gibs.length >= gibMax) { const o = gibs.shift(); if (!o.fall && !o.sink) bake(o); }
  const a = ang === null ? rand(TAU) : ang + rand(-1.1, 1.1);
  const sp = speed * rand(0.35, 1);
  gibs.push({
    x, y, z, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, vz: rand(220, 420), rot: rand(TAU), vr: rand(-14, 14),
    img: gibImage(kind, b, tint), s, b, wet: wet && !b.dry, bleed: wet ? rand(0.4, 0.9) : 0, trail: 0, rest: 0, fall: 0, sink: 0,
  });
}
function hot(x, y, r, b, dur) {
  if (!b.glow) return;
  if (hots.length > 18) hots.shift();
  hots.push({ x, y, r, col: b.glow, t: dur, max: dur });
}
function wet(x, y, r, b) {
  if (b.dry || r < 6) return;
  if (wets.length > 40) wets.shift();
  wets.push({ x, y, r, b, t: G.time, amt: 3, dashT: 0 });
}
function splat(x, y, r, b, ang = null, power = 1) {
  stamps.push({ k: 0, x, y, r, b, ang, power, seed: (Math.random() * 1e6) | 0 });
  wet(x, y, r, b);
  hot(x, y, r, b, 3.5 + power);
}

// --------------------------------------------------------------------------------------- hooks
/** A direct hit: a spray out of the far side of the wound, and a mist. */
export function goreHit(e, dmg, o = {}, crit = false) {
  const L = level();
  if (L === 'off' || e.untargetable) return;
  const b = bloodOf(e);
  const k = L === 'mild' ? 0.4 : 1;
  const big = crit || o.heavy || o.kind === 'special';
  const ang = o.angle !== undefined ? o.angle : rand(TAU);
  const n = Math.round((big ? 9 : 4) * k * (e.boss ? 1.6 : 1) + (dmg > 40 ? 2 : 0));
  const z = e.r * (e.flying ? 1.8 : 1.1);
  spray(e.x, e.y, z, ang, n, big ? 320 : 220, b, e.boss ? 2.2 : 1.6, big ? 0.7 : 0.55);
  if (L === 'full') particle(P_SMOKE, ...up(e.x + Math.cos(ang) * e.r * 0.6, e.y + Math.sin(ang) * e.r * 0.6, z), rand(-10, 10), -10, 0.35, e.r * 0.7, b.c, { a: 0.45, end: e.r * 1.6 });
  // bosses and heavy blows knock bits off
  if (L === 'full' && (e.boss ? chance(big ? 0.5 : 0.12) : big && chance(0.2))) {
    const [, kinds] = foeOf(e);
    gib(e.x, e.y, z, ang, 220, pick(kinds), b, GIB_K * (e.boss ? 1.5 : 1), gibTint(e));
  }
  if (chance(big ? 0.7 : 0.3)) splat(e.x + Math.cos(ang) * e.r * 0.8, e.y + Math.sin(ang) * e.r * 0.8, rand(3, 5) * (e.r / 14), b, ang, 0.5);
}

const gibTint = (e) => (e.type === 'knight' ? '#8aa4ac' : e.type === 'exec' || e.type === 'azhkar' ? '#6a6070' : e.type === 'gorvak' ? '#8a8088' : e.bodyColor);

/** A kill: a pool under the body, a burst of droplets, and the bits. Overkill and big foes burst harder. */
export function goreKill(e, o = {}) {
  // a little ghost slips out and floats off, whatever the gore setting
  if (!e.boss && !e.minion && e.type !== 'dummy' && chance(0.45) && ghosts.length < 10) {
    ghosts.push({ x: isoX(e.x, e.y), y: isoY(e.x, e.y) - e.r * 1.6, s: clamp(e.r / 14, 0.8, 1.5), t: 0, max: rand(1.2, 1.6), ph: rand(TAU), tint: bloodOf(e).h });
  }
  const L = level();
  if (L === 'off') return;
  const b = bloodOf(e), [, kinds] = foeOf(e);
  const mild = L === 'mild';
  if (!e.minion || chance(0.5)) streak(e, mild);
  const over = clamp(Math.max(0, -e.hp) / Math.max(1, e.maxHp), 0, 3);
  const burst = e.boss || e.elite || over > 0.45 || o.heavy || o.crit || o.kind === 'special';
  const ang = o.angle !== undefined ? o.angle : null;
  const z = e.r * (e.flying ? 1.8 : 1);
  const size = GIB_K * (e.boss ? 2.1 : clamp(e.r / 14, 0.9, 1.8));
  // the pool where it fell, and a smear in the direction of the blow
  splat(e.x, e.y, e.r * (e.boss ? 1.9 : 1.35) * rand(0.9, 1.15), b, ang, e.boss ? 3 : burst ? 2 : 1.2);
  if (ang !== null) splat(e.x + Math.cos(ang) * e.r * 1.7, e.y + Math.sin(ang) * e.r * 1.7, e.r * 0.6, b, ang, 1.2);
  // droplets
  const n = Math.round((e.boss ? 70 : (burst ? 26 : 14) + e.r * 0.5) * (mild ? 0.4 : 1));
  spray(e.x, e.y, z, ang, Math.round(n * 0.6), burst ? 420 : 300, b, 1.8 * Math.sqrt(size), 1.2);
  spray(e.x, e.y, z, null, Math.round(n * 0.4), burst ? 300 : 200, b, 1.6 * Math.sqrt(size));
  // bits
  let gn = Math.round((e.boss ? 16 : 2 + e.r / 8) * (burst ? 1.8 : 1));
  if (mild) gn = Math.min(gn, 2);
  for (let i = 0; i < gn; i++) {
    let kind = kinds[i % kinds.length];
    if (mild && !MILD_OK.has(kind)) kind = kinds.find((k) => MILD_OK.has(k)) || 'goo';
    gib(e.x, e.y, z, ang, (burst ? 340 : 240) * (e.boss ? 1.3 : 1), kind, b, size * rand(0.85, 1.15), kind === 'eye' ? e.color : gibTint(e));
  }
  if (!mild) {
    audio.sfx(burst ? 'pop' : 'squelch', { volume: e.boss ? 1 : burst ? 0.8 : 0.55, pitch: clamp(1.3 - e.r / 40, 0.7, 1.3) });
    if (burst && (e.boss || e.elite || G.time > wordT)) {
      wordT = G.time + 1.2;
      // (above the damage number that made it, not on top of it)
      floatText(...up(e.x, e.y, e.r * 2 + 58), e.boss ? 'KA-SPLOOSH!' : pick(WORDS), b.h, e.boss ? 30 : 19, { dur: 1, vy: -100 });
    }
    if (e.boss || e.elite || (burst && chance(0.2))) screenSplat(b, e.boss ? 7 : e.elite ? 3 : 2);
  }
}

function streak(e, mild) {
  if (G.time - streakT > 1.4) { streakN = 0; streakShown = 0; }
  streakT = G.time; streakN++;
  for (let i = STREAK.length - 1; i >= 0; i--) {
    const [n, word, col] = STREAK[i];
    if (streakN < n || streakShown >= n) continue;
    streakShown = n;
    const p = G.player || e;
    if (streakText) streakText.t = streakText.dur;      // the bigger callout replaces the last
    streakText = floatText(...up(p.x, p.y, 70), word, col, 24 + i * 3, { dur: 1.3, vy: -60 });
    streakText.vx = 0;
    audio.sfx('pop', { volume: 0.9, pitch: 1.15 + i * 0.12 });
    if (!mild && i >= 1) screenSplat(bloodOf(e), 1 + i);
    break;
  }
}

/** Wick bleeds wax and sheds embers. */
export function gorePlayerHurt(p, dmg, o = {}) {
  const L = level();
  if (L === 'off') return;
  const b = BLOOD.wax;
  const ang = o.x !== undefined ? Math.atan2(p.y - o.y, p.x - o.x) : rand(TAU);
  spray(p.x, p.y, 22, ang, L === 'mild' ? 3 : 8, 240, b, 1.7, 0.8);
  splat(p.x + Math.cos(ang) * 8, p.y + Math.sin(ang) * 8, 4 + Math.min(6, dmg / 4), b, ang, 0.8);
  for (let i = 0; i < 6; i++) {
    const a = ang + rand(-0.9, 0.9), s = rand(60, 160);
    particle(P_GLOW, ...up(p.x, p.y, 24), Math.cos(a) * s, Math.sin(a) * s * 0.5 - 60, rand(0.4, 0.8), rand(1.5, 3), '#ffb04a', { drag: 1.5, g: -40 });
  }
  if (p.hp <= 0) {
    splat(p.x, p.y, 16, b, null, 2);
    for (let i = 0; i < (L === 'mild' ? 2 : 6); i++) gib(p.x, p.y, 20, null, 200, 'wax', b, GIB_K * rand(1, 1.5), null, false);
    spray(p.x, p.y, 20, null, 20, 260, b, 2);
  }
}

// --------------------------------------------------------------------------------------- screen splats
function screenSplat(b, n) {
  for (let i = 0; i < n; i++) {
    // keep to the edges and corners, away from the middle of the action
    const side = randInt(0, 3);
    const x = side === 0 ? rand(0.02, 0.2) : side === 1 ? rand(0.8, 0.98) : rand(0.05, 0.95);
    const y = side === 2 ? rand(0.02, 0.18) : side === 3 ? rand(0.75, 0.92) : rand(0.08, 0.8);
    const drips = [];
    for (let k = randInt(1, 3); k > 0; k--) drips.push({ dx: rand(-0.6, 0.6), w: rand(0.12, 0.22), v: rand(0.08, 0.22) });
    screens.push({ x, y, r: rand(0.035, 0.07), b, t: 0, max: rand(1.6, 2.4), drips, seed: (Math.random() * 1e6) | 0 });
  }
  if (screens.length > 14) screens.splice(0, screens.length - 14);
}

export function drawScreenGore(c) {
  if (!screens.length) return;
  const W = c.canvas.width, H = c.canvas.height, S = Math.min(W, H);
  for (const s of screens) {
    const k = s.t / s.max;
    const a = (k < 0.08 ? k / 0.08 : 1) * (k > 0.6 ? 1 - (k - 0.6) / 0.4 : 1) * 0.82;
    const x = s.x * W, y = s.y * H, r = s.r * S * (k < 0.08 ? 0.6 + 5 * k : 1);
    c.globalAlpha = a;
    c.fillStyle = s.b.d;
    blob(c, x, y + r * 0.08, r * 1.06, 9, 0.28, s.seed); c.fill();
    for (const d of s.drips) { const len = r * (0.4 + s.t * d.v * 9); c.fillRect(x + d.dx * r - d.w * r * 0.5, y, d.w * r, len); circ(c, x + d.dx * r, y + len, d.w * r * 0.62); c.fill(); }
    c.fillStyle = s.b.c;
    blob(c, x, y, r, 9, 0.28, s.seed); c.fill();
    for (const d of s.drips) { const len = r * (0.4 + s.t * d.v * 9) - 1; c.fillRect(x + d.dx * r - d.w * r * 0.32, y, d.w * r * 0.64, len); circ(c, x + d.dx * r, y + len, d.w * r * 0.45); c.fill(); }
    c.fillStyle = s.b.h; c.globalAlpha = a * 0.7;
    c.beginPath(); c.ellipse(x - r * 0.35, y - r * 0.35, r * 0.22, r * 0.12, -0.6, 0, TAU); c.fill();
  }
  c.globalAlpha = 1;
}

// --------------------------------------------------------------------------------------- simulation
const exterior = (room, cc, r) => (cc < 0 || r < 0 || cc >= room.W || r >= room.H ? true : room.exterior ? room.exterior[cc + r * room.W] === 1 : true);
/** Whether a piece moving from (x0, y0) to (x1, y1) hits something: interior walls always, and the room's
 *  edge on the far (north and east) sides where the walls stand. Over the near edges it may fly off. */
function blocked(room, x0, y0, x1, y1) {
  const c1 = Math.floor(x1 / T), r1 = Math.floor(y1 / T), v = tileCR(room, c1, r1);
  if (v === WALL) return true;
  if (v !== VOID) return false;
  if (!exterior(room, c1, r1)) return false;
  return r1 < Math.floor(y0 / T) || c1 > Math.floor(x0 / T);
}
const onGround = (room, x, y) => { const v = tileCR(room, Math.floor(x / T), Math.floor(y / T)); return v !== VOID && v !== WALL; };

export function updateGore(dt) {
  const room = G.room;
  if (!room) return;
  const L = level();
  dropMax = L === 'mild' ? 120 : 260;
  splatSfxT -= dt;
  // droplets: fly, then paint where they land
  let w = 0;
  for (let i = 0; i < drops.length; i++) {
    const d = drops[i];
    d.vz -= GRAV * dt;
    d.x += d.vx * dt; d.y += d.vy * dt; d.z += d.vz * dt;
    if (d.z > 0) { drops[w++] = d; continue; }
    if (onGround(room, d.x, d.y) && !inHazard(room, d.x, d.y)) stamps.push({ k: 1, x: d.x, y: d.y, r: d.s, b: d.b, ang: Math.atan2(d.vy, d.vx), power: Math.hypot(d.vx, d.vy) });
  }
  drops.length = w;
  // gibs: bounce, bleed, settle, then join the floor
  w = 0;
  for (let i = 0; i < gibs.length; i++) {
    const g = gibs[i];
    if (g.sink > 0) { g.sink -= dt; g.z -= 14 * dt; if (g.sink > 0) gibs[w++] = g; continue; }
    if (g.fall > 0) { g.fall -= dt; g.vz -= GRAV * dt; g.z += g.vz * dt; g.x += g.vx * dt; g.y += g.vy * dt; if (g.fall > 0) gibs[w++] = g; continue; }
    g.vz -= GRAV * dt;
    const nx = g.x + g.vx * dt, ny = g.y + g.vy * dt;
    if (blocked(room, g.x, g.y, nx, ny)) {
      const bx = blocked(room, g.x, g.y, nx, g.y), by = blocked(room, g.x, g.y, g.x, ny);
      if (bx || !by) g.vx *= -0.5;
      if (by || !bx) g.vy *= -0.5;
      g.vr *= -0.7;
    } else { g.x = nx; g.y = ny; }
    g.z += g.vz * dt; g.rot += g.vr * dt;
    if (g.bleed > 0 && g.z > 3) {
      g.bleed -= dt; g.trail -= dt;
      if (g.trail <= 0) { g.trail = rand(0.03, 0.08); drop(g.x + rand(-2, 2), g.y + rand(-2, 2), g.z, g.vx * 0.25 + rand(-30, 30), g.vy * 0.25 + rand(-30, 30), rand(0, 80), rand(0.6, 1.3) * g.s, g.b); }
    }
    if (g.z <= 0) {
      const cc = Math.floor(g.x / T), r = Math.floor(g.y / T);
      if (tileCR(room, cc, r) === VOID) { g.fall = 0.7; gibs[w++] = g; continue; }
      if (inHazard(room, g.x, g.y)) {
        g.sink = 0.6; g.z = 0;
        particle(P_SMOKE, g.x, g.y, 0, -30, 0.7, 8, '#2a2024', { a: 0.6 });
        gibs[w++] = g; continue;
      }
      g.z = 0;
      if (g.vz < -120) {
        if (g.wet) stamps.push({ k: 1, x: g.x, y: g.y, r: 2.2 * g.s, b: g.b, ang: Math.atan2(g.vy, g.vx), power: 120 });
        if (splatSfxT <= 0 && g.wet && L === 'full') { splatSfxT = 0.07; audio.sfx('splat', { volume: clamp(-g.vz / 900, 0.15, 0.5) }); }
        g.vz = -g.vz * 0.42; g.vx *= 0.62; g.vy *= 0.62; g.vr *= 0.55;
      } else {
        g.vz = 0;
        const k = Math.max(0, 1 - 7 * dt);
        g.vx *= k; g.vy *= k; g.vr *= k;
        if (g.vx * g.vx + g.vy * g.vy < 80) g.rest += dt;
      }
    }
    gibs[w++] = g;
  }
  gibs.length = w;
  // settled bits stay loose (a dash can kick them) until there are too many; then the oldest join the floor
  let loose = 0;
  for (let i = gibs.length - 1; i >= 0; i--) if (gibs[i].rest > 0.45) loose++;
  if (loose > LOOSE_MAX) {
    w = 0;
    for (let i = 0; i < gibs.length; i++) { const g = gibs[i]; if (loose > LOOSE_MAX && g.rest > 0.45) { bake(g); loose--; } else gibs[w++] = g; }
    gibs.length = w;
  }
  // fresh fluids light the floor around them
  w = 0;
  for (let i = 0; i < hots.length; i++) { const h = hots[i]; h.t -= dt; if (h.t > 0) hots[w++] = h; }
  hots.length = w;
  for (let i = 0; i < screens.length; i++) screens[i].t += dt;
  w = 0; for (let i = 0; i < ghosts.length; i++) { const g = ghosts[i]; g.t += dt; if (g.t < g.max) ghosts[w++] = g; }
  ghosts.length = w;
  w = 0; for (let i = 0; i < screens.length; i++) if (screens[i].t < screens[i].max) screens[w++] = screens[i];
  screens.length = w;
  if (L === 'off') return;
  // the wounded drip
  for (const e of G.enemies) {
    if (e.dead || e.spawnT > 0 || e.untargetable || e.hp > e.maxHp * 0.5) continue;
    e.goreT = (e.goreT || 0) - dt;
    if (e.goreT > 0) continue;
    e.goreT = rand(0.18, 0.4) + (e.hp / e.maxHp) * 0.8;
    drop(e.x + rand(-e.r, e.r) * 0.5, e.y + rand(-e.r, e.r) * 0.3, e.r * (e.flying ? 1.6 : 0.9), rand(-20, 20), rand(-20, 20), 0, e.boss ? 2.4 : 1.5, bloodOf(e));
  }
  const p = G.player;
  if (p && p.state === 'dash' && !p.dead) dashThrough(p, room, L);
  // footprints: step in something fresh and Wick tracks it about for a while
  if (p && !p.dead && !p.flying) {
    for (let i = wets.length - 1; i >= 0; i--) {
      const s = wets[i];
      if (G.time - s.t > 30) continue;
      const dx = p.x - s.x, dy = p.y - s.y;
      if (dx * dx + dy * dy < s.r * s.r * 0.8) { feet.t = 3.2; feet.b = s.b; break; }
    }
    const mx = p.x - feet.x, my = p.y - feet.y, md = Math.hypot(mx, my);
    feet.x = p.x; feet.y = p.y;
    if (feet.t > 0) {
      feet.t -= dt;
      if (md > 40) feet.acc = 0;                       // a dash or a teleport: no prints across the gap
      else if ((feet.acc += md) >= 17) {
        feet.acc -= 17;
        const a = Math.atan2(my, mx);
        feet.side = -feet.side;
        if (!inHazard(room, p.x, p.y)) stamps.push({ k: 2, x: p.x - Math.sin(a) * 4.2 * feet.side, y: p.y + Math.cos(a) * 4.2 * feet.side, b: feet.b, ang: a, power: Math.min(1, feet.t / 2) });
      }
    }
  }
}

/** A dash ploughs through the mess: loose bits get kicked ahead, fresh pools splash forward and leave a drag smear. */
function dashThrough(p, room, L) {
  const a = p.dashDir, ca = Math.cos(a), sa = Math.sin(a);
  for (const g of gibs) {
    if (g.fall || g.sink || g.z > 24 || (g.kickT || 0) > G.time) continue;
    const dx = g.x - p.x, dy = g.y - p.y, d2 = dx * dx + dy * dy;
    if (d2 > 58 * 58) continue;
    g.kickT = G.time + 0.3;
    // ploughed ahead if Wick ran right over it, merely bumped by the rush of air if it lay nearby;
    // either way mostly along the dash, splayed to whichever side of the path the bit lay on
    const hit = d2 < 34 * 34, side = Math.sign(dx * -sa + dy * ca) || (Math.random() < 0.5 ? -1 : 1);
    const ka = a + side * rand(0.15, hit ? 0.7 : 1.1), sp = hit ? rand(260, 440) : rand(70, 140);
    g.vx = Math.cos(ka) * sp; g.vy = Math.sin(ka) * sp; g.vz = hit ? rand(180, 330) : rand(60, 130); g.vr = rand(-18, 18);
    g.rest = 0; if (g.wet) { g.bleed = 0.35; g.trail = 0; }
    if (splatSfxT <= 0 && L === 'full') { splatSfxT = 0.06; audio.sfx('splat', { volume: 0.45 }); }
  }
  for (const s of wets) {
    if (s.amt <= 0 || G.time - s.t > 30 || s.dashT > G.time) continue;
    const dx = p.x - s.x, dy = p.y - s.y;
    if (dx * dx + dy * dy > (s.r + 6) * (s.r + 6)) continue;
    s.dashT = G.time + 0.4; s.amt--;
    const k = s.amt / 3 + 0.34;      // each pass through the same pool throws up less
    const n = Math.round((5 + s.r / 3) * k * (L === 'mild' ? 0.45 : 1));
    for (let i = 0; i < n; i++) {
      const da = a + rand(-0.45, 0.45), sp = rand(180, 380);
      drop(p.x + rand(-4, 4), p.y + rand(-4, 4), rand(2, 7), Math.cos(da) * sp, Math.sin(da) * sp, rand(60, 200), rand(1.1, 2) * Math.min(1.4, 0.6 + s.r / 30), s.b);
    }
    // the drag starts inside the pool and runs out across clean floor
    const sx = s.x + ca * s.r * 0.35 + (p.x - s.x) * 0.3, sy = s.y + sa * s.r * 0.35 + (p.y - s.y) * 0.3;
    stamps.push({ k: 4, x: sx, y: sy, ang: a, len: (s.r * 0.9 + 34) * k, w: Math.min(15, 6 + s.r * 0.3), b: s.b, seed: (Math.random() * 1e6) | 0 });
    if (L === 'full') audio.sfx('squelch', { volume: 0.5, pitch: 1.2 });
  }
}

function bake(g) { stamps.push({ k: 3, x: g.x, y: g.y, img: g.img, s: g.s, rot: g.rot }); }

// --------------------------------------------------------------------------------------- painting
function groundClip(room) {
  if (room.goreClip !== undefined) return room.goreClip;
  if (typeof Path2D !== 'function') return (room.goreClip = null);
  const p = new Path2D(), W = room.W, H = room.H;
  for (let r = 0; r < H; r++) {
    // merge each row's runs of open floor into one rect
    let run = -1;
    for (let cc = 0; cc <= W; cc++) {
      const v = cc < W ? room.tiles[r * W + cc] : VOID;
      const ok = v !== VOID && v !== WALL;
      if (ok && run < 0) run = cc;
      if (!ok && run >= 0) { p.rect(run * T - 0.5, r * T - 0.5, (cc - run) * T + 1, T + 1); run = -1; }
    }
  }
  if (room.notch) for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) {
    if (room.notch[cc + r * W] !== 1) continue;
    p.moveTo(cc * T - 0.5, r * T - 0.5); p.lineTo((cc + 1) * T + 0.5, r * T - 0.5); p.lineTo((cc + 1) * T + 0.5, (r + 1) * T + 0.5); p.closePath();
  }
  return (room.goreClip = p);
}

function paintSplat(c, s) {
  const { x, y, r, b } = s;
  let seed = s.seed || 1;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const dir = s.ang !== null && s.ang !== undefined;
  const ca = dir ? Math.cos(s.ang) : 0, sa = dir ? Math.sin(s.ang) : 0;
  // satellites and streaks thrown along the blow (or all round)
  const sat = [];
  const n = 5 + ((rnd() * 5) | 0) + Math.round(s.power * 2);
  for (let i = 0; i < n; i++) {
    const a = dir ? s.ang + (rnd() - 0.5) * 1.6 : rnd() * TAU, dd = r * (1.15 + rnd() * 1.3 * (0.6 + s.power * 0.3));
    sat.push([x + Math.cos(a) * dd, y + Math.sin(a) * dd, r * (0.1 + rnd() * 0.2), a]);
  }
  for (const pass of [0, 1]) {
    c.fillStyle = pass ? b.c : b.d;
    const g = pass ? 0.8 : 1;
    blob(c, x, y, r * g, 10, 0.22, s.seed || 3); c.fill();
    for (const [sx, sy, sr, a] of sat) {
      c.beginPath(); c.ellipse(sx, sy, sr * g * 1.7, sr * g, a, 0, TAU); c.fill();
      // a thin tail back toward the pool
      if (!pass && sr > r * 0.18) { c.beginPath(); c.moveTo(sx, sy); c.lineTo(sx - Math.cos(a) * sr * 3, sy - Math.sin(a) * sr * 3); c.lineWidth = sr * 0.8; c.strokeStyle = b.d; c.stroke(); }
    }
    if (dir) { c.beginPath(); c.ellipse(x + ca * r * 0.9, y + sa * r * 0.9, r * 0.9 * g, r * 0.42 * g, s.ang, 0, TAU); c.fill(); }
  }
  // glossy highlight, as if lit from the north-west like everything else
  c.globalAlpha = 0.55;
  c.fillStyle = b.h;
  c.beginPath(); c.ellipse(x - r * 0.28, y - r * 0.32, r * 0.24, r * 0.12, -0.8, 0, TAU); c.fill();
  c.globalAlpha = 1;
}
function paintDrop(c, s) {
  const st = clamp(s.power / 260, 0, 1.6), r = s.r;
  c.fillStyle = s.b.d;
  c.beginPath(); c.ellipse(s.x, s.y, r * (1 + st), r * 0.85, s.ang, 0, TAU); c.fill();
  c.fillStyle = s.b.c;
  c.beginPath(); c.ellipse(s.x - Math.cos(s.ang) * r * 0.15, s.y - Math.sin(s.ang) * r * 0.15, r * 0.7 * (1 + st * 0.8), r * 0.55, s.ang, 0, TAU); c.fill();
  if (st > 0.8) { c.fillStyle = s.b.d; c.beginPath(); c.arc(s.x + Math.cos(s.ang) * r * (2.4 + st), s.y + Math.sin(s.ang) * r * (2.4 + st), r * 0.35, 0, TAU); c.fill(); }
}
function paintSmear(c, s) {
  // a drag mark: a tapering streak along the dash with a few thin claw-lines either side
  let seed = s.seed || 1;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const ca = Math.cos(s.ang), sa = Math.sin(s.ang), nx = -sa, ny = ca, L = s.len, W = s.w;
  for (const pass of [0, 1]) {
    const wk = pass ? 0.55 : 1;
    c.fillStyle = pass ? s.b.c : s.b.d;
    c.globalAlpha = pass ? 0.85 : 0.9;
    // stays broad for most of its length and ends in a rounded tip, so the drag reads on clean floor
    const P = (u, v) => [s.x + ca * u + nx * v * W * wk, s.y + sa * u + ny * v * W * wk];
    c.beginPath();
    c.moveTo(...P(0, 1));
    c.bezierCurveTo(...P(L * 0.35, 1), ...P(L * 0.75, 0.65), ...P(L * 0.94, 0.32));
    c.quadraticCurveTo(...P(L * 1.04, 0), ...P(L * 0.94, -0.32));
    c.bezierCurveTo(...P(L * 0.75, -0.65), ...P(L * 0.35, -1), ...P(0, -1));
    c.closePath(); c.fill();
  }
  c.globalAlpha = 0.8; c.strokeStyle = s.b.d; c.lineCap = 'round';
  for (let i = 0; i < 4; i++) {
    const off = (rnd() - 0.5) * W * 2.6, l = L * (0.5 + rnd() * 0.6), lw = 0.6 + rnd() * 1.1;
    c.lineWidth = lw;
    c.beginPath(); c.moveTo(s.x + nx * off, s.y + ny * off); c.lineTo(s.x + nx * off * 0.7 + ca * l, s.y + ny * off * 0.7 + sa * l); c.stroke();
  }
  c.globalAlpha = 1;
}
function paintFoot(c, s) {
  // a little rounded sole and a heel, Wick-sized, fading as the feet dry
  const ca = Math.cos(s.ang), sa = Math.sin(s.ang);
  c.globalAlpha = 0.8 * s.power;
  c.fillStyle = s.b.d;
  c.beginPath(); c.ellipse(s.x + ca * 2.4, s.y + sa * 2.4, 5, 3.4, s.ang, 0, TAU); c.fill();
  c.beginPath(); c.ellipse(s.x - ca * 3.6, s.y - sa * 3.6, 2.8, 2.6, s.ang, 0, TAU); c.fill();
  c.fillStyle = s.b.c;
  c.beginPath(); c.ellipse(s.x + ca * 2.4, s.y + sa * 2.4, 3.8, 2.3, s.ang, 0, TAU); c.fill();
  c.beginPath(); c.ellipse(s.x - ca * 3.6, s.y - sa * 3.6, 1.8, 1.7, s.ang, 0, TAU); c.fill();
  c.globalAlpha = 1;
}

/** Paint everything that landed since the last frame into the room's floor art. Call before drawing the floor. */
export function flushGore() {
  const room = G.room;
  if (!stamps.length || !room || !room.floorCanvas) { stamps.length = 0; return; }
  const c = room.floorCanvas.getContext('2d'), RS = room.artScale || 1, ax = room.artX, ay = room.artY;
  const onFloor = () => c.setTransform(ISO_X * RS, -ISO_Y * RS, ISO_X * RS, ISO_Y * RS, -ax * RS, -ay * RS);
  c.save();
  onFloor();
  const clip = groundClip(room);
  if (clip) c.clip(clip);
  if (room.poolOut) c.clip(room.poolOut, 'evenodd');
  for (const s of stamps) {
    if (s.k === 3) {
      // a settled gib keeps exactly the look it had standing on the floor
      c.setTransform(RS, 0, 0, RS, (isoX(s.x, s.y) - ax) * RS, (isoY(s.x, s.y) - ay) * RS);
      c.fillStyle = 'rgba(0,0,0,0.28)'; c.beginPath(); c.ellipse(0, 1.5, 4.5 * s.s, 1.8 * s.s, 0, 0, TAU); c.fill();
      c.rotate(s.rot);
      const sz = BOX * s.s;
      c.drawImage(s.img, -sz / 2, -sz / 2, sz, sz);
      onFloor();
    } else if (s.k === 0) paintSplat(c, s);
    else if (s.k === 1) paintDrop(c, s);
    else if (s.k === 4) paintSmear(c, s);
    else paintFoot(c, s);
  }
  c.restore();
  stamps.length = 0;
}

/** Droplets in flight, drawn as short streaks (screen space; call under applyCamera). */
export function drawGoreDrops(c) {
  if (!drops.length) return;
  c.lineCap = 'round';
  c.globalAlpha = 1;
  let col = null;
  for (let i = 0; i < drops.length; i++) {
    const d = drops[i];
    const sx = isoX(d.x, d.y), sy = isoY(d.x, d.y) - d.z;
    const vx = (d.vx + d.vy) * ISO_X, vy = (d.vy - d.vx) * ISO_Y - d.vz;
    if (d.b.c !== col) { col = d.b.c; c.strokeStyle = col; }
    c.lineWidth = d.s * 1.3;
    c.beginPath(); c.moveTo(sx, sy); c.lineTo(sx - vx * 0.02, sy - vy * 0.02); c.stroke();
  }
}

/** Ghosts leaving the slain (screen space; call under applyCamera). */
export function drawGhosts(c) {
  for (const g of ghosts) {
    const k = g.t / g.max, a = (k < 0.15 ? k / 0.15 : 1) * (1 - Math.max(0, (k - 0.55) / 0.45)) * 0.85;
    const x = g.x + Math.sin(g.t * 5 + g.ph) * 5, y = g.y - g.t * 42, s = g.s * (0.7 + Math.min(1, k * 4) * 0.3);
    c.globalAlpha = a;
    c.beginPath();
    c.moveTo(x - 7 * s, y + 6 * s);
    c.bezierCurveTo(x - 8 * s, y - 13 * s, x + 8 * s, y - 13 * s, x + 7 * s, y + 6 * s);
    for (let i = 3; i >= 0; i--) c.quadraticCurveTo(x + (i * 3.5 - 3.5) * s, y + (i % 2 ? 9 : 3.5) * s + Math.sin(g.t * 9 + i) * s, x + (i * 3.5 - 7) * s, y + 6 * s);
    c.closePath();
    c.fillStyle = '#f4f0ff'; c.fill();
    c.strokeStyle = g.tint; c.lineWidth = 1.2; c.stroke();
    c.fillStyle = '#1a1020';
    c.beginPath(); c.ellipse(x - 2.6 * s, y - 3 * s, 1.2 * s, 1.7 * s, 0, 0, TAU); c.ellipse(x + 2.6 * s, y - 3 * s, 1.2 * s, 1.7 * s, 0, 0, TAU); c.fill();
    c.beginPath(); c.ellipse(x, y + 1.2 * s, 1.1 * s, 1.4 * s, 0, 0, TAU); c.fill();
    // and a halo, a little askew
    c.strokeStyle = '#ffe08a'; c.lineWidth = 1.4;
    c.beginPath(); c.ellipse(x + 1 * s, y - 13 * s, 5 * s, 1.6 * s, -0.15, 0, TAU); c.stroke();
  }
  c.globalAlpha = 1;
}

/** One gib, from the depth-sorted pass (call under applyBillboard for g.x, g.y). */
export function drawGib(c, g) {
  if (g.z > 2 && !g.fall) shadow(c, g.x, g.y, 3.5 * g.s, 1.5 * g.s, 0.3);
  else if (!g.fall && !g.sink) { c.fillStyle = 'rgba(0,0,0,0.28)'; c.beginPath(); c.ellipse(g.x, g.y + 1.5, 4.5 * g.s, 1.8 * g.s, 0, 0, TAU); c.fill(); }
  c.globalAlpha = g.fall ? clamp(g.fall / 0.7, 0, 1) : g.sink ? clamp(g.sink / 0.6, 0, 1) : 1;
  c.translate(g.x, g.y - g.z);
  c.rotate(g.rot);
  const sz = BOX * g.s;
  c.drawImage(g.img, -sz / 2, -sz / 2, sz, sz);
  c.globalAlpha = 1;
}

/** Fresh magma and ectoplasm glow for a few seconds. Call between beginLights and renderLighting. */
export function goreLights() {
  for (const h of hots) light(h.x, h.y, h.r * 3.2 + 30, h.col, 0.55 * (h.t / h.max));
}
