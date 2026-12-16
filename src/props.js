// Art for interactable world objects: reward orbs, shop pedestals, the fountain, hub stations and NPCs.
import { G } from './state.js';
import { drawSprite, spriteReady, spriteAnchor, dirIndex } from './sprites.js';
import { TAU, shade, rgba } from './util.js';
import { drawGlow, drawFlame, shadow, light, up } from './gfx.js';
import { drawIcon } from './icons.js';

export function drawRewardOrb(c, it, t) {
  const bob = Math.sin(t * 2.6 + it.x) * 4;
  const y = it.y - 26 + bob;
  const col = it.color || '#ffd166';
  const born = Math.min(1, (t - it.born) / 0.5);
  shadow(c, it.x, it.y, 12 * born, 5 * born, 0.35);
  c.globalCompositeOperation = 'lighter';
  // light pillar
  const g = c.createLinearGradient(0, y - 150, 0, y);
  g.addColorStop(0, rgba(col, 0)); g.addColorStop(1, rgba(col, 0.32 * born));
  c.fillStyle = g; c.fillRect(it.x - 9, y - 150, 18, 150);
  drawGlow(c, it.x, y, 46 * born, col, 0.6);
  // orbiting motes
  for (let i = 0; i < 3; i++) { const a = t * 2.2 + (i / 3) * TAU; drawGlow(c, it.x + Math.cos(a) * 21, y + Math.sin(a) * 8, 5, col, 0.9); }
  c.globalCompositeOperation = 'source-over';
  c.fillStyle = '#120a14'; c.beginPath(); c.arc(it.x, y, 17 * born, 0, TAU); c.fill();
  c.strokeStyle = col; c.lineWidth = 2.5; c.beginPath(); c.arc(it.x, y, 17 * born, 0, TAU); c.stroke();
  drawIcon(c, it.icon, it.x, y, 25 * born, { color: it.iconColor, glow: false });
  light(...up(it.x, it.y, 20), 190, col, 0.9);
}

export function drawPedestal(c, it, t) {
  const col = it.color || '#ffd54a';
  shadow(c, it.x, it.y + 2, 18, 7, 0.4);
  // plinth
  const g = c.createLinearGradient(it.x - 15, 0, it.x + 15, 0);
  g.addColorStop(0, '#5a4a50'); g.addColorStop(1, '#2a2028');
  c.fillStyle = g;
  c.beginPath(); c.moveTo(it.x - 16, it.y + 4); c.lineTo(it.x - 12, it.y - 16); c.lineTo(it.x + 12, it.y - 16); c.lineTo(it.x + 16, it.y + 4); c.closePath(); c.fill();
  c.fillStyle = '#7a6a70'; c.fillRect(it.x - 15, it.y - 20, 30, 5);
  c.strokeStyle = rgba(col, 0.7); c.lineWidth = 1.2; c.strokeRect(it.x - 6, it.y - 12, 12, 10);
  if (it.sold) return;
  const y = it.y - 42 + Math.sin(t * 2.4 + it.x) * 3;
  c.globalCompositeOperation = 'lighter'; drawGlow(c, it.x, y, 30, col, 0.5); c.globalCompositeOperation = 'source-over';
  drawIcon(c, it.icon, it.x, y, 28, { color: it.iconColor, glow: false });
  // price tag
  const afford = G.run && G.run.cinders >= it.price;
  c.font = '700 12px Cinzel, serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
  const txt = String(it.price);
  const w = c.measureText(txt).width + 24;
  c.fillStyle = 'rgba(12,6,10,0.85)'; c.beginPath(); c.roundRect ? c.roundRect(it.x - w / 2, it.y + 9, w, 17, 8) : c.rect(it.x - w / 2, it.y + 9, w, 17); c.fill();
  drawIcon(c, 'cinders', it.x - w / 2 + 10, it.y + 17.5, 13, { glow: false });
  c.fillStyle = afford ? '#ffe9b0' : '#ff6a6a'; c.fillText(txt, it.x + 7, it.y + 18);
  light(...up(it.x, it.y, 30), 110, col, 0.5);
}

export function drawFountain(c, it, t) {
  const col = '#6ff2a0';
  shadow(c, it.x, it.y + 4, 30, 11, 0.4);
  c.fillStyle = '#3a3a44'; c.beginPath(); c.ellipse(it.x, it.y, 28, 12, 0, 0, TAU); c.fill();
  c.fillStyle = '#5a5a66'; c.beginPath(); c.ellipse(it.x, it.y - 5, 28, 12, 0, 0, TAU); c.fill();
  c.fillStyle = it.used ? '#1a1c22' : '#1e6a48'; c.beginPath(); c.ellipse(it.x, it.y - 6, 22, 8.5, 0, 0, TAU); c.fill();
  c.fillStyle = '#4a4a56'; c.fillRect(it.x - 4, it.y - 30, 8, 24);
  c.fillStyle = '#6a6a78'; c.beginPath(); c.ellipse(it.x, it.y - 30, 11, 4.5, 0, 0, TAU); c.fill();
  if (it.used) return;
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, it.x, it.y - 12, 44, col, 0.4 + 0.1 * Math.sin(t * 3));
  for (let i = 0; i < 5; i++) {
    const k = (t * 0.6 + i / 5) % 1;
    drawGlow(c, it.x + Math.sin(i * 2.4 + t) * 12, it.y - 10 - k * 46, 5 * (1 - k) + 1, col, 1 - k);
  }
  c.globalCompositeOperation = 'source-over';
  light(...up(it.x, it.y, 14), 170, col, 0.8);
}

/** The great pyre at the heart of the hub. */
export function drawPyre(c, it, t) {
  shadow(c, it.x, it.y + 6, 40, 14, 0.45);
  // stone ring
  for (let i = 0; i < 10; i++) {
    const a = (i / 10) * TAU;
    const x = it.x + Math.cos(a) * 30, y = it.y + Math.sin(a) * 11;
    if (Math.sin(a) < 0) { c.fillStyle = '#4a3c3c'; c.beginPath(); c.ellipse(x, y - 3, 8, 6, 0, 0, TAU); c.fill(); }
  }
  // logs
  c.strokeStyle = '#2a1a14'; c.lineWidth = 7; c.lineCap = 'round';
  c.beginPath(); c.moveTo(it.x - 18, it.y - 2); c.lineTo(it.x + 12, it.y - 12); c.moveTo(it.x + 18, it.y - 2); c.lineTo(it.x - 12, it.y - 12); c.stroke();
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, it.x, it.y - 30, 80, '#ff8a3a', 0.5 + 0.08 * Math.sin(t * 9));
  c.globalCompositeOperation = 'source-over';
  drawFlame(c, it.x - 9, it.y - 6, 20, 40 + Math.sin(t * 8) * 4, t, undefined, 1);
  drawFlame(c, it.x + 10, it.y - 6, 18, 34 + Math.sin(t * 7 + 2) * 4, t, undefined, 4);
  drawFlame(c, it.x, it.y - 4, 30, 66 + Math.sin(t * 6 + 1) * 5, t, undefined, 2.5);
  for (let i = 0; i < 10; i++) {
    const a = (i / 10) * TAU;
    const x = it.x + Math.cos(a) * 30, y = it.y + Math.sin(a) * 11;
    if (Math.sin(a) >= 0) { c.fillStyle = '#5a4a48'; c.beginPath(); c.ellipse(x, y - 3, 8, 6, 0, 0, TAU); c.fill(); c.fillStyle = 'rgba(255,160,90,0.25)'; c.beginPath(); c.ellipse(x, y - 5, 6, 2.5, 0, 0, TAU); c.fill(); }
  }
  light(...up(it.x, it.y, 30), 420, '#ff8a3a', 1.1 + 0.08 * Math.sin(t * 11));
}

/** The Reliquary: a slab of soulglass where permanent upgrades are bought. */
export function drawReliquary(c, it, t) {
  const col = '#9d7bff';
  shadow(c, it.x, it.y + 4, 26, 9, 0.45);
  c.fillStyle = '#2a2230'; c.beginPath(); c.moveTo(it.x - 24, it.y + 6); c.lineTo(it.x - 18, it.y - 8); c.lineTo(it.x + 18, it.y - 8); c.lineTo(it.x + 24, it.y + 6); c.closePath(); c.fill();
  c.fillStyle = '#4a3e54'; c.fillRect(it.x - 19, it.y - 12, 38, 5);
  c.globalCompositeOperation = 'lighter'; drawGlow(c, it.x, it.y - 44, 54, col, 0.4 + 0.1 * Math.sin(t * 2.2)); c.globalCompositeOperation = 'source-over';
  const y = it.y - 12 + Math.sin(t * 1.6) * 2 - 4;
  // crystal shards
  const shard = (dx, w, h, tilt, c1, c2) => {
    c.save(); c.translate(it.x + dx, y); c.rotate(tilt);
    c.fillStyle = c1; c.beginPath(); c.moveTo(-w, 0); c.lineTo(-w * 0.6, -h * 0.75); c.lineTo(0, -h); c.lineTo(0, 0); c.closePath(); c.fill();
    c.fillStyle = c2; c.beginPath(); c.moveTo(w, 0); c.lineTo(w * 0.6, -h * 0.75); c.lineTo(0, -h); c.lineTo(0, 0); c.closePath(); c.fill();
    c.strokeStyle = '#e8dcff'; c.lineWidth = 1; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -h); c.stroke();
    c.restore();
  };
  shard(-13, 7, 34, -0.22, '#6a4ad0', '#4a2aa0');
  shard(13, 7, 30, 0.24, '#6a4ad0', '#4a2aa0');
  shard(0, 10, 58, 0, '#b89cff', '#7a5ae0');
  c.globalCompositeOperation = 'lighter';
  drawGlow(c, it.x, y - 34, 18, '#6ff2e0', 0.5 + 0.3 * Math.sin(t * 3));
  c.globalCompositeOperation = 'source-over';
  light(...up(it.x, it.y, 30), 220, col, 0.85);
}

/** The Armory: a weapon rack. */
export function drawArmory(c, it, t) {
  shadow(c, it.x, it.y + 4, 30, 9, 0.45);
  c.fillStyle = '#3a2a22'; c.fillRect(it.x - 28, it.y - 44, 5, 48); c.fillRect(it.x + 23, it.y - 44, 5, 48);
  c.fillStyle = '#5a4030'; c.fillRect(it.x - 30, it.y - 40, 60, 5); c.fillRect(it.x - 30, it.y - 14, 60, 5);
  // blade
  c.save(); c.translate(it.x - 14, it.y - 4); c.rotate(-1.52);
  c.fillStyle = '#d9d0de'; c.beginPath(); c.moveTo(6, -3.5); c.lineTo(40, -2.5); c.lineTo(46, 0); c.lineTo(40, 2.5); c.lineTo(6, 3.5); c.closePath(); c.fill();
  c.fillStyle = '#e8c27a'; c.fillRect(3, -6, 3, 12); c.fillStyle = '#3a2a22'; c.fillRect(-5, -1.8, 8, 3.6);
  c.restore();
  // ring
  c.strokeStyle = '#e8dcc8'; c.lineWidth = 4; c.beginPath(); c.arc(it.x + 2, it.y - 27, 9, 0, TAU); c.stroke();
  c.strokeStyle = '#ffb35a'; c.lineWidth = 1.5; c.beginPath(); c.arc(it.x + 2, it.y - 27, 12, 0, TAU); c.stroke();
  // gauntlet
  c.fillStyle = '#6a5a60'; c.beginPath(); c.arc(it.x + 17, it.y - 26, 6.5, 0, TAU); c.fill(); c.fillRect(it.x + 12.5, it.y - 24, 9, 12);
  c.fillStyle = '#e8c27a'; c.fillRect(it.x + 12.5, it.y - 15, 9, 2.5);
  c.globalCompositeOperation = 'lighter'; drawGlow(c, it.x, it.y - 24, 44, '#ffb35a', 0.25 + 0.06 * Math.sin(t * 2)); c.globalCompositeOperation = 'source-over';
  light(...up(it.x, it.y, 20), 170, '#ffb35a', 0.6);
}

const NPC_O = { sy: 1 }, NPC_AN = [0, 0];
/** Hub characters look out of the screen, and turn to the player when they come close (never fully away). */
function npcDir(it) {
  const p = G.player;
  let a = Math.PI * 0.75;            // south-west: straight at the camera
  if (p && !p.dead) {
    const dx = p.x - it.x, dy = p.y - it.y;
    if (dx * dx + dy * dy < 190 * 190 && dy - dx > -28) a = Math.atan2(dy, dx);
  }
  return (it.sprDir = dirIndex(a, it.sprDir));
}

/** Mother Soot, keeper of the pyre. */
export function drawKeeper(c, it, t) {
  const bob = Math.sin(t * 1.8) * 1.2;
  shadow(c, it.x, it.y + 2, 14, 5.5, 0.4);
  if (spriteReady('keeper')) {
    const dir = npcDir(it), fr = (t % 7) < 1.3 ? 'idle1' : 'idle';
    NPC_O.sy = 1 + Math.sin(t * 1.8) * 0.012;
    drawSprite(c, 'keeper', fr, dir, it.x, it.y, NPC_O);
    let a = spriteAnchor('keeper', 'lantern', fr, dir, NPC_AN);
    if (a) { drawFlame(c, it.x + a[0], it.y + a[1] + 3, 6, 10, t, undefined, 3); c.globalCompositeOperation = 'lighter'; drawGlow(c, it.x + a[0], it.y + a[1], 13, '#ff9a3a', 0.45); c.globalCompositeOperation = 'source-over'; }
    a = spriteAnchor('keeper', 'head', fr, dir, NPC_AN);
    if (a) {
      const hx = it.x + a[0], hy = it.y + a[1];
      c.globalAlpha = 0.25; c.strokeStyle = '#8a8088'; c.lineWidth = 1.5;
      c.beginPath(); c.moveTo(hx - 2, hy - 2); c.quadraticCurveTo(hx - 6 + Math.sin(t * 2) * 3, hy - 11, hx - 1, hy - 19); c.stroke(); c.globalAlpha = 1;
    }
    return;
  }
  const x = it.x, y = it.y - bob;
  // shawl body (small, hunched)
  c.fillStyle = '#3a3438';
  c.beginPath(); c.moveTo(x - 13, y + 1); c.quadraticCurveTo(x - 16, y - 18, x - 7, y - 26); c.lineTo(x + 8, y - 26); c.quadraticCurveTo(x + 16, y - 16, x + 13, y + 1); c.quadraticCurveTo(x, y + 5, x - 13, y + 1); c.closePath(); c.fill();
  c.strokeStyle = '#0b0710'; c.lineWidth = 1.5; c.stroke();
  c.strokeStyle = '#6a5a58'; c.lineWidth = 1.3; c.beginPath(); c.moveTo(x - 10, y - 8); c.quadraticCurveTo(x, y - 3, x + 10, y - 8); c.moveTo(x - 12, y - 1); c.quadraticCurveTo(x, y + 3, x + 12, y - 1); c.stroke();
  // head wrap
  c.fillStyle = '#4a4246'; c.beginPath(); c.arc(x + 1, y - 31, 9.5, 0, TAU); c.fill(); c.strokeStyle = '#0b0710'; c.lineWidth = 1.5; c.stroke();
  c.fillStyle = '#1c1618'; c.beginPath(); c.ellipse(x + 1, y - 30, 6.5, 5.5, 0, 0, TAU); c.fill();
  c.fillStyle = '#ffb35a'; c.beginPath(); c.arc(x - 1.5, y - 30.5, 1.8, 0, TAU); c.arc(x + 4, y - 30.5, 1.8, 0, TAU); c.fill();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, x + 1, y - 30, 12, '#ff9a3a', 0.6); c.globalCompositeOperation = 'source-over';
  // walking stick with a tiny lantern
  c.strokeStyle = '#5a4030'; c.lineWidth = 2.2; c.lineCap = 'round'; c.beginPath(); c.moveTo(x + 15, y + 2); c.lineTo(x + 13, y - 34); c.stroke();
  drawFlame(c, x + 13, y - 35, 6, 10, t, undefined, 3);
  // smoke wisps
  c.globalAlpha = 0.25; c.strokeStyle = '#8a8088'; c.lineWidth = 1.5;
  c.beginPath(); c.moveTo(x - 4, y - 41); c.quadraticCurveTo(x - 8 + Math.sin(t * 2) * 3, y - 50, x - 3, y - 58); c.stroke(); c.globalAlpha = 1;
}

/** Vex the Coin-Eyed, the peddler. */
export function drawPeddler(c, it, t) {
  const bob = Math.sin(t * 2.2) * 1.4;
  shadow(c, it.x, it.y + 2, 17, 6.5, 0.4);
  if (spriteReady('peddler')) {
    const dir = npcDir(it), fr = (t % 5.5) < 1.2 ? 'idle1' : 'idle';
    NPC_O.sy = 1 + Math.sin(t * 2.2) * 0.012;
    drawSprite(c, 'peddler', fr, dir, it.x, it.y, NPC_O);
    const a = spriteAnchor('peddler', 'face', fr, dir, NPC_AN);
    if (a && dir < 5) { c.globalCompositeOperation = 'lighter'; drawGlow(c, it.x + a[0], it.y + a[1], 14, '#ffd54a', 0.3 + 0.15 * Math.sin(t * 4)); c.globalCompositeOperation = 'source-over'; }
    light(...up(it.x, it.y, 30), 150, '#ffd54a', 0.5);
    return;
  }
  const x = it.x, y = it.y - bob;
  // pack
  c.fillStyle = '#5a4030'; c.beginPath(); c.ellipse(x - 13, y - 22, 11, 14, -0.2, 0, TAU); c.fill(); c.strokeStyle = '#0b0710'; c.lineWidth = 1.5; c.stroke();
  // cloak
  c.fillStyle = '#1e4a38';
  c.beginPath(); c.moveTo(x - 14, y + 1); c.quadraticCurveTo(x - 17, y - 22, x - 8, y - 32); c.lineTo(x + 8, y - 32); c.quadraticCurveTo(x + 17, y - 22, x + 14, y + 1); c.quadraticCurveTo(x, y + 5, x - 14, y + 1); c.closePath(); c.fill(); c.stroke();
  c.strokeStyle = '#ffd54a'; c.lineWidth = 1.5; c.beginPath(); c.moveTo(x, y - 31); c.lineTo(x, y + 2); c.stroke();
  // hood + horns
  c.fillStyle = '#e8dcc8';
  c.beginPath(); c.moveTo(x - 8, y - 42); c.quadraticCurveTo(x - 17, y - 50, x - 13, y - 58); c.quadraticCurveTo(x - 10, y - 50, x - 4, y - 46); c.closePath(); c.fill();
  c.beginPath(); c.moveTo(x + 8, y - 42); c.quadraticCurveTo(x + 17, y - 50, x + 13, y - 58); c.quadraticCurveTo(x + 10, y - 50, x + 4, y - 46); c.closePath(); c.fill();
  c.fillStyle = '#163a2c'; c.beginPath(); c.arc(x, y - 38, 10.5, 0, TAU); c.fill(); c.strokeStyle = '#0b0710'; c.lineWidth = 1.5; c.stroke();
  c.fillStyle = '#0a1410'; c.beginPath(); c.ellipse(x, y - 37, 7.5, 6.5, 0, 0, TAU); c.fill();
  // coin eyes + grin
  c.fillStyle = '#ffd54a'; c.beginPath(); c.arc(x - 3.3, y - 38.5, 2.5, 0, TAU); c.arc(x + 3.3, y - 38.5, 2.5, 0, TAU); c.fill();
  c.strokeStyle = '#ffd54a'; c.lineWidth = 1.2; c.beginPath(); c.arc(x, y - 36, 4.5, 0.25, Math.PI - 0.25); c.stroke();
  c.globalCompositeOperation = 'lighter'; drawGlow(c, x, y - 38, 14, '#ffd54a', 0.5 + 0.2 * Math.sin(t * 4)); c.globalCompositeOperation = 'source-over';
  light(...up(x, y, 30), 150, '#ffd54a', 0.5);
}

/** Small floating label above an interactable when it is in range. */
export function drawPromptRing(c, it, t) {
  c.strokeStyle = 'rgba(255,233,176,0.75)'; c.lineWidth = 2;
  c.setLineDash([6, 5]); c.lineDashOffset = -t * 22;
  c.beginPath(); c.arc(it.x, it.y, (it.ring || 26) * 1.15, 0, TAU); c.stroke();
  c.setLineDash([]);
}
