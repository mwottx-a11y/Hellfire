// Wrath: a meter that fills as Wick deals and takes damage. When full, it unleashes the fury of the patron Wick
// carries most boons from (or Wick's own Flare, before any patron has answered).
import { G, hooks } from './state.js';
import { TAU, rand, dist, chance, pick, shuffle } from './util.js';
import { fx, sparks, embers, shake, hitstop, flash, slowmo, flashLight, floatText, particle, P_GLOW, up, smoke } from './gfx.js';
import { BOONS, PATRONS, val, has } from './boons.js';
import { damageEnemy, aoe, explosion, later, stun, addBurn, addChill, addRend, healPlayer, nearestEnemy, chainLightning } from './combat.js';
import { resolveCircle, walkable, tileAt } from './world.js';
import { audio } from './audio.js';

export const WRATH_MAX = 100;

export const WRATHS = {
  none: { name: 'Flare', title: "Wick's own fire", color: '#ffb35a' },
  fire: { name: 'Pyrefall', title: "Morrow's Wrath", color: '#ff7a2a' },
  storm: { name: 'Storm Crown', title: "Thren's Wrath", color: '#ffe14a' },
  frost: { name: 'Long Winter', title: "Ysolde's Wrath", color: '#8fd8ff' },
  shadow: { name: 'Night of Knives', title: "Sable's Wrath", color: '#b06bff' },
  blood: { name: 'Feeding Frenzy', title: "Garrow's Wrath", color: '#ff3355' },
};

/** Fill the meter (from damage dealt or taken). */
export function addWrath(n) {
  const run = G.run, p = G.player;
  if (!run || !p || p.dead || n <= 0 || run.wrathActive > 0 || run.wrathLock > G.time) return;
  const before = run.wrath || 0;
  run.wrath = Math.min(WRATH_MAX, before + n * (p.stats.wrathRate || 1));
  if (before < WRATH_MAX && run.wrath >= WRATH_MAX) {
    audio.sfx('wrathReady');
    if (hooks.onWrathReady) hooks.onWrathReady();
  }
}

/** The patron whose Wrath Wick would call now: most boons, ties to the most recent. */
export function wrathPatron() {
  const run = G.run;
  if (!run) return 'none';
  const n = {};
  let best = 'none', bn = 0;
  for (const id in run.boons) {
    const b = BOONS[id];
    for (const pt of [b.patron, b.patron2]) {
      if (!pt) continue;
      n[pt] = (n[pt] || 0) + 1;
      if (n[pt] >= bn) { bn = n[pt]; best = pt; }
    }
  }
  return best;
}

const live = () => G.enemies.filter((e) => !e.dead && !(e.spawnT > 0) && !e.untargetable);
function scale() {
  const run = G.run, p = G.player;
  return p.stats.dmg * Math.pow(Math.max(1, run.hpScale), 0.8);
}

export function doWrath() {
  const run = G.run, p = G.player;
  run.wrath = 0;
  run.wrathLock = G.time + 2.4;
  run.wraths = (run.wraths || 0) + 1;
  G.meta.stats.wraths = (G.meta.stats.wraths || 0) + 1;
  const pt = wrathPatron(), W = WRATHS[pt], col = W.color, k = scale();
  p.invuln = Math.max(p.invuln, 0.9);
  p.state = 'idle'; p.stateT = 0; p.atk = null; p.lift = 0;
  audio.sfx('wrath');
  flash(col, 0.55); shake(14); slowmo(0.45, 0.22);
  fx.ring(p.x, p.y, 10, 280, col, 0.55, 10, true);
  fx.ring(...up(p.x, p.y, 20), 6, 120, '#fff3c4', 0.35, 6);
  fx.blast(...up(p.x, p.y, 16), 90, col, 0.4);
  embers(...up(p.x, p.y, 16), 30, col, { speed: 260, up: 90, size: 7 });
  flashLight(p.x, p.y, 520, col, 0.6);
  if (hooks.onWrath) hooks.onWrath(W, pt);
  if (has('b_bloodlust')) later(0.4, () => healPlayer(Math.round(val('b_bloodlust'))));
  switch (pt) {
    case 'fire': pyrefall(p, k, col); break;
    case 'storm': run.wrathActive = 3.4; run.wrathKind = 'storm'; run.wrathT = 0; run.wrathK = k; break;
    case 'frost': longWinter(p, k, col); break;
    case 'shadow': nightOfKnives(p, k, col); break;
    case 'blood': frenzy(p, k, col); break;
    default: flare(p, k, col);
  }
}

function flare(p, k, col) {
  audio.sfx('explode');
  hitstop(0.08);
  explosion(p.x, p.y, 190, col, true);
  fx.ring(p.x, p.y, 30, 200, '#fff3c4', 0.4, 8, true);
  aoe(p.x, p.y, 190, 80 * k, { kind: 'aoe', color: '#ffe9b0', knock: 560, heavy: true, each: (e) => stun(e, 1.2) });
}

function pyrefall(p, k, col) {
  const targets = shuffle(live());
  for (let i = 0; i < 12; i++) {
    later(0.18 + i * 0.12, () => {
      const L = live();
      let x, y;
      const e = targets[i % Math.max(1, targets.length)];
      if (e && !e.dead) { x = e.x + rand(-14, 14); y = e.y + rand(-14, 14); }
      else if (L.length) { const o = pick(L); x = o.x; y = o.y; }
      else { const a = rand(TAU), r = rand(60, 260); x = p.x + Math.cos(a) * r; y = p.y + Math.sin(a) * r; }
      fx.beam(x, y, x, y, '#ffe0a0', 0.16, 16, 520);
      later(0.08, () => {
        explosion(x, y, 84, col, i % 3 === 0);
        aoe(x, y, 84, 50 * k, { kind: 'aoe', color: '#ffb347', knock: 220, each: (o) => addBurn(o, 3) });
      });
    });
  }
}

function longWinter(p, k, col) {
  audio.sfx('freeze', { volume: 1 }); audio.sfx('shatter');
  fx.ring(p.x, p.y, 20, 620, '#dff6ff', 0.7, 8, true);
  for (let i = 0; i < 60; i++) {
    const a = rand(TAU), r = rand(20, 520);
    particle(P_GLOW, ...up(p.x + Math.cos(a) * r, p.y + Math.sin(a) * r, rand(10, 120)), rand(-40, 40), rand(10, 60), rand(1, 2.2), rand(2, 4), '#eaffff', { a: 0.9, drag: 0.5 });
  }
  for (const e of live()) {
    if (dist(p.x, p.y, e.x, e.y) > 720) continue;
    damageEnemy(e, 40 * k, { kind: 'aoe', color: '#dff6ff', noProc: true });
    if (e.dead) continue;
    e.freezeImmune = 0; e.frozen = 0;
    addChill(e, 99, true);
    e.frozen = e.boss ? 1.6 : 3.6;
    sparks(...up(e.x, e.y, e.r), 8, '#dff6ff', 220);
  }
}

function nightOfKnives(p, k, col) {
  const L = live().sort((a, b) => dist(p.x, p.y, a.x, a.y) - dist(p.x, p.y, b.x, b.y)).slice(0, 8);
  slowmo(1.2, 0.35);
  p.invuln = Math.max(p.invuln, 1.6);
  if (!L.length) { flare(p, k * 0.6, col); return; }
  const seq = [];
  for (let i = 0; i < Math.max(6, L.length); i++) seq.push(L[i % L.length]);
  seq.forEach((e, i) => later(0.06 + i * 0.1, () => {
    if (e.dead) return;
    // land beside the foe, on the floor: a foe at the rim has void on its far side
    let a = rand(TAU), lx = p.x, ly = p.y;
    for (let k = 0; k < 8; k++, a += TAU / 8) {
      const x = e.x + Math.cos(a) * (e.r + 18), y = e.y + Math.sin(a) * (e.r + 18);
      if (walkable(tileAt(G.room, x, y)) && walkable(tileAt(G.room, x + Math.cos(a) * p.r, y + Math.sin(a) * p.r))) { lx = x; ly = y; break; }
    }
    smoke(...up(p.x, p.y, 10), 3, '#1a0f24', { size: 12, a: 0.6 });
    p.x = lx; p.y = ly;
    resolveCircle(G.room, p);
    p.aim = Math.atan2(e.y - p.y, e.x - p.x);
    audio.sfx('teleport', { volume: 0.5, pitch: 1.3 });
    fx.slash(...up(e.x, e.y, e.r), p.aim + 1.57, 60, 2.4, col, 0.2, i % 2 ? 1 : -1);
    fx.slash(...up(e.x, e.y, e.r), p.aim - 0.6, 52, 2.0, '#f0a6ff', 0.2, i % 2 ? -1 : 1);
    damageEnemy(e, 55 * k, { kind: 'aoe', color: '#e8ccff', crit: true, angle: p.aim, knock: 120, noProc: true });
    sparks(...up(e.x, e.y, e.r), 10, '#f0a6ff', 300);
  }));
}

function frenzy(p, k, col) {
  audio.sfx('bossRoar', { volume: 0.5, pitch: 1.6 });
  explosion(p.x, p.y, 160, col, true);
  aoe(p.x, p.y, 160, 45 * k, { kind: 'aoe', color: '#ff9aa8', knock: 380, each: (e) => addRend(e) });
  p.frenzy = 6;
  floatText(...up(p.x, p.y, 80), 'FRENZY', '#ff9aa8', 18, { dur: 1.2 });
}

/** Per-frame upkeep for Wraths that last (Storm Crown, Feeding Frenzy). */
export function updateWrath(dt) {
  const run = G.run, p = G.player;
  if (!p) return;
  if (p.frenzy > 0) {
    p.frenzy -= dt;
    if (chance(dt * 24)) particle(P_GLOW, ...up(p.x + rand(-12, 12), p.y + rand(-8, 8), rand(4, 40)), rand(-20, 20), -60, 0.5, 4, '#ff3355', { a: 0.9 });
  }
  if (!run || !(run.wrathActive > 0)) return;
  run.wrathActive -= dt; run.wrathT -= dt;
  if (chance(dt * 30)) {
    const a = rand(TAU);
    fx.bolt(...up(p.x, p.y, 20), ...up(p.x + Math.cos(a) * 40, p.y + Math.sin(a) * 40, rand(0, 40)), '#fff6a0', 0.08, 1.5, 6);
  }
  if (run.wrathT <= 0 && run.wrathKind === 'storm') {
    run.wrathT = 0.22;
    const L = live().filter((e) => dist(p.x, p.y, e.x, e.y) < 560);
    for (let i = 0; i < Math.min(2, L.length); i++) {
      const e = pick(L);
      fx.strike(e.x, e.y);
      flashLight(e.x, e.y, 200, '#fff6a0', 0.18);
      damageEnemy(e, 20 * run.wrathK, { kind: 'bolt', color: '#fff6a0', noProc: true });
      if (!e.dead) { stun(e, 0.3); chainLightning(e, 10 * run.wrathK, 1); }
    }
    if (L.length) { audio.sfx('lightning', { volume: 0.6 }); shake(3); }
  }
}

export function resetWrath() { if (G.player) G.player.frenzy = 0; }
