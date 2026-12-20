// Character sprite sheets rendered from the Blender models (see tools/blender). Each sheet is a grid:
// one row per animation frame, five columns for facings S, SE, E, NE, N; the other three are mirrored.
// Everything here is optional: until a sheet has loaded (or if it fails), callers fall back to the
// procedural drawings.
import { SPRITES } from './spritedata.js';

const TAU = Math.PI * 2;
// direction index as seen on screen: 0 = right, 1 = down-right, 2 = towards the camera ... 7 = up-right
const COL = [2, 1, 0, 1, 2, 3, 4, 3];
const FLIP = [0, 0, 0, 1, 1, 1, 0, 0];

const sheets = {};
let scratch = null, sctx = null;

function load(id) {
  const meta = SPRITES[id];
  const s = sheets[id] = { meta, img: new Image(), ready: false, failed: false };
  return new Promise((res) => {
    s.img.onload = () => {
      const done = () => { s.ready = true; res(true); };
      if (s.img.decode) s.img.decode().then(done, done); else done();
    };
    s.img.onerror = () => { s.failed = true; res(false); };
    s.img.src = meta.file;
  });
}

/** Start loading sheets (all of them by default). Resolves when every one has loaded or failed. */
export function loadSprites(ids = Object.keys(SPRITES)) {
  return Promise.all(ids.filter((id) => SPRITES[id] && !sheets[id]).map(load));
}

/** Let sheets go (their memory is freed once nothing draws them); loadSprites brings them back. */
export function releaseSprites(ids) {
  for (const id of ids) {
    const s = sheets[id];
    if (!s) continue;
    s.img.onload = s.img.onerror = null;
    s.img.removeAttribute('src');
    delete sheets[id];
  }
}

export const spriteReady = (id) => !!(sheets[id] && sheets[id].ready);
export const spriteMeta = (id) => SPRITES[id];
export const hasFrame = (id, f) => !!(SPRITES[id] && SPRITES[id].frames[f] !== undefined);

// The camera is turned 45 degrees, so a character walking east in the world is seen heading up-right.
const VIEW_YAW = Math.PI / 4;
/**
 * Nearest of the eight facings for a world angle, sticky around the previous one so it does not flicker
 * at a boundary.
 */
export function dirIndex(angle, prev) {
  const a = (((angle - VIEW_YAW) % TAU) + TAU) % TAU;
  if (prev !== undefined) {
    let d = Math.abs(a - prev * (Math.PI / 4));
    if (d > Math.PI) d = TAU - d;
    if (d < Math.PI / 8 + 0.14) return prev;
  }
  return Math.round(a / (Math.PI / 4)) % 8;
}

/** Walk-cycle or state frame for an enemy-like entity. */
export function entityFrame(id, e, rate = 1.6) {
  const m = SPRITES[id];
  const f = m.states[e.state];
  if ((!f || f === 'idle') && e.moving && m.walk.length) return m.walk[Math.floor(e.anim * rate * m.walk.length) % m.walk.length];
  return f && m.frames[f] !== undefined ? f : 'idle';
}

/**
 * Draw one frame with the character's feet at (x, y), in the current transform.
 * o: { scale, sx, sy (extra stretch), tint, tintA, add (additive brighten 0..1) }
 */
export function drawSprite(c, id, frame, dir, x, y, o) {
  const s = sheets[id];
  if (!s || !s.ready) return false;
  const m = s.meta, cell = m.cell;
  const row = m.frames[frame] !== undefined ? m.frames[frame] : 0;
  const u = COL[dir] * cell, v = row * cell;
  const k = (o && o.scale) || 1, kx = k * ((o && o.sx) || 1), ky = k * ((o && o.sy) || 1);
  const w = cell / m.scale;
  let src = s.img, su = u, sv = v;
  if (o && o.mul) {
    // multiply: colours the sheet and keeps its shading (for models rendered in neutral wax)
    if (!scratch) { scratch = document.createElement('canvas'); sctx = scratch.getContext('2d'); }
    if (scratch.width < cell || scratch.height < cell) { scratch.width = scratch.height = Math.max(cell, scratch.width); }
    sctx.globalAlpha = 1;
    sctx.globalCompositeOperation = 'copy'; sctx.drawImage(s.img, u, v, cell, cell, 0, 0, cell, cell);
    sctx.globalCompositeOperation = 'multiply'; sctx.fillStyle = o.mul; sctx.fillRect(0, 0, cell, cell);
    sctx.globalCompositeOperation = 'destination-in'; sctx.drawImage(s.img, u, v, cell, cell, 0, 0, cell, cell);
    src = scratch; su = 0; sv = 0;
  } else if (o && o.tint && o.tintA > 0) {
    if (!scratch) { scratch = document.createElement('canvas'); sctx = scratch.getContext('2d'); }
    if (scratch.width < cell || scratch.height < cell) { scratch.width = scratch.height = Math.max(cell, scratch.width); }
    sctx.globalCompositeOperation = 'copy'; sctx.globalAlpha = 1;
    sctx.drawImage(s.img, u, v, cell, cell, 0, 0, cell, cell);
    sctx.globalCompositeOperation = 'source-atop'; sctx.globalAlpha = o.tintA; sctx.fillStyle = o.tint;
    sctx.fillRect(0, 0, cell, cell);
    src = scratch; su = 0; sv = 0;
  }
  c.save();
  c.translate(x, y);
  c.scale(FLIP[dir] ? -kx : kx, ky);
  c.drawImage(src, su, sv, cell, cell, -m.ax / m.scale, -m.ay / m.scale, w, w);
  c.restore();
  return true;
}

/** Offset from the feet (game px, screen space) of a named anchor for a frame and direction, or null. */
export function spriteAnchor(id, name, frame, dir, out) {
  const m = SPRITES[id], a = m.anchors[name];
  const p = a && (a[frame] || a.idle);
  if (!p) return null;
  const q = p[COL[dir]];
  out = out || [0, 0];
  out[0] = FLIP[dir] ? -q[0] : q[0]; out[1] = q[1];
  return out;
}

/** Total decoded size of the loaded sheets, in megabytes (for the debug overlay and tests). */
export function spriteMemoryMB() {
  let px = 0;
  for (const id in sheets) if (sheets[id].ready) px += sheets[id].img.naturalWidth * sheets[id].img.naturalHeight;
  return Math.round(px * 4 / 1048576 * 10) / 10;
}
