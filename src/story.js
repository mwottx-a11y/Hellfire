// The story: embers of the Ashen King's memory found in the dark, the people who gather at the Hearth,
// and what the Guardians say each time Wick comes back down.
//
// The spine (revealed slowly, in pieces):
//   Mother Soot kept the First Flame. Long ago she lit a candle from it and called it Azhkar, "little light".
//   Azhkar grew into the Ashen King. Afraid the dark would swallow the Flame, he carried it down below and
//   sealed the realms. She did not follow. When his light left the world, she lit one more candle from the
//   still-warm stub of his wick: Wick. Every Guardian half-recognises him; the King knows exactly who he is.
import { G, hooks } from './state.js';
import { pick } from './util.js';
import { saveMeta, giveMemento, MEMENTOS } from './meta.js';
import { audio } from './audio.js';
import { ui } from './ui.js';
import { BOSS_IDS, circlesOpen } from './circles.js';

export const REALM_NAMES = ['the Cinder Vaults', 'the Drowned Choir', 'the Ashen Court',
  'the Tallow Warrens', 'the Gloam Garden', 'the Rime Clockworks', 'the Ossuary Dunes', 'the Crimson Maw', 'the Lightless Throne'];
const PRE = 'vckwgrdml';         // memory id prefix per realm

// ------------------------------------------------------------------------------------------------ memories
export const MEMORIES = [
  { id: 'v0', realm: 0, title: 'The First Lighting', lines: [
    'Before the realms had names there was one fire, and a woman who kept it.',
    'She lit a candle from it, the first that was not the First, and carried it in her apron while it learned to burn.',
    'She called it Azhkar. In the old tongue: little light.',
  ] },
  { id: 'v1', realm: 0, title: 'The Chainmaker', lines: [
    'The candle grew. It asked for walls, and she gave it the Vaults. It asked for keepers, and it had chains forged for them.',
    '"So that nothing is ever lost," it said.',
    'She thought that sounded kind. She did not ask what the chains were for.',
  ] },
  { id: 'v2', realm: 0, boss: true, portrait: 'gorvak', title: "Gorvak's Oath", lines: [
    'Gorvak was the first warden. He swore to the young king on his own chains: nothing leaves, nothing enters.',
    'He kept the oath long after he forgot who he had sworn it to.',
    'He is keeping it still.',
  ] },
  { id: 'c0', realm: 1, title: 'The Hymn of Kindling', lines: [
    'The Choir sang the fires awake at every dusk. The Hymn had a verse for every flame in the realms.',
    'The last verse was for the First: "And the first light, lost, shall be carried home by the last."',
    'The king came to hate that verse more than anything.',
  ] },
  { id: 'c1', realm: 1, title: 'The Flood', lines: [
    'When the singers would not stop, the king opened the cisterns beneath the Choir.',
    'The water rose to the galleries, then the lofts, then the bells.',
    'Seraphine sang the last verse until the water reached her mouth. Then she sang it under the water.',
  ] },
  { id: 'c2', realm: 1, boss: true, portrait: 'seraphine', title: 'The Exile', lines: [
    'Five stood against him: Morrow, Thren, Ysolde, Sable and Garrow.',
    'He did not kill them. He gave each a splinter of the First Flame, enough to burn for ever and never enough to come home, and cast them out of the realms.',
    'They have been looking for a way back ever since. They think it might be you.',
  ] },
  { id: 'k0', realm: 2, title: 'The Throne of Ash', lines: [
    'He built his throne from the ash of every candle that went out in his realms.',
    'He sat on it so that he would remember, every day, what happens to a light that is left alone.',
  ] },
  { id: 'k1', realm: 2, title: 'The Last Message', lines: [
    'One message left the Court before he sealed the Gate. Seven words, burned into a cinder:',
    '"Mother, come down. I fear the dark."',
    'It reached the Hearth. Someone kept it in an apron pocket for a very long time. No one ever answered it.',
  ] },
  { id: 'k2', realm: 2, boss: true, portrait: 'azhkar', title: 'The Name', lines: [
    'He did not steal the First Flame. He carried it down into the dark because he was afraid it would go out without him.',
    'The woman who lit him did not follow. When his light left the world, she had only the stub of his wick, still warm.',
    'So she lit one more candle from it. She called that one Wick.',
  ] },
  // ---- Circle II: the Guttering, where he threw away what he could not keep
  { id: 'w0', realm: 3, title: 'The Spent Candles', lines: [
    'Every candle that guttered in the realms was carried down here. The King could not bear to see them thrown away.',
    'So he had them stacked in the dark, row on row, wick to wick.',
    'They were stacked so long they melted into one another. Then into one appetite.',
  ] },
  { id: 'w1', realm: 3, title: "The Chandler's Bargain", lines: [
    'Old Tallow was the King\'s chandler. He was told to keep the spent candles safe.',
    'He kept them the only way he could think of: inside himself.',
    'He is still hungry. Spent light is never quite enough.',
  ] },
  { id: 'w2', realm: 3, boss: true, portrait: 'tallow', title: 'A Mouthful of Light', lines: [
    'When Tallow fell, a hundred little flames spilled out of him and rose like sparks from a bonfire.',
    'Far above, at the Hearth, a hundred cold candles flickered for a moment.',
    'Mother Soot looked up from the pyre and did not say anything.',
  ] },
  { id: 'g0', realm: 4, title: 'The Garden of Dead Lights', lines: [
    'He planted the lights that had gone out, as if they were bulbs.',
    'He hoped that in the dark they might root, and come up again in spring.',
    'There is no spring below the Court.',
  ] },
  { id: 'g1', realm: 4, title: 'The Gardener', lines: [
    'Bryony grew whatever he asked: lanterns on stems, glowing caps, lights that would never need a hand to tend them.',
    'They need no tending because they are not quite alive.',
    'She stopped minding a long time ago.',
  ] },
  { id: 'g2', realm: 4, boss: true, portrait: 'bryony', title: 'What She Planted', lines: [
    'Under Bryony\'s hat, in the soil of her own back, grew one seed she never let anyone see.',
    'It came from the Hearth: a seed of the pyre\'s own wood, given to a young king by an old woman.',
    'He gave it to his gardener and said: grow me another mother. She is still trying.',
  ] },
  { id: 'r0', realm: 5, title: 'The Frozen Hour', lines: [
    'Every fire has an hour when it goes out.',
    'The King found the clock that keeps those hours, and stopped it at one minute to midnight.',
  ] },
  { id: 'r1', realm: 5, title: "The Clockmaker's Vigil", lines: [
    'Vigil was built to wind the clock. When the King froze it, Vigil kept winding, and winding, and winding.',
    'The ice on him is not from the cold.',
    'It is from standing in the same minute for a thousand years.',
  ] },
  { id: 'r2', realm: 5, boss: true, portrait: 'vigil', title: 'Midnight', lines: [
    'When Vigil fell, the clock struck. One minute late. A thousand years late.',
    'Somewhere below the clocks, something that had waited exactly that long opened one white eye.',
    'He had not frozen the hour to keep the Flame burning. He froze it to keep the dark asleep.',
  ] },
  // ---- Circle III: the Lightless Deep
  { id: 'd0', realm: 6, title: 'The Ossuary', lines: [
    'Below the clocks the realms give way to sand.',
    'Every grain of it is bone: the bones of lights that burned out long before the First was kindled.',
  ] },
  { id: 'd1', realm: 6, title: 'The Riddle', lines: [
    'Ossira guards the way down with one riddle: what is brightest when it is about to go out?',
    'Everyone who has answered has said "a candle".',
    'Everyone who has answered is sand.',
  ] },
  { id: 'd2', realm: 6, boss: true, portrait: 'ossira', title: 'The Answer', lines: [
    'The King told Ossira the answer himself, on his way down.',
    'It was never "a candle". It was "a mother, watching".',
    'She has been waiting ever since for someone else to get it right.',
  ] },
  { id: 'm0', realm: 7, title: 'The Hungering Deep', lines: [
    'Past the dunes there is no floor of stone. There is flesh, warm and breathing.',
    'It goes down a very long way.',
  ] },
  { id: 'm1', realm: 7, title: 'Swallowed', lines: [
    'The King came this far with the First Flame. The Maw swallowed him whole.',
    'He cut his way out with a blade of ash, and left the blade behind. Part of his crown, too.',
    'He was smaller afterwards. Everyone is.',
  ] },
  { id: 'm2', realm: 7, boss: true, portrait: 'gullet', title: 'The Throat of the Dark', lines: [
    'Gullet was never a beast. It was a door: the throat of something far larger, opening and closing on its own.',
    'You have gone through it now.',
    'There is no light past this point except the one you carry.',
  ] },
  { id: 'l0', realm: 8, title: 'The Lightless Throne', lines: [
    'At the bottom of everything there is a throne no one built.',
    'The dark sits on it, because the dark was here first.',
  ] },
  { id: 'l1', realm: 8, title: 'The Cage', lines: [
    'The King did not lose the First Flame. He traded it.',
    'The dark would keep the Flame, and in return it would stay down here, and never climb to the Hearth where an old woman tended her pyre.',
    'He locked the bargain in a cage on its chest. He thought he was keeping her safe.',
  ] },
  { id: 'l2', realm: 8, boss: true, portrait: 'nox', title: 'Carried Home', lines: [
    'When Nox unravels, the cage falls open. The First Flame is very small. It is warm, and it knows your name.',
    '"And the first light, lost, shall be carried home by the last."',
    'You are the last candle she ever lit. It was always going to be you.',
  ] },
];
const MEM = Object.create(null);
for (const m of MEMORIES) MEM[m.id] = m;
export const memById = (id) => MEM[id];

const S = () => G.meta.story;
export const flag = (f) => !!(G.meta && G.meta.story && G.meta.story.flags[f]);
export function setFlag(f) { S().flags[f] = true; }
export const hasMemory = (id) => !!(G.meta && S().mem.includes(id));
const memCount = () => S().mem.length;
const kills = (id) => (G.meta.stats.bossKills[id] || 0);

/** The next ember waiting in this realm's chambers (the third is the Guardian's to give), or null. */
export function nextMemory(realm) {
  const pre = PRE[realm];
  for (const i of [0, 1]) if (!hasMemory(pre + i)) return pre + i;
  return null;
}

/** Add a memory and show it. `done` runs when the card is dismissed (or at once if it was already known). */
export function grantMemory(id, done) {
  const s = S();
  if (!MEM[id] || s.mem.includes(id)) { if (done) done(); return false; }
  s.mem.push(id); s.newMem = (s.newMem || 0) + 1;
  saveMeta();
  audio.sfx('memory');
  ui.memory(MEM[id], s.mem.length, MEMORIES.length, done);
  return true;
}

// ------------------------------------------------------------------------------------------------ people
const NPCS = {
  keeper: { name: 'Mother Soot', portrait: 'keeper' },
  ilsa: { name: 'Ilsa the Chainsmith', portrait: 'ilsa' },
  ondine: { name: 'Ondine, the Last Voice', portrait: 'ondine' },
  peddler: { name: 'Vex, the Coin-Eyed', portrait: 'peddler' },
};

// Conversations play once each, first eligible first. When none is waiting the character says an ambient line.
const TALKS = {
  keeper: [
    { id: 'k_intro', when: () => true, lines: [
      'There you are, little Wick. Burned down to the nub and still smouldering. Good.',
      'Before the realms had names there was one fire, the First Flame. The Ashen King carried it down into the dark, and every hearth above has been dying since.',
      'Three realms lie between you and it. The Exiled Flames will find you on the way. They hate him more than they love you. Take their gifts anyway.',
      'The Gate is behind you. I will keep the pyre lit.',
    ] },
    { id: 'k_reveal', when: () => hasMemory('k2'), after: () => setFlag('revelation'), lines: [
      'So you found that one too. Sit down, little Wick.',
      'Yes. I lit him. My first candle. I carried him in my apron until he could burn on his own, and I called him Azhkar. Little light.',
      'He took the First Flame because he was afraid the dark would swallow it. He asked me to come with him. I did not.',
      'When his light went out of the world, all I had left was the stub of his wick. Still warm. So I lit you from it.',
      'He sent me seven words once. I never answered. Go down again, Wick. Not only to beat him. To tell him I am sorry.',
    ] },
    { id: 'k_death1', when: () => G.meta.runs >= 1 && G.meta.lastResult === 'death', lines: [
      'Snuffed. Do not make that face. Every candle gutters.',
      'The pyre remembers your shape, child. As long as it burns, so do you. That is the bargain.',
      'Spend your soulglass, fill your pockets with spite, and go again.',
    ] },
    { id: 'k_gorvak', when: () => flag('met_gorvak') && !flag('gorvak'), lines: [
      'You met the Warden. Gorvak was a good jailer once. He still is. That is the trouble.',
      'He swore an oath on his own chains: nothing leaves the Vaults. He has kept it so long he has forgotten who he swore it to.',
      'Keep moving around him. He is slow to start and slower to stop.',
    ] },
    { id: 'k_ilsa', when: () => flag('ilsa'), lines: [
      'Gorvak fell? Then the Vaults will be loud tonight.',
      'And you brought someone home. Ilsa. I knew her when her hands were not scars yet.',
      'She made every chain down there. Be kind to her. She has been wearing them ever since.',
    ] },
    { id: 'k_mem1', when: () => memCount() >= 1, lines: [
      'You found an ember that was not yours. A memory. The dark is full of them.',
      'His, mostly. Kings leave pieces of themselves wherever they have been cruel.',
      'Collect them if you like. Just do not expect me to read them with you.',
    ] },
    { id: 'k_seraphine', when: () => flag('met_seraphine') && !flag('seraphine'), lines: [
      'The Choir\'s last saint. She sang until the water reached her mouth, and then she kept singing.',
      'Do not let her finish the high verse. And do not listen to the words. They are older than you.',
    ] },
    { id: 'k_ondine', when: () => flag('ondine'), lines: [
      'You quieted the Choir. And the girl came back with you. Ondine.',
      'Someone ought to remember the words. Better her than me.',
    ] },
    { id: 'k_azhkar', when: () => flag('met_azhkar') && !flag('azhkar'), lines: [
      'So. You have seen him.',
      'Did he speak to you? No, do not tell me. Whatever he said, he is a liar. Kings are.',
      'Go back down and take the Flame from him. That is all you need to know. For now.',
    ] },
    { id: 'k_win', when: () => flag('azhkar'), lines: [
      'You did it. You actually... oh, do not look so pleased. He will rekindle. Kings always do.',
      'Did he say anything? At the end?',
      'No. Of course not. Rest by the pyre a while. Then go again.',
    ] },
    { id: 'k_mem6', when: () => memCount() >= 6, lines: [
      'Six embers now. Ondine has been reading them aloud. I have asked her not to.',
      'Some things are meant to burn down quietly, Wick.',
    ] },
    { id: 'k_mem9', when: () => memCount() >= 9, lines: [
      'Nine embers. Every piece of himself he left lying in the Sealed Realms.',
      'Ondine says there is a verse for this. "And the first light, lost, shall be carried home by the last." I always hated that verse.',
      'I think I was wrong to.',
    ] },
    { id: 'k_circle2', when: () => circlesOpen() >= 2, lines: [
      'The Court is broken open. I felt it in the pyre, like a draught under a door.',
      'Below him lies the Guttering. Every candle that ever went out, every light he could not bear to throw away, he carried down there instead.',
      'Some of them were mine. Do not look at me like that. Go down, little Wick. Bring back anything that is still warm.',
    ] },
    { id: 'k_tallow', when: () => flag('met_tallow') && !flag('tallow'), lines: [
      'Old Tallow. He was the King\'s chandler. Now he is the King\'s appetite.',
      'He eats light, Wick. You are light. Do the arithmetic, and then do not let him.',
    ] },
    { id: 'k_bryony', when: () => flag('met_bryony') && !flag('bryony'), lines: [
      'The gardener. She was kind once, in the way of people who talk to plants more than to people.',
      'Do not stand still in her beds. Things grow very quickly there, and not all of them are flowers.',
    ] },
    { id: 'k_vigil', when: () => flag('vigil'), lines: [
      'The clock struck. I heard it from here, Wick. The whole Hearth heard it.',
      'Something is awake down there that was not before. I think he froze that clock for my sake.',
    ] },
    { id: 'k_circle3', when: () => circlesOpen() >= 3, lines: [
      'There is a place below the clocks where nothing was ever lit.',
      'He went there with the Flame. He did not come back up with it.',
      'I should have followed him. I am too old now. You are not.',
    ] },
    { id: 'k_nox', when: () => flag('nox'), lines: [
      'You... you brought it home.',
      'It is so small. It was always so small. Give it here.',
      'No. Keep it. Burn with it. I have kept enough fires.',
    ] },
  ],
  ilsa: [
    { id: 'i_intro', when: () => true, after: () => gift('whetstone'), lines: [
      'You. Small, bright, stubborn. You broke the Warden\'s ring, and my shackle with it.',
      'I\'m Ilsa. I made every chain in the Vaults. Seemed like honest work, until I saw what he hung on them.',
      'Here, my old whetstone. Keep your edge on it. And tell the old woman I need a forge.',
    ] },
    { id: 'i_forge', when: () => true, lines: [
      'Forge is lit. I can make you two things the Vaults taught me: a bow that sings, and a hammer that doesn\'t.',
      'Emberstring and Anvilfall. They\'re on the rack. Bring soulglass for the metal and I\'ll do the rest.',
    ] },
    { id: 'i_gorvak', when: () => kills('gorvak') >= 2, lines: [
      'Gorvak was never cruel. He was thorough. In the Vaults that\'s worse.',
      'Every time you put him down he gets back up and counts his keys. One fewer every time. I think he\'s starting to notice.',
    ] },
    { id: 'i_mark', when: () => hasMemory('v1'), lines: [
      'Every chain I ever made has a mark under the last link. A little flame. I thought it was my maker\'s mark.',
      'Turns out it was his. The King wanted to own even the things that held people down.',
    ] },
    { id: 'i_ondine', when: () => flag('ondine'), lines: [
      'That singer you brought back hums while I work. Off-key.',
      'I don\'t hate it. Don\'t tell her.',
    ] },
    { id: 'i_win', when: () => flag('azhkar'), lines: [
      'You hit the King with my steel? Good. Tell me where. I want to know what to sharpen.',
    ] },
    { id: 'i_reveal', when: () => flag('revelation'), lines: [
      'Soot told you, then. About him. About you.',
      'For what it\'s worth, kid: you\'re not the stub of anybody. You\'re the brightest thing I ever forged for.',
    ] },
    { id: 'i_guttering', when: () => circlesOpen() >= 2, lines: [
      'The Guttering, they call it. Wax and rot and frozen clocks.',
      'Someone forged those clocks. Good brass, better than mine. I\'d like a word with whoever it was.',
    ] },
    { id: 'i_vigil', when: () => flag('vigil'), lines: [
      'A clockwork knight with clock hands for blades? That\'s not a guardian. That\'s a showing-off.',
      'Still. Lovely work. Shame you broke it.',
    ] },
    { id: 'i_deep', when: () => circlesOpen() >= 3, lines: [
      'Nothing I make has ever been past the clocks. Take the best of it anyway.',
      'If the dark down there has hands, hit them first.',
    ] },
  ],
  ondine: [
    { id: 'o_intro', when: () => true, after: () => gift('note'), lines: [
      'You pulled me out of the water. I had been singing so long I forgot to breathe.',
      'I\'m Ondine, the last voice of the Choir. I remember every verse of the Hymn of Kindling, even the one he drowned us for.',
      'Bring me the embers you find below. I\'ll keep them in the Chronicle, where no one can drown them again.',
      'And take this. A note from the last verse. Hum it when you\'re angry. It carries.',
    ] },
    { id: 'o_verse', when: () => true, lines: [
      'The last verse of the Hymn is for the First Flame: "And the first light, lost, shall be carried home by the last."',
      'The King hated it. I always thought he was afraid of losing the Flame. Now I wonder who he thought "the last" would be.',
    ] },
    { id: 'o_soot', when: () => memCount() >= 3, lines: [
      'Mother Soot never comes to the lectern. Not once.',
      'She knows what\'s in the Chronicle. I think she has known for a very long time.',
    ] },
    { id: 'o_teacher', when: () => kills('seraphine') >= 2, lines: [
      'Seraphine was my teacher. She said I sang flat. She was right.',
      'When she fights you she isn\'t trying to drown you. She\'s trying to finish the song.',
    ] },
    { id: 'o_mem5', when: () => memCount() >= 5, lines: [
      'These embers are his. Why would a king leave pieces of himself scattered in the dark?',
      'Unless he wanted someone to find them. Someone who would carry them home.',
    ] },
    { id: 'o_reveal', when: () => flag('revelation'), lines: [
      'So the verse was about you. "Carried home by the last."',
      'Sorry. I\'ll stop humming it at you. Mostly.',
    ] },
    { id: 'o_garden', when: () => hasMemory('g2'), lines: [
      'The gardener\'s ember. He asked her to grow him another mother.',
      'Don\'t tell Soot. Or do. I think she already knows.',
    ] },
    { id: 'o_riddle', when: () => hasMemory('d2'), lines: [
      '"A mother, watching." That\'s the answer to the sphinx\'s riddle.',
      'I\'ve been singing it at the lectern all week. Soot keeps finding reasons to walk past.',
    ] },
    { id: 'o_end', when: () => flag('nox'), lines: [
      'You finished the verse. Carried home, by the last.',
      'I\'ll sing it properly now. In tune, even. Probably.',
    ] },
  ],
};

const AMBIENT = {
  keeper: [
    'Snuffed again? Hush. I relit you, did I not?',
    'You went deeper that time. I could hear the Vaults complaining.',
    'Dying is only walking home the short way, child.',
    'Do not scowl at me. Scowl at whoever killed you. Then go and kill them back.',
    'The Reliquary is hungry and your pockets are jingling. I am only saying.',
    'I have swept up a great many heroes, Wick. You are the first who keeps un-sweeping.',
    'The Oathstone keeps its own counsel. Make it a promise and it will pay you for keeping it.',
    'If you are going to hit the dummies, hit them properly.',
    ['Ilsa has been banging on that anvil since dawn. There is no dawn down here. She does not care.', () => flag('ilsa')],
    ['Ondine sings at the lectern when she thinks I am asleep. I am never asleep.', () => flag('ondine')],
    ['Mm. You smell of someone else\'s fire. Did Morrow get her hooks in you?', () => G.meta.runs > 2],
  ],
  ilsa: [
    'A weapon\'s only as good as the arm. Go hit the dummies.',
    'Anvilfall is heavy. Swing it like you mean it, or don\'t swing it.',
    'Hold the bowstring until it flashes. Then let go. Not before. Not after.',
    'The spear is for people who like their friends close and their enemies four feet away.',
    'Strike as you come out of a dash. Hits harder. Don\'t ask me why; I just make them.',
    'The pyre\'s the only fire down here that doesn\'t want anything from you. Soot, on the other hand.',
  ],
  ondine: [
    'The Chronicle remembers everything you bring it. Even the things that hurt.',
    'Thren tried to teach me a storm-song once. The lectern still smells of lightning.',
    'Every Wrath you call is a verse of someone\'s anger. Make sure some of it is yours.',
    'I keep a page for every foe you\'ve slain. I have run out of pages twice.',
  ],
  peddler: [
    'Everything has a price, spark. Yours is very reasonable.',
    'Don\'t touch what you can\'t afford. Actually, touch it. Then afford it.',
    'The big one behind that door? Bad for business. Do kill it.',
    'Cinders in, miracles out. I love honest work.',
    'I\'d wish you luck, but I sell that.',
    'Mementos? Sentimental junk. I\'d buy them. No? Your loss.',
    'I knew a king once. Terrible tipper.',
    ['Heard the Chainsmith got out. Bad for my blade business. Good for my bandage business.', () => flag('ilsa')],
    ['Family business, is it? Never sell to relatives, I always say. They expect discounts.', () => flag('revelation')],
  ],
};

function gift(id) {
  if (giveMemento(id)) {
    audio.sfx('rescue');
    ui.toast('Memento: ' + MEMENTOS[id].name, MEMENTOS[id].desc + ' Carry it from the Shrine.', 4200);
  }
}

const nextTalk = (who) => (TALKS[who] || []).find((c) => !S().seen[c.id] && c.when());
/** Does this character have something new to say? (Shown as a "!" over them.) */
export const hasNewTalk = (who) => !!(G.meta && nextTalk(who));

export function talkTo(who) {
  const N = NPCS[who], c = nextTalk(who), s = S();
  if (c) {
    s.seen[c.id] = true; saveMeta();
    ui.talk(N.name, N.portrait, c.lines, () => { if (c.after) { c.after(); saveMeta(); } });
    return;
  }
  const pool = AMBIENT[who].filter((a) => !Array.isArray(a) || a[1]());
  const n = s.banter[who] || 0;
  s.banter[who] = n + 1; saveMeta();
  const a = pool[n % pool.length];
  ui.talk(N.name, N.portrait, [Array.isArray(a) ? a[0] : a]);
}

// ------------------------------------------------------------------------------------------------ guardians
const BOSS_LINES = {
  gorvak: {
    first: 'No flame leaves my keeping.',
    again: ['Back again, spark? The chains remember your weight.', 'I swore an oath. You swore nothing. That is why you lose.'],
    beaten: ['Ilsa is gone. Who will mend my chains now?', 'Nothing leaves the Vaults. Nothing but you.', 'I counted my keys. One is missing. Was it you?'],
    known: ['So she told you whose wick you burn on. It changes nothing. Nothing leaves.'],
    death: ['The oath... holds...', 'Count... the keys...', 'Nothing... leaves...'],
  },
  seraphine: {
    first: 'Sing with us. Sink with us.',
    again: ['I remember you. You told us to stop singing.', 'The water is so cold without the hymn, little flame.'],
    beaten: ['Ondine always sang flat. Did she tell you?', 'Do you know the last verse? He hated it.', 'Again, then. From the top.'],
    known: ['You burn like he did. Before the throne. Before the dark.'],
    death: ['The water... is warm...', 'Finish... the verse...', 'Sing it... for me...'],
  },
  azhkar: {
    first: 'Kneel, little candle. Every light is mine.',
    again: ['You burn on my wick. Did she tell you that?', 'Ask the old woman what she kept in her apron.'],
    beaten: ['Again? Then burn bright, little brother.', 'She lit you from what was left of me. Did you think you were new?'],
    known: ['So she told you. Did she send an answer? No. She never does.', 'Seven words, little brother. She never answered seven words.'],
    death: ['Tell her... the dark is not so bad...', 'I will be waiting... little brother...', 'Carry it... home...'],
  },
  tallow: {
    first: 'Ooh. A fresh one. Still burning at both ends.',
    again: ['Back for seconds? So am I.', 'I can smell your wick from here, little snack.'],
    beaten: ['You gave me terrible indigestion last time. Worth it.', 'Every candle ends up here eventually. You are just early.'],
    known: ['Soot\'s last candle. She sent me plenty of your brothers, you know. Cold ones.'],
    death: ['Too... rich...', 'Save me... a bite...', 'Burp.'],
  },
  bryony: {
    first: 'Oh, a new bulb! Let us see what you grow into.',
    again: ['Back in my beds? You must like the soil.', 'Hold still, dear. I only want a cutting.'],
    beaten: ['You trampled my beds last time. I replanted them with your ash.', 'Everything that falls here takes root. Even you, eventually.'],
    known: ['He asked me to grow him a mother. I am still trying, dear.'],
    death: ['Water... the beds...', 'It will come up... in spring...', 'Prune me... back...'],
  },
  vigil: {
    first: 'You are late. Everyone is late. It is one minute to midnight.',
    again: ['The same minute, little flame. It is always the same minute.', 'Tick. Tock. You again.'],
    beaten: ['You broke my hands last time. I rewound them.', 'I have counted this minute a billion times. Now you are in every count.'],
    known: ['He froze the hour for her sake. Do not make me let it strike.'],
    death: ['Mid... night...', 'Let it... strike...', 'Tick...'],
  },
  ossira: {
    first: 'Answer, or be sand. What is brightest when it is about to go out?',
    again: ['Still guessing? So many candles. So much sand.', 'The little flame again. The riddle again.'],
    beaten: ['You fought well. You still answered wrongly.', 'It is not a candle. Think, little flame.'],
    known: ['You know the answer now. Say it to her, not to me.'],
    death: ['A mother... watching...', 'Correct...', 'Pass... little flame...'],
  },
  gullet: {
    first: 'MORE.',
    again: ['MORE LIGHT.', 'BACK INTO THE THROAT, LITTLE FLAME.'],
    beaten: ['YOU TASTED OF ASH. TASTE AGAIN.', 'EVERYTHING GOES DOWN. EVERYTHING.'],
    known: ['THE KING CUT HIS WAY OUT TOO. HE WAS SMALLER AFTER.'],
    death: ['...hungry...', '...down... you go...', '...more...'],
  },
  nox: {
    first: 'So she sent the last one. How small you are.',
    again: ['Again, little light. I am patient. I was here first.', 'Every flame goes out. I only have to wait.'],
    beaten: ['You opened my cage once. I closed it again. I always close it.', 'He traded the Flame so I would never climb. What will you trade?'],
    known: ['She kept a pyre burning so I would have nothing up there to eat. Clever old woman.'],
    death: ['The dark... was here... first...', 'Carry it... then...', 'Go... home...'],
  },
};

/** What a Guardian says as the fight opens, depending on how often Wick has met and beaten them. */
export function bossQuote(id, fallback) {
  const L = BOSS_LINES[id];
  if (!L || !G.meta) return fallback;
  const meets = G.meta.stats.bossMeets[id] || 0;
  if (flag('revelation') && kills(id) > 0) return pick(L.known.concat(L.beaten));
  if (kills(id) > 0) return pick(L.beaten);
  return meets <= 1 ? L.first : pick(L.again);
}
export const bossDeathLine = (id) => (BOSS_LINES[id] ? pick(BOSS_LINES[id].death) : '');

/** Called when the fight begins. */
export function onBossMet(id) {
  const st = G.meta.stats;
  st.bossMeets[id] = (st.bossMeets[id] || 0) + 1;
  setFlag('met_' + id);
  saveMeta();
}

/** Called once the Guardian's room is clear. Returns a function that shows any story beats, then calls done. */
export function onBossDown(id, done) {
  const st = G.meta.stats;
  const first = !(st.bossKills[id] > 0);
  st.bossKills[id] = (st.bossKills[id] || 0) + 1;
  setFlag(id);
  saveMeta();
  if (!first) { done(); return; }
  const realm = BOSS_IDS.indexOf(id);
  const steps = [];
  if (realm >= 0) steps.push((next) => grantMemory(PRE[realm] + '2', next));
  const mem = { gorvak: 'key', seraphine: 'shell', azhkar: 'crown', tallow: 'wick', bryony: 'seed', vigil: 'hand', ossira: 'ankh', gullet: 'fang', nox: 'cage' }[id];
  if (mem && giveMemento(mem)) steps.push((next) => { ui.toast('Memento: ' + MEMENTOS[mem].name, MEMENTOS[mem].desc, 4200); next(); });
  if (id === 'gorvak' && !flag('ilsa')) steps.push((next) => {
    setFlag('ilsa'); saveMeta(); audio.sfx('rescue');
    ui.storyCard({ kicker: 'Freed from the Vaults', title: 'Ilsa the Chainsmith', portrait: 'ilsa', color: '#ff9a4a',
      lines: ['Gorvak\'s ring of keys clatters to the floor. One of them fits the shackle on the smith who made it.', 'Ilsa will be waiting at the Last Hearth. She can forge new weapons.'],
      button: 'Onward', onDone: next });
  });
  if (id === 'seraphine' && !flag('ondine')) steps.push((next) => {
    setFlag('ondine'); saveMeta(); audio.sfx('rescue');
    ui.storyCard({ kicker: 'Risen from the Choir', title: 'Ondine, the Last Voice', portrait: 'ondine', color: '#7ff0e8',
      lines: ['As the hymn breaks, a girl surfaces from the flooded stalls, still singing under her breath.', 'Ondine will be waiting at the Last Hearth. She keeps the Chronicle of everything you find.'],
      button: 'Onward', onDone: next });
  });
  // the fall of a Circle's last Guardian breaks the floor open onto the next Circle
  if (id === 'azhkar') steps.push((next) => {
    audio.sfx('story');
    ui.storyCard({ kicker: 'Circle II opens', title: 'The Guttering', color: '#ffc860',
      lines: ['His hands are empty. The First Flame is not here.', 'As the Ashen King falls, the floor of his Court cracks open, and warm, waxy air breathes up from below.', 'Below the Court lies the Guttering: every light he could not bear to throw away. The Gate will take you there now.'],
      button: 'Onward', onDone: next });
  });
  if (id === 'vigil') steps.push((next) => {
    audio.sfx('story');
    ui.storyCard({ kicker: 'Circle III opens', title: 'The Lightless Deep', color: '#d8d8ff',
      lines: ['The clock strikes midnight, a thousand years late.', 'Below the gears the floor falls away into sand, and dark, and something very large that has just woken up.', 'The First Flame is down there. The Gate will take you now.'],
      button: 'Onward', onDone: next });
  });
  const run = (i) => (i < steps.length ? steps[i](() => run(i + 1)) : done());
  run(0);
}

// ------------------------------------------------------------------------------------------------ prologue
export function prologue(done) {
  const s = S();
  if (s.seen.prologue) { done(); return; }
  s.seen.prologue = true; saveMeta();
  audio.sfx('story');
  ui.storyCard({
    kicker: 'Hellfire', title: 'The Last Hearth', color: '#ffb35a', cls: 'prologue',
    lines: [
      'Before the realms had names, there was the First Flame.',
      'The Ashen King carried it down into the dark, and one by one the fires of the world began to fail.',
      'At the Last Hearth, an old woman cupped the final warm stub she had kept, and lit one more candle.',
      'She called it Wick.',
    ],
    button: 'Wake', onDone: done,
  });
}

/** The line under the victory banner. */
export function victoryLine(circle = 0) {
  if (circle === 1) return 'The Frozen Hour strikes at last. Below the clocks, the dark opens one white eye.';
  if (circle === 2) return 'Nox unravels and the cage falls open. The First Flame is small and warm, and it knows your name. Carry it home.';
  if (flag('revelation')) return 'Azhkar falls. You tell him what she never could. He listens, then points down, into the dark below his throne.';
  return 'Azhkar falls, and his hands are empty. The First Flame is not here. Below the Court, something is breathing.';
}

// ------------------------------------------------------------------------------------------------ old saves
// A save from before the story existed: infer what the player has already done so the world agrees with it.
hooks.migrateStory = (m, noStory) => {
  if (!noStory) return;
  const s = m.story, st = m.stats;
  if (m.seen && m.seen.intro) s.seen.k_intro = true;
  if (m.runs > 0) s.seen.prologue = true;
  const reach = (d) => (m.deepest || 0) >= d;
  if (reach(5)) s.flags.met_gorvak = true;
  if (reach(7)) {
    s.flags.gorvak = s.flags.ilsa = true; st.bossKills.gorvak = Math.max(1, st.bossKills.gorvak || 0);
    if (!s.mem.includes('v2')) s.mem.push('v2');
    if (!m.mementos.includes('key')) m.mementos.push('key');
  }
  if (reach(12)) s.flags.met_seraphine = true;
  if (reach(14)) {
    s.flags.seraphine = s.flags.ondine = true; st.bossKills.seraphine = Math.max(1, st.bossKills.seraphine || 0);
    if (!s.mem.includes('c2')) s.mem.push('c2');
    if (!m.mementos.includes('shell')) m.mementos.push('shell');
  }
  if (reach(19)) s.flags.met_azhkar = true;
  if (m.wins > 0) {
    s.flags.azhkar = true; st.bossKills.azhkar = Math.max(m.wins, st.bossKills.azhkar || 0);
    if (!s.mem.includes('k2')) s.mem.push('k2');
    if (!m.mementos.includes('crown')) m.mementos.push('crown');
  }
  s.newMem = s.mem.length;
};
