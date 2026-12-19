// The three realm bosses. Same generator-brain approach as regular enemies, with multi-attack patterns and a second phase.
import { G, hooks } from './state.js';
import { TAU, clamp, lerp, rand, randInt, chance, pick, angDiff, angTo, angApproach, dist, mix } from './util.js';
import { fx, sparks, embers, smoke, shake, drawGlow, drawFlame, flashLight, flash, slowmo, hitstop, up, velAngle } from './gfx.js';
import { moveEntity, randomFloorPoint, nearestFloor, lineClear, tileAt, FLOOR } from './world.js';
import { damagePlayer, telegraph, bullet, explosion, spawnZone, later } from './combat.js';
import { spawnEnemy, wait, setState, chase, face, aP, dP, touching, SPR, SPR_AN, addGlow } from './enemies.js';
import { spriteAnchor, dirIndex } from './sprites.js';
import { audio } from './audio.js';

function eyes(c, x, y, gap, r, col) {
  c.fillStyle = col; c.beginPath(); c.arc(x - gap, y, r, 0, TAU); c.arc(x + gap, y, r, 0, TAU); c.fill();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, x, y, r * 5 + gap, col, 0.6); c.globalCompositeOperation = 'source-over';
}
const ring = (e, n, speed, dmg, off = 0, o) => { for (let i = 0; i < n; i++) bullet(e.x, e.y, off + (i / n) * TAU, speed, dmg, Object.assign({ color: e.color }, o)); };

/** Shared phase-two transition: brief invulnerable roar. */
function* enrage(e) {
  e.phase = 2;
  setState(e, 'roar'); e.untargetable = true;
  audio.sfx('bossPhase'); audio.sfx('bossRoar');
  flash(e.color, 0.4); shake(14); slowmo(0.5, 0.35);
  fx.ring(e.x, e.y, 20, 420, e.color, 0.7, 12, true);
  for (const pr of G.projectiles) if (pr.team === 'enemy') pr.dead = true;
  const p = G.player;
  const d = dist(e.x, e.y, p.x, p.y);
  if (d < 260) { const a = angTo(e.x, e.y, p.x, p.y); p.kx += Math.cos(a) * 520; p.ky += Math.sin(a) * 520; }
  if (hooks.onBossPhase) hooks.onBossPhase(e);
  let t = 1.3;
  while (t > 0) { const dt = yield; t -= dt; if (chance(dt * 30)) embers(...up(e.x + rand(-30, 30), e.y + rand(-30, 30), rand(60)), 1, e.color, { up: 120, size: 7 }); }
  e.untargetable = false;
}
const needsEnrage = (e) => e.phase === 1 && e.hp < e.maxHp * 0.5;

// ---------------------------------------------------------------------------------------------
// Realm I — Gorvak, Warden of the Vaults
// ---------------------------------------------------------------------------------------------
function* gorvakBrain(e) {
  e.phase = 1; e.z = 0;
  yield* wait(e, 1.2);
  let last = -1;
  while (true) {
    if (needsEnrage(e)) {
      yield* enrage(e);
      for (let i = 0; i < 3; i++) { const pt = randomFloorPoint(G.room, (x, y) => dist(x, y, e.x, e.y) < 220 && dist(x, y, G.player.x, G.player.y) > 100); spawnEnemy('imp', pt.x, pt.y, { delay: 0.6, minion: true }); }
      audio.sfx('summon');
    }
    setState(e, 'idle');
    let t = e.phase === 2 ? rand(0.5, 0.9) : rand(0.8, 1.3);
    while (t > 0) { const dt = yield; t -= dt; if (dP(e) > 120) chase(e, dt); else face(e, dt, 4); }
    let pickA = randInt(0, e.phase === 2 ? 3 : 2);
    if (pickA === last) pickA = (pickA + 1) % (e.phase === 2 ? 4 : 3);
    last = pickA;
    if (pickA === 0) {
      // ---- leap slams ----
      const n = e.phase === 2 ? 3 : 2;
      for (let i = 0; i < n; i++) {
        setState(e, 'windup'); yield* wait(e, 0.28);
        const p = G.player;
        const target = nearestFloor(G.room, p.x + p.vx * 0.25, p.y + p.vy * 0.25);
        audio.sfx('charge', { pitch: 0.7 });
        telegraph({ x: target.x, y: target.y, r: 122, dur: 0.95, dmg: 22 * e.dmg, src: e, color: '#ff5a2a', onFire: () => { audio.sfx('slam'); shake(12); ring(e, e.phase === 2 ? 16 : 12, 210, 10 * e.dmg, rand(TAU)); } });
        setState(e, 'leap'); e.untargetable = true;
        const sx = e.x, sy = e.y;
        let k = 0;
        while (k < 1) { const dt = yield; k += dt / 0.95; const q = Math.min(1, k); e.x = lerp(sx, target.x, q); e.y = lerp(sy, target.y, q); e.z = Math.sin(q * Math.PI) * 230; }
        e.z = 0; e.untargetable = false;
        setState(e, 'recover');
        smoke(e.x, e.y, 8, '#2a1a18', { size: 26, speed: 140 });
        yield* wait(e, i === n - 1 ? 0.9 : 0.35);
      }
    } else if (pickA === 1) {
      // ---- flail spin ----
      setState(e, 'windup');
      audio.sfx('telegraph', { pitch: 0.7 });
      telegraph({ x: e.x, y: e.y, r: 156, dur: 0.8, dmg: 20 * e.dmg, src: e, color: '#ff5a2a', onFire: () => { audio.sfx('slam', { pitch: 1.2 }); } });
      yield* wait(e, 0.8);
      setState(e, 'spin');
      const waves = e.phase === 2 ? 5 : 3;
      for (let w = 0; w < waves; w++) {
        audio.sfx('swing3', { pitch: 0.7 }); audio.sfx('enemyShoot', { pitch: 0.6 });
        fx.slash(...up(e.x, e.y, 24), w * 1.3, 150, TAU * 0.98, '#ff7a2a', 0.3, 1, 0.3);
        ring(e, 12, 190 + w * 18, 10 * e.dmg, w * 0.26 + e.anim);
        yield* wait(e, 0.34);
      }
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else if (pickA === 2) {
      // ---- bull charge ----
      setState(e, 'windup');
      e.lockAng = aP(e); e.facing = e.lockAng;
      const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len: 640, width: 74, dur: 0.85, dmg: 0, silent: true, src: e, color: '#ff5a2a' });
      audio.sfx('bossRoar', { volume: 0.6, pitch: 1.2 });
      let w = 0.85;
      while (w > 0) { const dt = yield; w -= dt; if (w > 0.3) { e.lockAng = angApproach(e.lockAng, aP(e), 1.6 * dt); e.facing = e.lockAng; tg.angle = e.lockAng; } }
      setState(e, 'charge'); audio.sfx('charge', { pitch: 0.8 });
      let t2 = 0.9, hit = false, trail = 0, crashed = false;
      while (t2 > 0) {
        const dt = yield; t2 -= dt;
        const ox = e.x, oy = e.y;
        const blocked = moveEntity(G.room, e, Math.cos(e.lockAng) * 800 * dt, Math.sin(e.lockAng) * 800 * dt);
        trail += dist(ox, oy, e.x, e.y);
        if (trail > 46) { trail = 0; spawnZone({ x: e.x, y: e.y, r: 34, dur: e.phase === 2 ? 4 : 2.6, tick: 0.4, dmg: 8 * e.dmg, team: 'enemy', color: '#ff5a1a' }); }
        if (!hit && touching(e, 8)) hit = damagePlayer(24 * e.dmg, { x: e.x, y: e.y }) || true;
        if (blocked && dist(ox, oy, e.x, e.y) < 800 * dt * 0.5) { crashed = true; break; }
      }
      if (crashed) {
        setState(e, 'dazed'); shake(12); audio.sfx('slam'); sparks(...up(e.x, e.y, 30), 16, '#ffd9a0', 380);
        ring(e, 8, 170, 9 * e.dmg, rand(TAU));
        yield* wait(e, 1.5);
      } else { setState(e, 'recover'); yield* wait(e, 0.7); }
    } else {
      // ---- eruptions (phase 2) ----
      setState(e, 'windup'); audio.sfx('bossRoar', { volume: 0.5, pitch: 1.4 });
      for (let i = 0; i < 9; i++) {
        const p = G.player;
        const pt = i % 3 === 0 ? { x: p.x, y: p.y } : randomFloorPoint(G.room, (x, y) => dist(x, y, p.x, p.y) < 230);
        telegraph({ x: pt.x, y: pt.y, r: 62, dur: 0.85, dmg: 16 * e.dmg, color: '#ff5a2a', persist: true, onFire: (t) => { explosion(t.x, t.y, 62, '#ff7a2a'); spawnZone({ x: t.x, y: t.y, r: 40, dur: 2.5, tick: 0.4, dmg: 7 * e.dmg, team: 'enemy', color: '#ff5a1a' }); } });
        yield* wait(e, 0.22);
      }
      setState(e, 'recover'); yield* wait(e, 0.8);
    }
  }
}

function drawGorvak(c, e, C, t) {
  const fl = Math.cos(e.facing) >= 0 ? 1 : -1;
  const walk = e.moving ? Math.sin(e.anim * 5) : 0;
  const z = e.z || 0;
  c.translate(0, -z - Math.abs(walk) * 3);
  if (e.state === 'dazed') c.rotate(Math.sin(t * 12) * 0.05);
  c.scale(fl, 1);
  const raise = e.state === 'windup' ? Math.min(1, e.stateT / 0.4) : 0;
  // legs
  c.fillStyle = C('#1c1418');
  c.beginPath(); c.ellipse(-13 + walk * 4, -6, 10, 8, 0, 0, TAU); c.ellipse(13 - walk * 4, -6, 10, 8, 0, 0, TAU); c.fill();
  // flail chain + ball (swings around)
  const fa = e.state === 'spin' ? t * 16 : e.state === 'charge' ? Math.PI : t * 2.2 + Math.sin(t * 1.3);
  const fr = e.state === 'spin' ? 86 : 42;
  const bx = 26 + Math.cos(fa) * fr, by = -40 + Math.sin(fa) * fr * 0.55 - raise * 20;
  c.strokeStyle = C('#8a8088'); c.lineWidth = 3; c.setLineDash([5, 4]);
  c.beginPath(); c.moveTo(28, -36); c.lineTo(bx, by); c.stroke(); c.setLineDash([]);
  c.fillStyle = C('#2a2228'); c.beginPath(); c.arc(bx, by, 13, 0, TAU); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 2; c.stroke();
  c.fillStyle = C('#8a8088');
  for (let i = 0; i < 6; i++) { const a = (i / 6) * TAU + fa; c.beginPath(); c.moveTo(bx + Math.cos(a - 0.25) * 12, by + Math.sin(a - 0.25) * 12); c.lineTo(bx + Math.cos(a) * 21, by + Math.sin(a) * 21); c.lineTo(bx + Math.cos(a + 0.25) * 12, by + Math.sin(a + 0.25) * 12); c.closePath(); c.fill(); }
  c.globalCompositeOperation = 'lighter'; drawGlow(c, bx, by, 26, '#ff5a1a', 0.5); c.globalCompositeOperation = 'source-over';
  // torso
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-22, -8); c.quadraticCurveTo(-38, -36, -27, -62); c.quadraticCurveTo(0, -74, 27, -62); c.quadraticCurveTo(38, -36, 22, -8); c.quadraticCurveTo(0, -1, -22, -8); c.closePath(); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 2.2; c.stroke();
  // furnace belly
  c.fillStyle = C('#1a0c0a'); c.beginPath(); c.ellipse(0, -32, 15, 13, 0, 0, TAU); c.fill();
  c.strokeStyle = C('#8a8088'); c.lineWidth = 2.5;
  for (let i = -2; i <= 2; i++) { c.beginPath(); c.moveTo(i * 6, -44); c.lineTo(i * 6, -20); c.stroke(); }
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, 0, -32, 26 + (e.phase === 2 ? 10 : 0), e.phase === 2 ? '#ffb347' : '#ff5a1a', 0.7 + 0.2 * Math.sin(t * 6));
  c.globalCompositeOperation = 'source-over';
  // pauldrons with spikes
  for (const s of [-1, 1]) {
    c.fillStyle = C('#5a5058'); c.beginPath(); c.arc(s * 30, -60, 14, 0, TAU); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 2; c.stroke();
    c.fillStyle = C('#c8c0c8'); c.beginPath(); c.moveTo(s * 26, -71); c.lineTo(s * 36, -88); c.lineTo(s * 37, -69); c.closePath(); c.fill();
  }
  // arms
  c.strokeStyle = C(mix(e.bodyColor, '#000000', 0.2)); c.lineWidth = 14; c.lineCap = 'round';
  c.beginPath(); c.moveTo(-30, -56); c.lineTo(-34, -28 - raise * 30); c.moveTo(30, -56); c.lineTo(28, -36 - raise * 20); c.stroke();
  c.fillStyle = C('#6a6068'); c.beginPath(); c.arc(-34, -26 - raise * 30, 10, 0, TAU); c.arc(28, -36 - raise * 20, 9, 0, TAU); c.fill();
  // cage helm with fire inside
  c.fillStyle = C('#140a0a'); c.beginPath(); c.arc(2, -76, 15, 0, TAU); c.fill();
  drawFlame(c, 2, -66, 16, 26 + (e.phase === 2 ? 10 : 0), t, [C('#ff5a1a'), C('#ffb347'), C('#fff3c4')], 2);
  c.strokeStyle = C('#8a8088'); c.lineWidth = 2.6;
  c.beginPath(); c.arc(2, -76, 15, 0, TAU); c.stroke();
  for (let i = -1; i <= 1; i++) { c.beginPath(); c.moveTo(2 + i * 8, -89); c.lineTo(2 + i * 8, -63); c.stroke(); }
  c.beginPath(); c.moveTo(-13, -76); c.lineTo(17, -76); c.stroke();
  eyes(c, 5, -79, 5, 2.4, C('#fff3c4'));
  // keys
  c.strokeStyle = C('#e8c27a'); c.lineWidth = 1.6; c.beginPath(); c.arc(-14, -12, 4, 0, TAU); c.moveTo(-14, -8); c.lineTo(-14, 0); c.stroke();
}

// ---------------------------------------------------------------------------------------------
// Realm II — Seraphine, the Hollow Cantor
// ---------------------------------------------------------------------------------------------
function* blink(e, far = 230) {
  const p = G.player;
  const pt = randomFloorPoint(G.room, (x, y) => { const d = dist(x, y, p.x, p.y); return d > far && d < 420; });
  fx.ring(...up(e.x, e.y, 30), 46, 4, e.color, 0.25, 5); smoke(...up(e.x, e.y, 30), 6, '#062028', { size: 20 });
  setState(e, 'gone'); e.untargetable = true; audio.sfx('teleport', { pitch: 0.8 });
  yield* wait(e, 0.3);
  e.x = pt.x; e.y = pt.y; e.untargetable = false;
  fx.ring(...up(e.x, e.y, 30), 4, 52, e.color, 0.3, 5); flashLight(e.x, e.y, 220, e.color, 0.3);
  setState(e, 'idle');
}
function* seraphineBrain(e) {
  e.phase = 1;
  yield* wait(e, 1.2);
  let n = 0;
  while (true) {
    if (needsEnrage(e)) {
      yield* enrage(e);
      for (let i = 0; i < 2; i++) { const pt = randomFloorPoint(G.room, (x, y) => dist(x, y, G.player.x, G.player.y) > 200); spawnEnemy('cantor', pt.x, pt.y, { delay: 0.7, minion: true }); }
      audio.sfx('summon');
    }
    yield* blink(e);
    setState(e, 'idle');
    yield* wait(e, e.phase === 2 ? 0.35 : 0.6);
    const k = n++ % 4;
    setState(e, 'windup'); audio.sfx('telegraph', { pitch: 1.2 });
    yield* wait(e, 0.55);
    setState(e, 'cast');
    if (k === 0) {
      // spiral
      const arms = e.phase === 2 ? 4 : 3;
      let a = rand(TAU);
      const dir = chance(0.5) ? 1 : -1;
      for (let i = 0; i < (e.phase === 2 ? 34 : 26); i++) {
        for (let j = 0; j < arms; j++) bullet(e.x, e.y, a + (j / arms) * TAU, 185, 9 * e.dmg, { color: e.color });
        a += 0.21 * dir;
        if (i % 3 === 0) audio.sfx('enemyShoot', { volume: 0.4, pitch: 1.1 + (i % 6) * 0.05 });
        yield* wait(e, 0.085);
      }
    } else if (k === 1) {
      // rings with a gap to slip through
      const rings = e.phase === 2 ? 4 : 3;
      for (let r = 0; r < rings; r++) {
        const N = 22, gap = aP(e) + rand(-0.9, 0.9);
        audio.sfx('enemyShoot', { pitch: 0.7 });
        for (let i = 0; i < N; i++) {
          const a = (i / N) * TAU;
          if (Math.abs(angDiff(a, gap)) < 0.42) continue;
          bullet(e.x, e.y, a, 165, 9 * e.dmg, { color: e.color });
        }
        yield* wait(e, 0.62);
      }
    } else if (k === 2) {
      // drowning pillars: beams across the arena
      const p = G.player;
      const vertical = chance(0.5);
      const lanes = e.phase === 2 ? 4 : 3;
      for (let i = 0; i < lanes; i++) {
        const off = (i - (lanes - 1) / 2) * 120 + rand(-20, 20);
        const room = G.room;
        audio.sfx('telegraph', { pitch: 0.9 });
        if (vertical) telegraph({ shape: 'line', x: p.x + off, y: room.y0 - 20, angle: Math.PI / 2, len: room.y1 - room.y0 + 40, width: 66, dur: 0.95, dmg: 20 * e.dmg, color: e.color, persist: true, onFire: () => audio.sfx('beam', { volume: 0.6 }) });
        else telegraph({ shape: 'line', x: room.x0 - 20, y: p.y + off, angle: 0, len: room.x1 - room.x0 + 40, width: 66, dur: 0.95, dmg: 20 * e.dmg, color: e.color, persist: true, onFire: () => audio.sfx('beam', { volume: 0.6 }) });
        yield* wait(e, 0.3);
      }
      yield* wait(e, 0.8);
    } else {
      // dirge: homing notes
      const cnt = e.phase === 2 ? 7 : 5;
      for (let i = 0; i < cnt; i++) {
        audio.sfx('enemyShoot', { pitch: 0.5 + i * 0.08 });
        bullet(e.x, e.y, aP(e) + (i - (cnt - 1) / 2) * 0.5, 130, 10 * e.dmg, { color: '#d0fff6', homing: 2.1, homeFor: 3.4, r: 9, life: 5.5 });
        yield* wait(e, 0.16);
      }
      yield* wait(e, 0.5);
    }
    setState(e, 'recover');
    yield* wait(e, e.phase === 2 ? 0.9 : 1.3);
  }
}

function drawSeraphine(c, e, C, t) {
  if (e.state === 'gone') return;
  const bob = Math.sin(e.anim * 2) * 5;
  const cast = e.state === 'windup' ? Math.min(1, e.stateT / 0.4) : e.state === 'cast' ? 1 : 0;
  c.translate(0, -18 + bob);
  // spiked halo behind
  c.save(); c.translate(0, -62); c.rotate(t * 0.5);
  c.strokeStyle = C(e.color); c.lineWidth = 2.2; c.globalAlpha = 0.85;
  c.beginPath(); c.arc(0, 0, 30, 0, TAU); c.stroke();
  for (let i = 0; i < 12; i++) { const a = (i / 12) * TAU; c.beginPath(); c.moveTo(Math.cos(a) * 30, Math.sin(a) * 30); c.lineTo(Math.cos(a) * (40 + (i % 2) * 8 + cast * 6), Math.sin(a) * (40 + (i % 2) * 8 + cast * 6)); c.stroke(); }
  c.restore(); c.globalAlpha = 1;
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, -52, 60 + cast * 24, e.color, 0.25 + cast * 0.35); c.globalCompositeOperation = 'source-over';
  // robe
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-15, -56);
  c.quadraticCurveTo(-26, -20, -18 + Math.sin(t * 2.4) * 3, 14); c.lineTo(-9, 2); c.lineTo(-3, 18 + Math.sin(t * 3) * 3); c.lineTo(4, 3); c.lineTo(11, 16 + Math.sin(t * 2.7) * 3); c.lineTo(17 + Math.sin(t * 2.1) * 3, 4);
  c.quadraticCurveTo(26, -20, 15, -56); c.closePath(); c.fill();
  c.strokeStyle = C('#0b0710'); c.lineWidth = 2; c.stroke();
  c.strokeStyle = C(e.color); c.lineWidth = 1.6;
  c.beginPath(); c.moveTo(0, -54); c.lineTo(0, -4); c.moveTo(-12, -20); c.quadraticCurveTo(0, -14, 12, -20); c.moveTo(-15, -2); c.quadraticCurveTo(0, 5, 15, -2); c.stroke();
  // four arms
  c.lineCap = 'round';
  for (const [s, lift, len] of [[-1, 0, 30], [1, 0, 30], [-1, 1, 26], [1, 1, 26]]) {
    const a = (lift ? -0.5 : 0.35) - cast * (lift ? 0.6 : 0.9) + Math.sin(t * 2 + s + lift) * 0.08;
    const sx = s * 14, sy = -50 + lift * -2;
    const ex = sx + s * Math.cos(a) * len, ey = sy + Math.sin(a) * len;
    c.strokeStyle = C(mix(e.bodyColor, '#000000', 0.15)); c.lineWidth = 6;
    c.beginPath(); c.moveTo(sx, sy); c.lineTo(ex, ey); c.stroke();
    c.fillStyle = C('#d0f4f0'); c.beginPath(); c.arc(ex, ey, 3.4, 0, TAU); c.fill();
    if (cast > 0.5) { c.globalCompositeOperation = 'lighter'; drawGlow(c, ex, ey, 12, e.color, 0.8); c.globalCompositeOperation = 'source-over'; }
  }
  // hollow hood: a ring of light where a face should be
  c.fillStyle = C(mix(e.bodyColor, '#000000', 0.25));
  c.beginPath(); c.moveTo(-14, -52); c.quadraticCurveTo(-17, -76, 0, -84); c.quadraticCurveTo(17, -76, 14, -52); c.quadraticCurveTo(0, -46, -14, -52); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 2; c.stroke();
  c.fillStyle = C('#020608'); c.beginPath(); c.ellipse(0, -63, 9, 10, 0, 0, TAU); c.fill();
  c.strokeStyle = C(e.phase === 2 ? '#ffffff' : e.color); c.lineWidth = 2.2; c.beginPath(); c.arc(0, -63, 4.5 + cast * 1.5, 0, TAU); c.stroke();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, -63, 16, e.color, 0.8); c.globalCompositeOperation = 'source-over';
}

// ---------------------------------------------------------------------------------------------
// Realm III — Azhkar, the Ashen King
// ---------------------------------------------------------------------------------------------
function* dashSlash(e, tele, len = 300) {
  const p = G.player;
  const pt = randomFloorPoint(G.room, (x, y) => { const d = dist(x, y, p.x, p.y); return d > 150 && d < 240 && lineClear(G.room, x, y, p.x, p.y, true); });
  fx.ring(...up(e.x, e.y, 26), 40, 4, e.color, 0.2, 5); smoke(...up(e.x, e.y, 20), 5, '#120818', { size: 18 });
  e.x = pt.x; e.y = pt.y; audio.sfx('teleport', { pitch: 1.1 });
  fx.ring(...up(e.x, e.y, 26), 4, 44, e.color, 0.25, 5);
  setState(e, 'windup');
  e.lockAng = aP(e); e.facing = e.lockAng;
  const tg = telegraph({ shape: 'line', x: e.x, y: e.y, angle: e.lockAng, len, width: 50, dur: tele, dmg: 0, silent: true, src: e, color: '#c060ff' });
  let w = tele;
  while (w > 0) { const dt = yield; w -= dt; if (w > 0.16) { e.lockAng = aP(e); e.facing = e.lockAng; tg.angle = e.lockAng; } }
  setState(e, 'slash');
  audio.sfx('swing3', { pitch: 1.1 });
  fx.thrust(...up(e.x, e.y, 20), e.lockAng, len, '#c060ff', 0.28, 30);
  let t = 0.24, hit = false;
  while (t > 0) {
    const dt = yield; t -= dt;
    moveEntity(G.room, e, Math.cos(e.lockAng) * (len / 0.24) * dt, Math.sin(e.lockAng) * (len / 0.24) * dt);
    if (!hit && touching(e, 14)) hit = damagePlayer(22 * e.dmg, { x: e.x, y: e.y }) || true;
  }
}
function swordWave(e, ang, speed = 400) {
  bullet(e.x + Math.cos(ang) * 30, e.y + Math.sin(ang) * 30, ang, speed, 14 * e.dmg, {
    color: '#c060ff', r: 16, life: 3,
    draw(c, pr) {
      const a = velAngle(pr.vx, pr.vy);
      c.globalCompositeOperation = 'lighter';
      drawGlow(c, pr.x, pr.y, 40, '#c060ff', 0.6);
      c.save(); c.translate(pr.x, pr.y); c.rotate(a);
      c.fillStyle = '#c060ff'; c.globalAlpha = 0.75;
      c.beginPath(); c.moveTo(4, -26); c.quadraticCurveTo(26, 0, 4, 26); c.quadraticCurveTo(12, 0, 4, -26); c.fill();
      c.globalAlpha = 1; c.fillStyle = '#fff';
      c.beginPath(); c.moveTo(8, -19); c.quadraticCurveTo(23, 0, 8, 19); c.quadraticCurveTo(18, 0, 8, -19); c.fill();
      c.restore(); c.globalCompositeOperation = 'source-over';
    },
  });
}
function* azhkarBrain(e) {
  e.phase = 1;
  yield* wait(e, 1.4);
  let n = 0;
  while (true) {
    if (needsEnrage(e)) {
      yield* enrage(e);
      const pt = randomFloorPoint(G.room, (x, y) => dist(x, y, G.player.x, G.player.y) > 220);
      spawnEnemy('seer', pt.x, pt.y, { delay: 0.8, minion: true });
      const pt2 = randomFloorPoint(G.room, (x, y) => dist(x, y, G.player.x, G.player.y) > 220);
      spawnEnemy('priest', pt2.x, pt2.y, { delay: 0.8, minion: true });
    }
    setState(e, 'idle');
    let t = e.phase === 2 ? rand(0.35, 0.6) : rand(0.6, 1.0);
    while (t > 0) { const dt = yield; t -= dt; if (dP(e) > 170) chase(e, dt); else face(e, dt, 6); }
    const k = n++ % 4;
    if (k === 0) {
      const reps = e.phase === 2 ? 5 : 3;
      for (let i = 0; i < reps; i++) { yield* dashSlash(e, i === 0 ? 0.55 : (e.phase === 2 ? 0.34 : 0.42)); yield* wait(e, 0.08); }
      setState(e, 'windup'); yield* wait(e, 0.3);
      const a = aP(e); audio.sfx('swing3');
      for (let i = -2; i <= 2; i++) swordWave(e, a + i * 0.3, 360);
      setState(e, 'recover'); yield* wait(e, 1.25);
    } else if (k === 1) {
      const reps = e.phase === 2 ? 6 : 4;
      for (let i = 0; i < reps; i++) {
        setState(e, 'windup'); face(e, 1, 99);
        yield* wait(e, 0.3);
        setState(e, 'slash'); audio.sfx('swing2', { pitch: 0.9 });
        const p = G.player;
        const lead = Math.atan2(p.y + p.vy * 0.3 - e.y, p.x + p.vx * 0.3 - e.x);
        swordWave(e, lead, 440);
        if (e.phase === 2) { swordWave(e, lead + 0.5, 380); swordWave(e, lead - 0.5, 380); }
        fx.slash(...up(e.x, e.y, 22), lead, 70, 2.4, '#c060ff', 0.2, i % 2 ? 1 : -1);
        yield* wait(e, 0.24);
      }
      setState(e, 'recover'); yield* wait(e, 1.0);
    } else if (k === 2) {
      // meteor rain
      setState(e, 'channel'); audio.sfx('bossRoar', { volume: 0.5, pitch: 1.5 });
      const cnt = e.phase === 2 ? 16 : 11;
      for (let i = 0; i < cnt; i++) {
        const p = G.player;
        const pt = i % 3 === 0 ? { x: p.x + p.vx * 0.3, y: p.y + p.vy * 0.3 } : randomFloorPoint(G.room, (x, y) => dist(x, y, p.x, p.y) < 280);
        telegraph({ x: pt.x, y: pt.y, r: 68, dur: 0.9, dmg: 20 * e.dmg, color: '#c060ff', persist: true, onFire: (tt) => { explosion(tt.x, tt.y, 68, '#c060ff'); fx.beam(tt.x, tt.y, tt.x, tt.y, '#e8c0ff', 0.2, 14, 420); } });
        yield* wait(e, 0.2);
      }
      setState(e, 'recover'); yield* wait(e, 0.9);
    } else {
      // crown of flames: rotating arms while he channels (a big damage window)
      const c0 = nearestFloor(G.room, G.room.cx, G.room.cy);
      fx.ring(...up(e.x, e.y, 26), 40, 4, e.color, 0.2, 5);
      e.x = c0.x; e.y = c0.y; audio.sfx('teleport');
      setState(e, 'channel'); audio.sfx('telegraph', { pitch: 0.6 });
      yield* wait(e, 0.6);
      let a = rand(TAU);
      const arms = e.phase === 2 ? 5 : 4, shots = e.phase === 2 ? 30 : 24;
      for (let i = 0; i < shots; i++) {
        for (let j = 0; j < arms; j++) bullet(e.x, e.y, a + (j / arms) * TAU, 200, 10 * e.dmg, { color: i % 2 ? '#f0c860' : '#c060ff', turn: 0.35 });
        a += 0.16;
        if (i % 3 === 0) audio.sfx('enemyShoot', { volume: 0.45, pitch: 0.9 });
        yield* wait(e, 0.1);
      }
      setState(e, 'recover'); yield* wait(e, 1.3);
    }
  }
}

function drawAzhkar(c, e, C, t) {
  const fl = Math.cos(e.facing) >= 0 ? 1 : -1;
  const walk = e.moving ? Math.sin(e.anim * 9) : 0;
  const chan = e.state === 'channel';
  const p2 = e.phase === 2;
  c.translate(0, -Math.abs(walk) * 2 - (chan ? 8 + Math.sin(t * 4) * 3 : 0));
  // flame wings in phase two
  if (p2) {
    for (const s of [-1, 1]) {
      c.save(); c.translate(s * 12, -44); c.rotate(s * (0.9 + Math.sin(t * 3) * 0.12)); c.globalAlpha = 0.85;
      drawFlame(c, 0, 0, 24, 62 + Math.sin(t * 7 + s) * 6, t, [C('#6a2ad0'), C('#c060ff'), C('#ffffff')], s * 3);
      c.restore();
    }
    c.globalAlpha = 1;
  }
  c.scale(fl, 1);
  // cape
  c.fillStyle = C('#2a0f4a');
  c.beginPath(); c.moveTo(-10, -54); c.quadraticCurveTo(-30, -24, -24 + Math.sin(t * 4) * 3, 2); c.lineTo(-14, -6); c.lineTo(-8, 4); c.lineTo(-2, -6); c.lineTo(6, 2); c.quadraticCurveTo(10, -26, 8, -54); c.closePath(); c.fill();
  c.strokeStyle = C('#f0c860'); c.lineWidth = 1.4; c.stroke();
  // legs
  c.fillStyle = C('#0b0710'); c.beginPath(); c.ellipse(-6 + walk * 4, -4, 5.5, 5.5, 0, 0, TAU); c.ellipse(6 - walk * 4, -4, 5.5, 5.5, 0, 0, TAU); c.fill();
  // armoured body
  c.fillStyle = C(e.bodyColor);
  c.beginPath(); c.moveTo(-11, -8); c.lineTo(-15, -52); c.lineTo(15, -52); c.lineTo(11, -8); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 2; c.stroke();
  c.strokeStyle = C('#f0c860'); c.lineWidth = 1.8;
  c.beginPath(); c.moveTo(-13, -28); c.lineTo(13, -28); c.moveTo(0, -52); c.lineTo(0, -28); c.moveTo(-8, -18); c.lineTo(0, -10); c.lineTo(8, -18); c.stroke();
  c.fillStyle = C(e.color); c.beginPath(); c.moveTo(0, -46); c.lineTo(4, -40); c.lineTo(0, -34); c.lineTo(-4, -40); c.closePath(); c.fill();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, 0, -40, 16, e.color, 0.6 + 0.2 * Math.sin(t * 5)); c.globalCompositeOperation = 'source-over';
  // pauldrons
  c.fillStyle = C('#3a2a4c');
  for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * 9, -56); c.lineTo(s * 25, -58); c.lineTo(s * 21, -44); c.lineTo(s * 11, -46); c.closePath(); c.fill(); c.strokeStyle = C('#f0c860'); c.lineWidth = 1.4; c.stroke(); }
  // head + crown
  c.fillStyle = C('#15101c'); c.beginPath(); c.moveTo(-8, -54); c.quadraticCurveTo(-10, -70, 0, -72); c.quadraticCurveTo(10, -70, 8, -54); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.8; c.stroke();
  c.fillStyle = C('#f0c860');
  c.beginPath(); c.moveTo(-10, -67); c.lineTo(-11, -80); c.lineTo(-5, -72); c.lineTo(0, -85); c.lineTo(5, -72); c.lineTo(11, -80); c.lineTo(10, -67); c.closePath(); c.fill(); c.strokeStyle = C('#0b0710'); c.lineWidth = 1.2; c.stroke();
  drawFlame(c, 0, -80, 9, 15 + (p2 ? 8 : 0), t, [C('#6a2ad0'), C('#c060ff'), C('#ffffff')], 5);
  eyes(c, 2.5, -62, 3.6, 1.8, C(p2 ? '#ffffff' : e.color));
  // greatsword
  const ang = e.state === 'windup' ? -2.4 : e.state === 'slash' ? 0.35 : chan ? -1.57 : e.state === 'recover' ? 1.7 : -0.8;
  c.save(); c.translate(14, -34); c.rotate(ang);
  c.fillStyle = C('#3a2a22'); c.fillRect(-10, -2.2, 12, 4.4);
  c.fillStyle = C('#f0c860'); c.fillRect(1, -9, 3.5, 18);
  c.fillStyle = C('#241a30'); c.beginPath(); c.moveTo(4, -5.5); c.lineTo(48, -4.5); c.lineTo(58, 0); c.lineTo(48, 4.5); c.lineTo(4, 5.5); c.closePath(); c.fill();
  c.fillStyle = C('#d8ccf0'); c.beginPath(); c.moveTo(4, -5.5); c.lineTo(48, -4.5); c.lineTo(58, 0); c.lineTo(4, 0); c.closePath(); c.fill();
  c.globalCompositeOperation = 'lighter'; c.strokeStyle = e.color; c.lineWidth = 2.4;
  c.beginPath(); c.moveTo(5, 5); c.lineTo(48, 4.2); c.lineTo(58, 0); c.stroke();
  drawGlow(c, 34, 0, 24, e.color, 0.45);
  c.restore(); c.globalCompositeOperation = 'source-over';
}

// ---------------------------------------------------------------------------------------------
// How the rendered boss sprites are presented (see SPR in enemies.js).
// ---------------------------------------------------------------------------------------------
// the boss sheets were rendered 1.2x larger than the rest of the cast: overlay sizes follow
const BK = 1.2;
SPR.gorvak = {
  rate: 0.8,
  lift: (e) => e.z || 0,
  // the flail whirl: one braced pose, spun through all eight facings
  dir: (e, t) => (e.state === 'spin' ? Math.floor(t * 16 / (Math.PI / 4)) & 7 : (e.sprDir = dirIndex(e.facing, e.sprDir))),
  pre(c, e, fr, dir, t) { if (e.state === 'dazed') c.rotate(Math.sin(t * 12) * 0.05); },
  post(c, e, fr, dir, t, y) {
    const p2 = e.phase === 2, back = dir >= 5;
    let a = spriteAnchor('gorvak', 'core', fr, dir, SPR_AN);
    if (a && !back) addGlow(c, a[0], a[1] + y, (24 + (p2 ? 10 : 0)) * BK, p2 ? '#ffb347' : '#ff5a1a', 0.4 + 0.18 * Math.sin(t * 6));
    a = spriteAnchor('gorvak', 'flail', fr, dir, SPR_AN);
    if (a) addGlow(c, a[0], a[1] + y, 22 * BK, '#ff5a1a', 0.4);
    a = spriteAnchor('gorvak', 'flame', fr, dir, SPR_AN);
    if (a && e.state !== 'dazed') drawFlame(c, a[0], a[1] + y + 6, 17 * BK, (27 + (p2 ? 11 : 0)) * BK, t, FLAME_HOT, 2);
  },
};
const FLAME_HOT = ['#ff5a1a', '#ffb347', '#fff3c4'], FLAME_ASH = ['#6a2ad0', '#c060ff', '#ffffff'];
SPR.azhkar = {
  rate: 1.8,
  lift: (e) => (e.state === 'channel' ? 2 + Math.sin(G.time * 4) * 3 : 0),
  pre(c, e, fr, dir, t, o, y) {
    if (e.phase !== 2) return;          // wings of ash-fire in the second phase
    const a = spriteAnchor('azhkar', 'back', fr, dir, SPR_AN);
    if (!a) return;
    const ax = a[0], ay = a[1] + y;
    for (const s of [-1, 1]) {
      c.save(); c.translate(ax + s * 10 * BK, ay); c.rotate(s * (0.9 + Math.sin(t * 3) * 0.12)); c.globalAlpha = 0.85;
      drawFlame(c, 0, 0, 24 * BK, (62 + Math.sin(t * 7 + s) * 6) * BK, t, FLAME_ASH, s * 3);
      c.restore();
    }
  },
  post(c, e, fr, dir, t, y) {
    const p2 = e.phase === 2, back = dir >= 5;
    let a = spriteAnchor('azhkar', 'crown', fr, dir, SPR_AN);
    if (a) drawFlame(c, a[0], a[1] + y + 3, 9 * BK, (15 + (p2 ? 8 : 0)) * BK, t, FLAME_ASH, 5);
    a = spriteAnchor('azhkar', 'core', fr, dir, SPR_AN);
    if (a && !back) addGlow(c, a[0], a[1] + y, 15 * BK, e.color, 0.4 + 0.2 * Math.sin(t * 5));
    a = spriteAnchor('azhkar', 'blade', fr, dir, SPR_AN);
    if (a) addGlow(c, a[0], a[1] + y, 22 * BK, e.color, 0.32);
    a = p2 && !back && spriteAnchor('azhkar', 'eyes', fr, dir, SPR_AN);
    if (a) addGlow(c, a[0], a[1] + y, 8 * BK, '#ffffff', 0.85);
  },
};
const castK = (e) => (e.state === 'windup' ? Math.min(1, e.stateT / 0.4) : e.state === 'cast' ? 1 : 0);
SPR.seraphine = {
  bob: 5, bobRate: 2,
  skip: (e) => e.state === 'gone',
  frame: (e, t) => (e.state === 'cast' ? (Math.floor(t * 4) & 1 ? 'cast1' : 'cast0') : ({ windup: 'windup', recover: 'recover', roar: 'roar' })[e.state] || 'idle'),
  pre(c, e, fr, dir, t, o, y) {
    const k = castK(e);
    addGlow(c, 0, -52 * BK + y, (62 + k * 20) * BK, e.color, 0.18 + k * 0.2);
  },
  post(c, e, fr, dir, t, y) {
    const k = castK(e);
    if (k > 0.5) for (const h of ['handUL', 'handUR', 'handLL', 'handLR']) { const a = spriteAnchor('seraphine', h, fr, dir, SPR_AN); if (a) addGlow(c, a[0], a[1] + y, 10 * BK, e.color, 0.45); }
    if (e.phase === 2) {      // her face-ring burns white in the second phase; from behind, the rose window's heart does
      const back = dir >= 5, a = spriteAnchor('seraphine', back ? 'halo' : 'face', fr, dir, SPR_AN);
      if (a) addGlow(c, a[0], a[1] + y, (back ? 15 : 11) * BK + Math.sin(t * 7) * 2 * BK, '#ffffff', back ? 0.4 : 0.5);
    }
  },
};

// ---------------------------------------------------------------------------------------------
export const BOSSES = {
  gorvak: { id: 'gorvak', name: 'Gorvak', title: 'Warden of the Vaults', boss: true, hp: 2300, r: 37, speed: 105, mass: 99, color: '#ff7a2a', body: '#4a4048', cinders: [28, 34], brain: gorvakBrain, draw: drawGorvak, quote: 'No flame leaves my keeping.' },
  seraphine: { id: 'seraphine', name: 'Seraphine', title: 'the Hollow Cantor', boss: true, hp: 2250, r: 31, speed: 0, mass: 99, flying: true, color: '#5cf0d8', body: '#14424e', cinders: [34, 42], brain: seraphineBrain, draw: drawSeraphine, quote: 'Sing with us. Sink with us.' },
  azhkar: { id: 'azhkar', name: 'Azhkar', title: 'the Ashen King', boss: true, hp: 2900, r: 29, speed: 150, mass: 99, color: '#c060ff', body: '#1c1428', cinders: [50, 60], brain: azhkarBrain, draw: drawAzhkar, quote: 'Kneel, little candle. Every light is mine.' },
};

export function spawnBoss(id, x, y) {
  const e = spawnEnemy(BOSSES[id], x, y, { delay: 1.0 });
  e.phase = 1; e.title = BOSSES[id].title; e.quote = BOSSES[id].quote;
  G.boss = e;
  return e;
}
