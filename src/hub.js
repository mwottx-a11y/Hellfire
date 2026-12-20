// The Last Hearth between descents: four rooms joined by doors and causeways (see HUB_ROOMS in world.js),
// the stations in each, the Hall of Guardians, and the candle folk who live here.
import { G, T } from './state.js';
import { TAU, rand, dist } from './util.js';
import { snapCamera, clearParticles, drawGlow, drawFlame, shadow } from './gfx.js';
import { makeRoom, HUB_ROOMS, HALL_PLINTHS, hubPos, randomFloorPoint } from './world.js';
import { createPlayer } from './player.js';
import { clearCombat, later } from './combat.js';
import { spawnEnemy } from './enemies.js';
import { BOSSES } from './bosses.js';
import { UPGRADES, nextCost, MEMENTOS } from './meta.js';
import { drawPyre, drawReliquary, drawKeeper, drawIlsa, drawOndine, drawForge, drawLectern, drawOathstone, drawShrine } from './props.js';
import { drawSprite, spriteReady, spriteMeta, loadSprites, releaseSprites } from './sprites.js';
import { flag, hasNewTalk, talkTo, prologue } from './story.js';
import { anyOathReady } from './oaths.js';
import { CIRCLES, BOSS_IDS, circlesOpen, residentCircle, gateCircle, isResident } from './circles.js';
import { audio } from './audio.js';
import { clearGore } from './gore.js';
import { ui } from './ui.js';
import { resetHeld } from './input.js';
import { clearAmbient, addFolk, spawnCritters } from './ambient.js';
import { transition } from './run.js';

// --------------------------------------------------------------------------------------- alerts
// what wants attention in each station, so a door can show it for the rooms behind it
const ALERT = {
  keeper: () => hasNewTalk('keeper'),
  ilsa: () => flag('ilsa') && hasNewTalk('ilsa'),
  ondine: () => flag('ondine') && hasNewTalk('ondine'),
  chronicle: () => (G.meta.story.newMem || 0) > 0,
  oath: () => anyOathReady(),
  shrine: () => G.meta.mementos.length > (G.meta.story.mementoSeen || 1),
};
function roomAlert(id) {
  const R = HUB_ROOMS[id];
  return Object.keys(R.spots).some((k) => ALERT[k] && ALERT[k]()) || R.doors.some((d) => d.to !== 'gate' && roomAlert(d.to));
}
const DOOR = {
  gate: { title: 'The Gate Below', icon: 'boss', color: '#ffb35a' },
  sanctum: { title: 'The Sanctum', icon: 'soulglass', color: '#b89cff' },
  forge: { title: 'The Forge', icon: 'forge', color: '#ff8a3a' },
  archive: { title: 'The Archive', icon: 'book', color: '#7ff0e8' },
};
const backName = (id) => HUB_ROOMS[id].name.replace('The ', 'the ');

/** Damage per second dealt to the training dummies over the last few seconds (0 when idle). */
function yardDps() {
  const y = G.yard;
  if (!y || !y.log.length) return 0;
  const now = G.time;
  while (y.log.length && now - y.log[0][0] > 4) y.log.shift();
  if (!y.log.length) return 0;
  const span = Math.max(1, now - y.log[0][0]);
  return Math.round(y.log.reduce((a, b) => a + b[1], 0) / span);
}

// --------------------------------------------------------------------------------------- entering
export function enterHub(reason) {
  G.mode = 'hub';
  G.run = null; G.boss = null; G.uiOpen = false; G.paused = false;
  residentCircle(gateCircle(), false);     // the Guardians' sheets go; the props of the Circle at the Gate stay
  buildHubRoom('hearth', null);
  audio.music('hub'); audio.setIntensity(0);
  ui.showHud(true);
  ui.updateHud();
  if (reason === 'boot') later(0.5, () => prologue(() => { if (hasNewTalk('keeper') && !G.meta.story.seen.k_intro) later(0.4, () => ui.toast('Speak with Mother Soot', 'She tends the pyre')); }));
  else if (reason === 'abandon') {
    // nudge toward the meta loop when something is affordable
    const can = UPGRADES.some((u) => { const c = nextCost(u.id); return c !== null && G.meta.glass >= c; });
    if (can) later(1.0, () => ui.toast('You have soulglass to spend', 'The Reliquary waits in the Sanctum', 3600));
  }
}

function goHub(id, from) {
  audio.sfx('door', { volume: 0.5, pitch: 1.25 });
  transition(() => { buildHubRoom(id, from); ui.updateHud(); }, 0.55);
}

/** Build one room of the Hearth. from: the room Wick walked in from (null when waking by the pyre). */
function buildHubRoom(id, from) {
  const R = HUB_ROOMS[id];
  clearCombat(); clearParticles(); clearGore(); clearAmbient(); G.interactables.length = 0;
  resetHeld();
  const room = makeRoom({ biome: 'hub', kind: 'hub', hub: id, shape: R.shape, seed: R.seed, doorAt: R.doors.map((d) => d.at), back: !!R.back });
  G.room = room; G.hubRoom = id;
  const add = (o) => { G.interactables.push(o); return o; };
  room.doors.forEach((d, i) => {
    const to = R.doors[i].to, L = DOOR[to];
    d.hubTo = to; d.open = true; d.armed = false; d.color = L.color; d.reward = { icon: L.icon, iconColor: L.color };
    add({ kind: 'doorlabel', x: d.x, y: d.y, r: 0, disabled: true, title: L.title, titleY: 134, alert: to === 'gate' ? null : () => roomAlert(to) });
  });
  if (room.back) {
    add({ kind: 'doorlabel', x: room.back.x, y: room.back.y, r: 0, disabled: true, title: 'To ' + backName(R.back), titleY: 34 });
    room.lights.push({ x: room.back.x, y: room.back.y, r: 150, color: '#ffb35a', i: 0.75, flicker: 0.08, ph: 1 });
  }
  // where Wick appears: by the pyre, at the foot of the door from the room behind, or at the top of the causeway
  let px = room.spawn.x, py = room.spawn.y - 8, aim = -Math.PI / 2;
  const via = from && room.doors.find((d) => d.hubTo === from);
  if (via) { px = via.x; py = via.y + 70; aim = Math.PI / 2; }
  else if (id === 'hearth') { px = room.cx; py = room.cy + 78; }
  const p = createPlayer(px, py);
  p.aim = aim; p.moveAng = aim;
  snapCamera(p.x, p.y);
  for (const k of Object.keys(R.spots)) if (STATION[k]) STATION[k](room, hubPos(room, k), add);
  populate(room, id);
}

// --------------------------------------------------------------------------------------- stations
const solid = (room, x, y, r) => room.props.push({ kind: 'collider', x, y, r, solid: true, sortY: -1e9 });
const STATION = {
  pyre(room, q, add) {
    add({ kind: 'pyre', x: q.x, y: q.y, r: 0, disabled: true, draw: drawPyre, sortY: q.y + 8 });
    solid(room, q.x, q.y, 30);
  },
  keeper(room, q, add) {
    add({ kind: 'keeper', x: q.x, y: q.y, r: 54, ring: 22, label: 'Talk', title: 'Mother Soot', titleY: 58, draw: drawKeeper, sortY: q.y, alert: ALERT.keeper, use() { talkTo('keeper'); } });
    solid(room, q.x, q.y - 4, 12);
  },
  reliquary(room, q, add) {
    add({ kind: 'reliquary', x: q.x, y: q.y, r: 62, ring: 34, label: 'Reliquary', title: 'Reliquary', titleY: 92, draw: drawReliquary, sortY: q.y, use() { ui.reliquary(); } });
    solid(room, q.x, q.y - 2, 22);
  },
  // the forge (weapons), lit once Ilsa is free
  forge(room, q, add) {
    const lit = flag('ilsa');
    add({ kind: 'armory', x: q.x, y: q.y, r: 74, ring: 42, label: lit ? 'Forge' : 'Armory', title: lit ? 'The Forge' : 'Armory', titleY: 98, lit, draw: drawForge, sortY: q.y + 18, use() { ui.armory(); } });
    solid(room, q.x - 6, q.y + 6, 36);
  },
  ilsa(room, q, add) {
    if (!flag('ilsa')) return;
    add({ kind: 'ilsa', x: q.x, y: q.y, r: 52, ring: 22, label: 'Talk', title: 'Ilsa', titleY: 66, draw: drawIlsa, sortY: q.y, alert: ALERT.ilsa, use() { talkTo('ilsa'); } });
    solid(room, q.x, q.y - 4, 13);
  },
  // three dummies that can't die and a running damage-per-second tally
  yard(room, q, add) {
    G.yard = { log: [] };
    add({ kind: 'yard', x: q.x, y: q.y, r: 0, disabled: true, titleY: 76, get title() { const d = yardDps(); return d ? `Training Yard · ${d} DPS` : 'Training Yard'; } });
    for (const [dx, dy] of [[-0.95, -0.85], [1.05, -0.35], [-0.2, 1.05]]) {
      const d = spawnEnemy('dummy', q.x + dx * T, q.y + dy * T, { delay: 0 });
      d.dummy = true; d.facing = Math.PI * 0.75;
      solid(room, d.x, d.y, 13);
    }
  },
  chronicle(room, q, add) {
    add({ kind: 'chronicle', x: q.x, y: q.y, r: 56, ring: 26, label: 'Chronicle', title: 'Chronicle', titleY: 72, lit: flag('ondine'), draw: drawLectern, sortY: q.y, alert: ALERT.chronicle, use() { ui.chronicle(); } });
    solid(room, q.x, q.y - 2, 16);
  },
  ondine(room, q, add) {
    if (!flag('ondine')) return;
    add({ kind: 'ondine', x: q.x, y: q.y, r: 50, ring: 22, label: 'Talk', title: 'Ondine', titleY: 64, draw: drawOndine, sortY: q.y, alert: ALERT.ondine, use() { talkTo('ondine'); } });
    solid(room, q.x, q.y - 4, 12);
  },
  oath(room, q, add) {
    add({ kind: 'oath', x: q.x, y: q.y, r: 56, ring: 28, label: 'Oathstone', title: 'Oathstone', titleY: 80, draw: drawOathstone, sortY: q.y, alert: ALERT.oath, use() { ui.oaths(); } });
    solid(room, q.x, q.y - 2, 17);
  },
  shrine(room, q, add) {
    add({ kind: 'shrine', x: q.x, y: q.y, r: 60, ring: 30, label: 'Mementos', title: 'Shrine', titleY: 76, draw: drawShrine, sortY: q.y, memento: () => MEMENTOS[G.meta.memento], alert: ALERT.shrine, use() { ui.shrine(); } });
    solid(room, q.x, q.y - 4, 26);
  },
  // the Hall of Guardians: a plinth for each of the nine, a stone likeness on it once that Guardian has fallen
  hall(room, q, add) {
    carveStatues();
    const kills = G.meta.stats.bossKills;
    const slain = BOSS_IDS.filter((b) => kills[b] > 0).length;
    add({ kind: 'hall', x: q.x + T * 0.4, y: q.y + T * 2.7, r: 0, disabled: true, titleY: 6, title: `Hall of Guardians · ${slain} / 9` });
    BOSS_IDS.forEach((id, i) => {
      const [dx, dy] = HALL_PLINTHS[i], x = q.x + dx * T, y = q.y + dy * T;
      const circle = (i / 3) | 0, k = kills[id] || 0, open = circle < circlesOpen();
      const it = add({
        kind: 'statue', boss: id, circle, k, open, x, y, r: 0, disabled: true, draw: drawStatue, sortY: y, titleY: k ? 92 : 58,
        get title() { if (nearStatue !== this) return ''; return k ? `${BOSSES[id].name} · slain ${k}×` : open ? 'An unfaced Guardian' : `Circle ${CIRCLES[circle].num} · sealed`; },
      });
      solid(room, x, y, 14);
      if (k) room.lights.push({ x, y: y + 6, r: 90, color: CIRCLES[circle].color, i: 0.55, flicker: 0.1, ph: i });
      return it;
    });
  },
};

// --------------------------------------------------------------------------------------- statues
let nearStatue = null;     // only the statue Wick stands closest to shows its name
const STONE_O = { scale: 1, tint: '#8e8698', tintA: 0.78 };
// A likeness is carved once from the Guardian's sheet into a small canvas, so the Hall never has to keep nine
// big sheets in memory: each is loaded in turn, carved, and let go again unless a descent needs it.
const carved = new Map();
let carving = false;
function carveStatues() {
  if (carving) return;
  const id = BOSS_IDS.find((b) => G.meta.stats.bossKills[b] > 0 && !carved.has(b));
  if (!id) return;
  carving = true;
  loadSprites([id]).then(() => {
    carving = false;
    if (spriteReady(id)) carved.set(id, carve(id));
    else carved.set(id, null);
    if (!isResident(id)) releaseSprites([id]);
    if (G.mode === 'hub' && G.hubRoom === 'archive') carveStatues();
  });
}
function carve(id) {
  const m = spriteMeta(id), k = Math.min(0.62, 64 / (m.ay / m.scale)), R = 2, kk = k * R;
  const cv = document.createElement('canvas');
  cv.width = Math.ceil((m.cell / m.scale) * kk); cv.height = Math.ceil((m.cell / m.scale) * kk);
  const fx = (m.ax / m.scale) * kk, fy = (m.ay / m.scale) * kk;
  STONE_O.scale = kk;
  drawSprite(cv.getContext('2d'), id, 'idle', 2, fx, fy, STONE_O);
  return { cv, fx: fx / R, fy: fy / R, w: cv.width / R, h: cv.height / R };
}
function drawStatue(c, it, t) {
  const x = it.x, y = it.y, col = CIRCLES[it.circle].color;
  shadow(c, x, y + 3, 20, 7, 0.4);
  // the plinth
  c.fillStyle = '#2a2230'; c.strokeStyle = '#0b0710'; c.lineWidth = 1.4;
  c.beginPath(); c.moveTo(x - 17, y - 2); c.lineTo(x - 17, y - 18); c.lineTo(x + 17, y - 18); c.lineTo(x + 17, y - 2); c.quadraticCurveTo(x, y + 5, x - 17, y - 2); c.closePath(); c.fill(); c.stroke();
  c.fillStyle = '#4a4052'; c.beginPath(); c.ellipse(x, y - 18, 17, 6, 0, 0, TAU); c.fill(); c.stroke();
  c.fillStyle = it.k ? col : 'rgba(255,255,255,0.12)'; c.globalAlpha = it.k ? 0.8 : 1; c.fillRect(x - 6, y - 12, 12, 2.5); c.globalAlpha = 1;
  const st = it.k && carved.get(it.boss);
  if (st) {
    // a stone likeness, about 64 px tall
    c.drawImage(st.cv, x - st.fx, y - 20 - st.fy, st.w, st.h);
    // and a votive flame in the Guardian's Circle colour
    drawFlame(c, x + 12, y - 18, 3.5, 7, t + it.circle, [col, '#fff0c0', '#ffffff'], it.circle);
    c.globalCompositeOperation = 'lighter'; drawGlow(c, x + 12, y - 22, 14, col, 0.5); c.globalCompositeOperation = 'source-over';
    return;
  }
  if (it.k) {
    // no sheet yet: a carved obelisk
    c.fillStyle = '#7a7286'; c.beginPath(); c.moveTo(x - 9, y - 20); c.lineTo(x - 6, y - 62); c.lineTo(x, y - 70); c.lineTo(x + 6, y - 62); c.lineTo(x + 9, y - 20); c.closePath(); c.fill(); c.stroke();
    return;
  }
  // unfaced: a shrouded shape under a dark cloth; sealed Circles show an empty plinth with a chain
  if (!it.open) {
    c.strokeStyle = '#5a5060'; c.lineWidth = 2;
    c.beginPath(); c.moveTo(x - 15, y - 22); c.quadraticCurveTo(x, y - 14, x + 15, y - 22); c.stroke();
    return;
  }
  const sway = Math.sin(t * 0.8 + it.circle * 2 + it.x) * 1.2;
  c.fillStyle = '#1e1426'; c.strokeStyle = '#0b0710'; c.lineWidth = 1.4;
  c.beginPath(); c.moveTo(x - 15, y - 19); c.quadraticCurveTo(x - 14 + sway, y - 46, x - 4 + sway, y - 54); c.quadraticCurveTo(x + 2 + sway, y - 58, x + 8 + sway, y - 50);
  c.quadraticCurveTo(x + 15, y - 40, x + 15, y - 19); c.quadraticCurveTo(x, y - 14, x - 15, y - 19); c.closePath(); c.fill(); c.stroke();
  c.strokeStyle = 'rgba(184,156,255,0.25)'; c.lineWidth = 1.2;
  c.beginPath(); c.moveTo(x - 6 + sway, y - 46); c.quadraticCurveTo(x - 8, y - 32, x - 7, y - 21); c.moveTo(x + 4 + sway, y - 48); c.quadraticCurveTo(x + 7, y - 34, x + 6, y - 21); c.stroke();
  c.font = "700 13px Cinzel, serif"; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = 'rgba(232,194,122,0.55)'; c.fillText('?', x + sway * 0.5, y - 36);
}

// --------------------------------------------------------------------------------------- folk
// how many candle folk live in each room, and what they do there
function populate(room, id) {
  const R = HUB_ROOMS[id], at = (k) => hubPos(room, k);
  const free = (x, y) => dist(x, y, G.player.x, G.player.y) > 90 && !G.interactables.some((it) => it.r > 0 && dist(it.x, it.y, x, y) < 60);
  const wander = (n) => { for (let i = 0; i < n; i++) { const q = randomFloorPoint(room, free); addFolk(q.x, q.y); } };
  if (id === 'hearth') {
    // a few warming themselves round the pyre, and others about their business
    // on the west and north sides only: Mother Soot sits east and Wick wakes to the south
    const sit = 2 + ((Math.random() * 2) | 0), a0 = 2.25, span = 3.75;
    for (let i = 0; i < sit; i++) {
      const a = a0 + ((i + 0.5) / sit) * span + rand(-0.15, 0.15), q = at('pyre');
      addFolk(q.x + Math.cos(a) * T * 1.75, q.y + Math.sin(a) * T * 1.75, { sit: true }).face = a + Math.PI;
    }
    wander(3 + ((Math.random() * 2) | 0));
    spawnCritters(room, 2, 3);
  } else if (id === 'forge') {
    // fans of the training yard
    const q = at('yard');
    for (let i = 0; i < 2; i++) { const a = -0.4 + i * 0.9; const f = addFolk(q.x + Math.cos(a) * T * 3, q.y + Math.sin(a) * T * 3, { still: true }); f.face = a + Math.PI; }
    wander(1);
    spawnCritters(room, 2, 2);
  } else if (id === 'sanctum') {
    const q = at('shrine');
    addFolk(q.x - T * 0.6, q.y + T * 1.3, { sit: true }).face = -Math.PI / 2;
    wander(2);
    spawnCritters(room, 1, 2);
  } else if (id === 'archive') {
    const q = at('chronicle');
    addFolk(q.x + T * 1.4, q.y + T * 1.6, { sit: true, spr: 'taper' }).face = -2.4;
    wander(1);
    spawnCritters(room, 1, 3);
  }
}

// --------------------------------------------------------------------------------------- per frame
export function updateHub(dt) {
  const room = G.room, p = G.player;
  if (!p || p.dead) return;
  nearStatue = null;
  if (G.hubRoom === 'archive') {
    let bd = 72;
    for (const it of G.interactables) if (it.kind === 'statue') { const d = dist(p.x, p.y, it.x, it.y); if (d < bd) { bd = d; nearStatue = it; } }
  }
  for (const d of room.doors) {
    const inZone = Math.abs(p.x - d.x) < 26 && p.y < d.y + 30;
    if (!inZone) { d.armed = true; continue; }
    if (!d.armed || G.uiOpen || G.trans) continue;
    d.armed = false;
    if (d.hubTo === 'gate') ui.gate();
    else goHub(d.hubTo, G.hubRoom);
  }
  const b = room.back;
  if (b && !G.uiOpen && !G.trans && p.y > b.y - 16 && Math.abs(p.x - b.x) < 48) goHub(HUB_ROOMS[G.hubRoom].back, G.hubRoom);
}
