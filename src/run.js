// A descent: room sequence, encounters, rewards, the shop, bosses, and the hub between runs.
import { G, T, hooks } from './state.js';
import { TAU, rand, randInt, chance, pick, weighted, shuffle, dist, clamp } from './util.js';
import { fx, sparks, embers, shake, flash, slowmo, hitstop, floatText, clearParticles, flashLight, light, up, snapCamera } from './gfx.js';
import { makeRoom, BIOMES, updateFlow, randomFloorPoint, nearestFloor, tileAt, FLOOR, hubPos } from './world.js';
import { createPlayer, recalcStats } from './player.js';
import { clearCombat, healPlayer, explosion, later, spawnPickup, luckyCinders } from './combat.js';
import { spawnEnemy, ENEMIES } from './enemies.js';
import { spawnBoss, BOSSES } from './bosses.js';
import { PATRONS, BOONS, RUNES, pickPatron, rollBoonChoices, rollKindlingChoices, rollRuneChoices, grantBoon, randomQuote } from './boons.js';
import { rank, saveMeta, penanceMods, WEAPONS, UPGRADES, nextCost, MEMENTOS, memento } from './meta.js';
import { drawRewardOrb, drawPedestal, drawFountain, drawPyre, drawReliquary, drawKeeper, drawPeddler, drawIlsa, drawOndine, drawForge, drawLectern, drawOathstone, drawShrine } from './props.js';
import { flag, hasNewTalk, talkTo, nextMemory, grantMemory, bossQuote, bossDeathLine, onBossMet, onBossDown, prologue } from './story.js';
import { anyOathReady } from './oaths.js';
import { WRATH_MAX } from './wrath.js';
import { audio } from './audio.js';
import { clearGore } from './gore.js';
import { ui } from './ui.js';
import { resetHeld } from './input.js';
import { CIRCLES, CIRCLE_HP, CIRCLE_DMG, CIRCLE_GLASS, CIRCLE_BUDGET, realmOf, realmId } from './circles.js';

export const ROOMS_PER_BIOME = 7;
const circleOf = (run) => CIRCLES[run.circle || 0];

// [type, weight, first room index in the realm where it may appear, max per wave]
const ROSTER = {
  vaults: [['imp', 5, 0, 6], ['wisp', 3, 0, 4], ['bloat', 2, 1, 3], ['hound', 3, 2, 3], ['brute', 2, 3, 2]],
  choir: [['imp', 2, 0, 4], ['knight', 4, 0, 3], ['cantor', 3, 0, 3], ['lurker', 3, 1, 3], ['bloat', 2, 0, 3], ['hound', 2, 0, 2], ['brute', 1.5, 2, 1]],
  court: [['imp', 2, 0, 4], ['exec', 3, 0, 2], ['seer', 2.5, 0, 2], ['priest', 2, 1, 1], ['knight', 2, 0, 2], ['cantor', 2, 0, 2], ['brute', 1.5, 1, 2], ['wisp', 2, 0, 3]],
  // Circle II: the Guttering
  warrens: [['snuffer', 5, 0, 5], ['imp', 3, 0, 5], ['wisp', 2, 0, 3], ['bloat', 2.5, 0, 3], ['hound', 2, 1, 2], ['brute', 1.5, 2, 2]],
  gloam: [['puffcap', 4, 0, 3], ['snuffer', 2, 0, 3], ['lurker', 3, 0, 3], ['bloat', 2, 0, 3], ['cantor', 2, 1, 2], ['knight', 1.5, 1, 2], ['brute', 1, 2, 1]],
  rime: [['gearling', 4, 0, 4], ['puffcap', 1.5, 0, 2], ['knight', 3, 0, 2], ['cantor', 2, 0, 2], ['seer', 2, 1, 2], ['exec', 2, 1, 2], ['hound', 1.5, 0, 2]],
  // Circle III: the Lightless Deep
  dunes: [['scarab', 5, 0, 5], ['gearling', 1.5, 0, 2], ['hound', 2.5, 0, 3], ['exec', 2, 0, 2], ['priest', 2, 1, 1], ['brute', 1.5, 1, 2], ['wisp', 1.5, 0, 3]],
  maw: [['gnasher', 5, 0, 5], ['scarab', 2, 0, 3], ['bloat', 3, 0, 4], ['lurker', 2.5, 0, 3], ['brute', 1.5, 1, 2], ['hound', 2, 0, 2], ['puffcap', 1.5, 1, 2]],
  lightless: [['shade', 5, 0, 4], ['gnasher', 2, 0, 3], ['exec', 2.5, 0, 2], ['seer', 2, 0, 2], ['priest', 1.5, 1, 1], ['knight', 1.5, 0, 2], ['wisp', 1.5, 0, 3]],
};

// ---------------------------------------------------------------------------------------------
// Fade transitions
// ---------------------------------------------------------------------------------------------
export function transition(mid, dur = 0.7) {
  if (G.trans && !G.trans.fired) return;
  G.trans = { t: 0, dur, mid, fired: false };
}
export function updateTransition(realDt) {
  const tr = G.trans;
  if (!tr) return 0;
  tr.t += realDt;
  if (!tr.fired && tr.t >= tr.dur / 2) { tr.fired = true; tr.mid(); }
  if (tr.t >= tr.dur) { G.trans = null; return 0; }
  const k = tr.t / tr.dur;
  return k < 0.5 ? k * 2 : (1 - k) * 2;
}

// ---------------------------------------------------------------------------------------------
// Hub
// ---------------------------------------------------------------------------------------------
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

export function enterHub(reason) {
  G.mode = 'hub';
  G.run = null; G.boss = null; G.uiOpen = false; G.paused = false;
  clearCombat(); clearParticles(); clearGore(); G.interactables.length = 0;
  resetHeld();
  const room = makeRoom({ biome: 'hub', kind: 'hub', seed: 4242, doors: 1 });
  G.room = room;
  const gate = room.doors[0];
  gate.open = true; gate.color = '#ffb35a'; gate.reward = { icon: 'boss', iconColor: '#ffb35a' }; gate.armed = false;
  const p = createPlayer(room.cx, room.cy + 78);
  p.aim = -Math.PI / 2;
  snapCamera(p.x, p.y);
  const solid = (x, y, r) => room.props.push({ kind: 'collider', x, y, r, solid: true, sortY: -1e9 });
  const add = (o) => { G.interactables.push(o); return o; };
  const at = (k) => hubPos(room, k);
  let q;
  // the pyre, and Mother Soot beside it
  add({ kind: 'pyre', x: room.cx, y: room.cy, r: 0, disabled: true, draw: drawPyre, sortY: room.cy + 8 });
  solid(room.cx, room.cy, 30);
  q = at('keeper');
  add({ kind: 'keeper', x: q.x, y: q.y, r: 54, ring: 22, label: 'Talk', title: 'Mother Soot', titleY: 58, draw: drawKeeper, sortY: q.y, alert: () => hasNewTalk('keeper'), use() { talkTo('keeper'); } });
  solid(q.x, q.y - 4, 12);
  // the Reliquary
  q = at('reliquary');
  add({ kind: 'reliquary', x: q.x, y: q.y, r: 62, ring: 34, label: 'Reliquary', title: 'Reliquary', titleY: 92, draw: drawReliquary, sortY: q.y, use() { ui.reliquary(); } });
  solid(q.x, q.y - 2, 22);
  // the forge (weapons), lit once Ilsa is free, and Ilsa herself
  const ilsa = flag('ilsa');
  q = at('forge');
  add({ kind: 'armory', x: q.x, y: q.y, r: 74, ring: 42, label: ilsa ? 'Forge' : 'Armory', title: ilsa ? 'The Forge' : 'Armory', titleY: 98, lit: ilsa, draw: drawForge, sortY: q.y + 18, use() { ui.armory(); } });
  solid(q.x - 6, q.y + 6, 36);
  if (ilsa) {
    q = at('ilsa');
    add({ kind: 'ilsa', x: q.x, y: q.y, r: 52, ring: 22, label: 'Talk', title: 'Ilsa', titleY: 66, draw: drawIlsa, sortY: q.y, alert: () => hasNewTalk('ilsa'), use() { talkTo('ilsa'); } });
    solid(q.x, q.y - 4, 13);
  }
  // the training yard: three dummies that can't die and a running damage-per-second tally
  q = at('yard');
  G.yard = { log: [] };
  add({ kind: 'yard', x: q.x, y: q.y, r: 0, disabled: true, titleY: 76, get title() { const d = yardDps(); return d ? `Training Yard · ${d} DPS` : 'Training Yard'; } });
  for (const [dx, dy] of [[-0.95, -0.85], [1.05, -0.35], [-0.2, 1.05]]) {
    const d = spawnEnemy('dummy', q.x + dx * T, q.y + dy * T, { delay: 0 });
    d.dummy = true; d.facing = Math.PI * 0.75;
    solid(d.x, d.y, 13);
  }
  // the Chronicle, and Ondine who keeps it
  const ondine = flag('ondine');
  q = at('chronicle');
  add({ kind: 'chronicle', x: q.x, y: q.y, r: 56, ring: 26, label: 'Chronicle', title: 'Chronicle', titleY: 72, lit: ondine, draw: drawLectern, sortY: q.y, alert: () => (G.meta.story.newMem || 0) > 0, use() { ui.chronicle(); } });
  solid(q.x, q.y - 2, 16);
  if (ondine) {
    q = at('ondine');
    add({ kind: 'ondine', x: q.x, y: q.y, r: 50, ring: 22, label: 'Talk', title: 'Ondine', titleY: 64, draw: drawOndine, sortY: q.y, alert: () => hasNewTalk('ondine'), use() { talkTo('ondine'); } });
    solid(q.x, q.y - 4, 12);
  }
  // the Oathstone and the Shrine of Mementos
  q = at('oath');
  add({ kind: 'oath', x: q.x, y: q.y, r: 56, ring: 28, label: 'Oathstone', title: 'Oathstone', titleY: 80, draw: drawOathstone, sortY: q.y, alert: anyOathReady, use() { ui.oaths(); } });
  solid(q.x, q.y - 2, 17);
  q = at('shrine');
  add({ kind: 'shrine', x: q.x, y: q.y, r: 60, ring: 30, label: 'Mementos', title: 'Shrine', titleY: 76, draw: drawShrine, sortY: q.y, memento: () => MEMENTOS[G.meta.memento],
    alert: () => G.meta.mementos.length > (G.meta.story.mementoSeen || 1), use() { ui.shrine(); } });
  solid(q.x, q.y - 4, 26);
  add({ kind: 'gatelabel', x: gate.x, y: gate.y, r: 0, disabled: true, title: 'The Gate Below', titleY: 134 });
  audio.music('hub'); audio.setIntensity(0);
  ui.showHud(true);
  ui.updateHud();
  if (reason === 'boot') later(0.5, () => prologue(() => { if (hasNewTalk('keeper') && !G.meta.story.seen.k_intro) later(0.4, () => ui.toast('Speak with Mother Soot', 'She tends the pyre')); }));
  else if (reason === 'abandon') {
    // nudge toward the meta loop when something is affordable
    const can = UPGRADES.some((u) => { const c = nextCost(u.id); return c !== null && G.meta.glass >= c; });
    if (can) later(1.0, () => ui.toast('You have soulglass to spend', 'The Reliquary waits by the west wall', 3600));
  }
}

function updateHub(dt) {
  const room = G.room, p = G.player, gate = room.doors[0];
  const inZone = Math.abs(p.x - gate.x) < 26 && p.y < gate.y + 30;
  if (!inZone) gate.armed = true;
  else if (gate.armed && !G.uiOpen && !G.trans) { gate.armed = false; ui.gate(); }
}

// ---------------------------------------------------------------------------------------------
// Run setup
// ---------------------------------------------------------------------------------------------
export function startRun(circle = 0) {
  const m = G.meta;
  circle = Math.max(0, Math.min(circle | 0, (m.circle || 0), CIRCLES.length - 1));
  ui.hideToast();                    // a Hearth hint must not follow Wick through the gate
  m.runs++;
  const pen = penanceMods(m.penance || 0);
  G.run = {
    weapon: m.weapon, circle, biome: 0, room: 0, boons: {}, slots: {}, runes: [], anvils: 0, anvilOffered: -1,
    cinders: rank('purse') * 30, cindersEarned: 0, glass: 0, kills: 0, dmgDealt: 0, dmgTaken: 0, roomDmgTaken: 0, time: 0,
    secondWind: rank('second'), rerolls: rank('fated'), bonusHp: 0,
    hpScale: 1, dmgScale: 1, speedScale: 1, penance: m.penance || 0, pen,
    phase: 'intro', phaseT: 0, enc: null, spec: null, exits: [], won: false, rooms: 0, flowT: 0,
    memento: m.memento, wrath: m.memento === 'cage' ? WRATH_MAX : 0, wrathLock: 0, wrathActive: 0, wraths: 0, memOffered: -1, ward: false,
  };
  m.stats.weaponsUsed[m.weapon] = (m.stats.weaponsUsed[m.weapon] || 0) + 1;
  const token = MEMENTOS[m.memento];
  const firstPatron = token && token.patron ? token.patron : pickPatron();
  G.mode = 'run';
  saveMeta();
  transition(() => {
    loadRoom({ kind: 'combat', reward: { type: 'boon', patron: firstPatron } });
    recalcStats(true);
    const B0 = BIOMES[CIRCLES[circle].realms[0]];
    ui.banner(B0.name, circle ? 'Circle ' + CIRCLES[circle].num + ' · ' + CIRCLES[circle].name : B0.sub);
    ui.updateHud();
    if (!m.seen.tut) {
      // first descent: three short lessons, spaced so they never stack
      const touch = document.body.classList.contains('touch');
      later(2.6, () => ui.toast(touch ? 'Drag on the left to move' : 'WASD to move', touch ? 'Hold the blade button to keep striking' : 'J or click to strike · K special · L cast', 4200));
      later(8, () => ui.toast(touch ? 'Tap » to dash' : 'SPACE to dash', 'Nothing can hurt you mid-dash', 4200));
      later(14, () => ui.toast('Red marks on the floor are warnings', 'Step out before they flash', 4200));
      m.seen.tut = true; saveMeta();
    }
  });
}

function rewardLook(r) {
  switch (r.type) {
    case 'boon': return { icon: r.patron, iconColor: undefined, color: PATRONS[r.patron].color, label: 'Boon of ' + PATRONS[r.patron].name };
    case 'cinders': return { icon: 'cinders', color: '#ffb347', label: 'Cinders' };
    case 'heart': return { icon: 'heart', color: '#ff4d5e', label: 'Heartstone' };
    case 'glass': return { icon: 'soulglass', color: '#9d7bff', label: 'Soulglass' };
    case 'kindling': return { icon: 'kindling', color: '#ffd166', label: 'Kindling' };
    case 'anvil': return { icon: 'anvil', color: '#cfd6e6', label: 'Anvil Rune' };
    case 'shop': return { icon: 'shop', color: '#ffd54a', label: 'Peddler' };
    case 'boss': return { icon: 'boss', color: '#ff5a3c', label: 'Guardian' };
    case 'memory': return { icon: 'memory', color: '#ffe9b0', label: 'Ember of Memory' };
    default: return { icon: 'key', color: '#e8c27a', label: '' };
  }
}

function genExits(spec) {
  const run = G.run, i = run.room, b = run.biome;
  if (spec.kind === 'final') return [];
  if (spec.kind === 'boss') return [{ kind: 'combat', reward: { type: 'boon', patron: pickPatron() }, descend: true }];
  if (i === 4) return [{ kind: 'shop', reward: { type: 'shop' } }];
  if (i === 5) return [{ kind: b === 2 ? 'final' : 'boss', reward: { type: 'boss' } }];
  const n = b === 0 && i === 0 ? 2 : chance(0.45) ? 3 : 2;
  const out = [];
  const usedPatrons = [];
  const nBoons = Object.keys(run.boons).length;
  const types = [];
  const pool = [['boon', 5], ['cinders', 1.3], ['heart', 1.2], ['glass', 1.7]];
  if (nBoons >= 2) pool.push(['kindling', 1.4]);
  const anvilOk = run.anvils < 2 && i >= 1 && run.anvilOffered !== b;
  if (anvilOk) pool.push(['anvil', i >= 2 ? 6 : 1.5]);
  while (types.length < n) {
    const t = weighted(pool);
    if (t !== 'boon' && types.includes(t)) continue;
    if (t === 'boon' && types.filter((x) => x === 'boon').length >= 2) continue;
    types.push(t);
  }
  if (b === 0 && i <= 1 && !types.includes('boon')) types[0] = 'boon';
  if (types.includes('anvil')) run.anvilOffered = b;
  for (const t of types) {
    const elite = i >= 1 && chance(0.22);
    const k = elite ? 1.6 : 1;
    let reward;
    if (t === 'boon') { const pt = pickPatron(usedPatrons); usedPatrons.push(pt); reward = { type: 'boon', patron: pt }; }
    else if (t === 'cinders') reward = { type: 'cinders', amount: Math.round((34 + b * 14 + randInt(0, 10)) * k) };
    else if (t === 'glass') reward = { type: 'glass', amount: Math.round((14 + b * 8 + randInt(0, 4)) * k * CIRCLE_GLASS[run.circle]) };
    else reward = { type: t };
    reward.elite = elite;
    out.push({ kind: elite ? 'elite' : 'combat', reward });
  }
  // once per realm, an Ember of Memory may wait behind one of the doors (always by the fourth chamber)
  const mem = nextMemory(realmOf(run));
  if (mem && run.memOffered !== b && i >= 1 && i <= 3 && (i === 3 || chance(0.45))) {
    run.memOffered = b;
    let k = out.findIndex((x) => x.reward.type !== 'boon');
    if (k < 0) k = out.length - 1;
    out[k] = { kind: 'combat', reward: { type: 'memory', id: mem } };
  }
  return shuffle(out);
}

function loadRoom(spec) {
  const run = G.run;
  clearCombat(); clearParticles(); clearGore(); G.interactables.length = 0;
  run.spec = spec;
  run.exits = genExits(spec);
  run.rooms++;
  const b = run.biome, i = run.room;
  const c = run.circle, depth = b * ROOMS_PER_BIOME + i;
  run.hpScale = (1 + 0.07 * depth) * [1, 1.25, 1.55][b] * CIRCLE_HP[c] * run.pen.hp;
  run.dmgScale = (1 + 0.035 * depth) * [0.8, 1.15, 1.45][b] * CIRCLE_DMG[c] * run.pen.dmg;
  run.speedScale = run.pen.speed;
  run.roomDmgTaken = 0;
  run.ward = memento('key');
  const room = makeRoom({ biome: realmId(run), kind: spec.kind, seed: (Math.random() * 1e9) | 0, doors: Math.max(run.exits.length, spec.kind === 'final' ? 0 : 1) });
  G.room = room;
  room.doors.forEach((d, k) => {
    const ex = run.exits[k];
    if (!ex) return;
    const look = rewardLook(ex.reward);
    d.reward = { icon: look.icon, iconColor: look.iconColor, elite: ex.kind === 'elite' };
    d.color = look.color; d.exit = ex; d.label = look.label;
  });
  // place the player at the southern entrance and walk them in
  let p = G.player;
  if (!p || p.dead) p = createPlayer(room.spawn.x, room.spawn.y);
  p.x = room.spawn.x; p.y = room.spawn.y + 10; p.vx = p.vy = p.kx = p.ky = 0;
  p.state = 'idle'; p.atk = null; p.orbit = null; p.invuln = 0.6;
  p.autoWalk = { x: room.spawn.x, y: room.spawn.y - 52, t: 0.7 };
  for (const cp of p.cape) { cp.x = p.x; cp.y = p.y - 10; }
  snapCamera(p.x, p.y, 40);
  updateFlow(room, p.x, p.y);
  const deep = c * 3 * ROOMS_PER_BIOME + depth;      // across all nine realms
  if (deep > G.meta.deepest) { G.meta.deepest = deep; }
  // quiet embers
  const resp = rank('respite');
  if (resp && run.rooms > 1) healPlayer(Math.ceil(p.stats.maxHp * 0.03 * resp), true);
  run.phase = 'intro'; run.phaseT = 0;
  const boss = spec.kind === 'boss' || spec.kind === 'final';
  if (spec.kind === 'combat' || spec.kind === 'elite') {
    run.enc = buildEncounter(spec);
    audio.music(realmId(run)); audio.setIntensity(1);
  } else if (boss) {
    run.enc = { boss: true, waves: [], idx: 0, t: 0 };
    audio.music(null, { fade: 0.8 });
  } else {
    run.enc = null;
    audio.music(realmId(run)); audio.setIntensity(0);
    if (spec.kind === 'shop') setupShop(room);
  }
  ui.updateHud();
}

function buildEncounter(spec) {
  const run = G.run, i = run.room, b = run.biome;
  const budget = 5.8 + i * 1.6 + b * 4.4 + CIRCLE_BUDGET[run.circle] + (spec.kind === 'elite' ? 2 : 0) + run.penance * 0.8;
  const nw = b === 0 && i === 0 ? 2 : (i >= 3 && chance(0.35)) ? 4 : 3;
  const roster = ROSTER[realmId(run)].filter((r) => i >= r[2]);
  const waves = [];
  for (let w = 0; w < nw; w++) {
    let left = budget * (0.5 + 0.14 * w);
    const list = [], counts = {};
    let guard = 0;
    while (left >= 1 && guard++ < 40) {
      const opts = roster.filter((r) => ENEMIES[r[0]].cost <= left + 0.3 && (counts[r[0]] || 0) < r[3]);
      if (!opts.length) break;
      const t = weighted(opts.map((r) => [r[0], r[1]]));
      counts[t] = (counts[t] || 0) + 1;
      list.push({ type: t });
      left -= ENEMIES[t].cost;
    }
    if (!list.length) list.push({ type: roster[0][0] });
    waves.push(list);
  }
  if (spec.kind === 'elite') {
    const opts = roster.filter((r) => ENEMIES[r[0]].cost >= 2.5 && r[0] !== 'lurker');
    const t = opts.length ? pick(opts)[0] : roster[0][0];
    waves[waves.length - 1].unshift({ type: t, elite: true });
    if (waves.length > 1 && chance(0.5)) waves[0].unshift({ type: opts.length ? pick(opts)[0] : t, elite: true });
  }
  return { waves, idx: 0, t: 0 };
}

function spawnWave(list) {
  const room = G.room, p = G.player;
  const pts = [];
  list.forEach((s, k) => {
    const pt = randomFloorPoint(room, (x, y) => dist(x, y, p.x, p.y) > 170 && !pts.some((q) => dist(q.x, q.y, x, y) < 44), 80);
    pts.push(pt);
    spawnEnemy(s.type, pt.x, pt.y, { elite: s.elite, delay: 0.65 + k * 0.07 });
  });
}

// ---------------------------------------------------------------------------------------------
// Per-frame run logic
// ---------------------------------------------------------------------------------------------
export function updateRun(dt) {
  if (G.mode === 'hub') { updateHub(dt); return; }
  const run = G.run, room = G.room, p = G.player;
  if (!run || !p) return;
  if (!p.dead && !run.won && run.phase !== 'intro') run.time += dt;
  run.phaseT += dt;
  run.flowT -= dt;
  if (run.flowT <= 0) { run.flowT = 0.2; updateFlow(room, p.x, p.y); }
  const enc = run.enc;
  switch (run.phase) {
    case 'intro':
      if (run.phaseT > 0.75) {
        if (enc && enc.boss) startBossIntro();
        else if (enc) { run.phase = 'fight'; run.phaseT = 0; }
        else { run.phase = 'doors'; openDoors(true); }
      }
      break;
    case 'bossintro':
      p.lock = 0.2;
      if (run.phaseT > 2.6) { run.phase = 'fight'; run.phaseT = 0; }
      break;
    case 'fight': {
      if (p.dead) break;
      enc.t += dt;
      if (enc.boss) {
        if (enc.bossDead) {
          enc.deadT += dt;
          if (enc.deadT > 2.4 && G.enemies.length === 0) { run.phase = 'cleared'; run.phaseT = 0; bossCleared(); }
        }
        break;
      }
      const alive = G.enemies.reduce((n, e) => n + (e.minion ? 0 : 1), 0);
      if (enc.idx < enc.waves.length) {
        if (enc.idx === 0 || (alive <= 2 && enc.t > 1.2) || enc.t > 16) { spawnWave(enc.waves[enc.idx]); enc.idx++; enc.t = 0; }
      } else if (G.enemies.length === 0 && enc.t > 0.4) { run.phase = 'cleared'; run.phaseT = 0; roomCleared(); }
      break;
    }
    case 'cleared':
      if (run.phaseT > 0.9) { run.phase = 'reward'; spawnReward(run.spec.reward); }
      break;
    case 'reward': break;
    case 'doors':
      if (p.dead || G.uiOpen || G.trans) break;
      for (const d of room.doors) {
        if (!d.open || !d.exit) continue;
        if (Math.abs(p.x - d.x) < 26 && p.y < d.y + 30) { useDoor(d); break; }
      }
      break;
  }
}

function roomCleared() {
  const p = G.player;
  audio.sfx('roomClear'); audio.setIntensity(0);
  slowmo(0.55, 0.25); flash('#ffffff', 0.22);
  for (const pr of G.projectiles) if (pr.team === 'enemy') pr.dead = true;
  G.telegraphs.length = 0;
  const heal = Math.round((G.run.boons.b_marrow ? BOONS.b_marrow.vals[G.run.boons.b_marrow.rarity] * (1 + 0.4 * (G.run.boons.b_marrow.lvl - 1)) : 0));
  if (heal) later(0.5, () => healPlayer(heal));
  // every cleared chamber pays a little soulglass, so even a short descent buys progress
  const b = G.run.biome;
  later(0.7, () => addGlass([4, 5, 7][b] * CIRCLE_GLASS[G.run.circle] * (G.run.spec.kind === 'elite' ? 2 : 1)));
  if (G.run.roomDmgTaken === 0 && G.run.spec.kind !== 'shop') G.meta.stats.flawless++;
  if (G.run.roomDmgTaken === 0 && G.run.spec.kind !== 'shop') later(0.4, () => {
    floatText(...up(p.x, p.y, 70), 'FLAWLESS', '#ffd166', 16, { dur: 1.2 }); for (let i = 0; i < 6; i++) spawnPickup('cinder', p.x, p.y, 1);
    if (memento('seed') && G.run) { G.run.bonusHp += 4; recalcStats(); healPlayer(4, true); floatText(...up(p.x, p.y, 90), '+4 MAX HEALTH', '#b8ff5a', 14, { dur: 1.2 }); }
  });
}

function spawnReward(r) {
  const room = G.room;
  const look = rewardLook(r);
  const pt = nearestFloor(room, room.cx, room.cy);
  audio.sfx('boonOffer', { volume: 0.7 });
  fx.ring(pt.x, pt.y, 10, 90, look.color, 0.5, 6, true);
  flashLight(pt.x, pt.y, 260, look.color, 0.5);
  G.interactables.push({
    kind: 'reward', x: pt.x, y: pt.y, r: 30, auto: true, icon: look.icon, iconColor: look.iconColor, color: look.color, born: G.time, sortY: pt.y, draw: drawRewardOrb,
    use(it) {
      if (G.time - it.born < 0.45) return;
      it.dead = true;
      sparks(...up(it.x, it.y, 24), 16, look.color, 320);
      giveReward(r, () => { G.run.phase = 'doors'; openDoors(); });
    },
  });
}

export function addGlass(n, x, y) {
  const run = G.run;
  n = Math.max(1, Math.round(n * (1 + 0.12 * rank('tithe')) * (run ? run.pen.glass : 1)));
  G.meta.glass += n;
  if (run) run.glass += n;
  saveMeta();
  audio.sfx('soulglass');
  const p = G.player;
  floatText(...up(x === undefined ? p.x : x, y === undefined ? p.y : y, 60), '+' + n + ' soulglass', '#b89cff', 15, { dur: 1.3 });
  ui.updateHud();
}

function giveReward(r, done) {
  const run = G.run, p = G.player;
  const finish = () => { recalcStats(); ui.updateHud(); done && done(); };
  switch (r.type) {
    case 'boon': offerBoon(r.patron, r.elite ? 0.3 : 0, finish); break;
    case 'kindling': {
      const choices = rollKindlingChoices();
      if (!choices.length) { run.cinders += 40; floatText(...up(p.x, p.y, 60), '+40 cinders', '#ffb347', 15); finish(); break; }
      ui.boonChoice({ title: 'Kindling', sub: 'Stoke a boon you already carry.', icon: 'kindling', color: '#ffd166', choices, onPick: (ch) => { grantBoon(ch); audio.sfx('levelUp'); finish(); } });
      break;
    }
    case 'anvil': {
      const ids = rollRuneChoices();
      if (!ids.length) { run.cinders += 50; finish(); break; }
      ui.runeChoice(ids, (id) => { run.runes.push(id); run.anvils++; audio.sfx('anvil'); finish(); });
      break;
    }
    case 'cinders': { const v = luckyCinders(r.amount); run.cinders += v; run.cindersEarned += v; audio.sfx('purchase'); floatText(...up(p.x, p.y, 60), '+' + v + ' cinders', '#ffb347', 17, { dur: 1.2 }); finish(); break; }
    case 'glass': addGlass(r.amount); finish(); break;
    case 'memory': grantMemory(r.id, () => {
      healPlayer(Math.round(p.stats.maxHp * 0.25)); addGlass(12);
      floatText(...up(p.x, p.y, 80), 'REMEMBERED', '#ffe9b0', 17, { dur: 1.4 });
      finish();
    }); break;
    case 'heart': run.bonusHp += 25; recalcStats(); healPlayer(25); audio.sfx('levelUp'); floatText(...up(p.x, p.y, 74), '+25 MAX HEALTH', '#ff7a8a', 16, { dur: 1.3 }); finish(); break;
    default: finish();
  }
}

function offerBoon(patron, bonus, done) {
  const run = G.run, p = G.player;
  const choices = rollBoonChoices(patron, bonus);
  if (!choices.length) { run.cinders += 45; floatText(...up(p.x, p.y, 60), '+45 cinders', '#ffb347', 15); done(); return; }
  const P = PATRONS[patron];
  ui.boonChoice({
    title: P.name, sub: P.title, patron, color: P.color, quote: randomQuote(patron), choices,
    rerolls: run.rerolls,
    onReroll: () => { run.rerolls--; offerBoon(patron, bonus, done); },
    onPick: (ch) => { grantBoon(ch); audio.sfx('boonGet'); flash(P.color, 0.25); fx.ring(...up(p.x, p.y, 16), 10, 120, P.color, 0.5, 8); embers(...up(p.x, p.y, 16), 18, P.color, { speed: 160, up: 60, size: 6 }); done(); },
  });
}

function openDoors(quiet) {
  const room = G.room;
  let any = false;
  for (const d of room.doors) if (d.exit) { d.open = true; any = true; }
  if (any && !quiet) { audio.sfx('door'); shake(3); }
  ui.updateHud();
}

function useDoor(d) {
  const run = G.run, p = G.player;
  d.open = false;
  p.lock = 1.2; p.invuln = 1.5;
  audio.sfx('uiSelect');
  const ex = d.exit;
  transition(() => {
    const wasBoss = run.spec.kind === 'boss';
    if (wasBoss) { run.biome++; run.room = 0; } else run.room++;
    loadRoom(ex);
    if (wasBoss) { const B = BIOMES[realmId(run)]; ui.banner(B.name, B.sub); }
  });
}

// ---------------------------------------------------------------------------------------------
// Bosses
// ---------------------------------------------------------------------------------------------
function startBossIntro() {
  const run = G.run, room = G.room;
  run.phase = 'bossintro'; run.phaseT = 0;
  const id = circleOf(run).bosses[run.biome];
  const pos = nearestFloor(room, room.cx, room.cy - 90);
  const boss = spawnBoss(id, pos.x, pos.y);
  boss.spawnT = 1.5; boss.spawnDur = 1.5;
  audio.sfx('bossRoar');
  audio.music(circleOf(run).bossMusic[run.biome], { fade: 0.4 }); audio.setIntensity(1);
  shake(10);
  onBossMet(id);
  ui.bossIntro(Object.assign({}, BOSSES[id], { quote: bossQuote(id, BOSSES[id].quote) }));
  ui.updateHud();
}

hooks.onEnemyKilled = (e) => {
  const run = G.run;
  if (!run) return;
  G.meta.kills++;
  if (e.elite) addGlass(3, e.x, e.y);
  if (e.boss) {
    run.enc.bossDead = true; run.enc.deadT = 0;
    audio.sfx('bossDeath'); audio.music(null, { fade: 0.6 });
    slowmo(1.6, 0.14); flash('#ffffff', 0.8); shake(22); hitstop(0.2);
    for (const pr of G.projectiles) if (pr.team === 'enemy') pr.dead = true;
    G.telegraphs.length = 0;
    for (const o of G.enemies) if (!o.dead && o !== e) later(rand(0.1, 0.5), () => { if (!o.dead) { o.noLoot = true; o.hp = 0; o.dead = true; fx.blast(...up(o.x, o.y, o.r), o.r * 2, o.color, 0.3); sparks(...up(o.x, o.y, o.r), 8, o.color, 260); } });
    for (let i = 0; i < 9; i++) later(0.15 + i * 0.16, () => explosion(e.x + rand(-60, 60), e.y - rand(0, 80), rand(50, 90), i % 2 ? e.color : '#ffffff', i > 6));
    const last = bossDeathLine(e.type);
    if (last) later(0.9, () => ui.toast(e.name, '“' + last + '”', 3800));
    ui.updateHud();
  }
};

function bossCleared() {
  const run = G.run, p = G.player;
  G.boss = null;
  addGlass([35, 55, 120][run.biome] * CIRCLE_GLASS[run.circle]);
  healPlayer(Math.round(p.stats.maxHp * 0.3));
  ui.updateHud();
  const id = circleOf(run).bosses[run.biome];
  if (run.spec.kind === 'final') {
    run.won = true;
    audio.music('victory');
    const m = G.meta, c = run.circle;
    m.wins++; m.lastResult = 'win'; m.seen.winTalk = false;
    m.stats.circleWins[c] = (m.stats.circleWins[c] || 0) + 1;
    if (run.penance >= 1) m.stats.winsPen++;
    if (!m.bestTime || run.time < m.bestTime) m.bestTime = run.time;
    m.maxPenance = Math.max(m.maxPenance || 0, Math.min(10, run.penance + 1));
    // the first fall of a Circle's last Guardian opens the next Circle
    run.opened = c + 1 < CIRCLES.length && (m.circle || 0) <= c ? c + 1 : 0;
    if (run.opened) { m.circle = run.opened; m.gateCircle = run.opened; }
    saveMeta();
    later(1.6, () => onBossDown(id, () => later(0.3, () => ui.victory(runStats()))));
  } else {
    audio.music(realmId(run)); audio.setIntensity(0);
    onBossDown(id, () => {});        // memory, memento and rescue cards pause the room until read
  }
}

hooks.onPlayerDeath = () => {
  const run = G.run;
  audio.sfx('playerDeath'); audio.music('death', { fade: 0.3 });
  slowmo(1.4, 0.15); flash('#ff1030', 0.6); shake(18);
  const p = G.player;
  embers(...up(p.x, p.y, 16), 30, '#ff8a3a', { speed: 200, up: 80, size: 7 });
  G.meta.lastResult = 'death';
  G.meta.stats.deaths++;
  saveMeta();
  setTimeout(() => { if (G.run === run) ui.death(runStats()); }, 1900);
};

export function runStats() {
  const run = G.run;
  return {
    realm: BIOMES[realmId(run)].name, circle: run.circle, opened: run.opened || 0, room: run.room + 1, rooms: run.rooms, time: run.time, kills: run.kills,
    glass: run.glass, dmg: Math.round(run.dmgDealt), boons: Object.keys(run.boons).length, weapon: WEAPONS[run.weapon].name, penance: run.penance, won: run.won,
    killer: G.boss ? G.boss.name : null,
  };
}

// ---------------------------------------------------------------------------------------------
// Shop
// ---------------------------------------------------------------------------------------------
function setupShop(room) {
  const run = G.run, p = G.player;
  const priceMul = 1 + run.biome * 0.3;
  const pool = [
    () => { const pt = pickPatron(); return { name: 'Boon of ' + PATRONS[pt].name, icon: pt, color: PATRONS[pt].color, price: 100, buy: (done) => offerBoon(pt, 0.15, done) }; },
    () => ({ name: 'Heartstone (+25 max health)', icon: 'heart', color: '#ff4d5e', price: 90, buy: (done) => giveReward({ type: 'heart' }, done) }),
    () => ({ name: 'Ember Draught (heal 40%)', icon: 'fountain', color: '#6ff2a0', price: 55, buy: (done) => { healPlayer(Math.round(G.player.stats.maxHp * 0.4)); done(); } }),
    () => (Object.keys(run.boons).length >= 2 ? { name: 'Kindling', icon: 'kindling', color: '#ffd166', price: 80, buy: (done) => giveReward({ type: 'kindling' }, done) } : null),
    () => (run.anvils < 2 ? { name: 'Anvil Rune', icon: 'anvil', color: '#cfd6e6', price: 150, buy: (done) => giveReward({ type: 'anvil' }, done) } : null),
    () => ({ name: 'Fated Die (+1 reroll)', icon: 'reroll', color: '#e8c27a', price: 40, buy: (done) => { run.rerolls++; done(); } }),
    () => (run.secondWind < rank('second') + 1 ? { name: 'Phoenix Feather (+1 Second Wind)', icon: 'secondwind', color: '#ffd166', price: 170, buy: (done) => { run.secondWind++; done(); } } : null),
  ];
  const picks = [pool[0]()];
  const rest = shuffle(pool.slice(1).map((f) => f()).filter(Boolean));
  picks.push(rest[0], rest[1]);
  const cx = room.cx, cy = room.cy - 10;
  picks.forEach((it, k) => {
    if (!it) return;
    const x = cx + (k - 1) * 86, y = cy;
    const price = Math.round(it.price * priceMul / 5) * 5;
    room.props.push({ kind: 'collider', x, y: y - 4, r: 15, solid: true, sortY: -1e9 });
    const obj = {
      kind: 'pedestal', x, y, r: 48, ring: 24, icon: it.icon, color: it.color, price, sold: false, sortY: y + 2, draw: drawPedestal,
      get label() { return this.sold ? null : it.name + ' — ' + price; },
      use(self) {
        if (self.sold) return;
        if (run.cinders < price) { audio.sfx('uiDeny'); ui.toast('Not enough cinders', it.name + ' costs ' + price); return; }
        run.cinders -= price; self.sold = true; self.disabled = true;
        audio.sfx('purchase');
        sparks(...up(x, y, 40), 14, it.color, 300);
        it.buy(() => { recalcStats(); ui.updateHud(); });
        ui.updateHud();
      },
    };
    G.interactables.push(obj);
  });
  // fountain
  const fxp = nearestFloor(room, room.x0 + T * 2.2, room.y1 - T * 2.2);
  room.props.push({ kind: 'collider', x: fxp.x, y: fxp.y - 4, r: 24, solid: true, sortY: -1e9 });
  G.interactables.push({
    kind: 'fountain', x: fxp.x, y: fxp.y, r: 60, ring: 34, used: false, sortY: fxp.y + 2, draw: drawFountain, label: 'Drink (restore 35% health)',
    use(self) {
      if (self.used) return;
      self.used = true; self.disabled = true;
      healPlayer(Math.round(G.player.stats.maxHp * 0.35));
      fx.ring(...up(self.x, self.y, 10), 10, 90, '#6ff2a0', 0.5, 6);
    },
  });
  // the peddler
  const px = room.cx, py = room.y0 + T * 1.3;
  room.props.push({ kind: 'collider', x: px, y: py - 4, r: 14, solid: true, sortY: -1e9 });
  G.interactables.push({ kind: 'peddler', x: px, y: py, r: 46, ring: 24, sortY: py, draw: drawPeddler, label: 'Talk', use() { talkTo('peddler'); } });
}

hooks.startRun = startRun;
hooks.enterHub = enterHub;
hooks.abandonRun = () => { if (G.run && !G.run.won) { G.meta.lastResult = 'death'; saveMeta(); } transition(() => enterHub('abandon')); };
