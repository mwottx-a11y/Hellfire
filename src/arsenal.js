// The weapons Ilsa forges: Pyrelance (spear), Emberstring (bow) and Anvilfall (hammer).
// player.js owns the shared action flow (states, combos, dash, cast); each entry here supplies the parts that differ:
//   start(p)            set p.atk for the next attack in the combo (p.combo is the step)
//   hit(p)              the moment the attack lands (generic weapons)
//   update(p, dt, held) per-frame attack logic for weapons that do not use the generic hitAt flow (the bow)
//   special(p)          begin the Special; specialUpdate(p, dt) runs while p.state === 'special'
//   draw(c, p, C, by)   the weapon in Wick's hands (p.aim is the on-screen angle while drawing)
import { G } from './state.js';
import { TAU, clamp, lerp, rand, dist, angTo, chance } from './util.js';
import { fx, sparks, embers, smoke, debris, shake, hitstop, flashLight, drawGlow, particle, P_GLOW, up, PROJ_LIFT, velAngle, floatText, ISO_Z } from './gfx.js';
import { hasRune, val } from './boons.js';
import { moveEntity, tileAt, WALL, VOID } from './world.js';
import { damageEnemy, aoe, explosion, spawnProjectile, spawnZone, later, stun, addBurn, breakProps, nearestEnemy } from './combat.js';
import { drawSprite, spriteReady, spriteMeta } from './sprites.js';
import { getAim, strike, slotMult, slotColor, addGhost, dsMul } from './player.js';
import { audio } from './audio.js';

const BOW_O = { scale: 0.85 };
const gear = (name) => spriteReady('gear') && spriteMeta('gear').frames[name] !== undefined;
const GEAR_O = { scale: 1 };
const solidAt = (x, y) => { const r = G.room, k = tileAt(r, x, y); return k === WALL || k === VOID; };

// ---------------------------------------------------------------------------------------------
// Pyrelance: long thrusts, a lunging finisher, and a spear hurled to burst where it lands.
// ---------------------------------------------------------------------------------------------
const SPEAR = [
  { dur: 0.24, hitAt: 0.075, dmg: 19, range: 124, arc: 0.6, lunge: 18, knock: 110 },
  { dur: 0.24, hitAt: 0.075, dmg: 19, range: 124, arc: 0.6, lunge: 18, knock: 110 },
  { dur: 0.42, hitAt: 0.15, dmg: 42, range: 158, arc: 0.66, lunge: 72, knock: 380, heavy: true },
];

const spear = {
  specialCd: 3.4, comboLen: 3, atkMove: 0.3, specMove: 0.45, aimRange: 300,
  start(p, sp) {
    const d = SPEAR[p.combo], reach = hasRune('r_sp_reach') ? 1.3 : 1;
    const sweep = d.heavy && hasRune('r_sp_sweep');
    p.aim = getAim(d.range * reach + 120);
    p.atk = {
      dur: d.dur / sp, hitAt: d.hitAt / sp, dmg: d.dmg * (sweep ? 1.15 : 1), range: (sweep ? 118 : d.range) * reach, arc: sweep ? TAU : d.arc,
      lunge: sweep ? 20 : d.lunge, knock: d.knock * (hasRune('r_heavy') ? 1.5 : 1), heavy: d.heavy, sweep, step: p.combo, dir: p.combo % 2 ? -1 : 1,
    };
  },
  hit(p) {
    const a = p.atk, col = slotColor('attack', '#ffb35a');
    if (a.sweep) {
      fx.slash(...up(p.x, p.y, 12), p.aim, a.range, TAU * 0.98, col, 0.26, 1, 0.4);
      fx.ring(p.x, p.y, 16, a.range, col, 0.25, 5, true);
      audio.sfx('swing3'); shake(5);
    } else {
      fx.thrust(...up(p.x, p.y, 14), p.aim, a.range + 8, col, a.heavy ? 0.2 : 0.13, a.heavy ? 18 : 10);
      audio.sfx(a.heavy ? 'spearHeavy' : 'spear', { pitch: 1 + a.step * 0.05 });
    }
    const n = strike('attack', a.dmg, a.range, a.arc, a.knock, a.heavy, p.aim);
    if (a.heavy && n) shake(5);
    // the tip glints where it reaches
    sparks(...up(p.x + Math.cos(p.aim) * a.range * 0.9, p.y + Math.sin(p.aim) * a.range * 0.9, 14), a.heavy ? 8 : 3, col, 200, { dir: p.aim, spread: 0.6 });
  },
  special(p) {
    p.aim = getAim(520);
    p.state = 'special'; p.stateT = 0; p.struck = false;
    p.atk = { dur: 0.26, col: slotColor('special', '#ff7a2a') };
    audio.sfx('swing3', { pitch: 0.85 });
  },
  specialUpdate(p) {
    const a = p.atk;
    if (p.struck || p.stateT < 0.08) return;
    p.struck = true;
    hurlSpear(p, p.aim, 1);
    if (hasRune('r_sp_trio')) { hurlSpear(p, p.aim - 0.26, 0.6); hurlSpear(p, p.aim + 0.26, 0.6); }
    p.kx -= Math.cos(p.aim) * 90; p.ky -= Math.sin(p.aim) * 90;
    audio.sfx('fireWhoosh'); audio.sfx('spearHeavy', { pitch: 0.8 });
    fx.thrust(...up(p.x, p.y, 16), p.aim, 60, a.col, 0.15, 16);
  },
  draw(c, p, C, by) {
    const a = p.state === 'attack' ? p.atk : null;
    let ang, ext = 0;
    const flip = Math.cos(p.aim) >= 0 ? 1 : -1;
    if (a && !a.sweep) {
      ang = p.aim;
      const k = clamp(p.stateT / a.dur, 0, 1);
      ext = Math.sin(Math.min(1, k * 2) * Math.PI) * (a.heavy ? 26 : 18) - 6;
    } else if (a && a.sweep) ang = p.aim + (p.stateT / a.dur) * TAU * 1.5;
    else if (p.state === 'special') ang = p.aim + (p.struck ? 0 : -0.4 * flip);
    else ang = flip > 0 ? -1.12 : -Math.PI + 1.12;            // held upright, tip forward
    const hx = p.x + Math.cos(p.aim) * 5, hy = by - 16 + Math.sin(p.aim) * 3;
    if (p.state === 'special' && p.struck) return;              // it has left the hand
    c.save(); c.translate(hx + Math.cos(ang) * ext, hy + Math.sin(ang) * ext * 0.7); c.rotate(ang);
    c.fillStyle = C('#2a1d2c'); c.beginPath(); c.arc(0, 0, 3.4, 0, TAU); c.fill();
    drawSpearBody(c, slotColor('attack', '#ffb35a'), C, -16, Math.cos(ang) < 0);
    c.restore();
  },
};

/** Shaft along +x from `back`; the head ends near x = 66. */
function drawSpearBody(c, col, C, back = 0, flipY = false) {
  const t = G.time;
  if (gear('spear')) {
    c.save(); if (flipY) c.scale(1, -1);
    drawSprite(c, 'gear', 'spear', 2, 0, 0, null); c.restore();      // the model runs from a butt spike at -18 to the tip at 63
  } else {
    c.strokeStyle = C('#4a352c'); c.lineWidth = 3.4; c.lineCap = 'round';
    c.beginPath(); c.moveTo(back, 0); c.lineTo(50, 0); c.stroke();
    c.fillStyle = C('#e8c27a'); c.fillRect(46, -3, 4, 6);
    c.fillStyle = C('#3b2f3f'); c.beginPath(); c.moveTo(50, -5.5); c.quadraticCurveTo(60, -5, 68, 0); c.quadraticCurveTo(60, 5, 50, 5.5); c.closePath(); c.fill();
    c.fillStyle = C('#d9d0de'); c.beginPath(); c.moveTo(50, -5.5); c.quadraticCurveTo(60, -5, 68, 0); c.lineTo(50, 0); c.closePath(); c.fill();
  }
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, 60, 0, 12, col, 0.45 + 0.15 * Math.sin(t * 9));
  c.globalCompositeOperation = 'source-over';
}

function hurlSpear(p, angle, scale) {
  const col = slotColor('special', '#ff7a2a');
  const pin = hasRune('r_sp_pin');
  const dmg = 40 * scale * slotMult('special'), blast = 46 * scale * slotMult('special'), R = (pin ? 1.5 : 1) * 88;
  spawnProjectile({
    team: 'player', x: p.x + Math.cos(angle) * 16, y: p.y + Math.sin(angle) * 16, angle, speed: 980, r: 14, life: 2.2,
    pierce: true, ghost: true, color: col, kind: 'special', slot: 'special', travelled: 0, stuckT: 0, scale,
    update(pr, dt) {
      if (pr.stuck) {
        pr.stuckT += dt;
        if (chance(dt * 20)) embers(...up(pr.x, pr.y, 18), 1, col, { up: 50, size: 4 });
        if (pr.stuckT >= 0.5) {
          pr.dead = true;
          explosion(pr.x, pr.y, R, col, scale >= 1);
          aoe(pr.x, pr.y, R, blast, { kind: 'aoe', slot: 'special', color: '#ffb347', knock: 260, each: (e) => { if (pin) stun(e, 1.2); } });
        }
        return;
      }
      const sp = Math.hypot(pr.vx, pr.vy);
      pr.travelled += sp * dt;
      const nx = pr.x + pr.vx * dt * 1.2, ny = pr.y + pr.vy * dt * 1.2;
      if (pr.travelled > 430 * (0.75 + 0.25 * scale) || solidAt(nx, ny)) {
        pr.stuck = true; pr.vx = 0; pr.vy = 0; pr.angle = velAngle(Math.cos(angle), Math.sin(angle));
        audio.sfx('spearHeavy', { pitch: 0.7, volume: 0.6 });
        sparks(...up(pr.x, pr.y, 6), 8, col, 220); shake(3);
      }
      if (chance(dt * 40)) particle(P_GLOW, ...up(pr.x, pr.y, PROJ_LIFT), rand(-20, 20), rand(-20, 20), 0.25, 5, col);
    },
    onHit(pr, e) {
      if (pr.stuck) return true;
      damageEnemy(e, dmg, { kind: 'special', slot: 'special', angle, knock: 160, heavy: true, color: col });
      if (pin) stun(e, 1.2);
      return true;
    },
    draw(c, pr) {
      c.save(); c.translate(pr.x, pr.y);
      if (pr.stuck) {
        // planted in the floor, quivering, about to burst
        const k = pr.stuckT / 0.5;
        c.translate(0, PROJ_LIFT * ISO_Z);
        c.rotate(-Math.PI / 2 + (Math.cos(pr.angle) >= 0 ? 0.55 : -0.55) + Math.sin(pr.stuckT * 60) * 0.04 * (1 - k));
        c.translate(-58, 0);
        drawSpearBody(c, col, (x) => x, -8, Math.cos(pr.angle) < 0);
        c.restore();
        c.globalCompositeOperation = 'lighter';
        drawGlow(c, pr.x, pr.y + PROJ_LIFT * ISO_Z - 6, 20 + 40 * k, col, 0.4 + 0.4 * k);
        c.globalCompositeOperation = 'source-over';
        return;
      }
      const va = velAngle(pr.vx, pr.vy); c.rotate(va); c.translate(-46, 0);
      c.globalCompositeOperation = 'lighter';
      drawGlow(c, 40, 0, 30, col, 0.6);
      c.fillStyle = col; c.globalAlpha = 0.35; c.fillRect(-60, -3, 70, 6); c.globalAlpha = 1;
      c.globalCompositeOperation = 'source-over';
      drawSpearBody(c, col, (x) => x, -8, Math.cos(va) < 0);
      c.restore();
    },
  });
}

// ---------------------------------------------------------------------------------------------
// Emberstring: hold to draw. Release in the flash for a perfect shot; let it reach full draw and it looses itself.
// ---------------------------------------------------------------------------------------------
const FULL = 0.62, PERF0 = 0.42, PERF1 = 0.58;
const bow = {
  specialCd: 3.2, comboLen: 1, atkMove: 0.6, specMove: 0.5, aimRange: 520, holds: true,
  start(p) {
    p.aim = getAim(560);
    p.atk = { dur: 99, t: 0, fired: false, rec: 0, dir: 1, step: 0, lunge: 0, pinged: false };
    audio.sfx('bowDraw', { volume: 0.55 });
  },
  /** Returns true when the attack is over. */
  update(p, dt, held) {
    const a = p.atk;
    if (a.fired) { a.rec -= dt; return a.rec <= 0; }
    a.t += dt * (hasRune('r_bw_quick') ? 1.35 : 1) * p.stats.atkSpeed;
    const want = getAim(560);
    p.aim += Math.atan2(Math.sin(want - p.aim), Math.cos(want - p.aim)) * Math.min(1, dt * 18);
    if (!a.pinged && a.t >= PERF0) { a.pinged = true; audio.sfx('bowReady', { volume: 0.5 }); }
    if (!held || a.t >= FULL) fireArrow(p, a);
    return false;
  },
  special(p) {
    p.state = 'special'; p.stateT = 0; p.struck = false;
    p.aim = getAim(560);
    p.atk = { dur: 0.24, col: slotColor('special', '#ff7a2a') };
  },
  specialUpdate(p) {
    if (p.struck || p.stateT < 0.06) return;
    p.struck = true;
    const col = p.atk.col, m = slotMult('special');
    if (hasRune('r_bw_rain')) {
      // Ember Rain: arrows fall on the target area
      const t = nearestEnemy(p.x + Math.cos(p.aim) * 200, p.y + Math.sin(p.aim) * 200, 300);
      const tx = t ? t.x : p.x + Math.cos(p.aim) * 200, ty = t ? t.y : p.y + Math.sin(p.aim) * 200;
      audio.sfx('volley');
      fx.ring(tx, ty, 20, 120, col, 0.5, 3, true);
      for (let i = 0; i < 16; i++) {
        later(0.12 + i * 0.05, () => {
          const a = rand(TAU), r = Math.sqrt(Math.random()) * 110, x = tx + Math.cos(a) * r, y = ty + Math.sin(a) * r;
          fx.beam(x, y, x, y, '#ffd9a0', 0.1, 3, 340);
          sparks(...up(x, y, 4), 3, col, 160);
          aoe(x, y, 30, 15 * m, { kind: 'aoe', slot: 'special', color: col, knock: 40 });
          if (i % 4 === 0) audio.sfx('arrowHit', { volume: 0.4 });
        });
      }
      return;
    }
    audio.sfx('volley');
    for (let i = -3; i <= 3; i++) arrow(p, p.aim + i * 0.15, 15 * m, { kind: 'special', slot: 'special', speed: 980, pierce: false, color: col, knock: 120 });
    p.kx -= Math.cos(p.aim) * 80; p.ky -= Math.sin(p.aim) * 80;
  },
  draw(c, p, C, by) {
    const a = p.state === 'attack' ? p.atk : null;
    const t = G.time;
    const hx = p.x + Math.cos(p.aim) * 11, hy = by - 18 + Math.sin(p.aim) * 6;
    const col = slotColor('attack', '#ffb35a');
    const k = a && !a.fired ? clamp(a.t / FULL, 0, 1) : 0;
    const perfect = a && !a.fired && a.t >= PERF0 && a.t <= PERF1;
    c.save(); c.translate(hx, hy); c.rotate(p.aim);
    // limbs (bend a little with the draw)
    const G3 = gear('bow');
    const L = G3 ? 19.5 : 19, nx = G3 ? -6.5 : -3, bend = 7 + k * 3, pull = nx - k * 13;
    if (G3) {
      c.save(); if (Math.cos(p.aim) < 0) c.scale(1, -1); drawSprite(c, 'gear', 'bow', 2, 0, 0, BOW_O); c.restore();
    } else {
      c.strokeStyle = C('#0b0710'); c.lineWidth = 5; c.lineCap = 'round';
      c.beginPath(); c.moveTo(-3, -L); c.quadraticCurveTo(bend + 4, 0, -3, L); c.stroke();
      c.strokeStyle = C('#5a3a28'); c.lineWidth = 3;
      c.beginPath(); c.moveTo(-3, -L); c.quadraticCurveTo(bend + 4, 0, -3, L); c.stroke();
      c.fillStyle = C('#e8c27a'); c.fillRect(-5, -L - 2, 4, 4); c.fillRect(-5, L - 2, 4, 4);
    }
    // string
    c.strokeStyle = perfect ? '#fff3c4' : 'rgba(255,230,200,0.85)'; c.lineWidth = 1.2;
    c.beginPath(); c.moveTo(nx, -L); c.lineTo(pull, 0); c.lineTo(nx, L); c.stroke();
    // nocked arrow
    if (a && !a.fired) {
      c.strokeStyle = C('#3a2a22'); c.lineWidth = 2; c.beginPath(); c.moveTo(pull, 0); c.lineTo(pull + 30, 0); c.stroke();
      c.globalCompositeOperation = 'lighter';
      drawGlow(c, pull + 30, 0, 8 + k * 10, perfect ? '#fff3c4' : col, 0.5 + k * 0.4);
      c.globalCompositeOperation = 'source-over';
    }
    c.restore();
    // the draw meter: a ring that fills and flashes in the perfect window
    if (a && !a.fired && a.t > 0.06) {
      const cx = p.x, cy = by - 52;
      c.lineWidth = 3; c.strokeStyle = 'rgba(8,4,10,0.6)';
      c.beginPath(); c.arc(cx, cy, 9, 0, TAU); c.stroke();
      c.strokeStyle = perfect ? '#fff3c4' : k >= 1 ? col : '#e8c27a';
      c.beginPath(); c.arc(cx, cy, 9, -Math.PI / 2, -Math.PI / 2 + TAU * k); c.stroke();
      // the perfect window is marked on the ring
      c.strokeStyle = 'rgba(255,243,196,0.5)'; c.lineWidth = 1.5;
      c.beginPath(); c.arc(cx, cy, 13, -Math.PI / 2 + TAU * PERF0 / FULL, -Math.PI / 2 + TAU * PERF1 / FULL); c.stroke();
      if (perfect) { c.globalCompositeOperation = 'lighter'; drawGlow(c, cx, cy, 22, '#ffd166', 0.5 + 0.3 * Math.sin(t * 40)); c.globalCompositeOperation = 'source-over'; }
    }
  },
};

function fireArrow(p, a) {
  a.fired = true; a.rec = 0.14 / p.stats.atkSpeed;
  const col = slotColor('attack', '#ffb35a');
  const perfect = a.t >= PERF0 && a.t <= PERF1;
  const k = clamp(a.t / FULL, 0, 1);
  const m = slotMult('attack') * dsMul();
  const pierceAll = hasRune('r_bw_pierce');
  let dmg, o;
  if (k < 0.3) { dmg = 13; o = { speed: 950, pierce: pierceAll, r: 7 }; audio.sfx('bowShot', { volume: 0.7, pitch: 1.15 }); }
  else {
    dmg = perfect ? 40 : lerp(18, 40, (k - 0.3) / 0.7);
    o = { speed: 1150, pierce: pierceAll || k >= 0.98 || perfect, r: 9, crit: perfect || undefined, power: true };
    audio.sfx('bowShot', { volume: 1, pitch: perfect ? 1.25 : 0.95 });
    if (perfect) {
      audio.sfx('bowPerfect');
      floatText(...up(p.x, p.y, 70), 'PERFECT', '#fff3c4', 13, { dur: 0.6 });
      fx.ring(...up(p.x + Math.cos(p.aim) * 20, p.y + Math.sin(p.aim) * 20, 18), 4, 34, '#fff3c4', 0.2, 3);
      hitstop(0.03);
    }
  }
  if (pierceAll) dmg *= 1.15;
  o.color = perfect ? '#fff3c4' : col; o.kind = 'attack'; o.slot = 'attack'; o.knock = o.power ? 150 : 50;
  arrow(p, p.aim, dmg * m, o);
  if (hasRune('r_bw_split')) { arrow(p, p.aim - 0.16, dmg * m * 0.5, Object.assign({}, o, { crit: undefined })); arrow(p, p.aim + 0.16, dmg * m * 0.5, Object.assign({}, o, { crit: undefined })); }
  p.kx -= Math.cos(p.aim) * (o.power ? 60 : 20); p.ky -= Math.sin(p.aim) * (o.power ? 60 : 20);
  if (o.power) shake(2);
}

function arrow(p, angle, dmg, o) {
  const um = p.umbral > 0;
  spawnProjectile({
    team: 'player', x: p.x + Math.cos(angle) * 16, y: p.y + Math.sin(angle) * 16, angle, speed: o.speed, r: o.r || 7, life: 0.7,
    pierce: !!o.pierce, color: o.color, kind: o.kind, slot: o.slot, power: o.power,
    onHit(pr, e) {
      const crit = o.crit || (um && o.kind === 'attack') || undefined;
      damageEnemy(e, dmg * (um && o.kind === 'attack' ? 1 + val('d_dash') / 100 : 1), { kind: o.kind, slot: o.slot, angle, knock: o.knock, crit, color: o.color, heavy: o.power });
      if (um && o.kind === 'attack') G.player.umbral = 0;
      audio.sfx('arrowHit', { volume: 0.5 });
      return false;
    },
    onDeath(pr, impact) { if (impact) sparks(...up(pr.x, pr.y, PROJ_LIFT), 4, pr.color, 160); },
    draw: drawArrow,
  });
}

function drawArrow(c, pr) {
  const a = velAngle(pr.vx, pr.vy);
  c.save(); c.translate(pr.x, pr.y); c.rotate(a);
  c.globalCompositeOperation = 'lighter';
  c.globalAlpha = 0.5; c.fillStyle = pr.color;
  c.beginPath(); c.moveTo(4, -1.5); c.lineTo(pr.power ? -46 : -30, 0); c.lineTo(4, 1.5); c.fill();
  c.globalAlpha = 1; drawGlow(c, 6, 0, pr.power ? 16 : 11, pr.color, 0.8);
  c.globalCompositeOperation = 'source-over';
  if (gear('arrow')) drawSprite(c, 'gear', 'arrow', 2, -2, 0, null);
  else {
    c.strokeStyle = '#3a2a22'; c.lineWidth = 2; c.beginPath(); c.moveTo(-16, 0); c.lineTo(6, 0); c.stroke();
    c.fillStyle = '#fff3c4'; c.beginPath(); c.moveTo(11, 0); c.lineTo(4, -3); c.lineTo(4, 3); c.closePath(); c.fill();
    c.fillStyle = '#e8dcc8'; c.beginPath(); c.moveTo(-16, 0); c.lineTo(-20, -4); c.lineTo(-12, 0); c.lineTo(-20, 4); c.closePath(); c.fill();
  }
  c.restore();
}

// ---------------------------------------------------------------------------------------------
// Anvilfall: slow, crushing swings that shake the floor, and a leap that lands like a falling anvil.
// ---------------------------------------------------------------------------------------------
const HAMMER = [
  { dur: 0.54, hitAt: 0.28, dmg: 46, range: 96, arc: 1.7, lunge: 30, knock: 380, smash: true },
  { dur: 0.5, hitAt: 0.22, dmg: 40, range: 106, arc: 2.7, lunge: 26, knock: 440, sweep: true },
];
const hammer = {
  specialCd: 5, comboLen: 2, atkMove: 0.15, specMove: 0, aimRange: 240, lockDash: true,
  start(p, sp) {
    const d = HAMMER[p.combo];
    p.aim = getAim(d.range + 140);
    p.atk = { dur: d.dur / sp, hitAt: d.hitAt / sp, dmg: d.dmg, range: d.range, arc: d.arc, lunge: d.lunge, knock: d.knock * (hasRune('r_heavy') ? 1.3 : 1), heavy: true, smash: d.smash, sweep: d.sweep, step: p.combo, dir: 1 };
    audio.sfx('hammerLift', { volume: 0.6, pitch: d.smash ? 1 : 1.15 });
  },
  hit(p) {
    const a = p.atk, col = slotColor('attack', '#ffb35a');
    const concuss = hasRune('r_hm_stun');
    const n = strike('attack', a.dmg, a.range, a.arc, a.knock, true, p.aim);
    if (concuss) for (const e of G.enemies) if (!e.dead && e.lastHit === G.time) stun(e, 0.6);
    if (a.smash) {
      const x = p.x + Math.cos(p.aim) * 62, y = p.y + Math.sin(p.aim) * 62;
      audio.sfx('slam', { volume: 0.9 }); shake(n ? 9 : 6); hitstop(n ? 0.05 : 0.02);
      fx.ring(x, y, 10, 84, col, 0.3, 7, true);
      fx.blast(...up(x, y, 6), 50, col, 0.2);
      debris(...up(x, y, 6), 8, '#5a4a48', 260);
      smoke(...up(x, y, 4), 4, '#2a1a20', { size: 14, speed: 80 });
      flashLight(x, y, 220, col, 0.25);
      aoe(x, y, 72, 16 * slotMult('attack') * dsMul(), { kind: 'aoe', color: col, knock: 200, each: concuss ? (e) => stun(e, 0.6) : null });
      if (hasRune('r_hm_after')) later(0.4, () => {
        fx.ring(x, y, 20, 130, col, 0.35, 6, true); audio.sfx('slam', { volume: 0.5, pitch: 1.3 }); shake(5);
        aoe(x, y, 130, 24 * slotMult('attack'), { kind: 'aoe', color: col, knock: 240 });
      });
    } else {
      fx.slash(...up(p.x, p.y, 12), p.aim, a.range, a.arc, col, 0.24, 1, 0.6);
      audio.sfx('swing3', { pitch: 0.7 }); shake(n ? 6 : 3);
      if (hasRune('r_hm_after')) later(0.4, () => { fx.ring(p.x, p.y, 20, 120, col, 0.3, 5, true); aoe(p.x, p.y, 120, 18 * slotMult('attack'), { kind: 'aoe', color: col, knock: 200 }); audio.sfx('slam', { volume: 0.4, pitch: 1.4 }); });
    }
  },
  special(p) {
    const t = nearestEnemy(p.x + Math.cos(p.aim) * 120, p.y + Math.sin(p.aim) * 120, 260) || null;
    p.aim = t ? angTo(p.x, p.y, t.x, t.y) : getAim(300);
    const d = t ? Math.min(240, Math.max(40, dist(p.x, p.y, t.x, t.y) - 10)) : 170;
    p.state = 'special'; p.stateT = 0; p.struck = false;
    p.atk = { dur: 0.56, col: slotColor('special', '#ff7a2a'), fx: p.x, fy: p.y, tx: p.x + Math.cos(p.aim) * d, ty: p.y + Math.sin(p.aim) * d };
    p.invuln = Math.max(p.invuln, 0.62);
    audio.sfx('leap'); audio.sfx('fireWhoosh', { volume: 0.6 });
    smoke(...up(p.x, p.y, 4), 5, '#3a2a30', { size: 12, a: 0.5 });
  },
  specialUpdate(p, dt) {
    const a = p.atk;
    const k = clamp(p.stateT / a.dur, 0, 1);
    p.lift = Math.sin(k * Math.PI) * 92;
    const e = k * k * (3 - 2 * k);
    const nx = lerp(a.fx, a.tx, e), ny = lerp(a.fy, a.ty, e);
    moveEntity(G.room, p, nx - p.x, ny - p.y);
    p.ghostT -= dt;
    if (p.ghostT <= 0 && k > 0.15) { p.ghostT = 0.05; addGhost(a.col); }
    if (k >= 1 && !p.struck) {
      p.struck = true; p.lift = 0;
      const big = hasRune('r_hm_leap');
      const R = big ? 182 : 130;
      const m = slotMult('special');
      audio.sfx('slam'); audio.sfx('explode', { volume: 0.6 });
      shake(14); hitstop(0.08); flashLight(p.x, p.y, R * 2.4, a.col, 0.4);
      fx.ring(p.x, p.y, 20, R, a.col, 0.4, 10, true);
      fx.ring(p.x, p.y, 10, R * 0.6, '#fff3c4', 0.25, 5, true);
      fx.blast(...up(p.x, p.y, 10), R * 0.6, a.col, 0.3);
      debris(...up(p.x, p.y, 6), 14, '#5a4a48', 340);
      embers(...up(p.x, p.y, 8), 16, a.col, { speed: 260, up: 40, size: 6 });
      smoke(...up(p.x, p.y, 6), 7, '#2a1a20', { size: 20, speed: 120 });
      aoe(p.x, p.y, R, 70 * m, { kind: 'aoe', slot: 'special', color: '#ffd9a0', knock: 420, heavy: true, each: (o) => stun(o, 0.8) });
      if (big) for (let i = 0; i < 6; i++) { const an = (i / 6) * TAU; spawnZone({ x: p.x + Math.cos(an) * 70, y: p.y + Math.sin(an) * 70, r: 34, dur: 3, dmg: 9 * m, color: '#ff7a2a', each: (o) => addBurn(o, 1) }); }
      breakProps(p.x, p.y, R);
    }
  },
  draw(c, p, C, by) {
    const a = p.state === 'attack' ? p.atk : null;
    const flip = Math.cos(p.aim) >= 0 ? 1 : -1;
    let ang;
    if (a) {
      if (p.stateT < a.hitAt) {
        const k = p.stateT / a.hitAt;
        ang = a.smash ? p.aim - flip * (2.5 - 0.3 * k) : p.aim - (a.arc / 2 + 0.9 * (1 - k)) * flip;
      } else {
        const k = clamp((p.stateT - a.hitAt) / 0.08, 0, 1);
        ang = a.smash ? p.aim + flip * 0.1 * (1 - k) : p.aim + (a.arc / 2) * flip * k;
      }
    } else if (p.state === 'special') ang = -Math.PI / 2 - flip * 0.4 + (p.struck ? Math.PI * 0.9 * flip : 0);
    else ang = flip > 0 ? -2.2 : -Math.PI + 2.2;               // over the shoulder
    const hx = p.x + Math.cos(p.aim) * 5, hy = by - 17 + Math.sin(p.aim) * 3;
    c.save(); c.translate(hx, hy); c.rotate(ang);
    c.fillStyle = C('#2a1d2c'); c.beginPath(); c.arc(0, 0, 3.8, 0, TAU); c.fill();
    if (gear('hammer')) { if (Math.cos(ang) < 0) c.scale(1, -1); drawSprite(c, 'gear', 'hammer', 2, 0, 0, null); }
    else {
      c.strokeStyle = C('#4a352c'); c.lineWidth = 4; c.lineCap = 'round';
      c.beginPath(); c.moveTo(-6, 0); c.lineTo(26, 0); c.stroke();
      c.fillStyle = C('#3b3440'); c.fillRect(22, -11, 14, 22);
      c.fillStyle = C('#5a5260'); c.fillRect(22, -11, 14, 6);
      c.fillStyle = C('#e8c27a'); c.fillRect(20, -11, 3, 22);
    }
    const col = slotColor('attack', '#ffb35a');
    c.globalCompositeOperation = 'lighter';
    drawGlow(c, 29, 0, 14, col, 0.35 + 0.12 * Math.sin(G.time * 7));
    c.globalCompositeOperation = 'source-over';
    c.restore();
  },
};

export const ARSENAL = { spear, bow, hammer };
