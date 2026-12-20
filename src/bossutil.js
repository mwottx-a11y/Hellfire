// Helpers shared by every Guardian's brain.
import { G, hooks } from './state.js';
import { TAU, rand, chance, angTo, dist } from './util.js';
import { fx, embers, shake, flash, slowmo, up } from './gfx.js';
import { bullet } from './combat.js';
import { setState } from './enemies.js';
import { audio } from './audio.js';

// the boss sheets were rendered 1.2x larger than the rest of the cast: overlay sizes follow
export const BK = 1.2;
export const ring = (e, n, speed, dmg, off = 0, o) => { for (let i = 0; i < n; i++) bullet(e.x, e.y, off + (i / n) * TAU, speed, dmg, Object.assign({ color: e.color }, o)); };

/** Shared phase-two transition: brief invulnerable roar. */
export function* enrage(e) {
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
export const needsEnrage = (e) => e.phase === 1 && e.hp < e.maxHp * 0.5;
