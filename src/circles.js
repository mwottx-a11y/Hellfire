// The Three Circles: nine realms in three descents. A descent is one Circle; beating its last Guardian opens the next.
import { G } from './state.js';
import { SPRITES } from './spritedata.js';
import { loadSprites, releaseSprites } from './sprites.js';

export const CIRCLES = [
  {
    name: 'The Sealed Realms', num: 'I', color: '#ffb35a',
    realms: ['vaults', 'choir', 'court'], bosses: ['gorvak', 'seraphine', 'azhkar'],
    bossMusic: ['boss', 'boss', 'finalboss'],
    blurb: 'The Vaults, the Choir and the Court, sealed by the Ashen King.',
  },
  {
    name: 'The Guttering', num: 'II', color: '#ffc860',
    realms: ['warrens', 'gloam', 'rime'], bosses: ['tallow', 'bryony', 'vigil'],
    bossMusic: ['boss2', 'boss2', 'finale2'],
    blurb: 'Where the King threw away every light he could not keep.',
  },
  {
    name: 'The Lightless Deep', num: 'III', color: '#d8d8ff',
    realms: ['dunes', 'maw', 'lightless'], bosses: ['ossira', 'gullet', 'nox'],
    bossMusic: ['boss3', 'boss3', 'finale3'],
    blurb: 'The bottom of everything, where the dark keeps the First Flame.',
  },
];
export const REALM_IDS = CIRCLES.flatMap((c) => c.realms);
export const BOSS_IDS = CIRCLES.flatMap((c) => c.bosses);

// How much harder, and richer, each Circle is. A Circle starts from a fresh build, so its first realm sits a little
// above Circle I's first realm and its last realm well above Circle I's last; Reliquary ranks bridge the gap.
export const CIRCLE_HP = [1, 1.45, 1.95];
export const CIRCLE_DMG = [1, 1.22, 1.45];
export const CIRCLE_GLASS = [1, 1.6, 2.3];
export const CIRCLE_BUDGET = [0, 2.2, 4.4];

/** How many Circles have been opened (1 = only the first). */
export const circlesOpen = () => Math.min(CIRCLES.length, 1 + ((G.meta && G.meta.circle) || 0));
/** Has Circle c (0-based) been cleared at least once? */
export const circleCleared = (c) => ((G.meta && G.meta.circle) || 0) > c;
/** Realm index across all nine (0..8) for the current descent. */
export const realmOf = (run) => (run.circle || 0) * 3 + Math.min(2, run.biome);
export const realmId = (run) => REALM_IDS[realmOf(run)];

// ------------------------------------------------------------------------------------------------ sheets
// The Guardians' sheets are big (a phone has to hold each one decoded), so only the Circle being descended
// keeps its three in memory. Realm props are small, but they too stay loaded only for the Circle at hand.
const PROP_KINDS = ['pillar', 'column', 'decor', 'urn', 'brazier'];
const circleSheets = (c, bosses) => [...(bosses ? CIRCLES[c].bosses : []), ...CIRCLES[c].realms.flatMap((r) => PROP_KINDS.map((k) => k + '_' + r))].filter((id) => SPRITES[id]);
export const LAZY_SHEETS = new Set(CIRCLES.flatMap((_, c) => circleSheets(c, true)));
let resident = new Set();
export const isResident = (id) => resident.has(id);
/** Keep Circle c's realm props (and, with bosses, its Guardians) loaded; let every other lazy sheet go. */
export function residentCircle(c, bosses) {
  c = Math.max(0, Math.min(CIRCLES.length - 1, c | 0));
  resident = new Set(circleSheets(c, bosses));
  loadSprites([...resident]);
  releaseSprites([...LAZY_SHEETS].filter((id) => !resident.has(id)));
}
/** The Circle the Gate is set to (the deepest open one until the player picks). */
export const gateCircle = () => Math.min(circlesOpen() - 1, Math.max(0, G.meta.gateCircle === undefined ? circlesOpen() - 1 : G.meta.gateCircle | 0));
