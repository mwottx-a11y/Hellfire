// The Guardians of the deeper Circles: the Guttering (Old Tallow, Bryony, Vigil) and the Lightless Deep (Ossira,
// Gullet, Nox). Same generator brains as bosses.js; each has three attacks, a fourth in phase two, and minions.
import { G, T } from './state.js';
import { TAU, clamp, lerp, rand, randInt, chance, angDiff, angTo, angApproach, dist } from './util.js';
import { fx, sparks, embers, smoke, shake, drawGlow, drawFlame, flashLight, up, velAngle } from './gfx.js';
import { moveEntity, randomFloorPoint, nearestFloor, tileAt, FLOOR } from './world.js';
import { damagePlayer, telegraph, bullet, explosion, spawnZone } from './combat.js';
import { spawnEnemy, wait, setState, chase, face, aP, dP, touching, SPR, SPR_AN, addGlow } from './enemies.js';
import { spriteAnchor, dirIndex } from './sprites.js';
import { audio } from './audio.js';
import { BK, ring, enrage, needsEnrage } from './bossutil.js';

const onFloor = (x, y) => tileAt(G.room, Math.floor(x / T), Math.floor(y / T)) === FLOOR;
function summon(e, type, n) {
  for (let i = 0; i < n; i++) {
    const pt = randomFloorPoint(G.room, (x, y) => dist(x, y, e.x, e.y) < 280 && dist(x, y, G.player.x, G.player.y) > 140);
    spawnEnemy(type, pt.x, pt.y, { delay: 0.7, minion: true });
  }
  audio.sfx('summon');
}
/** Walk toward the player for t seconds, or square up if already close. */
function* approach(e, t, near, rate = 4) {
  while (t > 0) { const dt = yield; t -= dt; if (dP(e) > near) chase(e, dt); else face(e, dt, rate); }
}
/** A different attack from last time. */
function nextAttack(e, n) {
  let k = randInt(0, n - 1);
  if (k === e.lastA) k = (k + 1) % n;
  e.lastA = k;
  return k;
}
/** A lunge along a line the player was warned about: e travels `len` in `dur` and hurts on contact. */
function* lunge(e, len, dur, dmg, pad = 14) {
  let t = dur, hit = false;
  while (t > 0) {
    const dt = yield; t -= dt;
    moveEntity(G.room, e, Math.cos(e.lockAng) * (len / dur) * dt, Math.sin(e.lockAng) * (len / dur) * dt);
    if (!hit && touching(e, pad)) hit = damagePlayer(dmg, { x: e.x, y: e.y }) || true;
  }
}
/** Wind up behind a line telegraph that tracks the player until the last moment. */
function* aimLine(e, state, len, width, dur, color, turn = 3) {
  setState(e, state);
  e.lockAng = aP(e); e.facing = e.lockAng;
  const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len, width, dur, dmg: 0, silent: true, src: e, color });
  let w = dur;
  while (w > 0) { const dt = yield; w -= dt; if (w > 0.2) { e.lockAng = angApproach(e.lockAng, aP(e), turn * dt); e.facing = e.lockAng; tg.angle = e.lockAng; tg.x = e.x; tg.y = e.y; } }
}
/** Lob blobs at and around the player that leave a lingering pool. */
function lob(e, n, r, spread, dmg, color, pool) {
  const p = G.player;
  for (let i = 0; i < n; i++) {
    const pt = i === 0 ? nearestFloor(G.room, p.x + p.vx * 0.45, p.y + p.vy * 0.45) : randomFloorPoint(G.room, (x, y) => dist(x, y, p.x, p.y) < spread, 30);
    telegraph({ x: pt.x, y: pt.y, r, dur: 0.85 + i * 0.07, dmg, color, persist: true,
      onFire: (t) => { if (pool) spawnZone(Object.assign({ x: t.x, y: t.y, r: r * 0.82, tick: 0.4, team: 'enemy', color }, pool)); } });
  }
}

// ---------------------------------------------------------------------------------------------
// Realm IV — Old Tallow, the Glutton of Wicks
// ---------------------------------------------------------------------------------------------
function* tallowBrain(e) {
  e.phase = 1; e.z = 0;
  yield* wait(e, 1.2);
  while (true) {
    if (needsEnrage(e)) { yield* enrage(e); summon(e, 'snuffer', 3); }
    const p2 = e.phase === 2;
    setState(e, 'idle');
    yield* approach(e, p2 ? rand(0.5, 0.8) : rand(0.8, 1.2), 140);
    const k = nextAttack(e, p2 ? 4 : 3);
    if (k === 0) {
      // ---- wax spit: scalding globs that leave puddles ----
      for (let v = 0; v < (p2 ? 3 : 2); v++) {
        setState(e, 'windup'); face(e, 1, 99);
        yield* wait(e, v ? 0.28 : 0.45);
        setState(e, 'spit'); audio.sfx('enemyShoot', { pitch: 0.5 }); audio.sfx('waxSplat', { volume: 0.7 });
        lob(e, p2 ? 4 : 3, 58, 170, 16 * e.dmg, '#ffc43a', { dur: 3.2, dmg: 6 * e.dmg });
        yield* wait(e, 0.4);
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    } else if (k === 1) {
      // ---- inhale: a strong pull toward the mouth, then a huge chomp. Dash out of the ring. ----
      setState(e, 'inhale'); audio.sfx('charge', { pitch: 0.45 });
      const dur = p2 ? 1.5 : 1.7;
      telegraph({ x: e.x, y: e.y, r: 128, dur, dmg: 28 * e.dmg, src: e, follow: e, color: '#ffc43a', onFire: () => { audio.sfx('slam', { pitch: 0.7 }); audio.sfx('squelch'); shake(12); } });
      let t = dur;
      while (t > 0) {
        const dt = yield; t -= dt;
        const p = G.player;
        if (!p.dead && p.state !== 'dash') {
          const a = angTo(p.x, p.y, e.x, e.y), d = dist(p.x, p.y, e.x, e.y);
          const pull = (p2 ? 175 : 140) * clamp(1.25 - d / 560, 0.35, 1);
          if (d > e.r + p.r) moveEntity(G.room, p, Math.cos(a) * pull * dt, Math.sin(a) * pull * dt);
        }
        if (chance(dt * 26)) { const a = rand(TAU), r = rand(140, 280); embers(...up(e.x + Math.cos(a) * r, e.y + Math.sin(a) * r, 24), 1, '#ffd060', { speed: 50, size: 5 }); }
      }
      setState(e, 'chomp');
      ring(e, p2 ? 16 : 10, 200, 9 * e.dmg, rand(TAU), { color: '#ffd060' });
      yield* wait(e, 0.5);
      setState(e, 'recover'); yield* wait(e, 1.0);
    } else if (k === 2) {
      // ---- belly-flop ----
      for (let i = 0; i < (p2 ? 2 : 1); i++) {
        setState(e, 'windup'); yield* wait(e, 0.35);
        const p = G.player, target = nearestFloor(G.room, p.x + p.vx * 0.3, p.y + p.vy * 0.3);
        audio.sfx('leap', { pitch: 0.6 });
        telegraph({ x: target.x, y: target.y, r: 150, dur: 1.05, dmg: 26 * e.dmg, src: e, color: '#ffc43a',
          onFire: (t) => { audio.sfx('slam', { pitch: 0.6 }); shake(14); ring(e, p2 ? 16 : 12, 190, 9 * e.dmg, rand(TAU), { color: '#ffe0a0' }); spawnZone({ x: t.x, y: t.y, r: 70, dur: 3, tick: 0.4, dmg: 6 * e.dmg, team: 'enemy', color: '#ffc43a' }); } });
        setState(e, 'leap'); e.untargetable = true;
        const sx = e.x, sy = e.y;
        let q = 0;
        while (q < 1) { const dt = yield; q += dt / 1.05; const k2 = Math.min(1, q); e.x = lerp(sx, target.x, k2); e.y = lerp(sy, target.y, k2); e.z = Math.sin(k2 * Math.PI) * 260; }
        e.z = 0; e.untargetable = false;
        setState(e, 'recover');
        smoke(e.x, e.y, 10, '#3a2a20', { size: 28, speed: 150 });
        yield* wait(e, i ? 1.0 : 0.4);
      }
    } else {
      // ---- candle rain (phase two): his crown spits flames that fall all over the room ----
      setState(e, 'roar'); audio.sfx('bossRoar', { volume: 0.5, pitch: 1.3 });
      for (let i = 0; i < 12; i++) {
        const p = G.player;
        const pt = i % 3 === 0 ? { x: p.x, y: p.y } : randomFloorPoint(G.room, (x, y) => dist(x, y, p.x, p.y) < 260);
        telegraph({ x: pt.x, y: pt.y, r: 54, dur: 0.9, dmg: 16 * e.dmg, color: '#ff9a2a', persist: true, onFire: (t) => explosion(t.x, t.y, 54, '#ffb04a') });
        yield* wait(e, 0.18);
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Realm V — Bryony, the Gloam Gardener
// ---------------------------------------------------------------------------------------------
function* bryonyBrain(e) {
  e.phase = 1;
  yield* wait(e, 1.2);
  while (true) {
    if (needsEnrage(e)) { yield* enrage(e); summon(e, 'puffcap', 2); }
    const p2 = e.phase === 2;
    setState(e, 'idle');
    yield* approach(e, p2 ? rand(0.4, 0.7) : rand(0.7, 1.1), 170);
    const k = nextAttack(e, 3);
    if (k === 0) {
      // ---- snip: lunging cuts with the great shears ----
      const reps = p2 ? 3 : 2;
      for (let i = 0; i < reps; i++) {
        yield* aimLine(e, 'windup', 270, 76, i ? 0.42 : 0.6, '#b8ff5a');
        setState(e, 'snip'); audio.sfx('swing3', { pitch: 1.3 });
        fx.thrust(...up(e.x, e.y, 20), e.lockAng, 270, '#b8ff5a', 0.25, 30);
        yield* lunge(e, 270, 0.22, 20 * e.dmg, 16);
        yield* wait(e, 0.16);
      }
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else if (k === 1) {
      // ---- sow: seeds scattered across the room sprout into thorn patches ----
      setState(e, 'windup'); yield* wait(e, 0.5);
      setState(e, 'sow'); audio.sfx('sporePuff', { pitch: 0.8 });
      const p = G.player, n = p2 ? 12 : 8;
      for (let i = 0; i < n; i++) {
        const pt = i < 2 ? nearestFloor(G.room, p.x + rand(-40, 40), p.y + rand(-40, 40)) : randomFloorPoint(G.room, (x, y) => { const d = dist(x, y, p.x, p.y); return d < 300 && d > 50; });
        telegraph({ x: pt.x, y: pt.y, r: 40, dur: 1.0 + i * 0.05, dmg: 12 * e.dmg, color: '#b8ff5a', persist: true,
          onFire: (t) => spawnZone({ x: t.x, y: t.y, r: 36, dur: p2 ? 5 : 4, tick: 0.45, dmg: 6 * e.dmg, team: 'enemy', color: '#7ae03a' }) });
      }
      ring(e, 12, 170, 8 * e.dmg, rand(TAU), { color: '#d8ff8a' });
      yield* wait(e, 0.6);
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else {
      // ---- root: lines of roots burst from the floor, racing outward ----
      setState(e, 'windup'); yield* wait(e, 0.45);
      setState(e, 'root'); audio.sfx('slam', { pitch: 0.8, volume: 0.6 });
      const base = aP(e), arms = p2 ? 5 : 3;
      for (let j = 0; j < arms; j++) {
        const a = base + (j - (arms - 1) / 2) * 0.45;
        for (let i = 1; i <= 6; i++) {
          const x = e.x + Math.cos(a) * i * 72, y = e.y + Math.sin(a) * i * 72;
          if (!onFloor(x, y)) break;
          telegraph({ x, y, r: 40, dur: 0.55 + i * 0.12, dmg: 14 * e.dmg, color: '#7ae03a', onFire: i === 1 && j === 0 ? () => audio.sfx('slam', { volume: 0.5 }) : null });
        }
      }
      yield* wait(e, 1.3);
      setState(e, 'recover'); yield* wait(e, 0.8);
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Realm VI — Vigil, the Frozen Hour (Circle II finale)
// ---------------------------------------------------------------------------------------------
function* vigilBrain(e) {
  e.phase = 1;
  yield* wait(e, 1.3);
  while (true) {
    if (needsEnrage(e)) { yield* enrage(e); summon(e, 'gearling', 3); }
    const p2 = e.phase === 2;
    setState(e, 'idle');
    yield* approach(e, p2 ? rand(0.4, 0.7) : rand(0.7, 1.1), 160);
    const k = nextAttack(e, p2 ? 4 : 3);
    if (k === 0) {
      // ---- sweep: the blade-hands swing all the way round, then throw a fan of frost ----
      for (let i = 0; i < (p2 ? 2 : 1); i++) {
        setState(e, 'windup'); audio.sfx('telegraph', { pitch: 0.9 });
        telegraph({ x: e.x, y: e.y, r: 150, dur: 0.75, dmg: 22 * e.dmg, src: e, follow: e, color: '#bfeaff' });
        yield* wait(e, 0.75);
        setState(e, 'sweep'); audio.sfx('swing3', { pitch: 0.8 });
        fx.slash(...up(e.x, e.y, 24), e.facing, 150, TAU * 0.98, '#bfeaff', 0.3, 1, 0.3);
        const a = aP(e);
        for (let j = -3; j <= 3; j++) bullet(e.x, e.y, a + j * 0.18, 260, 9 * e.dmg, { color: '#f4fdff' });
        yield* wait(e, 0.35);
      }
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else if (k === 1) {
      // ---- toll: the twelve hours light up around him in turn, and the bell rings out ----
      setState(e, 'windup'); yield* wait(e, 0.4);
      setState(e, 'toll');
      const R = 170, start = rand(TAU), dirn = chance(0.5) ? 1 : -1;
      for (let h = 0; h < 12; h++) {
        const a = start + dirn * h * TAU / 12, x = e.x + Math.cos(a) * R, y = e.y + Math.sin(a) * R;
        if (!onFloor(x, y)) continue;
        telegraph({ x, y, r: 62, dur: 0.7 + h * 0.09, dmg: 16 * e.dmg, color: '#bfeaff', persist: true, onFire: () => { audio.sfx('beam', { volume: 0.25, pitch: 1.4 + h * 0.04 }); audio.sfx('clockTick', { volume: 0.6 }); } });
      }
      for (let r = 0; r < (p2 ? 3 : 2); r++) {
        yield* wait(e, 0.45);
        audio.sfx('enemyShoot', { pitch: 1.4 });
        const gap = aP(e) + rand(-0.8, 0.8);
        for (let i = 0; i < 24; i++) { const a = (i / 24) * TAU; if (Math.abs(angDiff(a, gap)) < 0.4) continue; bullet(e.x, e.y, a, 150, 9 * e.dmg, { color: '#bfeaff' }); }
      }
      setState(e, 'recover'); yield* wait(e, 1.0);
    } else if (k === 2) {
      // ---- rewind: an hour hand and a minute hand of bullets wheel round him ----
      setState(e, 'windup'); yield* wait(e, 0.5);
      setState(e, 'rewind');
      let aH = rand(TAU), aM = aH + Math.PI;
      const shots = p2 ? 34 : 26;
      for (let i = 0; i < shots; i++) {
        bullet(e.x, e.y, aH, 170, 9 * e.dmg, { color: '#d8a850' });
        bullet(e.x, e.y, aM, 230, 9 * e.dmg, { color: '#f4fdff' });
        if (p2) bullet(e.x, e.y, aM + Math.PI, 230, 9 * e.dmg, { color: '#f4fdff' });
        aH += 0.07; aM -= 0.26;
        if (i % 3 === 0) audio.sfx('enemyShoot', { volume: 0.35, pitch: 1.6 });
        yield* wait(e, 0.09);
      }
      setState(e, 'recover'); yield* wait(e, 1.0);
    } else {
      // ---- the frozen glide (phase two): three blade dashes ----
      for (let i = 0; i < 3; i++) {
        yield* aimLine(e, 'windup', 340, 64, i ? 0.4 : 0.6, '#bfeaff', 2.5);
        setState(e, 'sweep'); audio.sfx('swing3', { pitch: 1.0 });
        fx.thrust(...up(e.x, e.y, 20), e.lockAng, 340, '#bfeaff', 0.25, 28);
        yield* lunge(e, 340, 0.26, 20 * e.dmg);
        yield* wait(e, 0.15);
      }
      setState(e, 'recover'); yield* wait(e, 1.0);
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Realm VII — Ossira, the Bone Sphinx
// ---------------------------------------------------------------------------------------------
function* ossiraBrain(e) {
  e.phase = 1; e.z = 0;
  yield* wait(e, 1.2);
  while (true) {
    if (needsEnrage(e)) { yield* enrage(e); summon(e, 'scarab', 3); }
    const p2 = e.phase === 2;
    setState(e, 'idle');
    yield* approach(e, p2 ? rand(0.4, 0.7) : rand(0.7, 1.1), 180);
    const k = nextAttack(e, p2 ? 4 : 3);
    if (k === 0) {
      // ---- pounce ----
      const n = p2 ? 3 : 2;
      for (let i = 0; i < n; i++) {
        setState(e, 'windup'); face(e, 1, 99);
        yield* wait(e, i ? 0.28 : 0.45);
        const p = G.player, tgt = nearestFloor(G.room, p.x + p.vx * 0.3, p.y + p.vy * 0.3);
        telegraph({ x: tgt.x, y: tgt.y, r: 100, dur: 0.75, dmg: 22 * e.dmg, src: e, color: '#ffd060',
          onFire: () => { audio.sfx('slam'); shake(10); ring(e, p2 ? 14 : 10, 200, 9 * e.dmg, rand(TAU), { color: '#efe2c4' }); smoke(e.x, e.y, 8, '#8a7050', { size: 22, speed: 150 }); } });
        setState(e, 'pounce'); e.untargetable = true; e.facing = angTo(e.x, e.y, tgt.x, tgt.y);
        audio.sfx('leap', { pitch: 1.1 });
        const sx = e.x, sy = e.y;
        let q = 0;
        while (q < 1) { const dt = yield; q += dt / 0.75; const k2 = Math.min(1, q); e.x = lerp(sx, tgt.x, k2); e.y = lerp(sy, tgt.y, k2); e.z = Math.sin(k2 * Math.PI) * 150; }
        e.z = 0; e.untargetable = false;
        setState(e, 'recover');
        yield* wait(e, i === n - 1 ? 0.8 : 0.25);
      }
    } else if (k === 1) {
      // ---- the riddle: the whole floor burns except one golden ring. Find it. ----
      setState(e, 'riddle'); audio.sfx('telegraph', { pitch: 0.5 }); audio.sfx('bossRoar', { volume: 0.35, pitch: 1.6 });
      for (let r = 0; r < (p2 ? 2 : 1); r++) {
        const p = G.player, room = G.room;
        const safe = randomFloorPoint(room, (x, y) => { const d = dist(x, y, p.x, p.y); return d > 90 && d < 260; });
        let n = 0;
        for (let y = room.y0 + T * 0.5; y < room.y1; y += 96) for (let x = room.x0 + T * 0.5; x < room.x1; x += 96) {
          if (!onFloor(x, y) || dist(x, y, safe.x, safe.y) < 130) continue;
          telegraph({ x, y, r: 66, dur: 1.75, dmg: 18 * e.dmg, color: '#4a7aff', persist: true, silent: (n++ % 3) !== 0 });
        }
        for (let i = 0; i < 5; i++) { fx.ring(safe.x, safe.y, 8, 84, '#fff6d0', 0.5, 4, true); flashLight(safe.x, safe.y, 190, '#ffd060', 0.4); yield* wait(e, 0.35); }
        shake(8); audio.sfx('slam', { pitch: 0.6 }); audio.sfx('sandBurst', { pitch: 0.7 });
        yield* wait(e, 0.35);
      }
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else if (k === 2) {
      // ---- sand spray: digging, she kicks a stream of bone grit at you ----
      setState(e, 'windup'); face(e, 1, 99); yield* wait(e, 0.4);
      setState(e, 'sand');
      let t = p2 ? 1.6 : 1.2;
      while (t > 0) {
        const dt = yield; t -= dt; face(e, dt, 1.5);
        if (chance(dt * (p2 ? 30 : 22))) bullet(e.x, e.y, e.facing + rand(-0.55, 0.55), rand(170, 300), 7 * e.dmg, { color: '#ffe0a0', r: 6 });
        if (chance(dt * 20)) smoke(...up(e.x, e.y, 6), 1, '#8a7050', { size: 12, speed: 180 });
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    } else {
      // ---- soulfire (phase two): slow homing lapis flames ----
      setState(e, 'riddle'); yield* wait(e, 0.4);
      for (let i = 0; i < 6; i++) {
        bullet(e.x, e.y, aP(e) + (i - 2.5) * 0.45, 140, 10 * e.dmg, { color: '#6a90ff', homing: 1.8, homeFor: 3.2, r: 9, life: 5.5 });
        audio.sfx('enemyShoot', { pitch: 0.6 + i * 0.06 });
        yield* wait(e, 0.14);
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Realm VIII — Gullet, the Hungering Deep. It never walks: it dives and comes up under you.
// ---------------------------------------------------------------------------------------------
function* gulletBrain(e) {
  e.phase = 1;
  yield* wait(e, 1.2);
  while (true) {
    if (needsEnrage(e)) { yield* enrage(e); summon(e, 'gnasher', 3); }
    const p2 = e.phase === 2;
    setState(e, 'idle');
    let t = p2 ? rand(0.4, 0.7) : rand(0.7, 1.1);
    while (t > 0) { const dt = yield; t -= dt; face(e, dt, 3); }
    const k = nextAttack(e, p2 ? 4 : 3);
    if (k === 0) {
      // ---- dive, travel under the flesh, and burst up beneath you ----
      for (let r = 0; r < (p2 ? 2 : 1); r++) {
        setState(e, 'submerge'); e.untargetable = true;
        audio.sfx('slam', { pitch: 0.5, volume: 0.6 }); smoke(e.x, e.y, 8, '#5a1020', { size: 20, speed: 120 });
        yield* wait(e, 0.45);
        e.hidden = true;
        let tt = 1.0;
        while (tt > 0) {
          const dt = yield; tt -= dt;
          const p = G.player, a = angTo(e.x, e.y, p.x, p.y), d = dist(e.x, e.y, p.x, p.y);
          if (d > 6) { const s = Math.min(d, 430 * dt); moveEntity(G.room, e, Math.cos(a) * s, Math.sin(a) * s); }
          if (chance(dt * 22)) smoke(e.x, e.y, 1, '#5a1020', { size: 10, a: 0.5 });
        }
        telegraph({ x: e.x, y: e.y, r: 96, dur: 0.6, dmg: 24 * e.dmg, src: e, color: '#ff6a8a', onFire: () => { shake(12); audio.sfx('slam'); audio.sfx('squelch'); } });
        yield* wait(e, 0.6);
        e.hidden = false; e.untargetable = false;
        setState(e, 'emerge');
        ring(e, p2 ? 16 : 12, 210, 9 * e.dmg, rand(TAU), { color: '#f4ead0' });
        yield* wait(e, 0.5);
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    } else if (k === 1) {
      // ---- bite: the whole head slams down along a line ----
      for (let i = 0; i < (p2 ? 3 : 2); i++) {
        setState(e, 'windup');
        e.lockAng = aP(e); e.facing = e.lockAng;
        const dur = i ? 0.45 : 0.65;
        const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len: 300, width: 96, dur, dmg: 22 * e.dmg, src: e, color: '#ff6a8a' });
        let w = dur;
        while (w > 0) { const dt = yield; w -= dt; if (w > 0.25) { e.lockAng = angApproach(e.lockAng, aP(e), 1.8 * dt); e.facing = e.lockAng; tg.angle = e.lockAng; } }
        setState(e, 'bite'); audio.sfx('swing3', { pitch: 0.6 }); audio.sfx('chomp', { pitch: 0.7 }); shake(6);
        yield* wait(e, 0.3);
      }
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else if (k === 2) {
      // ---- bile: acid globs that pool, and a spray ----
      setState(e, 'windup'); yield* wait(e, 0.45);
      setState(e, 'spit'); audio.sfx('enemyShoot', { pitch: 0.45 });
      lob(e, p2 ? 7 : 5, 52, 220, 14 * e.dmg, '#c8e040', { dur: 3.5, dmg: 6 * e.dmg });
      for (let i = 0; i < 10; i++) { bullet(e.x, e.y, aP(e) + rand(-0.4, 0.4), rand(180, 260), 8 * e.dmg, { color: '#c8e040' }); yield* wait(e, 0.05); }
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else {
      // ---- the maw spiral (phase two) ----
      setState(e, 'spit');
      let a = rand(TAU);
      for (let i = 0; i < 30; i++) {
        for (let j = 0; j < 3; j++) bullet(e.x, e.y, a + (j * TAU) / 3, 180, 9 * e.dmg, { color: i % 2 ? '#ff6a8a' : '#c8e040' });
        a += 0.23;
        if (i % 3 === 0) audio.sfx('enemyShoot', { volume: 0.35, pitch: 0.8 });
        yield* wait(e, 0.08);
      }
      setState(e, 'recover'); yield* wait(e, 1.0);
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Realm IX — Nox, the Hunger Below the Flame (the last Guardian)
// ---------------------------------------------------------------------------------------------
function crescent(e, ang, side) {
  bullet(e.x + Math.cos(ang) * 26, e.y + Math.sin(ang) * 26, ang, 300, 12 * e.dmg, {
    color: '#f0f0ff', r: 13, life: 3.2, turn: side * 0.85,
    draw(c, pr) {
      const a = velAngle(pr.vx, pr.vy);
      c.globalCompositeOperation = 'lighter'; drawGlow(c, pr.x, pr.y, 34, '#8a8aff', 0.5); c.globalCompositeOperation = 'source-over';
      c.save(); c.translate(pr.x, pr.y); c.rotate(a);
      c.fillStyle = '#f4f4ff';
      c.beginPath(); c.arc(0, 0, 16, -1.4, 1.4); c.arc(-7, 0, 13, 1.2, -1.2, true); c.closePath(); c.fill();
      c.restore();
    },
  });
}
function* noxBlink(e) {
  const p = G.player;
  const pt = randomFloorPoint(G.room, (x, y) => { const d = dist(x, y, p.x, p.y); return d > 220 && d < 400; });
  smoke(...up(e.x, e.y, 30), 8, '#06060a', { size: 22 }); audio.sfx('shadowWhoosh', { pitch: 0.8 });
  setState(e, 'idle'); e.hidden = true; e.untargetable = true;
  yield* wait(e, 0.3);
  e.x = pt.x; e.y = pt.y; e.hidden = false; e.untargetable = false;
  fx.ring(...up(e.x, e.y, 30), 4, 56, '#e8e8ff', 0.3, 5);
}
function* noxBrain(e) {
  e.phase = 1; e.dark = 0;
  yield* wait(e, 1.4);
  while (true) {
    if (needsEnrage(e)) { yield* enrage(e); summon(e, 'shade', 2); }
    const p2 = e.phase === 2;
    setState(e, 'idle');
    let t = p2 ? rand(0.4, 0.6) : rand(0.7, 1.0);
    while (t > 0) { const dt = yield; t -= dt; const d = dP(e); if (d > 320) chase(e, dt, 0.8); else if (d < 150) chase(e, dt, -0.6); face(e, dt, 4); }
    const k = nextAttack(e, p2 ? 4 : 3);
    if (k === 0) {
      // ---- crescents: curving moon-blades, thrown from alternate hands ----
      for (let v = 0; v < (p2 ? 3 : 2); v++) {
        setState(e, 'windup'); yield* wait(e, v ? 0.25 : 0.45);
        setState(e, 'crescent'); audio.sfx('swing3', { pitch: 0.7 });
        const a = aP(e), n = p2 ? 5 : 3, side = v % 2 ? 1 : -1;
        for (let i = 0; i < n; i++) crescent(e, a + (i - (n - 1) / 2) * 0.3 - side * 0.5, side);
        yield* wait(e, 0.35);
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    } else if (k === 1) {
      // ---- grasp: hands of the dark close on wherever you stand ----
      setState(e, 'grasp'); audio.sfx('summon', { pitch: 0.6 });
      const n = p2 ? 8 : 5;
      for (let i = 0; i < n; i++) {
        const p = G.player;
        telegraph({ x: p.x + p.vx * 0.2, y: p.y + p.vy * 0.2, r: 60, dur: 0.7, dmg: 18 * e.dmg, color: '#d8d8ff', persist: true,
          onFire: (tt) => smoke(...up(tt.x, tt.y, 6), 6, '#06060a', { size: 18, speed: 120 }) });
        yield* wait(e, p2 ? 0.3 : 0.4);
      }
      yield* wait(e, 0.5);
      setState(e, 'recover'); yield* wait(e, 0.8);
    } else if (k === 2) {
      // ---- eclipse: the room goes dark while it spins out a wheel of light and shadow (a damage window) ----
      const c0 = nearestFloor(G.room, G.room.cx, G.room.cy);
      smoke(...up(e.x, e.y, 30), 6, '#06060a', { size: 20 });
      e.x = c0.x; e.y = c0.y; audio.sfx('teleport', { pitch: 0.6 });
      setState(e, 'eclipse'); audio.sfx('telegraph', { pitch: 0.5 });
      yield* wait(e, 0.5);
      let a = rand(TAU);
      const arms = p2 ? 6 : 4, shots = p2 ? 36 : 28;
      for (let i = 0; i < shots; i++) {
        e.dark = Math.min(0.32, e.dark + 0.03);
        for (let j = 0; j < arms; j++) bullet(e.x, e.y, a + (j * TAU) / arms, 175, 9 * e.dmg, { color: j % 2 ? '#ffffff' : '#8a8aff', turn: j % 2 ? 0.3 : -0.3 });
        a += 0.13;
        if (i % 3 === 0) audio.sfx('enemyShoot', { volume: 0.35, pitch: 0.7 });
        yield* wait(e, 0.1);
      }
      setState(e, 'recover');
      let r = 1.1;
      while (r > 0) { const dt = yield; r -= dt; e.dark = Math.max(0, e.dark - dt * 0.4); }
    } else {
      // ---- phase two: it blinks around the room, ringing you in with walls of light ----
      for (let r = 0; r < 3; r++) {
        yield* noxBlink(e);
        setState(e, 'windup'); yield* wait(e, 0.35);
        setState(e, 'crescent'); audio.sfx('enemyShoot', { pitch: 0.6 });
        const N = 26, gap = aP(e) + rand(-0.8, 0.8);
        for (let i = 0; i < N; i++) { const a = (i / N) * TAU; if (Math.abs(angDiff(a, gap)) < 0.42) continue; bullet(e.x, e.y, a, 160, 9 * e.dmg, { color: '#e8e8ff' }); }
        yield* wait(e, 0.4);
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    }
    e.dark = Math.max(0, e.dark || 0);
  }
}

// ---------------------------------------------------------------------------------------------
// Drawing: until a sheet loads, a big blob in the Guardian's colours; underground, only a ripple
// ---------------------------------------------------------------------------------------------
function drawBigFoe(c, e, C, t) {
  if (e.hidden || (e.untargetable && e.state === 'submerge')) {
    c.strokeStyle = C(e.color); c.globalAlpha = 0.55; c.lineWidth = 3;
    for (let i = 0; i < 2; i++) { const k = (t * 1.5 + i * 0.5) % 1; c.beginPath(); c.ellipse(0, 0, e.r * (0.6 + k), e.r * (0.3 + k * 0.5), 0, 0, TAU); c.stroke(); }
    c.globalAlpha = 1;
    return;
  }
  const z = e.z || 0, h = e.r * 2.4;
  c.translate(0, -z);
  c.fillStyle = C(e.bodyColor); c.strokeStyle = '#120812'; c.lineWidth = 3;
  c.beginPath(); c.ellipse(0, -h * 0.5, e.r * 1.1, h * 0.55, 0, 0, TAU); c.fill(); c.stroke();
  c.fillStyle = C(e.color); c.beginPath(); c.ellipse(0, -h * 0.85, e.r * 0.7, h * 0.18, 0, 0, TAU); c.fill();
  c.fillStyle = C(e.color); c.beginPath(); c.arc(-7, -h * 0.55, 3.5, 0, TAU); c.arc(7, -h * 0.55, 3.5, 0, TAU); c.fill();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, -h * 0.55, 30, e.color, 0.5); c.globalCompositeOperation = 'source-over';
}

// How the rendered sheets are presented, and the live effects drawn over them.
const FLAME_WAX = ['#ff9a2a', '#ffd060', '#fff6d0'], FLAME_GOLD = ['#ff9a2a', '#ffd060', '#fffbe0'], FLAME_PALE = ['#8a8aff', '#e8e8ff', '#ffffff'];
const WICKS = ['wick0', 'wick1', 'wick2', 'wick3', 'wick4'];
const front = (dir) => dir < 5;
Object.assign(SPR, {
  tallow: {
    rate: 0.85,
    lift: (e) => e.z || 0,
    post(c, e, fr, dir, t, y) {
      const p2 = e.phase === 2;
      for (let i = 0; i < WICKS.length; i++) {      // the crown of candle stubs burns for real
        const a = spriteAnchor('tallow', WICKS[i], fr, dir, SPR_AN);
        if (a) drawFlame(c, a[0], a[1] + y + 2, 5 * BK, (9 + (p2 ? 5 : 0) + Math.sin(t * 7 + i) * 1.5) * BK, t, FLAME_WAX, i * 1.7);
      }
      const a = front(dir) && (e.state === 'inhale' || e.state === 'spit') && spriteAnchor('tallow', 'mouth', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 22 * BK, '#ffc43a', 0.45);
    },
  },
  bryony: {
    rate: 1.3,
    post(c, e, fr, dir, t, y) {
      let a = spriteAnchor('bryony', 'cap', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y + 10, (26 + (e.phase === 2 ? 8 : 0)) * BK, '#b070ff', 0.28 + 0.08 * Math.sin(t * 3));
      a = spriteAnchor('bryony', 'bulb', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 12 * BK, '#b8ff5a', 0.55 + 0.15 * Math.sin(t * 5));
      a = (e.state === 'snip' || e.state === 'windup') && spriteAnchor('bryony', 'shears', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 16 * BK, '#d8ff8a', 0.5);
    },
  },
  vigil: {
    rate: 1.25, bob: 2, bobRate: 1.5,
    post(c, e, fr, dir, t, y) {
      let a = front(dir) && spriteAnchor('vigil', 'pendulum', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 12 * BK, '#ffd060', 0.45 + 0.2 * Math.sin(t * 6));
      a = front(dir) && spriteAnchor('vigil', 'face', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, (e.phase === 2 ? 20 : 14) * BK, e.phase === 2 ? '#ffffff' : '#bfeaff', 0.35);
      a = !front(dir) && spriteAnchor('vigil', 'key', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 12 * BK, '#ffd060', 0.35);
    },
  },
  ossira: {
    rate: 1.6,
    lift: (e) => e.z || 0,
    post(c, e, fr, dir, t, y) {
      const riddle = e.state === 'riddle';
      let a = front(dir) && spriteAnchor('ossira', 'gem', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, (riddle ? 26 : 10) * BK, '#4a7aff', riddle ? 0.8 : 0.45);
      a = front(dir) && (riddle || e.phase === 2) && spriteAnchor('ossira', 'eyes', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 10 * BK, '#ffd060', 0.6);
      a = spriteAnchor('ossira', 'tail', fr, dir, SPR_AN);
      if (a) drawFlame(c, a[0], a[1] + y + 3, 5 * BK, 10 * BK, t, ['#3a6aff', '#8ab0ff', '#e8f0ff'], 3);
    },
  },
  gullet: {
    rate: 1,
    skip: (e) => !!e.hidden,
    post(c, e, fr, dir, t, y) {
      const open = e.state === 'spit' || e.state === 'bite' || e.state === 'emerge';
      let a = open && spriteAnchor('gullet', 'throat', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 22 * BK, '#c8ff4a', 0.6);
      a = front(dir) && spriteAnchor('gullet', 'eyes', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, 10 * BK, e.phase === 2 ? '#ffe14a' : '#ff6a8a', 0.4);
    },
  },
  nox: {
    bob: 6, bobRate: 1.6,
    skip: (e) => !!e.hidden,
    pre(c, e, fr, dir, t, o, y) {
      addGlow(c, 0, -60 * BK + y, (70 + (e.phase === 2 ? 20 : 0)) * BK, '#3a3a6a', 0.35);
    },
    post(c, e, fr, dir, t, y) {
      // the First Flame in its cage: dimmed from behind, bright from the front
      let a = spriteAnchor('nox', 'cage', fr, dir, SPR_AN);
      if (a) {
        const f = front(dir);
        addGlow(c, a[0], a[1] + y, (f ? 22 : 12) * BK, '#ffd060', f ? 0.6 : 0.25);
        if (f) drawFlame(c, a[0], a[1] + y + 4, 5 * BK, (10 + Math.sin(t * 8) * 1.5) * BK, t, FLAME_GOLD, 1);
      }
      a = front(dir) && spriteAnchor('nox', 'face', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, (e.state === 'eclipse' ? 24 : 12) * BK, '#ffffff', e.state === 'eclipse' ? 0.7 : 0.4);
      a = e.phase === 2 && spriteAnchor('nox', 'crown', fr, dir, SPR_AN);
      if (a) drawFlame(c, a[0], a[1] + y + 4, 7 * BK, 14 * BK, t, FLAME_PALE, 4);
    },
  },
});

export const BOSSES2 = {
  tallow: { id: 'tallow', name: 'Old Tallow', title: 'the Glutton of Wicks', boss: true, hp: 2500, r: 40, speed: 82, mass: 99, color: '#ffc860', body: '#f3e2c0', cinders: [30, 38], brain: tallowBrain, draw: drawBigFoe, quote: 'Ooh. A fresh one.' },
  bryony: { id: 'bryony', name: 'Bryony', title: 'the Gloam Gardener', boss: true, hp: 2400, r: 32, speed: 118, mass: 99, color: '#b8ff5a', body: '#4e6a4a', cinders: [36, 44], brain: bryonyBrain, draw: drawBigFoe, quote: 'Oh, a new bulb!' },
  vigil: { id: 'vigil', name: 'Vigil', title: 'the Frozen Hour', boss: true, hp: 3000, r: 30, speed: 125, mass: 99, color: '#bfeaff', body: '#203050', cinders: [50, 60], brain: vigilBrain, draw: drawBigFoe, quote: 'It is one minute to midnight.' },
  ossira: { id: 'ossira', name: 'Ossira', title: 'the Bone Sphinx', boss: true, hp: 2500, r: 36, speed: 150, mass: 99, color: '#ffd060', body: '#efe2c4', cinders: [40, 48], brain: ossiraBrain, draw: drawBigFoe, quote: 'Answer, or be sand.' },
  gullet: { id: 'gullet', name: 'Gullet', title: 'the Hungering Deep', boss: true, hp: 2600, r: 38, speed: 0, mass: 99, color: '#ff6a8a', body: '#a02040', cinders: [44, 52], brain: gulletBrain, draw: drawBigFoe, quote: 'MORE.' },
  nox: { id: 'nox', name: 'Nox', title: 'the Hunger Below the Flame', boss: true, hp: 3300, r: 34, speed: 110, mass: 99, flying: true, color: '#e8e8ff', body: '#14141c', cinders: [60, 70], brain: noxBrain, draw: drawBigFoe, quote: 'How small you are.' },
};
