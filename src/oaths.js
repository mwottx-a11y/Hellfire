// Oaths: long-term goals sworn at the Oathstone. Each pays soulglass or a memento when fulfilled.
import { G } from './state.js';
import { saveMeta, giveMemento, MEMENTOS } from './meta.js';

const st = () => G.meta.stats;
const patronOath = (id, patron, name, memento) => ({
  id, name: name + '\'s Oath', icon: patron, desc: `Accept ${12} of ${name}'s boons.`, goal: 12,
  prog: () => st().boonsBy[patron] || 0, reward: { memento },
});

export const OATHS = [
  { id: 'hunter', name: 'Oath of the Hunter', icon: 'skull', desc: 'Slay 150 foes.', goal: 150, prog: () => st().kills, reward: { glass: 40 } },
  { id: 'warden', name: 'Break the Warden', icon: 'key', desc: 'Defeat Gorvak.', goal: 1, prog: () => st().bossKills.gorvak || 0, reward: { glass: 60 } },
  { id: 'fury', name: 'Oath of Fury', icon: 'wrath', desc: 'Unleash Wrath 12 times.', goal: 12, prog: () => st().wraths, reward: { glass: 60 } },
  { id: 'grace', name: 'Oath of Grace', icon: 'dash', desc: 'Clear 15 chambers without being hit.', goal: 15, prog: () => st().flawless, reward: { glass: 80 } },
  { id: 'arms', name: 'Oath of Arms', icon: 'anvil', desc: 'Descend with 4 different weapons.', goal: 4, prog: () => Object.keys(st().weaponsUsed).length, reward: { glass: 80 } },
  patronOath('p_fire', 'fire', 'Morrow', 'coal'),
  patronOath('p_storm', 'storm', 'Thren', 'spark'),
  patronOath('p_frost', 'frost', 'Ysolde', 'tear'),
  patronOath('p_shadow', 'shadow', 'Sable', 'needle'),
  patronOath('p_blood', 'blood', 'Garrow', 'tooth'),
  { id: 'saint', name: 'Silence the Saint', icon: 'shrine', desc: 'Defeat Seraphine.', goal: 1, prog: () => st().bossKills.seraphine || 0, reward: { glass: 100 } },
  { id: 'remember', name: 'Oath of Remembrance', icon: 'memory', desc: 'Recover 5 Embers of Memory.', goal: 5, prog: () => G.meta.story.mem.length, reward: { glass: 100 } },
  { id: 'slayer', name: 'Oath of the Slayer', icon: 'skull', desc: 'Slay 1,000 foes.', goal: 1000, prog: () => st().kills, reward: { memento: 'coin' } },
  { id: 'king', name: 'Unthrone the King', icon: 'boss', desc: 'Defeat the Ashen King.', goal: 1, prog: () => st().bossKills.azhkar || 0, reward: { glass: 200 } },
  { id: 'penance', name: 'Oath of Penance', icon: 'skull', desc: 'Win a descent at Penance 1 or higher.', goal: 1, prog: () => st().winsPen, reward: { glass: 150 } },
  { id: 'all', name: 'The Whole Story', icon: 'book', desc: 'Recover all 9 Embers of Memory.', goal: 9, prog: () => G.meta.story.mem.length, reward: { glass: 250 } },
];

export const oathDone = (o) => !!G.meta.oaths[o.id];
export const oathProgress = (o) => Math.min(o.goal, o.prog());
export const oathReady = (o) => !oathDone(o) && o.prog() >= o.goal;
export const anyOathReady = () => !!G.meta && OATHS.some(oathReady);
export const rewardText = (o) => (o.reward.memento ? 'Memento: ' + MEMENTOS[o.reward.memento].name : o.reward.glass + ' soulglass');

/** Claim a fulfilled oath. Returns the reward given, or null. */
export function claimOath(id) {
  const o = OATHS.find((x) => x.id === id);
  if (!o || !oathReady(o)) return null;
  G.meta.oaths[id] = true;
  if (o.reward.glass) G.meta.glass += o.reward.glass;
  if (o.reward.memento) giveMemento(o.reward.memento);
  saveMeta();
  return o.reward;
}
