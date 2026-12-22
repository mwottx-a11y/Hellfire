// Rendering core: canvas setup, glow sprites, particles, transient effects, lighting and floating text.
import { stage, updateStage } from './screen.js';
import { G } from './state.js';
import { TAU, clamp, lerp, rand, easeOut, easeOut3, rgba, hexRgb } from './util.js';

export let canvas = null;
export let ctx = null;
let lightCanvas = null, lctx = null;
const LIGHT_SCALE = 0.25;      // darkness buffer resolution relative to the main canvas
let maxDpr = 2;
let vignette = null;

export function initGfx(el) {
  canvas = el;
  ctx = canvas.getContext('2d', { alpha: false, desynchronized: true });
  lightCanvas = document.createElement('canvas');
  lctx = lightCanvas.getContext('2d');
  resize();
  window.addEventListener('resize', resize);
  window.addEventListener('orientationchange', () => setTimeout(resize, 150));
}

export function setMaxDpr(v) { maxDpr = v; resize(); }
export function getMaxDpr() { return maxDpr; }

export function resize() {
  updateStage();
  const w = Math.max(200, stage.w), h = Math.max(200, stage.h);
  const dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
  G.view.w = w; G.view.h = h; G.view.dpr = dpr;
  // Show roughly the same amount of world on the short axis regardless of device.
  G.view.zoom = clamp(Math.min(w, h) / 440, 0.72, 1.45);
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  canvas.style.width = w + 'px';
  canvas.style.height = h + 'px';
  lightCanvas.width = Math.max(2, Math.round(canvas.width * LIGHT_SCALE));
  lightCanvas.height = Math.max(2, Math.round(canvas.height * LIGHT_SCALE));
  vignette = null;
}

// ---------------------------------------------------------------------------------------------
// Isometric projection
//
// The simulation is a flat top-down world (x east, y south). It is *drawn* from a camera that sits
// in the south-west, turned 45 degrees and looking down 30 degrees: east runs up-right on screen,
// south runs down-right, and height goes straight up. "Screen space" below means that projected
// plane, before the camera's own scale and offset; G.cam lives there too.
// ---------------------------------------------------------------------------------------------
export const ISO_X = Math.SQRT1_2;       // screen x per world unit along either ground axis
export const ISO_Y = ISO_X * 0.5;        // screen y per world unit along either ground axis
export const ISO_Z = 0.866;              // screen y per unit of height
export const isoX = (x, y) => (x + y) * ISO_X;
export const isoY = (x, y) => (y - x) * ISO_Y;
/** Screen angle of a ground direction (for rotating things drawn upright: weapons, bolts, trails). */
export function isoAngle(a) { const c = Math.cos(a), s = Math.sin(a); return Math.atan2((s - c) * 0.5, c + s); }
/** Screen angle of a ground velocity. */
export const velAngle = (vx, vy) => Math.atan2((vy - vx) * 0.5, vx + vy);
/** Ground direction (world angle) that a screen-space vector points along. */
export const groundAngle = (dx, dy) => Math.atan2(dx + dy * 2, dx - dy * 2);
const UP_K = 1 / (2 * ISO_Y);
/**
 * The ground point that is drawn where something h pixels above (x, y) would be. Spread it into any call
 * that takes a world position: sparks(...up(e.x, e.y, 20), 6, col).
 */
export function up(x, y, h) { return [x + h * UP_K, y - h * UP_K]; }
/** How far above their ground position projectiles are drawn (they fly at chest height). */
export const PROJ_LIFT = 15;

/** World units -> device pixels scale. */
export const worldScale = () => G.view.zoom * G.cam.zoomMul * G.view.dpr;
let camS = 1, camTx = 0, camTy = 0;      // the frame's camera, cached by applyCamera

/** Screen-space drawing (projected coordinates). Call first each frame; it also caches the camera. */
export function applyCamera(c = ctx) {
  camS = worldScale();
  camTx = Math.round(canvas.width / 2 - (G.cam.x + G.cam.sx) * camS);
  camTy = Math.round(canvas.height / 2 - (G.cam.y + G.cam.sy) * camS);
  c.setTransform(camS, 0, 0, camS, camTx, camTy);
}
/** Ground-plane drawing: world coordinates in, lying flat on the floor (optionally raised by `lift` pixels). */
export function applyGround(c = ctx, lift = 0) {
  c.setTransform(camS * ISO_X, -camS * ISO_Y, camS * ISO_X, camS * ISO_Y, camTx, camTy - lift * camS);
}
/** Upright drawing for something standing at world (x, y): code that draws at (x, y) lands on its projected spot. */
export function applyBillboard(c, x, y, lift = 0) {
  c.setTransform(camS, 0, 0, camS, camTx + (isoX(x, y) - x) * camS, camTy + (isoY(x, y) - y - lift) * camS);
}
/** A wall plane facing south along the line y = yb: local x is world x, local y is 0 at the floor and negative going up. */
export function applyFaceS(c, yb) {
  c.setTransform(camS * ISO_X, -camS * ISO_Y, 0, camS * ISO_Z, camTx + yb * ISO_X * camS, camTy + yb * ISO_Y * camS);
}
export function resetTransform(c = ctx) { c.setTransform(1, 0, 0, 1, 0, 0); }
/** Put the camera straight onto a world position (room changes). */
export function snapCamera(x, y, lift = 0) { G.cam.x = isoX(x, y); G.cam.y = isoY(x, y) - lift; }

export function worldToScreen(x, y) {
  const s = worldScale();
  return [canvas.width / 2 + (isoX(x, y) - G.cam.x - G.cam.sx) * s, canvas.height / 2 + (isoY(x, y) - G.cam.y - G.cam.sy) * s];
}
/** Visible rect in screen space (with margin). */
export function viewBounds(margin = 0) {
  const s = worldScale();
  const hw = canvas.width / 2 / s + margin, hh = canvas.height / 2 / s + margin;
  return { x0: G.cam.x - hw, y0: G.cam.y - hh, x1: G.cam.x + hw, y1: G.cam.y + hh };
}

// ---------------------------------------------------------------------------------------------
// Glow sprites (pre-rendered radial gradients; far cheaper than shadowBlur on mobile GPUs)
// ---------------------------------------------------------------------------------------------
const glowCache = new Map();
export function glowSprite(color) {
  let s = glowCache.get(color);
  if (s) return s;
  s = document.createElement('canvas');
  s.width = s.height = 64;
  const g = s.getContext('2d');
  const [r, gg, b] = hexRgb(color);
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, `rgba(${r},${gg},${b},1)`);
  grad.addColorStop(0.25, `rgba(${r},${gg},${b},0.55)`);
  grad.addColorStop(0.6, `rgba(${r},${gg},${b},0.14)`);
  grad.addColorStop(1, `rgba(${r},${gg},${b},0)`);
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  glowCache.set(color, s);
  return s;
}
/** Soft glow blob. Caller chooses the composite mode (usually 'lighter'). */
export function drawGlow(c, x, y, r, color, alpha = 1) {
  if (alpha <= 0.003 || r <= 0) return;
  c.globalAlpha = alpha > 1 ? 1 : alpha;
  c.drawImage(glowSprite(color), x - r, y - r, r * 2, r * 2);
  c.globalAlpha = 1;
}
let lightMask = null;
function getLightMask() {
  if (lightMask) return lightMask;
  lightMask = document.createElement('canvas');
  lightMask.width = lightMask.height = 128;
  const g = lightMask.getContext('2d');
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.35, 'rgba(255,255,255,0.78)');
  grad.addColorStop(0.7, 'rgba(255,255,255,0.28)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  return lightMask;
}

// ---------------------------------------------------------------------------------------------
// Camera shake / flash / time effects
// ---------------------------------------------------------------------------------------------
// ---------------------------------------------------------------------------------------------
// Squash and stretch: a stiff, underdamped spring per character, so a hit wobbles them like jelly.
// o.sq > 0 squashes (wider, shorter), o.sq < 0 stretches (taller, thinner).
// ---------------------------------------------------------------------------------------------
// A kick shows at once (so it reads through hit-stop) and then springs.
export function kick(o, v) { o.sq = Math.max(-0.4, Math.min(0.4, (o.sq || 0) + v * 0.035)); o.sqv = (o.sqv || 0) + v * 0.5; }
export function springSq(o, dt, target = 0) {
  if (dt <= 0) return;
  const sq = o.sq || 0, v = o.sqv || 0;
  o.sqv = v + ((target - sq) * 260 - v * 13) * Math.min(dt, 0.05);
  o.sq = Math.max(-0.4, Math.min(0.4, sq + o.sqv * Math.min(dt, 0.05)));
}
/** Horizontal and vertical scale for a squash value (roughly volume-preserving). */
export const sqX = (sq) => 1 + sq * 0.85;
export const sqY = (sq) => 1 - sq * 0.8;
export function shake(amount) { G.cam.shake = Math.min(26, Math.max(G.cam.shake, amount)); }
export function flash(color = '#ffffff', amount = 0.5) { G.flash = Math.max(G.flash, amount); G.flashColor = color; }
export function hitstop(sec) { G.hitstop = Math.max(G.hitstop, sec); }
export function slowmo(sec, scale = 0.25) { G.slowmo = Math.max(G.slowmo, sec); G.slowScale = scale; }

// ---------------------------------------------------------------------------------------------
// Particles
// ---------------------------------------------------------------------------------------------
const MAX_PARTICLES = 700;
const parts = [];
const pool = [];
// kinds: 0 glow (additive blob), 1 spark (additive streak), 2 smoke (alpha blob), 3 shard (solid debris with fake height)
export const P_GLOW = 0, P_SPARK = 1, P_SMOKE = 2, P_SHARD = 3;

export function particle(kind, x, y, vx, vy, life, size, color, o) {
  if (parts.length >= MAX_PARTICLES) { if (kind !== P_SPARK && Math.random() < 0.7) return null; pool.push(parts.shift()); }
  const p = pool.pop() || {};
  // positions are world coordinates and are projected here; velocities are already screen space (so "up" is up)
  if (o && o.iso) { p.x = x; p.y = y; } else { p.x = isoX(x, y); p.y = isoY(x, y); }
  p.k = kind; p.vx = vx; p.vy = vy; p.life = life; p.max = life;
  p.size = size; p.end = o && o.end !== undefined ? o.end : (kind === P_SMOKE ? size * 2.2 : 0);
  p.color = color; p.drag = o && o.drag !== undefined ? o.drag : 2.5; p.g = (o && o.g) || 0;
  p.z = (o && o.z) || 0; p.vz = (o && o.vz) || 0; p.rot = rand(TAU); p.vr = rand(-8, 8);
  p.a = (o && o.a) || 1;
  parts.push(p);
  return p;
}
export function clearParticles() { while (parts.length) pool.push(parts.pop()); effects.length = 0; texts.length = 0; tempLights.length = 0; }

/** Radial burst of sparks. */
export function sparks(x, y, n, color, speed = 260, o) {
  const dir = o && o.dir !== undefined ? isoAngle(o.dir) : null, spread = (o && o.spread) || TAU;
  for (let i = 0; i < n; i++) {
    const a = dir === null ? rand(TAU) : dir + rand(-spread / 2, spread / 2);
    const sp = speed * rand(0.35, 1);
    particle(P_SPARK, x, y, Math.cos(a) * sp, Math.sin(a) * sp, rand(0.18, 0.42), rand(1.5, 3), color, { drag: 4 });
  }
}
export function embers(x, y, n, color, o) {
  const sp = (o && o.speed) || 60, up = (o && o.up) || 40, size = (o && o.size) || 5;
  for (let i = 0; i < n; i++) {
    const a = rand(TAU), s = rand(sp);
    particle(P_GLOW, x + rand(-4, 4), y + rand(-4, 4), Math.cos(a) * s, Math.sin(a) * s - up, rand(0.4, 0.95), rand(size * 0.5, size), color, { drag: 1.5, g: -60 });
  }
}
export function smoke(x, y, n, color = '#1b1218', o) {
  const sp = (o && o.speed) || 40, size = (o && o.size) || 10;
  for (let i = 0; i < n; i++) {
    const a = rand(TAU), s = rand(sp);
    particle(P_SMOKE, x + rand(-5, 5), y + rand(-5, 5), Math.cos(a) * s, Math.sin(a) * s - 18, rand(0.5, 1.1), rand(size * 0.6, size), color, { drag: 2, a: (o && o.a) || 0.5 });
  }
}
export function debris(x, y, n, color, speed = 200) {
  for (let i = 0; i < n; i++) {
    const a = rand(TAU), s = rand(speed * 0.3, speed);
    particle(P_SHARD, x, y, Math.cos(a) * s, Math.sin(a) * s * 0.7, rand(0.5, 0.9), rand(2.5, 5), color, { drag: 2.2, z: rand(4, 14), vz: rand(120, 260) });
  }
}

export function updateParticles(dt) {
  let w = 0;
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i];
    p.life -= dt;
    if (p.life <= 0) { pool.push(p); continue; }
    const d = Math.max(0, 1 - p.drag * dt);
    p.vx *= d; p.vy *= d;
    p.vy += p.g * dt;
    p.x += p.vx * dt; p.y += p.vy * dt;
    if (p.k === P_SHARD) {
      p.vz -= 700 * dt; p.z += p.vz * dt; p.rot += p.vr * dt;
      if (p.z < 0) { p.z = 0; p.vz *= -0.45; p.vx *= 0.6; p.vy *= 0.6; p.vr *= 0.5; }
    }
    parts[w++] = p;
  }
  parts.length = w;
}

export function drawParticles(c) {
  // alpha-blended first
  c.globalCompositeOperation = 'source-over';
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i];
    const t = p.life / p.max;
    if (p.k === P_SMOKE) {
      const s = lerp(p.end, p.size, t);
      c.globalAlpha = p.a * t * 0.9;
      c.drawImage(glowSprite(p.color), p.x - s, p.y - s, s * 2, s * 2);
    } else if (p.k === P_SHARD) {
      c.globalAlpha = Math.min(1, t * 3);
      c.fillStyle = p.color;
      const s = p.size;
      const cs = Math.cos(p.rot) * s, sn = Math.sin(p.rot) * s;
      const py = p.y - p.z;
      c.beginPath();
      c.moveTo(p.x + cs, py + sn); c.lineTo(p.x - sn * 0.7, py + cs * 0.7); c.lineTo(p.x - cs, py - sn);
      c.closePath(); c.fill();
    }
  }
  c.globalAlpha = 1;
  c.globalCompositeOperation = 'lighter';
  c.lineCap = 'round';
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i];
    const t = p.life / p.max;
    if (p.k === P_GLOW) {
      const s = lerp(p.end, p.size, t) * 2.2;
      c.globalAlpha = Math.min(1, t * 1.6) * p.a;
      c.drawImage(glowSprite(p.color), p.x - s, p.y - s, s * 2, s * 2);
    } else if (p.k === P_SPARK) {
      c.globalAlpha = Math.min(1, t * 2);
      c.strokeStyle = p.color;
      c.lineWidth = p.size * (0.4 + t * 0.6);
      c.beginPath();
      c.moveTo(p.x, p.y);
      c.lineTo(p.x - p.vx * 0.045, p.y - p.vy * 0.045);
      c.stroke();
    }
  }
  c.globalAlpha = 1;
  c.globalCompositeOperation = 'source-over';
}

// ---------------------------------------------------------------------------------------------
// Transient effects: slashes, rings, bolts, beams, ghosts
// ---------------------------------------------------------------------------------------------
const effects = [];
export const fx = {
  /** Crescent weapon trail. dir = +1 / -1 sweep direction. */
  slash(x, y, angle, radius, arc, color, dur = 0.2, dir = 1, thick = 0.42) {
    effects.push({ k: 'slash', x, y, angle, radius, arc, color, dur, t: 0, dir, thick });
  },
  /** Straight piercing thrust streak. */
  thrust(x, y, angle, len, color, dur = 0.2, width = 16) {
    effects.push({ k: 'thrust', x, y, angle, len, color, dur, t: 0, width });
  },
  /** Expanding ring: flat on the floor (ground) or facing the camera. */
  ring(x, y, r0, r1, color, dur = 0.35, width = 6, ground = false) {
    effects.push({ k: 'ring', x, y, r0, r1, color, dur, t: 0, width, ground });
  },
  /** Filled flash disc that fades fast (explosion core). */
  blast(x, y, r, color, dur = 0.28) {
    effects.push({ k: 'blast', x: isoX(x, y), y: isoY(x, y), r, color, dur, t: 0 });
  },
  bolt(x1, y1, x2, y2, color = '#bfefff', dur = 0.18, width = 3, jag = 14) {
    boltScreen(isoX(x1, y1), isoY(x1, y1), isoX(x2, y2), isoY(x2, y2), color, dur, width, jag);
  },
  /** Lightning from the sky onto a point. */
  strike(x, y, color = '#bfefff') {
    const sx = isoX(x, y), sy = isoY(x, y);
    boltScreen(sx + rand(-40, 40), sy - 420, sx, sy, color, 0.22, 4, 20);
    fx.ring(x, y, 6, 60, color, 0.25, 4, true);
    fx.blast(x, y, 46, color, 0.2);
    sparks(x, y, 8, color, 300);
  },
  /** Bright line between two ground points; h1 raises the first one into the air (meteors, sky beams). */
  beam(x1, y1, x2, y2, color, dur = 0.2, width = 10, h1 = 0) {
    effects.push({ k: 'beam', x1: isoX(x1, y1) + h1 * 0.14, y1: isoY(x1, y1) - h1, x2: isoX(x2, y2), y2: isoY(x2, y2), color, dur, t: 0, width });
  },
  /** Afterimage: fn(ctx) draws the silhouette of something that stood at world (x, y). */
  ghost(fn, dur = 0.25, x = 0, y = 0) {
    effects.push({ k: 'ghost', fn, dur, t: 0, x, y });
  },
};
function boltScreen(x1, y1, x2, y2, color, dur, width, jag) {
  {
    const pts = [];
    const d = Math.hypot(x2 - x1, y2 - y1);
    const n = Math.max(2, Math.round(d / 22));
    const nx = -(y2 - y1) / (d || 1), ny = (x2 - x1) / (d || 1);
    for (let i = 0; i <= n; i++) {
      const t = i / n;
      const off = i === 0 || i === n ? 0 : rand(-jag, jag);
      pts.push(lerp(x1, x2, t) + nx * off, lerp(y1, y2, t) + ny * off);
    }
    effects.push({ k: 'bolt', pts, color, dur, t: 0, width });
  }
}

export function updateEffects(dt) {
  let w = 0;
  for (let i = 0; i < effects.length; i++) {
    const e = effects[i];
    e.t += dt;
    if (e.t < e.dur) effects[w++] = e;
  }
  effects.length = w;
}

function drawSlash(c, e) {
  const p = e.t / e.dur;
  const sweep = easeOut3(Math.min(1, p * 1.9));
  const alpha = p < 0.35 ? 1 : 1 - (p - 0.35) / 0.65;
  const R = e.radius;
  const a0 = -e.arc / 2 * e.dir;
  const a1 = a0 + e.arc * sweep * e.dir;
  const tail = a1 - e.arc * 0.95 * e.dir * Math.min(1, 0.35 + sweep);
  const N = 14;
  c.save();
  c.translate(e.x, e.y);
  c.rotate(e.angle);
  // outer coloured crescent
  for (let pass = 0; pass < 2; pass++) {
    const thick = e.thick * R * (pass === 0 ? 1 : 0.42);
    c.beginPath();
    for (let i = 0; i <= N; i++) {
      const t = i / N;
      const a = lerp(tail, a1, t);
      c.lineTo(Math.cos(a) * R, Math.sin(a) * R);
    }
    for (let i = N; i >= 0; i--) {
      const t = i / N;
      const a = lerp(tail, a1, t);
      const rr = R - thick * Math.pow(t, 1.6);
      c.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
    }
    c.closePath();
    c.globalAlpha = alpha * (pass === 0 ? 0.6 : 0.95);
    c.fillStyle = pass === 0 ? e.color : '#ffffff';
    c.fill();
  }
  c.restore();
  c.globalAlpha = 1;
}

export function drawEffects(c, ground) {
  c.lineCap = 'round'; c.lineJoin = 'round';
  for (let i = 0; i < effects.length; i++) {
    const e = effects[i];
    if (!!e.ground !== ground) continue;
    const p = e.t / e.dur;
    // slashes, thrusts and ground rings lie on the floor plane; everything else is already in screen space
    if (e.k === 'slash' || e.k === 'thrust' || (e.k === 'ring' && e.ground)) applyGround(c); else applyCamera(c);
    switch (e.k) {
      case 'slash': c.globalCompositeOperation = 'lighter'; drawSlash(c, e); break;
      case 'thrust': {
        c.globalCompositeOperation = 'lighter';
        const len = e.len * easeOut3(Math.min(1, p * 2.2));
        const a = 1 - p;
        c.save(); c.translate(e.x, e.y); c.rotate(e.angle);
        c.globalAlpha = a * 0.6; c.fillStyle = e.color;
        c.beginPath(); c.moveTo(len * 0.1, -e.width); c.lineTo(len, 0); c.lineTo(len * 0.1, e.width); c.lineTo(0, 0); c.closePath(); c.fill();
        c.globalAlpha = a; c.fillStyle = '#fff';
        c.beginPath(); c.moveTo(len * 0.25, -e.width * 0.35); c.lineTo(len, 0); c.lineTo(len * 0.25, e.width * 0.35); c.closePath(); c.fill();
        c.restore();
        break;
      }
      case 'ring': {
        c.globalCompositeOperation = 'lighter';
        const r = lerp(e.r0, e.r1, easeOut3(p));
        c.globalAlpha = (1 - p) * 0.9;
        c.strokeStyle = e.color; c.lineWidth = e.width * (1 - p * 0.7);
        c.beginPath();
        if (e.ground) c.arc(e.x, e.y, r, 0, TAU); else c.arc(isoX(e.x, e.y), isoY(e.x, e.y), r, 0, TAU);
        c.stroke();
        break;
      }
      case 'blast': {
        c.globalCompositeOperation = 'lighter';
        const r = e.r * (0.5 + 0.7 * easeOut3(p));
        drawGlow(c, e.x, e.y, r * 1.7, e.color, (1 - p) * 0.85);
        drawGlow(c, e.x, e.y, r * 0.7, '#ffffff', (1 - p) * (1 - p) * 0.6);
        break;
      }
      case 'bolt': {
        c.globalCompositeOperation = 'lighter';
        const a = 1 - p * p;
        for (let pass = 0; pass < 2; pass++) {
          c.globalAlpha = a * (pass ? 1 : 0.45);
          c.strokeStyle = pass ? '#ffffff' : e.color;
          c.lineWidth = pass ? e.width * 0.45 : e.width * 2.2;
          c.beginPath();
          c.moveTo(e.pts[0], e.pts[1]);
          for (let j = 2; j < e.pts.length; j += 2) c.lineTo(e.pts[j], e.pts[j + 1]);
          c.stroke();
        }
        break;
      }
      case 'beam': {
        c.globalCompositeOperation = 'lighter';
        const a = 1 - p;
        c.globalAlpha = a * 0.5; c.strokeStyle = e.color; c.lineWidth = e.width * (1.6 - p);
        c.beginPath(); c.moveTo(e.x1, e.y1); c.lineTo(e.x2, e.y2); c.stroke();
        c.globalAlpha = a; c.strokeStyle = '#fff'; c.lineWidth = e.width * 0.35 * (1 - p * 0.5);
        c.beginPath(); c.moveTo(e.x1, e.y1); c.lineTo(e.x2, e.y2); c.stroke();
        break;
      }
      case 'ghost': {
        c.globalCompositeOperation = 'lighter';
        c.globalAlpha = (1 - p) * 0.5;
        applyBillboard(c, e.x, e.y);
        e.fn(c);
        break;
      }
    }
  }
  c.globalAlpha = 1;
  c.globalCompositeOperation = 'source-over';
  applyCamera(c);
}

// ---------------------------------------------------------------------------------------------
// Floating combat text
// ---------------------------------------------------------------------------------------------
const texts = [];
export function floatText(x, y, text, color = '#fff', size = 16, o) {
  if (texts.length > 40) texts.shift();
  const t = { x: isoX(x, y) + rand(-8, 8), y: isoY(x, y), vy: (o && o.vy) || -70, vx: rand(-25, 25), text: String(text), color, size, t: 0, dur: (o && o.dur) || 0.75, bold: !o || o.bold !== false };
  // callouts (words, not damage numbers) stack upward instead of printing over one another
  t.word = size >= 13 && /[A-Za-z]{3}/.test(t.text);
  if (t.word) for (let n = 0; n < 4; n++) {
    let u = null;
    for (const v of texts) if (v.word && v.t < v.dur * 0.8 && Math.abs(v.x - t.x) < (v.text.length * v.size + t.text.length * size) * 0.36 && Math.abs(v.y - t.y) < (v.size + size) * 0.56) { u = v; break; }
    if (!u) break;
    t.y = u.y - (u.size + size) * 0.6; t.vx = u.vx = 0; t.vy = Math.min(t.vy, u.vy);
  }
  texts.push(t);
  return t;
}
export function updateTexts(dt) {
  let w = 0;
  for (let i = 0; i < texts.length; i++) {
    const t = texts[i];
    t.t += dt;
    t.y += t.vy * dt; t.x += t.vx * dt;
    t.vy += 110 * dt; t.vx *= 1 - 3 * dt;
    if (t.t < t.dur) texts[w++] = t;
  }
  texts.length = w;
}
export function drawTexts(c) {
  c.textAlign = 'center'; c.textBaseline = 'middle';
  c.lineJoin = 'round';
  for (let i = 0; i < texts.length; i++) {
    const t = texts[i];
    const p = t.t / t.dur;
    const pop = p < 0.12 ? 0.6 + (p / 0.12) * 0.7 : 1.3 - Math.min(1, (p - 0.12) / 0.15) * 0.3;
    const size = t.size * pop;
    c.globalAlpha = p > 0.7 ? 1 - (p - 0.7) / 0.3 : 1;
    c.font = `${t.bold ? 900 : 700} ${size}px Cinzel, Georgia, serif`;
    c.lineWidth = Math.max(2.5, size * 0.22);
    c.strokeStyle = 'rgba(10,4,8,0.9)';
    c.strokeText(t.text, t.x, t.y);
    c.fillStyle = t.color;
    c.fillText(t.text, t.x, t.y);
  }
  c.globalAlpha = 1;
}

// ---------------------------------------------------------------------------------------------
// Lighting
// ---------------------------------------------------------------------------------------------
const lights = [];
let lightCount = 0;
// A light pools on the floor, so it is wider than it is tall on screen.
const LIGHT_RX = 1.08, LIGHT_RY = 0.74;
/** Queue a light for this frame (world coordinates). */
export function light(x, y, r, color = null, intensity = 1) {
  let l = lights[lightCount];
  if (!l) l = lights[lightCount] = {};
  l.x = isoX(x, y); l.y = isoY(x, y); l.r = r; l.color = color; l.i = intensity;
  lightCount++;
}
const tempLights = [];
/** A light that flashes and fades (explosions, lightning, impacts). */
export function flashLight(x, y, r, color, dur = 0.3, intensity = 1) {
  if (tempLights.length > 24) tempLights.shift();
  tempLights.push({ x, y, r, color, dur, t: 0, i: intensity });
}
export function beginLights() {
  lightCount = 0;
  for (const l of tempLights) { const k = 1 - l.t / l.dur; light(l.x, l.y, l.r * (0.7 + 0.3 * k), l.color, l.i * k); }
}
export function updateTempLights(dt) {
  let w = 0;
  for (let i = 0; i < tempLights.length; i++) { const l = tempLights[i]; l.t += dt; if (l.t < l.dur) tempLights[w++] = l; }
  tempLights.length = w;
}

/** Composite darkness (with light holes punched in) and coloured light bloom over the scene. */
export function renderLighting(ambient, ambientAlpha) {
  const s = worldScale();
  const W = canvas.width, H = canvas.height;
  const ls = LIGHT_SCALE;
  const mask = getLightMask();
  lctx.setTransform(1, 0, 0, 1, 0, 0);
  lctx.globalCompositeOperation = 'source-over';
  lctx.globalAlpha = 1;
  lctx.clearRect(0, 0, lightCanvas.width, lightCanvas.height);
  lctx.globalAlpha = ambientAlpha;
  lctx.fillStyle = ambient;
  lctx.fillRect(0, 0, lightCanvas.width, lightCanvas.height);
  lctx.globalCompositeOperation = 'destination-out';
  const ox = W / 2 - (G.cam.x + G.cam.sx) * s, oy = H / 2 - (G.cam.y + G.cam.sy) * s;
  for (let i = 0; i < lightCount; i++) {
    const l = lights[i];
    const sx = (l.x * s + ox) * ls, sy = (l.y * s + oy) * ls, r = l.r * s * ls * LIGHT_RX, ry = l.r * s * ls * LIGHT_RY;
    if (sx + r < 0 || sy + ry < 0 || sx - r > lightCanvas.width || sy - ry > lightCanvas.height) continue;
    lctx.globalAlpha = Math.min(1, l.i);
    lctx.drawImage(mask, sx - r, sy - ry, r * 2, ry * 2);
  }
  resetTransform(ctx);
  ctx.globalCompositeOperation = 'source-over';
  ctx.globalAlpha = 1;
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(lightCanvas, 0, 0, W, H);
  // coloured bloom
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < lightCount; i++) {
    const l = lights[i];
    if (!l.color) continue;
    const sx = l.x * s + ox, sy = l.y * s + oy, r = l.r * s * 0.9 * LIGHT_RX, ry = l.r * s * 0.9 * LIGHT_RY;
    if (sx + r < 0 || sy + ry < 0 || sx - r > W || sy - ry > H) continue;
    ctx.globalAlpha = Math.min(1, l.i * 0.16);
    ctx.drawImage(glowSprite(l.color), sx - r, sy - ry, r * 2, ry * 2);
  }
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = 'source-over';
}

/** Vignette + full-screen flash + low-health pulse. Screen space. */
export function renderPost(lowHp, tint) {
  const W = canvas.width, H = canvas.height;
  resetTransform(ctx);
  if (!vignette) {
    vignette = document.createElement('canvas');
    vignette.width = 256; vignette.height = 256;
    const g = vignette.getContext('2d');
    const grad = g.createRadialGradient(128, 128, 60, 128, 128, 182);
    grad.addColorStop(0, 'rgba(0,0,0,0)');
    grad.addColorStop(0.6, 'rgba(0,0,0,0.22)');
    grad.addColorStop(1, 'rgba(0,0,0,0.78)');
    g.fillStyle = grad; g.fillRect(0, 0, 256, 256);
  }
  ctx.globalAlpha = 1;
  ctx.drawImage(vignette, 0, 0, W, H);
  if (lowHp > 0) {
    const pulse = 0.5 + 0.5 * Math.sin(G.real * 5.5);
    const grad = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.35, W / 2, H / 2, Math.max(W, H) * 0.72);
    grad.addColorStop(0, 'rgba(255,0,30,0)');
    grad.addColorStop(1, `rgba(255,10,40,${(0.22 + pulse * 0.2) * lowHp})`);
    ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);
  }
  if (tint) { ctx.fillStyle = tint; ctx.fillRect(0, 0, W, H); }
  if (G.flash > 0.01) {
    ctx.globalAlpha = Math.min(0.85, G.flash);
    ctx.fillStyle = G.flashColor;
    ctx.fillRect(0, 0, W, H);
    ctx.globalAlpha = 1;
  }
}

// ---------------------------------------------------------------------------------------------
// Misc drawing helpers
// ---------------------------------------------------------------------------------------------
export function shadow(c, x, y, rx, ry = rx * 0.42, alpha = 0.38) {
  c.globalAlpha = alpha;
  c.fillStyle = '#000';
  c.beginPath(); c.ellipse(x, y, rx, ry, 0, 0, TAU); c.fill();
  c.globalAlpha = 1;
}
export function roundRect(c, x, y, w, h, r) {
  c.beginPath();
  c.moveTo(x + r, y); c.lineTo(x + w - r, y); c.quadraticCurveTo(x + w, y, x + w, y + r);
  c.lineTo(x + w, y + h - r); c.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  c.lineTo(x + r, y + h); c.quadraticCurveTo(x, y + h, x, y + h - r);
  c.lineTo(x, y + r); c.quadraticCurveTo(x, y, x + r, y);
  c.closePath();
}
/** Wobbly flame teardrop pointing up from (x,y) (base centre). */
export function flameShape(c, x, y, w, h, t, seed = 0) {
  const sway = Math.sin(t * 9 + seed) * w * 0.22 + Math.sin(t * 15.3 + seed * 2) * w * 0.1;
  c.beginPath();
  c.moveTo(x - w * 0.5, y);
  c.bezierCurveTo(x - w * 0.75, y - h * 0.45, x - w * 0.15 + sway * 0.4, y - h * 0.6, x + sway, y - h);
  c.bezierCurveTo(x + w * 0.2 + sway * 0.4, y - h * 0.55, x + w * 0.75, y - h * 0.4, x + w * 0.5, y);
  c.quadraticCurveTo(x, y + h * 0.18, x - w * 0.5, y);
  c.closePath();
}
/** Layered flame with additive glow, used for braziers, plumes, burning enemies. */
export function drawFlame(c, x, y, w, h, t, colors = ['#ff5a1a', '#ffb347', '#fff3c4'], seed = 0) {
  c.fillStyle = colors[0]; flameShape(c, x, y, w, h, t, seed); c.fill();
  c.fillStyle = colors[1]; flameShape(c, x, y - h * 0.02, w * 0.62, h * 0.7, t * 1.2, seed + 1.7); c.fill();
  c.fillStyle = colors[2]; flameShape(c, x, y - h * 0.02, w * 0.3, h * 0.4, t * 1.5, seed + 3.1); c.fill();
}
export { rgba };
