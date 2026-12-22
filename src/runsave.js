// The descent in progress, kept on this device. Phones throw background tabs away without asking, so a run is
// written down at every chamber door and again once the chamber is won: at worst you replay one fight.
import { G } from './state.js';
import { BOONS, RUNES } from './boons.js';
import { WEAPONS } from './meta.js';
import { CIRCLES } from './circles.js';

const KEY = 'hellfire_run_v1', VERSION = 1;
const FIELDS = ['weapon', 'circle', 'biome', 'room', 'boons', 'slots', 'runes', 'anvils', 'anvilOffered', 'cinders', 'cindersEarned', 'glass', 'kills',
  'dmgDealt', 'dmgTaken', 'time', 'secondWind', 'rerolls', 'bonusHp', 'penance', 'spec', 'exits', 'rooms', 'memento', 'wrath', 'wraths', 'memOffered', 'dodges'];

/** cleared: 0 = the fight is still ahead, 1 = won but the reward is not taken yet, 2 = the doors are open. */
export function saveRun(cleared = 0) {
  const run = G.run, p = G.player;
  if (!run || !p || p.dead || run.won) return;
  const s = { v: VERSION, cleared, hp: Math.ceil(p.hp), cast: p.castCharges };
  for (const k of FIELDS) s[k] = run[k];
  try { window.localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) { /* storage may be unavailable */ }
}
/**
 * The page is being hidden, perhaps for good: bring the save up to date if the chamber is already won, so cinders still
 * in the air at the last save are not lost. Not in the shop, where coming back would refill the fountain.
 */
export function touchRun() {
  const run = G.run;
  if (!run || G.mode !== 'run' || G.trans || run.spec.kind === 'shop' || run.spec.kind === 'final') return;
  if (run.phase === 'doors') saveRun(2);
  else if (run.phase === 'cleared' || (run.phase === 'reward' && G.interactables.some((i) => i.kind === 'reward' && !i.dead))) saveRun(1);
}
export function clearRun() { try { window.localStorage.removeItem(KEY); } catch (e) { /* ignore */ } }

/** The saved descent, or null when there is none this version of the game can continue. */
export function savedRun() {
  try {
    const s = JSON.parse(window.localStorage.getItem(KEY) || 'null');
    if (!s || s.v !== VERSION || !WEAPONS[s.weapon] || !CIRCLES[s.circle] || !s.spec || !Array.isArray(s.exits) || !(s.hp > 0)) return null;
    if (!(s.biome >= 0 && s.biome < 3) || Object.keys(s.boons).some((id) => !BOONS[id]) || s.runes.some((id) => !RUNES[id])) return null;
    return s;
  } catch (e) { return null; }
}
export function restoreFields(run, s) { for (const k of FIELDS) if (s[k] !== undefined) run[k] = s[k]; return run; }
