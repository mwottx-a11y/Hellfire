// The hero ("Wick"): movement, three weapons, dash, cast, interaction and procedural character art.
import { G, hooks } from './state.js';
import { drawSprite, spriteReady, dirIndex, spriteAnchor, hasFrame } from './sprites.js';
import { TAU, clamp, lerp, rand, damp, angDiff, angTo, dist, dist2, chance, pick } from './util.js';
import { input, consume } from './input.js';
import { fx, sparks, embers, smoke, shake, hitstop, flashLight, drawGlow, drawFlame, shadow, light, particle, P_GLOW, P_SMOKE, worldToScreen, floatText, isoAngle, velAngle, groundAngle, up, PROJ_LIFT, ISO_X, ISO_Y, kick, springSq, sqX, sqY } from './gfx.js';
import { has, val, hasRune, slotPatron } from './boons.js';
import { rank, WEAPONS } from './meta.js';
import { moveEntity, inHazard, resolveCircle } from './world.js';
import {
  damageEnemy, damagePlayer, healPlayer, forArc, breakProps, nearestEnemy, aoe, explosion, lightningStrike, addBurn, addChill, addDoom, addRend,
  spawnProjectile, spawnZone, later, stun,
} from './combat.js';
import { audio } from './audio.js';
import { ARSENAL } from './arsenal.js';
import { doWrath, updateWrath, WRATH_MAX } from './wrath.js';
import { memento } from './meta.js';

const BLADE = [
  { dur: 0.25, hitAt: 0.07, dmg: 22, range: 84, arc: 2.1, lunge: 26, knock: 130, dir: 1 },
  { dur: 0.25, hitAt: 0.07, dmg: 24, range: 84, arc: 2.1, lunge: 26, knock: 130, dir: -1 },
  { dur: 0.42, hitAt: 0.15, dmg: 46, range: 104, arc: 1.25, lunge: 62, knock: 420, dir: 1, heavy: true },
];
const FIST = { dur: 0.15, hitAt: 0.045, dmg: 10, range: 58, arc: 1.8, lunge: 16, knock: 60 };
const FIST_END = { dur: 0.26, hitAt: 0.08, dmg: 24, range: 66, arc: 1.9, lunge: 30, knock: 340, heavy: true };

export function createPlayer(x, y) {
  const p = {
    x, y, r: 13, vx: 0, vy: 0, kx: 0, ky: 0,
    aim: -Math.PI / 2, moveAng: -Math.PI / 2, moving: false,
    state: 'idle', stateT: 0, dsT: 0, lift: 0, frenzy: 0, atk: null, combo: 0, comboT: 0, struck: false,
    hp: 100, stats: {}, invuln: 0, hurtT: 0, dead: false, deadT: 0,
    dashCharges: 1, dashRegen: 0, dashLock: 0, dashDir: 0, dashHit: null, dashTrail: 0, dashFrom: null,
    castCharges: 2, castRegen: 0, specialCd: 0,
    dodgeT: 0, riposteT: 0, umbral: 0, staticT: 2, orbit: null, hazT: 0,
    runPhase: 0, cape: [], ghostT: 0, stepT: 0, swingVis: 0, swingDir: 1, punchSide: 1,
    prompt: null, autoWalk: null, lock: 0,
  };
  for (let i = 0; i < 5; i++) p.cape.push({ x, y: y - 20 + i * 5 });
  G.player = p;
  recalcStats(true);
  return p;
}

export function recalcStats(fill) {
  const p = G.player;
  if (!p) return;
  const s = p.stats;
  const oldMax = s.maxHp || 0;
  s.maxHp = 100 + rank('vigor') * 10 + Math.round(val('b_vigor')) + ((G.run && G.run.bonusHp) || 0) + (memento('thimble') ? 20 : 0);
  s.dmg = (1 + rank('might') * 0.05) * (memento('crown') ? 1.1 : 1) * (memento('cage') ? 1.1 : 1);
  s.crit = 0.05 + rank('keen') * 0.03 + val('d_keen') / 100 + (hasRune('r_crit') ? 0.15 : 0);
  s.critMult = 1.6 + val('d_calm') / 100 + rank('edge') * 0.1;
  s.speed = 236 * (1 + val('s_quick') / 100) * (1 + rank('quick') * 0.04);
  s.atkSpeed = 1 + val('s_quick') / 100 + (hasRune('r_fury') ? 0.25 : 0) + (hasRune('r_flurry') ? 0.3 : 0) + (hasRune('r_hm_light') ? 0.3 : 0);
  s.castRegen = 3.4 / (memento('shell') ? 1.35 : 1);
  s.wrathRate = (1 + val('s_thunder') / 100) * (memento('note') ? 1.3 : 1) * (1 + rank('banked') * 0.1);
  s.dashMax = 1 + rank('swift');
  s.dashRegen = memento('hand') ? 0.47 : 0.72;
  s.castMax = 2 + rank('reservoir');
  const w = weapon();
  s.specialCd = (ARSENAL[w] ? ARSENAL[w].specialCd : w === 'chakram' ? 7 : 3) * (hasRune('r_swift') ? 0.65 : 1);
  if (fill) { p.hp = s.maxHp; p.dashCharges = s.dashMax; p.castCharges = s.castMax; }
  else if (s.maxHp > oldMax) p.hp += s.maxHp - oldMax;
  p.hp = Math.min(p.hp, s.maxHp);
}

const weapon = () => (G.run ? G.run.weapon : (G.meta && WEAPONS[G.meta.weapon] ? G.meta.weapon : 'blade'));
/** Dash Strike: an attack begun just after a dash hits half again as hard. */
export const dsMul = () => { const a = G.player && G.player.atk; return a && a.ds ? 1.5 : 1; };

export function slotMult(slot) {
  const p = G.player;
  let m = p.stats.dmg;
  if (slot === 'attack') {
    m *= 1 + (val('f_attack') + val('i_attack') + val('b_attack')) / 100;
    if (hasRune('r_heavy')) m *= 1.25;
    if (memento('whetstone')) m *= 1.15;
  } else if (slot === 'special') m *= 1 + (val('f_special') + val('i_special') + val('b_special')) / 100;
  if (has('b_supper') && p.hp < p.stats.maxHp * 0.4) m *= 1 + val('b_supper') / 100;
  return m;
}

/** Choose where to aim: mouse if active, else the best nearby enemy, else the movement direction. */
export function getAim(range) {
  const p = G.player;
  if (input.aimActive) {
    const [sx, sy] = worldToScreen(...up(p.x, p.y, 16));
    return groundAngle(input.aimX * G.view.dpr - sx, input.aimY * G.view.dpr - sy);
  }
  const ref = p.moving ? p.moveAng : p.aim;
  let best = null, bs = 1e9;
  for (const e of G.enemies) {
    if (e.dead || e.spawnT > 0 || e.untargetable) continue;
    const d = dist(p.x, p.y, e.x, e.y) - e.r;
    if (d > range) continue;
    const a = Math.abs(angDiff(ref, angTo(p.x, p.y, e.x, e.y)));
    const score = d * (1 + (p.moving ? 0.9 : 0.35) * a / Math.PI);
    if (score < bs) { bs = score; best = e; }
  }
  if (best) return angTo(p.x, p.y, best.x, best.y);
  // nothing to fight: swing at breakables if any are close
  let bp = null, bd = 110 * 110;
  if (G.room) for (const pr of G.room.props) if (pr.breakable && !pr.dead) { const d = dist2(p.x, p.y, pr.x, pr.y); if (d < bd) { bd = d; bp = pr; } }
  if (bp) return angTo(p.x, p.y, bp.x, bp.y);
  return p.moving ? p.moveAng : p.aim;
}

export function strike(slot, base, range, arc, knock, heavy, angle) {
  const p = G.player;
  const um = p.umbral > 0;
  const mult = slotMult(slot) * (um ? 1 + val('d_dash') / 100 : 1) * (slot === 'attack' ? dsMul() : 1);
  let n = 0;
  forArc(p.x, p.y, angle, range, arc, (e) => {
    const a = angTo(p.x, p.y, e.x, e.y);
    if (damageEnemy(e, base * mult, { kind: slot, slot, angle: a, knock, heavy, crit: um || undefined }) > 0) n++;
  });
  breakProps(p.x + Math.cos(angle) * range * 0.6, p.y + Math.sin(angle) * range * 0.6, range * 0.55);
  if (n && um) p.umbral = 0;
  return n;
}

// ---------------------------------------------------------------------------------------------
// Actions
// ---------------------------------------------------------------------------------------------
function startAttack() {
  const p = G.player, w = weapon(), sp = p.stats.atkSpeed;
  p.state = 'attack'; p.stateT = 0; p.struck = false;
  const ds = p.dsT > 0; p.dsT = 0;
  if (ARSENAL[w]) ARSENAL[w].start(p, sp);
  else if (w === 'blade') {
    const d = BLADE[p.combo];
    const wide = hasRune('r_wide') ? 1.25 : 1;
    p.aim = getAim(d.range * wide + 150);
    p.atk = { dur: d.dur / sp, hitAt: d.hitAt / sp, dmg: d.dmg * (wide > 1 ? 1.1 : 1), range: d.range * wide, arc: Math.min(TAU, d.arc * wide), lunge: d.lunge, knock: d.knock * (hasRune('r_heavy') ? 1.5 : 1), dir: d.dir, heavy: d.heavy, step: p.combo };
  } else if (w === 'fists') {
    const last = p.combo === 4;
    const d = last ? FIST_END : FIST;
    const reach = hasRune('r_reach') ? 1.4 : 1;
    p.aim = getAim(d.range * reach + 130);
    p.punchSide = -p.punchSide;
    p.atk = { dur: d.dur / sp, hitAt: d.hitAt / sp, dmg: d.dmg, range: d.range * reach, arc: d.arc, lunge: d.lunge * (reach > 1 ? 1.9 : 1), knock: d.knock * (hasRune('r_heavy') ? 1.5 : 1), heavy: d.heavy, step: p.combo, dir: p.punchSide };
  } else {
    p.aim = getAim(430);
    p.atk = { dur: 0.3 / sp, hitAt: 0.06 / sp, lunge: 0, step: 0, dir: 1 };
  }
  p.swingDir = p.atk.dir;
  if (ds) {
    p.atk.ds = true;
    p.atk.lunge = (p.atk.lunge || 0) + 34;
    const col = slotColor('dash', '#ffb35a');
    fx.ring(...up(p.x, p.y, 14), 6, 46, col, 0.2, 3);
    sparks(...up(p.x, p.y, 14), 6, col, 220, { dir: p.aim, spread: 0.8 });
    audio.sfx('dashStrike', { volume: 0.7 });
  }
}

function attackHit() {
  const p = G.player, a = p.atk, w = weapon();
  p.struck = true;
  if (ARSENAL[w]) ARSENAL[w].hit(p);
  else if (w === 'blade') {
    const col = slotColor('attack', '#ffb35a');
    if (a.heavy) { fx.thrust(...up(p.x, p.y, 14), p.aim, a.range + 16, col, 0.22, 20); fx.slash(...up(p.x, p.y, 14), p.aim, a.range, a.arc, col, 0.2, a.dir, 0.5); }
    else fx.slash(...up(p.x, p.y, 14), p.aim, a.range, a.arc, col, 0.2, a.dir);
    audio.sfx(a.heavy ? 'swing3' : a.step ? 'swing2' : 'swing1');
    const n = strike('attack', a.dmg, a.range, a.arc, a.knock, a.heavy, p.aim);
    if (a.heavy && hasRune('r_wave')) {
      spawnProjectile({
        team: 'player', x: p.x + Math.cos(p.aim) * 40, y: p.y + Math.sin(p.aim) * 40, angle: p.aim, speed: 560, r: 30, life: 0.55, pierce: true,
        dmg: 30 * slotMult('attack') * dsMul(), kind: 'attack', slot: 'attack', color: col, knock: 160, draw: drawWave,
      });
    }
    if (a.heavy) shake(n ? 5 : 2);
  } else if (w === 'fists') {
    const col = slotColor('attack', '#ffb35a');
    fx.thrust(...up(p.x + Math.cos(p.aim + 1.57 * a.dir) * 7, p.y + Math.sin(p.aim + 1.57 * a.dir) * 7, 16), p.aim, a.range + 6, col, 0.13, a.heavy ? 18 : 11);
    audio.sfx(a.heavy ? 'swing3' : 'punch', { pitch: a.heavy ? 1 : 1 + a.step * 0.04 });
    strike('attack', a.dmg, a.range, a.arc, a.knock, a.heavy, p.aim);
    if (a.heavy && hasRune('r_quake')) {
      fx.ring(p.x, p.y, 12, 100, col, 0.3, 7, true); audio.sfx('slam', { volume: 0.7 }); shake(7);
      aoe(p.x, p.y, 100, 30 * slotMult('attack'), { kind: 'aoe', knock: 240, color: col });
    }
  } else {
    throwChakram(p.aim, 1);
    if (hasRune('r_split')) { throwChakram(p.aim - 0.32, 0.6); throwChakram(p.aim + 0.32, 0.6); }
    audio.sfx('chakramThrow');
  }
}

function throwChakram(angle, scale) {
  const p = G.player;
  const big = hasRune('r_big');
  spawnProjectile({
    team: 'player', x: p.x + Math.cos(angle) * 18, y: p.y + Math.sin(angle) * 18, angle, speed: 690, r: big ? 22 : 14, life: 5,
    pierce: true, ghost: true, dmg: 15 * scale * (big ? 1.4 : 1) * dsMul(), color: slotColor('attack', '#ffb35a'), back: false, travelled: 0, spin: rand(TAU), breaks: true,
    update(pr, dt) {
      pr.spin += dt * 24;
      const pl = G.player;
      if (!pr.back) {
        const sp = Math.hypot(pr.vx, pr.vy);
        pr.travelled += sp * dt;
        const k = Math.max(0, 1 - 2.6 * dt); pr.vx *= k; pr.vy *= k;
        const wallAhead = G.room && (G.room.tiles && (blocked(pr.x + pr.vx * 0.04, pr.y + pr.vy * 0.04)));
        if (sp < 130 || pr.travelled > 330 || wallAhead) { pr.back = true; pr.hit.clear(); if (wallAhead) sparks(pr.x, pr.y, 5, pr.color, 200); }
      } else {
        const a = angTo(pr.x, pr.y, pl.x, pl.y);
        const sp = Math.min(900, Math.hypot(pr.vx, pr.vy) + 2600 * dt);
        pr.vx = Math.cos(a) * sp; pr.vy = Math.sin(a) * sp;
        if (dist2(pr.x, pr.y, pl.x, pl.y) < 26 * 26) { pr.dead = true; audio.sfx('chakramCatch', { volume: 0.4 }); }
      }
      if (chance(dt * 30)) particle(P_GLOW, ...up(pr.x, pr.y, PROJ_LIFT), 0, 0, 0.2, pr.r * 0.5, pr.color);
    },
    onHit(pr, e) {
      const mult = slotMult('attack') * (pr.back && hasRune('r_return') ? 2 : 1);
      const um = G.player.umbral > 0;
      damageEnemy(e, pr.dmg * mult * (um ? 1 + val('d_dash') / 100 : 1), { kind: 'attack', slot: 'attack', angle: Math.atan2(pr.vy, pr.vx), knock: 70, crit: um || undefined, color: pr.color });
      if (um) G.player.umbral = 0;
      return true;
    },
    onDeath() { /* silent */ },
    draw: drawChakram,
  });
}
const blocked = (x, y) => { const r = G.room; const c = Math.floor(x / 48), rr = Math.floor(y / 48); return c < 0 || rr < 0 || c >= r.W || rr >= r.H || r.tiles[rr * r.W + c] === 2; };

function startSpecial() {
  const p = G.player, w = weapon();
  p.specialCd = p.stats.specialCd;
  const col = slotColor('special', '#ff7a2a');
  if (ARSENAL[w]) ARSENAL[w].special(p);
  else if (w === 'blade') {
    p.state = 'special'; p.stateT = 0; p.struck = false;
    p.atk = { dur: 0.44, hitAt: 0.09, second: hasRune('r_spin') ? 0.27 : 0, col };
    audio.sfx('swing3'); audio.sfx('fireWhoosh', { volume: 0.7 });
  } else if (w === 'fists') {
    p.aim = getAim(260);
    p.state = 'special'; p.stateT = 0; p.struck = false;
    p.atk = { dur: 0.24, col, hitSet: new Set() };
    p.invuln = Math.max(p.invuln, 0.34);
    audio.sfx('charge', { pitch: 1.4, volume: 0.8 }); audio.sfx('fireWhoosh');
  } else {
    const long = hasRune('r_orbit');
    p.orbit = { t: 0, dur: long ? 6.4 : 3.2, n: long ? 4 : 3, col, hits: new Map() };
    audio.sfx('chakramThrow', { pitch: 0.7 }); audio.sfx('fireWhoosh', { volume: 0.6 });
    fx.ring(...up(p.x, p.y, 12), 10, 80, col, 0.3, 5);
  }
  if (hooks.onHud) hooks.onHud();
}

function specialUpdate(dt) {
  const p = G.player, a = p.atk, w = weapon();
  if (ARSENAL[w]) { if (ARSENAL[w].specialUpdate) ARSENAL[w].specialUpdate(p, dt); }
  else if (w === 'blade') {
    const big = hasRune('r_spin');
    const R = big ? 142 : 106;
    const doHit = () => {
      fx.slash(...up(p.x, p.y, 12), p.aim, R, TAU * 0.98, a.col, 0.3, 1, 0.45);
      fx.ring(p.x, p.y, 20, R, a.col, 0.3, 6, true);
      embers(...up(p.x, p.y, 10), 10, a.col, { speed: 240, up: 10, size: 6 });
      flashLight(p.x, p.y, R * 2.2, a.col, 0.3);
      shake(6);
      const um = p.umbral > 0;
      const mult = slotMult('special') * (um ? 1 + val('d_dash') / 100 : 1);
      let n = 0;
      for (const e of G.enemies.slice()) {
        if (e.dead || dist(p.x, p.y, e.x, e.y) > R + e.r) continue;
        const ang = angTo(p.x, p.y, e.x, e.y);
        if (damageEnemy(e, 48 * mult, { kind: 'special', slot: 'special', angle: big ? ang + Math.PI : ang, knock: big ? 200 : 320, heavy: true, crit: um || undefined }) > 0) n++;
      }
      if (n && um) p.umbral = 0;
      breakProps(p.x, p.y, R);
    };
    if (!p.struck && p.stateT >= a.hitAt) { p.struck = true; doHit(); }
    if (a.second && !a.did2 && p.stateT >= a.second) { a.did2 = true; audio.sfx('swing2'); doHit(); }
  } else if (w === 'fists') {
    const sp = 150 / a.dur;
    moveEntity(G.room, p, Math.cos(p.aim) * sp * dt, Math.sin(p.aim) * sp * dt);
    p.ghostT -= dt;
    if (p.ghostT <= 0) { p.ghostT = 0.03; addGhost(a.col); }
    const mult = slotMult('special') * (hasRune('r_meteor') ? 1.8 : 1);
    for (const e of G.enemies.slice()) {
      if (e.dead || a.hitSet.has(e) || dist(p.x, p.y, e.x, e.y) > 44 + e.r) continue;
      a.hitSet.add(e);
      damageEnemy(e, 44 * mult, { kind: 'special', slot: 'special', angle: p.aim, knock: 380, heavy: true });
    }
    breakProps(p.x, p.y, 40);
    if (p.stateT >= a.dur && !p.struck) {
      p.struck = true;
      fx.thrust(...up(p.x, p.y, 16), -Math.PI / 2, 70, a.col, 0.25, 22);
      if (hasRune('r_meteor')) { explosion(p.x, p.y, 95, a.col); aoe(p.x, p.y, 95, 30 * slotMult('special'), { kind: 'aoe', knock: 260, color: a.col }); }
    }
  }
}

function updateOrbit(dt) {
  const p = G.player, o = p.orbit;
  if (!o) return;
  o.t += dt;
  if (o.t >= o.dur) { p.orbit = null; return; }
  const R = 74, mult = slotMult('special');
  for (let i = 0; i < o.n; i++) {
    const a = o.t * 6.4 + (i / o.n) * TAU;
    const x = p.x + Math.cos(a) * R, y = p.y + Math.sin(a) * R;
    for (const e of G.enemies.slice()) {
      if (e.dead || dist(x, y, e.x, e.y - e.r * 0.5) > 20 + e.r) continue;
      const last = o.hits.get(e) || -9;
      if (G.time - last < 0.3) continue;
      o.hits.set(e, G.time);
      damageEnemy(e, 11 * mult, { kind: 'special', slot: 'special', angle: a + Math.PI / 2, knock: 80, color: o.col });
    }
    breakProps(x, y, 16);
  }
}

function doCast() {
  const p = G.player;
  p.castCharges--;
  if (p.castRegen <= 0) p.castRegen = p.stats.castRegen;
  p.aim = getAim(600);
  const patron = slotPatron('cast');
  const x = p.x + Math.cos(p.aim) * 16, y = p.y + Math.sin(p.aim) * 16;
  const m = p.stats.dmg * (has('b_supper') && p.hp < p.stats.maxHp * 0.4 ? 1 + val('b_supper') / 100 : 1);
  audio.sfx('cast');
  p.kx -= Math.cos(p.aim) * 70; p.ky -= Math.sin(p.aim) * 70;
  const base = { team: 'player', x, y, angle: p.aim, kind: 'cast', slot: 'cast' };
  if (patron === 'fire') {
    const d = val('f_cast') * m;
    spawnProjectile(Object.assign(base, {
      speed: 500, r: 11, life: 1.4, color: '#ff7a2a', draw: drawBolt,
      onHit() { return false; },
      onDeath(pr) { explosion(pr.x, pr.y, 115, '#ff7a2a'); aoe(pr.x, pr.y, 115, d, { kind: 'cast', color: '#ffb347', knock: 200, each: (e) => addBurn(e, 2) }); },
    }));
  } else if (patron === 'storm') {
    const d = val('s_cast') * m;
    spawnProjectile(Object.assign(base, {
      speed: 150, r: 15, life: 4.6, pierce: true, ghost: false, color: '#7fe7ff', zap: 0.1, draw: drawBall,
      onHit() { return true; },
      update(pr, dt) {
        pr.zap -= dt;
        if (pr.zap > 0) return;
        pr.zap = 0.3;
        let n = 0;
        for (const e of G.enemies.slice()) {
          if (n >= 3 || e.dead || e.spawnT > 0 || dist(pr.x, pr.y, e.x, e.y) > 140 + e.r) continue;
          n++;
          fx.bolt(...up(pr.x, pr.y, PROJ_LIFT), ...up(e.x, e.y, e.r), '#bfefff', 0.14, 2, 10);
          damageEnemy(e, d, { kind: 'bolt', color: '#bfefff', noProc: true });
        }
        if (n) { audio.sfx('lightning', { volume: 0.3, pitch: 1.3 }); flashLight(pr.x, pr.y, 140, '#bfefff', 0.12, 0.6); }
      },
      onDeath(pr) { sparks(pr.x, pr.y, 10, '#bfefff', 260); },
    }));
  } else if (patron === 'frost') {
    const d = val('i_cast') * m;
    spawnProjectile(Object.assign(base, {
      speed: 940, r: 10, life: 0.8, pierce: true, color: '#8fd8ff', draw: drawLance,
      onHit(pr, e) { damageEnemy(e, d, { kind: 'cast', slot: 'cast', angle: pr.angle, knock: 120, color: '#bfeeff' }); addChill(e, 6); return true; },
    }));
  } else if (patron === 'shadow') {
    const d = val('d_cast') * m;
    for (let i = -1; i <= 1; i++) {
      spawnProjectile(Object.assign({}, base, {
        angle: p.aim + i * 0.42, speed: 560, r: 7, life: 1.6, color: '#b06bff', draw: drawKnife,
        update(pr, dt) {
          const t = nearestEnemy(pr.x, pr.y, 360);
          if (t && pr.t > 0.08) {
            const sp = Math.hypot(pr.vx, pr.vy), a = Math.atan2(pr.vy, pr.vx);
            const na = a + clamp(angDiff(a, angTo(pr.x, pr.y, t.x, t.y)), -7 * dt, 7 * dt);
            pr.vx = Math.cos(na) * sp; pr.vy = Math.sin(na) * sp; pr.angle = na;
          }
        },
        onHit(pr, e) { damageEnemy(e, d, { kind: 'cast', slot: 'cast', angle: pr.angle, knock: 50, critBonus: 0.25, color: '#d8a8ff' }); return false; },
      }));
    }
  } else if (patron === 'blood') {
    const d = val('b_cast') * m;
    spawnProjectile(Object.assign(base, {
      speed: 560, r: 9, life: 1.3, color: '#ff3355', draw: drawBolt,
      onHit(pr, e) {
        damageEnemy(e, d, { kind: 'cast', slot: 'cast', angle: pr.angle, knock: 40, color: '#ff9aa8' });
        if (!e.dead) { e.leech = { t: 5, tick: 0.5, dmg: d * 0.5, healed: 0 }; audio.sfx('leech'); }
        return false;
      },
    }));
  } else {
    spawnProjectile(Object.assign(base, {
      speed: 660, r: 9, life: 1.2, dmg: 46 * m, color: '#ff5a8a', draw: drawBolt, knock: 160,
      onDeath(pr, impact) { if (impact) { sparks(pr.x, pr.y, 8, '#ff9ab8', 260); fx.blast(pr.x, pr.y, 26, '#ff5a8a', 0.2); audio.sfx('castHit', { volume: 0.7 }); } },
    }));
  }
  embers(x, y, 5, slotColor('cast', '#ff5a8a'), { speed: 90, up: 10 });
  if (hooks.onHud) hooks.onHud();
}

function startDash() {
  const p = G.player;
  p.dashCharges--;
  p.dashLock = 0.1;
  p.state = 'dash'; p.stateT = 0;
  p.dashDir = p.moving ? p.moveAng : p.aim;
  p.aim = p.dashDir;
  p.invuln = Math.max(p.invuln, 0.27); p.dodgeT = 0.24;
  p.dashHit = new Set(); p.dashTrail = 0; p.dashFrom = { x: p.x, y: p.y };
  p.atk = null;
  audio.sfx('dash');
  smoke(...up(p.x, p.y, 4), 3, '#3a2a30', { size: 9, a: 0.4 });
  const patron = slotPatron('dash');
  if (patron === 'storm') { const d = val('s_dash') * p.stats.dmg, x = p.x, y = p.y; later(0.06, () => lightningStrike(x, y, d, 84)); }
  if (hooks.onHud) hooks.onHud();
}
function endDash() {
  const p = G.player;
  p.state = 'idle'; p.stateT = 0;
  p.dsT = 0.3;
  const patron = slotPatron('dash');
  const m = p.stats.dmg;
  if (patron === 'storm') lightningStrike(p.x, p.y, val('s_dash') * m, 84);
  else if (patron === 'frost') {
    audio.sfx('freeze', { volume: 0.5, pitch: 1.2 });
    fx.ring(p.x, p.y, 10, 115, '#bfeeff', 0.3, 6, true);
    sparks(...up(p.x, p.y, 6), 12, '#dff6ff', 260);
    flashLight(p.x, p.y, 200, '#8fd8ff', 0.25);
    aoe(p.x, p.y, 115, val('i_dash') * m, { kind: 'aoe', color: '#bfeeff', each: (e) => addChill(e, 4) });
  } else if (patron === 'shadow') { p.umbral = 2.2; }
}

export function addGhost(color) {
  const p = G.player;
  const x = p.x, y = p.y, flip = Math.cos(p.aim) >= 0 ? 1 : -1;
  if (spriteReady('wick')) {
    const dir = p.sprDir || 0, fr = p.state === 'dash' ? 'dash' : 'attack', o = { tint: color, tintA: 1 };
    fx.ghost((c) => drawSprite(c, 'wick', fr, dir, x, y, o), 0.26, x, y);
    return;
  }
  fx.ghost((c) => drawSilhouette(c, x, y, flip, color), 0.26, x, y);
}

// ---------------------------------------------------------------------------------------------
// Update
// ---------------------------------------------------------------------------------------------
export function updatePlayer(dt) {
  const p = G.player, room = G.room, s = p.stats;
  if (!p) return;
  if (p.dead) { p.deadT += dt; updateCape(p, dt); return; }
  p.invuln -= dt; p.hurtT -= dt; p.specialCd -= dt; p.dashLock -= dt; p.umbral -= dt; p.lock -= dt; p.dsT -= dt; p.dodgeT -= dt; p.riposteT -= dt;
  if (p.state !== 'special') p.lift = 0;
  // squash-and-stretch: a hop of anticipation on each swing, flattened into a smear while dashing
  if (p.sqState !== p.state) { if (p.state === 'attack' || p.state === 'special') kick(p, 3); p.sqState = p.state; }
  springSq(p, dt, p.state === 'dash' ? 0.22 : 0);
  // recharge
  if (p.dashCharges < s.dashMax) { p.dashRegen += G.run && !G.enemies.length ? dt * 1.8 : dt; if (p.dashRegen >= s.dashRegen) { p.dashRegen = 0; p.dashCharges++; if (hooks.onHud) hooks.onHud(); } } else p.dashRegen = 0;
  if (p.castCharges < s.castMax) { p.castRegen -= dt; if (p.castRegen <= 0) { p.castCharges++; p.castRegen = p.castCharges < s.castMax ? s.castRegen : 0; if (hooks.onHud) hooks.onHud(); } }
  if (p.comboT > 0) { p.comboT -= dt; if (p.comboT <= 0) p.combo = 0; }

  // scripted walk (entering a room)
  let mx = input.mx, my = input.my;
  if (p.autoWalk) {
    const d = dist(p.x, p.y, p.autoWalk.x, p.autoWalk.y);
    if (d < 8 || (p.autoWalk.t -= dt) <= 0) p.autoWalk = null;
    else { mx = (p.autoWalk.x - p.x) / d * 0.8; my = (p.autoWalk.y - p.y) / d * 0.8; }
  } else if (p.lock > 0 || G.uiOpen) { mx = 0; my = 0; }
  const ml = Math.hypot(mx, my);
  p.moving = ml > 0.05;
  if (p.moving) p.moveAng = Math.atan2(my, mx);
  const canAct = !p.autoWalk && p.lock <= 0 && !G.uiOpen;

  // --- interaction ---
  p.prompt = null;
  let near = null, nd = 1e9;
  for (const it of G.interactables) {
    if (it.dead || it.disabled) continue;
    const d = dist(p.x, p.y, it.x, it.y);
    if (d < it.r && d < nd) { nd = d; near = it; }
  }
  if (near && canAct) {
    if (near.auto) { near.use(near); }
    else {
      p.prompt = near;
      if (input.buf.interact > 0) { consume('interact'); consume('attack'); input.attack = false; near.use(near); }
    }
  }
  if (G.uiOpen) { p.state = p.state === 'dash' ? 'dash' : 'idle'; }

  // --- dash ---
  const A = ARSENAL[weapon()];
  if (canAct && input.buf.dash > 0 && p.dashCharges >= 1 && p.dashLock <= 0 && p.state !== 'dash' && !(p.state === 'special' && (weapon() === 'fists' || (A && A.lockDash)))) {
    consume('dash'); startDash();
  }
  // --- cast ---
  if (canAct && input.buf.cast > 0 && p.castCharges >= 1 && p.state !== 'dash') { consume('cast'); doCast(); }
  else if (input.buf.cast > 0 && p.castCharges < 1 && canAct) { consume('cast'); audio.sfx('uiDeny', { volume: 0.5 }); }
  // --- special ---
  if (canAct && input.buf.special > 0 && p.state !== 'dash' && p.state !== 'special') {
    if (p.specialCd <= 0 && !(weapon() === 'chakram' && p.orbit)) { consume('special'); startSpecial(); }
  }
  // --- wrath ---
  if (canAct && input.buf.wrath > 0) { consume('wrath'); if (G.run && G.run.wrath >= WRATH_MAX && p.state !== 'dash') doWrath(); else audio.sfx('uiDeny', { volume: 0.4 }); }
  // --- attack ---
  if (canAct && p.state === 'idle' && (input.attack || input.buf.attack > 0) && !p.prompt) { consume('attack'); startAttack(); }

  // --- state machine ---
  let speedMul = 1;
  p.stateT += dt;
  if (p.state === 'dash') {
    const dur = 0.17, sp = 178 / dur;
    const ox = p.x, oy = p.y;
    moveEntity(room, p, Math.cos(p.dashDir) * sp * dt, Math.sin(p.dashDir) * sp * dt);
    p.ghostT -= dt;
    if (p.ghostT <= 0) { p.ghostT = 0.028; addGhost(slotColor('dash', '#ffb35a')); }
    const patron = slotPatron('dash');
    if (patron === 'fire') {
      p.dashTrail += dist(ox, oy, p.x, p.y);
      if (p.dashTrail > 30) {
        p.dashTrail = 0;
        spawnZone({ x: p.x, y: p.y, r: 27, dur: 2.3, dmg: val('f_dash') * s.dmg, color: '#ff7a2a', each: (e) => addBurn(e, 1) });
      }
    } else if (patron === 'blood') {
      for (const e of G.enemies.slice()) {
        if (e.dead || p.dashHit.has(e) || dist(p.x, p.y, e.x, e.y) > 30 + e.r) continue;
        p.dashHit.add(e);
        damageEnemy(e, val('b_dash') * s.dmg, { kind: 'dash', angle: p.dashDir, knock: 120, color: '#ff9aa8' });
        addRend(e);
        fx.slash(...up(e.x, e.y, e.r), p.dashDir + 1.57, 34, 2.2, '#ff3355', 0.18, 1);
      }
    }
    if (p.stateT >= dur) endDash();
    speedMul = 0;
  } else if (p.state === 'attack' && A && A.update) {
    // weapons with their own attack timing (the bow is drawn while the button is held)
    const held = canAct && input.attack;
    speedMul = A.atkMove;
    if (A.update(p, dt, held)) {
      p.state = 'idle'; p.stateT = 0;
      if (canAct && input.attack && !p.prompt) startAttack();
    }
  } else if (p.state === 'attack') {
    const a = p.atk;
    // lunge toward the aim direction early in the swing, unless already on top of the target
    if (a.lunge && p.stateT < a.dur * 0.45) {
      const tgt = nearestEnemy(p.x + Math.cos(p.aim) * 30, p.y + Math.sin(p.aim) * 30, 70);
      const close = tgt && dist(p.x, p.y, tgt.x, tgt.y) < tgt.r + p.r + 16;
      if (!close) { const sp = a.lunge / (a.dur * 0.45); moveEntity(room, p, Math.cos(p.aim) * sp * dt, Math.sin(p.aim) * sp * dt); }
    }
    if (!p.struck && p.stateT >= a.hitAt) attackHit();
    speedMul = A ? A.atkMove : weapon() === 'chakram' ? 0.6 : 0.22;
    if (p.stateT >= a.dur) {
      const w = weapon();
      const len = A ? A.comboLen : w === 'blade' ? 3 : w === 'fists' ? 5 : 1;
      p.combo = (p.combo + 1) % len; p.comboT = 0.5;
      p.state = 'idle'; p.stateT = 0;
      if (canAct && (input.attack || input.buf.attack > 0) && !p.prompt) { consume('attack'); startAttack(); speedMul = A ? A.atkMove : 0.22; }
    }
  } else if (p.state === 'special') {
    specialUpdate(dt);
    speedMul = A ? A.specMove : weapon() === 'fists' ? 0 : 0.55;
    if (p.stateT >= p.atk.dur + (weapon() === 'fists' ? 0.08 : 0)) { p.state = 'idle'; p.stateT = 0; p.lift = 0; }
  }
  updateOrbit(dt);
  updateWrath(dt);

  // --- movement (a brisker walk once the chamber is won) ---
  const calm = G.run && !G.enemies.length && G.run.phase !== 'fight' && G.run.phase !== 'bossintro';
  if (calm) speedMul *= 1.28;
  const tvx = mx * s.speed * speedMul, tvy = my * s.speed * speedMul;
  const k = damp(p.moving ? 22 : 16, dt);
  p.vx = lerp(p.vx, tvx, k); p.vy = lerp(p.vy, tvy, k);
  const kd = Math.max(0, 1 - 9 * dt);
  p.kx *= kd; p.ky *= kd;
  if (p.state !== 'dash') moveEntity(room, p, (p.vx + p.kx) * dt, (p.vy + p.ky) * dt);
  // idle facing follows targets so the hero always "looks" at danger
  if (p.state === 'idle' && canAct) {
    const want = getAim(A ? A.aimRange : weapon() === 'chakram' ? 430 : 240);
    p.aim += angDiff(p.aim, want) * damp(16, dt);
  }
  const spd = Math.hypot(p.vx, p.vy);
  if (spd > 30) {
    p.runPhase += dt * spd * 0.062;
    p.stepT -= dt * spd / 236;
    if (p.stepT <= 0) { p.stepT = 0.2; particle(P_SMOKE, p.x - p.vx * 0.03, p.y, rand(-10, 10), -8, 0.4, 5, '#5a4a48', { a: 0.25 }); }
  } else p.runPhase = lerp(p.runPhase, Math.round(p.runPhase / Math.PI) * Math.PI, damp(10, dt));

  // --- hazards underfoot ---
  if (p.state !== 'dash' && G.mode === 'run' && inHazard(room, p.x, p.y)) {
    p.hazT -= dt;
    if (p.hazT <= 0) {
      p.hazT = 0.12;
      if (damagePlayer(6 * (G.run ? G.run.dmgScale : 1), { hazard: true })) { audio.sfx('lavaSizzle'); embers(p.x, p.y, 8, room.biome.hazardHot, { speed: 90, up: 80 }); }
    }
  }
  // --- passive: static charge ---
  if (has('s_static') && G.enemies.length) {
    p.staticT -= dt;
    if (p.staticT <= 0) {
      p.staticT = 3.5;
      const live = G.enemies.filter((e) => !e.dead && !(e.spawnT > 0) && !e.untargetable);
      if (live.length) { const e = pick(live); lightningStrike(e.x, e.y, val('s_static') * s.dmg, 70); }
    }
  }
  updateCape(p, dt);
}

function updateCape(p, dt) {
  const ax = p.x - Math.cos(p.aim) * 3, ay = p.y - 23;
  const c = p.cape;
  c[0].x = ax; c[0].y = ay;
  const sp = Math.hypot(p.vx, p.vy) + (p.state === 'dash' ? 900 : 0);
  const dir = p.state === 'dash' ? p.dashDir : Math.atan2(p.vy, p.vx);
  const pull = Math.min(1, sp / 260);
  for (let i = 1; i < c.length; i++) {
    const seg = 6.5;
    const tx = c[i - 1].x - Math.cos(dir) * seg * pull + Math.sin(G.time * 5 + i * 1.3) * 0.7 * (1 - pull * 0.5);
    const ty = c[i - 1].y - Math.sin(dir) * seg * pull * 0.6 + seg * (1 - pull * 0.45);
    const k = damp(26 - i * 3.5, dt);
    c[i].x = lerp(c[i].x, tx, k); c[i].y = lerp(c[i].y, ty, k);
  }
}

// ---------------------------------------------------------------------------------------------
// Drawing
// ---------------------------------------------------------------------------------------------
const PATRON_COL = { fire: '#ff7a2a', storm: '#ffe14a', frost: '#8fd8ff', shadow: '#b06bff', blood: '#ff3355' };
export function slotColor(slot, fallback) { const pt = slotPatron(slot); return pt ? PATRON_COL[pt] : fallback; }

function drawSilhouette(c, x, y, flip, color) {
  c.fillStyle = color;
  c.beginPath();
  c.moveTo(x - 9, y - 4); c.lineTo(x - 8 - flip * 5, y - 22); c.quadraticCurveTo(x - 10, y - 42, x, y - 43);
  c.quadraticCurveTo(x + 10, y - 42, x + 8 - flip * 5, y - 22); c.lineTo(x + 9, y - 4); c.closePath(); c.fill();
}

const SPR_O = { sy: 1, tint: null, tintA: 0 }, SPR_AN = [0, 0], GEAR_O = { scale: 1 };

export function drawPlayer(c) {
  const p = G.player;
  if (!p) return;
  const t = G.time;
  const hurt = p.hurtT > 0;
  const C = (col) => (hurt ? '#ffffff' : col);
  const w = weapon();
  let x = p.x, y = p.y;
  // The body is drawn upright, so from here on the aim and dash directions are the angles they have on screen.
  const worldAim = p.aim, worldDash = p.dashDir, svx = (p.vx + p.vy) * ISO_X;
  p.aim = isoAngle(worldAim); p.dashDir = isoAngle(worldDash || 0);
  const ca = Math.cos(p.aim), sa = Math.sin(p.aim);
  const flip = ca >= 0 ? 1 : -1;
  const spd = Math.hypot(p.vx, p.vy);
  const run = Math.min(1, spd / 200);
  const bob = Math.abs(Math.sin(p.runPhase)) * 2.2 * run + Math.sin(t * 2.6) * 0.7 * (1 - run);
  if (p.dead) {
    // collapse into embers
    const k = Math.min(1, p.deadT / 0.9);
    c.globalAlpha = 1 - k;
    y += k * 6;
  } else if (p.invuln > 0 && p.state !== 'dash' && !hurt && Math.sin(t * 40) > 0.2) c.globalAlpha = 0.55;
  const lift = p.lift || 0;
  shadow(c, x, y + 1, 13 * (1 - lift / 200), 5.5 * (1 - lift / 200), 0.4);
  // a warm ring at Wick's feet while foes are about, so the eye finds the hero first in a crowd
  if (G.enemies.length && !p.dead) {
    const near = p.riposteT > 0;
    c.globalCompositeOperation = 'lighter';
    c.strokeStyle = near ? '#fff3c4' : '#ffb35a'; c.lineWidth = near ? 2.4 : 1.6; c.globalAlpha = near ? 0.9 : 0.5;
    c.beginPath(); c.ellipse(x, y + 1, 18, 9.4, 0, 0, TAU); c.stroke();
    c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  }
  // the whole figure, weapon and all, squashes about the feet
  const sq = p.sq || 0;
  c.save(); c.translate(x, y); c.scale(sqX(sq), sqY(sq)); c.translate(-x, -y);
  if (lift) { c.save(); c.translate(0, -lift); }
  // aura when empowered
  if (p.umbral > 0) { c.globalCompositeOperation = 'lighter'; drawGlow(c, x, y - 18, 34, '#b06bff', 0.45 + 0.15 * Math.sin(t * 14)); c.globalCompositeOperation = 'source-over'; }
  if (p.riposteT > 0) { c.globalCompositeOperation = 'lighter'; drawGlow(c, x, y - 18, 32, '#ffe9b0', 0.4 + 0.2 * Math.sin(t * 20)); c.globalCompositeOperation = 'source-over'; }
  // weapon behind the body when it points up/away
  const wAng = weaponAngle(p, w);
  const behind = Math.sin(wAng) < -0.25;
  if (behind) drawWeapon(c, p, w, wAng, C);
  let fpx = x, fpy = y - 44;          // where the head flame burns
  if (spriteReady('wick')) {
    const dir = p.sprDir = dirIndex(p.state === 'dash' ? worldDash : worldAim, p.sprDir);
    const fr = hurt && hasFrame('wick', 'hit') && p.state !== 'dash' ? 'hit' : p.state === 'dash' ? 'dash' : (p.state === 'attack' || p.state === 'special') ? 'attack'
      : spd > 30 ? 'run' + (((Math.floor(p.runPhase / TAU * 6) % 6) + 6) % 6) : 'idle';
    const breathe = fr === 'idle' ? 1 + Math.sin(t * 2.6) * 0.016 : 1;
    const white = hurt && (fr !== 'hit' || p.hurtT > 0.17);
    SPR_O.sy = breathe; SPR_O.tint = white ? '#ffffff' : p.umbral > 0 ? '#b06bff' : null; SPR_O.tintA = white ? 1 : 0.22;
    drawSprite(c, 'wick', fr, dir, x, y, SPR_O);
    const an = spriteAnchor('wick', 'flame', fr, dir, SPR_AN);
    if (an) { fpx = x + an[0]; fpy = y + an[1] * breathe + 2; }
  } else {
    // ---- cape ----
    const cp = p.cape;
    c.beginPath();
    const cw = [7.5, 9.5, 11.5, 12.5, 11];
    c.moveTo(cp[0].x - cw[0], cp[0].y - bob);
    for (let i = 1; i < cp.length; i++) c.lineTo(cp[i].x - cw[i], cp[i].y - (i < 2 ? bob : 0));
    const last = cp[cp.length - 1];
    c.lineTo(last.x - 5, last.y + 5); c.lineTo(last.x, last.y + 1); c.lineTo(last.x + 5, last.y + 6);
    for (let i = cp.length - 1; i >= 1; i--) c.lineTo(cp[i].x + cw[i], cp[i].y - (i < 2 ? bob : 0));
    c.lineTo(cp[0].x + cw[0], cp[0].y - bob);
    c.closePath();
    c.fillStyle = C('#7a1622'); c.fill();
    c.strokeStyle = C('#c8343c'); c.lineWidth = 1.6; c.stroke();
    // ---- legs ----
    const lp = Math.sin(p.runPhase), lq = Math.sin(p.runPhase + Math.PI);
    c.fillStyle = C('#150d14');
    c.beginPath(); c.ellipse(x - 4.5 + lp * 3.5 * run * flip, y - 3 - Math.max(0, lp) * 4 * run, 4, 4.5, 0, 0, TAU); c.fill();
    c.beginPath(); c.ellipse(x + 4.5 + lq * 3.5 * run * flip, y - 3 - Math.max(0, lq) * 4 * run, 4, 4.5, 0, 0, TAU); c.fill();
    // ---- body ----
    const by = y - bob;
    const lean = clamp(svx / 236, -1, 1) * 2.5;
    c.fillStyle = C('#2a1d2c');
    c.beginPath();
    c.moveTo(x - 8, by - 6); c.quadraticCurveTo(x - 10.5 + lean * 0.3, by - 18, x - 6.5 + lean, by - 26);
    c.lineTo(x + 6.5 + lean, by - 26); c.quadraticCurveTo(x + 10.5 + lean * 0.3, by - 18, x + 8, by - 6);
    c.quadraticCurveTo(x, by - 2.5, x - 8, by - 6); c.closePath(); c.fill();
    c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
    // belt + ember core
    c.fillStyle = C('#e8c27a'); c.fillRect(x - 7.5 + lean * 0.4, by - 13, 15, 2.4);
    c.fillStyle = C('#ff9a3a'); c.beginPath(); c.arc(x + lean * 0.4 + flip * 1.5, by - 11.8, 2.3, 0, TAU); c.fill();
    // ---- head / hood ----
    const hx = x + lean * 1.3, hy = by - 33;
    fpx = hx - flip * 1.5; fpy = hy - 11;
    c.fillStyle = C('#3a2638');
    c.beginPath();
    c.moveTo(hx - 10.5, hy + 5); c.quadraticCurveTo(hx - 12.5, hy - 10, hx - flip * 2, hy - 13);
    c.quadraticCurveTo(hx + 12.5, hy - 10, hx + 10.5, hy + 5); c.quadraticCurveTo(hx, hy + 10.5, hx - 10.5, hy + 5); c.closePath(); c.fill();
    c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
    // hood rim light
    c.strokeStyle = hurt ? '#fff' : 'rgba(255,170,110,0.55)'; c.lineWidth = 1.3;
    c.beginPath(); c.moveTo(hx + flip * 9.5, hy + 3); c.quadraticCurveTo(hx + flip * 11.5, hy - 8, hx + flip * 1, hy - 11.5); c.stroke();
    // face void + eyes (hidden when facing straight away)
    const away = sa < -0.75;
    if (!away) {
      c.fillStyle = C('#08040a');
      c.beginPath(); c.ellipse(hx + ca * 2.6, hy + 1 + sa * 1.4, 7.2 - Math.abs(ca) * 0.8, 5.8, 0, 0, TAU); c.fill();
      const blink = (t % 3.7) < 0.09 ? 0.2 : 1;
      c.fillStyle = hurt ? '#fff' : (p.umbral > 0 ? '#e0b8ff' : '#ffd98a');
      const ex = hx + ca * 4.2, ey = hy + 0.6 + sa * 2;
      c.beginPath(); c.ellipse(ex - 3, ey, 1.6, 2.2 * blink, 0, 0, TAU); c.fill();
      c.beginPath(); c.ellipse(ex + 3, ey, 1.6, 2.2 * blink, 0, 0, TAU); c.fill();
      c.globalCompositeOperation = 'lighter';
      drawGlow(c, ex, ey, 9, '#ff9a3a', 0.55 * c.globalAlpha);
      c.globalCompositeOperation = 'source-over';
    }
  }
  // ---- flame plume (the "wick") ----
  const fa = c.globalAlpha;
  const hpK = p.dead ? 0 : 0.55 + 0.45 * clamp(p.hp / (p.stats.maxHp || 1), 0, 1);
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, fpx, fpy - 7, 20 * hpK, '#ff8a3a', 0.6 * fa);
  c.globalCompositeOperation = 'source-over';
  c.save();
  c.translate(fpx, fpy);
  c.rotate(clamp(-svx / 400, -0.6, 0.6) + (p.state === 'dash' ? -Math.cos(p.dashDir) * 0.9 : 0));
  drawFlame(c, 0, 0, 9 * hpK, (15 + Math.sin(t * 11) * 1.5) * hpK * (p.state === 'dash' ? 1.5 : 1), t, hurt ? ['#fff', '#fff', '#fff'] : ['#ff5a1a', '#ffb347', '#fff3c4'], 1.3);
  c.restore();
  if (!behind) drawWeapon(c, p, w, wAng, C);
  if (lift) c.restore();
  c.restore();
  c.globalAlpha = 1;
  p.aim = worldAim; p.dashDir = worldDash;
}

function weaponAngle(p, w) {
  if (w === 'blade') {
    if (p.state === 'attack' && p.atk) {
      const a = p.atk, k = clamp(p.stateT / a.dur, 0, 1);
      if (a.heavy) { // wind back then thrust
        if (p.stateT < a.hitAt) return p.aim + (1.9 - (p.stateT / a.hitAt) * 0.4) * a.dir;
        return p.aim + Math.max(0, 0.25 - (p.stateT - a.hitAt) * 4) * a.dir;
      }
      const sw = clamp((p.stateT - a.hitAt * 0.2) / (a.dur * 0.42), 0, 1);
      return p.aim + lerp(-a.arc / 2 - 0.5, a.arc / 2 + 0.35, sw * sw * (3 - 2 * sw)) * a.dir + 0 * k;
    }
    if (p.state === 'special') return p.aim + (p.stateT / p.atk.dur) * TAU * 2;
    return p.aim + 2.25 * (Math.cos(p.aim) >= 0 ? 1 : -1);   // rested over the shoulder
  }
  return p.aim;
}

function drawWeapon(c, p, w, ang, C) {
  const t = G.time;
  const by = p.y - (Math.abs(Math.sin(p.runPhase)) * 2.2 * Math.min(1, Math.hypot(p.vx, p.vy) / 200));
  if (ARSENAL[w]) ARSENAL[w].draw(c, p, C, by);
  else if (w === 'blade') {
    const hx = p.x + Math.cos(p.aim) * 6 + Math.cos(ang) * 6, hy = by - 17 + Math.sin(p.aim) * 3 + Math.sin(ang) * 4;
    const col = slotColor('attack', '#ffb35a');
    c.save(); c.translate(hx, hy); c.rotate(ang);
    // hand
    c.fillStyle = C('#2a1d2c'); c.beginPath(); c.arc(0, 0, 3.6, 0, TAU); c.fill();
    if (spriteReady('gear')) {
      if (Math.cos(ang) < 0) c.scale(1, -1);          // keep the lit face up
      drawSprite(c, 'gear', 'blade', 2, 0, 0, null);
    } else {
      // guard + grip
      c.fillStyle = C('#3a2a22'); c.fillRect(-5, -1.6, 7, 3.2);
      c.fillStyle = C('#e8c27a'); c.fillRect(2, -6, 3, 12);
      // blade
      c.fillStyle = C('#3b2f3f');
      c.beginPath(); c.moveTo(5, -4.4); c.lineTo(31, -3.4); c.lineTo(39, 0); c.lineTo(31, 3.4); c.lineTo(5, 4.4); c.closePath(); c.fill();
      c.fillStyle = C('#d9d0de');
      c.beginPath(); c.moveTo(5, -4.4); c.lineTo(31, -3.4); c.lineTo(39, 0); c.lineTo(5, 0); c.closePath(); c.fill();
    }
    // ember edge
    c.globalCompositeOperation = 'lighter';
    c.strokeStyle = col; c.lineWidth = 2.2; c.globalAlpha *= 0.9;
    c.beginPath(); c.moveTo(6, 4); c.lineTo(31, 3.2); c.lineTo(39, 0); c.stroke();
    drawGlow(c, 24, 1, 15, col, 0.4 + 0.15 * Math.sin(t * 9));
    c.restore();
    c.globalCompositeOperation = 'source-over';
  } else if (w === 'fists') {
    const col = slotColor('attack', '#ffb35a');
    for (const side of [-1, 1]) {
      let ext = 0;
      if (p.state === 'attack' && p.atk && side === p.atk.dir) { const k = clamp(p.stateT / p.atk.dur, 0, 1); ext = Math.sin(Math.min(1, k * 2.2) * Math.PI) * (p.atk.heavy ? 20 : 15); }
      if (p.state === 'special') ext = 14;
      const fx0 = p.x + Math.cos(p.aim) * (9 + ext) + Math.cos(p.aim + 1.57) * side * 9;
      const fy0 = by - 16 + Math.sin(p.aim) * (5 + ext * 0.75) + Math.sin(p.aim + 1.57) * side * 5;
      if (spriteReady('gear')) {
        c.save(); c.translate(fx0, fy0); c.rotate(p.aim); if (Math.cos(p.aim) < 0) c.scale(1, -1);
        drawSprite(c, 'gear', 'fist', 2, 0, 0, null); c.restore();
      } else {
        c.fillStyle = C('#0b0710'); c.beginPath(); c.arc(fx0, fy0, 6.6, 0, TAU); c.fill();
        c.fillStyle = C('#5a4a50'); c.beginPath(); c.arc(fx0, fy0, 5.4, 0, TAU); c.fill();
        c.fillStyle = C('#e8c27a'); c.beginPath(); c.arc(fx0 + Math.cos(p.aim) * 2, fy0 + Math.sin(p.aim) * 1.5, 2.6, 0, TAU); c.fill();
      }
      c.globalCompositeOperation = 'lighter'; drawGlow(c, fx0, fy0, 12 + ext * 0.4, col, 0.45 * c.globalAlpha); c.globalCompositeOperation = 'source-over';
    }
  } else {
    // chakram at the hip when idle
    if (!(p.state === 'attack' && p.struck)) {
      const hx = p.x + Math.cos(p.aim) * 12, hy = by - 16 + Math.sin(p.aim) * 6;
      drawRing(c, hx, hy, 9, t * 5, slotColor('attack', '#ffb35a'), C);
    }
  }
  // orbiting rings (special)
  if (p.orbit) {
    const o = p.orbit;
    const fade = Math.min(1, (o.dur - o.t) / 0.4);
    for (let i = 0; i < o.n; i++) {
      const a = o.t * 6.4 + (i / o.n) * TAU, ox = Math.cos(a) * 74, oy = Math.sin(a) * 74;
      c.globalAlpha = fade;
      drawRing(c, p.x + (ox + oy) * ISO_X, p.y - 12 + (oy - ox) * ISO_Y, 13, t * 20, o.col, C);
    }
    c.globalAlpha = 1;
  }
}

function drawRing(c, x, y, r, spin, col, C) {
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, x, y, r * 2.4, col, 0.55 * c.globalAlpha);
  c.globalCompositeOperation = 'source-over';
  c.save(); c.translate(x, y); c.scale(1, 0.82); c.rotate(spin);
  if (spriteReady('gear')) { GEAR_O.scale = r / 10; drawSprite(c, 'gear', 'chakram', 2, 0, 0, GEAR_O); c.restore(); return; }
  c.strokeStyle = C ? C('#0b0710') : '#0b0710'; c.lineWidth = r * 0.62; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.stroke();
  c.strokeStyle = C ? C('#e8dcc8') : '#e8dcc8'; c.lineWidth = r * 0.36; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.stroke();
  c.fillStyle = col;
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * TAU;
    c.beginPath(); c.moveTo(Math.cos(a) * r * 1.05, Math.sin(a) * r * 1.05);
    c.lineTo(Math.cos(a + 0.5) * r * 1.6, Math.sin(a + 0.5) * r * 1.6);
    c.lineTo(Math.cos(a + 0.75) * r * 1.02, Math.sin(a + 0.75) * r * 1.02); c.closePath(); c.fill();
  }
  c.restore();
}
function drawChakram(c, pr) { drawRing(c, pr.x, pr.y, pr.r * 0.62, pr.spin, pr.color); }

function drawBolt(c, pr) {
  const a = velAngle(pr.vx, pr.vy);
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, pr.x, pr.y, pr.r * 3.4, pr.color, 0.8);
  c.save(); c.translate(pr.x, pr.y); c.rotate(a);
  c.fillStyle = pr.color; c.globalAlpha = 0.7;
  c.beginPath(); c.moveTo(pr.r, 0); c.quadraticCurveTo(-pr.r, -pr.r * 1.1, -pr.r * 4.2, 0); c.quadraticCurveTo(-pr.r, pr.r * 1.1, pr.r, 0); c.fill();
  c.globalAlpha = 1; c.fillStyle = '#fff';
  c.beginPath(); c.ellipse(0, 0, pr.r * 0.85, pr.r * 0.6, 0, 0, TAU); c.fill();
  c.restore();
  c.globalCompositeOperation = 'source-over';
  if (chance(0.5)) particle(P_GLOW, ...up(pr.x, pr.y, PROJ_LIFT), rand(-20, 20), rand(-20, 20), 0.25, pr.r * 0.5, pr.color);
}
function drawBall(c, pr) {
  c.globalCompositeOperation = 'lighter';
  const pu = 1 + 0.12 * Math.sin(G.time * 22);
  drawGlow(c, pr.x, pr.y, pr.r * 3.6 * pu, '#7fe7ff', 0.7);
  drawGlow(c, pr.x, pr.y, pr.r * 1.5, '#ffffff', 0.9);
  c.strokeStyle = '#eaffff'; c.lineWidth = 1.5;
  for (let i = 0; i < 3; i++) {
    const a = rand(TAU), l = pr.r * rand(1, 2);
    c.beginPath(); c.moveTo(pr.x, pr.y); c.lineTo(pr.x + Math.cos(a) * l * 0.5 + rand(-4, 4), pr.y + Math.sin(a) * l * 0.5 + rand(-4, 4)); c.lineTo(pr.x + Math.cos(a) * l, pr.y + Math.sin(a) * l); c.stroke();
  }
  c.globalCompositeOperation = 'source-over';
}
function drawLance(c, pr) {
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, pr.x, pr.y, 30, '#8fd8ff', 0.7);
  c.save(); c.translate(pr.x, pr.y); c.rotate(velAngle(pr.vx, pr.vy));
  c.fillStyle = '#8fd8ff'; c.globalAlpha = 0.6;
  c.beginPath(); c.moveTo(26, 0); c.lineTo(-10, -7); c.lineTo(-60, 0); c.lineTo(-10, 7); c.closePath(); c.fill();
  c.globalAlpha = 1; c.fillStyle = '#f4feff';
  c.beginPath(); c.moveTo(26, 0); c.lineTo(-4, -3.5); c.lineTo(-22, 0); c.lineTo(-4, 3.5); c.closePath(); c.fill();
  c.restore();
  c.globalCompositeOperation = 'source-over';
  if (chance(0.7)) particle(P_GLOW, ...up(pr.x, pr.y, PROJ_LIFT), rand(-30, 30), rand(-30, 30), 0.3, 4, '#dff6ff');
}
function drawKnife(c, pr) {
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, pr.x, pr.y, 18, '#b06bff', 0.7);
  c.globalCompositeOperation = 'source-over';
  c.save(); c.translate(pr.x, pr.y); c.rotate(velAngle(pr.vx, pr.vy));
  c.fillStyle = '#1a0f24'; c.beginPath(); c.moveTo(13, 0); c.lineTo(-6, -4.5); c.lineTo(-10, 0); c.lineTo(-6, 4.5); c.closePath(); c.fill();
  c.fillStyle = '#e8ccff'; c.beginPath(); c.moveTo(13, 0); c.lineTo(-5, -2.6); c.lineTo(-5, 0); c.closePath(); c.fill();
  c.restore();
  if (chance(0.5)) particle(P_GLOW, ...up(pr.x, pr.y, PROJ_LIFT), 0, 0, 0.22, 4, '#b06bff');
}
function drawWave(c, pr) {
  const a = velAngle(pr.vx, pr.vy);
  const k = clamp(pr.life / 0.2, 0, 1);
  c.globalCompositeOperation = 'lighter';
  c.save(); c.translate(pr.x, pr.y); c.rotate(a);
  c.globalAlpha = 0.6 * k; c.fillStyle = pr.color;
  c.beginPath(); c.moveTo(10, -34); c.quadraticCurveTo(34, 0, 10, 34); c.quadraticCurveTo(18, 0, 10, -34); c.fill();
  c.globalAlpha = k; c.fillStyle = '#fff';
  c.beginPath(); c.moveTo(14, -26); c.quadraticCurveTo(32, 0, 14, 26); c.quadraticCurveTo(26, 0, 14, -26); c.fill();
  c.restore();
  c.globalAlpha = 1;
  c.globalCompositeOperation = 'source-over';
}
