// Boot, main loop and the frame renderer.
import { SPRITES } from './spritedata.js';
import { LAZY_SHEETS } from './circles.js';
import { G, hooks } from './state.js';
import { clamp, damp, rand, lerp, shade } from './util.js';
import {
  initGfx, ctx, canvas, applyCamera, applyGround, applyBillboard, viewBounds, setMaxDpr, getMaxDpr,
  updateParticles, drawParticles, updateEffects, drawEffects, updateTexts, drawTexts,
  beginLights, updateTempLights, renderLighting, renderPost, light, particle, P_GLOW, resetTransform, worldToScreen,
  isoX, isoY, isoAngle, up, PROJ_LIFT, ISO_Z, shadow,
} from './gfx.js';
import { NORTH_WALL_H, drawAbyss, drawFloor, drawHazards, addRoomLights, drawProp, drawDoor, drawDoorGlow, loadEnv } from './world.js';
import { loadMeta } from './meta.js';
import { initInput, pollInput, input } from './input.js';
import { updatePlayer, drawPlayer, recalcStats } from './player.js';
import { updateEnemies, drawEnemy, drawEnemyBar } from './enemies.js';
import {
  updateProjectiles, drawProjectile, updateTelegraphs, drawTelegraphs, updateZones, drawZones,
  updatePickups, drawPickup, updateDelayed, tickCombatTimers,
} from './combat.js';
import { enterHub, updateRun, updateTransition } from './run.js';
import { ambient, updateAmbient, drawAmbientBubbles } from './ambient.js';
import { drawPromptRing, drawAlert } from './props.js';
import { ui } from './ui.js';
import { initLayout } from './layout.js';
import { initStage } from './screen.js';
import { audio } from './audio.js';
import { updateGore, flushGore, drawGoreDrops, drawGhosts, drawGib, goreLights, drawScreenGore, gibs } from './gore.js';
import * as boonsMod from './boons.js';
import * as combatMod from './combat.js';
import * as enemiesMod from './enemies.js';
import * as bossesMod from './bosses.js';
import * as spritesMod from './sprites.js';
import { TWISTS } from './twists.js';
import { touchRun } from './runsave.js';

let started = false;
let lastT = 0;
let moteT = 0;
let fpsAvg = 16.7, slowT = 0, fastT = 0;
const perf = { ms: 0, fps: 60 };

// ------------------------------------------------------------------------------------------------ boot
function boot() {
  loadMeta();
  const spritesReady = Promise.all([spritesMod.loadSprites(Object.keys(SPRITES).filter((id) => !LAZY_SHEETS.has(id))), loadEnv()]);
  initStage();
  initGfx(document.getElementById('game'));
  initInput();          // must register its key listener before the UI's (Escape ordering)
  ui.init();
  initLayout();
  applyQuality();
  hooks.onQuality = applyQuality;
  hooks.onMetaChange = () => { if (!G.run) recalcStats(true); audio.setMusicVolume(G.meta.settings.music); audio.setSfxVolume(G.meta.settings.sfx); ui.updateHud(); };

  // The hearth renders behind the title screen.
  enterHub('title');
  ui.showHud(false);
  G.uiOpen = true;

  ui.title((cont) => {
    started = true;
    if (!(cont && hooks.resumeRun())) enterHub('boot');
    else ui.showHud(true);
    audio.sfx('boonGet', { volume: 0.6 });
  }, () => {
    audio.init();
    audio.setMusicVolume(G.meta.settings.music);
    audio.setSfxVolume(G.meta.settings.sfx);
    audio.resume();
  }, spritesReady);

  window.addEventListener('pagehide', touchRun);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) touchRun();
    if (document.hidden) {
      audio.suspend();
      if (started && G.run && !G.uiOpen && !G.player.dead) ui.pause();
    } else { audio.resume(); lastT = 0; }
  });
  window.addEventListener('blur', () => { if (started && G.run && !G.uiOpen && G.player && !G.player.dead && input.touch) ui.pause(); });

  window.__game = { G, ui, audio, hooks, input, boons: boonsMod, combat: combatMod, enemies: enemiesMod, bosses: bossesMod, sprites: spritesMod, perf,
    // balance tests: advance the game by fixed ticks without drawing (set G.debug.sim so the frame loop stands aside)
    tick(dt, n = 1) { for (let i = 0; i < n; i++) { G.real += dt; step(dt); updateTransition(dt); ui.frame(); } } };
  requestAnimationFrame(frame);
}

function applyQuality() {
  const q = G.meta.settings.quality;
  setMaxDpr(q === 'low' ? 1 : q === 'high' ? 2.5 : 2);
  slowT = fastT = 0;
}

// ------------------------------------------------------------------------------------------------ loop
function frame(now) {
  requestAnimationFrame(frame);
  const t0 = performance.now();
  if (!lastT) lastT = now;
  const rawDt = (now - lastT) / 1000;
  lastT = now;
  if (document.hidden || G.debug.sim) return;
  const realDt = Math.min(0.05, Math.max(0, rawDt));
  G.real += realDt;

  // adaptive resolution: only in 'auto', and only ever steps down
  if (started && rawDt < 0.25) {
    fpsAvg = lerp(fpsAvg, rawDt * 1000, 0.05);
    if (G.meta.settings.quality === 'auto') {
      if (fpsAvg > 27) { slowT += realDt; if (slowT > 2.5 && getMaxDpr() > 1) { setMaxDpr(Math.max(1, getMaxDpr() - 0.5)); slowT = 0; fpsAvg = 16.7; } } else slowT = 0;
    }
  }

  if (input.pause) { input.pause = false; if (started && !G.uiOpen && !G.trans) ui.pause(); }

  const steps = G.debug.speed || 1;
  let dt = 0;
  for (let i = 0; i < steps; i++) dt = step(realDt);
  updateCamera(realDt, dt);
  G.flash = Math.max(0, G.flash - realDt * 2.6);
  const fade = updateTransition(realDt);

  if (G.room && G.player) render(fade);
  ui.frame();
  perf.ms = lerp(perf.ms, performance.now() - t0, 0.05);
  perf.fps = 1000 / fpsAvg;
}

/** Advance the simulation by one tick. Returns the scaled dt that was applied. */
function step(realDt) {
  let dt = realDt;
  if (G.paused) dt = 0;
  else if (G.hitstop > 0) { G.hitstop -= realDt; dt = 0; }
  else if (G.slowmo > 0) { G.slowmo -= realDt; dt *= G.slowScale || 0.25; }
  G.dt = dt;
  if (dt > 0 && G.room && G.player) {
    G.time += dt;
    pollInput(realDt);
    if (hooks.bot) hooks.bot(dt);
    updatePlayer(dt);
    updateEnemies(dt);
    updateProjectiles(dt);
    updateTelegraphs(dt);
    updateZones(dt);
    updatePickups(dt);
    updateDelayed(dt);
    tickCombatTimers(dt);
    updateRun(dt);
    updateAmbient(dt);
    updateParticles(dt);
    updateGore(dt);
    updateEffects(dt);
    updateTexts(dt);
    updateTempLights(dt);
    spawnMotes(dt);
  } else if (!G.paused && G.hitstop > 0) {
    pollInput(realDt);       // keep buffering presses during hit-stop
  }
  return dt;
}

function updateCamera(realDt, dt) {
  const room = G.room, p = G.player, cam = G.cam;
  if (!room || !p) return;
  const s = G.view.zoom * cam.zoomMul;
  const vw = G.view.w / s, vh = G.view.h / s;
  const portrait = G.view.h > G.view.w;
  // everything here is in screen space: the room is a diamond, wider than it is tall
  let tx = isoX(p.x, p.y), ty = isoY(p.x, p.y) - 18;
  if (p.moving && !p.dead) { const a = isoAngle(p.moveAng); tx += Math.cos(a) * 24; ty += Math.sin(a) * 14; }
  const boss = G.boss && !G.boss.dead ? G.boss : null;
  if (boss) { tx = lerp(tx, isoX(boss.x, boss.y), 0.22); ty = lerp(ty, isoY(boss.x, boss.y), 0.22); }
  if (!started) { tx = isoX(room.cx, room.cy) + Math.sin(G.real * 0.25) * 30; ty = isoY(room.cx, room.cy) - 30; }
  // keep the hero above the thumbs in portrait
  if (portrait) ty += vh * 0.06;
  // clamp to the room (with margins for the far walls and the abyss rim)
  const R = room.iso, mx = 70, top = R.y0 - NORTH_WALL_H * ISO_Z - 46, bot = R.y1 + (portrait ? vh * 0.26 : 80);
  const lo = R.x0 - mx + vw / 2, hi = R.x1 + mx - vw / 2;
  tx = lo > hi ? lerp((R.x0 + R.x1) / 2, tx, 0.25) : clamp(tx, lo, hi);
  const loY = top + vh / 2, hiY = bot - vh / 2;
  ty = loY > hiY ? lerp((top + bot) / 2, ty, 0.25) : clamp(ty, loY, hiY);
  const k = damp(started ? 7 : 1.2, realDt);
  cam.x += (tx - cam.x) * k; cam.y += (ty - cam.y) * k;
  // zoom
  cam.zoomTarget = p.dead ? 1.18 : G.mode === 'hub' ? 1.06 : (G.run && G.run.phase === 'bossintro') ? 0.94 : 1;
  cam.zoomMul += (cam.zoomTarget - cam.zoomMul) * damp(2.5, realDt);
  // shake
  if (cam.shake > 0.05) {
    cam.shake *= Math.exp(-9 * realDt);
    const a = rand(Math.PI * 2);
    cam.sx = Math.cos(a) * cam.shake; cam.sy = Math.sin(a) * cam.shake;
  } else { cam.shake = 0; cam.sx = cam.sy = 0; }
}

function spawnMotes(dt) {
  moteT -= dt;
  if (moteT > 0) return;
  moteT = 0.11;
  const B = G.room.biome, vb = viewBounds(40);
  const x = rand(vb.x0, vb.x1), y = rand(vb.y0, vb.y1);
  particle(P_GLOW, x, y, rand(-10, 10), rand(-26, -8), rand(2.2, 4.5), rand(1.6, 3.6), B.mote || '#ffb070', { drag: 0.2, g: -4, a: 0.7, iso: true });
}

// ------------------------------------------------------------------------------------------------ render
// Things that stand up are sorted back to front: the camera looks north-east, so "nearer" is further south-west.
const list = [];
let listN = 0;
function push(x, y, kind, o) {
  let it = list[listN];
  if (!it) it = list[listN] = { d: 0, kind: 0, o: null };
  it.d = y - x; it.kind = kind; it.o = o;
  listN++;
}
const byDepth = (a, b) => a.d - b.d;

/** Ease a tall thing toward see-through while Wick, or a foe near Wick, stands behind it. h: its height on screen. */
function veil(o, h, p, wx = o.cx, wy = o.cy, w = 40) {
  const ox = isoX(wx, wy), oy = isoY(wx, wy), od = wy - wx;
  const hides = (x, y) => y - x < od - 4 && Math.abs(isoX(x, y) - ox) < w && oy - isoY(x, y) < h && oy - isoY(x, y) > -6;
  let hid = !p.dead && hides(p.x, p.y);
  if (!hid) for (const e of G.enemies) if (!e.dead && !(e.spawnT > 0) && Math.abs(e.x - p.x) + Math.abs(e.y - p.y) < 420 && hides(e.x, e.y)) { hid = true; break; }
  if (o.fade === undefined) o.fade = 1;
  o.fade += ((hid ? 0.36 : 1) - o.fade) * 0.14;
}

function render(fade) {
  const room = G.room, p = G.player, t = G.time, B = room.biome;
  const c = ctx;
  beginLights();
  drawAbyss(c, room, G.real);
  applyCamera(c);
  flushGore();
  drawFloor(c, room);
  // flat on the floor
  applyGround(c);
  drawHazards(c, room, t);
  for (const d of room.doors) drawDoorGlow(c, d, t);
  drawZones(c);
  drawTelegraphs(c);
  if (p.prompt && !G.uiOpen) drawPromptRing(c, p.prompt, G.real);
  for (const pr of G.projectiles) shadow(c, pr.x, pr.y, Math.min(11, pr.r * 0.8), Math.min(11, pr.r * 0.8), pr.team === 'enemy' ? 0.34 : 0.2);
  drawEffects(c, true);
  for (const d of room.doors) drawDoor(c, d, room, t);

  // depth-sorted world
  listN = 0;
  for (const pl of room.pillars) push(pl.cx, pl.cy, 0, pl);
  for (const pr of room.props) if (!pr.dead && pr.kind !== 'collider') push(pr.x, pr.sortY, 1, pr);
  for (const it of G.interactables) if (!it.dead && it.draw) push(it.x, it.sortY !== undefined ? it.sortY : it.y, 2, it);
  for (const a of ambient) push(a.x, a.y, 2, a);
  for (const e of G.enemies) if (!e.dead) push(e.x, e.y, 3, e);
  for (const k of G.pickups) push(k.x, k.y, 4, k);
  for (const pr of G.projectiles) push(pr.x, pr.y + 4, 5, pr);
  for (const g of gibs) push(g.x, g.y, 7, g);
  push(p.x, p.y, 6, p);
  // sort only the live part of the pooled list
  const live = list.slice(0, listN).sort(byDepth);
  for (let i = 0; i < live.length; i++) {
    const it = live[i], o = it.o;
    switch (it.kind) {
      case 0:
        veil(o, 105, p);
        if (o.fade < 0.99) c.globalAlpha = o.fade;
        if (o.spr && spritesMod.spriteReady(o.spr)) { applyBillboard(c, o.cx, o.cy); spritesMod.drawSprite(c, o.spr, o.frame, 2, o.cx, o.cy); }
        else { applyCamera(c); c.drawImage(o.sprite, o.sx, o.sy, o.sw, o.sh); }
        break;
      case 1:
        if (o.kind === 'flora' && room.kind !== 'hub') { veil(o, 40, p, o.x, o.y, 30); if (o.fade < 0.99) c.globalAlpha = o.fade; }
        applyBillboard(c, o.x, o.y, o.h || 0); drawProp(c, o, room, t); c.globalAlpha = 1; break;
      case 2: applyBillboard(c, o.x, o.y); o.draw(c, o, t); break;
      case 3: applyBillboard(c, o.x, o.y); drawEnemy(c, o); break;
      case 4: applyBillboard(c, o.x, o.y); drawPickup(c, o); break;
      case 5: applyBillboard(c, o.x, o.y, PROJ_LIFT); drawProjectile(c, o); break;
      case 6: applyBillboard(c, o.x, o.y); drawPlayer(c); break;
      case 7: applyBillboard(c, o.x, o.y); drawGib(c, o); break;
    }
    c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  }
  drawEffects(c, false);
  applyCamera(c);
  drawParticles(c);
  c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  drawGoreDrops(c);

  // lighting
  addRoomLights(room, t);
  if (!p.dead) light(...up(p.x, p.y, 16), 310, '#ffb070', 1);
  else light(...up(p.x, p.y, 16), 250 * Math.max(0.25, 1 - p.deadT * 0.5), '#ff7040', 0.8);
  for (const e of G.enemies) if (!e.dead && !(e.spawnT > 0)) light(...up(e.x, e.y, e.r), e.boss ? 240 : e.r * 5 + 34, e.boss || e.elite ? e.color : null, e.boss ? 0.9 : 0.72);
  for (const pr of G.projectiles) light(...up(pr.x, pr.y, PROJ_LIFT), 70, pr.color || null, 0.6);
  for (const tg of G.telegraphs) { if (tg.shape === 'line') continue; light(tg.x, tg.y, (tg.r || 60) * 1.5, null, 0.5); }
  goreLights();
  renderLighting(B.ambient, Math.min(0.8, B.ambientA + ((G.boss && !G.boss.dead && G.boss.dark) || 0)));   // Nox's eclipse dims the room

  // unlit overlays
  for (const e of G.enemies) if (!e.dead) { applyBillboard(c, e.x, e.y); drawEnemyBar(c, e); }
  applyCamera(c);
  drawLabels(c);
  drawAmbientBubbles(c);
  drawGhosts(c);
  drawTexts(c);
  resetTransform(c);
  const lowHp = G.run && !p.dead ? clamp(1 - (p.hp / p.stats.maxHp) / 0.3, 0, 1) : 0;
  renderPost(lowHp, null);
  drawScreenGore(c);
  drawPointers(c);
  if (fade > 0.001) { c.globalAlpha = Math.min(1, fade * 1.15); c.fillStyle = '#050206'; c.fillRect(0, 0, canvas.width, canvas.height); c.globalAlpha = 1; }
}

/** Edge-of-screen chevrons toward foes, rewards and open doors that are out of view. */
function pointer(c, wx, wy, color, size) {
  const W = canvas.width, H = canvas.height, d = G.view.dpr;
  const [sx, sy] = worldToScreen(wx, wy);
  const m = 26 * d, top = 58 * d;
  if (sx > m && sx < W - m && sy > top && sy < H - m) return;
  const cx = W / 2, cy = H / 2;
  const a = Math.atan2(sy - cy, sx - cx);
  // walk from the centre toward the target until we hit the inset rectangle
  const dx = Math.cos(a), dy = Math.sin(a);
  const tx = dx > 0 ? (W - m - cx) / dx : dx < 0 ? (m - cx) / dx : 1e9;
  const ty = dy > 0 ? (H - m - cy) / dy : dy < 0 ? (top - cy) / dy : 1e9;
  const t = Math.min(tx, ty);
  const px = cx + dx * t, py = cy + dy * t, r = size * d;
  c.save(); c.translate(px, py); c.rotate(a);
  c.globalAlpha = 0.55 + 0.25 * Math.sin(G.real * 6);
  c.fillStyle = color; c.strokeStyle = 'rgba(8,4,10,0.8)'; c.lineWidth = 2 * d;
  c.beginPath(); c.moveTo(r, 0); c.lineTo(-r * 0.7, -r * 0.75); c.lineTo(-r * 0.25, 0); c.lineTo(-r * 0.7, r * 0.75); c.closePath();
  c.stroke(); c.fill();
  c.restore();
}
function drawPointers(c) {
  if (G.mode !== 'run' || G.uiOpen || !G.run) return;
  const run = G.run;
  let n = 0;
  for (const e of G.enemies) { if (e.dead || e.spawnT > 0 || e.untargetable) continue; if (n++ > 10) break; pointer(c, e.x, e.y - e.r, e.elite || e.boss ? '#ffd54a' : '#ff5a4a', e.boss ? 11 : 8); }
  if (run.phase === 'reward') for (const it of G.interactables) if (it.kind === 'reward' && !it.dead) pointer(c, it.x, it.y - 20, it.color || '#ffe9b0', 10);
  if (run.phase === 'doors' && !G.trans) for (const d of G.room.doors) if (d.open && d.exit) pointer(c, d.x, d.y - 40, d.color || '#ffe9b0', 10);
  c.globalAlpha = 1;
}

/** Small name plates over hub stations and the price/name of shop wares, so the world explains itself. */
function drawLabels(c) {
  let any = false;
  // open doors say what waits behind them, written at the threshold where the HUD never covers it
  if (G.mode === 'run' && G.run && G.run.phase === 'doors' && !G.trans) for (const d of G.room.doors) {
    if (!d.open || !d.exit || !d.label) continue;
    const tw = TWISTS[d.exit.twist], sub = tw ? tw.name : d.exit.kind === 'elite' ? 'Elite' : '';
    const x = isoX(d.x, d.y), y = isoY(d.x, d.y) + 13;
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round'; c.lineWidth = 3; c.strokeStyle = 'rgba(8,4,10,0.9)';
    c.font = '700 10px Cinzel, serif';
    c.strokeText(d.label.toUpperCase(), x, y); c.fillStyle = shade(d.color || '#ffe9b0', 0.35); c.fillText(d.label.toUpperCase(), x, y);
    if (sub) { c.font = '700 9px Cinzel, serif'; c.strokeText(sub.toUpperCase(), x, y + 12); c.fillStyle = tw ? tw.color : '#ff8a7a'; c.fillText(sub.toUpperCase(), x, y + 12); }
  }
  for (const it of G.interactables) {
    if (it.dead || !it.title) continue;
    if (!any) { any = true; c.font = "700 10px Cinzel, serif"; c.textAlign = 'center'; c.textBaseline = 'middle'; }
    const x = isoX(it.x, it.y), y = isoY(it.x, it.y) - (it.titleY || 60) + Math.sin(G.real * 1.6 + it.x) * 1.5;
    const near = G.player.prompt === it;
    c.globalAlpha = near ? 1 : 0.78;
    c.lineWidth = 3; c.strokeStyle = 'rgba(8,4,10,0.85)'; c.strokeText(it.title.toUpperCase(), x, y);
    c.fillStyle = near ? '#fff3de' : '#e8c27a'; c.fillText(it.title.toUpperCase(), x, y);
    if (it.alert && it.alert()) { c.globalAlpha = 1; drawAlert(c, x, y - 18, G.real); c.font = "700 10px Cinzel, serif"; c.textAlign = 'center'; c.textBaseline = 'middle'; }
  }
  c.globalAlpha = 1;
}

boot();
