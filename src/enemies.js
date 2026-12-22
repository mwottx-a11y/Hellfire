// Enemy roster: generator-driven AI ("brains"), spawning, shared update loop and procedural art.
import { G, T } from './state.js';
import { drawSprite, spriteReady, dirIndex, spriteAnchor, entityFrame, hasFrame } from './sprites.js';
import { TAU, clamp, lerp, rand, randInt, chance, pick, angDiff, angTo, angApproach, dist, compact, mix, damp } from './util.js';
import { fx, sparks, embers, smoke, shake, hitstop, drawGlow, drawFlame, shadow, flashLight, light, up, kick, springSq, sqX, sqY } from './gfx.js';
import { moveEntity, lineClear, flowDir, inHazard, randomFloorPoint, resolveCircle, tileAt, FLOOR } from './world.js';
import { damagePlayer, damageEnemy, healPlayer, telegraph, bullet, updateStatuses, killEnemy, explosion, spawnZone, stun } from './combat.js';
import { has } from './boons.js';
import { AFFIXES, TWISTS, initAffix, tickAffix, slam, blastDmg } from './twists.js';
import { goreHit } from './gore.js';
import { audio } from './audio.js';

// ---------------------------------------------------------------------------------------------
// Brain helpers. Brains are generators: `const dt = yield` waits one frame and receives the frame's dt.
// ---------------------------------------------------------------------------------------------
export function* wait(e, t) { while (t > 0) t -= yield; }
export function setState(e, s) { e.state = s; e.stateT = 0; }
export const P = () => G.player;
export const dP = (e) => dist(e.x, e.y, G.player.x, G.player.y);
export const aP = (e) => angTo(e.x, e.y, G.player.x, G.player.y);
export const canSee = (e) => lineClear(G.room, e.x, e.y, G.player.x, G.player.y, !e.flying);

/** Walk toward the player, routing around obstacles. */
export function chase(e, dt, mul = 1) {
  const p = G.player;
  let ax, ay;
  if (e.flying || lineClear(G.room, e.x, e.y, p.x, p.y, true)) {
    const d = dist(e.x, e.y, p.x, p.y) || 1;
    ax = (p.x - e.x) / d; ay = (p.y - e.y) / d;
  } else {
    const f = flowDir(G.room, e.x, e.y);
    if (f.ok) { ax = f.x; ay = f.y; } else { const d = dist(e.x, e.y, p.x, p.y) || 1; ax = (p.x - e.x) / d; ay = (p.y - e.y) / d; }
  }
  walk(e, ax, ay, e.speed * mul, dt);
}
export function walk(e, ax, ay, speed, dt) {
  e.vx = lerp(e.vx, ax * speed, damp(10, dt)); e.vy = lerp(e.vy, ay * speed, damp(10, dt));
  moveEntity(G.room, e, e.vx * dt, e.vy * dt);
  if (Math.abs(e.vx) + Math.abs(e.vy) > 8) e.facing = angApproach(e.facing, Math.atan2(e.vy, e.vx), 9 * dt);
  e.moving = true;
}
/** Hold a distance band from the player while strafing. */
export function kite(e, dt, min, max) {
  const p = G.player;
  const d = dist(e.x, e.y, p.x, p.y) || 1;
  const a = Math.atan2(p.y - e.y, p.x - e.x);
  let ax = 0, ay = 0;
  if (d < min) { ax = -Math.cos(a); ay = -Math.sin(a); }
  else if (d > max) { chase(e, dt); e.facing = a; return; }
  ax += Math.cos(a + 1.57) * e.strafe * 0.6; ay += Math.sin(a + 1.57) * e.strafe * 0.6;
  const ox = e.x, oy = e.y;
  walk(e, ax, ay, e.speed * (d < min ? 1 : 0.5), dt);
  if (dist(ox, oy, e.x, e.y) < e.speed * dt * 0.2 && chance(dt * 3)) e.strafe = -e.strafe;
  e.facing = a;
}
export function face(e, dt, rate = 20) { e.facing = angApproach(e.facing, aP(e), rate * dt); }
export const touching = (e, pad = 4) => { const p = G.player; return !p.dead && dist(e.x, e.y, p.x, p.y) < e.r + p.r + pad; };

// ---------------------------------------------------------------------------------------------
// Brains
// ---------------------------------------------------------------------------------------------
function* impBrain(e) {
  yield* wait(e, rand(0.1, 0.6));
  while (true) {
    setState(e, 'idle');
    while (!(dP(e) < 84 && canSee(e))) { const dt = yield; chase(e, dt); }
    setState(e, 'windup'); e.lockAng = aP(e);
    let w = 0.4;
    while (w > 0) { const dt = yield; w -= dt; if (w > 0.15) e.lockAng = aP(e); e.facing = e.lockAng; }
    setState(e, 'attack');
    let t = 0.26, hit = false;
    while (t > 0) {
      const dt = yield; t -= dt;
      moveEntity(G.room, e, Math.cos(e.lockAng) * 340 * dt, Math.sin(e.lockAng) * 340 * dt);
      if (!hit && touching(e)) hit = damagePlayer(8 * e.dmg, { x: e.x, y: e.y }) || true;
    }
    setState(e, 'recover');
    yield* wait(e, 0.6);
  }
}

function* wispBrain(e) {
  yield* wait(e, rand(0.3, 1.2));
  while (true) {
    setState(e, 'idle');
    let cd = rand(1.4, 2.4);
    while (cd > 0 || !canSee(e)) { const dt = yield; cd -= dt; kite(e, dt, 190, 300); }
    setState(e, 'windup');
    let w = 0.55;
    while (w > 0) { const dt = yield; w -= dt; face(e, dt); }
    setState(e, 'attack');
    const a = aP(e);
    audio.sfx('enemyShoot');
    const n = e.elite ? 3 : 1;
    for (let i = 0; i < n; i++) bullet(e.x, e.y, a + (i - (n - 1) / 2) * 0.28, 235, 8 * e.dmg, { color: e.color });
    yield* wait(e, 0.3);
  }
}

function* houndBrain(e) {
  yield* wait(e, rand(0.1, 0.5));
  let cd = rand(0, 1);
  while (true) {
    setState(e, 'idle');
    while (!(cd <= 0 && dP(e) < 380 && canSee(e))) { const dt = yield; cd -= dt; if (dP(e) > 150) chase(e, dt); else { face(e, dt, 6); e.moving = false; } }
    setState(e, 'windup');
    e.lockAng = aP(e); e.facing = e.lockAng;
    const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len: 400, width: 34, dur: 0.66, dmg: 0, silent: true, src: e, color: '#ff5a2a' });
    let w = 0.66;
    while (w > 0) { const dt = yield; w -= dt; if (w > 0.25) { e.lockAng = angApproach(e.lockAng, aP(e), 2.2 * dt); e.facing = e.lockAng; tg.angle = e.lockAng; tg.x = e.x; tg.y = e.y; } }
    setState(e, 'attack');
    audio.sfx('charge');
    let t = 0.58, hit = false, crashed = false;
    while (t > 0) {
      const dt = yield; t -= dt;
      const ox = e.x, oy = e.y;
      const blocked = moveEntity(G.room, e, Math.cos(e.lockAng) * 720 * dt, Math.sin(e.lockAng) * 720 * dt);
      if (chance(dt * 40)) smoke(e.x, e.y, 1, '#3a2a30', { size: 8, a: 0.35 });
      if (!hit && touching(e, 6)) hit = damagePlayer(14 * e.dmg, { x: e.x, y: e.y }) || true;
      if (blocked && dist(ox, oy, e.x, e.y) < 720 * dt * 0.5) { crashed = true; break; }
    }
    if (crashed) {
      setState(e, 'dazed'); shake(4); sparks(...up(e.x, e.y, 10), 8, '#ffd9a0', 240); audio.sfx('hitHeavy', { volume: 0.6 });
      yield* wait(e, 1.15);
    } else { setState(e, 'recover'); yield* wait(e, 0.5); }
    cd = rand(1.2, 2.2);
  }
}

function* bruteBrain(e) {
  yield* wait(e, rand(0.2, 0.7));
  let waveCd = rand(2, 4);
  while (true) {
    setState(e, 'idle');
    while (true) {
      const dt = yield; waveCd -= dt;
      const d = dP(e);
      if (d < 118) break;
      if (waveCd <= 0 && d < 420 && d > 170 && canSee(e)) break;
      chase(e, dt);
    }
    if (dP(e) < 118) {
      setState(e, 'windup');
      audio.sfx('telegraph');
      telegraph({ x: e.x, y: e.y, r: 108, dur: 0.85, dmg: 20 * e.dmg, src: e, color: '#ff5a2a', onFire: () => { audio.sfx('slam'); shake(8); } });
      yield* wait(e, 0.85);
      setState(e, 'attack');
      yield* wait(e, 0.25);
      setState(e, 'recover');
      yield* wait(e, 0.95);
    } else {
      waveCd = rand(4.5, 6.5);
      setState(e, 'windup');
      const a = aP(e); e.facing = a;
      audio.sfx('telegraph');
      for (let i = 1; i <= 4; i++) telegraph({ x: e.x + Math.cos(a) * i * 92, y: e.y + Math.sin(a) * i * 92, r: 52, dur: 0.6 + i * 0.16, dmg: 14 * e.dmg, src: e, color: '#ff5a2a', onFire: i === 1 ? () => audio.sfx('slam', { volume: 0.7 }) : null });
      yield* wait(e, 0.75);
      setState(e, 'attack');
      yield* wait(e, 0.7);
      setState(e, 'recover');
      yield* wait(e, 0.6);
    }
  }
}

function* bloatBrain(e) {
  yield* wait(e, rand(0.1, 0.5));
  setState(e, 'idle');
  while (dP(e) > 66) { const dt = yield; chase(e, dt); }
  setState(e, 'windup');
  e.fused = true;
  audio.sfx('telegraph', { pitch: 1.3 });
  telegraph({ x: e.x, y: e.y, r: 90, dur: 0.7, dmg: 22 * e.dmg, hurtEnemies: blastDmg(40), persist: true, color: '#c8ff4a', onFire: (t) => { explosion(t.x, t.y, 90, '#c8ff4a'); } });
  yield* wait(e, 0.7);
  e.exploded = true;
  killEnemy(e, {});
}

function* knightBrain(e) {
  yield* wait(e, rand(0.2, 0.6));
  while (true) {
    setState(e, 'idle'); e.shieldDown = false;
    while (dP(e) > 76) { const dt = yield; chase(e, dt); e.facing = angApproach(e.facing, aP(e), 2.6 * dt); }
    setState(e, 'windup'); e.shieldDown = true;
    let w = 0.52;
    while (w > 0) { const dt = yield; w -= dt; e.facing = angApproach(e.facing, aP(e), 3 * dt); }
    setState(e, 'attack');
    audio.sfx('swing2', { pitch: 0.8 });
    fx.slash(...up(e.x, e.y, 14), e.facing, 86, 2.2, e.color, 0.2, 1);
    const p = G.player;
    if (dist(e.x, e.y, p.x, p.y) < 90 + p.r && Math.abs(angDiff(e.facing, aP(e))) < 1.25) damagePlayer(14 * e.dmg, { x: e.x, y: e.y });
    yield* wait(e, 0.25);
    setState(e, 'recover');
    yield* wait(e, 0.8);
  }
}

function* cantorBrain(e) {
  yield* wait(e, rand(0.4, 1.2));
  let tele = 2, n = 0;
  while (true) {
    setState(e, 'idle');
    let cd = rand(1.6, 2.5);
    while (cd > 0) {
      const dt = yield; cd -= dt; tele -= dt;
      kite(e, dt, 210, 330);
      if (tele <= 0 && dP(e) < 120) {
        tele = 4.5;
        const pt = randomFloorPoint(G.room, (x, y) => dist(x, y, G.player.x, G.player.y) > 240);
        fx.ring(...up(e.x, e.y, 16), 30, 4, e.color, 0.25, 4); smoke(...up(e.x, e.y, 16), 4, '#0a2a30', { size: 14 });
        e.x = pt.x; e.y = pt.y; audio.sfx('teleport');
        fx.ring(...up(e.x, e.y, 16), 4, 34, e.color, 0.3, 4);
      }
    }
    setState(e, 'windup');
    yield* wait(e, 0.6);
    setState(e, 'attack');
    audio.sfx('enemyShoot', { pitch: 0.8 });
    if (n++ % 2 === 0) {
      const a = aP(e), k = e.elite ? 7 : 5;
      for (let i = 0; i < k; i++) bullet(e.x, e.y, a + (i - (k - 1) / 2) * 0.24, 215, 9 * e.dmg, { color: e.color });
    } else {
      const k = e.elite ? 14 : 10, off = rand(TAU);
      for (let i = 0; i < k; i++) bullet(e.x, e.y, off + (i / k) * TAU, 150, 9 * e.dmg, { color: e.color });
    }
    yield* wait(e, 0.4);
  }
}

function* lurkerBrain(e) {
  while (true) {
    setState(e, 'burrow'); e.untargetable = true;
    let t = 3.2;
    while (t > 0 && dP(e) > 34) { const dt = yield; t -= dt; chase(e, dt, 1); if (chance(dt * 14)) smoke(e.x, e.y, 1, '#12302a', { size: 7, a: 0.4 }); }
    setState(e, 'windup');
    audio.sfx('telegraph', { pitch: 0.8 });
    telegraph({ x: e.x, y: e.y, r: 64, dur: 0.72, dmg: 16 * e.dmg, src: e, color: e.color, onFire: () => { audio.sfx('slam', { volume: 0.6, pitch: 1.3 }); } });
    yield* wait(e, 0.72);
    e.untargetable = false;
    setState(e, 'attack');
    for (let v = 0; v < 2; v++) {
      let w = 0.65;
      while (w > 0) { const dt = yield; w -= dt; face(e, dt, 5); }
      audio.sfx('enemyShoot', { pitch: 1.2 });
      for (let i = -1; i <= 1; i++) bullet(e.x, e.y, aP(e) + i * 0.3, 250, 8 * e.dmg, { color: e.color });
    }
    setState(e, 'recover');
    yield* wait(e, 1.0);
    smoke(e.x, e.y, 5, '#12302a', { size: 12 });
  }
}

function* seerBrain(e) {
  yield* wait(e, rand(0.6, 1.6));
  let n = 0;
  while (true) {
    setState(e, 'idle');
    let cd = 2.1;
    while (cd > 0) { const dt = yield; cd -= dt; face(e, dt, 4); }
    setState(e, 'windup');
    audio.sfx('telegraph', { pitch: 1.5, volume: 0.6 });
    yield* wait(e, 0.7);
    setState(e, 'attack');
    if (n++ % 3 === 2) {
      let a = aP(e);
      for (let i = 0; i < (e.elite ? 26 : 18); i++) {
        bullet(e.x, e.y, a, 190, 8 * e.dmg, { color: e.color });
        bullet(e.x, e.y, a + Math.PI, 190, 8 * e.dmg, { color: e.color });
        a += 0.36;
        if (i % 3 === 0) audio.sfx('enemyShoot', { volume: 0.5, pitch: 1.3 });
        yield* wait(e, 0.07);
      }
    } else {
      audio.sfx('enemyShoot', { pitch: 0.7 });
      const k = 11, off = (n % 2) * (Math.PI / k) + aP(e);
      for (let i = 0; i < k; i++) bullet(e.x, e.y, off + (i / k) * TAU, 175, 8 * e.dmg, { color: e.color });
    }
    yield* wait(e, 0.3);
  }
}

function* priestBrain(e) {
  yield* wait(e, rand(0.4, 1));
  let summonCd = rand(1.5, 3), orbCd = rand(1, 2);
  while (true) {
    setState(e, 'idle');
    while (summonCd > 0 && orbCd > 0) { const dt = yield; summonCd -= dt; orbCd -= dt; kite(e, dt, 250, 380); }
    setState(e, 'windup');
    yield* wait(e, 0.7);
    setState(e, 'attack');
    if (summonCd <= 0 && G.enemies.length < 12) {
      summonCd = 7.5;
      audio.sfx('summon');
      fx.ring(e.x, e.y, 10, 80, e.color, 0.4, 4, true);
      for (let i = 0; i < 2; i++) {
        const pt = randomFloorPoint(G.room, (x, y) => dist(x, y, e.x, e.y) < 130 && dist(x, y, G.player.x, G.player.y) > 90);
        spawnEnemy('imp', pt.x, pt.y, { delay: 0.5, minion: true });
      }
    } else {
      if (summonCd <= 0) summonCd = 3;
      orbCd = 3.2;
      audio.sfx('enemyShoot', { pitch: 0.6 });
      bullet(e.x, e.y, aP(e), 150, 10 * e.dmg, { color: e.color, homing: 1.9, homeFor: 3.2, r: 9, life: 5.5 });
      if (e.elite) bullet(e.x, e.y, aP(e) + 0.7, 150, 10 * e.dmg, { color: e.color, homing: 1.9, homeFor: 3.2, r: 9, life: 5.5 });
    }
    yield* wait(e, 0.5);
  }
}

function* execBrain(e) {
  yield* wait(e, rand(0.3, 0.9));
  while (true) {
    setState(e, 'idle');
    let t = rand(0.7, 1.3);
    while (t > 0) { const dt = yield; t -= dt; if (dP(e) > 200) chase(e, dt, 0.7); else face(e, dt, 6); }
    const reps = e.elite ? 3 : 2;
    for (let i = 0; i < reps; i++) {
      // blink to a flank
      const p = G.player;
      const pt = randomFloorPoint(G.room, (x, y) => { const d = dist(x, y, p.x, p.y); return d > 120 && d < 190 && lineClear(G.room, x, y, p.x, p.y, true); });
      fx.ring(...up(e.x, e.y, 18), 30, 4, e.color, 0.2, 4); smoke(...up(e.x, e.y, 14), 4, '#120818', { size: 14 });
      e.x = pt.x; e.y = pt.y; audio.sfx('teleport', { pitch: 1.2 });
      fx.ring(...up(e.x, e.y, 18), 4, 34, e.color, 0.25, 4);
      setState(e, 'windup');
      e.lockAng = aP(e); e.facing = e.lockAng;
      const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len: 250, width: 40, dur: 0.5, dmg: 0, silent: true, src: e, color: '#ff3a5a' });
      let w = 0.5;
      while (w > 0) { const dt = yield; w -= dt; if (w > 0.2) { e.lockAng = aP(e); e.facing = e.lockAng; tg.angle = e.lockAng; } }
      setState(e, 'attack');
      audio.sfx('swing3', { pitch: 1.2 });
      fx.thrust(...up(e.x, e.y, 14), e.lockAng, 250, '#ff3a5a', 0.25, 24);
      let dt2 = 0.25, hit = false;
      while (dt2 > 0) {
        const dt = yield; dt2 -= dt;
        moveEntity(G.room, e, Math.cos(e.lockAng) * 1000 * dt, Math.sin(e.lockAng) * 1000 * dt);
        if (!hit && touching(e, 12)) hit = damagePlayer(15 * e.dmg, { x: e.x, y: e.y }) || true;
      }
      yield* wait(e, 0.22);
    }
    setState(e, 'recover');
    yield* wait(e, 1.5);
  }
}


// ---------------------------------------------------------------------------------------------
// Circle II and III foes
// ---------------------------------------------------------------------------------------------
/** Snuffer (the Tallow Warrens): a bell-headed candle-snuffer that hops in and claps down. */
function* snufferBrain(e) {
  yield* wait(e, rand(0.1, 0.6));
  while (true) {
    setState(e, 'idle');
    while (!(dP(e) < 150 && canSee(e))) { const dt = yield; chase(e, dt); }
    setState(e, 'windup');
    e.lockAng = aP(e); e.facing = e.lockAng;
    const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len: 150, width: 64, dur: 0.55, dmg: 0, silent: true, src: e, color: '#ffc860' });
    let w = 0.55;
    while (w > 0) { const dt = yield; w -= dt; if (w > 0.22) { e.lockAng = angApproach(e.lockAng, aP(e), 4 * dt); e.facing = e.lockAng; tg.angle = e.lockAng; tg.x = e.x; tg.y = e.y; } }
    setState(e, 'attack');
    audio.sfx('swing2', { pitch: 1.3, volume: 0.6 });
    let t = 0.22;
    while (t > 0) { const dt = yield; t -= dt; moveEntity(G.room, e, Math.cos(e.lockAng) * 560 * dt, Math.sin(e.lockAng) * 560 * dt); }
    // the clap: a puff of black smoke that snuffs whatever is under it
    audio.sfx('waxSplat', { volume: 0.7, pitch: 0.9 }); shake(3);
    smoke(...up(e.x, e.y, 6), 6, '#1a1210', { size: 14, speed: 120 });
    fx.ring(e.x, e.y, 10, 56, '#ffc860', 0.25, 4, true);
    const p = G.player;
    if (!p.dead && dist(e.x, e.y, p.x, p.y) < 52 + p.r) damagePlayer(13 * e.dmg, { x: e.x, y: e.y });
    setState(e, 'recover');
    yield* wait(e, 0.8);
  }
}

/** Puffcap (the Gloam Garden): a mushroom that keeps its distance and lobs spore pods that leave poison clouds. */
function* puffcapBrain(e) {
  yield* wait(e, rand(0.4, 1.2));
  while (true) {
    setState(e, 'idle');
    let cd = rand(2, 3);
    while (cd > 0 || !canSee(e)) { const dt = yield; cd -= dt; kite(e, dt, 170, 290); }
    setState(e, 'windup');
    audio.sfx('telegraph', { pitch: 1.6, volume: 0.5 });
    yield* wait(e, 0.6);
    setState(e, 'attack');
    audio.sfx('sporePuff');
    const p = G.player, n = e.elite ? 5 : 3;
    for (let i = 0; i < n; i++) {
      const pt = i === 0 ? { x: p.x + p.vx * 0.4, y: p.y + p.vy * 0.4 } : randomFloorPoint(G.room, (x, y) => dist(x, y, p.x, p.y) < 150 && dist(x, y, p.x, p.y) > 40, 30);
      telegraph({ x: pt.x, y: pt.y, r: 44, dur: 0.85 + i * 0.12, dmg: 9 * e.dmg, color: e.color, persist: true,
        onFire: (tt) => { spawnZone({ x: tt.x, y: tt.y, r: 44, dur: 2.6, tick: 0.45, dmg: 5 * e.dmg, team: 'enemy', color: e.color }); smoke(...up(tt.x, tt.y, 8), 5, '#3a5a20', { size: 18, a: 0.5 }); } });
    }
    yield* wait(e, 0.45);
  }
}

/** Gearling (the Rime Clockworks): a wind-up soldier that zips across the room, bounces once off a wall, then unwinds. */
function* gearlingBrain(e) {
  yield* wait(e, rand(0.2, 0.7));
  let cd = rand(0.3, 1.2);
  while (true) {
    setState(e, 'idle');
    while (!(cd <= 0 && dP(e) < 360 && canSee(e))) { const dt = yield; cd -= dt; if (dP(e) > 200) chase(e, dt); else { face(e, dt, 6); e.moving = false; } }
    setState(e, 'windup');
    audio.sfx('charge', { pitch: 1.8, volume: 0.5 });
    e.lockAng = aP(e); e.facing = e.lockAng;
    const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len: 420, width: 30, dur: 0.7, dmg: 0, silent: true, src: e, color: e.color });
    let w = 0.7;
    while (w > 0) { const dt = yield; w -= dt; if (w > 0.25) { e.lockAng = angApproach(e.lockAng, aP(e), 2.6 * dt); e.facing = e.lockAng; tg.angle = e.lockAng; tg.x = e.x; tg.y = e.y; } }
    setState(e, 'attack');
    let t = 0.75, hit = false, bounced = false;
    while (t > 0) {
      const dt = yield; t -= dt;
      const ox = e.x, oy = e.y, sp = 640;
      const blocked = moveEntity(G.room, e, Math.cos(e.lockAng) * sp * dt, Math.sin(e.lockAng) * sp * dt);
      if (chance(dt * 30)) sparks(...up(e.x, e.y, 8), 1, e.color, 120);
      if (!hit && touching(e, 5)) hit = damagePlayer(12 * e.dmg, { x: e.x, y: e.y }) || true;
      if (blocked && dist(ox, oy, e.x, e.y) < sp * dt * 0.5) {
        if (bounced) break;
        bounced = true; e.lockAng = aP(e) + rand(-0.25, 0.25); e.facing = e.lockAng;
        audio.sfx('hitHeavy', { volume: 0.35, pitch: 1.8 }); sparks(...up(e.x, e.y, 10), 6, '#ffffff', 220);
      }
    }
    setState(e, 'dazed');
    yield* wait(e, 1.05);
    cd = rand(1, 2);
  }
}

/** Scarab (the Ossuary Dunes): burrows under the sand, bursts up beneath you, and sprays bone grit. */
function* scarabBrain(e) {
  yield* wait(e, rand(0.1, 0.5));
  while (true) {
    setState(e, 'burrow'); e.untargetable = true;
    let t = 2.4;
    while (t > 0 && dP(e) > 30) { const dt = yield; t -= dt; chase(e, dt, 1.15); if (chance(dt * 16)) smoke(e.x, e.y, 1, '#8a7050', { size: 6, a: 0.45 }); }
    setState(e, 'windup');
    audio.sfx('telegraph', { pitch: 1.1, volume: 0.6 });
    telegraph({ x: e.x, y: e.y, r: 54, dur: 0.62, dmg: 12 * e.dmg, src: e, color: e.color, onFire: () => audio.sfx('sandBurst') });
    yield* wait(e, 0.62);
    e.untargetable = false;
    setState(e, 'attack');
    smoke(...up(e.x, e.y, 4), 6, '#8a7050', { size: 12, speed: 140 });
    const off = rand(TAU), k = e.elite ? 8 : 5;
    for (let i = 0; i < k; i++) bullet(e.x, e.y, off + (i / k) * TAU, 190, 7 * e.dmg, { color: '#ffe0a0', r: 6 });
    yield* wait(e, 0.35);
    setState(e, 'idle');
    let walkT = rand(0.8, 1.4);
    while (walkT > 0) { const dt = yield; walkT -= dt; chase(e, dt, 0.6); }
  }
}

/** Gnasher (the Crimson Maw): a ball of teeth on stubby legs. Fast, and it always bites twice. */
function* gnasherBrain(e) {
  yield* wait(e, rand(0.1, 0.4));
  while (true) {
    setState(e, 'idle');
    while (!(dP(e) < 96 && canSee(e))) { const dt = yield; chase(e, dt); }
    for (let b = 0; b < (e.elite ? 3 : 2); b++) {
      setState(e, 'windup'); e.lockAng = aP(e);
      let w = b ? 0.2 : 0.36;
      while (w > 0) { const dt = yield; w -= dt; if (w > 0.1) e.lockAng = aP(e); e.facing = e.lockAng; }
      setState(e, 'attack');
      audio.sfx('chomp', { pitch: 1.2, volume: 0.8 });
      let t = 0.2, hit = false;
      while (t > 0) {
        const dt = yield; t -= dt;
        moveEntity(G.room, e, Math.cos(e.lockAng) * 380 * dt, Math.sin(e.lockAng) * 380 * dt);
        if (!hit && touching(e, 6)) hit = damagePlayer(10 * e.dmg, { x: e.x, y: e.y }) || true;
      }
    }
    setState(e, 'recover');
    yield* wait(e, 0.7);
  }
}

/** Shade (the Lightless Throne): a scrap of the dark that throws crescents, or slips behind you and cuts. */
function* shadeBrain(e) {
  yield* wait(e, rand(0.4, 1.0));
  let n = 0;
  while (true) {
    setState(e, 'idle');
    let t = rand(1.3, 2.1);
    while (t > 0) { const dt = yield; t -= dt; kite(e, dt, 190, 310); }
    if (n++ % 2 === 0) {
      setState(e, 'windup');
      yield* wait(e, 0.5);
      setState(e, 'attack');
      audio.sfx('enemyShoot', { pitch: 0.65 });
      const a = aP(e), k = e.elite ? 5 : 3;
      for (let i = 0; i < k; i++) bullet(e.x, e.y, a + (i - (k - 1) / 2) * 0.24, 235, 9 * e.dmg, { color: e.color, r: 8, turn: (i - (k - 1) / 2) * -0.35 });
      yield* wait(e, 0.35);
    } else {
      // slip through the dark to a spot behind the player
      setState(e, 'blink'); e.untargetable = true;
      smoke(...up(e.x, e.y, 14), 5, '#060608', { size: 14 }); audio.sfx('shadowWhoosh');
      yield* wait(e, 0.35);
      const p = G.player, back = (p.moving ? p.moveAng : p.aim) + Math.PI;
      let pt = { x: p.x + Math.cos(back) * 130, y: p.y + Math.sin(back) * 130 };
      if (!(tileAt(G.room, Math.floor(pt.x / T), Math.floor(pt.y / T)) === FLOOR)) pt = randomFloorPoint(G.room, (x, y) => { const d = dist(x, y, p.x, p.y); return d > 110 && d < 180; });
      e.x = pt.x; e.y = pt.y; e.untargetable = false;
      fx.ring(...up(e.x, e.y, 14), 4, 34, e.color, 0.25, 4);
      setState(e, 'windup');
      e.lockAng = aP(e); e.facing = e.lockAng;
      const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len: 190, width: 40, dur: 0.48, dmg: 0, silent: true, src: e, color: e.color });
      let w = 0.48;
      while (w > 0) { const dt = yield; w -= dt; if (w > 0.2) { e.lockAng = aP(e); e.facing = e.lockAng; tg.angle = e.lockAng; } }
      setState(e, 'attack');
      audio.sfx('swing3', { pitch: 1.4, volume: 0.7 });
      fx.thrust(...up(e.x, e.y, 14), e.lockAng, 190, e.color, 0.22, 20);
      let dt2 = 0.24, hit = false;
      while (dt2 > 0) {
        const dt = yield; dt2 -= dt;
        moveEntity(G.room, e, Math.cos(e.lockAng) * 790 * dt, Math.sin(e.lockAng) * 790 * dt);
        if (!hit && touching(e, 10)) hit = damagePlayer(14 * e.dmg, { x: e.x, y: e.y }) || true;
      }
      setState(e, 'recover');
      yield* wait(e, 0.75);
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Definitions
// ---------------------------------------------------------------------------------------------
function* dummyBrain(e) { for (;;) yield; }
/** A straw-and-iron practice dummy for the Hearth's training yard: it cannot die and keeps a damage-per-second tally. */
function dummyHurt(e, dmg) {
  e.hp = e.maxHp; e.kx = e.ky = 0;
  const now = G.time, y = G.yard || (G.yard = { log: [] });
  y.log.push([now, dmg]);
  e.wob = 1;
  audio.sfx('dummyHit', { volume: 0.5 });
}
export const ENEMIES = {
  dummy: { name: 'Practice Dummy', hp: 1e9, r: 15, speed: 0, mass: 999, cost: 99, color: '#e8c27a', body: '#6a4a30', cinders: [0, 0], brain: dummyBrain, draw: drawDummy, onHurt: dummyHurt },
  imp: { name: 'Cinderling', hp: 46, r: 12, speed: 150, mass: 0.8, cost: 1, color: '#ff7a2a', body: '#4a1e1c', cinders: [0, 2], brain: impBrain, draw: drawImp, interruptible: true },
  wisp: { name: 'Ash Wisp', hp: 36, r: 12, speed: 100, mass: 0.7, cost: 1.5, color: '#ffb347', body: '#d9d0c0', cinders: [1, 2], flying: true, brain: wispBrain, draw: drawWisp, interruptible: true },
  hound: { name: 'Slag Hound', hp: 82, r: 15, speed: 135, mass: 1.2, cost: 2.5, color: '#ff5a1a', body: '#2c2228', cinders: [1, 3], brain: houndBrain, draw: drawHound },
  brute: { name: 'Vault Brute', hp: 260, r: 24, speed: 72, mass: 3.5, cost: 5, color: '#ffc04a', body: '#4a3038', cinders: [3, 6], brain: bruteBrain, draw: drawBrute },
  bloat: { name: 'Blightbomb', hp: 34, r: 14, speed: 172, mass: 0.9, cost: 1.5, color: '#c8ff4a', body: '#3a4a1e', cinders: [0, 1], brain: bloatBrain, draw: drawBloat },
  knight: { name: 'Choir Knight', hp: 130, r: 16, speed: 88, mass: 2, cost: 3.5, color: '#5ce8e0', body: '#42585e', cinders: [2, 4], shield: true, brain: knightBrain, draw: drawKnight },
  cantor: { name: 'Drowned Cantor', hp: 84, r: 14, speed: 95, mass: 1, cost: 3, color: '#7ff0e8', body: '#1f4a5a', cinders: [2, 3], flying: true, brain: cantorBrain, draw: drawCantor, interruptible: true },
  lurker: { name: 'Lurker', hp: 95, r: 15, speed: 175, mass: 2, cost: 3, color: '#a8ff7a', body: '#1e4a3c', cinders: [2, 3], brain: lurkerBrain, draw: drawLurker },
  seer: { name: 'Brimstone Eye', hp: 150, r: 17, speed: 0, mass: 99, cost: 4, color: '#f06bff', body: '#2a1838', cinders: [2, 4], flying: true, brain: seerBrain, draw: drawSeer },
  priest: { name: 'Bone Priest', hp: 118, r: 15, speed: 90, mass: 1.2, cost: 4, color: '#d890ff', body: '#2a1c3a', cinders: [2, 4], brain: priestBrain, draw: drawPriest, interruptible: true },
  exec: { name: 'Executioner', hp: 185, r: 16, speed: 150, mass: 1.6, cost: 5, color: '#ff3a5a', body: '#1a1220', cinders: [3, 5], brain: execBrain, draw: drawExec },
  // Circle II
  snuffer: { name: 'Snuffer', hp: 70, r: 13, speed: 125, mass: 1, cost: 2, color: '#ffc860', body: '#3a2a2a', cinders: [1, 2], brain: snufferBrain, draw: drawFoe, interruptible: true },
  puffcap: { name: 'Puffcap', hp: 76, r: 14, speed: 62, mass: 1.2, cost: 2.5, color: '#b8ff5a', body: '#5a2aa0', cinders: [1, 3], brain: puffcapBrain, draw: drawFoe, interruptible: true },
  gearling: { name: 'Gearling', hp: 78, r: 13, speed: 105, mass: 1, cost: 2.5, color: '#bfeaff', body: '#8a6a30', cinders: [1, 3], brain: gearlingBrain, draw: drawFoe },
  // Circle III
  scarab: { name: 'Ossuary Scarab', hp: 66, r: 13, speed: 150, mass: 0.9, cost: 2, color: '#ffd060', body: '#2a4aa0', cinders: [1, 2], brain: scarabBrain, draw: drawFoe },
  gnasher: { name: 'Gnasher', hp: 92, r: 14, speed: 158, mass: 1.1, cost: 2.5, color: '#ff6a8a', body: '#a02040', cinders: [1, 3], brain: gnasherBrain, draw: drawFoe, interruptible: true },
  shade: { name: 'Shade', hp: 84, r: 12, speed: 115, mass: 0.8, cost: 3, color: '#e8e8ff', body: '#14141c', cinders: [2, 3], flying: true, brain: shadeBrain, draw: drawFoe, interruptible: true },
};
for (const k in ENEMIES) ENEMIES[k].id = k;

export function spawnEnemy(type, x, y, o = {}) {
  const def = typeof type === 'string' ? ENEMIES[type] : type;
  const run = G.run;
  const hs = (run ? run.hpScale : 1), ds = (run ? run.dmgScale : 1);
  const elite = !!o.elite;
  const tw = run && !def.boss && TWISTS[run.twist] || {};      // the chamber's twist, if it has one
  const size = (elite ? 1.22 : 1) * (o.size || 1) * (elite ? 1 : tw.size || 1);
  const hp = Math.round(def.hp * hs * (elite ? 1.9 : 1) * (o.hpMul || 1) * (elite ? 1 : tw.hp || 1));
  const e = {
    def, type: def.id, name: def.name, x, y, vx: 0, vy: 0, kx: 0, ky: 0,
    r: def.r * size, scale: size, hp, maxHp: hp, armor: elite ? Math.round(hp * 0.4) : (def.armor ? Math.round(def.armor * hs) : 0), maxArmor: 0,
    speed: def.speed * (run ? run.speedScale : 1) * (elite ? 1.08 : 1) * (tw.speed || 1), mass: def.mass * (elite ? 1.6 : tw.size > 1 ? 1.5 : 1), dmg: ds * (elite ? 1.2 : tw.dmg || 1),
    color: def.color, bodyColor: def.body, cinders: o.minion ? [0, 1] : def.cinders, flying: !!def.flying, shield: !!def.shield, boss: !!def.boss,
    interruptible: !!def.interruptible, elite, facing: Math.PI / 2, state: 'idle', stateT: 0, anim: rand(10), flash: 0,
    spawnT: o.delay === undefined ? 0.7 : o.delay, spawnDur: o.delay === undefined ? 0.7 : Math.max(0.01, o.delay), strafe: chance(0.5) ? 1 : -1,
    dead: false, hazT: 0, chillRes: def.boss ? 2.2 : elite ? 1.5 : 1, minion: !!o.minion, noLoot: false,
    onDeath: def.onDeath, onHurt: def.onHurt,
  };
  e.maxArmor = e.armor;
  if (elite && o.affix) initAffix(e, o.affix);
  e.brain = def.brain(e); e.brain.next();
  G.enemies.push(e);
  if (e.spawnT > 0) audio.sfx('enemySpawn', { volume: 0.5 });
  return e;
}
ENEMIES.bloat.onDeath = (e) => {
  if (e.exploded) return;
  // popped early: a short-fused blast where it fell
  telegraph({ x: e.x, y: e.y, r: 80, dur: 0.5, dmg: 14 * e.dmg, hurtEnemies: blastDmg(40), persist: true, color: '#c8ff4a', onFire: (t) => explosion(t.x, t.y, 80, '#c8ff4a') });
};

export function updateEnemies(dt) {
  const room = G.room, p = G.player;
  const list = G.enemies;
  for (let i = 0; i < list.length; i++) {
    const e = list[i];
    if (e.dead) continue;
    if (e.spawnT > 0) {
      e.spawnT -= dt;
      if (e.spawnT <= 0) { kick(e, -7); fx.ring(e.x, e.y, 6, e.r * 2.6, e.color, 0.3, 5, true); sparks(...up(e.x, e.y, e.r), 8, e.color, 220); smoke(...up(e.x, e.y, e.r), 3, '#150a12', { size: e.r }); }
      continue;
    }
    const slow = updateStatuses(e, dt);
    if (e.dead) continue;
    if (e.leech) {
      const l = e.leech; l.t -= dt; l.tick -= dt;
      if (l.tick <= 0) { l.tick = 0.5; damageEnemy(e, l.dmg, { kind: 'dot', noProc: true, color: '#ff6a80' }); if (l.healed < 4 && (l.healed += 0.5) % 1 === 0) healPlayer(1, true); }
      if (l.t <= 0 || e.dead) e.leech = null;
      if (e.dead) continue;
    }
    e.flash -= dt; e.stateT += dt; e.anim += dt * slow;
    // squash-and-stretch: crouch into a wind-up, spring up out of it
    if (!(e.frozen > 0)) {
      if (e.sqState === 'windup' && e.state !== 'windup') kick(e, -6);
      e.sqState = e.state;
      springSq(e, dt, e.state === 'windup' ? 0.16 : 0);
    }
    if (e.wob > 0) e.wob = Math.max(0, e.wob - dt * 2.2);
    // knockback
    if (e.dummy) e.kx = e.ky = 0;
    if (e.kx || e.ky) {
      const sp = Math.hypot(e.kx, e.ky), ox = e.x, oy = e.y;
      const blocked = moveEntity(room, e, e.kx * dt, e.ky * dt);
      if (sp > 240 && !e.boss && !(e.slamT > G.time)) {
        if (blocked && dist(ox, oy, e.x, e.y) < sp * dt * 0.6) {
          // thrown into a wall: it splats, and is dazed for a moment
          e.slamT = G.time + 0.7;
          const d = slam(e, sp), a = Math.atan2(e.ky, e.kx);
          goreHit(e, d, { angle: a + Math.PI, heavy: true });
          e.kx *= -0.25; e.ky *= -0.25; kick(e, 9); shake(4); hitstop(0.035);
          damageEnemy(e, d, { kind: 'aoe', noProc: true, color: '#ffe9b0', angle: a });
          stun(e, 0.45);
        } else for (let j = 0; j < list.length; j++) {
          // thrown into another foe: both take the knock, and the second one goes flying in turn
          const o = list[j];
          if (o === e || o.dead || o.boss || o.dummy || o.spawnT > 0 || o.untargetable || o.slamT > G.time || dist(e.x, e.y, o.x, o.y) > e.r + o.r + 3) continue;
          e.slamT = G.time + 0.5; o.slamT = G.time + 0.12;
          const d = slam(e, sp, o), a = Math.atan2(o.y - e.y, o.x - e.x), k = 0.75 / Math.max(0.8, o.mass);
          if (!(o.armor > 0)) { o.kx += Math.cos(a) * sp * k; o.ky += Math.sin(a) * sp * k; }
          e.kx *= 0.3; e.ky *= 0.3; kick(e, 5); kick(o, 6); hitstop(0.03);
          damageEnemy(o, d, { kind: 'aoe', noProc: true, color: '#ffe9b0', angle: a });
          if (!e.dead) damageEnemy(e, d, { kind: 'aoe', noProc: true, color: '#ffe9b0', angle: a });
          break;
        }
        if (e.dead) continue;
      }
      const k = Math.max(0, 1 - 7 * dt); e.kx *= k; e.ky *= k;
      if (Math.abs(e.kx) + Math.abs(e.ky) < 4) { e.kx = 0; e.ky = 0; }
    }
    if (e.frozen > 0 || e.stun > 0) { e.interrupted = true; e.moving = false; continue; }
    if (e.interrupted) {
      e.interrupted = false;
      if (!e.boss) {
        for (const t of G.telegraphs) if (t.src === e) t.dead = true;
        e.shieldDown = false;
        if (e.type === 'lurker' || e.type === 'scarab' || e.type === 'shade') e.untargetable = false;
        if (!e.fused) { e.brain = e.def.brain(e); e.brain.next(); setState(e, 'idle'); }
      }
    }
    e.moving = false;
    const comfort = e.chill > 0 && has('i_comfort') ? 0.8 : 1;
    if (e.affix) tickAffix(e, dt);
    const r = e.brain.next(dt * slow * comfort * (e.haste || 1));
    if (r.done && !e.dead) { e.brain = e.def.brain(e); e.brain.next(); }
    if (e.dead) continue;
    if (!e.moving) { e.vx *= 0.8; e.vy *= 0.8; }
    // hazards hurt grounded enemies too
    if (!e.flying && !e.boss && !e.untargetable && inHazard(room, e.x, e.y)) {
      e.hazT -= dt;
      if (e.hazT <= 0) { e.hazT = 0.5; damageEnemy(e, 9 * (G.run ? G.run.hpScale : 1), { kind: 'dot', noProc: true, color: room.biome.hazardHot }); embers(e.x, e.y, 4, room.biome.hazardHot, { up: 70 }); }
    }
  }
  // separation
  for (let i = 0; i < list.length; i++) {
    const a = list[i];
    if (a.dead || a.spawnT > 0 || a.def.speed === 0) continue;
    for (let j = i + 1; j < list.length; j++) {
      const b = list[j];
      if (b.dead || b.spawnT > 0) continue;
      const dx = b.x - a.x, dy = b.y - a.y, rr = a.r + b.r;
      const d2 = dx * dx + dy * dy;
      if (d2 >= rr * rr || d2 < 0.001) continue;
      const d = Math.sqrt(d2), push = (rr - d) * 0.5;
      const ma = b.mass / (a.mass + b.mass), mb = a.mass / (a.mass + b.mass);
      a.x -= (dx / d) * push * ma; a.y -= (dy / d) * push * ma;
      if (b.def.speed !== 0) { b.x += (dx / d) * push * mb; b.y += (dy / d) * push * mb; }
    }
    if (p && !p.dead && !a.boss && !a.untargetable && a.state !== 'attack') {
      const dx = a.x - p.x, dy = a.y - p.y, rr = a.r + p.r - 3;
      const d2 = dx * dx + dy * dy;
      if (d2 < rr * rr && d2 > 0.001) { const d = Math.sqrt(d2); a.x = p.x + (dx / d) * rr; a.y = p.y + (dy / d) * rr; }
    }
    resolveCircle(room, a);
  }
  compact(G.enemies);
}

// ---------------------------------------------------------------------------------------------
// Drawing
// ---------------------------------------------------------------------------------------------
function eyes(c, x, y, gap, r, col, alpha = 1) {
  c.fillStyle = col;
  c.beginPath(); c.arc(x - gap, y, r, 0, TAU); c.arc(x + gap, y, r, 0, TAU); c.fill();
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, x, y, r * 5 + gap, col, 0.5 * alpha);
  c.globalCompositeOperation = 'source-over';
}

export function drawEnemy(c, e) {
  const t = G.time;
  if (e.spawnT > 0) {
    const k = 1 - e.spawnT / e.spawnDur;
    c.save(); c.translate(e.x, e.y); c.scale(1, 0.6);
    c.fillStyle = '#05020a'; c.globalAlpha = 0.75 * k; c.beginPath(); c.arc(0, 0, e.r * 1.7 * k, 0, TAU); c.fill();
    c.globalAlpha = 1; c.strokeStyle = e.color; c.lineWidth = 2.5; c.setLineDash([8, 6]); c.lineDashOffset = t * 60;
    c.beginPath(); c.arc(0, 0, e.r * 1.9 * (0.4 + k * 0.6), 0, TAU); c.stroke(); c.setLineDash([]);
    c.restore();
    c.globalCompositeOperation = 'lighter';
    drawGlow(c, e.x, e.y - e.r * k, e.r * 2.4 * k, e.color, 0.5 * k);
    c.globalCompositeOperation = 'source-over';
    return;
  }
  const frozen = e.frozen > 0;
  const flash = e.flash > 0;
  const C = flash ? () => '#ffffff' : frozen ? (col) => mix(col, '#bfeeff', 0.62) : e.chill > 2 ? (col) => mix(col, '#8fd8ff', 0.25) : (col) => col;
  if (!e.untargetable) shadow(c, e.x, e.y + 1, e.r * (e.flying ? 0.75 : 1.05), e.r * 0.4, e.flying ? 0.25 : 0.4);
  if (e.elite) { c.globalCompositeOperation = 'lighter'; const ac = e.affix ? AFFIXES[e.affix].color : '#ffd54a'; drawGlow(c, e.x, e.y - e.r, e.r * 3.2, ac, 0.3 + 0.1 * Math.sin(t * 6)); c.strokeStyle = ac; c.lineWidth = 2; c.globalAlpha = 0.75; c.setLineDash([9, 6]); c.lineDashOffset = -t * 22; c.beginPath(); c.ellipse(e.x, e.y + 1, e.r * 1.5, e.r * 0.78, 0, 0, TAU); c.stroke(); c.setLineDash([]); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; }
  if (e.state === 'windup' && !frozen) {
    c.globalCompositeOperation = 'lighter';
    drawGlow(c, e.x, e.y - e.r, e.r * 2.8, '#ff3a2a', 0.3 + 0.3 * Math.abs(Math.sin(e.stateT * 16)));
    c.globalCompositeOperation = 'source-over';
  }
  const sc = e.scale || 1;
  c.save();
  c.translate(e.x, e.y);
  const sq = e.sq || 0, br = frozen ? 0 : Math.sin(e.anim * 3.1 + e.r) * 0.022;
  c.scale(sc * sqX(sq) * (1 - br * 0.5), sc * sqY(sq) * (1 + br));
  if (!drawEnemySprite(c, e, flash, frozen, t)) e.def.draw(c, e, C, t);
  c.restore();
  // ---- status overlays ----
  const top = e.y - e.r * 2.2 - (e.flying ? 16 : 6);
  if (frozen) {
    c.globalAlpha = 0.5; c.fillStyle = '#dff6ff';
    c.beginPath();
    const R = e.r * 1.25;
    for (let i = 0; i < 6; i++) { const a = (i / 6) * TAU + 0.3; c.lineTo(e.x + Math.cos(a) * R, e.y - e.r + Math.sin(a) * R * 1.15); }
    c.closePath(); c.fill(); c.globalAlpha = 1;
    c.strokeStyle = '#ffffff'; c.lineWidth = 1.5; c.stroke();
  }
  if (e.burn > 0 && !frozen) {
    for (let i = 0; i < Math.min(3, e.burn); i++) drawFlame(c, e.x + (i - 1) * e.r * 0.6, e.y - e.r * (1.2 + (i % 2) * 0.5), 6, 11, t, undefined, i * 2.1 + e.anim);
  }
  if (e.doomT > 0) {
    const k = 1 - e.doomT / 1.1;
    c.globalCompositeOperation = 'lighter';
    drawGlow(c, e.x, top - 4, 9 + k * 6, '#b06bff', 0.9);
    c.globalCompositeOperation = 'source-over';
    c.strokeStyle = '#e8ccff'; c.lineWidth = 2;
    c.beginPath(); c.arc(e.x, top - 4, 6, -Math.PI / 2, -Math.PI / 2 + TAU * k); c.stroke();
  }
  if (e.rend > 0) {
    c.strokeStyle = '#ff3355'; c.lineWidth = 1.6;
    for (let i = -1; i <= 1; i++) { c.beginPath(); c.moveTo(e.x + i * 4 - 3, e.y - e.r * 1.5); c.lineTo(e.x + i * 4 + 2, e.y - e.r * 0.7); c.stroke(); }
  }
  if (e.leech) { c.globalCompositeOperation = 'lighter'; drawGlow(c, e.x, e.y - e.r, 10 + 3 * Math.sin(t * 10), '#ff3355', 0.8); c.globalCompositeOperation = 'source-over'; }
  if (e.stun > 0 && !frozen) {
    // cartoon stars circling the head
    c.fillStyle = '#ffe14a'; c.strokeStyle = '#2a1408'; c.lineWidth = 1; c.lineJoin = 'round';
    for (let i = 0; i < 3; i++) {
      const a = t * 6 + (i / 3) * TAU, sx = e.x + Math.cos(a) * 12, sy = top + Math.sin(a) * 4, r = 3.6 + Math.sin(a) * 0.8, rot = t * 5 + i;
      c.beginPath();
      for (let k = 0; k < 10; k++) { const rr = k % 2 ? r * 0.45 : r, q = rot + (k / 10) * TAU; c.lineTo(sx + Math.cos(q) * rr, sy + Math.sin(q) * rr); }
      c.closePath(); c.fill(); c.stroke();
    }
  }
}

// Per-type presentation of the rendered sprites: walk-cycle rate (cycles per second of e.anim), hover bob, and
// hooks for the effects that stay live on top of the sprite. Bosses register theirs from bosses.js.
export const SPR = {
  imp: { rate: 1.75 },
  dummy: {
    dir: (e) => (e.sprDir = dirIndex(Math.PI * 0.75, e.sprDir)),
    frame: (e) => { const k = G.time - (e.lastHit || -9); return k < 0.1 ? 'hit' : k < 0.22 ? 'hit2' : 'idle'; },
    pre(c, e) { if (e.wob > 0) c.rotate(Math.sin(e.wob * 22) * e.wob * 0.16); },
  },
  wisp: {
    bob: 3, bobRate: 3,
    pre(c, e, fr, dir, t, o, y) {     // the fire that wreathes the skull stays live, behind the sprite
      const a = spriteAnchor('wisp', 'flame', fr, dir, SPR_AN), ax = a[0], ay = a[1] + y;
      const charge = e.state === 'windup' ? Math.min(1, e.stateT / 0.55) : 0;
      addGlow(c, ax, ay - 2, 24 + charge * 12, e.color, 0.4 + charge * 0.4);
      drawFlame(c, ax, ay + 9, 24, 37 + Math.sin(t * 9 + e.anim) * 3, t, FIRE, e.anim);
    },
  },
  bloat: {
    rate: 2.5,
    frame: (e) => (e.state === 'windup' ? (e.stateT > 0.5 ? 'attack' : 'windup') : G.time - (e.lastHit || -9) < 0.22 && hasFrame('bloat', 'hit') ? 'hit' : entityFrame('bloat', e, 2.5)),
    pre(c, e, fr, dir, t, o) {
      const fuse = e.state === 'windup';
      o.sx = o.sy = fuse ? 1 + 0.12 * Math.abs(Math.sin(e.stateT * 22)) + e.stateT * 0.22 : 1 + 0.04 * Math.sin(e.anim * 6);
      if (fuse && !o.tint && Math.sin(e.stateT * 40) > 0) { o.tint = '#ffffff'; o.tintA = 0.55; }
      addGlow(c, 0, -13, 24 * o.sx, e.color, fuse ? 0.7 : 0.22);
    },
  },
  seer: {
    bob: 4, bobRate: 2,
    post(c, e, fr, dir, t, y) {
      if (e.state !== 'windup') return;
      const a = spriteAnchor('seer', 'eye', fr, dir, SPR_AN), k = Math.min(1, e.stateT / 0.7);
      addGlow(c, a[0], a[1] + y, 12 + k * 26, e.color, 0.25 + k * 0.55);
    },
  },
  hound: {
    rate: 2.4,
    pre(c, e, fr, dir, t) { if (e.state === 'dazed') c.rotate(Math.sin(t * 14) * 0.07); },
  },
  knight: {
    rate: 1.43,
    post(c, e, fr, dir) {
      if (e.shieldDown) return;
      const a = spriteAnchor('knight', 'shield', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1], 15, e.color, 0.3);
    },
  },
  priest: {
    rate: 1.25,
    post(c, e, fr, dir) {
      const a = spriteAnchor('priest', 'staff', fr, dir, SPR_AN), cast = e.state === 'windup' || e.state === 'attack' ? 1 : 0;
      if (a) addGlow(c, a[0], a[1], 13 + cast * 13, e.color, 0.3 + cast * 0.5);
    },
  },
  brute: {
    rate: 0.95,
    post(c, e, fr, dir, t) {
      const a = spriteAnchor('brute', 'core', fr, dir, SPR_AN);
      if (a && dir !== 5 && dir !== 6 && dir !== 7) addGlow(c, a[0], a[1], 15, '#ff7a2a', 0.22 + 0.14 * Math.sin(t * 5));
    },
  },
  exec: { rate: 2.5 },
  cantor: {
    bob: 3, bobRate: 2.4,
    pre(c, e, fr, dir, t, o, y) {
      const cast = e.state === 'windup' ? Math.min(1, e.stateT / 0.4) : e.state === 'attack' ? 1 : 0;
      addGlow(c, 0, -34 + y, 28 + cast * 14, e.color, 0.14 + cast * 0.4);
    },
    post(c, e, fr, dir, t, y) {
      if (e.state !== 'windup' && e.state !== 'attack') return;
      for (const h of ['handL', 'handR']) { const a = spriteAnchor('cantor', h, fr, dir, SPR_AN); if (a) addGlow(c, a[0], a[1] + y, 9, e.color, 0.7); }
    },
  },
  lurker: {
    // burrowed: the old ripples are still drawn by drawLurker
    skip: (e) => e.state === 'burrow' || (e.state === 'windup' && e.untargetable),
    frame(e) {
      const T = e.stateT;
      if (e.state === 'attack') {
        if (T < 0.15) return 'emerge';
        const tv = T % 0.65;
        if (T >= 0.65 && tv < 0.14) return 'attack';
        if (tv > 0.4) return 'windup';
        return LURK_SWAY[Math.floor(e.anim * 3) & 3];
      }
      if (e.state === 'recover') return T < 0.14 ? 'attack' : T < 0.55 ? 'idle' : 'sink';
      return 'idle';
    },
  },
};
Object.assign(SPR, {
  snuffer: {
    rate: 2,
    post(c, e, fr, dir, t, y) { const a = spriteAnchor('snuffer', 'eye', fr, dir, SPR_AN); if (a && dir < 5) addGlow(c, a[0], a[1] + y, 9, e.color, 0.5); },
  },
  puffcap: {
    rate: 1.6,
    pre(c, e, fr, dir, t, o) { if (e.state === 'windup') o.sx = o.sy = 1 + Math.min(1, e.stateT / 0.6) * 0.14; },
    post(c, e, fr, dir, t, y) { const a = spriteAnchor('puffcap', 'cap', fr, dir, SPR_AN); if (a) addGlow(c, a[0], a[1] + y, 16 + (e.state === 'windup' ? 10 : 0), e.color, 0.3 + 0.1 * Math.sin(t * 4 + e.anim)); },
  },
  gearling: {
    rate: 2.2,
    pre(c, e, fr, dir, t) { if (e.state === 'dazed') c.rotate(Math.sin(t * 16) * 0.08); },
    post(c, e, fr, dir, t, y) { const a = spriteAnchor('gearling', 'eye', fr, dir, SPR_AN); if (a && dir < 5 && e.state !== 'dazed') addGlow(c, a[0], a[1] + y, 8, e.color, 0.6); },
  },
  scarab: {
    rate: 2.6,
    frame: (e) => (e.state === 'burrow' ? 'burrow' : G.time - (e.lastHit || -9) < 0.22 && e.state === 'idle' && hasFrame('scarab', 'hit') ? 'hit' : entityFrame('scarab', e, 2.6)),
  },
  gnasher: { rate: 2.4 },
  shade: {
    bob: 3, bobRate: 2.6,
    skip: (e) => e.state === 'blink',
    post(c, e, fr, dir, t, y) {
      let a = spriteAnchor('shade', 'flame', fr, dir, SPR_AN);
      if (a) drawFlame(c, a[0], a[1] + y + 4, 7, 12 + Math.sin(t * 9 + e.anim) * 2, t, ['#8a8aff', '#e8e8ff', '#ffffff'], e.anim);
      a = dir < 5 && spriteAnchor('shade', 'eyes', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 8, '#ffffff', 0.7);
    },
  },
});
const LURK_SWAY = ['idle', 'swayL', 'idle', 'swayR'];
const FIRE = ['#ff5a1a', '#ffb347', '#fff3c4'];
export function addGlow(c, x, y, r, col, a) {
  c.globalCompositeOperation = 'lighter'; drawGlow(c, x, y, r, col, a); c.globalCompositeOperation = 'source-over';
}
const SPR_O = { sx: 1, sy: 1, tint: null, tintA: 0 };
export const SPR_AN = [0, 0];

function drawEnemySprite(c, e, flash, frozen, t) {
  const id = e.type;
  if (!spriteReady(id)) return false;
  const cfg = SPR[id] || SPR.imp;
  if (cfg.skip && cfg.skip(e)) return false;
  const dir = cfg.dir ? cfg.dir(e, t) : (e.sprDir = dirIndex(e.facing, e.sprDir));
  // a flinch face for a moment after each hit, unless it is winding up or striking (those poses are the tells)
  const flinch = !cfg.frame && !frozen && G.time - (e.lastHit || -9) < 0.22 && e.state !== 'windup' && e.state !== 'attack' && hasFrame(id, 'hit');
  const fr = flinch ? 'hit' : cfg.frame ? cfg.frame(e, t) : entityFrame(id, e, cfg.rate);
  const o = SPR_O;
  o.sx = o.sy = 1;
  o.tint = flash ? '#ffffff' : frozen ? '#bfeeff' : e.chill > 2 ? '#8fd8ff' : null;
  o.tintA = flash ? 1 : frozen ? 0.62 : 0.25;
  const y = (cfg.bob && !frozen ? Math.sin(e.anim * cfg.bobRate) * cfg.bob : 0) - (cfg.lift ? cfg.lift(e) : 0);
  if (cfg.pre) cfg.pre(c, e, fr, dir, t, o, y);
  drawSprite(c, id, fr, dir, 0, y, o);
  if (cfg.post) cfg.post(c, e, fr, dir, t, y);
  return true;
}

/** Health / armour pips above damaged enemies. Drawn in a separate pass so they are never occluded. */
export function drawEnemyBar(c, e) {
  if (e.spawnT > 0 || e.boss || e.untargetable) return;
  if (e.hp >= e.maxHp && !(e.maxArmor > 0)) return;
  const w = clamp(e.r * 2.2, 26, 54), x = e.x - w / 2, y = e.y - e.r * 2.2 * (e.elite ? 1.22 : 1) - (e.flying ? 26 : 14);
  c.fillStyle = 'rgba(8,4,10,0.85)'; c.fillRect(x - 1, y - 1, w + 2, 6);
  c.fillStyle = '#ff3a4a'; c.fillRect(x, y, w * clamp(e.hp / e.maxHp, 0, 1), 4);
  if (e.maxArmor > 0 && e.armor > 0) { c.fillStyle = '#ffd54a'; c.fillRect(x, y - 4, w * clamp(e.armor / e.maxArmor, 0, 1), 3); }
  if (e.affix) {
    const A = AFFIXES[e.affix];
    c.font = '700 9px Cinzel, serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    c.lineWidth = 3; c.strokeStyle = 'rgba(8,4,10,0.9)'; c.strokeText(A.name.toUpperCase(), e.x, y - 11);
    c.fillStyle = A.color; c.fillText(A.name.toUpperCase(), e.x, y - 11);
  }
}

// Each draw function works in local space: origin at the feet, +y down.
/** Until a foe's sprite sheet loads: a squat body in its colours, with glowing eyes. */
function drawFoe(c, e, C, t) {
  if (e.untargetable && (e.state === 'burrow' || e.state === 'blink' || e.state === 'windup')) {
    c.strokeStyle = C(e.color); c.globalAlpha = 0.5; c.lineWidth = 2;
    c.beginPath(); c.ellipse(0, 0, e.r * (1 + 0.2 * Math.sin(t * 8)), e.r * 0.45, 0, 0, TAU); c.stroke(); c.globalAlpha = 1;
    return;
  }
  const hop = e.moving ? Math.abs(Math.sin(e.anim * 8)) * 3 : 0, h = e.r * 2.1;
  c.fillStyle = C(e.bodyColor); c.strokeStyle = '#120812'; c.lineWidth = 2;
  c.beginPath(); c.ellipse(0, -h * 0.5 - hop, e.r * 1.05, h * 0.55, 0, 0, TAU); c.fill(); c.stroke();
  c.fillStyle = C(e.color); c.globalAlpha = 0.85;
  c.beginPath(); c.ellipse(0, -h * 0.78 - hop, e.r * 0.8, h * 0.22, 0, 0, TAU); c.fill(); c.globalAlpha = 1;
  eyes(c, Math.cos(e.facing) * 3, -h * 0.52 - hop, 3.4, 1.8, C(e.color));
}

function drawDummy(c, e, C, t) {
  if (e.wob > 0) c.rotate(Math.sin(e.wob * 22) * e.wob * 0.16);
  c.fillStyle = C('#4a3020'); c.fillRect(-2.5, -18, 5, 20);
  c.fillStyle = C('#c8a060'); c.beginPath(); c.ellipse(0, -28, 11, 13, 0, 0, TAU); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.4; c.stroke();
  c.strokeStyle = C('#8a6a3a'); c.lineWidth = 1; for (let k = -1; k <= 1; k++) { c.beginPath(); c.moveTo(-10, -28 + k * 6); c.lineTo(10, -28 + k * 6); c.stroke(); }
  c.fillStyle = C('#6a6a76'); c.fillRect(-13, -34, 26, 4);
  c.fillStyle = C('#c8a060'); c.beginPath(); c.arc(0, -46, 7, 0, TAU); c.fill(); c.stroke();
  c.strokeStyle = C('#ff4d5e'); c.lineWidth = 1.5; c.beginPath(); c.arc(0, -28, 4, 0, TAU); c.stroke(); c.beginPath(); c.arc(0, -28, 8, 0, TAU); c.stroke();
}

function drawImp(c, e, C, t) {
  const fl = Math.cos(e.facing) >= 0 ? 1 : -1;
  const hop = e.moving ? Math.abs(Math.sin(e.anim * 11)) * 5 : 0;
  const crouch = e.state === 'windup' ? 3 : 0;
  const lunge = e.state === 'attack' ? 1 : 0;
  c.translate(0, -hop + crouch);
  c.scale(fl, 1);
  if (lunge) c.rotate(0.5);
  // tail
  c.strokeStyle = C('#2c1210'); c.lineWidth = 2.5; c.lineCap = 'round';
  c.beginPath(); c.moveTo(-6, -6); c.quadraticCurveTo(-15, -6 + Math.sin(t * 8 + e.anim) * 3, -15, -15); c.stroke();
  // body
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.ellipse(0, -9, 8.5, 8 - crouch * 0.5, 0, 0, TAU); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.4; c.stroke();
  // belly glow
  c.fillStyle = C('#a8401c'); c.beginPath(); c.ellipse(1.5, -7, 4.5, 4, 0, 0, TAU); c.fill();
  // head
  c.fillStyle = C(mix(e.bodyColor, '#000000', 0.1));
  c.beginPath(); c.ellipse(3, -20, 8.5, 7.5, 0, 0, TAU); c.fill(); c.stroke();
  // horns
  c.fillStyle = C('#e8dcc8');
  c.beginPath(); c.moveTo(-3, -25); c.lineTo(-7, -34); c.lineTo(0, -27); c.closePath(); c.fill();
  c.beginPath(); c.moveTo(6, -26); c.lineTo(11, -34); c.lineTo(9, -25); c.closePath(); c.fill();
  // claws
  c.strokeStyle = C('#2c1210'); c.lineWidth = 3;
  const reach = lunge ? 9 : e.state === 'windup' ? -3 : 2;
  c.beginPath(); c.moveTo(4, -11); c.lineTo(10 + reach, -11 + Math.sin(e.anim * 11) * 2); c.stroke();
  eyes(c, 5, -20.5, 3, 1.9, C(e.color));
  // mouth
  c.fillStyle = C('#ffd9a0'); c.beginPath(); c.moveTo(2, -16); c.lineTo(9, -16); c.lineTo(5.5, -14); c.closePath(); c.fill();
}

function drawWisp(c, e, C, t) {
  const bob = Math.sin(e.anim * 3) * 3;
  c.translate(0, -22 + bob);
  const charge = e.state === 'windup' ? e.stateT / 0.55 : 0;
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, 0, -2, 24 + charge * 12, e.color, 0.45 + charge * 0.4);
  c.globalCompositeOperation = 'source-over';
  drawFlame(c, 0, 6, 22, 34 + Math.sin(t * 9 + e.anim) * 3, t, [C('#ff5a1a'), C('#ffb347'), C('#fff3c4')], e.anim);
  const lx = Math.cos(e.facing) * 2.4, ly = Math.sin(e.facing) * 1.4;
  // skull
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.arc(lx * 0.4, -2, 9.5, Math.PI * 0.95, Math.PI * 2.05); c.lineTo(6, 6); c.lineTo(3, 9.5); c.lineTo(-3, 9.5); c.lineTo(-6, 6); c.closePath(); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.4; c.stroke();
  c.fillStyle = C('#1a0a08');
  c.beginPath(); c.ellipse(-3.6 + lx, -1.5 + ly, 2.8, 3.3, 0, 0, TAU); c.ellipse(3.6 + lx, -1.5 + ly, 2.8, 3.3, 0, 0, TAU); c.fill();
  c.beginPath(); c.moveTo(lx, 2.5); c.lineTo(lx - 1.5, 5); c.lineTo(lx + 1.5, 5); c.closePath(); c.fill();
  c.strokeStyle = C('#1a0a08'); c.lineWidth = 1; c.beginPath(); c.moveTo(-2.5, 7); c.lineTo(-2.5, 9.5); c.moveTo(0, 7); c.lineTo(0, 9.5); c.moveTo(2.5, 7); c.lineTo(2.5, 9.5); c.stroke();
  eyes(c, lx, -1.5 + ly, 3.6, 1.4 + charge, C('#ffe9a0'));
}

function drawHound(c, e, C, t) {
  const fl = Math.cos(e.facing) >= 0 ? 1 : -1;
  const runp = e.state === 'attack' ? t * 34 : e.anim * 12;
  const mv = e.moving || e.state === 'attack' ? 1 : 0;
  const crouch = e.state === 'windup' ? 3 : 0;
  c.scale(fl, 1);
  if (e.state === 'dazed') c.rotate(Math.sin(t * 14) * 0.08);
  // legs
  c.strokeStyle = C('#1a1418'); c.lineWidth = 4.5; c.lineCap = 'round';
  for (const [lx, ph] of [[-9, 0], [-5, 1.6], [7, 3.1], [11, 4.6]]) {
    const s = Math.sin(runp + ph) * 5 * mv;
    c.beginPath(); c.moveTo(lx, -9 + crouch); c.lineTo(lx + s, -0.5); c.stroke();
  }
  // body
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.ellipse(0, -13 + crouch, 15, 8, -0.08, 0, TAU); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.4; c.stroke();
  // molten cracks
  c.strokeStyle = C(e.color); c.lineWidth = 1.6;
  c.beginPath(); c.moveTo(-9, -15 + crouch); c.lineTo(-4, -11 + crouch); c.lineTo(0, -15 + crouch); c.lineTo(5, -10 + crouch); c.stroke();
  // spikes
  c.fillStyle = C('#1a1418');
  for (let i = -2; i <= 1; i++) { c.beginPath(); c.moveTo(i * 5.5 - 2, -20 + crouch); c.lineTo(i * 5.5, -27 + crouch); c.lineTo(i * 5.5 + 3, -20 + crouch); c.closePath(); c.fill(); }
  // head
  c.fillStyle = C(mix(e.bodyColor, '#000000', 0.15));
  c.beginPath(); c.moveTo(9, -22 + crouch); c.lineTo(24, -16 + crouch); c.lineTo(23, -11 + crouch); c.lineTo(11, -8 + crouch); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.4; c.stroke();
  c.fillStyle = C('#e8dcc8');
  c.beginPath(); c.moveTo(17, -11.5 + crouch); c.lineTo(19, -8 + crouch); c.lineTo(21, -11.8 + crouch); c.closePath(); c.fill();
  // ear
  c.fillStyle = C('#1a1418'); c.beginPath(); c.moveTo(10, -21 + crouch); c.lineTo(8, -29 + crouch); c.lineTo(14, -21 + crouch); c.closePath(); c.fill();
  c.fillStyle = C(e.color); c.beginPath(); c.arc(16, -17 + crouch, 2, 0, TAU); c.fill();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 16, -17 + crouch, 9, e.color, 0.7); c.globalCompositeOperation = 'source-over';
}

function drawBrute(c, e, C, t) {
  const fl = Math.cos(e.facing) >= 0 ? 1 : -1;
  const walk = e.moving ? Math.sin(e.anim * 6) : 0;
  const raise = e.state === 'windup' ? Math.min(1, e.stateT / 0.5) : e.state === 'attack' ? -0.4 : 0;
  c.scale(fl, 1);
  c.translate(0, Math.abs(walk) * -2);
  // legs
  c.fillStyle = C('#241820');
  c.beginPath(); c.ellipse(-9 + walk * 3, -4, 7, 6, 0, 0, TAU); c.ellipse(9 - walk * 3, -4, 7, 6, 0, 0, TAU); c.fill();
  // back arm
  const arm = (ax, ay, side) => {
    const sy = ay - raise * 26, sx = ax + side * raise * 4;
    c.strokeStyle = C(mix(e.bodyColor, '#000000', 0.2)); c.lineWidth = 11; c.lineCap = 'round';
    c.beginPath(); c.moveTo(ax * 0.75, -32); c.lineTo(sx, sy); c.stroke();
    c.fillStyle = C('#6a5058'); c.beginPath(); c.arc(sx, sy, 8.5, 0, TAU); c.fill();
    c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  };
  arm(-21, -14, -1);
  // torso
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-14, -6); c.quadraticCurveTo(-25, -24, -18, -40); c.quadraticCurveTo(0, -50, 18, -40); c.quadraticCurveTo(25, -24, 14, -6); c.quadraticCurveTo(0, -1, -14, -6); c.closePath(); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.8; c.stroke();
  // iron bands + molten core
  c.strokeStyle = C('#8a7a80'); c.lineWidth = 3;
  c.beginPath(); c.moveTo(-19, -22); c.quadraticCurveTo(0, -16, 19, -22); c.stroke();
  c.fillStyle = C('#ff7a2a'); c.beginPath(); c.arc(0, -30, 4.5, 0, TAU); c.fill();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, -30, 16, '#ff7a2a', 0.5 + 0.2 * Math.sin(t * 5)); c.globalCompositeOperation = 'source-over';
  // head sunk between shoulders
  c.fillStyle = C(mix(e.bodyColor, '#000000', 0.25));
  c.beginPath(); c.ellipse(3, -44, 8.5, 7, 0, 0, TAU); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  c.fillStyle = C('#e8dcc8'); c.beginPath(); c.moveTo(-3, -48); c.lineTo(-8, -55); c.lineTo(-1, -50); c.closePath(); c.fill(); c.beginPath(); c.moveTo(8, -49); c.lineTo(14, -55); c.lineTo(10, -47); c.closePath(); c.fill();
  eyes(c, 5, -44.5, 3.2, 1.8, C(e.color));
  arm(21, -14, 1);
}

function drawBloat(c, e, C, t) {
  const fuse = e.state === 'windup';
  const pulse = fuse ? 1 + 0.16 * Math.abs(Math.sin(e.stateT * 22)) + e.stateT * 0.3 : 1 + 0.05 * Math.sin(e.anim * 6);
  const walk = e.moving ? Math.sin(e.anim * 16) : 0;
  c.fillStyle = C('#1e2a12');
  c.beginPath(); c.ellipse(-5 + walk * 3, -2, 4, 3.5, 0, 0, TAU); c.ellipse(5 - walk * 3, -2, 4, 3.5, 0, 0, TAU); c.fill();
  c.translate(0, -14); c.scale(pulse, pulse);
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, 0, 24, e.color, fuse ? 0.8 : 0.3); c.globalCompositeOperation = 'source-over';
  c.fillStyle = fuse && Math.sin(e.stateT * 40) > 0 ? '#ffffff' : C(e.bodyColor);
  c.beginPath(); c.arc(0, 0, 12.5, 0, TAU); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  // pustules
  c.fillStyle = C(e.color);
  for (const [px, py, pr] of [[-6, -4, 3.2], [5, -6, 2.6], [6, 4, 3.4], [-4, 6, 2.4], [0, -1, 2]]) { c.beginPath(); c.arc(px, py, pr, 0, TAU); c.fill(); }
  c.fillStyle = C('#f4ffd0');
  for (const [px, py] of [[-6.8, -4.8], [4.3, -6.6], [5.2, 3.2]]) { c.beginPath(); c.arc(px, py, 1, 0, TAU); c.fill(); }
  // tiny angry eyes
  c.fillStyle = C('#0b0710'); c.fillRect(-5, -10.5, 3.5, 2); c.fillRect(2, -10.5, 3.5, 2);
}

function drawKnight(c, e, C, t) {
  const ca = Math.cos(e.facing), sa = Math.sin(e.facing);
  const fl = ca >= 0 ? 1 : -1;
  const walk = e.moving ? Math.sin(e.anim * 9) : 0;
  const shieldBehind = sa < -0.3;
  const drawShield = () => {
    const off = e.shieldDown ? 1.3 : 0;
    const sx = Math.cos(e.facing + off) * 13, sy = -17 + Math.sin(e.facing + off) * 7;
    const w = 6 + Math.abs(sa) * 9;
    c.fillStyle = C('#1c2c30'); c.beginPath(); c.moveTo(sx - w, sy - 14); c.lineTo(sx + w, sy - 14); c.lineTo(sx + w, sy + 6); c.lineTo(sx, sy + 15); c.lineTo(sx - w, sy + 6); c.closePath(); c.fill();
    c.strokeStyle = C(e.color); c.lineWidth = 2; c.stroke();
    c.fillStyle = C(e.color); c.beginPath(); c.arc(sx, sy - 2, 2.6, 0, TAU); c.fill();
    if (!e.shieldDown) { c.globalCompositeOperation = 'lighter'; drawGlow(c, sx, sy - 2, 14, e.color, 0.35); c.globalCompositeOperation = 'source-over'; }
  };
  if (shieldBehind) drawShield();
  c.fillStyle = C('#1c2c30');
  c.beginPath(); c.ellipse(-5 + walk * 3, -3, 4.5, 4.5, 0, 0, TAU); c.ellipse(5 - walk * 3, -3, 4.5, 4.5, 0, 0, TAU); c.fill();
  // tabard / body
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-10, -5); c.lineTo(-11, -27); c.quadraticCurveTo(0, -32, 11, -27); c.lineTo(10, -5); c.closePath(); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  c.fillStyle = C('#1a3a5a'); c.fillRect(-4, -26, 8, 21);
  // pauldrons
  c.fillStyle = C('#7a949a'); c.beginPath(); c.arc(-11, -26, 5, 0, TAU); c.arc(11, -26, 5, 0, TAU); c.fill();
  // helm
  c.fillStyle = C('#6a848a');
  c.beginPath(); c.moveTo(-8, -29); c.quadraticCurveTo(-9, -44, 0, -45); c.quadraticCurveTo(9, -44, 8, -29); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.stroke();
  c.fillStyle = C('#9ab4ba'); c.beginPath(); c.moveTo(-1.5, -45); c.lineTo(0, -52); c.lineTo(1.5, -45); c.closePath(); c.fill();
  if (sa > -0.6) {
    c.fillStyle = C('#05080a'); c.fillRect(-5.5 + ca * 2, -38, 11, 3.2);
    c.fillStyle = C(e.color); c.fillRect(-4 + ca * 3, -37.4, 8, 1.8);
    c.globalCompositeOperation = 'lighter'; drawGlow(c, ca * 3, -36.5, 10, e.color, 0.6); c.globalCompositeOperation = 'source-over';
  }
  // sword
  const swing = e.state === 'windup' ? -2.2 : e.state === 'attack' ? 1.0 : -0.9;
  c.save(); c.translate(-fl * 11, -19); c.rotate(e.facing + swing * fl);
  c.fillStyle = C('#c8d8dc'); c.beginPath(); c.moveTo(2, -2); c.lineTo(26, -1.5); c.lineTo(30, 0); c.lineTo(26, 1.5); c.lineTo(2, 2); c.closePath(); c.fill();
  c.fillStyle = C('#3a2a22'); c.fillRect(-4, -1.5, 6, 3); c.fillRect(1, -5, 2.5, 10);
  c.restore();
  if (!shieldBehind) drawShield();
}

function drawCantor(c, e, C, t) {
  const bob = Math.sin(e.anim * 2.4) * 3;
  const cast = e.state === 'windup' ? Math.min(1, e.stateT / 0.4) : e.state === 'attack' ? 1 : 0;
  c.translate(0, -8 + bob);
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, -22, 26 + cast * 12, e.color, 0.2 + cast * 0.45); c.globalCompositeOperation = 'source-over';
  // tattered robe tapering to nothing
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-10, -30);
  c.quadraticCurveTo(-15, -12, -9 + Math.sin(t * 3 + e.anim) * 2, 2); c.lineTo(-4, -4); c.lineTo(0, 6 + Math.sin(t * 4 + e.anim) * 2); c.lineTo(4, -4); c.lineTo(9 + Math.sin(t * 3.4 + e.anim) * 2, 2);
  c.quadraticCurveTo(15, -12, 10, -30); c.closePath(); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  c.strokeStyle = C(e.color); c.lineWidth = 1.5; c.beginPath(); c.moveTo(0, -30); c.lineTo(0, -6); c.stroke();
  // arms raised when casting
  c.strokeStyle = C(e.bodyColor); c.lineWidth = 5; c.lineCap = 'round';
  c.beginPath(); c.moveTo(-9, -27); c.lineTo(-17, -22 - cast * 16); c.moveTo(9, -27); c.lineTo(17, -22 - cast * 16); c.stroke();
  c.fillStyle = C('#cfe8e4'); c.beginPath(); c.arc(-17, -23 - cast * 16, 2.6, 0, TAU); c.arc(17, -23 - cast * 16, 2.6, 0, TAU); c.fill();
  // tall hood
  c.fillStyle = C(mix(e.bodyColor, '#000000', 0.2));
  c.beginPath(); c.moveTo(-8.5, -29); c.quadraticCurveTo(-10, -42, 0, -55); c.quadraticCurveTo(10, -42, 8.5, -29); c.quadraticCurveTo(0, -25, -8.5, -29); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  c.fillStyle = C('#04080a'); c.beginPath(); c.ellipse(Math.cos(e.facing) * 1.5, -35, 5, 5.5, 0, 0, TAU); c.fill();
  eyes(c, Math.cos(e.facing) * 2.5, -35.5, 2.3, 1.3, C(e.color));
  // halo
  c.strokeStyle = C(e.color); c.lineWidth = 1.6; c.globalAlpha = 0.8;
  c.beginPath(); c.ellipse(0, -59, 9, 3, 0, 0, TAU); c.stroke(); c.globalAlpha = 1;
}

function drawLurker(c, e, C, t) {
  if (e.state === 'burrow' || (e.state === 'windup' && e.untargetable)) {
    c.scale(1, 0.6);
    for (let i = 0; i < 3; i++) {
      const k = ((t * 1.6 + i / 3) % 1);
      c.globalAlpha = (1 - k) * 0.7; c.strokeStyle = e.color; c.lineWidth = 2.5;
      c.beginPath(); c.arc(0, 0, 6 + k * 20, 0, TAU); c.stroke();
    }
    c.globalAlpha = 0.6; c.fillStyle = '#04100c'; c.beginPath(); c.arc(0, 0, 12, 0, TAU); c.fill(); c.globalAlpha = 1;
    return;
  }
  const rise = e.state === 'recover' ? Math.max(0.3, 1 - e.stateT) : Math.min(1, 0.3 + e.stateT * 4);
  // hole
  c.fillStyle = '#04100c'; c.beginPath(); c.ellipse(0, 0, 15, 6.5, 0, 0, TAU); c.fill();
  const sway = Math.sin(e.anim * 3) * 4;
  const h = 34 * rise;
  // neck segments
  for (let i = 0; i < 5; i++) {
    const k = i / 4;
    c.fillStyle = C(mix(e.bodyColor, '#000000', 0.25 - k * 0.2));
    c.beginPath(); c.ellipse(sway * k * k, -h * k, 10 - k * 2, 7, 0, 0, TAU); c.fill();
    c.strokeStyle = C('#0b0710'); c.lineWidth = 1.2; c.stroke();
  }
  // head with gaping maw toward the player
  const hx = sway, hy = -h - 5;
  const ca = Math.cos(e.facing), sa = Math.sin(e.facing);
  c.fillStyle = C(e.bodyColor); c.beginPath(); c.arc(hx, hy, 11, 0, TAU); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  c.fillStyle = C('#1a0408'); c.beginPath(); c.ellipse(hx + ca * 4, hy + sa * 2 + 1, 6, 5, 0, 0, TAU); c.fill();
  c.fillStyle = C('#f4ffd0');
  for (let i = 0; i < 5; i++) { const a = (i / 5) * TAU + t; c.beginPath(); c.arc(hx + ca * 4 + Math.cos(a) * 5, hy + sa * 2 + 1 + Math.sin(a) * 4, 1.3, 0, TAU); c.fill(); }
  eyes(c, hx + ca * 2, hy - 6, 4.5, 1.6, C(e.color));
}

function drawSeer(c, e, C, t) {
  const bob = Math.sin(e.anim * 2) * 4;
  const charge = e.state === 'windup' ? Math.min(1, e.stateT / 0.7) : 0;
  c.translate(0, -30 + bob);
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, 0, 34 + charge * 18, e.color, 0.3 + charge * 0.5); c.globalCompositeOperation = 'source-over';
  // tendrils
  c.strokeStyle = C('#2a1838'); c.lineWidth = 3; c.lineCap = 'round';
  for (let i = -2; i <= 2; i++) { c.beginPath(); c.moveTo(i * 5, 12); c.quadraticCurveTo(i * 7 + Math.sin(t * 4 + i) * 4, 22, i * 6 + Math.sin(t * 3 + i * 2) * 5, 30); c.stroke(); }
  // orb
  c.fillStyle = C(e.bodyColor); c.beginPath(); c.arc(0, 0, 17, 0, TAU); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.8; c.stroke();
  // armour plates
  c.fillStyle = C('#5a4668'); c.beginPath(); c.arc(0, 0, 17, Math.PI * 1.12, Math.PI * 1.88); c.lineTo(0, -9); c.closePath(); c.fill();
  c.fillStyle = C('#f0c860'); c.beginPath(); c.moveTo(-3, -17); c.lineTo(0, -25); c.lineTo(3, -17); c.closePath(); c.fill();
  // eye
  const lx = Math.cos(e.facing) * 4.5, ly = Math.sin(e.facing) * 3;
  c.fillStyle = C('#f4eaff'); c.beginPath(); c.ellipse(lx * 0.5, ly * 0.5 + 1, 11, 8.5 - charge * 2, 0, 0, TAU); c.fill();
  c.fillStyle = C(e.color); c.beginPath(); c.arc(lx, ly + 1, 6, 0, TAU); c.fill();
  c.fillStyle = C('#12041a'); c.beginPath(); c.ellipse(lx * 1.15, ly * 1.15 + 1, 2 + charge * 1.5, 4.5, 0, 0, TAU); c.fill();
  c.fillStyle = '#ffffff'; c.beginPath(); c.arc(lx - 2.5, ly - 1.5, 1.4, 0, TAU); c.fill();
}

function drawPriest(c, e, C, t) {
  const fl = Math.cos(e.facing) >= 0 ? 1 : -1;
  const walk = e.moving ? Math.sin(e.anim * 8) * 1.5 : 0;
  const cast = e.state === 'windup' || e.state === 'attack' ? 1 : 0;
  c.translate(0, -Math.abs(walk));
  c.scale(fl, 1);
  // staff
  c.strokeStyle = C('#5a4a40'); c.lineWidth = 2.5; c.lineCap = 'round';
  c.beginPath(); c.moveTo(13, -2); c.lineTo(13 + cast * 2, -50 - cast * 6); c.stroke();
  c.fillStyle = C('#e8dcc8'); c.beginPath(); c.arc(13 + cast * 2, -54 - cast * 6, 5, 0, TAU); c.fill();
  c.fillStyle = C('#12041a'); c.fillRect(11 + cast * 2, -55.5 - cast * 6, 1.8, 2.2); c.fillRect(14 + cast * 2, -55.5 - cast * 6, 1.8, 2.2);
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 13 + cast * 2, -54 - cast * 6, 14 + cast * 12, e.color, 0.4 + cast * 0.5); c.globalCompositeOperation = 'source-over';
  // robe
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-11, -1); c.quadraticCurveTo(-12, -22, -7, -31); c.lineTo(7, -31); c.quadraticCurveTo(12, -22, 11, -1); c.quadraticCurveTo(0, 3, -11, -1); c.closePath(); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  c.strokeStyle = C(e.color); c.lineWidth = 1.4; c.beginPath(); c.moveTo(-8, -6); c.quadraticCurveTo(0, -3, 8, -6); c.moveTo(0, -30); c.lineTo(0, -12); c.stroke();
  // ribs sash
  c.strokeStyle = C('#e8dcc8'); c.lineWidth = 1.3;
  for (let i = 0; i < 3; i++) { c.beginPath(); c.moveTo(-5, -26 + i * 4); c.lineTo(5, -26 + i * 4); c.stroke(); }
  // skull head with mitre
  c.fillStyle = C('#e8dcc8'); c.beginPath(); c.arc(1, -37, 7.5, 0, TAU); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.4; c.stroke();
  c.fillStyle = C('#3a1c5a'); c.beginPath(); c.moveTo(-7, -41); c.lineTo(1, -58); c.lineTo(9, -41); c.closePath(); c.fill(); c.stroke();
  c.fillStyle = C('#f0c860'); c.fillRect(-7, -43, 16, 2.5);
  c.fillStyle = C('#12041a'); c.beginPath(); c.arc(-1, -37, 2.2, 0, TAU); c.arc(5, -37, 2.2, 0, TAU); c.fill();
  eyes(c, 2, -37, 3, 1, C(e.color));
}

function drawExec(c, e, C, t) {
  const fl = Math.cos(e.facing) >= 0 ? 1 : -1;
  const walk = e.moving ? Math.sin(e.anim * 10) : 0;
  const tired = e.state === 'recover';
  c.scale(fl, 1);
  if (tired) c.translate(0, 3);
  // cloak
  c.fillStyle = C('#0e0a14');
  c.beginPath(); c.moveTo(-9, -34); c.quadraticCurveTo(-20, -14, -15 + Math.sin(t * 5 + e.anim) * 2, -1); c.lineTo(-6, -6); c.lineTo(-2, 0); c.lineTo(3, -6); c.lineTo(8, -1); c.quadraticCurveTo(10, -18, 7, -34); c.closePath(); c.fill();
  // legs
  c.fillStyle = C('#0b0710'); c.beginPath(); c.ellipse(-4 + walk * 3, -3, 3.8, 4, 0, 0, TAU); c.ellipse(4 - walk * 3, -3, 3.8, 4, 0, 0, TAU); c.fill();
  // body
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-7, -6); c.lineTo(-9, -34); c.lineTo(9, -34); c.lineTo(7, -6); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.5; c.stroke();
  c.fillStyle = C('#f0c860'); c.fillRect(-8, -17, 16, 2); c.fillRect(-1, -33, 2, 16);
  // executioner's hood
  c.fillStyle = C('#241828');
  c.beginPath(); c.moveTo(-9, -32); c.lineTo(-7, -47); c.lineTo(1, -53); c.lineTo(9, -47); c.lineTo(10, -32); c.quadraticCurveTo(0, -28, -9, -32); c.closePath(); c.fill(); c.stroke();
  eyes(c, 2.5, -41, 3.2, 1.7, C(e.color));
  // great axe
  const ang = e.state === 'windup' ? -2.3 : e.state === 'attack' ? 0.3 : tired ? 1.9 : -1.0;
  c.save(); c.translate(8, -22); c.rotate(ang);
  c.strokeStyle = C('#4a3a34'); c.lineWidth = 3; c.lineCap = 'round'; c.beginPath(); c.moveTo(-6, 0); c.lineTo(32, 0); c.stroke();
  c.fillStyle = C('#c8c0d0');
  c.beginPath(); c.moveTo(22, -2); c.quadraticCurveTo(30, -18, 40, -12); c.quadraticCurveTo(34, -4, 36, 0); c.quadraticCurveTo(34, 4, 40, 12); c.quadraticCurveTo(30, 18, 22, 2); c.closePath(); c.fill();
  c.strokeStyle = C(e.color); c.lineWidth = 1.6; c.beginPath(); c.moveTo(40, -12); c.quadraticCurveTo(34, -4, 36, 0); c.quadraticCurveTo(34, 4, 40, 12); c.stroke();
  c.restore();
}
