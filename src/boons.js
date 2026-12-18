// Patrons ("the Exiled Flames"), their boons, weapon runes, and the helpers that query what the current run owns.
import { G } from './state.js';
import { shuffle, chance, pick, weighted } from './util.js';

export const RARITY = ['Common', 'Rare', 'Epic', 'Heroic'];
export const RARITY_COLOR = ['#d8d2c4', '#5cb8ff', '#c77dff', '#ffb347'];
export const SLOTS = ['attack', 'special', 'dash', 'cast'];
export const SLOT_NAME = { attack: 'Attack', special: 'Special', dash: 'Dash', cast: 'Cast', passive: 'Blessing', duo: 'Pact' };

export const PATRONS = {
  fire: {
    id: 'fire', name: 'Morrow', title: 'the Pyre-Mother', color: '#ff7a2a', color2: '#ffd166', status: 'Burn',
    blurb: 'Burn — stacking fire that eats the living.',
    quotes: [
      'Burn bright, little Wick. Burn them all.',
      'I mothered every flame in the dark. Even the one that jailed me.',
      'He took my hearth and called it a throne. Take it back.',
      'Do not fear the fire, child. You are the fire.',
    ],
  },
  storm: {
    id: 'storm', name: 'Thren', title: 'the Stormbound', color: '#ffe14a', color2: '#7fe7ff', status: 'Chain',
    blurb: 'Chain lightning that leaps between foes.',
    quotes: [
      'HA! Finally — someone worth striking through!',
      'They chained the sky. The sky is still angry.',
      'Faster, spark! The thunder only follows.',
      'Every link they forged, I will break across their skulls.',
    ],
  },
  frost: {
    id: 'frost', name: 'Ysolde', title: 'the Winter Widow', color: '#8fd8ff', color2: '#e8fbff', status: 'Chill',
    blurb: 'Chill that slows, then freezes solid.',
    quotes: [
      'Hush now. The cold keeps what the fire forgets.',
      'I wept once. It was the last warm thing I did.',
      'Stillness is a kindness. Offer it to them.',
      'He promised me an eternity. I intend to collect.',
    ],
  },
  shadow: {
    id: 'shadow', name: 'Sable', title: 'the Quiet Knife', color: '#b06bff', color2: '#f0a6ff', status: 'Doom',
    blurb: 'Doom marks and merciless critical strikes.',
    quotes: [
      '…',
      'One cut. The right one.',
      'They will not hear you. They never heard me.',
      'A king dies like anyone. Slowly, if you let me help.',
    ],
  },
  blood: {
    id: 'blood', name: 'Garrow', title: 'the Red Glutton', color: '#ff3355', color2: '#ff9aa8', status: 'Rend',
    blurb: 'Rend, lifesteal and reckless strength.',
    quotes: [
      'EAT, small one! The strong are always hungry!',
      'I was a king too. A better one. A fatter one!',
      'Spill it, drink it, wear it. Hah!',
      'Leave nothing on the bone.',
    ],
  },
};
export const PATRON_IDS = Object.keys(PATRONS);

// vals: [common, rare, epic, heroic]. {v} in the description is replaced with the current value.
export const BOONS = {
  // ------------------------------------------------ Morrow (fire)
  f_attack: { patron: 'fire', slot: 'attack', name: 'Searing Strike', vals: [20, 30, 40, 55], desc: 'Your Attack deals +{v}% damage and inflicts Burn.' },
  f_special: { patron: 'fire', slot: 'special', name: 'Pyre Burst', vals: [40, 60, 80, 110], desc: 'Your Special deals +{v}% damage and inflicts 3 Burn.' },
  f_dash: { patron: 'fire', slot: 'dash', name: 'Cinder Trail', vals: [7, 10, 14, 19], desc: 'Your Dash leaves a trail of flame dealing {v} damage per tick.' },
  f_cast: { patron: 'fire', slot: 'cast', name: 'Meteor Seed', vals: [70, 100, 130, 170], desc: 'Your Cast explodes for {v} damage in an area and inflicts 2 Burn.' },
  f_fury: { patron: 'fire', slot: 'passive', name: 'Kindled Fury', vals: [40, 60, 80, 110], desc: 'Burn deals +{v}% damage.' },
  f_pyro: { patron: 'fire', slot: 'passive', name: 'Pyroclasm', vals: [35, 50, 70, 95], desc: 'Burning foes explode on death for {v} damage, spreading Burn.' },
  f_heart: { patron: 'fire', slot: 'passive', name: 'Emberheart', vals: [15, 22, 30, 40], desc: 'Deal +{v}% damage to Burning foes.' },
  // ------------------------------------------------ Thren (storm)
  s_attack: { patron: 'storm', slot: 'attack', name: 'Arc Strike', vals: [9, 13, 18, 24], desc: 'Your Attack chains lightning to nearby foes for {v} damage.' },
  s_special: { patron: 'storm', slot: 'special', name: 'Thunderclap', vals: [28, 40, 55, 75], desc: 'Your Special calls a bolt on each foe hit for {v} damage, stunning briefly.' },
  s_dash: { patron: 'storm', slot: 'dash', name: 'Stormstep', vals: [22, 32, 44, 60], desc: 'Lightning strikes where your Dash begins and ends for {v} damage.' },
  s_cast: { patron: 'storm', slot: 'cast', name: 'Ball Lightning', vals: [9, 13, 18, 24], desc: 'Your Cast is a drifting orb that zaps nearby foes for {v} damage, rapidly.' },
  s_static: { patron: 'storm', slot: 'passive', name: 'Static Charge', vals: [30, 45, 60, 85], desc: 'Every 3.5s, lightning strikes a random foe for {v} damage.' },
  s_over: { patron: 'storm', slot: 'passive', name: 'Overload', vals: [20, 30, 40, 55], desc: 'Lightning deals +{v}% damage and chains to 2 more foes.' },
  s_quick: { patron: 'storm', slot: 'passive', name: 'Quicksilver', vals: [7, 10, 14, 18], desc: 'Move and attack {v}% faster.' },
  // ------------------------------------------------ Ysolde (frost)
  i_attack: { patron: 'frost', slot: 'attack', name: 'Rimeblade', vals: [12, 18, 25, 34], desc: 'Your Attack deals +{v}% damage and inflicts Chill.' },
  i_special: { patron: 'frost', slot: 'special', name: 'Glacial Rend', vals: [35, 50, 70, 95], desc: 'Your Special deals +{v}% damage and inflicts heavy Chill.' },
  i_dash: { patron: 'frost', slot: 'dash', name: 'Frost Wake', vals: [14, 20, 28, 38], desc: 'Your Dash ends in a frost nova dealing {v} damage and Chilling foes.' },
  i_cast: { patron: 'frost', slot: 'cast', name: 'Ice Lance', vals: [60, 85, 115, 155], desc: 'Your Cast pierces every foe in its path for {v} damage with heavy Chill.' },
  i_brittle: { patron: 'frost', slot: 'passive', name: 'Brittle', vals: [35, 50, 70, 95], desc: 'Frozen foes take +{v}% damage.' },
  i_shatter: { patron: 'frost', slot: 'passive', name: 'Shatter', vals: [45, 65, 90, 120], desc: 'When a Frozen foe thaws or dies it shatters for {v} damage around it.' },
  i_comfort: { patron: 'frost', slot: 'passive', name: 'Cold Comfort', vals: [12, 17, 23, 30], desc: 'Take {v}% less damage. Chilled foes attack more slowly.' },
  // ------------------------------------------------ Sable (shadow)
  d_attack: { patron: 'shadow', slot: 'attack', name: 'Death Mark', vals: [30, 44, 60, 82], desc: 'Your Attack inflicts Doom: after a moment, {v} damage.' },
  d_special: { patron: 'shadow', slot: 'special', name: 'Reaping Arc', vals: [65, 95, 130, 175], desc: 'Your Special inflicts Doom: after a moment, {v} damage.' },
  d_dash: { patron: 'shadow', slot: 'dash', name: 'Umbral Step', vals: [40, 60, 80, 110], desc: 'After you Dash, your next strike is a guaranteed Critical dealing +{v}% damage.' },
  d_cast: { patron: 'shadow', slot: 'cast', name: 'Seeking Knives', vals: [24, 34, 46, 62], desc: 'Your Cast looses 3 homing knives for {v} damage each.' },
  d_keen: { patron: 'shadow', slot: 'passive', name: 'Keen Edge', vals: [8, 12, 16, 22], desc: '+{v}% Critical chance.' },
  d_back: { patron: 'shadow', slot: 'passive', name: 'Backstab', vals: [35, 50, 70, 95], desc: 'Deal +{v}% damage striking foes from behind.' },
  d_calm: { patron: 'shadow', slot: 'passive', name: "Killer's Calm", vals: [30, 45, 60, 80], desc: 'Critical hits deal +{v}% more damage.' },
  // ------------------------------------------------ Garrow (blood)
  b_attack: { patron: 'blood', slot: 'attack', name: 'Rending Claws', vals: [15, 22, 30, 40], desc: 'Your Attack deals +{v}% damage and inflicts Rend (foes take +20% damage).' },
  b_special: { patron: 'blood', slot: 'special', name: 'Feast', vals: [35, 50, 70, 95], desc: 'Your Special deals +{v}% damage. Kills with it restore 2 health.' },
  b_dash: { patron: 'blood', slot: 'dash', name: 'Crimson Rush', vals: [26, 38, 52, 70], desc: 'Your Dash tears through foes for {v} damage and inflicts Rend.' },
  b_cast: { patron: 'blood', slot: 'cast', name: 'Leech Orb', vals: [16, 23, 31, 42], desc: 'Your Cast lodges in a foe, draining {v} damage per second and feeding you.' },
  b_vigor: { patron: 'blood', slot: 'passive', name: "Glutton's Vigor", vals: [25, 35, 50, 70], desc: '+{v} maximum health, and heal that much.' },
  b_supper: { patron: 'blood', slot: 'passive', name: 'Last Supper', vals: [30, 45, 60, 80], desc: 'Deal +{v}% damage while below 40% health.' },
  b_marrow: { patron: 'blood', slot: 'passive', name: 'Marrow Feast', vals: [4, 6, 8, 11], desc: 'Restore {v} health whenever you clear a chamber.' },
  // ------------------------------------------------ Pacts (duo boons)
  duo_steam: { patron: 'fire', patron2: 'frost', slot: 'duo', name: 'Steamburst', vals: [90, 90, 90, 90], desc: 'Freezing a Burning foe detonates it for {v} damage in an area.' },
  duo_wild: { patron: 'fire', patron2: 'storm', slot: 'duo', name: 'Wildfire Arc', vals: [1, 1, 1, 1], desc: 'Your lightning inflicts Burn on every foe it touches.' },
  duo_snow: { patron: 'storm', patron2: 'frost', slot: 'duo', name: 'Thundersnow', vals: [60, 60, 60, 60], desc: 'Lightning deals +{v}% damage to Chilled foes and deepens their Chill.' },
  duo_moon: { patron: 'shadow', patron2: 'blood', slot: 'duo', name: 'Blood Moon', vals: [1, 1, 1, 1], desc: 'Critical hits restore 1 health (once per second).' },
  duo_pyre: { patron: 'fire', patron2: 'shadow', slot: 'duo', name: 'Funeral Pyre', vals: [50, 50, 50, 50], desc: 'Doom deals +{v}% damage and erupts, Burning everything nearby.' },
  duo_bite: { patron: 'frost', patron2: 'blood', slot: 'duo', name: 'Frostbite', vals: [1, 1, 1, 1], desc: 'Chilled foes are always Rent.' },
  duo_black: { patron: 'storm', patron2: 'shadow', slot: 'duo', name: 'Black Lightning', vals: [25, 25, 25, 25], desc: 'Your lightning can strike Critically, with +{v}% Critical chance.' },
  duo_boil: { patron: 'fire', patron2: 'blood', slot: 'duo', name: 'Boiling Blood', vals: [100, 100, 100, 100], desc: 'Burn deals +{v}% damage to Rent foes.' },
  // ------------------------------------------------ Wrath blessings
  s_thunder: { patron: 'storm', slot: 'passive', name: 'Thunderhead', vals: [25, 35, 50, 70], desc: 'Your Wrath fills {v}% faster.' },
  b_bloodlust: { patron: 'blood', slot: 'passive', name: 'Bloodlust', vals: [10, 15, 21, 28], desc: 'Unleashing your Wrath restores {v} health.' },
  // ------------------------------------------------ Legendary (offered once you carry two of that patron's boons)
  f_sun: { patron: 'fire', slot: 'passive', legend: true, name: 'Sunfall', vals: [110, 110, 110, 110], desc: 'A foe brought to 8 Burn erupts in a pillar of fire for {v} damage around it.' },
  s_eye: { patron: 'storm', slot: 'passive', legend: true, name: 'Eye of the Storm', vals: [35, 35, 35, 35], desc: 'Your lightning has a {v}% chance to strike the same foe again.' },
  i_zero: { patron: 'frost', slot: 'passive', legend: true, name: 'Absolute Zero', vals: [30, 30, 30, 30], desc: 'Frozen foes below {v}% health shatter at once.' },
  d_reaper: { patron: 'shadow', slot: 'passive', legend: true, name: "Reaper's Due", vals: [40, 40, 40, 40], desc: 'Doom deals +{v}% damage, and passes to the nearest foe when it kills.' },
  b_gorge: { patron: 'blood', slot: 'passive', legend: true, name: 'Gorge', vals: [3, 3, 3, 3], desc: 'Every foe you slay restores {v} health.' },
};
for (const id in BOONS) BOONS[id].id = id;

// Weapon runes (the "Anvil" reward). weapon: null = any.
export const RUNES = {
  r_wide: { weapon: 'blade', name: 'Sweeping Edge', desc: 'Attacks reach 25% farther in a wider arc and deal +10% damage.' },
  r_wave: { weapon: 'blade', name: 'Ember Wave', desc: 'Your third strike hurls a piercing wave of fire.' },
  r_fury: { weapon: 'blade', name: 'Bladestorm', desc: 'Attack 25% faster.' },
  r_spin: { weapon: 'blade', name: 'Maelstrom', desc: 'Cinder Wheel is 35% larger, drags foes inward and strikes twice.' },
  r_split: { weapon: 'chakram', name: 'Triple Halo', desc: 'Throw two extra rings in a fan (60% damage each).' },
  r_return: { weapon: 'chakram', name: 'Return Stroke', desc: 'Rings deal double damage on their way back to you.' },
  r_big: { weapon: 'chakram', name: 'Grand Halo', desc: 'Rings are 60% larger and deal +40% damage.' },
  r_orbit: { weapon: 'chakram', name: 'Eternal Orbit', desc: 'Orbit lasts twice as long and gains an extra ring.' },
  r_quake: { weapon: 'fists', name: 'Quake', desc: 'Every fifth blow releases a shockwave around you.' },
  r_reach: { weapon: 'fists', name: 'Long Arm', desc: 'Blows reach 40% farther and lunge harder.' },
  r_flurry: { weapon: 'fists', name: 'Flurry', desc: 'Attack 30% faster.' },
  r_meteor: { weapon: 'fists', name: 'Meteor Fist', desc: 'Rising Ember deals +80% damage and ends in an explosion.' },
  r_sp_reach: { weapon: 'spear', name: 'Long Reach', desc: 'Thrusts reach 30% farther.' },
  r_sp_sweep: { weapon: 'spear', name: 'Wheel Sweep', desc: 'Your third strike becomes a sweep all around you (+15% damage).' },
  r_sp_trio: { weapon: 'spear', name: 'Trident Hurl', desc: 'Hurl throws two more spears in a fan (60% damage each).' },
  r_sp_pin: { weapon: 'spear', name: 'Pinning Hurl', desc: 'Hurled spears pin foes in place, and their blast is 50% larger.' },
  r_bw_split: { weapon: 'bow', name: 'Split Shot', desc: 'Every shot splits into three (side arrows deal 50%).' },
  r_bw_pierce: { weapon: 'bow', name: 'Heartseeker', desc: 'Every shot pierces and deals +15% damage.' },
  r_bw_rain: { weapon: 'bow', name: 'Ember Rain', desc: 'Volley instead calls a rain of burning arrows on your target.' },
  r_bw_quick: { weapon: 'bow', name: 'Quickdraw', desc: 'Draw 35% faster.' },
  r_hm_after: { weapon: 'hammer', name: 'Aftershock', desc: 'Every blow sends a second, wider shockwave a moment later.' },
  r_hm_leap: { weapon: 'hammer', name: 'Meteor Leap', desc: 'Skyfall lands 40% wider and leaves the ground burning.' },
  r_hm_light: { weapon: 'hammer', name: 'Featherweight', desc: 'Swing 30% faster.' },
  r_hm_stun: { weapon: 'hammer', name: 'Concussion', desc: 'Your blows stun the foes they strike.' },
  r_crit: { weapon: null, name: 'Honed', desc: '+15% Critical chance with all strikes.' },
  r_heavy: { weapon: null, name: 'Weighted', desc: 'Attacks deal +25% damage and hit much harder.' },
  r_swift: { weapon: null, name: 'Featherlight', desc: 'Your Special recharges 35% faster.' },
};
for (const id in RUNES) RUNES[id].id = id;

// ---------------------------------------------------------------------------------------------
// Queries
// ---------------------------------------------------------------------------------------------
export const has = (id) => !!(G.run && G.run.boons[id]);
export function val(id) {
  const b = G.run && G.run.boons[id];
  if (!b) return 0;
  return BOONS[id].vals[b.rarity] * (1 + 0.4 * (b.lvl - 1));
}
export const calcVal = (id, rarity, lvl) => BOONS[id].vals[rarity] * (1 + 0.4 * (lvl - 1));
export const hasRune = (id) => !!(G.run && G.run.runes.includes(id));
/** Patron id occupying a slot, or null. */
export function slotPatron(slot) {
  const id = G.run && G.run.slots[slot];
  return id ? BOONS[id].patron : null;
}
export const slotBoon = (slot) => (G.run && G.run.slots[slot]) || null;
export function fmt(id, rarity, lvl) {
  const v = calcVal(id, rarity, lvl);
  return BOONS[id].desc.replace('{v}', '<b>' + (Math.round(v * 10) / 10) + '</b>');
}
export function ownedPatrons() {
  const s = new Set();
  if (G.run) for (const id in G.run.boons) { s.add(BOONS[id].patron); }
  return s;
}

// ---------------------------------------------------------------------------------------------
// Offers
// ---------------------------------------------------------------------------------------------
function rollRarity(bonus = 0, patron) {
  const tok = G.run && G.run.memento && MEMENTO_PATRON[G.run.memento] === patron ? 0.18 : 0;
  const luck = (G.meta ? G.meta.up.fortune || 0 : 0) * 0.05 + bonus + tok;
  const r = Math.random();
  if (r < 0.03 + luck * 0.25) return 2;
  if (r < 0.15 + luck) return 1;
  return 0;
}

/** Build up to 3 choices for a patron. Each: { id, rarity, lvl, kind: 'new'|'upgrade'|'rarity' } */
export function rollBoonChoices(patron, rarityBonus = 0) {
  const run = G.run;
  const out = [];
  const pool = [];
  const owned = ownedPatrons();
  for (const id in BOONS) {
    const b = BOONS[id];
    if (run.boons[id]) continue;
    if (b.slot === 'duo') {
      const other = b.patron === patron ? b.patron2 : b.patron2 === patron ? b.patron : null;
      if (other && owned.has(other) && owned.has(patron) && chance(0.3)) pool.push([id, 3]);
      continue;
    }
    if (b.patron !== patron) continue;
    if (b.slot !== 'passive' && run.slots[b.slot]) continue;       // slot already taken
    if (b.legend) { if (ownedFrom(patron) >= 2) pool.push([id, 1.4]); continue; }
    pool.push([id, b.slot === 'passive' ? 1 : 2.2]);
  }
  while (out.length < 3 && pool.length) {
    const id = weighted(pool);
    pool.splice(pool.findIndex((p) => p[0] === id), 1);
    const B = BOONS[id];
    out.push({ id, rarity: B.slot === 'duo' || B.legend ? 3 : rollRarity(rarityBonus, patron), lvl: 1, kind: 'new' });
  }
  // fill with upgrades of boons already owned from this patron
  if (out.length < 3) {
    const ups = shuffle(Object.keys(run.boons).filter((id) => BOONS[id].patron === patron && BOONS[id].slot !== 'duo' && !BOONS[id].legend));
    for (const id of ups) {
      if (out.length >= 3) break;
      const cur = run.boons[id];
      if (cur.rarity < 3 && chance(0.5)) out.push({ id, rarity: cur.rarity + 1, lvl: cur.lvl, kind: 'rarity' });
      else out.push({ id, rarity: cur.rarity, lvl: cur.lvl + 1, kind: 'upgrade' });
    }
  }
  return out;
}

/** Choices for a Kindling reward: +1 level (or two) to boons you already own. */
export function rollKindlingChoices() {
  const run = G.run;
  const ids = shuffle(Object.keys(run.boons).filter((id) => BOONS[id].slot !== 'duo' && !BOONS[id].legend && BOONS[id].vals[0] !== BOONS[id].vals[3]));
  return ids.slice(0, 3).map((id) => ({ id, rarity: run.boons[id].rarity, lvl: run.boons[id].lvl + 1, kind: 'upgrade' }));
}

export function rollRuneChoices() {
  const run = G.run;
  const ids = shuffle(Object.keys(RUNES).filter((id) => !run.runes.includes(id) && (RUNES[id].weapon === null || RUNES[id].weapon === run.weapon)));
  // favour weapon-specific runes
  ids.sort((a, b) => (RUNES[a].weapon ? 0 : 1) - (RUNES[b].weapon ? 0 : 1) + (Math.random() - 0.5) * 1.2);
  return ids.slice(0, 3);
}

const MEMENTO_PATRON = { coal: 'fire', spark: 'storm', tear: 'frost', needle: 'shadow', tooth: 'blood' };
export const mementoPatron = (id) => MEMENTO_PATRON[id] || null;
const ownedFrom = (patron) => Object.keys(G.run.boons).filter((id) => BOONS[id].patron === patron || BOONS[id].patron2 === patron).length;

export function grantBoon(choice) {
  const run = G.run;
  const b = BOONS[choice.id];
  if (!run.boons[choice.id] && G.meta && G.meta.stats) {
    const by = G.meta.stats.boonsBy;
    by[b.patron] = (by[b.patron] || 0) + 1;
    if (b.patron2) by[b.patron2] = (by[b.patron2] || 0) + 1;
  }
  run.boons[choice.id] = { rarity: choice.rarity, lvl: choice.lvl };
  if (SLOTS.includes(b.slot)) run.slots[b.slot] = choice.id;
}

/** Random patron, biased toward ones already in the build so synergies come together. */
export function pickPatron(exclude = []) {
  const owned = ownedPatrons();
  const pairs = PATRON_IDS.filter((p) => !exclude.includes(p)).map((p) => {
    const offers = Object.values(BOONS).some((b) => b.patron === p && b.slot !== 'duo' && !G.run.boons[b.id] && (b.slot === 'passive' || !G.run.slots[b.slot]));
    return [p, (owned.has(p) ? 2.2 : 1) * (offers ? 1 : 0.15)];
  });
  return weighted(pairs);
}
export const randomQuote = (patron) => pick(PATRONS[patron].quotes);
