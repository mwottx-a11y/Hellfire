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
  spear: {
    id: 'spear', name: 'Pyrelance', sub: 'The Long Ember', icon: 'spear', cost: 120,
    desc: 'Long thrusts that keep foes at bay, ending in a lunging skewer.', special: 'Hurl — throw a burning spear that bursts where it lands.',
  },
  bow: {
    id: 'bow', name: 'Emberstring', sub: 'The Sunset Bow', icon: 'bow', cost: 200, req: 'ilsa',
    desc: 'Hold to draw, release to loose. Let go in the flash for a perfect, piercing shot.', special: 'Volley — a fan of seven burning arrows.',
  },
  hammer: {
    id: 'hammer', name: 'Anvilfall', sub: 'The Hearthbreaker', icon: 'hammer', cost: 260, req: 'ilsa',
    desc: 'Slow, crushing blows that shake the floor and scatter crowds.', special: 'Skyfall — leap onto a foe and land like a falling anvil.',
  },
};
export const WEAPON_IDS = Object.keys(WEAPONS);

// Keepsakes: one may be carried into each descent. `from` says how it is earned (shown while it is still locked).
export const MEMENTOS = {
  thimble: { name: "Soot's Thimble", icon: 'memento', color: '#ffb35a', desc: '+20 maximum health.', from: 'A gift from Mother Soot.' },
  key: { name: "Warden's Key", icon: 'key', color: '#e8c27a', desc: 'The first blow that lands on you in each chamber does no harm.', from: 'Defeat Gorvak.' },
  whetstone: { name: "Ilsa's Whetstone", icon: 'forge', color: '#ff9a4a', desc: 'Your Attack deals +15% damage.', from: 'Earn Ilsa\'s trust.' },
  shell: { name: "Cantor's Shell", icon: 'memento', color: '#5cf0d8', desc: 'Your Cast recharges 35% faster.', from: 'Defeat Seraphine.' },
  note: { name: "Ondine's Note", icon: 'memento', color: '#7ff0e8', desc: 'Your Wrath fills 30% faster.', from: 'Earn Ondine\'s trust.' },
  crown: { name: 'Crown Shard', icon: 'boss', color: '#c060ff', desc: 'You deal +10% damage, and +15% more to Guardians.', from: 'Defeat the Ashen King.' },
  coin: { name: "Vex's Lucky Coin", icon: 'cinders', color: '#ffd54a', desc: '+35% cinders from every source.', from: 'Fulfil the Oath of the Slayer.' },
  coal: { name: "Morrow's Coal", icon: 'fire', color: '#ff7a2a', desc: 'Your first boon is Morrow\'s, and her boons are more often Rare.', patron: 'fire', from: 'Fulfil Morrow\'s Oath.' },
  spark: { name: "Thren's Spark", icon: 'storm', color: '#ffe14a', desc: 'Your first boon is Thren\'s, and his boons are more often Rare.', patron: 'storm', from: 'Fulfil Thren\'s Oath.' },
  tear: { name: "Ysolde's Tear", icon: 'frost', color: '#8fd8ff', desc: 'Your first boon is Ysolde\'s, and her boons are more often Rare.', patron: 'frost', from: 'Fulfil Ysolde\'s Oath.' },
  needle: { name: "Sable's Needle", icon: 'shadow', color: '#b06bff', desc: 'Your first boon is Sable\'s, and her boons are more often Rare.', patron: 'shadow', from: 'Fulfil Sable\'s Oath.' },
  tooth: { name: "Garrow's Tooth", icon: 'blood', color: '#ff3355', desc: 'Your first boon is Garrow\'s, and his boons are more often Rare.', patron: 'blood', from: 'Fulfil Garrow\'s Oath.' },
};
for (const id in MEMENTOS) MEMENTOS[id].id = id;
/** Is this memento carried on the current descent (or equipped, at the Hearth)? */
export const memento = (id) => !!G.meta && (G.run ? G.run.memento : G.meta.memento) === id;
export function ownsMemento(id) { return !!(G.meta && G.meta.mementos.includes(id)); }
export function giveMemento(id) {
  const m = G.meta;
  if (!MEMENTOS[id] || m.mementos.includes(id)) return false;
  m.mementos.push(id);
  if (!m.memento) m.memento = id;
  saveMeta();
  return true;
}
/** Weapons that are locked behind the story (Ilsa forges them). */
export const weaponLocked = (id) => !!(WEAPONS[id].req && !(G.meta.story && G.meta.story.flags[WEAPONS[id].req]));

function fresh() {
  return {
    glass: 0, up: {}, weapons: ['blade'], weapon: 'blade',
    runs: 0, wins: 0, bestTime: 0, kills: 0, deepest: 0,
    penance: 0, maxPenance: 0,
    settings: { music: 0.6, sfx: 0.8, haptics: true, quality: 'auto', gore: 'full' },
    seen: {}, talk: 0,
    mementos: ['thimble'], memento: 'thimble', oaths: {},
    stats: { kills: 0, bossKills: {}, bossMeets: {}, boonsBy: {}, flawless: 0, wraths: 0, deaths: 0, weaponsUsed: {}, winsPen: 0 },
    story: { flags: {}, seen: {}, mem: [], newMem: 0, banter: {} },
  };
}

let memoryOnly = false;
/** Build a complete meta object from saved data (fills anything a newer version added). */
function normalize(d) {
  const m = Object.assign(fresh(), d);
  m.settings = Object.assign(fresh().settings, d.settings || {});
  m.up = d.up || {}; m.seen = d.seen || {};
  if (!Array.isArray(m.weapons) || !m.weapons.includes('blade')) m.weapons = ['blade'];
  m.weapons = m.weapons.filter((w) => WEAPONS[w]);
  if (!WEAPONS[m.weapon] || !m.weapons.includes(m.weapon)) m.weapon = 'blade';
  const f = fresh();
  m.stats = Object.assign(f.stats, d.stats || {});
  for (const k of ['bossKills', 'bossMeets', 'boonsBy', 'weaponsUsed']) m.stats[k] = Object.assign({}, (d.stats && d.stats[k]) || {});
  if (!d.stats) m.stats.kills = m.kills || 0;
  m.story = Object.assign(f.story, d.story || {});
  for (const k of ['flags', 'seen', 'banter']) m.story[k] = Object.assign({}, (d.story && d.story[k]) || {});
  m.story.mem = Array.isArray(m.story.mem) ? m.story.mem.slice() : [];
  m.mementos = Array.isArray(d.mementos) ? d.mementos.filter((x) => MEMENTOS[x]) : ['thimble'];
  if (!m.mementos.includes('thimble')) m.mementos.unshift('thimble');
  if (m.memento && !m.mementos.includes(m.memento)) m.memento = 'thimble';
  if (d.memento === undefined) m.memento = 'thimble';
  m.oaths = Object.assign({}, d.oaths || {});
  if (hooks.migrateStory) hooks.migrateStory(m, !d.story);
  return m;
}
export function loadMeta() {
  let m = normalize({});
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
  G.meta = normalize({});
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
  if (G.meta.weapons.includes(id) || G.meta.glass < w.cost || weaponLocked(id)) return false;
  G.meta.glass -= w.cost;
  G.meta.weapons.push(id);
  G.meta.weapon = id;
  saveMeta();
  return true;
}
/** Penance: optional difficulty tiers unlocked by winning. */
export const penanceMods = (p) => ({ hp: 1 + p * 0.16, dmg: 1 + p * 0.1, glass: 1 + p * 0.25, speed: 1 + p * 0.02 });
