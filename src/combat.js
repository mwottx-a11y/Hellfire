// Shared combat rules: damage, status effects, lightning, explosions, telegraphs, projectiles, zones, pickups.
import { hitAmbient } from './ambient.js';
import { G, hooks } from './state.js';
import { TAU, clamp, rand, randInt, angDiff, dist, dist2, compact, chance, lerp } from './util.js';
import { fx, sparks, embers, smoke, debris, floatText, shake, hitstop, flash, flashLight, slowmo, drawGlow, particle, P_GLOW, up, PROJ_LIFT, kick } from './gfx.js';
import { has, val, slotPatron, PATRONS } from './boons.js';
import { blocksProjectile, outOfRoom, tileAt, HAZARD } from './world.js';
import { audio } from './audio.js';
import { vibrate } from './input.js';
import { addWrath } from './wrath.js';
import { memento, rank, WEAPONS } from './meta.js';
import { goreHit, goreKill, gorePlayerHurt } from './gore.js';
import { affixHurt } from './twists.js';

export const BURN_DPS = 5;         // per stack
export const MAX_BURN = 8;
export const MAX_CHILL = 10;

// ---- small scheduler so chain reactions read clearly on screen instead of resolving in one frame ----
const delayed = [];
export function later(t, fn) { delayed.push({ t, fn }); }
export function updateDelayed(dt) {
  for (let i = delayed.length - 1; i >= 0; i--) {
    const d = delayed[i];
    d.t -= dt;
    if (d.t <= 0) { delayed.splice(i, 1); d.fn(); }
  }
}
export function clearCombat() {
  delayed.length = 0;
  G.enemies.length = 0; G.projectiles.length = 0; G.pickups.length = 0; G.telegraphs.length = 0; G.zones.length = 0;
  G.boss = null;
}

// ---------------------------------------------------------------------------------------------
// Status effects on enemies
// ---------------------------------------------------------------------------------------------
export function addBurn(e, stacks = 1) {
  if (e.dead) return;
  if (!e.burn) e.burnTick = 0.5;
  const before = e.burn || 0;
  e.burn = Math.min(MAX_BURN, before + stacks);
  e.burnT = 3.6;
  if (e.burn >= MAX_BURN && before < MAX_BURN && has('f_sun') && !(e.sunT > G.time)) {
    e.sunT = G.time + 2;
    const d = val('f_sun'), x = e.x, y = e.y;
    later(0.1, () => {
      fx.beam(x, y, x, y, '#ffe0a0', 0.25, 26, 420);
      explosion(x, y, 110, '#ff7a2a', true);
      aoe(x, y, 110, d, { kind: 'aoe', color: '#ffd166', knock: 200 });
    });
  }
}
export function addChill(e, stacks = 1, quiet) {
  if (e.dead || e.frozen > 0) return;
  if (e.freezeImmune > 0) stacks *= 0.34;
  e.chill = (e.chill || 0) + stacks / (e.chillRes || 1);
  e.chillT = 2.4;
  if (e.chill >= MAX_CHILL) freeze(e, quiet);
}
function freeze(e, quiet) {
  e.chill = 0;
  e.frozen = e.boss ? 0.9 : 1.9;
  e.freezeImmune = e.boss ? 7 : 4.5;
  audio.sfx('freeze');
  fx.ring(...up(e.x, e.y, e.r), 6, e.r + 34, '#bfeeff', 0.3, 4);
  sparks(...up(e.x, e.y, e.r), 10, '#dff6ff', 220);
  if (!quiet) floatText(...up(e.x, e.y, e.r * 2 + 18), 'FROZEN', '#bfeeff', 13);
  if (has('duo_steam') && e.burn > 0) {
    const d = val('duo_steam');
    later(0.12, () => { explosion(e.x, e.y, 120, '#ffe6c8'); aoe(e.x, e.y, 120, d, { kind: 'aoe', color: '#ffd9b0' }); });
  }
}
export function addDoom(e, dmg) {
  if (e.dead) return;
  if (e.doomT > 0) { e.doom += dmg * 0.6; return; }
  e.doom = dmg; e.doomT = 1.1;
}
export function addRend(e) { if (!e.dead) e.rend = 4.5; }
export function stun(e, t) {
  if (e.dead || e.boss || e.armor > 0) return;
  e.stun = Math.max(e.stun || 0, t);
}
export const isRent = (e) => e.rend > 0 || (e.chill > 0 && has('duo_bite'));

/** Per-frame status upkeep. Returns the speed multiplier for this enemy. */
export function updateStatuses(e, dt) {
  if (e.burn > 0) {
    e.burnT -= dt; e.burnTick -= dt;
    if (e.burnTick <= 0) {
      e.burnTick += 0.5;
      let d = e.burn * BURN_DPS * 0.5 * (1 + val('f_fury') / 100);
      if (has('duo_boil') && isRent(e)) d *= 2;
      damageEnemy(e, d, { kind: 'dot', color: '#ff9a3a', noProc: true });
      if (chance(0.5)) audio.sfx('burnTick', { volume: 0.35 });
    }
    if (chance(dt * 9)) embers(...up(e.x + rand(-e.r, e.r) * 0.7, e.y + rand(-e.r, e.r) * 0.7, rand(e.r * 1.6)), 1, chance(0.5) ? '#ff7a2a' : '#ffd166', { up: 50, size: 4 });
    if (e.burnT <= 0) e.burn = 0;
  }
  if (e.chill > 0) {
    e.chillT -= dt;
    if (e.chillT <= 0) { e.chill = Math.max(0, e.chill - dt * 3); }
  }
  if (e.freezeImmune > 0) e.freezeImmune -= dt;
  if (e.frozen > 0) {
    e.frozen -= dt;
    if (e.frozen <= 0) thaw(e);
  }
  if (e.doomT > 0) {
    e.doomT -= dt;
    if (e.doomT <= 0) triggerDoom(e);
  }
  if (e.rend > 0) e.rend -= dt;
  if (e.stun > 0) e.stun -= dt;
  return 1 - Math.min(0.6, (e.chill || 0) * 0.06);
}
function thaw(e, died) {
  if (has('i_shatter')) {
    const d = val('i_shatter');
    audio.sfx('shatter');
    fx.ring(e.x, e.y, 10, 110, '#bfeeff', 0.3, 5, true);
    debris(...up(e.x, e.y, e.r), 8, '#cfefff', 240);
    sparks(...up(e.x, e.y, e.r), 12, '#ffffff', 280);
    aoe(e.x, e.y, 110, d, { kind: 'aoe', color: '#bfeeff', exclude: e, each: (o) => addChill(o, 3) });
  } else if (!died) sparks(...up(e.x, e.y, e.r), 6, '#dff6ff', 160);
}
function triggerDoom(e) {
  let d = e.doom; e.doom = 0;
  if (e.dead) return;
  if (has('duo_pyre')) d *= 1 + val('duo_pyre') / 100;
  if (has('d_reaper')) d *= 1 + val('d_reaper') / 100;
  audio.sfx('doom');
  fx.blast(...up(e.x, e.y, e.r), 40, '#b06bff', 0.3);
  fx.ring(...up(e.x, e.y, e.r), 4, 54, '#d8a8ff', 0.3, 4);
  sparks(...up(e.x, e.y, e.r), 10, '#d8a8ff', 260);
  flashLight(e.x, e.y, 150, '#b06bff', 0.25);
  if (has('duo_pyre')) {
    fx.ring(e.x, e.y, 10, 95, '#ff7a2a', 0.3, 4, true);
    for (const o of G.enemies) if (!o.dead && dist(o.x, o.y, e.x, e.y) < 95 + o.r) addBurn(o, 3);
  }
  damageEnemy(e, d, { kind: 'doom', color: '#d8a8ff', noProc: true });
  if (e.dead && has('d_reaper')) {
    const n = nearestEnemy(e.x, e.y, 320);
    if (n) { fx.bolt(...up(e.x, e.y, e.r), ...up(n.x, n.y, n.r), '#d8a8ff', 0.2, 2, 8); addDoom(n, d * 0.6); }
  }
}

// ---------------------------------------------------------------------------------------------
// Damage to enemies
// ---------------------------------------------------------------------------------------------
let moonCd = 0, hitSfxT = 0, frenzyCd = 0;
export function tickCombatTimers(dt) { moonCd -= dt; hitSfxT -= dt; frenzyCd -= dt; }

/**
 * o: { kind:'attack'|'special'|'cast'|'dash'|'dot'|'bolt'|'aoe'|'doom', slot, angle, knock, crit (force), critBonus,
 *      noProc, color, heavy }
 * Returns damage dealt (0 if blocked / invalid).
 */
export function damageEnemy(e, amount, o = {}) {
  if (e.dead || e.spawnT > 0 || e.untargetable) return 0;
  const p = G.player;
  const kind = o.kind || 'attack';
  const direct = kind === 'attack' || kind === 'special' || kind === 'cast' || kind === 'dash';
  // frontal shields
  if (e.shield && direct && o.angle !== undefined && !(e.frozen > 0) && !(e.stun > 0) && !e.shieldDown) {
    if (Math.abs(angDiff(e.facing, o.angle + Math.PI)) < 1.15) {
      audio.sfx('shieldBlock');
      sparks(...up(e.x - Math.cos(o.angle) * e.r, e.y - Math.sin(o.angle) * e.r, e.r), 6, '#cfd6e6', 220, { dir: o.angle + Math.PI, spread: 1.6 });
      floatText(...up(e.x, e.y, e.r * 2 + 14), 'BLOCKED', '#b8c0d0', 11, { bold: false });
      e.kx += Math.cos(o.angle) * 60; e.ky += Math.sin(o.angle) * 60;
      return 0;
    }
  }
  let dmg = amount;
  if (isRent(e)) dmg *= 1.2;
  if (e.boss && memento('crown')) dmg *= 1.15;
  if (e.boss) dmg *= 1 + rank('bane') * 0.08;
  if (direct && memento('fang') && e.hp < e.maxHp * 0.25) dmg *= 1.4;
  if (direct && p && p.frenzy > 0) dmg *= 1.4;
  if (e.frozen > 0) dmg *= 1.25 + val('i_brittle') / 100;
  if (e.burn > 0 && kind !== 'dot') dmg *= 1 + val('f_heart') / 100;
  if (direct && o.angle !== undefined && has('d_back') && Math.abs(angDiff(e.facing, o.angle)) < 1.0) dmg *= 1 + val('d_back') / 100;
  if (kind === 'bolt') {
    dmg *= 1 + val('s_over') / 100;
    if (has('s_eye') && !o.echo && chance(val('s_eye') / 100)) later(0.14, () => { if (!e.dead) { fx.strike(e.x, e.y); audio.sfx('lightning', { volume: 0.4, pitch: 1.2 }); damageEnemy(e, amount, Object.assign({}, o, { echo: true })); } });
    if (e.chill > 0 && has('duo_snow')) { dmg *= 1 + val('duo_snow') / 100; addChill(e, 1.5); }
    if (has('duo_wild')) addBurn(e, 1);
  }
  // crits (a blow struck just after a close call always lands one)
  let crit = false;
  const riposte = direct && p && (p.riposteT > 0 || p.riposteAt === G.time);
  if (riposte && p.riposteT > 0) { p.riposteT = 0; p.riposteAt = G.time; audio.sfx('dashStrike', { volume: 0.8, pitch: 1.3 }); }
  if (direct || (kind === 'bolt' && has('duo_black'))) {
    let cc = (p ? p.stats.crit : 0) + (o.critBonus || 0) + (kind === 'bolt' ? val('duo_black') / 100 : 0);
    crit = o.crit || riposte || chance(cc);
    if (crit) dmg *= (p ? p.stats.critMult : 1.6);
  }
  dmg = Math.max(1, Math.round(dmg));
  // armour soaks damage first and prevents flinching
  let armored = e.armor > 0;
  if (armored) {
    e.armor -= dmg;
    if (e.armor <= 0) {
      const spill = -e.armor; e.armor = 0;
      e.hp -= spill;
      audio.sfx('armorBreak');
      debris(...up(e.x, e.y, e.r), 10, '#ffd54a', 260);
      fx.ring(...up(e.x, e.y, e.r), 8, e.r + 40, '#ffd54a', 0.35, 5);
      floatText(...up(e.x, e.y, e.r * 2 + 20), 'ARMOR BROKEN', '#ffd54a', 12);
      e.stun = Math.max(e.stun || 0, e.boss ? 0 : 0.9);
      armored = false;
      hitstop(0.07);
    }
  } else e.hp -= dmg;
  e.flash = 0.075;
  e.lastHit = G.time;
  if (kind !== 'dot' && !(e.frozen > 0)) kick(e, (crit || o.heavy ? 8.5 : 5.5) / Math.max(1, Math.pow(e.mass || 1, 0.3) * (e.boss ? 1.5 : 1)));
  if (G.run && !e.dummy) { G.run.dmgDealt += dmg; addWrath(dmg * (kind === 'dot' ? 0.025 : 0.055)); }
  if (direct && p && p.frenzy > 0 && frenzyCd <= 0) { frenzyCd = 0.25; healPlayer(1, true); }
  // knockback
  if (!armored && o.knock && o.angle !== undefined && !e.boss && !(e.frozen > 0)) {
    const k = o.knock / (e.mass || 1);
    e.kx += Math.cos(o.angle) * k; e.ky += Math.sin(o.angle) * k;
    if (direct && e.interruptible && e.state === 'windup' && (o.heavy || kind === 'special')) e.stun = Math.max(e.stun || 0, 0.25);
  }
  // feedback
  const tx = e.x, ty = e.y - e.r * 1.6 - 10;
  if (kind === 'dot') floatText(tx, ty, dmg, o.color || '#ff9a3a', 11, { bold: false, dur: 0.5 });
  else if (crit) floatText(...up(tx, ty, 4), dmg + '!', '#ffe14a', 22);
  else floatText(tx, ty, dmg, o.color || (armored ? '#ffe9a0' : '#ffffff'), kind === 'bolt' || kind === 'aoe' || kind === 'doom' ? 14 : 15);
  if (direct) {
    const ang = o.angle !== undefined ? o.angle : rand(TAU);
    sparks(...up(e.x, e.y, e.r), crit ? 10 : 5, crit ? '#ffe14a' : (o.color || '#ffd9a0'), crit ? 340 : 240, { dir: ang, spread: 1.4 });
    if (hitSfxT <= 0) {
      hitSfxT = 0.04;
      audio.sfx(crit ? 'crit' : o.heavy ? 'hitHeavy' : 'hit', { pan: clamp((e.x - (p ? p.x : e.x)) / 300, -0.6, 0.6) });
    }
    hitstop(crit ? 0.055 : o.heavy ? 0.06 : 0.022);
    shake(crit ? 5 : o.heavy ? 6 : 2);
    goreHit(e, dmg, o, crit);
    if (crit && has('duo_moon') && moonCd <= 0) { moonCd = 1; healPlayer(1); }
  }
  if (e.hp <= 0) { killEnemy(e, o); return dmg; }
  if (e.frozen > 0 && !e.boss && has('i_zero') && e.hp < e.maxHp * val('i_zero') / 100) {
    audio.sfx('shatter');
    floatText(...up(e.x, e.y, e.r * 2 + 22), 'SHATTERED', '#dff6ff', 13);
    debris(...up(e.x, e.y, e.r), 10, '#cfefff', 280);
    e.hp = 0; killEnemy(e, o); return dmg;
  }
  if (!o.noProc && o.slot) procSlot(o.slot, e, o);
  if (e.onHurt) e.onHurt(e, dmg, o);
  if (e.coins > 0 && direct) affixHurt(e);
  return dmg;
}

/** Apply the on-hit effect of whichever patron's boon sits in this slot. */
function procSlot(slot, e, o) {
  const patron = slotPatron(slot);
  if (!patron || (slot !== 'attack' && slot !== 'special')) return;
  switch (patron) {
    case 'fire': addBurn(e, slot === 'special' ? 3 : 1); break;
    case 'frost': addChill(e, slot === 'special' ? 5 : 2); break;
    case 'shadow': addDoom(e, slot === 'special' ? val('d_special') : val('d_attack')); break;
    case 'blood': if (slot === 'attack') addRend(e); break;
    case 'storm':
      if (slot === 'attack') chainLightning(e, val('s_attack'), 2 + (has('s_over') ? 2 : 0));
      else { const d = val('s_special'); later(0.05, () => { if (!e.dead) { fx.strike(e.x, e.y); audio.sfx('lightning', { volume: 0.7 }); flashLight(e.x, e.y, 180, '#bfefff', 0.2); damageEnemy(e, d, { kind: 'bolt', color: '#bfefff', noProc: true }); stun(e, 0.45); } }); }
      break;
  }
}

export function chainLightning(from, dmg, bounces) {
  const hit = new Set([from]);
  let cur = from;
  let delay = 0.03;
  for (let b = 0; b < bounces; b++) {
    let best = null, bd = 190 * 190;
    for (const e of G.enemies) {
      if (e.dead || hit.has(e) || e.spawnT > 0 || e.untargetable) continue;
      const d = dist2(cur.x, cur.y, e.x, e.y);
      if (d < bd) { bd = d; best = e; }
    }
    if (!best) break;
    hit.add(best);
    const a = cur, t = best;
    later(delay, () => {
      fx.bolt(...up(a.x, a.y, a.r), ...up(t.x, t.y, t.r), '#bfefff', 0.16, 2.5, 12);
      flashLight(t.x, t.y, 110, '#bfefff', 0.15, 0.7);
      damageEnemy(t, dmg, { kind: 'bolt', color: '#bfefff', noProc: true });
    });
    delay += 0.05;
    cur = best;
  }
  if (hit.size > 1) audio.sfx('lightning', { volume: 0.5 });
}

export function lightningStrike(x, y, dmg, radius = 80) {
  fx.strike(x, y);
  flashLight(x, y, 220, '#bfefff', 0.22);
  audio.sfx('lightning');
  aoe(x, y, radius, dmg, { kind: 'bolt', color: '#bfefff' });
}

/** Damage every enemy within r. o.each(e) is called for each enemy hit. Returns hit count. */
export function aoe(x, y, r, dmg, o = {}) {
  let n = 0;
  const list = G.enemies.slice();
  for (const e of list) {
    if (e.dead || e === o.exclude) continue;
    const d = dist(x, y, e.x, e.y);
    if (d > r + e.r) continue;
    const res = damageEnemy(e, dmg, { kind: o.kind || 'aoe', color: o.color, angle: Math.atan2(e.y - y, e.x - x), knock: o.knock || 0, noProc: true, slot: o.slot, heavy: o.heavy });
    if (res > 0 || !e.dead) { n++; if (o.each && !e.dead) o.each(e); }
  }
  breakProps(x, y, r);
  return n;
}

export function explosion(x, y, r, color = '#ffb347', big = false) {
  fx.blast(x, y, r * 0.8, color, 0.32);
  fx.ring(x, y, r * 0.2, r, color, 0.32, 7, true);
  sparks(x, y, big ? 22 : 12, color, big ? 460 : 340);
  smoke(x, y, big ? 9 : 5, '#1b1218', { speed: 90, size: 20 });
  embers(x, y, big ? 12 : 6, color, { speed: 140, up: 30, size: 6 });
  flashLight(x, y, r * 2.6, color, 0.35);
  shake(big ? 12 : 6);
  audio.sfx('explode', { volume: big ? 1 : 0.7 });
}

export function killEnemy(e, o = {}) {
  if (e.dead) return;
  e.dead = true;
  const p = G.player;
  const run = G.run;
  if (run) {
    run.kills++;
    const st = G.meta.stats; st.kills = (st.kills || 0) + 1;
    // an unbroken string of kills stokes the Wrath, and a long one shakes loose a little health
    run.chain = G.time - (run.chainT || -9) < 1.4 ? (run.chain || 0) + 1 : 1; run.chainT = G.time;
    if (run.chain >= 3) addWrath(2);
    if (run.chain === 5 || run.chain > 5 && run.chain % 4 === 1) spawnPickup('heal', e.x, e.y, 4);
    if (has('b_gorge')) healPlayer(Math.round(val('b_gorge')), true);
  }
  const col = e.color || '#ff7a2a';
  if (e.frozen > 0) thaw(e, true);
  if (e.doomT > 0) e.doomT = 0;
  // death burst
  audio.sfx('kill', { pitch: clamp(1.25 - e.r / 50, 0.6, 1.3) });
  fx.blast(...up(e.x, e.y, e.r), e.r * 2.2, col, 0.3);
  fx.ring(...up(e.x, e.y, e.r * 0.5), e.r * 0.5, e.r * 3, col, 0.35, 5);
  sparks(...up(e.x, e.y, e.r), 10 + (e.r | 0) / 2, col, 320);
  debris(...up(e.x, e.y, e.r), 5 + (e.r / 4 | 0), e.bodyColor || '#2a1a20', 240);
  smoke(...up(e.x, e.y, e.r), 4, '#120a10', { size: e.r, speed: 60 });
  flashLight(e.x, e.y, 150, col, 0.25, 0.8);
  shake(e.elite ? 7 : 3);
  if (e.elite || e.boss) hitstop(0.09);
  goreKill(e, o);
  // loot
  if (run && !e.noLoot) {
    const c = e.cinders ? randInt(e.cinders[0], e.cinders[1]) : 0;
    for (let i = 0; i < c; i++) spawnPickup('cinder', e.x, e.y, 1);
    if (e.elite) for (let i = 0; i < 4; i++) spawnPickup('cinder', e.x, e.y, 2);
    if (memento('wick') && !e.minion && chance(0.14)) spawnPickup('heal', e.x, e.y, 5);
  }
  // boon reactions
  if (e.burn > 0 && has('f_pyro')) {
    const d = val('f_pyro'), x = e.x, y = e.y;
    later(0.1, () => { explosion(x, y, 105, '#ff7a2a'); aoe(x, y, 105, d, { kind: 'aoe', color: '#ffb347', each: (t) => addBurn(t, 1) }); });
  }
  if (o.kind === 'special' && has('b_special')) healPlayer(2);
  if (e.onDeath) e.onDeath(e);
  if (hooks.onEnemyKilled) hooks.onEnemyKilled(e);
}

// ---------------------------------------------------------------------------------------------
// Player damage / healing
// ---------------------------------------------------------------------------------------------
const NEAR = ['CLOSE CALL!', 'MISSED ME!', 'TOO SLOW!', 'NOT TODAY!', 'NEARLY SNUFFED!'];
let nearT = 0, nearSlowT = 0;
/** Dashing through a blow that would have landed: a heartbeat of slow motion, a little Wrath, and a sure critical to answer with. */
function closeCall(p) {
  if (G.mode !== 'run' || nearT > G.time) return;
  nearT = G.time + 0.9; p.dodgeT = 0;
  p.riposteT = 1.6;
  if (G.run) G.run.dodges = (G.run.dodges || 0) + 1;
  addWrath(8);
  audio.sfx('dashStrike', { volume: 0.5, pitch: 1.7 }); audio.sfx('coin', { volume: 0.5, pitch: 1.6 });
  fx.ring(...up(p.x, p.y, 16), 8, 62, '#fff3c4', 0.28, 4);
  sparks(...up(p.x, p.y, 16), 8, '#ffe9b0', 260);
  floatText(...up(p.x, p.y, 62), NEAR[(Math.random() * NEAR.length) | 0], '#fff3c4', 18, { dur: 0.95 });
  vibrate(12);
  if (nearSlowT <= G.time) { nearSlowT = G.time + 2; slowmo(0.26, 0.3); }
  if (hooks.onCloseCall) hooks.onCloseCall();
}
export function damagePlayer(amount, o = {}) {
  const p = G.player;
  if (p && p.dodgeT > 0 && !o.hazard) closeCall(p);
  if (!p || p.dead || p.invuln > 0 || G.debug.god && !o.force) return false;
  if (G.mode !== 'run') return false;
  if (G.run && G.run.ward) {
    // the Warden's Key turns aside the first blow in each chamber
    G.run.ward = false;
    p.invuln = 0.75;
    audio.sfx('shieldBlock'); audio.sfx('anvil', { volume: 0.4 });
    fx.ring(...up(p.x, p.y, 16), 8, 50, '#e8c27a', 0.3, 4);
    sparks(...up(p.x, p.y, 16), 10, '#ffe9b0', 260);
    floatText(...up(p.x, p.y, 56), 'WARDED', '#e8c27a', 14);
    return true;
  }
  let dmg = amount * (1 - val('i_comfort') / 100) * (1 - rank('hide') * 0.04);
  // close-quarters weapons brace you while you swing: standing your ground is a real choice, not just a risk
  if ((p.state === 'attack' || p.state === 'special') && G.run && WEAPONS[G.run.weapon].melee) dmg *= 0.72;
  dmg = Math.max(1, Math.round(dmg));
  if (G.debug.onHurt) G.debug.onHurt(dmg, o);
  addWrath(dmg * 0.8);
  p.hp -= dmg;
  p.invuln = o.hazard ? 0.55 : 0.75;
  p.hurtT = 0.25;
  kick(p, 7);
  if (G.run) { G.run.dmgTaken += dmg; G.run.roomDmgTaken += dmg; }
  floatText(...up(p.x, p.y, 52), '-' + dmg, '#ff4d5e', 19);
  flash('#ff1030', 0.28);
  shake(9); hitstop(0.09);
  audio.sfx('playerHurt');
  vibrate(40);
  sparks(...up(p.x, p.y, 16), 10, '#ff4d5e', 300);
  gorePlayerHurt(p, dmg, o);
  if (o.x !== undefined) {
    const a = Math.atan2(p.y - o.y, p.x - o.x);
    p.kx += Math.cos(a) * 260; p.ky += Math.sin(a) * 260;
  }
  // interrupt whatever the player was doing
  if (p.state === 'attack' || p.state === 'special') { p.state = 'idle'; p.stateT = 0; }
  if (p.hp <= 0) {
    if (G.run && G.run.secondWind > 0) {
      G.run.secondWind--;
      p.hp = Math.round(p.stats.maxHp * (memento('ankh') ? 1 : Math.min(1, 0.5 + rank('phoenix') * 0.15)));
      p.invuln = 2.4;
      audio.sfx('secondWind');
      flash('#ffd166', 0.7); slowmo(0.9, 0.2); shake(14);
      fx.ring(p.x, p.y, 10, 260, '#ffd166', 0.6, 10, true);
      fx.blast(...up(p.x, p.y, 16), 120, '#ffd166', 0.5);
      embers(...up(p.x, p.y, 16), 26, '#ffd166', { speed: 220, up: 60, size: 7 });
      floatText(...up(p.x, p.y, 70), 'SECOND WIND', '#ffd166', 20, { dur: 1.4 });
      for (const e of G.enemies) {
        const d = dist(e.x, e.y, p.x, p.y);
        if (d < 260 && !e.boss) { const a = Math.atan2(e.y - p.y, e.x - p.x); e.kx += Math.cos(a) * 520; e.ky += Math.sin(a) * 520; stun(e, 1.2); }
      }
      for (const pr of G.projectiles) if (pr.team === 'enemy') pr.dead = true;
      if (hooks.onHud) hooks.onHud();
    } else {
      p.hp = 0; p.dead = true;
      if (hooks.onPlayerDeath) hooks.onPlayerDeath(o);
    }
  }
  return true;
}
let healSfxT = 0;
export function healPlayer(n, quiet) {
  const p = G.player;
  if (!p || p.dead || n <= 0) return;
  const before = p.hp;
  p.hp = Math.min(p.stats.maxHp, p.hp + n);
  const got = Math.round(p.hp - before);
  if (got <= 0) return;
  floatText(...up(p.x, p.y, 52), '+' + got, '#6ff2a0', 15);
  embers(...up(p.x, p.y, 14), Math.min(10, 2 + got), '#6ff2a0', { speed: 50, up: 70, size: 5 });
  if (!quiet && G.real - healSfxT > 0.25) { healSfxT = G.real; audio.sfx('heal', { volume: got > 5 ? 1 : 0.5 }); }
}

// ---------------------------------------------------------------------------------------------
// Telegraphed enemy attacks (ground warnings that detonate)
// ---------------------------------------------------------------------------------------------
/** o: { shape:'circle'|'line', x, y, r | (angle, len, width), dur, dmg, color, onFire, silent, src } */
export function telegraph(o) {
  const t = Object.assign({ shape: 'circle', t: 0, dur: 0.7, dmg: 10, color: '#ff3a2a', dead: false }, o);
  G.telegraphs.push(t);
  return t;
}
function pointInTelegraph(t, x, y, pad) {
  if (t.shape === 'circle') return dist(t.x, t.y, x, y) < t.r + pad;
  const dx = x - t.x, dy = y - t.y;
  const c = Math.cos(t.angle), s = Math.sin(t.angle);
  const along = dx * c + dy * s, across = -dx * s + dy * c;
  return along > -pad && along < t.len + pad && Math.abs(across) < t.width / 2 + pad;
}
export function updateTelegraphs(dt) {
  const p = G.player;
  for (const t of G.telegraphs) {
    if (t.src && t.src.dead && !t.persist) { t.dead = true; continue; }
    if (t.follow) { t.x = t.follow.x; t.y = t.follow.y; if (t.followAngle) t.angle = t.follow.facing; }
    t.t += dt;
    if (t.t >= t.dur) {
      t.dead = true;
      if (t.dmg > 0 && p && !p.dead && pointInTelegraph(t, p.x, p.y, p.r * 0.5)) damagePlayer(t.dmg, { x: t.x, y: t.y });
      if (t.hurtEnemies) for (const e of G.enemies.slice()) if (!e.dead && e !== t.src && pointInTelegraph(t, e.x, e.y, e.r)) damageEnemy(e, t.hurtEnemies, { kind: 'aoe', noProc: true, color: '#ffb347' });
      if (!t.silent) {
        if (t.shape === 'circle') {
          fx.blast(t.x, t.y, t.r * 0.7, t.color, 0.25);
          fx.ring(t.x, t.y, t.r * 0.4, t.r, t.color, 0.28, 6, true);
          sparks(t.x, t.y, 8, t.color, 300);
          flashLight(t.x, t.y, t.r * 2.2, t.color, 0.25);
          shake(Math.min(8, t.r / 18));
        } else {
          fx.beam(t.x, t.y, t.x + Math.cos(t.angle) * t.len, t.y + Math.sin(t.angle) * t.len, t.color, 0.22, t.width * 0.5);
        }
      }
      if (t.onFire) t.onFire(t);
    }
  }
  compact(G.telegraphs);
}
export function drawTelegraphs(c) {
  for (const t of G.telegraphs) {
    const k = clamp(t.t / t.dur, 0, 1);
    const urgent = k > 0.8 ? (Math.sin(G.time * 50) > 0 ? 1 : 0.6) : 1;
    if (t.shape === 'circle') {
      c.save(); c.translate(t.x, t.y);
      c.globalAlpha = 0.16 * urgent; c.fillStyle = t.color;
      c.beginPath(); c.arc(0, 0, t.r, 0, TAU); c.fill();
      c.globalAlpha = 0.34 * urgent;
      c.beginPath(); c.arc(0, 0, t.r * k, 0, TAU); c.fill();
      c.globalAlpha = 0.9 * urgent; c.strokeStyle = t.color; c.lineWidth = 2.5;
      c.setLineDash([10, 7]); c.lineDashOffset = -G.time * 40;
      c.beginPath(); c.arc(0, 0, t.r, 0, TAU); c.stroke();
      c.setLineDash([]);
      c.restore();
    } else {
      c.save(); c.translate(t.x, t.y); c.rotate(t.angle);
      c.globalAlpha = 0.14 * urgent; c.fillStyle = t.color;
      c.fillRect(0, -t.width / 2, t.len, t.width);
      c.globalAlpha = 0.34 * urgent;
      c.fillRect(0, -t.width / 2, t.len * k, t.width);
      c.globalAlpha = 0.85 * urgent; c.strokeStyle = t.color; c.lineWidth = 2;
      c.strokeRect(0, -t.width / 2, t.len, t.width);
      c.restore();
    }
  }
  c.globalAlpha = 1;
}

// ---------------------------------------------------------------------------------------------
// Projectiles
// ---------------------------------------------------------------------------------------------
/** Generic projectile. Extra fields: update(p,dt), onHit(p,e) -> true to keep going, onDeath(p), draw(c,p) */
export function spawnProjectile(o) {
  const p = Object.assign({ r: 6, dmg: 5, team: 'enemy', life: 4, color: '#ff5a3c', pierce: false, t: 0, dead: false, angle: 0 }, o);
  if (o.speed !== undefined) { p.vx = Math.cos(p.angle) * o.speed; p.vy = Math.sin(p.angle) * o.speed; }
  if (p.team === 'player' && !p.hit) p.hit = new Set();
  G.projectiles.push(p);
  return p;
}
/** Enemy bullet helper. */
export function bullet(x, y, angle, speed, dmg, o) {
  return spawnProjectile(Object.assign({ x, y, angle, speed, dmg, team: 'enemy', r: 7, color: '#ff5a3c', life: 5 }, o));
}

export function updateProjectiles(dt) {
  const pl = G.player, room = G.room;
  for (const p of G.projectiles) {
    if (p.dead) continue;
    p.t += dt; p.life -= dt;
    if (p.update) p.update(p, dt);
    if (p.dead) continue;
    if (p.accel) { const s = 1 + p.accel * dt; p.vx *= s; p.vy *= s; }
    if (p.turn) { // curving bullets
      const c = Math.cos(p.turn * dt), s = Math.sin(p.turn * dt);
      const vx = p.vx * c - p.vy * s; p.vy = p.vx * s + p.vy * c; p.vx = vx;
    }
    if (p.homing && p.team === 'enemy' && pl && !pl.dead && p.t < (p.homeFor || 2.5)) {
      const sp = Math.hypot(p.vx, p.vy), a = Math.atan2(p.vy, p.vx);
      const want = Math.atan2(pl.y - p.y, pl.x - p.x);
      const na = a + clamp(angDiff(a, want), -p.homing * dt, p.homing * dt);
      p.vx = Math.cos(na) * sp; p.vy = Math.sin(na) * sp;
    }
    p.x += p.vx * dt; p.y += p.vy * dt;
    if (p.life <= 0) { killProjectile(p, false); continue; }
    if (!p.ghost && (blocksProjectile(room, p.x, p.y) || outOfRoom(room, p.x, p.y))) { killProjectile(p, true); continue; }
    if (p.team === 'enemy') {
      if (pl && !pl.dead && dist2(p.x, p.y, pl.x, pl.y) < (p.r + pl.r * 0.75) ** 2) {
        if (pl.invuln > 0) { if (pl.dodgeT > 0) closeCall(pl); if (pl.state === 'dash') continue; }
        if (damagePlayer(p.dmg, { x: p.x - p.vx * 0.1, y: p.y - p.vy * 0.1 })) killProjectile(p, true);
      }
    } else {
      for (const e of G.enemies) {
        if (e.dead || e.spawnT > 0 || e.untargetable || p.hit.has(e)) continue;
        const rr = p.r + e.r;
        if (dist2(p.x, p.y, e.x, e.y) > rr * rr) continue;
        p.hit.add(e);
        let keep = p.pierce;
        if (p.onHit) keep = p.onHit(p, e) || keep;
        else damageEnemy(e, p.dmg, { kind: p.kind || 'cast', slot: p.slot, angle: Math.atan2(p.vy, p.vx), knock: p.knock || 60, color: p.color });
        if (!keep) { killProjectile(p, true); break; }
      }
      if (!p.dead && p.breaks !== false) breakProps(p.x, p.y, p.r + 4);
    }
  }
  compact(G.projectiles);
}
function killProjectile(p, impact) {
  if (p.dead) return;
  p.dead = true;
  if (p.onDeath) p.onDeath(p, impact);
  else if (impact) sparks(...up(p.x, p.y, PROJ_LIFT), 4, p.color, 160);
}
export function drawProjectile(c, p) {
  if (p.draw) { p.draw(c, p); return; }
  // default: glowing orb (enemy bullets must be instantly readable)
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, p.x, p.y, p.r * 3.2, p.color, 0.75);
  c.globalCompositeOperation = 'source-over';
  if (p.team === 'enemy') {
    c.fillStyle = '#1a0408'; c.beginPath(); c.arc(p.x, p.y, p.r + 1.5, 0, TAU); c.fill();
    c.fillStyle = p.color; c.beginPath(); c.arc(p.x, p.y, p.r, 0, TAU); c.fill();
    c.fillStyle = '#fff'; c.beginPath(); c.arc(p.x, p.y, p.r * 0.5, 0, TAU); c.fill();
  } else {
    c.fillStyle = '#fff'; c.beginPath(); c.arc(p.x, p.y, p.r * 0.7, 0, TAU); c.fill();
  }
}

// ---------------------------------------------------------------------------------------------
// Lingering zones (flame trails, enemy fire pools)
// ---------------------------------------------------------------------------------------------
export function spawnZone(o) {
  const z = Object.assign({ r: 30, t: 0, dur: 2, tick: 0.25, tickT: 0, dmg: 5, color: '#ff7a2a', team: 'player', dead: false, ph: rand(10) }, o);
  G.zones.push(z);
  return z;
}
export function updateZones(dt) {
  const p = G.player;
  for (const z of G.zones) {
    z.t += dt; z.tickT -= dt;
    if (z.t >= z.dur) { z.dead = true; continue; }
    if (chance(dt * 7)) embers(z.x + rand(-z.r, z.r) * 0.7, z.y + rand(-z.r, z.r) * 0.7, 1, z.color, { up: 60, size: 4 });
    if (z.tickT <= 0) {
      z.tickT = z.tick;
      if (z.team === 'player') {
        for (const e of G.enemies.slice()) {
          if (e.dead || e.flying && z.ground) continue;
          if (dist(z.x, z.y, e.x, e.y) < z.r + e.r) { damageEnemy(e, z.dmg, { kind: 'dot', noProc: true, color: z.color }); if (z.each) z.each(e); }
        }
      } else if (p && !p.dead && p.state !== 'dash' && dist(z.x, z.y, p.x, p.y) < z.r + p.r * 0.4) {
        damagePlayer(z.dmg, { hazard: true });
      }
    }
  }
  compact(G.zones);
}
export function drawZones(c) {
  c.globalCompositeOperation = 'lighter';
  for (const z of G.zones) {
    const k = z.t / z.dur;
    const a = (k < 0.1 ? k / 0.1 : k > 0.75 ? (1 - k) / 0.25 : 1) * (0.75 + 0.25 * Math.sin(G.time * 12 + z.ph));
    c.save(); c.translate(z.x, z.y);
    drawGlow(c, 0, 0, z.r * 1.5, z.color, 0.5 * a);
    drawGlow(c, 0, 0, z.r * 0.8, '#ffffff', 0.16 * a);
    c.restore();
    if (z.team === 'enemy') {
      c.globalAlpha = 0.7 * a; c.strokeStyle = z.color; c.lineWidth = 2;
      c.beginPath(); c.arc(z.x, z.y, z.r, 0, TAU); c.stroke(); c.globalAlpha = 1;
    }
  }
  c.globalCompositeOperation = 'source-over';
}

// ---------------------------------------------------------------------------------------------
// Pickups (cinders burst out of enemies, then home in on the player)
// ---------------------------------------------------------------------------------------------
/** Vex's Lucky Coin: +35% cinders, rounded by chance so single cinders still count. */
export function luckyCinders(n) {
  if (!memento('coin')) return n;
  const v = n * 1.35;
  return Math.floor(v) + (Math.random() < v % 1 ? 1 : 0);
}
export function spawnPickup(kind, x, y, value = 1) {
  if (G.pickups.length > 120) { collect(G.pickups[0]); G.pickups[0].dead = true; }
  const a = rand(TAU), s = rand(60, 220);
  G.pickups.push({ kind, x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s * 0.7, z: 8, vz: rand(180, 320), value, t: 0, dead: false, ph: rand(10) });
}
function collect(k) {
  const run = G.run;
  if (!run) return;
  if (k.kind === 'cinder') { const v = luckyCinders(k.value); run.cinders += v; run.cindersEarned += v; audio.sfx('coin', { pitch: rand(0.9, 1.25), volume: 0.55 }); }
  else if (k.kind === 'heal') healPlayer(k.value);
  if (hooks.onHud) hooks.onHud();
}
export function updatePickups(dt) {
  const p = G.player;
  if (!p) return;
  const calm = G.enemies.length === 0;
  for (const k of G.pickups) {
    k.t += dt;
    k.vz -= 900 * dt; k.z += k.vz * dt;
    if (k.z < 0) { k.z = 0; k.vz *= -0.4; k.vx *= 0.6; k.vy *= 0.6; }
    const d = dist(k.x, k.y, p.x, p.y);
    if (k.t > 0.45 && (d < 150 || calm || k.t > 6)) {
      const sp = 300 + k.t * 500;
      const a = Math.atan2(p.y - k.y, p.x - k.x);
      k.vx = lerp(k.vx, Math.cos(a) * sp, 0.2); k.vy = lerp(k.vy, Math.sin(a) * sp, 0.2);
    } else { k.vx *= 1 - 3 * dt; k.vy *= 1 - 3 * dt; }
    k.x += k.vx * dt; k.y += k.vy * dt;
    if (d < 20 && k.t > 0.3) { k.dead = true; collect(k); particle(P_GLOW, ...up(k.x, k.y, 8), 0, -30, 0.25, 8, '#ffd166'); }
  }
  compact(G.pickups);
}
export function drawPickup(c, k) {
  const y = k.y - k.z - 5;
  const col = k.kind === 'heal' ? '#6ff2a0' : '#ffb347';
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, k.x, y, 11, col, 0.7);
  c.globalCompositeOperation = 'source-over';
  const w = 4.2 * Math.abs(Math.cos(k.t * 9 + k.ph)) + 1.2;
  c.fillStyle = k.kind === 'heal' ? '#d8ffe6' : '#fff1c4';
  c.beginPath(); c.ellipse(k.x, y, w, 4.6, 0, 0, TAU); c.fill();
  c.fillStyle = col;
  c.beginPath(); c.ellipse(k.x, y, w * 0.55, 2.8, 0, 0, TAU); c.fill();
}

// ---------------------------------------------------------------------------------------------
// Breakable props & melee helpers
// ---------------------------------------------------------------------------------------------
export function breakProps(x, y, r) {
  const room = G.room;
  if (!room) return;
  hitAmbient(x, y, r);
  for (const p of room.props) {
    if (!p.breakable || p.dead) continue;
    if (dist(x, y, p.x, p.y - 8) > r + p.r) continue;
    p.dead = true; p.solid = false;
    audio.sfx('urnBreak', { pitch: rand(0.9, 1.2) });
    debris(...up(p.x, p.y, 10), 7, '#7d5a4c', 200);
    smoke(...up(p.x, p.y, 8), 2, '#2a1a20', { size: 9 });
    if (G.run && chance(0.6)) { const n = randInt(1, 3); for (let i = 0; i < n; i++) spawnPickup('cinder', p.x, p.y, 1); }
    if (G.run && G.player && G.player.hp < G.player.stats.maxHp * 0.5 && chance(0.06)) spawnPickup('heal', p.x, p.y, 5);
  }
  compact(room.props);
}
/** Call fn(e) for every enemy inside a forward arc. */
export function forArc(x, y, angle, range, arc, fn) {
  const list = G.enemies.slice();
  for (const e of list) {
    if (e.dead || e.spawnT > 0 || e.untargetable) continue;
    const d = dist(x, y, e.x, e.y);
    if (d > range + e.r) continue;
    if (d > e.r + 14 && Math.abs(angDiff(angle, Math.atan2(e.y - y, e.x - x))) > arc / 2 + Math.atan2(e.r, d)) continue;
    fn(e);
  }
}
/** Nearest valid enemy to a point (optionally within range). */
export function nearestEnemy(x, y, range = 1e9, skip) {
  let best = null, bd = range * range;
  for (const e of G.enemies) {
    if (e.dead || e.spawnT > 0 || e.untargetable || (skip && skip.has(e))) continue;
    const d = dist2(x, y, e.x, e.y);
    if (d < bd) { bd = d; best = e; }
  }
  return best;
}
export { PATRONS };
