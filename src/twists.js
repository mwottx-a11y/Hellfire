// Variety without new rules to learn: elite foes carry one affix each, and some chambers have a twist.
// The door you choose shows the twist beforehand, so it is always an offer, never a trap.
import { G } from './state.js';
import { TAU, rand, chance, pick, dist } from './util.js';
import { fx, sparks, embers, up, floatText } from './gfx.js';
import { telegraph, bullet, explosion, spawnZone, spawnPickup } from './combat.js';
import { randomFloorPoint } from './world.js';
import { audio } from './audio.js';

/** Blasts that hurt foes keep pace with their growing health, so a well-placed bomb stays worth the trouble. */
export const blastDmg = (n) => n * Math.pow(G.run ? Math.max(1, G.run.hpScale) : 1, 0.85);

// ---------------------------------------------------------------------------------------------
// Elite affixes
// ---------------------------------------------------------------------------------------------
export const AFFIXES = {
  molten: {
    name: 'Molten', color: '#ff7a2a',
    tick(e) {
      if (e.untargetable) return 0.4;
      spawnZone({ x: e.x, y: e.y, r: 25, dur: 2.6, tick: 0.4, dmg: 5 * e.dmg, team: 'enemy', color: '#ff7a2a' });
      return 0.85;
    },
  },
  crackling: {
    name: 'Crackling', color: '#7fe7ff',
    tick(e) {
      if (e.untargetable) return 0.5;
      if (!e.affArmed) { e.affArmed = true; fx.ring(...up(e.x, e.y, e.r), e.r * 2.6, 6, '#7fe7ff', 0.45, 4); audio.sfx('telegraph', { pitch: 1.7, volume: 0.4 }); return 0.5; }
      e.affArmed = false;
      const off = rand(TAU);
      for (let i = 0; i < 7; i++) bullet(e.x, e.y, off + (i / 7) * TAU, 165, 7 * e.dmg, { color: '#7fe7ff', r: 6 });
      audio.sfx('lightning', { volume: 0.35, pitch: 1.4 });
      return 2.6;
    },
  },
  frenzied: { name: 'Frenzied', color: '#ff3a5a', init(e) { e.haste = 1.2; e.speed *= 1.18; } },
  nesting: { name: 'Nesting', color: '#ffb0e0' },
  fuming: { name: 'Fuming', color: '#c8ff4a' },
  gilded: { name: 'Gilded', color: '#ffd54a', init(e) { e.coins = 10; } },
};
export const rollAffix = () => pick(Object.keys(AFFIXES));

export function initAffix(e, id) {
  if (id === 'nesting' && e.shield) id = 'gilded';      // two more shields would only drag the fight out
  const A = AFFIXES[id];
  if (!A) return;
  e.affix = id; e.affT = rand(0.8, 1.6);
  if (A.init) A.init(e);
}
export function tickAffix(e, dt) {
  const A = AFFIXES[e.affix];
  if (!A || !A.tick) return;
  e.affT -= dt;
  if (e.affT <= 0) e.affT = A.tick(e);
}
/** A gilded foe is a piñata: solid hits knock coins out of it. */
export function affixHurt(e) {
  if (e.coins > 0 && chance(0.45)) { e.coins--; spawnPickup('cinder', e.x, e.y, 1); }
}
/** What a fallen foe leaves behind, from its affix and from the chamber's twist. spawn is spawnEnemy. */
export function deathRites(e, spawn) {
  const run = G.run;
  if (!run || e.boss) return;
  if (e.affix === 'fuming') {
    telegraph({ x: e.x, y: e.y, r: 118, dur: 0.85, dmg: 16 * e.dmg, hurtEnemies: blastDmg(70), persist: true, color: '#c8ff4a', onFire: (t) => explosion(t.x, t.y, 118, '#c8ff4a', true) });
    audio.sfx('telegraph', { pitch: 1.2 });
  } else if (e.affix === 'gilded') {
    for (let i = 0; i < 8; i++) spawnPickup('cinder', e.x, e.y, 2);
    spawnPickup('heal', e.x, e.y, 8);
  } else if (e.affix === 'nesting') {
    // like a nesting doll: two smaller ones pop out
    for (const s of [-1, 1]) {
      const n = spawn(e.type, e.x + s * 14, e.y + s * 6, { delay: 0.35, minion: true, hpMul: 0.45, size: 0.74 });
      n.kx = s * 220; n.ky = rand(-120, 120);
    }
    fx.ring(...up(e.x, e.y, e.r), 6, 60, '#ffb0e0', 0.3, 5); audio.sfx('pop', { pitch: 1.5 });
    floatText(...up(e.x, e.y, e.r * 2 + 30), 'POP! POP!', '#ffb0e0', 18);
  }
  if (run.twist === 'keg' && !e.minion && !e.exploded && e.type !== 'bloat') {
    telegraph({ x: e.x, y: e.y, r: 82, dur: 0.6, dmg: 8 * e.dmg, hurtEnemies: blastDmg(48), persist: true, color: '#ffb347', onFire: (t) => explosion(t.x, t.y, 82, '#ffb347') });
  } else if (run.twist === 'gold' && !e.minion) {
    for (let i = 0; i < 2; i++) spawnPickup('cinder', e.x, e.y, 2);
  }
}

// ---------------------------------------------------------------------------------------------
// Chamber twists
// ---------------------------------------------------------------------------------------------
export const TWISTS = {
  swarm: { name: 'Swarm', icon: 'swarm', color: '#ff9a6a', desc: 'Twice the foes, half the size.', budget: 1.35, count: 2, size: 0.8, hp: 0.62, dmg: 0.8 },
  keg: { name: 'Powder Keg', icon: 'keg', color: '#ffb347', desc: 'Everything that dies here explodes.', budget: 1.1 },
  gold: { name: 'Gold Fever', icon: 'cinders', color: '#ffd54a', desc: 'Quick foes with full pockets.', speed: 1.15 },
  giants: { name: 'Overgrown', icon: 'giant', color: '#a8ff7a', desc: 'Fewer foes. Far bigger foes.', budget: 0.72, size: 1.42, hp: 1.75, speed: 0.86, dmg: 1.12 },
  jars: { name: 'Crockery', icon: 'jar', color: '#e8c27a', desc: 'So many jars. Mind the vases. Or don\u2019t.' },
};
export const rollTwist = () => pick(Object.keys(TWISTS));

/** Fill a Crockery chamber with things to smash. */
export function strewJars(room) {
  const p = G.player, pts = [];
  for (let i = 0; i < 18; i++) {
    const pt = randomFloorPoint(room, (x, y) => dist(x, y, p.x, p.y) > 120 && !room.props.some((q) => q.solid && dist(q.x, q.y, x, y) < 38) && !room.doors.some((d) => Math.abs(d.x - x) < 60 && y < d.y + 110), 40);
    if (pts.some((q) => dist(q.x, q.y, pt.x, pt.y) < 30)) continue;
    pts.push(pt);
    room.props.push({ kind: 'urn', x: pt.x, y: pt.y, sortY: pt.y + 4, solid: true, r: 10, breakable: true, v: (Math.random() * 3) | 0, flip: chance(0.5) });
  }
}

// ---------------------------------------------------------------------------------------------
// Knockback that lands: foes thrown into a wall, or into each other
// ---------------------------------------------------------------------------------------------
let bonkT = 0;
/** Called when a thrown foe meets a wall (o undefined) or another foe (o). Returns the damage to deal to each. */
export function slam(e, sp, o) {
  const p = G.player, a = Math.atan2(e.ky, e.kx);
  sparks(...up(e.x, e.y, e.r), 7, '#ffe9b0', 260, { dir: a + Math.PI, spread: 1.8 });
  fx.ring(...up(e.x, e.y, e.r), 4, e.r + 26, '#ffe9b0', 0.2, 4);
  embers(...up(e.x, e.y, e.r), 3, e.color, { speed: 120, size: 4 });
  audio.sfx('hitHeavy', { volume: 0.7, pitch: o ? 1.25 : 0.95 });
  if (G.time > bonkT) { bonkT = G.time + 0.5; floatText(...up(e.x, e.y, e.r * 2 + 26), o ? pick(['BONK!', 'CLONK!', 'STRIKE!']) : pick(['SPLAT!', 'WHUMP!', 'THWACK!']), '#ffe9b0', 17); }
  return (9 + sp * (o ? 0.03 : 0.045)) * (p ? p.stats.dmg : 1);
}
