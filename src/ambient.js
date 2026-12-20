// Ambient life. Candle folk live in the Last Hearth: they wander, sit by the pyre, wave and chatter. Rats and
// moths share every room with you, the Hearth and the realms alike: rats scurry off when you come near, moths
// flutter round the lights, and either goes splat if you catch it with a blow or a dash. None of it fights back,
// blocks shots or counts as a foe. Drawn through main.js's depth list; speech bubbles after the lighting.
import { G, T } from './state.js';
import { TAU, rand, randInt, chance, pick, clamp, dist, mix } from './util.js';
import { drawSprite, spriteReady, spriteAnchor, hasFrame, dirIndex } from './sprites.js';
import { drawFlame, drawGlow, shadow, isoX, isoY, floatText, up, particle, P_GLOW, roundRect } from './gfx.js';
import { randomFloorPoint, resolveCircle, tileAt, FLOOR } from './world.js';
import { goreKill } from './gore.js';
import { audio } from './audio.js';

export const ambient = [];
export function clearAmbient() { ambient.length = 0; }

// --------------------------------------------------------------------------------------- looks
const WAX = ['#ffffff', '#ffc0cc', '#a8eac4', '#aaccff', '#d4b4ff', '#ffe070', '#ffbe90', '#ff9a86', '#a098b0', '#f4e2c0'];
const FIRE = [
  ['#ff5a1a', '#ffb347', '#fff3c4'], ['#ff5a1a', '#ffb347', '#fff3c4'], ['#ff5a1a', '#ffb347', '#fff3c4'],
  ['#2a6aff', '#6ab0ff', '#e8f4ff'], ['#2aa040', '#8aff8a', '#efffe8'], ['#c02a8a', '#ff7ad8', '#ffe8f8'],
];
// rats and moths take a colour from the realm they live in
const CRITTER_TINT = {
  hub: ['#8a7a76', '#e8d8b8'], vaults: ['#6a5a58', '#ffb070'], choir: ['#7a8a96', '#bff6ee'], court: ['#6a5a7a', '#e0c8ff'],
  warrens: ['#8a7a5a', '#fff0b0'], gloam: ['#5a6a4a', '#d8ff8a'], rime: ['#9aaabb', '#e8f8ff'],
  dunes: ['#a08a6a', '#ffd8a0'], maw: ['#7a4a50', '#ffb0c0'], lightless: ['#4a4a5a', '#d8d8ff'],
};

// --------------------------------------------------------------------------------------- what they say
const CHAT = [
  'Mind the drips, dear.', 'Lovely night. It\u2019s always night.', 'Bring back a nice ember?', 'Don\u2019t let the pyre go out!',
  'I hear the King snores.', 'My wick\u2019s been itchy.', 'Mother Soot makes good soup.', 'Stay lit, little one.',
  'I used to be taller.', 'Don\u2019t track gore in here.', 'Mind the rats. They nibble.', 'Smells like scorched hero.',
  'Got a spare match?', 'Are you new? You look new.', 'Ooh, a hero!', 'Melt them for us!', 'Who left this hoof here?',
];
const CHAT_ROOM = {
  hearth: ['Warm, warm, warm.', 'Mmm, crackly.', 'Shove over, it\u2019s my spot.'],
  forge: ['Hit it harder!', 'Ilsa\u2019s hammering again.', 'Ooh, sparks!'],
  sanctum: ['*mumbles a prayer*', 'So shiny.', 'Don\u2019t touch the glass.'],
  archive: ['Shhh!', 'Quiet in the Archive.', 'This one\u2019s about you!'],
};
const HIT = ['Oi!', 'Rude!', 'My wick!', 'Hey!', 'Ow!', 'Watch it!', 'Wax abuse!'];
const WAVE = ['Hi!', 'Hello, Wick!', 'Yoo-hoo!', 'Good luck!'];
function chatLine() {
  const m = G.meta, extra = [];
  if (m.circle >= 1) extra.push('Is it true? Circle Two?', 'The Guttering. Brr.');
  if (m.circle >= 2) extra.push('The Deep! You\u2019re mad.', 'Bring us back the First Flame?');
  if (m.lastResult === 'death') extra.push('Back again? Melty.', 'You looked worse last time.');
  if (m.lastResult === 'win') extra.push('A hero! A real one!', 'Sign my wick?');
  const pool = CHAT.concat(CHAT_ROOM[G.room && G.room.hub] || [], extra, extra);
  return pick(pool);
}

// --------------------------------------------------------------------------------------- spawning
let bubbleCd = 0;
function say(f, text, dur = 2.8) { f.bubble = text; f.bubbleT = dur; f.talkT = Math.min(dur, 1.2); }

/** A candle person. o: { x, y, sit, spr, still } */
export function addFolk(x, y, o = {}) {
  const spr = o.spr || (chance(0.62) ? 'candlekin' : 'taper');
  const f = {
    kind: 'folk', spr, x, y, r: 9, vx: 0, vy: 0, face: rand(TAU), dir: 2, home: { x, y },
    wax: pick(WAX), fire: pick(FIRE), scale: rand(0.9, 1.08),
    state: o.sit ? 'sit' : 'idle', sit: !!o.sit, still: !!o.still, t: rand(0.5, 3), tx: x, ty: y, walkT: 0,
    bubble: null, bubbleT: 0, talkT: 0, hop: 0, hurtT: 0, waveT: 0, nearCd: rand(1, 4), ph: rand(TAU), stuck: 0,
    draw: drawFolk,
  };
  ambient.push(f);
  return f;
}
export function addRat(x, y) {
  const B = G.room.biome.id, tint = (CRITTER_TINT[B] || CRITTER_TINT.hub)[0];
  ambient.push({ kind: 'rat', spr: 'rat', x, y, r: 7, face: rand(TAU), dir: 2, tint, state: 'idle', t: rand(0.4, 2), fleeT: 0, tx: x, ty: y, ph: rand(TAU), walkT: 0, draw: drawRat });
}
export function addMoth(x, y) {
  const B = G.room.biome.id, tint = (CRITTER_TINT[B] || CRITTER_TINT.hub)[1];
  ambient.push({ kind: 'moth', spr: 'moth', x, y, hx: x, hy: y, z: rand(26, 54), r: 6, face: 0, dir: 2, tint, ph: rand(TAU), orbit: rand(26, 60), spin: rand(0.8, 1.6) * (chance(0.5) ? 1 : -1), scatter: 0, draw: drawMoth });
}

/** A few rats and moths for a room of a descent (or the Hearth). Moths gather at the room's lights. */
export function spawnCritters(room, nRats, nMoths) {
  const pl = G.player;
  for (let i = 0; i < nRats; i++) {
    const q = randomFloorPoint(room, (x, y) => !pl || dist(x, y, pl.x, pl.y) > 160);
    addRat(q.x, q.y);
  }
  const lights = room.lights.filter((l) => l.r >= 150);
  for (let i = 0; i < nMoths; i++) {
    const l = lights.length ? pick(lights) : randomFloorPoint(room);
    addMoth(l.x + rand(-20, 20), l.y + rand(-20, 20));
  }
}

// --------------------------------------------------------------------------------------- update
const onFloor = (x, y) => tileAt(G.room, x, y) === FLOOR;
const busyNear = (x, y) => G.interactables.some((it) => !it.disabled && it.r > 0 && Math.hypot(it.x - x, it.y - y) < 46);

export function updateAmbient(dt) {
  if (!ambient.length) return;
  const p = G.player, room = G.room;
  bubbleCd -= dt;
  const dashing = p && !p.dead && p.state === 'dash';
  for (const a of ambient) {
    if (a.dead) continue;
    if (a.kind === 'folk') updateFolk(a, dt, p, room, dashing);
    else if (a.kind === 'rat') updateRat(a, dt, p, room, dashing);
    else updateMoth(a, dt, p, dashing);
  }
  let w = 0;
  for (let i = 0; i < ambient.length; i++) if (!ambient[i].dead) ambient[w++] = ambient[i];
  ambient.length = w;
}

function updateFolk(f, dt, p, room, dashing) {
  f.t -= dt; f.bubbleT -= dt; f.talkT -= dt; f.hurtT -= dt; f.waveT -= dt; f.nearCd -= dt;
  f.hop = Math.max(0, f.hop - dt * 3);
  const dp = p ? dist(f.x, f.y, p.x, p.y) : 1e9;
  // bumped by a dash
  if (dashing && dp < f.r + p.r + 4 && f.hurtT < 0) bump(f, Math.atan2(f.y - p.y, f.x - p.x));
  // greet Wick when they come close
  if (p && !p.dead && dp < 92 && f.nearCd < 0 && bubbleCd < 0 && f.hurtT < 0) {
    f.nearCd = rand(9, 16); bubbleCd = rand(1.6, 2.6);
    f.face = Math.atan2(p.y - f.y, p.x - f.x);
    if (chance(0.4)) { f.waveT = 1.1; say(f, pick(WAVE), 1.8); } else say(f, chatLine());
  }
  // now and then, someone says something to nobody in particular
  if (bubbleCd < 0 && chance(dt * 0.05)) { bubbleCd = rand(3, 5); say(f, chatLine()); }
  if (f.sit) { f.state = f.hurtT > 0 ? 'hit' : f.talkT > 0 ? 'talk' : 'sit'; return; }
  if (f.hurtT > 0) { f.state = 'hit'; moveBy(f, f.vx * dt, f.vy * dt, room); f.vx *= Math.exp(-6 * dt); f.vy *= Math.exp(-6 * dt); return; }
  if (f.waveT > 0) { f.state = 'wave'; return; }
  if (f.talkT > 0 && f.state !== 'walk') { f.state = 'talk'; return; }
  if (f.state === 'walk') {
    const dx = f.tx - f.x, dy = f.ty - f.y, d = Math.hypot(dx, dy);
    if (d < 6 || f.t < 0) { f.state = 'idle'; f.t = rand(1.5, 5); return; }
    // step aside rather than walk through Wick
    let ax = dx / d, ay = dy / d;
    if (p && dp < 40) { const k = Math.atan2(f.y - p.y, f.x - p.x); ax += Math.cos(k) * 1.4; ay += Math.sin(k) * 1.4; const n = Math.hypot(ax, ay) || 1; ax /= n; ay /= n; }
    const sp = (f.spr === 'taper' ? 34 : 40) * dt;
    const ox = f.x, oy = f.y;
    moveBy(f, ax * sp, ay * sp, room);
    f.face = Math.atan2(ay, ax); f.walkT += dt;
    if (Math.hypot(f.x - ox, f.y - oy) < sp * 0.3) { f.stuck += dt; if (f.stuck > 0.7) { f.stuck = 0; f.state = 'idle'; f.t = rand(0.5, 1.5); } } else f.stuck = 0;
    return;
  }
  f.state = 'idle';
  if (f.t < 0 && !f.still) {
    // somewhere nearby on open floor, not on top of a station
    const q = randomFloorPoint(room, (x, y) => dist(x, y, f.home.x, f.home.y) < T * 5 && dist(x, y, f.x, f.y) > T * 1.2 && !busyNear(x, y));
    f.tx = q.x; f.ty = q.y; f.state = 'walk'; f.t = 9;
  } else if (f.t < 0) f.t = rand(2, 5);
}

function bump(f, ang) {
  f.hurtT = 0.55; f.hop = 1; f.vx = Math.cos(ang) * 120; f.vy = Math.sin(ang) * 120;
  say(f, pick(HIT), 1.5); bubbleCd = 1;
  audio.sfx('pop', { volume: 0.35, pitch: rand(1.6, 1.9) });
}

function moveBy(a, dx, dy, room) {
  a.x += dx; a.y += dy;
  resolveCircle(room, a, a.r);
}

function updateRat(a, dt, p, room, dashing) {
  a.t -= dt; a.fleeT -= dt;
  const dp = p && !p.dead ? dist(a.x, a.y, p.x, p.y) : 1e9;
  if (dashing && dp < a.r + p.r + 6) { splat(a, Math.atan2(a.y - p.y, a.x - p.x)); return; }
  if (dp < 105 && a.fleeT < -0.3) {
    // bolt away from Wick, with a little zig
    const k = Math.atan2(a.y - p.y, a.x - p.x) + rand(-0.7, 0.7);
    let best = null;
    for (let i = 0; i < 6 && !best; i++) {
      const kk = k + (i ? rand(-1.6, 1.6) : 0), tx = a.x + Math.cos(kk) * rand(90, 150), ty = a.y + Math.sin(kk) * rand(90, 150);
      if (onFloor(tx, ty)) best = { x: tx, y: ty };
    }
    if (best) { a.tx = best.x; a.ty = best.y; a.fleeT = 0.9; a.state = 'walk'; if (chance(0.25)) floatText(...up(a.x, a.y, 16), 'squeak!', '#ffe8d0', 11, { dur: 0.6, vy: -40 }); }
  }
  if (a.state === 'walk') {
    const dx = a.tx - a.x, dy = a.ty - a.y, d = Math.hypot(dx, dy);
    const sp = (a.fleeT > 0 ? 185 : 42) * dt;
    if (d < 5 || a.t < -6) { a.state = 'idle'; a.t = rand(0.6, 2.4); return; }
    const ox = a.x, oy = a.y;
    moveBy(a, (dx / d) * Math.min(sp, d), (dy / d) * Math.min(sp, d), room);
    a.face = Math.atan2(dy, dx); a.walkT += dt * (a.fleeT > 0 ? 3 : 1);
    if (Math.hypot(a.x - ox, a.y - oy) < sp * 0.2) { a.state = 'idle'; a.t = rand(0.3, 1); }
    return;
  }
  if (a.t < 0) {
    const q = randomFloorPoint(room, (x, y) => dist(x, y, a.x, a.y) < T * 3);
    a.tx = q.x; a.ty = q.y; a.state = 'walk'; a.t = 0;
  }
}

function updateMoth(a, dt, p, dashing) {
  a.ph += dt * a.spin;
  const dp = p && !p.dead ? dist(a.x, a.y, p.x, p.y) : 1e9;
  if (dashing && dp < 22) { splat(a, Math.atan2(a.y - p.y, a.x - p.x)); return; }
  if (dp < 50 && a.scatter <= 0) a.scatter = 1.4;
  a.scatter -= dt;
  const R = a.orbit * (a.scatter > 0 ? 2.2 : 1) * (1 + 0.25 * Math.sin(a.ph * 1.7));
  const tx = a.hx + Math.cos(a.ph) * R, ty = a.hy + Math.sin(a.ph) * R * 0.7;
  const k = 1 - Math.exp(-(a.scatter > 0 ? 6 : 2.5) * dt);
  const ox = a.x, oy = a.y;
  a.x += (tx - a.x) * k; a.y += (ty - a.y) * k;
  a.face = Math.atan2(a.y - oy, a.x - ox);
  a.z = 40 + Math.sin(a.ph * 2.3) * 12;
}

function splat(a, ang) {
  a.dead = true;
  const rat = a.kind === 'rat';
  goreKill({ type: a.kind, x: a.x, y: a.y, r: rat ? 9 : 7, hp: -1, maxHp: 4, minion: true, flying: !rat, color: '#ff3a3a', bodyColor: a.tint }, { angle: ang });
  if (chance(0.6)) floatText(...up(a.x, a.y, rat ? 18 : a.z), rat ? pick(['squish!', 'SQUEAK!', 'eep!']) : pick(['poof!', 'flutt-splat!']), rat ? '#ffd0c0' : '#fff0c8', 13, { dur: 0.8, vy: -60 });
  if (!rat) for (let i = 0; i < 6; i++) particle(P_GLOW, ...up(a.x, a.y, a.z), rand(-60, 60), rand(-60, 20), rand(0.5, 1), rand(1.5, 3), a.tint, { drag: 2, g: 40, a: 0.8, iso: true });
}

/**
 * Something struck the ground at (x, y) with radius r (a swing, a shot, a blast): critters there go splat and
 * folk there get a fright. Called from breakProps, which every player blow already calls.
 */
export function hitAmbient(x, y, r) {
  for (const a of ambient) {
    if (a.dead) continue;
    const d = dist(x, y, a.x, a.y);
    if (d > r + a.r) continue;
    const ang = Math.atan2(a.y - y, a.x - x);
    if (a.kind === 'folk') { if (a.hurtT < 0) bump(a, ang); }
    else splat(a, ang);
  }
}

// --------------------------------------------------------------------------------------- drawing
const SO = { scale: 1, tint: null, tintA: 0, sx: 1, sy: 1, mul: null }, AN = [0, 0];
function frameOf(a) {
  const id = a.spr;
  const s = a.state;
  if (s === 'walk') { const n = ((a.walkT * (a.kind === 'rat' ? 7 : 6)) | 0) % 4; return 'walk' + n; }
  if (hasFrame(id, s)) return s;
  return 'idle';
}

function drawFolk(c, f, t) {
  const hop = Math.sin(f.hop * Math.PI) * 9;
  shadow(c, f.x, f.y + 1, 10 * f.scale, 4, 0.35);
  f.dir = dirIndex(f.face, f.dir);
  const tall = f.spr === 'taper';
  const y = f.y - hop;
  if (spriteReady(f.spr)) {
    const fr = frameOf(f);
    SO.scale = f.scale; SO.mul = f.wax; SO.tint = null; SO.tintA = 0;
    SO.sx = 1; SO.sy = f.state === 'idle' ? 1 + Math.sin(t * 2.2 + f.ph) * 0.02 : 1;
    drawSprite(c, f.spr, fr, f.dir, f.x, y, SO);
    const a = spriteAnchor(f.spr, 'flame', fr, f.dir, AN);
    if (a) flame(c, f.x + a[0] * f.scale, y + a[1] * f.scale, f, t);
    return;
  }
  // until the sheet loads: a little candle with a face
  const h = (tall ? 36 : 24) * f.scale, w = (tall ? 10 : 16) * f.scale;
  const sq = f.state === 'walk' ? Math.abs(Math.sin(f.walkT * 10)) * 1.5 : f.state === 'sit' ? -4 : 0;
  c.fillStyle = f.wax; c.strokeStyle = '#1a0a10'; c.lineWidth = 1.4;
  roundRect(c, f.x - w / 2, y - h - sq, w, h + sq, Math.min(w * 0.45, 5)); c.fill(); c.stroke();
  c.fillStyle = 'rgba(255,255,255,0.35)'; c.fillRect(f.x - w / 2 + 2, y - h - sq + 4, 2, h * 0.6);
  c.fillStyle = '#1a0a10';
  const ey = y - h * (tall ? 0.72 : 0.62) - sq, lk = Math.cos(f.face) * 2;
  c.beginPath(); c.arc(f.x - 3 + lk, ey, 1.4, 0, TAU); c.arc(f.x + 3 + lk, ey, 1.4, 0, TAU); c.fill();
  if (f.talkT > 0 || f.state === 'hit') { c.beginPath(); c.ellipse(f.x + lk, ey + 4, 1.6, 1.4 + Math.abs(Math.sin(t * 14)), 0, 0, TAU); c.fill(); }
  if (f.state === 'wave') { c.strokeStyle = f.wax; c.lineWidth = 3; c.beginPath(); c.moveTo(f.x + w / 2, y - h * 0.5); c.lineTo(f.x + w / 2 + 6, y - h * 0.85 + Math.sin(t * 16) * 3); c.stroke(); }
  c.strokeStyle = '#2a1a14'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(f.x, y - h - sq); c.lineTo(f.x, y - h - sq - 4); c.stroke();
  flame(c, f.x, y - h - sq - 3, f, t);
}
function flame(c, x, y, f, t) {
  const s = f.state === 'hit' ? 1.5 : 1;
  drawFlame(c, x, y + 1, 5 * s, 9 * s, t + f.ph, f.fire, f.ph);
  c.globalCompositeOperation = 'lighter'; drawGlow(c, x, y - 3, 12, f.fire[1], 0.5); c.globalCompositeOperation = 'source-over';
}

function drawRat(c, a, t) {
  shadow(c, a.x, a.y + 1, 7, 3, 0.3);
  a.dir = dirIndex(a.face, a.dir);
  if (spriteReady('rat')) {
    SO.mul = a.mul || (a.mul = mix(a.tint, '#ffffff', 0.35)); SO.scale = 1; SO.tint = null; SO.tintA = 0; SO.sx = 1; SO.sy = 1;
    drawSprite(c, 'rat', frameOf(a), a.dir, a.x, a.y, SO);
    return;
  }
  const s = Math.cos(a.face) + Math.sin(a.face) >= 0 ? 1 : -1;   // facing screen right or left
  const bob = a.state === 'walk' ? Math.abs(Math.sin(a.walkT * 18)) * 1.5 : 0;
  c.strokeStyle = '#1a0a10'; c.lineWidth = 1.2;
  c.beginPath(); c.moveTo(a.x - s * 6, a.y - 3); c.quadraticCurveTo(a.x - s * 14, a.y - 2 + Math.sin(t * 6 + a.ph) * 3, a.x - s * 17, a.y - 8); c.stroke();
  c.fillStyle = a.tint; c.beginPath(); c.ellipse(a.x, a.y - 5 - bob, 8, 5, 0, 0, TAU); c.fill(); c.stroke();
  c.beginPath(); c.arc(a.x + s * 6, a.y - 8 - bob, 3.4, 0, TAU); c.fill(); c.stroke();
  c.fillStyle = '#ffb0b0'; c.beginPath(); c.arc(a.x + s * 4, a.y - 12 - bob, 2.4, 0, TAU); c.fill(); c.stroke();
  c.fillStyle = '#1a0a10'; c.beginPath(); c.arc(a.x + s * 8, a.y - 9 - bob, 1, 0, TAU); c.fill();
}

function drawMoth(c, a, t) {
  shadow(c, a.x, a.y, 4, 1.8, 0.18);
  const y = a.y - a.z;
  a.dir = dirIndex(a.face, a.dir);
  if (spriteReady('moth')) {
    const fr = hasFrame('moth', 'fly0') ? 'fly' + (((t * 18 + a.ph * 3) | 0) % 4) : 'idle';
    SO.mul = null; SO.scale = 0.9; SO.tint = a.tint; SO.tintA = 0.3; SO.sx = 1; SO.sy = 1;
    drawSprite(c, 'moth', fr, a.dir, a.x, y + 11, SO);
  } else {
    const flap = Math.abs(Math.sin(t * 22 + a.ph));
    c.fillStyle = a.tint; c.strokeStyle = '#1a0a10'; c.lineWidth = 0.9;
    c.beginPath(); c.ellipse(a.x - 4, y - 2, 4.5, 2 + flap * 3, -0.5, 0, TAU); c.fill(); c.stroke();
    c.beginPath(); c.ellipse(a.x + 4, y - 2, 4.5, 2 + flap * 3, 0.5, 0, TAU); c.fill(); c.stroke();
    c.fillStyle = '#5a4a3a'; c.beginPath(); c.ellipse(a.x, y, 1.6, 3.6, 0, 0, TAU); c.fill();
  }
  c.globalCompositeOperation = 'lighter'; drawGlow(c, a.x, y, 9, a.tint, 0.25); c.globalCompositeOperation = 'source-over';
}

/** Speech bubbles, drawn after the lighting so they stay readable. Camera transform. */
export function drawAmbientBubbles(c) {
  let set = false;
  for (const f of ambient) {
    if (f.kind !== 'folk' || f.dead || !f.bubble || f.bubbleT <= 0) continue;
    if (!set) { set = true; c.font = "700 11px 'Alegreya Sans', sans-serif"; c.textAlign = 'center'; c.textBaseline = 'middle'; }
    const tall = f.spr === 'taper';
    const x = isoX(f.x, f.y), y = isoY(f.x, f.y) - (tall ? 62 : 48) * f.scale - Math.sin(f.hop * Math.PI) * 9;
    const a = clamp(f.bubbleT / 0.25, 0, 1) * clamp((3 - f.bubbleT) / 0.15 + 0.2, 0, 1);
    const w = c.measureText(f.bubble).width + 14, h = 18;
    c.globalAlpha = a * 0.92;
    c.fillStyle = '#fff6e4'; c.strokeStyle = '#1a0a10'; c.lineWidth = 1.5;
    roundRect(c, x - w / 2, y - h, w, h, 8); c.fill(); c.stroke();
    c.beginPath(); c.moveTo(x - 4, y - 0.5); c.lineTo(x, y + 6); c.lineTo(x + 4, y - 0.5); c.closePath(); c.fill();
    c.beginPath(); c.moveTo(x - 4, y); c.lineTo(x, y + 6); c.lineTo(x + 4, y); c.stroke();
    c.globalAlpha = a; c.fillStyle = '#2a1420'; c.fillText(f.bubble, x, y - h / 2 + 0.5);
  }
  c.globalAlpha = 1;
}
