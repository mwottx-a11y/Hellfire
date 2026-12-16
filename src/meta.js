// Persistent progression: save file, Reliquary upgrades, weapon roster.
import { G, hooks } from './state.js';
import { initCloud, cloudSave, cloudActive } from './cloud.js';

const KEY = 'hellfire_save_v1';

export const UPGRADES = [
  { id: 'vigor', name: 'Ember Heart', icon: 'hp', desc: '+10 maximum health per rank.', costs: [12, 30, 60, 100, 150] },
  { id: 'might', name: 'Stoked Fury', icon: 'damage', desc: '+5% damage per rank.', costs: [20, 50, 90, 140, 210] },
  { id: 'second', name: 'Second Wind', icon: 'secondwind', desc: 'Rise once more when you would fall. One charge per rank.', costs: [50, 160, 360] },
  { id: 'swift', name: 'Twin Step', icon: 'dash', desc: '+1 Dash charge per rank.', costs: [90, 320] },
  { id: 'reservoir', name: 'Deep Well', icon: 'cast', desc: '+1 Cast charge per rank.', costs: [60, 200] },
  { id: 'fortune', name: 'Favoured', icon: 'luck', desc: '+5% chance of rarer boons per rank.', costs: [40, 90, 160, 250] },
  { id: 'keen', name: 'Whetted', icon: 'crit', desc: '+3% Critical chance per rank.', costs: [45, 110, 210] },
  { id: 'purse', name: 'Heavy Purse', icon: 'gold', desc: 'Begin each descent with +30 cinders per rank.', costs: [15, 50, 110] },
  { id: 'respite', name: 'Quiet Embers', icon: 'fountain', desc: 'Restore 3% health per rank on entering a chamber.', costs: [50, 120, 240] },
  { id: 'fated', name: 'Fated Choice', icon: 'reroll', desc: '+1 boon reroll per descent per rank.', costs: [60, 140, 260] },
  { id: 'tithe', name: 'Soul Tithe', icon: 'soulglass', desc: '+12% soulglass found per rank.', costs: [40, 100, 200] },
];

export const WEAPONS = {
  blade: {
    id: 'blade', name: 'Ashbrand', sub: 'The Ember Blade', icon: 'blade', cost: 0,
    desc: 'A balanced three-strike combo with a heavy finisher.', special: 'Cinder Wheel — a whirling slash that hits everything around you.',
  },
  chakram: {
    id: 'chakram', name: 'Halo', sub: 'The Returning Ring', icon: 'chakram', cost: 80,
    desc: 'Hurl a blazing ring that cuts through foes and flies back to your hand.', special: 'Orbit — rings circle you, shredding anything close.',
  },
  fists: {
    id: 'fists', name: 'Cinder Gauntlets', sub: 'The Twin Furnaces', icon: 'fists', cost: 180,
    desc: 'A relentless flurry of close-range blows. Fast, risky, devastating.', special: 'Rising Ember — an invulnerable lunging uppercut.',
  },
};

function fresh() {
  return {
    glass: 0, up: {}, weapons: ['blade'], weapon: 'blade',
    runs: 0, wins: 0, bestTime: 0, kills: 0, deepest: 0,
    penance: 0, maxPenance: 0,
    settings: { music: 0.6, sfx: 0.8, haptics: true, quality: 'auto' },
    seen: {}, talk: 0,
  };
}

let memoryOnly = false;
/** Build a complete meta object from saved data (fills anything a newer version added). */
function normalize(d) {
  const m = Object.assign(fresh(), d);
  m.settings = Object.assign(fresh().settings, d.settings || {});
  m.up = d.up || {}; m.seen = d.seen || {};
  if (!Array.isArray(m.weapons) || !m.weapons.includes('blade')) m.weapons = ['blade'];
  if (!WEAPONS[m.weapon]) m.weapon = 'blade';
  return m;
}
export function loadMeta() {
  let m = fresh();
  try {
    const raw = window.localStorage.getItem(KEY);
    if (raw) m = normalize(JSON.parse(raw));
  } catch (e) { memoryOnly = true; }
  G.meta = m;
  // When hosted as a Claude artifact, a newer cloud copy (another device, cleared storage) replaces the local one.
  initCloud((remote) => {
    const keep = G.meta.settings;
    G.meta = normalize(remote);
    if (G.run) G.meta.settings = keep;
    try { window.localStorage.setItem(KEY, JSON.stringify(G.meta)); } catch (e) { /* ignore */ }
    if (hooks.onMetaChange) hooks.onMetaChange();
  });
  return m;
}
export function saveMeta() {
  G.meta.stamp = Date.now();
  cloudSave();
  if (memoryOnly) return;
  try { window.localStorage.setItem(KEY, JSON.stringify(G.meta)); } catch (e) { memoryOnly = true; }
}
export function wipeMeta() {
  try { window.localStorage.removeItem(KEY); } catch (e) { /* ignore */ }
  const settings = G.meta && G.meta.settings;      // erasing progress keeps sound, quality and the control layout
  G.meta = fresh();
  if (settings) G.meta.settings = settings;
}
export const savesPersist = () => !memoryOnly || cloudActive();

export const rank = (id) => (G.meta && G.meta.up[id]) || 0;
export function nextCost(id) {
  const u = UPGRADES.find((x) => x.id === id);
  const r = rank(id);
  return r >= u.costs.length ? null : u.costs[r];
}
export function buyUpgrade(id) {
  const cost = nextCost(id);
  if (cost === null || G.meta.glass < cost) return false;
  G.meta.glass -= cost;
  G.meta.up[id] = rank(id) + 1;
  saveMeta();
  return true;
}
export function buyWeapon(id) {
  const w = WEAPONS[id];
  if (G.meta.weapons.includes(id) || G.meta.glass < w.cost) return false;
  G.meta.glass -= w.cost;
  G.meta.weapons.push(id);
  G.meta.weapon = id;
  saveMeta();
  return true;
}
/** Penance: optional difficulty tiers unlocked by winning. */
export const penanceMods = (p) => ({ hp: 1 + p * 0.16, dmg: 1 + p * 0.1, glass: 1 + p * 0.25, speed: 1 + p * 0.02 });
