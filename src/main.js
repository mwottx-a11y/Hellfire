// Boot, main loop and the frame renderer.
import { G, hooks } from './state.js';
import { clamp, damp, rand, lerp } from './util.js';
import {
  initGfx, ctx, canvas, applyCamera, worldScale, viewBounds, setMaxDpr, getMaxDpr,
  updateParticles, drawParticles, updateEffects, drawEffects, updateTexts, drawTexts,
  beginLights, updateTempLights, renderLighting, renderPost, light, particle, P_GLOW, resetTransform, worldToScreen,
} from './gfx.js';
import { NORTH_WALL_H, PILLAR_H, drawAbyss, drawFloor, drawHazards, addRoomLights, drawProp, drawDoor } from './world.js';
import { T } from './state.js';
import { loadMeta } from './meta.js';
import { initInput, pollInput, input } from './input.js';
import { updatePlayer, drawPlayer, recalcStats } from './player.js';
import { updateEnemies, drawEnemy, drawEnemyBar } from './enemies.js';
import {
  updateProjectiles, drawProjectile, updateTelegraphs, drawTelegraphs, updateZones, drawZones,
  updatePickups, drawPickup, updateDelayed, tickCombatTimers,
} from './combat.js';
import { enterHub, updateRun, updateTransition } from './run.js';
import { drawPromptRing } from './props.js';
import { ui } from './ui.js';
import { initLayout } from './layout.js';
import { audio } from './audio.js';
import * as boonsMod from './boons.js';
import * as combatMod from './combat.js';
import * as enemiesMod from './enemies.js';
import * as bossesMod from './bosses.js';
import * as spritesMod from './sprites.js';

let started = false;
let lastT = 0;
let moteT = 0;
let fpsAvg = 16.7, slowT = 0, fastT = 0;
const perf = { ms: 0, fps: 60 };

// ------------------------------------------------------------------------------------------------ boot
function boot() {
  loadMeta();
  const spritesReady = spritesMod.loadSprites();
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

  ui.title(() => {
    started = true;
    enterHub('boot');
    audio.sfx('boonGet', { volume: 0.6 });
  }, () => {
    audio.init();
    audio.setMusicVolume(G.meta.settings.music);
    audio.setSfxVolume(G.meta.settings.sfx);
    audio.resume();
  }, spritesReady);

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      audio.suspend();
      if (started && G.run && !G.uiOpen && !G.player.dead) ui.pause();
    } else { audio.resume(); lastT = 0; }
  });
  window.addEventListener('blur', () => { if (started && G.run && !G.uiOpen && G.player && !G.player.dead && input.touch) ui.pause(); });

  window.__game = { G, ui, audio, hooks, input, boons: boonsMod, combat: combatMod, enemies: enemiesMod, bosses: bossesMod, sprites: spritesMod, perf };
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
  if (document.hidden) return;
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
    updateParticles(dt);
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
  let tx = p.x, ty = p.y - 14;
  if (p.moving && !p.dead) { tx += Math.cos(p.moveAng) * 22; ty += Math.sin(p.moveAng) * 16; }
  const boss = G.boss && !G.boss.dead ? G.boss : null;
  if (boss) { tx = lerp(tx, boss.x, 0.22); ty = lerp(ty, boss.y, 0.22); }
  if (!started) { tx = room.cx + Math.sin(G.real * 0.25) * 30; ty = room.cy - 20; }
  // keep the hero above the thumbs in portrait
  if (portrait) ty += vh * 0.07;
  // clamp to the room (with margins for the back wall and the abyss rim)
  const mx = 70, top = room.y0 - NORTH_WALL_H - 50, bot = room.y1 + (portrait ? vh * 0.3 : 90);
  const lo = room.x0 - mx + vw / 2, hi = room.x1 + mx - vw / 2;
  tx = lo > hi ? lerp((room.x0 + room.x1) / 2, tx, 0.25) : clamp(tx, lo, hi);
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
  particle(P_GLOW, x, y, rand(-10, 10), rand(-26, -8), rand(2.2, 4.5), rand(1.6, 3.6), B.mote || '#ffb070', { drag: 0.2, g: -4, a: 0.7 });
}

// ------------------------------------------------------------------------------------------------ render
const list = [];
let listN = 0;
function push(y, kind, o) {
  let it = list[listN];
  if (!it) it = list[listN] = { y: 0, kind: 0, o: null };
  it.y = y; it.kind = kind; it.o = o;
  listN++;
}
const byY = (a, b) => a.y - b.y;

function render(fade) {
  const room = G.room, p = G.player, t = G.time, B = room.biome;
  const c = ctx;
  beginLights();
  drawAbyss(c, room, G.real);
  applyCamera(c);
  drawFloor(c, room);
  drawHazards(c, room, t);
  drawZones(c);
  drawTelegraphs(c);
  drawEffects(c, true);
  for (const d of room.doors) drawDoor(c, d, room, t);
  if (p.prompt && !G.uiOpen) drawPromptRing(c, p.prompt, G.real);

  // y-sorted world
  const vb = viewBounds(160);
  listN = 0;
  for (const pl of room.pillars) if (pl.x > vb.x0 - T && pl.x < vb.x1 && pl.y > vb.y0 - T && pl.y < vb.y1 + PILLAR_H) push(pl.sortY, 0, pl);
  for (const pr of room.props) if (!pr.dead && pr.kind !== 'collider') push(pr.sortY, 1, pr);
  for (const it of G.interactables) if (!it.dead && it.draw) push(it.sortY !== undefined ? it.sortY : it.y, 2, it);
  for (const e of G.enemies) if (!e.dead) push(e.y, 3, e);
  for (const k of G.pickups) push(k.y, 4, k);
  for (const pr of G.projectiles) push(pr.y + 4, 5, pr);
  push(p.y, 6, p);
  // sort only the live part of the pooled list
  const live = list.slice(0, listN).sort(byY);
  for (let i = 0; i < live.length; i++) {
    const it = live[i], o = it.o;
    switch (it.kind) {
      case 0: c.drawImage(o.sprite, o.x, o.y - PILLAR_H, T, T + PILLAR_H); break;
      case 1: drawProp(c, o, room, t); break;
      case 2: o.draw(c, o, t); break;
      case 3: drawEnemy(c, o); break;
      case 4: drawPickup(c, o); break;
      case 5: drawProjectile(c, o); break;
      case 6: drawPlayer(c); break;
    }
    c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  }
  drawEffects(c, false);
  drawParticles(c);
  c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';

  // lighting
  addRoomLights(room, t);
  if (!p.dead) light(p.x, p.y - 16, 310, '#ffb070', 1);
  else light(p.x, p.y - 16, 250 * Math.max(0.25, 1 - p.deadT * 0.5), '#ff7040', 0.8);
  for (const e of G.enemies) if (!e.dead && !(e.spawnT > 0)) light(e.x, e.y - e.r, e.boss ? 240 : e.r * 4.2 + 30, e.boss || e.elite ? e.color : null, e.boss ? 0.9 : 0.55);
  for (const pr of G.projectiles) light(pr.x, pr.y - 10, 70, pr.color || null, 0.6);
  for (const tg of G.telegraphs) { if (tg.shape === 'line') continue; light(tg.x, tg.y, (tg.r || 60) * 1.5, null, 0.5); }
  renderLighting(B.ambient, B.ambientA);

  // unlit overlays
  applyCamera(c);
  for (const e of G.enemies) if (!e.dead) drawEnemyBar(c, e);
  drawLabels(c);
  drawTexts(c);
  resetTransform(c);
  const lowHp = G.run && !p.dead ? clamp(1 - (p.hp / p.stats.maxHp) / 0.3, 0, 1) : 0;
  renderPost(lowHp, null);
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
  for (const it of G.interactables) {
    if (it.dead || !it.title) continue;
    if (!any) { any = true; c.font = "700 10px Cinzel, serif"; c.textAlign = 'center'; c.textBaseline = 'middle'; }
    const y = it.y - (it.titleY || 60) + Math.sin(G.real * 1.6 + it.x) * 1.5;
    const near = G.player.prompt === it;
    c.globalAlpha = near ? 1 : 0.78;
    c.lineWidth = 3; c.strokeStyle = 'rgba(8,4,10,0.85)'; c.strokeText(it.title.toUpperCase(), it.x, y);
    c.fillStyle = near ? '#fff3de' : '#e8c27a'; c.fillText(it.title.toUpperCase(), it.x, y);
  }
  c.globalAlpha = 1;
}

boot();
