// Rooms: procedural layout, pre-rendered floor art, collision, pathing (flow field) and the abyss backdrop.
import { G, T } from './state.js';
import { TAU, clamp, lerp, mulberry, mix, shade, rgba, rand, pick } from './util.js';
import { drawGlow, drawFlame, light, canvas as mainCanvas, ISO_X, ISO_Y, ISO_Z, up, applyFaceS, applyBillboard } from './gfx.js';
import { drawIcon } from './icons.js';
import { drawSprite, spriteReady, spriteAnchor } from './sprites.js';
import { ENV } from './envdata.js';

export const VOID = 0, FLOOR = 1, WALL = 2, HAZARD = 3;
export const NORTH_WALL_H = 118;  // height of the far walls
export const PILLAR_H = 52;
const MARGIN = 4;                 // void tiles around the playable area
const CLIFF_H = 96;
const WALL_T = 18;                // thickness of the far walls
const WALL_STEPS = [14, 40, 78];  // wall heights allowed when there is floor one, two or three tiles behind

/**
 * The Last Hearth is four rooms. The Hearth holds the pyre and the Gate; doors in its north wall lead to the
 * Sanctum and the Forge, and the Sanctum's own north door to the Archive. Every room but the Hearth has a
 * causeway at its south edge that leads back the way you came. Spots are in tiles from the room's centre
 * (x east, y south); doors are fractions along the north wall.
 */
export const HUB_ROOMS = {
  hearth: {
    name: 'The Hearth', shape: 'hearth', seed: 4242, back: null,
    doors: [{ to: 'sanctum', at: 0 }, { to: 'gate', at: 0.5 }, { to: 'forge', at: 1 }],
    spots: { pyre: [0, 0], keeper: [1.55, 0.7] },
    braziers: [[-5.6, -2.4], [5.6, -2.6], [-4.6, 3.5], [4.4, 3.8]],
  },
  sanctum: {
    name: 'The Sanctum', shape: 'sanctum', seed: 4343, back: 'hearth',
    doors: [{ to: 'archive', at: 0.5 }],
    spots: { reliquary: [-4.4, -1.2], shrine: [4.3, 1.4], oath: [2.6, -2.6] },
    braziers: [[-2.6, -3.6], [-6, 2], [6.2, -1.6], [-2, 3.6]],
  },
  forge: {
    name: 'The Forge', shape: 'smithy', seed: 4444, back: 'hearth',
    doors: [],
    spots: { forge: [-4.2, -2.4], ilsa: [-2.8, -0.6], yard: [3.9, 0.1] },
    braziers: [[-7, 1.2], [0.4, -3.9], [7.2, -2.6], [0.6, 3.8]],
  },
  archive: {
    name: 'The Archive', shape: 'archive', seed: 4545, back: 'sanctum',
    doors: [],
    spots: { chronicle: [-3.2, -1.2], ondine: [-1.7, 0.3], hall: [2.4, -0.6] },
    braziers: [[-5, 1.8], [0, -3.8], [5.2, 2.6]],
  },
};
/** The nine plinths of the Hall of Guardians, one row per Circle, in tiles from the hall's spot. */
export const HALL_PLINTHS = [[-1.6, -2.2], [0, -2.6], [1.6, -2.2], [-1.6, -0.4], [0, -0.8], [1.6, -0.4], [-1.6, 1.4], [0, 1], [1.6, 1.4]];
const hubSpots = (room) => (HUB_ROOMS[room.hub] || HUB_ROOMS.hearth).spots;
export const hubPos = (room, key) => { const s = hubSpots(room)[key]; return { x: room.cx + s[0] * T, y: room.cy + s[1] * T }; };

export const BIOMES = {
  hub: {
    id: 'hub', name: 'The Last Hearth', sub: 'Sanctum of the Exiled Flames',
    floor: '#4a3a36', floor2: '#3b2d2b', grout: '#1c1314', trim: '#8a6a4e', inlay: '#e8a04a',
    wallFace: '#3a2a2a', wallLow: '#5a4038', wallTop: '#7a5a48', wallDark: '#150d10',
    abyss0: '#0c0608', abyss1: '#2a120c', vein: '#ff7a2a', veinHot: '#ffd08a',
    hazard: '#ff6a1a', hazardHot: '#ffe08a', fire: ['#ff5a1a', '#ffb347', '#fff3c4'], fireLight: '#ff8a3a',
    ambient: '#0a0510', ambientA: 0.37, banner: '#8a2a22', banner2: '#e8c27a', mote: '#ffb060', fog: '#3a1a10',
  },
  vaults: {
    id: 'vaults', name: 'The Cinder Vaults', sub: 'Realm I',
    floor: '#46333a', floor2: '#372830', grout: '#170e12', trim: '#7d5a4c', inlay: '#ff7a2a',
    wallFace: '#2f1f27', wallLow: '#4d3438', wallTop: '#6d4a44', wallDark: '#120a0e',
    abyss0: '#100306', abyss1: '#3a0d05', vein: '#ff4a12', veinHot: '#ffc04a',
    hazard: '#ff5a10', hazardHot: '#ffe27a', fire: ['#ff5a1a', '#ffb347', '#fff3c4'], fireLight: '#ff7a2a',
    ambient: '#0b0410', ambientA: 0.41, banner: '#7a1f1a', banner2: '#ffb347', mote: '#ff9040', fog: '#3a1206',
  },
  choir: {
    id: 'choir', name: 'The Drowned Choir', sub: 'Realm II',
    floor: '#2f4a50', floor2: '#243a42', grout: '#0b171b', trim: '#6fa0a0', inlay: '#5cf0d8',
    wallFace: '#1c3038', wallLow: '#2f4c54', wallTop: '#4f7a7e', wallDark: '#061014',
    abyss0: '#020b10', abyss1: '#06303a', vein: '#1fb8a8', veinHot: '#a8fff0',
    hazard: '#19c9b0', hazardHot: '#d0fff6', fire: ['#19b8c9', '#7ff0e8', '#eaffff'], fireLight: '#5ce8e0',
    ambient: '#020a12', ambientA: 0.41, banner: '#1a3a6a', banner2: '#9ff0e8', mote: '#8ff0e8', fog: '#06303a',
  },
  court: {
    id: 'court', name: 'The Ashen Court', sub: 'Realm III',
    floor: '#2c2438', floor2: '#221b2d', grout: '#0c0812', trim: '#b08a48', inlay: '#f0c860',
    wallFace: '#1d1628', wallLow: '#32263f', wallTop: '#5a4668', wallDark: '#08050d',
    abyss0: '#05030c', abyss1: '#1d0f38', vein: '#8a3cf0', veinHot: '#f0c8ff',
    hazard: '#a040ff', hazardHot: '#f4d8ff', fire: ['#8a3cf0', '#d890ff', '#ffffff'], fireLight: '#b070ff',
    ambient: '#06030e', ambientA: 0.41, banner: '#3a1860', banner2: '#f0c860', mote: '#d0a8ff', fog: '#1d0f38',
  },
  // ---- Circle II: the Guttering
  warrens: {
    id: 'warrens', name: 'The Tallow Warrens', sub: 'Realm IV',
    floor: '#5e5040', floor2: '#4c4032', grout: '#1e160e', trim: '#c8a468', inlay: '#ffc860',
    wallFace: '#3e3226', wallLow: '#5e4c38', wallTop: '#8a7454', wallDark: '#140e08',
    abyss0: '#0e0804', abyss1: '#3a2408', vein: '#ff9a2a', veinHot: '#ffe0a0',
    hazard: '#ffc43a', hazardHot: '#fff4c0', fire: ['#ff9a2a', '#ffd060', '#fff6d0'], fireLight: '#ffb04a',
    ambient: '#0c0806', ambientA: 0.38, banner: '#7a4a1a', banner2: '#ffd060', mote: '#ffd080', fog: '#3a2408',
  },
  gloam: {
    id: 'gloam', name: 'The Gloam Garden', sub: 'Realm V',
    floor: '#2e4030', floor2: '#243426', grout: '#0c140e', trim: '#6a8a5a', inlay: '#b8ff5a',
    wallFace: '#1e2c22', wallLow: '#2e4232', wallTop: '#4e6a4a', wallDark: '#08100a',
    abyss0: '#030a05', abyss1: '#12301a', vein: '#6ad02a', veinHot: '#e0ffa0',
    hazard: '#7ae03a', hazardHot: '#e0ffa0', fire: ['#6ad02a', '#c0ff6a', '#f0ffe0'], fireLight: '#9aff5a',
    ambient: '#030a06', ambientA: 0.42, banner: '#3a1a5a', banner2: '#b8ff5a', mote: '#c8ff7a', fog: '#12301a',
  },
  rime: {
    id: 'rime', name: 'The Rime Clockworks', sub: 'Realm VI',
    floor: '#4a5a6c', floor2: '#3c4a5a', grout: '#141c26', trim: '#c8a060', inlay: '#bfeaff',
    wallFace: '#2c3a4a', wallLow: '#465a6e', wallTop: '#7a90a8', wallDark: '#0c121a',
    abyss0: '#040810', abyss1: '#10283a', vein: '#6ac8ff', veinHot: '#f4fdff',
    hazard: '#9adcff', hazardHot: '#f4fdff', fire: ['#6ac8ff', '#bfeaff', '#ffffff'], fireLight: '#9adcff',
    ambient: '#04080e', ambientA: 0.36, banner: '#1a3050', banner2: '#d8a850', mote: '#e8f8ff', fog: '#10283a',
  },
  // ---- Circle III: the Lightless Deep
  dunes: {
    id: 'dunes', name: 'The Ossuary Dunes', sub: 'Realm VII',
    floor: '#7a6448', floor2: '#6a5438', grout: '#2a1e10', trim: '#d8b070', inlay: '#ffd060',
    wallFace: '#4a3a28', wallLow: '#6a5438', wallTop: '#9a8060', wallDark: '#1a120a',
    abyss0: '#0a0604', abyss1: '#2a1c0c', vein: '#3a6aff', veinHot: '#c8d8ff',
    hazard: '#4a7aff', hazardHot: '#c8d8ff', fire: ['#3a6aff', '#8ab0ff', '#e8f0ff'], fireLight: '#6a90ff',
    ambient: '#0a0806', ambientA: 0.36, banner: '#2a4aa0', banner2: '#e0a030', mote: '#ffe0a0', fog: '#3a2a18',
  },
  maw: {
    id: 'maw', name: 'The Crimson Maw', sub: 'Realm VIII',
    floor: '#5a2a34', floor2: '#4a2028', grout: '#1a080c', trim: '#c87080', inlay: '#ff6a8a',
    wallFace: '#3a141c', wallLow: '#5a2430', wallTop: '#8a3a48', wallDark: '#12040a',
    abyss0: '#0c0204', abyss1: '#3a0a18', vein: '#ff3a5a', veinHot: '#ffc0d0',
    hazard: '#c8e040', hazardHot: '#f4ffb0', fire: ['#ff3a5a', '#ff8aa0', '#ffe0e8'], fireLight: '#ff6a8a',
    ambient: '#0c0206', ambientA: 0.4, banner: '#6a1a2a', banner2: '#f4ead0', mote: '#ffa0b8', fog: '#3a0a18',
  },
  lightless: {
    id: 'lightless', name: 'The Lightless Throne', sub: 'Realm IX',
    floor: '#2a2a34', floor2: '#22222a', grout: '#0a0a0e', trim: '#8a8aa0', inlay: '#f0f0ff',
    wallFace: '#18181f', wallLow: '#26262f', wallTop: '#44445a', wallDark: '#060608',
    abyss0: '#020204', abyss1: '#14142a', vein: '#d8d8ff', veinHot: '#ffffff',
    hazard: '#2a2a44', hazardHot: '#d8d8ff', fire: ['#e8e8ff', '#ffffff', '#ffffff'], fireLight: '#d8d8ff',
    ambient: '#020206', ambientA: 0.44, banner: '#1a1a2a', banner2: '#e0c070', mote: '#e8e8ff', fog: '#14142a',
  },
};
// What fills each realm's pools: lava-like crusts, rippling liquid, or curling void
const POOL_KIND = { choir: 'water', court: 'void', gloam: 'water', rime: 'water', maw: 'water', lightless: 'void' };

// ---------------------------------------------------------------------------------------------
// Environment textures rendered in Blender (tools/blender/env.py): a seamless floor per biome, a wall face
// and a cliff face. Optional: until they load, or if they fail, rooms use the procedural drawing below.
// ---------------------------------------------------------------------------------------------
const envImg = {};
export function loadEnv() {
  const jobs = [];
  for (const b in ENV) {
    envImg[b] = {};
    for (const k of ['floor', 'wall', 'cliff']) {
      const d = ENV[b][k];
      if (!d) continue;
      jobs.push(new Promise((res) => {
        const im = new Image();
        const ok = () => { envImg[b][k] = im; res(); };
        im.onload = () => (im.decode ? im.decode().then(ok, ok) : ok());
        im.onerror = () => res();
        im.src = d.file;
      }));
    }
  }
  return Promise.all(jobs);
}
const envTex = (b, k) => (envImg[b] && envImg[b][k]) || null;
const patterns = new WeakMap();
/** A repeating pattern of an environment texture for one context (patterns are made per context). */
function envPattern(c, b, k) {
  const im = envTex(b, k);
  if (!im) return null;
  let m = patterns.get(c);
  if (!m) patterns.set(c, (m = new Map()));
  let p = m.get(im);
  if (!p) m.set(im, (p = c.createPattern(im, 'repeat')));
  return p;
}

// ---------------------------------------------------------------------------------------------
// Layout generation
// ---------------------------------------------------------------------------------------------
const SHAPES = {
  hall:  { w: 15, h: 11 },
  tall:  { w: 11, h: 14 },
  octa:  { w: 15, h: 13, cut: 3 },
  cross: { w: 15, h: 15, notch: 4 },
  pit:   { w: 15, h: 13, cut: 2, pit: true },
  wide:  { w: 17, h: 10, cut: 2 },
  boss:  { w: 17, h: 15, cut: 4 },
  shop:  { w: 11, h: 9, cut: 1 },
  hub:   { w: 19, h: 15, cut: 3 },
  hearth: { w: 15, h: 13, cut: 3 },
  sanctum: { w: 15, h: 11, cut: 2 },
  smithy: { w: 17, h: 11, cut: 2 },
  archive: { w: 13, h: 11, cut: 2 },
  final: { w: 19, h: 16, cut: 5 },
};

/**
 * opts: { biome, kind: 'combat'|'elite'|'boss'|'shop'|'hub'|'final', seed, doors: n, shape?, doorAt?: [fractions], back?: bool, hub?: id }
 */
export function makeRoom(opts) {
  const rng = mulberry(opts.seed || 1);
  const biome = BIOMES[opts.biome];
  let shapeName = opts.shape;
  if (!shapeName) {
    if (opts.kind === 'boss') shapeName = 'boss';
    else if (opts.kind === 'final') shapeName = 'final';
    else if (opts.kind === 'shop') shapeName = 'shop';
    else if (opts.kind === 'hub') shapeName = 'hub';
    else shapeName = ['hall', 'tall', 'octa', 'cross', 'pit', 'wide'][(rng() * 6) | 0];
  }
  for (let attempt = 0; attempt < 6; attempt++) {
    const room = layout(shapeName, opts, biome, rng, attempt >= 4);
    if (validate(room)) { buildArt(room, rng); return room; }
  }
  const room = layout('hall', opts, biome, rng, true);
  buildArt(room, rng);
  return room;
}

function layout(shapeName, opts, biome, rng, plain) {
  const S = SHAPES[shapeName];
  const iw = S.w, ih = S.h;
  const W = iw + MARGIN * 2, H = ih + MARGIN * 2 + 1;
  const tiles = new Uint8Array(W * H);
  const x0 = MARGIN, y0 = MARGIN + 1;
  const set = (c, r, v) => { if (c >= 0 && r >= 0 && c < W && r < H) tiles[r * W + c] = v; };
  const get = (c, r) => (c >= 0 && r >= 0 && c < W && r < H ? tiles[r * W + c] : VOID);
  for (let r = 0; r < ih; r++) for (let c = 0; c < iw; c++) {
    let ok = true;
    if (S.cut) {
      const dx = Math.min(c, iw - 1 - c), dy = Math.min(r, ih - 1 - r);
      if (dx + dy < S.cut) ok = false;
    }
    if (S.notch) {
      const dx = Math.min(c, iw - 1 - c), dy = Math.min(r, ih - 1 - r);
      if (dx < S.notch && dy < S.notch) ok = false;
    }
    if (ok) set(x0 + c, y0 + r, FLOOR);
  }
  const cx = x0 + (iw - 1) / 2, cy = y0 + (ih - 1) / 2;
  const kind = opts.kind;
  const combat = kind === 'combat' || kind === 'elite';
  const mirror = (c, r, v) => { set(c, r, v); set(x0 * 2 + iw - 1 - c, r, v); };
  const mirror4 = (c, r, v) => { mirror(c, r, v); mirror(c, y0 * 2 + ih - 1 - r, v); };

  if (S.pit && !plain) {
    const v = rng() < 0.5 ? VOID : HAZARD;
    for (let r = -1; r <= 1; r++) for (let c = -1; c <= 1; c++) set(Math.round(cx) + c, Math.round(cy) + r, v);
  }
  if (combat && !plain) {
    // pillars
    const pat = (rng() * 5) | 0;
    const px = x0 + 2 + ((rng() * 2) | 0), py = y0 + 2 + ((rng() * 2) | 0);
    if (pat === 0) mirror4(px + 1, py + 1, WALL);
    else if (pat === 1) { mirror(px, Math.round(cy), WALL); }
    else if (pat === 2) { mirror4(px, py + 1, WALL); if (!S.pit && rng() < 0.5) set(Math.round(cx), Math.round(cy), WALL); }
    else if (pat === 3 && !S.pit) { mirror(Math.round(cx) - 2, Math.round(cy), WALL); }
    // hazard pools
    if (!S.pit || rng() < 0.4) {
      const pools = rng() < 0.75 ? 1 + ((rng() * 2) | 0) : 0;
      for (let i = 0; i < pools; i++) {
        let c = x0 + 1 + ((rng() * (iw / 2 - 1)) | 0), r = y0 + 2 + ((rng() * (ih - 5)) | 0);
        const n = 2 + ((rng() * 4) | 0);
        for (let k = 0; k < n; k++) {
          if (get(c, r) === FLOOR) mirror(c, r, HAZARD);
          if (rng() < 0.5) c += rng() < 0.5 ? 1 : -1; else r += rng() < 0.5 ? 1 : -1;
          c = clamp(c, x0 + 1, x0 + iw - 2); r = clamp(r, y0 + 2, y0 + ih - 3);
        }
      }
    }
  }
  if (kind === 'boss' || kind === 'final') {
    mirror4(x0 + 3, y0 + 3, WALL);
  }
  // keep the spawn lane and door lane clear
  const spawnC = Math.round(cx);
  let spawnR = y0 + ih - 1;
  for (let r = spawnR; r >= spawnR - 2; r--) for (let c = spawnC - 1; c <= spawnC + 1; c++) if (get(c, r) !== VOID) set(c, r, FLOOR);
  // top floor row -> door columns
  let topR = y0;
  const topCols = [];
  for (let c = 0; c < W; c++) if (get(c, topR) === FLOOR || get(c, topR) === HAZARD || get(c, topR) === WALL) topCols.push(c);
  for (const c of topCols) { set(c, topR, FLOOR); if (get(c, topR + 1) !== VOID) set(c, topR + 1, FLOOR); }
  const nDoors = opts.doorAt ? opts.doorAt.length : opts.doors === undefined ? 1 : opts.doors;
  const doors = [];
  const lo = topCols[0] + 1, hi = topCols[topCols.length - 1] - 1;
  for (let i = 0; i < nDoors; i++) {
    const f = opts.doorAt ? opts.doorAt[i] : nDoors === 1 ? 0.5 : i / (nDoors - 1);
    const pad = opts.doorAt ? 0 : nDoors === 2 ? 0.2 : nDoors === 3 ? 0.08 : 0;
    const c = Math.round(lerp(lo, hi, lerp(pad, 1 - pad, f)));
    doors.push({ c, x: (c + 0.5) * T, y: topR * T, open: false, reward: null, used: false, t: 0, idx: i });
  }
  // a causeway off the south edge, the way back to the previous room of the Hearth
  let back = null;
  if (opts.back) {
    for (let r = spawnR + 1; r <= spawnR + 3; r++) for (let c = spawnC - 1; c <= spawnC + 1; c++) set(c, r, FLOOR);
    back = { x: (spawnC + 0.5) * T, y: (spawnR + 3.5) * T };
  }
  return {
    W, H, tiles, biome, kind, seed: opts.seed, shape: shapeName, hub: opts.hub || null, back,
    x0: x0 * T, y0: y0 * T, x1: (x0 + iw) * T, y1: (y0 + ih) * T,
    cx: (cx + 0.5) * T, cy: (cy + 0.5) * T,
    spawn: { x: (spawnC + 0.5) * T, y: (spawnR + 0.5) * T - 4 },
    doors, props: [], lights: [], pillars: [], hazards: [],
    flow: new Int16Array(W * H), flowT: 0, exterior: null,
    floorCanvas: null, artScale: 1,
  };
}

function validate(room) {
  const { W, H, tiles } = room;
  const seen = new Uint8Array(W * H);
  const sc = Math.floor(room.spawn.x / T), sr = Math.floor(room.spawn.y / T);
  const q = [sc + sr * W]; seen[q[0]] = 1;
  let count = 0, total = 0;
  for (let i = 0; i < tiles.length; i++) if (tiles[i] === FLOOR || tiles[i] === HAZARD) total++;
  while (q.length) {
    const i = q.pop(); count++;
    const c = i % W, r = (i / W) | 0;
    for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nc = c + dc, nr = r + dr;
      if (nc < 0 || nr < 0 || nc >= W || nr >= H) continue;
      const ni = nc + nr * W;
      if (seen[ni] || (tiles[ni] !== FLOOR && tiles[ni] !== HAZARD)) continue;
      seen[ni] = 1; q.push(ni);
    }
  }
  if (count < total) return false;
  for (const d of room.doors) if (!seen[d.c + Math.floor(d.y / T) * W]) return false;
  return true;
}

// ---------------------------------------------------------------------------------------------
// Tile queries / collision
// ---------------------------------------------------------------------------------------------
export function tileAt(room, x, y) {
  const c = Math.floor(x / T), r = Math.floor(y / T);
  if (c < 0 || r < 0 || c >= room.W || r >= room.H) return VOID;
  return room.tiles[r * room.W + c];
}
export const tileCR = (room, c, r) => (c < 0 || r < 0 || c >= room.W || r >= room.H ? VOID : room.tiles[r * room.W + c]);
export const walkable = (code) => code === FLOOR || code === HAZARD;
/** In a hazard pool as drawn: the tile must be a hazard tile and the point inside the pool's soft outline. */
export const inHazard = (room, x, y) => tileAt(room, x, y) === HAZARD && poolField(room, x, y) >= POOL_TH * 0.85;

/**
 * Put a centre that has ended up inside solid ground (a teleport, a shove) back on the nearest walkable tile. Pushing it
 * out of the one tile it is in does not work there: the push picks a side by the half of the tile it is in, which can
 * shove it deeper into the void or bounce it between two void tiles for ever.
 */
function rescueCentre(room, e, rad) {
  const c0 = Math.floor(e.x / T), r0 = Math.floor(e.y / T), m = Math.min(rad, T / 2 - 1);
  let bx = 0, by = 0, bd = Infinity;
  for (let k = 1; k <= 8 && bd === Infinity; k++) {
    for (let r = r0 - k; r <= r0 + k; r++) for (let c = c0 - k; c <= c0 + k; c++) {
      if (!walkable(tileCR(room, c, r))) continue;
      const x = clamp(e.x, c * T + m, c * T + T - m), y = clamp(e.y, r * T + m, r * T + T - m);
      const d = (x - e.x) * (x - e.x) + (y - e.y) * (y - e.y);
      if (d < bd) { bd = d; bx = x; by = y; }
    }
  }
  if (bd === Infinity) { const f = nearestFloor(room, room.cx, room.cy); bx = f.x; by = f.y; }
  e.x = bx; e.y = by;
}

/** Push a circle out of solid tiles (void + walls) and solid props. Returns true if it touched something. */
export function resolveCircle(room, e, rad = e.r) {
  let hit = false;
  for (let iter = 0; iter < 2; iter++) {
    if (!walkable(tileAt(room, e.x, e.y))) { rescueCentre(room, e, rad); hit = true; }
    if (pushFromTiles(room, e, rad)) hit = true;
  }
  let shoved = false;
  for (const p of room.props) {
    if (!p.solid || p.dead) continue;
    const dx = e.x - p.x, dy = e.y - p.y, rr = rad + p.r;
    const d2 = dx * dx + dy * dy;
    if (d2 < rr * rr && d2 > 0.0001) {
      const d = Math.sqrt(d2);
      e.x = p.x + (dx / d) * rr; e.y = p.y + (dy / d) * rr; hit = shoved = true;
    }
  }
  // walls and the void have the last word: a prop may not shove a circle into them (it then squeezes past the
  // prop instead, the same way in as out, so it can never be sealed in behind one)
  if (shoved) pushOutOfTiles(room, e, rad);
  return hit;
}
function pushOutOfTiles(room, e, rad) {
  if (!walkable(tileAt(room, e.x, e.y))) rescueCentre(room, e, rad);
  pushFromTiles(room, e, rad);
}
/**
 * Push a circle whose centre is on walkable ground out of the solid tiles it overlaps. Flat faces go first and corners
 * second: the corner of a wall tile whose neighbour is also wall is not a corner at all, and treating it as one makes a
 * circle that leans on the wall catch at every seam between tiles.
 */
function pushFromTiles(room, e, rad) {
  let hit = false;
  for (let pass = 0; pass < 2; pass++) {
    const c0 = Math.floor((e.x - rad) / T), c1 = Math.floor((e.x + rad) / T);
    const r0 = Math.floor((e.y - rad) / T), r1 = Math.floor((e.y + rad) / T);
    for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
      if (walkable(tileCR(room, c, r))) continue;
      const nx = clamp(e.x, c * T, c * T + T), ny = clamp(e.y, r * T, r * T + T);
      const dx = e.x - nx, dy = e.y - ny, d2 = dx * dx + dy * dy;
      if (d2 >= rad * rad || d2 < 0.0001) continue;
      if (pass === 0 && dx !== 0 && dy !== 0) continue;
      hit = true;
      const d = Math.sqrt(d2);
      e.x = nx + (dx / d) * rad; e.y = ny + (dy / d) * rad;
    }
  }
  return hit;
}
/** Is every tile within rad of (x, y) walkable? */
export function clearAround(room, x, y, rad) {
  const c0 = Math.floor((x - rad) / T), c1 = Math.floor((x + rad) / T), r0 = Math.floor((y - rad) / T), r1 = Math.floor((y + rad) / T);
  for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
    if (walkable(tileCR(room, c, r))) continue;
    const nx = clamp(x, c * T, c * T + T), ny = clamp(y, r * T, r * T + T);
    if ((x - nx) * (x - nx) + (y - ny) * (y - ny) < rad * rad) return false;
  }
  return true;
}
/** Move with sliding collision. Returns true if blocked. */
export function moveEntity(room, e, dx, dy) {
  const steps = Math.max(1, Math.ceil(Math.hypot(dx, dy) / (e.r * 0.9)));
  let hit = false;
  for (let i = 0; i < steps; i++) {
    e.x += dx / steps; e.y += dy / steps;
    if (resolveCircle(room, e)) hit = true;
  }
  return hit;
}
/** Is the straight segment free of walls (and optionally void)? */
export function lineClear(room, x0, y0, x1, y1, voidBlocks = false) {
  const d = Math.hypot(x1 - x0, y1 - y0);
  const n = Math.ceil(d / (T * 0.4));
  for (let i = 1; i < n; i++) {
    const t = i / n;
    const code = tileAt(room, lerp(x0, x1, t), lerp(y0, y1, t));
    if (code === WALL || (voidBlocks && code === VOID)) return false;
  }
  return true;
}
export function blocksProjectile(room, x, y) { return tileAt(room, x, y) === WALL; }
export function outOfRoom(room, x, y, margin = 140) {
  return x < room.x0 - margin || y < room.y0 - margin - NORTH_WALL_H || x > room.x1 + margin || y > room.y1 + margin;
}
export function randomFloorPoint(room, pred, tries = 60) {
  for (let i = 0; i < tries; i++) {
    const c = (Math.random() * room.W) | 0, r = (Math.random() * room.H) | 0;
    if (room.tiles[r * room.W + c] !== FLOOR) continue;
    const x = (c + 0.5) * T + rand(-10, 10), y = (r + 0.5) * T + rand(-10, 10);
    if (!pred || pred(x, y)) return { x, y };
  }
  return { x: room.cx, y: room.cy };
}
/** Clamp a target point to a walkable position (used for teleports / leaps). */
export function nearestFloor(room, x, y) {
  if (tileAt(room, x, y) === FLOOR) return { x, y };
  let best = null, bd = 1e9;
  const c0 = Math.floor(x / T), r0 = Math.floor(y / T);
  for (let r = r0 - 4; r <= r0 + 4; r++) for (let c = c0 - 4; c <= c0 + 4; c++) {
    if (tileCR(room, c, r) !== FLOOR) continue;
    const tx = (c + 0.5) * T, ty = (r + 0.5) * T;
    const d = (tx - x) * (tx - x) + (ty - y) * (ty - y);
    if (d < bd) { bd = d; best = { x: tx, y: ty }; }
  }
  return best || { x: room.cx, y: room.cy };
}

// ---------------------------------------------------------------------------------------------
// Flow field (BFS from the player's tile) so ground enemies path around pits, pillars and pools
// ---------------------------------------------------------------------------------------------
const bfsQ = new Int32Array(4096);
export function updateFlow(room, px, py) {
  const { W, H, tiles, flow } = room;
  flow.fill(-1);
  const sc = Math.floor(px / T), sr = Math.floor(py / T);
  if (sc < 0 || sr < 0 || sc >= W || sr >= H) return;
  let head = 0, tail = 0;
  const start = sc + sr * W;
  flow[start] = 0; bfsQ[tail++] = start;
  while (head < tail) {
    const i = bfsQ[head++];
    const c = i % W, r = (i / W) | 0, d = flow[i] + 1;
    if (c > 0) { const n = i - 1; if (flow[n] < 0 && tiles[n] === FLOOR) { flow[n] = d; bfsQ[tail++] = n; } }
    if (c < W - 1) { const n = i + 1; if (flow[n] < 0 && tiles[n] === FLOOR) { flow[n] = d; bfsQ[tail++] = n; } }
    if (r > 0) { const n = i - W; if (flow[n] < 0 && tiles[n] === FLOOR) { flow[n] = d; bfsQ[tail++] = n; } }
    if (r < H - 1) { const n = i + W; if (flow[n] < 0 && tiles[n] === FLOOR) { flow[n] = d; bfsQ[tail++] = n; } }
  }
}
const flowOut = { x: 0, y: 0, ok: false };
/** Direction (unit vector) a ground walker at x,y should move to approach the player. */
export function flowDir(room, x, y) {
  const { W, H, flow } = room;
  const c = Math.floor(x / T), r = Math.floor(y / T);
  flowOut.ok = false;
  if (c < 0 || r < 0 || c >= W || r >= H) return flowOut;
  let best = flow[c + r * W];
  if (best < 0) best = 9999;
  let bx = 0, by = 0;
  for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) {
    if (!dc && !dr) continue;
    const nc = c + dc, nr = r + dr;
    if (nc < 0 || nr < 0 || nc >= W || nr >= H) continue;
    const d = flow[nc + nr * W];
    if (d < 0 || d >= best) continue;
    if (dc && dr && (flow[c + dc + r * W] < 0 || flow[c + nr * W] < 0)) continue; // no corner cutting
    best = d; bx = (nc + 0.5) * T - x; by = (nr + 0.5) * T - y;
  }
  if (bx || by) {
    const l = Math.hypot(bx, by);
    flowOut.x = bx / l; flowOut.y = by / l; flowOut.ok = true;
  }
  return flowOut;
}

// ---------------------------------------------------------------------------------------------
// Static art
// ---------------------------------------------------------------------------------------------
function computeExterior(room) {
  // flood fill void from the grid border: pits are void but not exterior
  const { W, H, tiles } = room;
  const ext = new Uint8Array(W * H);
  const q = [];
  for (let c = 0; c < W; c++) { q.push(c, c + (H - 1) * W); }
  for (let r = 0; r < H; r++) { q.push(r * W, W - 1 + r * W); }
  while (q.length) {
    const i = q.pop();
    if (ext[i] || tiles[i] !== VOID) continue;
    ext[i] = 1;
    const c = i % W, r = (i / W) | 0;
    if (c > 0) q.push(i - 1); if (c < W - 1) q.push(i + 1);
    if (r > 0) q.push(i - W); if (r < H - 1) q.push(i + W);
  }
  room.exterior = ext;
}

function buildArt(room, rng) {
  computeExterior(room);
  const { W, H, biome: B } = room;
  const RS = clamp(Math.ceil(G.view.zoom * G.view.dpr * 2) / 2, 1, 2);
  room.artScale = RS;
  const at = (cc, rr) => tileCR(room, cc, rr);
  const isGround = (v) => v === FLOOR || v === HAZARD || v === WALL;
  const ext = (cc, rr) => (cc < 0 || rr < 0 || cc >= W || rr >= H ? 1 : room.exterior[cc + rr * W]);

  // Ground tiles, far to near (the camera looks north-east), and the floor's bounds on screen.
  const ground = [];
  let bx0 = 1e9, by0 = 1e9, bx1 = -1e9, by1 = -1e9;
  for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) {
    if (!isGround(at(cc, r))) continue;
    ground.push([cc, r]);
    bx0 = Math.min(bx0, (cc + r) * T * ISO_X); bx1 = Math.max(bx1, (cc + r + 2) * T * ISO_X);
    by0 = Math.min(by0, (r - cc - 1) * T * ISO_Y); by1 = Math.max(by1, (r - cc + 1) * T * ISO_Y);
  }
  ground.sort((a, b) => (a[1] - a[0]) - (b[1] - b[0]));
  room.iso = { x0: bx0, y0: by0, x1: bx1, y1: by1 };

  // One canvas holds the whole room as the camera sees it. Everything below draws into it through one of four
  // transforms: flat on the floor, on a south-facing plane, on a west-facing plane, or straight in screen space.
  const artX = Math.floor(bx0 - 30), artY = Math.floor(by0 - NORTH_WALL_H * ISO_Z - 30);
  const cv = document.createElement('canvas');
  cv.width = Math.ceil((bx1 + 30 - artX) * RS); cv.height = Math.ceil((by1 + CLIFF_H * 1.3 * ISO_Z + 6 - artY) * RS);
  room.artX = artX; room.artY = artY; room.artW = cv.width / RS; room.artH = cv.height / RS;
  const c = cv.getContext('2d');
  const tf = (a, b, c2, d, e, f) => c.setTransform(a * RS, b * RS, c2 * RS, d * RS, (e - artX) * RS, (f - artY) * RS);
  const onFloor = (lift = 0) => tf(ISO_X, -ISO_Y, ISO_X, ISO_Y, 0, -lift);          // world x, y
  const onFaceS = (yb) => tf(ISO_X, -ISO_Y, 0, ISO_Z, yb * ISO_X, yb * ISO_Y);       // world x along, 0 at the floor, negative up
  const onFaceW = (xe) => tf(ISO_X, ISO_Y, 0, ISO_Z, xe * ISO_X, -xe * ISO_Y);       // world y along, 0 at the floor, negative up

  // --- cliff faces under the near (south and west) edges, and down the far sides of pits ---
  const cliffPat = envPattern(c, B.id, 'cliff'), cliffM = ENV[B.id] && ENV[B.id].cliff;
  const cliff = (u, pit, side) => {
    if (cliffPat) {
      // Blender rock face: jagged strata under a slab lip, fading into the abyss
      const h = Math.min(cliffM.gh - 2, pit ? T * 1.6 : CLIFF_H * (0.85 + rng() * 0.2));
      c.beginPath();
      c.moveTo(u - 0.5, 0); c.lineTo(u + T + 0.5, 0); c.lineTo(u + T + 0.5, h * 0.82);
      c.lineTo(u + T * 0.66, h * (0.88 + rng() * 0.12)); c.lineTo(u + T * 0.33, h * (0.86 + rng() * 0.14)); c.lineTo(u - 0.5, h * 0.84);
      c.closePath();
      c.save(); c.transform(cliffM.gw / cliffM.w, 0, 0, cliffM.gh / cliffM.h, 0, 0); c.fillStyle = cliffPat; c.fill(); c.restore();
      if (side) { c.fillStyle = 'rgba(4,2,8,0.3)'; c.fill(); }
      const ug = c.createLinearGradient(0, h * 0.25, 0, h * 0.85);
      ug.addColorStop(0, rgba(B.vein, 0)); ug.addColorStop(1, rgba(B.vein, 0.14));
      c.fillStyle = ug; c.fill();
      return;
    }
    const h = pit ? T * 1.6 : CLIFF_H * (0.8 + rng() * 0.5);
    const g = c.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, shade(B.wallFace, side ? -0.12 : 0.08));
    g.addColorStop(0.35, B.wallDark);
    g.addColorStop(1, rgba(B.wallDark, 0));
    c.fillStyle = g;
    c.beginPath();
    c.moveTo(u - 0.5, 0);
    c.lineTo(u + T + 0.5, 0);
    c.lineTo(u + T + 0.5, h * 0.7);
    c.lineTo(u + T * 0.7, h * (0.8 + rng() * 0.2));
    c.lineTo(u + T * 0.4, h * (0.75 + rng() * 0.25));
    c.lineTo(u - 0.5, h * 0.72);
    c.closePath(); c.fill();
    // strata
    c.strokeStyle = rgba('#000000', 0.25); c.lineWidth = 1.5;
    for (let k = 0; k < 2; k++) {
      const sx = u + rng() * T;
      c.beginPath(); c.moveTo(sx, 4); c.lineTo(sx + (rng() - 0.5) * 8, 18 + rng() * 26); c.stroke();
    }
    // warm under-glow from the abyss
    const ug = c.createLinearGradient(0, h * 0.2, 0, h * 0.8);
    ug.addColorStop(0, rgba(B.vein, 0)); ug.addColorStop(1, rgba(B.vein, 0.12));
    c.fillStyle = ug; c.fillRect(u, h * 0.2, T, h * 0.5);
  };
  // Cut corners leave a staircase along the near (south-west) rim. Half of each notch is filled with floor and
  // one cliff face hangs from the diagonal, so that edge runs straight. The notch tile itself stays void.
  const notch = new Uint8Array(W * H);
  for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++)
    if (at(cc, r) === VOID && ext(cc, r) && isGround(at(cc, r - 1)) && isGround(at(cc + 1, r)) && !isGround(at(cc - 1, r)) && !isGround(at(cc, r + 1))) notch[cc + r * W] = 1;
  const isNotch = (cc, r) => cc >= 0 && r >= 0 && cc < W && r < H && notch[cc + r * W] === 1;
  room.notch = notch;
  for (const [cc, r] of ground) {
    if (at(cc, r + 1) === VOID && !isNotch(cc, r + 1)) { onFaceS((r + 1) * T); cliff(cc * T, !ext(cc, r + 1), false); }
    if (at(cc - 1, r) === VOID && !isNotch(cc - 1, r)) { onFaceW(cc * T); cliff(r * T, !ext(cc - 1, r), true); }
  }
  for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) {
    if (!isNotch(cc, r)) continue;
    // the diagonal runs from the notch's north-west corner to its south-east corner: level on screen
    const ax = (cc + r) * T * ISO_X, ay = (r - cc) * T * ISO_Y;
    tf(ISO_X, 0, 0, ISO_Z, ax, ay); cliff(0, false, false); cliff(T, false, false);
  }
  const notchTris = (p) => {
    for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) {
      if (!isNotch(cc, r)) continue;
      p.moveTo(cc * T - 0.5, r * T - 0.5); p.lineTo((cc + 1) * T + 0.5, r * T - 0.5); p.lineTo((cc + 1) * T + 0.5, (r + 1) * T + 0.5); p.closePath();
    }
  };

  // --- floor flagstones ---
  onFloor();
  const floorPat = envPattern(c, B.id, 'floor'), floorM = ENV[B.id] && ENV[B.id].floor;
  if (floorPat) {
    // one seamless Blender-rendered flagstone texture, laid at a random offset so rooms differ
    c.beginPath();
    for (const [cc, r] of ground) c.rect(cc * T - 0.5, r * T - 0.5, T + 1, T + 1);
    notchTris(c);
    const k = floorM.game / floorM.px;
    c.save(); c.transform(k, 0, 0, k, -rng() * floorM.game, -rng() * floorM.game); c.fillStyle = floorPat; c.fill(); c.restore();
  }
  if (!floorPat) {
    c.beginPath(); notchTris(c);
    c.fillStyle = B.grout; c.fill();
    c.beginPath();
    for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) {
      if (!isNotch(cc, r)) continue;
      c.moveTo(cc * T + 2.5, r * T + 1.2); c.lineTo((cc + 1) * T - 1.2, r * T + 1.2); c.lineTo((cc + 1) * T - 1.2, (r + 1) * T - 2.5); c.closePath();
    }
    c.fillStyle = mix(B.floor, B.floor2, 0.5); c.fill();
  }
  for (let r = 0; r < H && !floorPat; r++) for (let cc = 0; cc < W; cc++) {
    const v = at(cc, r);
    if (!isGround(v)) continue;
    const x = cc * T, y = r * T;
    c.fillStyle = B.grout; c.fillRect(x - 0.5, y - 0.5, T + 1, T + 1);
    const split = rng();
    const stones = split < 0.55 ? [[0, 0, T, T]] : split < 0.75 ? [[0, 0, T / 2, T], [T / 2, 0, T / 2, T]] : split < 0.92 ? [[0, 0, T, T / 2], [0, T / 2, T, T / 2]] : [[0, 0, T / 2, T / 2], [T / 2, 0, T / 2, T / 2], [0, T / 2, T, T / 2]];
    for (const [sx, sy, sw, sh] of stones) {
      const j = rng();
      const col = mix(B.floor, B.floor2, j);
      const g = c.createLinearGradient(x + sx, y + sy, x + sx + sw, y + sy + sh);
      g.addColorStop(0, shade(col, 0.07)); g.addColorStop(1, shade(col, -0.1));
      c.fillStyle = g;
      rr(c, x + sx + 1.2, y + sy + 1.2, sw - 2.4, sh - 2.4, 3.5); c.fill();
      // bevel
      c.strokeStyle = 'rgba(255,255,255,0.07)'; c.lineWidth = 1;
      c.beginPath(); c.moveTo(x + sx + 2.5, y + sy + sh - 3); c.lineTo(x + sx + 2.5, y + sy + 2.5); c.lineTo(x + sx + sw - 3, y + sy + 2.5); c.stroke();
      c.strokeStyle = 'rgba(0,0,0,0.3)';
      c.beginPath(); c.moveTo(x + sx + sw - 2.2, y + sy + 3); c.lineTo(x + sx + sw - 2.2, y + sy + sh - 2.2); c.lineTo(x + sx + 3, y + sy + sh - 2.2); c.stroke();
      // speckle
      for (let k = 0; k < 5; k++) {
        c.fillStyle = rng() < 0.5 ? 'rgba(0,0,0,0.16)' : 'rgba(255,255,255,0.05)';
        c.fillRect(x + sx + 3 + rng() * (sw - 7), y + sy + 3 + rng() * (sh - 7), 1 + rng() * 1.6, 1 + rng() * 1.6);
      }
    }
    if (rng() < 0.13) { // crack
      c.strokeStyle = 'rgba(0,0,0,0.45)'; c.lineWidth = 1.2;
      let px = x + rng() * T, py = y + rng() * T;
      c.beginPath(); c.moveTo(px, py);
      for (let k = 0; k < 4; k++) { px += (rng() - 0.5) * 22; py += (rng() - 0.5) * 22; c.lineTo(clamp(px, x + 2, x + T - 2), clamp(py, y + 2, y + T - 2)); }
      c.stroke();
    }
  }

  // --- large scale mottling so the floor doesn't look like a grid ---
  c.save();
  c.beginPath();
  for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) if (isGround(at(cc, r))) c.rect(cc * T, r * T, T, T);
  c.clip();
  for (let k = 0; k < 14; k++) {
    const x = room.x0 + rng() * (room.x1 - room.x0), y = room.y0 + rng() * (room.y1 - room.y0), rad = 70 + rng() * 150;
    const dark = rng() < 0.6;
    const g = c.createRadialGradient(x, y, 0, x, y, rad);
    g.addColorStop(0, dark ? 'rgba(0,0,0,0.22)' : rgba(B.trim, 0.1));
    g.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = g; c.fillRect(x - rad, y - rad, rad * 2, rad * 2);
  }
  // centre emblem
  drawEmblem(c, room, rng);
  if (room.kind === 'hub') drawHubFloor(c, room, rng);
  // scattered rune glyphs & rubble
  for (let k = 0; k < 10; k++) {
    const p = { x: room.x0 + rng() * (room.x1 - room.x0), y: room.y0 + rng() * (room.y1 - room.y0) };
    if (tileAt(room, p.x, p.y) !== FLOOR) continue;
    if (rng() < 0.5) {
      c.strokeStyle = rgba(B.inlay, 0.16); c.lineWidth = 1.4;
      const s = 5 + rng() * 5;
      c.beginPath();
      for (let j = 0; j < 4; j++) { c.moveTo(p.x + (rng() - 0.5) * s * 2, p.y + (rng() - 0.5) * s * 2); c.lineTo(p.x + (rng() - 0.5) * s * 2, p.y + (rng() - 0.5) * s * 2); }
      c.stroke();
    } else {
      for (let j = 0; j < 5; j++) {
        c.fillStyle = shade(B.floor2, -0.25 + rng() * 0.3);
        c.beginPath(); c.ellipse(p.x + (rng() - 0.5) * 20, p.y + (rng() - 0.5) * 14, 1.5 + rng() * 3, 1 + rng() * 2, rng() * 3, 0, TAU); c.fill();
      }
    }
  }
  c.restore();

  // --- hazard pools: soft organic shapes over the hazard tiles (static base; the shimmer is drawn live) ---
  for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) if (at(cc, r) === HAZARD) room.hazards.push({ x: (cc + 0.5) * T, y: (r + 0.5) * T, ph: rng() * TAU });
  if (room.hazards.length) drawPools(c, room, rng);
  for (let i = 0; i < room.hazards.length; i += 2) room.lights.push({ x: room.hazards[i].x, y: room.hazards[i].y, r: 130, color: B.hazard, i: 0.55, flicker: 0.1, ph: i });

  // --- rim trim where the floor meets the abyss ---
  c.lineCap = 'square';
  for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) {
    if (!isGround(at(cc, r))) continue;
    const x = cc * T, y = r * T;
    const edge = (x1, y1, x2, y2, hi) => {
      c.strokeStyle = hi ? shade(B.trim, 0.12) : shade(B.trim, -0.35); c.lineWidth = 4;
      c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.stroke();
    };
    if (at(cc, r + 1) === VOID && !isNotch(cc, r + 1)) edge(x, y + T - 2, x + T, y + T - 2, true);
    if (at(cc - 1, r) === VOID && !isNotch(cc - 1, r)) edge(x + 2, y, x + 2, y + T, true);
    if (at(cc + 1, r) === VOID && !ext(cc + 1, r)) edge(x + T - 2, y, x + T - 2, y + T, false);
    if (at(cc, r - 1) === VOID && !ext(cc, r - 1)) edge(x, y + 2, x + T, y + 2, false);
  }

  for (let r = 0; r < H; r++) for (let cc = 0; cc < W; cc++) {
    if (!isNotch(cc, r)) continue;
    c.strokeStyle = shade(B.trim, 0.12); c.lineWidth = 4;
    c.beginPath(); c.moveTo(cc * T + 1.4, r * T - 1.4); c.lineTo((cc + 1) * T + 1.4, (r + 1) * T - 1.4); c.stroke();
  }

  // --- the far walls: along every northern and eastern edge of the platform ---
  // A wall may only be as tall as the floor behind it allows, so it never hides anywhere you can stand:
  // full height against the abyss, stepping down to a kerb where the room wraps around behind it.
  const RING_N = [[1, -1], [1, -2], [2, -2], [2, -3], [3, -3]], RING_E = [[1, -1], [2, -1], [2, -2], [3, -2], [3, -3]];
  const wallHeight = (cc, r, ring) => {
    for (let i = 0; i < ring.length; i++) if (isGround(at(cc + ring[i][0], r + ring[i][1]))) return WALL_STEPS[(i + 1) >> 1];
    return NORTH_WALL_H;
  };
  const nH = new Float32Array(W * H), eH = new Float32Array(W * H);
  const segs = [];
  for (const [cc, r] of ground) {
    if (at(cc, r - 1) === VOID && ext(cc, r - 1)) { nH[cc + r * W] = wallHeight(cc, r, RING_N); segs.push([cc, r, 0]); }
    if (at(cc + 1, r) === VOID && ext(cc + 1, r)) { eH[cc + r * W] = wallHeight(cc, r, RING_E); segs.push([cc, r, 1]); }
  }
  const hN = (cc, r) => (cc < 0 || r < 0 || cc >= W || r >= H ? 0 : nH[cc + r * W]);
  const hE = (cc, r) => (cc < 0 || r < 0 || cc >= W || r >= H ? 0 : eH[cc + r * W]);
  // shadow the walls throw on the floor
  for (const [cc, r, east] of segs) {
    const k = Math.min(1, (east ? hE(cc, r) : hN(cc, r)) / 60);
    const g = east ? c.createLinearGradient((cc + 1) * T, 0, (cc + 1) * T - 34, 0) : c.createLinearGradient(0, r * T, 0, r * T + 34);
    g.addColorStop(0, `rgba(0,0,0,${0.55 * k})`); g.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = g;
    if (east) c.fillRect((cc + 1) * T - 34, r * T, 34, T); else c.fillRect(cc * T, r * T, T, 34);
  }
  const endFace = (u0, h, side) => {
    const g = c.createLinearGradient(0, -h, 0, 0);
    g.addColorStop(0, shade(B.wallFace, side ? -0.5 : -0.3)); g.addColorStop(1, shade(B.wallLow, side ? -0.35 : -0.15));
    c.fillStyle = g; c.fillRect(u0, -h, WALL_T, h);
  };
  const topFace = (x, y, w, h, lift, edge) => {
    onFloor(lift * ISO_Z);
    c.fillStyle = shade(B.wallTop, -0.42); c.fillRect(x - 0.4, y - 0.4, w + 0.8, h + 0.8);
    c.fillStyle = shade(B.wallTop, 0.05);
    if (edge === 0) c.fillRect(x - 0.4, y + h - 4, w + 0.8, 4); else c.fillRect(x, y - 0.4, 4, h + 0.8);
  };
  for (const [cc, r, east] of segs) {
    const x = cc * T, y = r * T;
    if (!east) {
      const h = hN(cc, r);
      if (hN(cc - 1, r) < h) { onFaceW(x); endFace(y - WALL_T, h, true); }
      onFaceS(y);
      const ends = [hN(cc - 1, r) < h, hN(cc + 1, r) < h && hE(cc, r) < h];
      const deco = drawWallFace(c, room, x, h, cc, r, ends, room.doors.some((d) => d.c === cc), room.doors.some((d) => Math.abs(d.c - cc) === 1), rng);
      if (deco === 'torch') addTorch(room, x + T / 2, y, rng);
      topFace(x, y - WALL_T, T + (hE(cc, r) >= h ? WALL_T : 0), WALL_T, h, 0);
    } else {
      const h = hE(cc, r), xe = x + T;
      if (hE(cc, r + 1) < h) { onFaceS(y + T); endFace(xe, h, false); }
      onFaceW(xe);
      const ends = [hE(cc, r - 1) < h && hN(cc, r) < h, hE(cc, r + 1) < h];
      const deco = drawWallFace(c, room, y, h, r, cc + 1, ends, false, false, rng);
      // the east wall faces away from the light
      c.fillStyle = 'rgba(4,2,8,0.26)'; c.fillRect(y - 0.5, -h, T + 1, h);
      if (deco === 'torch') addTorch(room, xe, y + T / 2, rng);
      topFace(xe, y, WALL_T, T, h, 1);
    }
  }

  // --- engaged columns along the full-height walls, every third joint (Blender sprite; mirrored for east walls) ---
  const colId = 'column_' + B.id;
  if (spriteReady(colId)) {
    tf(1, 0, 0, 1, 0, 0);
    const doorNear = (cc) => room.doors.some((d) => d.c >= cc - 2 && d.c <= cc + 1);
    for (const [cc, r, east] of segs) {
      if (!east) {
        if (cc % 3 || hN(cc, r) < NORTH_WALL_H || hN(cc - 1, r) < NORTH_WALL_H || doorNear(cc)) continue;
        const x = cc * T, y = r * T;
        drawSprite(c, colId, 'a', 2, (x + y) * ISO_X, (y - x) * ISO_Y);
      } else {
        if (r % 3 || hE(cc, r) < NORTH_WALL_H || hE(cc, r - 1) < NORTH_WALL_H) continue;
        const x = (cc + 1) * T, y = r * T;
        drawSprite(c, colId, 'a', 2, (x + y) * ISO_X, (y - x) * ISO_Y, { sx: -1 });
      }
    }
  }

  // --- pillars (sprites are depth-sorted with entities) ---
  onFloor();
  const pid = 'pillar_' + B.id, pillarSpr = spriteReady(pid) ? pid : null;
  const pillar = makePillarSprite(B, rng);
  for (const [cc, r] of ground) {
    if (at(cc, r) !== WALL) continue;
    const x = cc * T, y = r * T;
    room.pillars.push({
      spr: pillarSpr, frame: rng() < 0.6 ? 'a' : 'b',
      cx: x + T / 2, cy: y + T / 2, sprite: pillar.cv,
      sx: (x + y) * ISO_X - pillar.ox, sy: (y - x) * ISO_Y - pillar.oy, sw: pillar.w, sh: pillar.h,
    });
    // contact shadow baked into the floor
    const g = c.createRadialGradient(x + T / 2, y + T / 2, T * 0.45, x + T / 2, y + T / 2, T * 1.2);
    g.addColorStop(0, 'rgba(0,0,0,0.5)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = g; c.fillRect(x - T, y - T, T * 3, T * 3);
  }

  // --- props: braziers, urns and clutter ---
  placeProps(room, rng);
  if (room.kind !== 'hub') { placeDecor(room, rng); placeFlora(room, rng); }
  room.floorCanvas = cv;
}

// ---------------------------------------------------------------------------------------------
// Hazard pools. The hazard tiles are the sources of a soft field (each a smooth bump about a tile across);
// the pool is where the field passes a threshold, so neighbouring tiles melt into one rounded shape and a
// lone tile becomes a round puddle. A little value noise makes the banks irregular. inHazard() uses the
// same field, so the damage matches what is drawn.
// ---------------------------------------------------------------------------------------------
const POOL_R2 = (T * 1.05) ** 2;
export const POOL_TH = 0.3;
function hash2(seed, i, j) {
  let h = Math.imul(i, 374761393) ^ Math.imul(j, 668265263) ^ Math.imul(seed | 0, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}
/** Smooth value noise in [0, 1). */
export function vnoise(seed, x, y) {
  const i = Math.floor(x), j = Math.floor(y), fx = x - i, fy = y - j;
  const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
  const a = hash2(seed, i, j), b = hash2(seed, i + 1, j), c = hash2(seed, i, j + 1), d = hash2(seed, i + 1, j + 1);
  return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
}
export function poolField(room, x, y) {
  const c0 = Math.floor(x / T), r0 = Math.floor(y / T);
  let f = 0;
  for (let r = r0 - 1; r <= r0 + 1; r++) for (let cc = c0 - 1; cc <= c0 + 1; cc++) {
    if (tileCR(room, cc, r) !== HAZARD) continue;
    const dx = x - (cc + 0.5) * T, dy = y - (r + 0.5) * T, d2 = (dx * dx + dy * dy) / POOL_R2;
    if (d2 < 1) { const k = 1 - d2; f += k * k * k; }
  }
  return f > 0 ? f + (vnoise(room.seed || 1, x / 21, y / 21) - 0.5) * 0.13 : 0;
}
/** The field sampled on a grid of step s world px covering every hazard tile. */
function poolGrid(room, s) {
  let c0 = 1e9, r0 = 1e9, c1 = -1e9, r1 = -1e9;
  for (const h of room.hazards) { const cc = Math.floor(h.x / T), r = Math.floor(h.y / T); c0 = Math.min(c0, cc); r0 = Math.min(r0, r); c1 = Math.max(c1, cc); r1 = Math.max(r1, r); }
  const x0 = (c0 - 1) * T, y0 = (r0 - 1) * T, x1 = (c1 + 2) * T, y1 = (r1 + 2) * T;
  const nx = Math.ceil((x1 - x0) / s) + 1, ny = Math.ceil((y1 - y0) / s) + 1;
  const v = new Float32Array(nx * ny);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) v[j * nx + i] = poolField(room, x0 + i * s, y0 + j * s);
  return { nx, ny, x0, y0, x1, y1, s, v };
}
/**
 * Marching squares: adds the region where the field >= th to path p (a context or a Path2D) as one polygon
 * per grid cell, all wound the same way, so a single fill gives their union without seams. Runs of full
 * cells along a row become one rectangle.
 */
function contourFill(p, g, th, dx = 0, dy = 0) {
  const { nx, ny, x0, y0, s, v } = g;
  for (let j = 0; j < ny - 1; j++) {
    let run = -1;
    for (let i = 0; i < nx; i++) {
      const last = i === nx - 1;
      const a = v[j * nx + i], b = last ? 0 : v[j * nx + i + 1], c = last ? 0 : v[(j + 1) * nx + i + 1], d = v[(j + 1) * nx + i];
      const ia = a >= th, ib = b >= th, ic = c >= th, id = d >= th;
      const full = !last && ia && ib && ic && id;
      if (full) { if (run < 0) run = i; continue; }
      if (run >= 0) { p.rect(x0 + run * s + dx, y0 + j * s + dy, (i - run) * s, s); run = -1; }
      if (last || !(ia || ib || ic || id)) continue;
      const X = x0 + i * s + dx, Y = y0 + j * s + dy;
      const t = (q, r) => (th - q) / (r - q);
      const pts = [];
      if (ia) pts.push(X, Y);
      if (ia !== ib) pts.push(X + t(a, b) * s, Y);
      if (ib) pts.push(X + s, Y);
      if (ib !== ic) pts.push(X + s, Y + t(b, c) * s);
      if (ic) pts.push(X + s, Y + s);
      if (ic !== id) pts.push(X + s - t(c, d) * s, Y + s);
      if (id) pts.push(X, Y + s);
      if (id !== ia) pts.push(X, Y + s - t(d, a) * s);
      p.moveTo(pts[0], pts[1]);
      for (let k = 2; k < pts.length; k += 2) p.lineTo(pts[k], pts[k + 1]);
      p.closePath();
    }
  }
}
/** The outline where the field crosses th, as short segments (stroke them with round joins). */
function contourLines(p, g, th, dx = 0, dy = 0) {
  const { nx, ny, x0, y0, s, v } = g;
  const e = [];
  for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const a = v[j * nx + i], b = v[j * nx + i + 1], c = v[(j + 1) * nx + i + 1], d = v[(j + 1) * nx + i];
    const ia = a >= th, ib = b >= th, ic = c >= th, id = d >= th;
    if (ia === ib && ib === ic && ic === id) continue;
    const X = x0 + i * s + dx, Y = y0 + j * s + dy, t = (q, r) => (th - q) / (r - q);
    e.length = 0;
    if (ia !== ib) e.push(X + t(a, b) * s, Y);
    if (ib !== ic) e.push(X + s, Y + t(b, c) * s);
    if (ic !== id) e.push(X + s - t(c, d) * s, Y + s);
    if (id !== ia) e.push(X, Y + s - t(d, a) * s);
    for (let k = 0; k + 3 < e.length; k += 4) { p.moveTo(e[k], e[k + 1]); p.lineTo(e[k + 2], e[k + 3]); }
  }
}

/** Bake the pools into the floor art (c is in floor space: world x, y). */
function drawPools(c, room, rng) {
  const B = room.biome, th = POOL_TH;
  const g = poolGrid(room, 4);
  const fill = (t, style, dx, dy) => { c.beginPath(); contourFill(c, g, t, dx, dy); c.fillStyle = style; c.fill(); };
  const kind = POOL_KIND[B.id] || 'lava';
  // scorched (or wet) stone around the pool, then its raised stone lip
  fill(th * 0.4, rgba(shade(B.grout, -0.4), 0.3));
  fill(th * 0.58, rgba(shade(B.grout, -0.3), 0.55));
  fill(th * 0.76, shade(mix(B.trim, B.grout, 0.55), -0.25));
  c.beginPath(); contourLines(c, g, th * 0.76, 0.8, -0.8);
  c.lineCap = c.lineJoin = 'round'; c.strokeStyle = rgba(shade(B.trim, 0.1), 0.35); c.lineWidth = 1.6; c.stroke();
  // the body: darker towards the far (north-east) bank
  c.beginPath(); contourFill(c, g, th);
  const gr = c.createLinearGradient(g.x1, g.y0, g.x0, g.y1);
  gr.addColorStop(0, shade(B.hazard, kind === 'lava' ? -0.5 : -0.62)); gr.addColorStop(0.55, shade(B.hazard, -0.22)); gr.addColorStop(1, shade(B.hazard, -0.05));
  c.fillStyle = gr; c.fill();
  c.save(); c.clip();
  // deeper parts glow hotter
  fill(th * 1.55, rgba(B.hazard, 0.55));
  fill(th * 2.3, rgba(B.hazardHot, 0.3));
  // surface: cooling crust on lava, ripples on water, curling wisps on the void
  const area = (g.x1 - g.x0) * (g.y1 - g.y0);
  const n = Math.round(area / (kind === 'lava' ? 420 : 700));
  for (let k = 0; k < n; k++) {
    const x = g.x0 + rng() * (g.x1 - g.x0), y = g.y0 + rng() * (g.y1 - g.y0);
    const f = poolField(room, x, y);
    if (f < th * 1.15) continue;
    if (kind === 'lava') {
      const rx = 3 + rng() * 8, ry = rx * (0.5 + rng() * 0.4), a = rng() * TAU;
      c.fillStyle = rgba(shade(B.grout, 0.05), 0.55 + rng() * 0.3);
      c.beginPath(); c.ellipse(x, y, rx, ry, a, 0, TAU); c.fill();
      c.strokeStyle = rgba(B.hazardHot, 0.45); c.lineWidth = 0.9; c.stroke();
    } else if (kind === 'water') {
      c.strokeStyle = rgba(B.hazardHot, 0.18 + rng() * 0.2); c.lineWidth = 1.1;
      const r = 4 + rng() * 9, a = rng() * TAU;
      c.beginPath(); c.ellipse(x, y, r, r * 0.8, 0, a, a + 1.6 + rng() * 2); c.stroke();
    } else {
      c.strokeStyle = rgba(B.hazardHot, 0.16 + rng() * 0.22); c.lineWidth = 1.2;
      const r = 5 + rng() * 10, a = rng() * TAU;
      c.beginPath();
      for (let q = 0; q <= 14; q++) { const u = a + q * 0.33, rr2 = r * (1 - q / 18); const px = x + Math.cos(u) * rr2, py = y + Math.sin(u) * rr2; if (q) c.lineTo(px, py); else c.moveTo(px, py); }
      c.stroke();
    }
  }
  // the far bank's inner wall shades the pool along its north and east edges
  c.beginPath(); c.rect(g.x0 - 60, g.y0 - 60, g.x1 - g.x0 + 120, g.y1 - g.y0 + 120);
  contourFill(c, g, th * 0.76, -5, 6);
  c.fillStyle = 'rgba(0,0,0,0.42)'; c.fill('evenodd');
  c.restore();
  // a bright meniscus where the surface meets the stone
  c.beginPath(); contourLines(c, g, th);
  c.strokeStyle = rgba(B.hazardHot, kind === 'lava' ? 0.55 : 0.4); c.lineWidth = 1.1; c.stroke();
  // a coarser outline of the body clips the live shimmer
  const gc = poolGrid(room, 8);
  room.poolClip = typeof Path2D === 'function' ? new Path2D() : null;
  if (room.poolClip) contourFill(room.poolClip, gc, th);
  // and everything outside it (even-odd), so splatter painted later stays off the surface
  if (room.poolClip) { room.poolOut = new Path2D(); room.poolOut.rect(-1e4, -1e4, 3e4, 3e4); contourFill(room.poolOut, gc, th); }
}

function rr(c, x, y, w, h, r) {
  c.beginPath();
  c.moveTo(x + r, y); c.lineTo(x + w - r, y); c.quadraticCurveTo(x + w, y, x + w, y + r);
  c.lineTo(x + w, y + h - r); c.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  c.lineTo(x + r, y + h); c.quadraticCurveTo(x, y + h, x, y + h - r);
  c.lineTo(x, y + r); c.quadraticCurveTo(x, y, x + r, y); c.closePath();
}

/** Baked floor details of the Last Hearth's rooms: the yard's sand ring, rugs, scorch, rune circles, worn paths. */
function drawHubFloor(c, room, rng) {
  const S = hubSpots(room), at = (k) => hubPos(room, k);
  const ring = (x, y, R, col, a, w = 2) => { c.strokeStyle = rgba(col, a); c.lineWidth = w; c.beginPath(); c.arc(x, y, R, 0, TAU); c.stroke(); };
  const path = (x0, y0, x1, y1) => {
    const n = Math.max(1, Math.round(Math.hypot(x1 - x0, y1 - y0) / 26));
    for (let i = 0; i <= n; i++) { const k = i / n; c.fillStyle = 'rgba(0,0,0,0.12)'; c.beginPath(); c.ellipse(lerp(x0, x1, k) + (rng() - 0.5) * 10, lerp(y0, y1, k) + (rng() - 0.5) * 6, 16, 9, 0, 0, TAU); c.fill(); }
  };
  let p, g;
  // training yard: packed sand, a rope ring on stakes, scuffs
  if (S.yard) {
    p = at('yard');
    const R = T * 2.35;
    g = c.createRadialGradient(p.x, p.y, R * 0.2, p.x, p.y, R * 1.1);
    g.addColorStop(0, 'rgba(150,110,70,0.42)'); g.addColorStop(0.85, 'rgba(120,86,56,0.36)'); g.addColorStop(1, 'rgba(120,86,56,0)');
    c.fillStyle = g; c.beginPath(); c.arc(p.x, p.y, R * 1.1, 0, TAU); c.fill();
    for (let k = 0; k < 26; k++) {
      const a = rng() * TAU, d = rng() * R * 0.9;
      c.strokeStyle = 'rgba(60,40,26,0.3)'; c.lineWidth = 1 + rng();
      const x = p.x + Math.cos(a) * d, y = p.y + Math.sin(a) * d, l = 4 + rng() * 9, b = rng() * TAU;
      c.beginPath(); c.moveTo(x, y); c.lineTo(x + Math.cos(b) * l, y + Math.sin(b) * l); c.stroke();
    }
    ring(p.x, p.y, R, '#3a2418', 0.85, 3.5);
    ring(p.x, p.y, R - 2, '#c89a5a', 0.5, 1.5);
    for (let k = 0; k < 10; k++) {
      const a = (k / 10) * TAU;
      c.fillStyle = '#2a1a12'; c.beginPath(); c.arc(p.x + Math.cos(a) * R, p.y + Math.sin(a) * R, 3.4, 0, TAU); c.fill();
    }
  }
  // reliquary: a violet rune circle
  if (S.reliquary) {
    p = at('reliquary');
    ring(p.x, p.y, 58, '#9d7bff', 0.28, 3); ring(p.x, p.y, 48, '#9d7bff', 0.18, 1.5);
    for (let k = 0; k < 8; k++) { const a = (k / 8) * TAU; c.fillStyle = rgba('#b89cff', 0.22); c.fillRect(p.x + Math.cos(a) * 53 - 2, p.y + Math.sin(a) * 53 - 2, 4, 4); }
  }
  // forge: scorched stone and cold embers
  if (S.forge) {
    p = at('forge');
    g = c.createRadialGradient(p.x, p.y, 4, p.x, p.y, 92);
    g.addColorStop(0, 'rgba(10,6,6,0.55)'); g.addColorStop(1, 'rgba(10,6,6,0)');
    c.fillStyle = g; c.beginPath(); c.arc(p.x, p.y, 92, 0, TAU); c.fill();
    for (let k = 0; k < 18; k++) { c.fillStyle = rgba('#ff7a2a', 0.12 + rng() * 0.2); c.beginPath(); c.arc(p.x + (rng() - 0.5) * 120, p.y + (rng() - 0.5) * 110, 1 + rng() * 1.6, 0, TAU); c.fill(); }
  }
  // chronicle: a long teal rug
  if (S.chronicle) {
    p = at('chronicle');
    c.save(); c.translate(p.x + 20, p.y + 14); c.rotate(-0.08);
    c.fillStyle = 'rgba(20,70,74,0.55)'; c.fillRect(-46, -62, 92, 124);
    c.strokeStyle = 'rgba(127,240,232,0.35)'; c.lineWidth = 2; c.strokeRect(-40, -56, 80, 112);
    c.strokeStyle = 'rgba(232,194,122,0.3)'; c.lineWidth = 1; c.strokeRect(-35, -51, 70, 102);
    for (let k = -50; k <= 50; k += 10) { c.fillStyle = 'rgba(127,240,232,0.25)'; c.fillRect(-48, k, 4, 2); c.fillRect(44, k, 4, 2); }
    c.restore();
  }
  // the Hall of Guardians: three long runners, one per Circle, each in its Circle's colour
  if (S.hall) {
    p = at('hall');
    const cols = ['#ffb35a', '#ffc860', '#d8d8ff'];
    for (let row = 0; row < 3; row++) {
      const y = p.y + HALL_PLINTHS[row * 3][1] * T + 8;
      c.fillStyle = 'rgba(34,18,26,0.55)'; c.fillRect(p.x - T * 2.4, y - 20, T * 4.8, 40);
      c.strokeStyle = rgba(cols[row], 0.3); c.lineWidth = 1.5; c.strokeRect(p.x - T * 2.3, y - 16, T * 4.6, 32);
    }
  }
  // oathstone: a ring of carved stones
  if (S.oath) {
    p = at('oath');
    ring(p.x, p.y, 44, '#e8c27a', 0.24, 2.5);
    for (let k = 0; k < 6; k++) { const a = (k / 6) * TAU + 0.3; c.fillStyle = 'rgba(30,22,26,0.6)'; c.beginPath(); c.ellipse(p.x + Math.cos(a) * 44, p.y + Math.sin(a) * 44, 7, 5, a, 0, TAU); c.fill(); }
  }
  // shrine: a deep red rug
  if (S.shrine) {
    p = at('shrine');
    c.save(); c.translate(p.x, p.y + 6);
    c.fillStyle = 'rgba(90,20,30,0.5)'; c.beginPath(); c.ellipse(0, 0, 50, 40, 0, 0, TAU); c.fill();
    c.strokeStyle = 'rgba(255,179,90,0.32)'; c.lineWidth = 2; c.beginPath(); c.ellipse(0, 0, 44, 34, 0, 0, TAU); c.stroke();
    c.restore();
  }
  // worn paths: from the pyre (or the way in) to every door
  const from = room.hub === 'hearth' ? { x: room.cx, y: room.cy - 70 } : { x: room.spawn.x, y: room.spawn.y - 30 };
  for (const d of room.doors) path(d.x, d.y + T, from.x + (d.x - from.x) * 0.15, from.y);
  // the causeway back: a long runner to the edge
  if (room.back) {
    const b = room.back;
    c.fillStyle = 'rgba(96,24,30,0.6)'; c.fillRect(b.x - 22, room.spawn.y - T * 0.6, 44, b.y - room.spawn.y + T * 0.9);
    c.strokeStyle = 'rgba(255,179,90,0.35)'; c.lineWidth = 2; c.strokeRect(b.x - 17, room.spawn.y - T * 0.5, 34, b.y - room.spawn.y + T * 0.7);
  }
}

function drawEmblem(c, room, rng) {
  const B = room.biome;
  const x = room.cx, y = room.cy;
  if (tileAt(room, x, y) !== FLOOR) return;
  const R = room.kind === 'boss' || room.kind === 'final' ? 150 : room.kind === 'hub' ? 104 : 84;
  c.save();
  c.translate(x, y);
  c.strokeStyle = rgba(B.inlay, 0.2); c.lineWidth = 3;
  c.beginPath(); c.arc(0, 0, R, 0, TAU); c.stroke();
  c.lineWidth = 1.5; c.strokeStyle = rgba(B.inlay, 0.16);
  c.beginPath(); c.arc(0, 0, R * 0.86, 0, TAU); c.stroke();
  c.beginPath(); c.arc(0, 0, R * 0.42, 0, TAU); c.stroke();
  const n = 8 + ((rng() * 3) | 0) * 2;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * TAU;
    c.beginPath(); c.moveTo(Math.cos(a) * R * 0.42, Math.sin(a) * R * 0.42); c.lineTo(Math.cos(a) * R * 0.86, Math.sin(a) * R * 0.86); c.stroke();
    // tick glyphs
    const a2 = a + TAU / n / 2;
    c.fillStyle = rgba(B.inlay, 0.2);
    c.beginPath(); c.arc(Math.cos(a2) * R * 0.93, Math.sin(a2) * R * 0.93, 2.4, 0, TAU); c.fill();
  }
  // inner star
  c.strokeStyle = rgba(B.inlay, 0.22); c.lineWidth = 2;
  c.beginPath();
  for (let i = 0; i <= 8; i++) { const a = (i * 3 / 8) * TAU - Math.PI / 2; const px = Math.cos(a) * R * 0.4, py = Math.sin(a) * R * 0.4; if (i) c.lineTo(px, py); else c.moveTo(px, py); }
  c.stroke();
  const g = c.createRadialGradient(0, 0, 0, 0, 0, R);
  g.addColorStop(0, rgba(B.inlay, 0.1)); g.addColorStop(1, rgba(B.inlay, 0));
  c.fillStyle = g; c.beginPath(); c.arc(0, 0, R, 0, TAU); c.fill();
  c.restore();
}

/**
 * One tile-wide piece of wall face, in the plane's own coordinates: u runs along the wall, 0 is the floor and
 * -h the top. Returns 'torch' when it left a bracket for one.
 */
function drawWallFace(c, room, u, h, a, b, ends, isDoor, nearDoor, rng) {
  const B = room.biome;
  const tall = h >= NORTH_WALL_H;
  // face
  const g = c.createLinearGradient(0, -h, 0, 0);
  g.addColorStop(0, shade(B.wallFace, tall ? -0.4 : -0.15)); g.addColorStop(0.5, B.wallFace); g.addColorStop(1, B.wallLow);
  c.fillStyle = g; c.fillRect(u - 0.5, -h, T + 1, h);
  const wallPat = envPattern(c, B.id, 'wall');
  if (wallPat) {
    // Blender masonry, anchored to the floor line and continuous along the wall; darker towards the top
    const m = ENV[B.id].wall;
    c.beginPath(); c.rect(u - 0.5, -h, T + 1, h);
    c.save(); c.transform(m.gw / m.w, 0, 0, m.gh / m.h, 0, -m.gh); c.fillStyle = wallPat; c.fill(); c.restore();
    const sh = c.createLinearGradient(0, -h, 0, 0);
    sh.addColorStop(0, `rgba(0,0,0,${tall ? 0.5 : 0.25})`); sh.addColorStop(0.55, 'rgba(0,0,0,0.08)'); sh.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = sh; c.fill();
  }
  // bricks
  const bh = 14;
  for (let k = 0, by = -16; by > -h + 8 && !wallPat; by -= bh, k++) {
    c.strokeStyle = 'rgba(0,0,0,0.32)'; c.lineWidth = 1.4;
    c.beginPath(); c.moveTo(u, by); c.lineTo(u + T, by); c.stroke();
    const off = (k + a) % 2 ? T / 2 : 0;
    c.beginPath(); c.moveTo(u + off + 1, by); c.lineTo(u + off + 1, Math.max(-h + 6, by - bh)); c.stroke();
    c.strokeStyle = 'rgba(255,255,255,0.035)';
    c.beginPath(); c.moveTo(u, by + 1.5); c.lineTo(u + T, by + 1.5); c.stroke();
    if (rng() < 0.25) { c.fillStyle = 'rgba(0,0,0,0.16)'; c.fillRect(u + off + 2, by - bh + 1, T / 2 - 2, bh - 2); }
  }
  // skirting
  if (h > 30 && !wallPat) {
    c.fillStyle = shade(B.wallLow, -0.3); c.fillRect(u - 0.5, -12, T + 1, 12);
    c.fillStyle = shade(B.wallTop, -0.1); c.fillRect(u - 0.5, -14, T + 1, 3);
  }
  // coping under the top face
  c.fillStyle = shade(B.wallTop, -0.28); c.fillRect(u - 0.5, -h, T + 1, 7);
  c.fillStyle = shade(B.wallTop, -0.05); c.fillRect(u - 0.5, -h, T + 1, 2.5);
  if (!tall) return null;
  // pilasters at the ends
  const pil = (px) => {
    const pg = c.createLinearGradient(px, 0, px + 12, 0);
    pg.addColorStop(0, shade(B.wallLow, 0.1)); pg.addColorStop(1, shade(B.wallFace, -0.3));
    c.fillStyle = pg; c.fillRect(px, -h + 7, 12, h - 7);
    c.fillStyle = shade(B.wallTop, 0.05); c.fillRect(px - 2, -16, 16, 5); c.fillRect(px - 2, -h + 8, 16, 5);
  };
  if (ends[0]) pil(u);
  if (ends[1]) pil(u + T - 12);
  if (isDoor || nearDoor || ends[0] || ends[1]) return null;
  if ((a * 7 + b) % 3 === 0) {
    // banner
    const bx = u + T / 2, by = -h + 22, bw = 22, bhh = 58;
    c.fillStyle = shade(B.banner, -0.35); c.fillRect(bx - bw / 2 - 3, by - 4, bw + 6, 4);
    const bg = c.createLinearGradient(bx - bw / 2, 0, bx + bw / 2, 0);
    bg.addColorStop(0, shade(B.banner, 0.1)); bg.addColorStop(0.5, B.banner); bg.addColorStop(1, shade(B.banner, -0.3));
    c.fillStyle = bg;
    c.beginPath(); c.moveTo(bx - bw / 2, by); c.lineTo(bx + bw / 2, by); c.lineTo(bx + bw / 2, by + bhh); c.lineTo(bx, by + bhh - 10); c.lineTo(bx - bw / 2, by + bhh); c.closePath(); c.fill();
    c.strokeStyle = rgba(B.banner2, 0.75); c.lineWidth = 1.5;
    c.beginPath(); c.moveTo(bx - bw / 2 + 3, by + 3); c.lineTo(bx - bw / 2 + 3, by + bhh - 6); c.moveTo(bx + bw / 2 - 3, by + 3); c.lineTo(bx + bw / 2 - 3, by + bhh - 6); c.stroke();
    c.fillStyle = rgba(B.banner2, 0.85);
    c.beginPath(); c.moveTo(bx, by + 14); c.lineTo(bx + 5, by + 24); c.lineTo(bx, by + 34); c.lineTo(bx - 5, by + 24); c.closePath(); c.fill();
    return null;
  }
  if ((a * 7 + b) % 3 === 1) {
    // bracket for a wall torch
    c.fillStyle = shade(B.wallTop, -0.4); c.fillRect(u + T / 2 - 2, -TORCH_H + 2, 4, 14);
    c.fillStyle = shade(B.wallTop, 0.1); c.fillRect(u + T / 2 - 6, -TORCH_H - 2, 12, 5);
    return 'torch';
  }
  return null;
}
const TORCH_H = 64;
function addTorch(room, x, y, rng) {
  room.props.push({ kind: 'torch', x, y, h: TORCH_H * ISO_Z, sortY: -1e9, solid: false, r: 0, ph: rng() * 10 });
  const [lx, ly] = up(x, y, TORCH_H * ISO_Z - 14);
  room.lights.push({ x: lx, y: ly, r: 170, color: room.biome.fireLight, i: 0.85, flicker: 0.18, ph: rng() * 10 });
}

/** A carved block one tile square, as the camera sees it: top, south face and west face. */
function makePillarSprite(B, rng) {
  const RS = 2, h = PILLAR_H, pad = 2;
  const ox = pad, oy = T * ISO_Y + h * ISO_Z + pad;       // where the tile's north-west corner lands in the sprite
  const w = 2 * T * ISO_X + pad * 2, hh = 2 * T * ISO_Y + h * ISO_Z + pad * 2;
  const cv = document.createElement('canvas');
  cv.width = Math.ceil(w * RS); cv.height = Math.ceil(hh * RS);
  const c = cv.getContext('2d');
  const tf = (a, b, c2, d, e, f) => c.setTransform(a * RS, b * RS, c2 * RS, d * RS, (e + ox) * RS, (f + oy) * RS);
  for (const west of [true, false]) {
    if (west) tf(ISO_X, ISO_Y, 0, ISO_Z, 0, 0); else tf(ISO_X, -ISO_Y, 0, ISO_Z, T * ISO_X, T * ISO_Y);
    const g = c.createLinearGradient(0, -h, 0, 0);
    g.addColorStop(0, shade(B.wallLow, west ? -0.12 : 0.08)); g.addColorStop(1, shade(B.wallFace, west ? -0.5 : -0.3));
    c.fillStyle = g; c.fillRect(0, -h, T, h);
    // carved lines
    c.strokeStyle = 'rgba(0,0,0,0.35)'; c.lineWidth = 1.5;
    for (const lx of [T * 0.3, T * 0.5, T * 0.7]) { c.beginPath(); c.moveTo(lx, -h + 8); c.lineTo(lx, -9); c.stroke(); }
    // glowing rune
    c.fillStyle = rgba(B.inlay, west ? 0.4 : 0.6);
    c.beginPath(); c.moveTo(T / 2, -h * 0.72); c.lineTo(T / 2 + 4, -h * 0.55); c.lineTo(T / 2, -h * 0.38); c.lineTo(T / 2 - 4, -h * 0.55); c.closePath(); c.fill();
    // base and lip shadow
    c.fillStyle = shade(B.wallFace, -0.55); c.fillRect(0, -7, T, 7);
    c.fillStyle = shade(B.wallLow, -0.15); c.fillRect(0, -9, T, 3);
    c.fillStyle = 'rgba(0,0,0,0.35)'; c.fillRect(0, -h, T, 4);
  }
  // top face
  tf(ISO_X, -ISO_Y, ISO_X, ISO_Y, 0, -h * ISO_Z);
  const tg = c.createLinearGradient(0, T, T, 0);
  tg.addColorStop(0, shade(B.wallTop, 0.14)); tg.addColorStop(1, shade(B.wallTop, -0.2));
  c.fillStyle = tg; c.fillRect(0, 0, T, T);
  c.strokeStyle = 'rgba(255,255,255,0.16)'; c.lineWidth = 1.5; c.strokeRect(1, 1, T - 2, T - 2);
  c.fillStyle = shade(B.wallTop, -0.32); rr(c, 8, 8, T - 16, T - 16, 3); c.fill();
  c.strokeStyle = rgba(B.inlay, 0.4); c.lineWidth = 1.5;
  c.beginPath(); c.moveTo(T / 2, 13); c.lineTo(T - 13, T / 2); c.lineTo(T / 2, T - 13); c.lineTo(13, T / 2); c.closePath(); c.stroke();
  return { cv, ox, oy, w, h: hh };
}

/**
 * Floor clutter (rubble, bones, candles, fallen stones) that never blocks: along the walls and the rim, away
 * from the doors, the spawn point, the pools and anything solid. Only when the Blender decor sheet is loaded.
 */
/** True near one of this hub room's stations (or the Hall of Guardians), where clutter must not go. */
const nearHubSpot = (room, x, y, d) => Object.entries(hubSpots(room)).some(([k, s]) => Math.hypot(room.cx + s[0] * T - x, room.cy + s[1] * T - y) < (k === 'hall' ? 170 : k === 'yard' ? 140 : d));
function placeDecor(room, rng) {
  const id = 'decor_' + room.biome.id;
  if (!spriteReady(id)) return;
  const hub = room.kind === 'hub';
  const want = hub ? 7 : room.kind === 'shop' ? 4 : 5 + ((rng() * 4) | 0);
  const clear = (x, y, r) => {
    for (const [dx, dy] of [[0, 0], [r, 0], [-r, 0], [0, r], [0, -r]]) if (tileAt(room, x + dx, y + dy) !== FLOOR) return false;
    return true;
  };
  let placed = 0;
  for (let tries = 0; tries < 220 && placed < want; tries++) {
    const x = room.x0 + 20 + rng() * (room.x1 - room.x0 - 40), y = room.y0 + 20 + rng() * (room.y1 - room.y0 - 40);
    if (!clear(x, y, 22)) continue;
    // hug the edges: something within two tiles is not floor
    const nearEdge = [[T * 1.6, 0], [-T * 1.6, 0], [0, T * 1.6], [0, -T * 1.6]].some(([dx, dy]) => tileAt(room, x + dx, y + dy) !== FLOOR);
    if (!nearEdge && rng() < 0.85) continue;
    if (Math.hypot(x - room.spawn.x, y - room.spawn.y) < 110) continue;
    if (room.doors.some((d) => Math.abs(d.x - x) < 70 && y - d.y < 120)) continue;
    if (room.props.some((p) => Math.hypot(p.x - x, p.y - y) < (p.kind === 'decor' ? 70 : 44))) continue;
    if (room.hazards.some((h) => Math.hypot(h.x - x, h.y - y) < 60)) continue;
    if (hub && nearHubSpot(room, x, y, 80)) continue;
    if (hub && room.hub === 'hearth' && Math.hypot(room.cx - x, room.cy - y) < 110) continue;
    if (room.back && Math.hypot(room.back.x - x, room.back.y - y) < 150) continue;
    room.props.push({ kind: 'decor', spr: id, frame: 'd' + ((rng() * 6) | 0), x, y, sortY: y - 6, solid: false, r: 0, flip: rng() < 0.5 });
    placed++;
  }
}

// ------------------------------------------------------------------ glowing flora
// Clusters of cartoon mushrooms with glowing caps, drawn once per biome and variant, that light their corner.
const FLORA = {
  hub: { cap: '#ffc95a', dark: '#c0702a', glow: '#ffb347', stem: '#f6e6c8', spot: '#fff6d8', leaf: '#3a5a2a' },
  vaults: { cap: '#ff7038', dark: '#a8301a', glow: '#ff8a3a', stem: '#f2dcc0', spot: '#ffe8a0', leaf: '#4a3a24' },
  choir: { cap: '#56f0dc', dark: '#16808a', glow: '#4ff0e0', stem: '#dcf6f2', spot: '#f0fffc', leaf: '#1e4a48' },
  court: { cap: '#c47aff', dark: '#6a2aa8', glow: '#b06bff', stem: '#f0e4ff', spot: '#ffe08a', leaf: '#2e2448' },
  warrens: { cap: '#ffd060', dark: '#c07a20', glow: '#ffc860', stem: '#f3e2c0', spot: '#fff6d0', leaf: '#4a3a24' },
  gloam: { cap: '#b070ff', dark: '#5a2aa0', glow: '#b8ff5a', stem: '#e0f0d0', spot: '#d8ff8a', leaf: '#2e4a26' },
  rime: { cap: '#bfeaff', dark: '#4a8ab0', glow: '#9adcff', stem: '#f4fdff', spot: '#ffffff', leaf: '#3a4a5a' },
  dunes: { cap: '#5a8aff', dark: '#2a3a9a', glow: '#6a90ff', stem: '#efe2c4', spot: '#ffd060', leaf: '#6a5438' },
  maw: { cap: '#ff6a8a', dark: '#a02040', glow: '#ff6a8a', stem: '#f4ead0', spot: '#c8ff4a', leaf: '#5a2430' },
  lightless: { cap: '#9a9ac0', dark: '#4a4a68', glow: '#b8b8f0', stem: '#3a3a50', spot: '#dcdcf4', leaf: '#22222a' },
};
const floraCache = new Map();
const FLORA_RES = 4, FLORA_W = 44, FLORA_H = 34, FLORA_K = 1.4;
function floraImage(bid, v) {
  const key = bid + v;
  if (floraCache.has(key)) return floraCache.get(key);
  const P = FLORA[bid] || FLORA.hub, rng = mulberry(v * 977 + bid.length * 31);
  const cv = document.createElement('canvas'); cv.width = FLORA_W * FLORA_RES; cv.height = FLORA_H * FLORA_RES;
  const c = cv.getContext('2d');
  c.setTransform(FLORA_RES, 0, 0, FLORA_RES, (FLORA_W / 2) * FLORA_RES, (FLORA_H - 4) * FLORA_RES);   // origin at the base
  c.lineJoin = 'round'; c.lineCap = 'round';
  const INK = '#160a14';
  // leaves and grass at the base
  for (let i = 0; i < 5; i++) {
    const x = (rng() - 0.5) * 30, h = 4 + rng() * 6, lean = (rng() - 0.5) * 6;
    c.beginPath(); c.moveTo(x - 2, 1); c.quadraticCurveTo(x + lean * 0.3, -h * 0.6, x + lean, -h); c.quadraticCurveTo(x + lean * 0.4 + 1, -h * 0.5, x + 2, 1); c.closePath();
    c.fillStyle = P.leaf; c.fill(); c.strokeStyle = INK; c.lineWidth = 0.7; c.stroke();
  }
  // mushrooms, back to front
  const n = 3 + ((rng() * 3) | 0), shrooms = [];
  for (let i = 0; i < n; i++) shrooms.push({ x: (rng() - 0.5) * 26, y: (rng() - 0.5) * 5, h: 5 + rng() * 10, w: 5 + rng() * 5, lean: (rng() - 0.5) * 0.5 });
  shrooms.sort((a, b) => a.y - b.y);
  for (const m of shrooms) {
    const tx = m.x + Math.sin(m.lean) * m.h, ty = m.y - m.h;
    // stem
    c.beginPath(); c.moveTo(m.x - m.w * 0.4, m.y); c.quadraticCurveTo(m.x + (tx - m.x) * 0.2 - m.w * 0.44, (m.y + ty) / 2, tx - m.w * 0.3, ty + 1);
    c.lineTo(tx + m.w * 0.3, ty + 1); c.quadraticCurveTo(m.x + (tx - m.x) * 0.2 + m.w * 0.44, (m.y + ty) / 2, m.x + m.w * 0.4, m.y); c.closePath();
    c.fillStyle = shade(P.stem, -0.12); c.fill(); c.strokeStyle = INK; c.lineWidth = 0.9; c.stroke();
    // cap: a soft dome with a frilled rim
    c.save(); c.translate(tx, ty); c.rotate(m.lean * 0.6);
    c.beginPath(); c.moveTo(-m.w, 0.5); c.bezierCurveTo(-m.w, -m.w * 1.25, m.w, -m.w * 1.25, m.w, 0.5); c.quadraticCurveTo(0, m.w * 0.42, -m.w, 0.5); c.closePath();
    const g = c.createLinearGradient(0, -m.w, 0, m.w * 0.3); g.addColorStop(0, shade(P.cap, 0.25)); g.addColorStop(1, P.dark);
    c.fillStyle = g; c.fill(); c.strokeStyle = INK; c.lineWidth = 1; c.stroke();
    // spots and a gloss
    c.fillStyle = P.spot;
    for (let k = 0; k < 3; k++) { c.beginPath(); c.ellipse((k - 1) * m.w * 0.5 + (rng() - 0.5) * 1.5, -m.w * (0.45 + rng() * 0.25), m.w * 0.14 + 0.4, m.w * 0.1 + 0.3, 0, 0, TAU); c.fill(); }
    c.fillStyle = 'rgba(255,255,255,0.55)'; c.beginPath(); c.ellipse(-m.w * 0.45, -m.w * 0.55, m.w * 0.22, m.w * 0.1, -0.6, 0, TAU); c.fill();
    c.restore();
  }
  const out = { img: cv, caps: shrooms.map((m) => [m.x + Math.sin(m.lean) * m.h, m.y - m.h - m.w * 0.4, m.w]) };
  floraCache.set(key, out);
  return out;
}
function placeFlora(room, rng) {
  const B = room.biome, P = FLORA[B.id];
  if (!P) return;
  const want = room.kind === 'hub' ? 6 : room.kind === 'shop' ? 3 : 4 + ((rng() * 4) | 0);
  const clear = (x, y, r) => [[0, 0], [r, 0], [-r, 0], [0, r], [0, -r]].every(([dx, dy]) => tileAt(room, x + dx, y + dy) === FLOOR);
  let placed = 0;
  for (let tries = 0; tries < 260 && placed < want; tries++) {
    const x = room.x0 + 16 + rng() * (room.x1 - room.x0 - 32), y = room.y0 + 16 + rng() * (room.y1 - room.y0 - 32);
    if (!clear(x, y, 18)) continue;
    // tucked against a wall, a pillar or the edge
    const nearEdge = [[T * 1.2, 0], [-T * 1.2, 0], [0, T * 1.2], [0, -T * 1.2]].some(([dx, dy]) => tileAt(room, x + dx, y + dy) !== FLOOR);
    if (!nearEdge) continue;
    if (Math.hypot(x - room.spawn.x, y - room.spawn.y) < 90) continue;
    if (room.doors.some((d) => Math.abs(d.x - x) < 70 && y - d.y < 120)) continue;
    if (room.props.some((p) => Math.hypot(p.x - x, p.y - y) < (p.kind === 'flora' ? 110 : 40))) continue;
    if (room.hazards.some((h) => Math.hypot(h.x - x, h.y - y) < 56)) continue;
    if (room.kind === 'hub' && nearHubSpot(room, x, y, 80)) continue;
    if (room.back && Math.hypot(room.back.x - x, room.back.y - y) < 150) continue;
    const v = (rng() * 4) | 0;
    room.props.push({ kind: 'flora', bid: B.id, v, x, y, sortY: y - 4, solid: false, r: 0, ph: rng() * 10, flip: rng() < 0.5 });
    room.lights.push({ x: x + 8, y: y - 8, r: 120, color: P.glow, i: room.kind === 'hub' ? 0.6 : 0.38, flicker: 0.06, ph: rng() * 10 });
    placed++;
  }
}

function placeProps(room, rng) {
  const B = room.biome;
  const free = (x, y, rad = 60) => tileAt(room, x, y) === FLOOR && tileAt(room, x - 14, y) === FLOOR && tileAt(room, x + 14, y) === FLOOR && tileAt(room, x, y + 14) === FLOOR &&
    Math.hypot(x - room.spawn.x, y - room.spawn.y) > rad && !room.doors.some((d) => Math.abs(d.x - x) < 60 && Math.abs(d.y - y) < 110) && !room.props.some((p) => p.solid && Math.hypot(p.x - x, p.y - y) < 40);
  // a lane wider than the player (r 13) between a brazier and any edge, so it can never seal off a pocket
  const LANE = 11 + 13 * 2 + 6;
  const addBrazier = (x, y) => {
    if (!free(x, y) || !clearAround(room, x, y, LANE)) return false;
    room.props.push({ kind: 'brazier', x, y, sortY: y + 6, solid: true, r: 11, ph: rng() * 10 });
    const [lx, ly] = up(x, y, 22);
    room.lights.push({ x: lx, y: ly, r: 210, color: B.fireLight, i: 1, flicker: 0.16, ph: rng() * 10 });
    return true;
  };
  if (room.kind === 'hub') {
    for (const [dx, dy] of (HUB_ROOMS[room.hub] || HUB_ROOMS.hearth).braziers) addBrazier(room.cx + dx * T, room.cy + dy * T);
    placeDecor(room, rng);
    placeFlora(room, rng);
    return;
  }
  // braziers in the corners, mirrored
  const insetX = T * (1.5 + ((rng() * 2) | 0)), insetY = T * (1.5 + ((rng() * 2) | 0));
  const pts = [[room.x0 + insetX, room.y0 + insetY], [room.x1 - insetX, room.y0 + insetY], [room.x0 + insetX, room.y1 - insetY], [room.x1 - insetX, room.y1 - insetY]];
  for (const [x, y] of pts) {
    // step towards the middle until the spot is clear of the cut corner
    const sx = Math.sign(room.cx - x), sy = Math.sign(room.cy - y);
    for (let k = 0; k < 5; k++) if (addBrazier(x + sx * k * T * 0.5, y + sy * k * T * 0.5)) break;
  }
  if (room.kind === 'boss' || room.kind === 'final') {
    addBrazier(room.cx - T * 5.5, room.cy); addBrazier(room.cx + T * 5.5, room.cy);
  }
  // urns: clusters hugging the edges
  if (room.kind === 'combat' || room.kind === 'elite' || room.kind === 'shop') {
    const clusters = 1 + ((rng() * 3) | 0);
    for (let k = 0; k < clusters; k++) {
      for (let tries = 0; tries < 20; tries++) {
        const x = room.x0 + 30 + rng() * (room.x1 - room.x0 - 60), y = room.y0 + 34 + rng() * (room.y1 - room.y0 - 60);
        const nearEdge = tileAt(room, x - T, y) !== FLOOR || tileAt(room, x + T, y) !== FLOOR || tileAt(room, x, y - T) !== FLOOR;
        if (!nearEdge || !free(x, y, 120)) continue;
        const n = 1 + ((rng() * 3) | 0);
        for (let j = 0; j < n; j++) {
          const ux = x + (rng() - 0.5) * 46, uy = y + (rng() - 0.5) * 30;
          if (free(ux, uy, 100) && !room.props.some((p) => Math.hypot(p.x - ux, p.y - uy) < 24))
            room.props.push({ kind: 'urn', x: ux, y: uy, sortY: uy + 4, solid: true, r: 10, breakable: true, v: (rng() * 3) | 0, flip: rng() < 0.5 });
        }
        break;
      }
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Abyss backdrop (screen space, parallax)
// ---------------------------------------------------------------------------------------------
const abyssCache = new Map();
function abyssTexture(B) {
  let t = abyssCache.get(B.id);
  if (t) return t;
  const S = 512;
  t = document.createElement('canvas'); t.width = t.height = S;
  const c = t.getContext('2d');
  const rng = mulberry(B.id.length * 977 + B.id.charCodeAt(0));
  c.globalCompositeOperation = 'lighter';
  c.lineCap = 'round'; c.lineJoin = 'round';
  const wrapDraw = (fn) => { for (const ox of [-S, 0, S]) for (const oy of [-S, 0, S]) { c.save(); c.translate(ox, oy); fn(); c.restore(); } };
  if (B.id === 'court' || B.id === 'lightless') {
    // stars + nebula wisps
    for (let i = 0; i < 16; i++) {
      const x = rng() * S, y = rng() * S, r = 50 + rng() * 90;
      wrapDraw(() => drawGlow(c, x, y, r, i % 3 ? B.vein : '#3a2a80', 0.16));
    }
    for (let i = 0; i < 150; i++) {
      const x = rng() * S, y = rng() * S, r = 0.6 + rng() * 1.6;
      c.fillStyle = rgba(rng() < 0.3 ? B.inlay : B.veinHot, 0.3 + rng() * 0.6);
      c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
    }
  } else {
    // glowing vein network (lava rivers / drowned light)
    for (let i = 0; i < 11; i++) {
      const pts = [];
      let x = rng() * S, y = rng() * S, a = rng() * TAU;
      const n = 10 + ((rng() * 8) | 0);
      for (let k = 0; k < n; k++) { pts.push(x, y); a += (rng() - 0.5) * 1.5; const l = 18 + rng() * 34; x += Math.cos(a) * l; y += Math.sin(a) * l; }
      const wdt = 2 + rng() * 6;
      wrapDraw(() => {
        for (const [lw, col, al] of [[wdt * 4, B.vein, 0.1], [wdt * 1.8, B.vein, 0.4], [wdt * 0.6, B.veinHot, 0.8]]) {
          c.strokeStyle = rgba(col, al); c.lineWidth = lw;
          c.beginPath(); c.moveTo(pts[0], pts[1]);
          for (let k = 2; k < pts.length; k += 2) c.lineTo(pts[k], pts[k + 1]);
          c.stroke();
        }
      });
    }
    for (let i = 0; i < 9; i++) {
      const x = rng() * S, y = rng() * S, r = 40 + rng() * 70;
      wrapDraw(() => drawGlow(c, x, y, r, B.vein, 0.22));
    }
  }
  abyssCache.set(B.id, t);
  return t;
}

export function drawAbyss(c, room, time) {
  const B = room.biome;
  const W = mainCanvas.width, H = mainCanvas.height;
  c.setTransform(1, 0, 0, 1, 0, 0);
  const g = c.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, B.abyss0); g.addColorStop(1, B.abyss1);
  c.fillStyle = g; c.fillRect(0, 0, W, H);
  const tex = abyssTexture(B);
  const s = G.view.zoom * G.view.dpr;
  c.globalCompositeOperation = 'lighter';
  for (let layer = 0; layer < 2; layer++) {
    const par = layer ? 0.5 : 0.28;
    const size = 512 * s * (layer ? 1.5 : 1.0);
    const drift = time * (layer ? 5 : 3);
    let ox = -(((G.cam.x * par + drift) * s) % size), oy = -(((G.cam.y * par + drift * 0.4) * s) % size);
    if (ox > 0) ox -= size; if (oy > 0) oy -= size;
    c.globalAlpha = (layer ? 0.5 : 0.34) * (0.82 + 0.18 * Math.sin(time * 0.7 + layer * 2));
    for (let y = oy; y < H; y += size) for (let x = ox; x < W; x += size) c.drawImage(tex, x, y, size, size);
  }
  c.globalAlpha = 1;
  c.globalCompositeOperation = 'source-over';
}

// ---------------------------------------------------------------------------------------------
// Live room drawing helpers (called by the renderer)
// ---------------------------------------------------------------------------------------------
/** The baked room (floor, cliffs, far walls). Screen-space transform. */
export function drawFloor(c, room) {
  c.imageSmoothingEnabled = true;
  c.drawImage(room.floorCanvas, room.artX, room.artY, room.artW, room.artH);
}

export function drawHazards(c, room, time) {
  const B = room.biome;
  if (!room.hazards.length) return;
  c.globalCompositeOperation = 'lighter';
  // light thrown onto the banks
  for (let i = 0; i < room.hazards.length; i += 2) { const h = room.hazards[i]; drawGlow(c, h.x, h.y, 52, B.hazard, 0.2); }
  // moving hot spots on the surface, kept inside the pool
  if (room.poolClip) { c.save(); c.clip(room.poolClip); }
  for (const h of room.hazards) {
    const p = 0.5 + 0.5 * Math.sin(time * 1.8 + h.ph);
    drawGlow(c, h.x + Math.sin(time * 0.9 + h.ph) * 12, h.y + Math.cos(time * 0.7 + h.ph * 1.3) * 9, 26 + p * 12, B.hazardHot, 0.22 + p * 0.24);
    drawGlow(c, h.x - Math.cos(time * 0.5 + h.ph * 2) * 10, h.y + Math.sin(time * 0.6 + h.ph) * 8, 20, B.hazard, 0.3);
  }
  if (room.poolClip) c.restore();
  c.globalCompositeOperation = 'source-over';
}

export function addRoomLights(room, time) {
  for (const l of room.lights) {
    const f = 1 + Math.sin(time * 11 + l.ph) * l.flicker * 0.5 + Math.sin(time * 23.7 + l.ph * 2) * l.flicker * 0.5;
    light(l.x, l.y, l.r * (0.96 + 0.04 * f), l.color, l.i * f);
  }
  for (const d of room.doors) if (d.open) light(d.x, d.y + 10, 150, d.color || '#ffd9a0', 0.8);
}

const FIRE = [0, 0], FLIP_O = { sx: -1 };
export function drawProp(c, p, room, time) {
  const B = room.biome;
  if (p.kind === 'decor') { drawSprite(c, p.spr, p.frame, 2, p.x, p.y, p.flip ? FLIP_O : undefined); return; }
  if (p.kind === 'flora') {
    const f = floraImage(p.bid, p.v), P = FLORA[p.bid];
    c.fillStyle = 'rgba(0,0,0,0.3)'; c.beginPath(); c.ellipse(p.x, p.y + 1, 20, 7, 0, 0, TAU); c.fill();
    // the caps breathe light, each on its own beat (a halo behind them, so the caps keep their colour)
    // (softer below than in the Hearth: down there the foes should be the brightest things in the room)
    const k = FLORA_K, sx = p.flip ? -1 : 1, quiet = room.kind === 'hub' ? 1 : 0.5;
    c.globalCompositeOperation = 'lighter';
    for (let i = 0; i < f.caps.length; i++) { const [cx, cy, w] = f.caps[i]; drawGlow(c, p.x + cx * k * sx, p.y + cy * k, w * 3.4 * k, P.glow, (0.36 + 0.16 * Math.sin(time * 1.7 + p.ph + i * 1.9)) * quiet); }
    c.globalCompositeOperation = 'source-over';
    if (p.flip) { c.translate(p.x * 2, 0); c.scale(-1, 1); }
    if (p.fade < 0.99) c.globalAlpha = p.fade;      // see-through while it hides a fighter (drawGlow resets the alpha)
    c.drawImage(f.img, p.x - (FLORA_W / 2) * k, p.y - (FLORA_H - 4) * k, FLORA_W * k, FLORA_H * k);
    return;
  }
  if (p.kind === 'brazier' && spriteReady('brazier_' + B.id)) {
    const id = 'brazier_' + B.id;
    c.fillStyle = 'rgba(0,0,0,0.4)'; c.beginPath(); c.ellipse(p.x, p.y + 3, 15, 6.5, 0, 0, TAU); c.fill();
    drawSprite(c, id, 'a', 2, p.x, p.y);
    const a = spriteAnchor(id, 'fire', 'a', 2, FIRE) || [0, -24];
    const fx = p.x + a[0], fy = p.y + a[1];
    c.globalCompositeOperation = 'lighter';
    drawGlow(c, fx, fy - 11, 34, B.fireLight, 0.5);
    c.globalCompositeOperation = 'source-over';
    drawFlame(c, fx, fy + 1, 20, 30 + Math.sin(time * 7 + p.ph) * 3, time, B.fire, p.ph);
    return;
  }
  if (p.kind === 'urn' && spriteReady('urn_' + B.id)) {
    c.fillStyle = 'rgba(0,0,0,0.35)'; c.beginPath(); c.ellipse(p.x, p.y + 2, 11, 4.8, 0, 0, TAU); c.fill();
    drawSprite(c, 'urn_' + B.id, 'v' + p.v, 2, p.x, p.y, p.flip ? FLIP_O : undefined);
    return;
  }
  if (p.kind === 'brazier') {
    c.fillStyle = 'rgba(0,0,0,0.4)'; c.beginPath(); c.ellipse(p.x, p.y + 4, 14, 6, 0, 0, TAU); c.fill();
    // stand
    c.fillStyle = shade(B.wallFace, -0.3);
    c.beginPath(); c.moveTo(p.x - 9, p.y + 5); c.lineTo(p.x - 4, p.y - 14); c.lineTo(p.x + 4, p.y - 14); c.lineTo(p.x + 9, p.y + 5); c.closePath(); c.fill();
    // bowl
    c.fillStyle = shade(B.trim, -0.25);
    c.beginPath(); c.moveTo(p.x - 14, p.y - 22); c.quadraticCurveTo(p.x, p.y - 4, p.x + 14, p.y - 22); c.closePath(); c.fill();
    c.fillStyle = shade(B.trim, 0.15); c.fillRect(p.x - 15, p.y - 24, 30, 3.5);
    c.globalCompositeOperation = 'lighter';
    drawGlow(c, p.x, p.y - 34, 34, B.fireLight, 0.5);
    c.globalCompositeOperation = 'source-over';
    drawFlame(c, p.x, p.y - 23, 20, 30 + Math.sin(time * 7 + p.ph) * 3, time, B.fire, p.ph);
  } else if (p.kind === 'torch') {
    c.globalCompositeOperation = 'lighter';
    drawGlow(c, p.x, p.y - 12, 26, B.fireLight, 0.5);
    c.globalCompositeOperation = 'source-over';
    drawFlame(c, p.x, p.y - 2, 12, 20 + Math.sin(time * 8 + p.ph) * 2, time, B.fire, p.ph);
  } else if (p.kind === 'urn') {
    c.fillStyle = 'rgba(0,0,0,0.35)'; c.beginPath(); c.ellipse(p.x, p.y + 3, 10, 4.5, 0, 0, TAU); c.fill();
    const col = [shade(B.trim, -0.25), shade(B.banner, -0.1), shade(B.wallTop, -0.05)][p.v];
    const g = c.createLinearGradient(p.x - 9, 0, p.x + 9, 0);
    g.addColorStop(0, shade(col, 0.2)); g.addColorStop(1, shade(col, -0.4));
    c.fillStyle = g;
    c.beginPath();
    c.moveTo(p.x - 5, p.y - 20); c.bezierCurveTo(p.x - 14, p.y - 14, p.x - 11, p.y + 2, p.x - 5, p.y + 4);
    c.lineTo(p.x + 5, p.y + 4); c.bezierCurveTo(p.x + 11, p.y + 2, p.x + 14, p.y - 14, p.x + 5, p.y - 20); c.closePath(); c.fill();
    c.fillStyle = shade(col, 0.25); c.fillRect(p.x - 6.5, p.y - 23, 13, 3.5);
    c.strokeStyle = rgba(B.inlay, 0.6); c.lineWidth = 1.3;
    c.beginPath(); c.moveTo(p.x - 9, p.y - 9); c.quadraticCurveTo(p.x, p.y - 6, p.x + 9, p.y - 9); c.stroke();
  }
}

/** Light spilling from an open door across the floor. Ground transform. */
export function drawDoorGlow(c, d, time) {
  if (!d.open) return;
  const p = 0.5 + 0.5 * Math.sin(time * 3 + d.idx);
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, d.x, d.y + 22, 58, d.color || G.room.biome.fireLight, 0.34 + p * 0.08);
  c.globalCompositeOperation = 'source-over';
}

/** Door arch on the north wall, with its reward medallion. Sets its own transforms. */
export function drawDoor(c, d, room, time) {
  const B = room.biome;
  const w = 58, h = 86, x = d.x, yb = 0;
  applyFaceS(c, d.y);
  const arch = (ww, hh) => {
    c.beginPath();
    c.moveTo(x - ww / 2, yb); c.lineTo(x - ww / 2, yb - hh + ww / 2);
    c.arc(x, yb - hh + ww / 2, ww / 2, Math.PI, 0);
    c.lineTo(x + ww / 2, yb); c.closePath();
  };
  // frame
  c.fillStyle = shade(B.wallTop, d.open ? 0.12 : -0.1); arch(w + 16, h + 9); c.fill();
  c.fillStyle = shade(B.wallFace, -0.55); arch(w + 6, h + 3); c.fill();
  const col = d.color || B.fireLight;
  if (d.open) {
    const g = c.createLinearGradient(0, yb - h, 0, yb);
    g.addColorStop(0, shade(col, -0.75)); g.addColorStop(1, shade(col, -0.25));
    c.fillStyle = g; arch(w, h); c.fill();
    c.save(); arch(w, h); c.clip();
    c.globalCompositeOperation = 'lighter';
    const p = 0.5 + 0.5 * Math.sin(time * 3 + d.idx);
    drawGlow(c, x, yb - 8, 52 + p * 8, col, 0.75);
    drawGlow(c, x, yb - h * 0.5, 34, '#ffffff', 0.16 + p * 0.1);
    for (let i = 0; i < 5; i++) {
      const yy = yb - ((time * 34 + i * 19 + d.idx * 7) % h);
      drawGlow(c, x + Math.sin(time * 2 + i * 2.1) * w * 0.32, yy, 5, col, 0.8);
    }
    c.restore();
    c.globalCompositeOperation = 'source-over';
  } else {
    c.fillStyle = '#07040a'; arch(w, h); c.fill();
    // portcullis
    c.save(); arch(w, h); c.clip();
    c.strokeStyle = shade(B.wallTop, -0.35); c.lineWidth = 3.5;
    for (let i = -2; i <= 2; i++) { c.beginPath(); c.moveTo(x + i * 12, yb - h); c.lineTo(x + i * 12, yb); c.stroke(); }
    c.lineWidth = 2.5;
    for (let j = 1; j <= 4; j++) { c.beginPath(); c.moveTo(x - w / 2, yb - j * 19); c.lineTo(x + w / 2, yb - j * 19); c.stroke(); }
    c.restore();
  }
  // medallion with the reward icon, upright so it stays readable
  if (d.reward) {
    applyBillboard(c, d.x, d.y, (h + 21) * ISO_Z);
    const my = d.y + (d.open ? Math.sin(time * 2.4 + d.idx) * 2 : 0);
    c.fillStyle = B.wallDark; c.beginPath(); c.arc(x, my, 19, 0, TAU); c.fill();
    c.strokeStyle = d.open ? col : shade(B.wallTop, -0.2); c.lineWidth = 2.5; c.beginPath(); c.arc(x, my, 18, 0, TAU); c.stroke();
    if (d.open) { c.globalCompositeOperation = 'lighter'; drawGlow(c, x, my, 34, col, 0.45); c.globalCompositeOperation = 'source-over'; }
    drawIcon(c, d.reward.icon, x, my, 27, { color: d.reward.iconColor, glow: false, alpha: d.open ? 1 : 0.55 });
    if (d.reward.elite) {
      c.fillStyle = B.wallDark; c.beginPath(); c.arc(x + 17, my - 14, 10, 0, TAU); c.fill();
      drawIcon(c, 'skull', x + 17, my - 14, 15, { glow: false });
    } else if (d.reward.twist) {
      c.fillStyle = B.wallDark; c.beginPath(); c.arc(x + 17, my - 14, 11, 0, TAU); c.fill();
      drawIcon(c, d.reward.twist, x + 17, my - 14, 18, { glow: false });
    }
  }
}
