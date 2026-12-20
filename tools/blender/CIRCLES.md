# The Three Circles: art and sound spec

Hellfire grows from three realms to nine, in three Circles of three. Each descent is one Circle; beating a Circle's
last Guardian unlocks the next. This file is the brief for the new characters, realms and music. The game code is
written against the ids, frames, states and anchors below, so keep them exactly (you may add anchors or frames, never
rename or drop one; if a frame truly cannot work, say so in your report).

| Circle | # | realm id | name | Guardian id | Guardian | new foe |
|---|---|---|---|---|---|---|
| I The Sealed Realms | 1 | vaults | The Cinder Vaults | gorvak | Gorvak, Warden of the Vaults | (exists) |
| | 2 | choir | The Drowned Choir | seraphine | Seraphine, the Hollow Cantor | (exists) |
| | 3 | court | The Ashen Court | azhkar | Azhkar, the Ashen King | (exists) |
| II The Guttering | 4 | warrens | The Tallow Warrens | tallow | Old Tallow, the Glutton of Wicks | snuffer |
| | 5 | gloam | The Gloam Garden | bryony | Bryony, the Gloam Gardener | puffcap |
| | 6 | rime | The Rime Clockworks | vigil | Vigil, the Frozen Hour (Circle finale) | gearling |
| III The Lightless Deep | 7 | dunes | The Ossuary Dunes | ossira | Ossira, the Bone Sphinx | scarab |
| | 8 | maw | The Crimson Maw | gullet | Gullet, the Hungering Deep | gnasher |
| | 9 | lightless | The Lightless Throne | nox | Nox, the Hunger Below the Flame (final) | shade |

Story in one breath: the Ashen King carried the First Flame down and sealed the realms because he feared the dark.
Below his Court lie the places he threw away what he could not keep (the Guttering: spent candles, a garden of dead
lights, the clocks he froze), and below those the Lightless Deep, where the dark itself waits with the First Flame in
a cage on its chest.

Look for everything: the chibi toon style in [STYLE.md](STYLE.md) (big heads and faces, bright saturated colour, warm
gold accents, plum ink line, a hit frame, one back detail). Whimsy plus menace: adorable but dangerous. Bosses: density
1.7, the boss toon bands `toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3)))`, ground about 0.3,
the boss scowl from STYLE.md's table, and a real back view (the camera sees a boss's back whenever the player is north
of it; see `chars/seraphine.py`'s rose window and veil for the bar). Foes: density 2.2.
Every frame in every direction must fit its cell with no `reaches the edge` warning.

## Realm palettes (the game's `BIOMES` uses these; props and textures must match)

| realm | floor / floor2 | wall face / low / top | trim | inlay (glow accent) | hazard / hot | fire (3) | flavour |
|---|---|---|---|---|---|---|---|
| warrens | #5e5040 / #4c4032 | #3e3226 / #5e4c38 / #8a7454 | #c8a468 | #ffc860 | #ffc43a / #fff4c0 | #ff9a2a #ffd060 #fff6d0 | caverns of melted candle wax: cream and ivory wax drips over sooty stone, honey-amber glow, half-burnt candle stubs everywhere, soot stains |
| gloam | #2e4030 / #243426 | #1e2c22 / #2e4232 / #4e6a4a | #6a8a5a | #b8ff5a | #7ae03a / #e0ffa0 | #6ad02a #c0ff6a #f0ffe0 | an overgrown garden of dead lights: mossy flagstones, roots, glowing lime mushrooms and violet bulb-flowers, trellises |
| rime | #4a5a6c / #3c4a5a | #2c3a4a / #465a6e / #7a90a8 | #c8a060 (brass) | #bfeaff | #9adcff / #f4fdff | #6ac8ff #bfeaff #ffffff | a frozen clocktower: frosted blue tiles, brass gears and cogs set in the floor, icicles, clock faces, hoarfrost |
| dunes | #7a6448 / #6a5438 | #4a3a28 / #6a5438 / #9a8060 | #d8b070 | #ffd060 | #4a7aff / #c8d8ff | #3a6aff #8ab0ff #e8f0ff | a buried bone city: bone-sand, ochre sandstone, gold and lapis inlay, ribs and skulls half sunk in sand, blue soulfire |
| maw | #5a2a34 / #4a2028 | #3a141c / #5a2430 / #8a3a48 | #c87080 | #ff6a8a | #c8e040 / #f4ffb0 | #ff3a5a #ff8aa0 #ffe0e8 | the inside of a vast beast: glossy pink-crimson flesh, ribbed walls, bone-tooth pillars, veins, acid-green bile |
| lightless | #2a2a34 / #22222a | #18181f / #26262f / #44445a | #8a8aa0 | #f0f0ff | #1a1a2a / #d8d8ff | #e8e8ff #ffffff #ffffff | the bottom of everything: black glassy stone, silver-white veins and starlight, a few gold glints, shadow pools rimmed with white |

## Guardians (bosses)

All float or stand with feet on z = 0 at the origin, as in chars/. `r` is the gameplay radius in game px; size the
model to it like the existing bosses (gorvak r 37 is about 9 units tall; seraphine r 31). STATES map the game's AI
states to frames; the game shows 'hit' itself.

### tallow: Old Tallow, the Glutton of Wicks (warrens, r 40)
A huge, lumpy, melted-candle ogre who has eaten a thousand little lights. Body: a squat pillar of cream and ivory wax
(#f3e2c0, honey #e8a840 drips) sagging into a skirt of drips at the floor, sooty black (#3a2a2a) around the mouth and
fingertips. A crown of four or five candle stubs of different heights stuck in his head, each with a short black wick
and a small glowing tip (the game adds live flames at the wick anchors). Beady glowing honey eyes, a huge grin with
stubby wax teeth, stubby arms, a stained napkin bib tied round his neck, and a giant brass fork in one hand.
Back: a ladle and a brass candle-snuffer hanging from a cord across his back, wax drips down the spine.
Frames: idle, walk0-3 (a heavy waddle), windup, spit (mouth open, lobbing), inhale (leaning back, mouth gaping, cheeks
in), chomp (lunging forward, jaws snapping shut), leap (airborne belly-flop: balled up, arms up), recover, roar, hit.
STATES = idle, windup, spit, inhale, chomp, leap, recover, roar. WALK = walk0-3.
Anchors: mouth, belly, handL, handR, wick0, wick1, wick2, wick3 (tips of the crown candles; as many as there are,
at least 3).

### bryony: Bryony, the Gloam Gardener (gloam, r 32)
A tall, sly witch-gardener. A huge glowing mushroom-cap hat (violet #7a3ad0 with lime #b8ff5a spots, glowing gills
underneath), a pale-green face with long-lashed scheming eyes and a crooked smile, a mossy green cloak hemmed with
leaves, gardening gloves, and enormous brass pruning shears held in both hands. Back: a small garden grows on her back
and cloak (glowing mushrooms, two or three lantern bulb-flowers on curling stems).
Frames: idle, walk0-3 (a gliding shuffle under the cloak), windup, snip (shears thrust forward, blades open),
sow (both arms flung out, scattering seeds), root (crouched, both hands pressed to the ground), recover, roar, hit.
STATES = idle, windup, snip, sow, root, recover, roar. WALK = walk0-3.
Anchors: shears (between the blade tips), handL, handR, cap (top of the hat), face, bulb (the brightest lantern bulb).

### vigil: Vigil, the Frozen Hour (rime, r 30, Circle II finale)
A clockwork knight-clockmaker frozen at the last minute before midnight. Head: a big round clock face (white enamel
under frosted glass, twelve gold hour dots) whose two clock hands form angry slanted brows; two small glowing ice-blue
dial eyes below them and a grille mouth. Body: brass (#d8a850) and frosted blue (#bfe8ff) plate over deep navy
(#203050), icicles hanging from the shoulders and hem, a glass window in the chest with a swinging golden pendulum,
long arms ending in two great clock-hand blades (one long, one short). Floats a little above the floor or stands on
a pendulum tip. Back: a large brass wind-up key in his back, and a frosted cape of gears.
Frames: idle, walk0-3 (stiff gliding), windup, sweep (blade arms swung wide across), toll (chest thrust out, arms
back, as if striking the hour), rewind (twisted mid-spin, arms wrapped), recover, roar, hit.
STATES = idle, windup, sweep, toll, rewind, recover, roar. WALK = walk0-3.
Anchors: face (clock centre), handL, handR (blade tips), pendulum (the bob in his chest), key (wind-up key), crown.

### ossira: Ossira, the Bone Sphinx (dunes, r 36)
A chibi sphinx: a lion-cat body of ivory bone plates (#efe2c4) with a striped gold-and-lapis headdress (nemes,
gold #e0a030, lapis #2a4aa0), a cute but haughty cat face (big slit-pupil eyes, little fangs), a gold collar, small
folded bone wings, a long tail ending in an ankh-shaped tuft. Four legs; sits and pounces.
Back: the wings, the striped headdress tail and a gold scarab on her spine.
Frames: idle (seated, tail curling), walk0-3 (a prowl), windup (crouched, rump up), pounce (airborne, paws out),
riddle (sitting tall, one paw raised, eyes and forehead gem glowing), sand (head low, paws digging, spraying sand),
recover, roar, hit.
STATES = idle, windup, pounce, riddle, sand, recover, roar. WALK = walk0-3.
Anchors: eyes, mouth, gem (forehead), tail (tip), back.

### gullet: Gullet, the Hungering Deep (maw, r 38)
A giant worm rising out of the floor: only the front segment shows, from a ring of torn flesh on the floor (z = 0)
up to its head. Glossy pink-crimson segments (#e06a7a, darker #a02040 between them), a round lamprey mouth ringed
with bone teeth (#f4ead0), two big angry eyes on top of its head with heavy brows, drool, and a glowing acid-green
(#c8ff4a) throat. Back: barbed bone spines down its back, and a few old swords and spears stuck in its hide.
Frames: idle (swaying), windup (rearing back), bite (lunging forward low, mouth wide), spit (mouth open upward,
throat glowing), submerge (mostly sunk: only the top of the head and eyes above the flesh ring), emerge (bursting
straight up, mouth to the sky), recover, roar, hit. No walk.
STATES = idle, windup, bite, spit, submerge, emerge, recover, roar. WALK = [].
Anchors: mouth, eyes, throat.

### nox: Nox, the Hunger Below the Flame (lightless, r 34, the final Guardian)
The dark itself, floating. A tall cloak of shadow (#14141c with violet-grey highlights) whose ragged hem fades into
wisps above the floor, long thin arms with big clawed hands, a pale porcelain crescent-moon mask for a face (hollow
glowing white eyes, a too-wide thin smile, a hairline crack), and a corona of black thorny rays rimmed in gold behind
its head (an eclipse). On its chest a small iron birdcage holding a golden flame: the First Flame (model the cage and
a small glowing gold core; the game adds the live flame). Back: the corona, and the cloak's back shows a white
crescent sigil and a long torn tail.
Frames: idle, windup, grasp (both arms reaching forward, hands open), eclipse (arms wrapped round itself, mask
glowing), crescent (one arm swept across, throwing), recover, roar, hit. Floats; no walk.
STATES = idle, windup, grasp, eclipse, crescent, recover, roar. WALK = [].
Anchors: face, cage (the First Flame), handL, handR, crown (top of the corona).

## New foes (density 2.2)

| id | name | realm | r | look | frames (beyond idle, walk0-3, hit) | STATES | anchors |
|---|---|---|---|---|---|---|---|
| snuffer | Snuffer | warrens | 13 | a hunched little wax goblin under a huge brass candle-snuffer cone hat; glowing eyes peeking out | windup (crouched, cone lifted high), attack (cone slammed down over the floor), recover | idle, windup, attack, recover | eye, cone |
| puffcap | Puffcap | gloam | 14 | a waddling mushroom: big violet cap with lime glowing spots, a grumpy face under the cap, stubby legs | windup (cap puffed up, cheeks full), attack (cap squashed down, puffing) | idle, windup, attack | cap, mouth |
| gearling | Gearling | rime | 13 | a frosted clockwork mouse-beetle in brass and ice blue with a big wind-up key on its back, angry dial eyes | windup (crouched, key spinning), attack (charging, leaning forward), dazed | idle, windup, attack, dazed | key, eye |
| scarab | Bone Scarab | dunes | 13 | a bone-ivory beetle with a gold-and-lapis scarab shell and big mandibles | windup, attack (reared up, mandibles open), burrow (sunk in the floor, only the shell top showing) | idle, windup, attack, burrow | eye, mandible |
| gnasher | Gnasher | maw | 14 | a walking mouth: a pink ball that is mostly gums and teeth, one big eye on top, stubby legs | windup (mouth gaping), attack (chomp, lunging) | idle, windup, attack | mouth, eye |
| shade | Shade | lightless | 12 | Wick's shadow: a black wax candle-kin with a black flame-hood, hollow white eyes and a white wick, floating | windup (arm back holding a white crescent), attack (throwing), blink (dissolving into wisps) | idle, windup, attack, blink | hand, eyes, flame |

## Hub folk and critters (density 2.2)

| id | what | r | frames | STATES | anchors |
|---|---|---|---|---|---|
| candlekin | a small, round, stout candle person (Wick's kin): a plump pillar of neutral cream wax (the game tints it), a simple happy face, stubby arms, no flame modelled | 11 | idle, walk0-3, wave (one arm up), sit (sitting on the floor), talk (mouth open, gesturing), hit | idle | flame (top of the wick), mouth |
| taper | a tall, thin taper-candle person, a little prim, a dripping wax shawl; same neutral wax | 10 | idle, walk0-3, wave, sit, talk, hit | idle | flame, mouth |
| rat | a cinder rat: plump, big ears, long tail, neutral grey-brown (the game tints it per realm) | 6 | idle, walk0-3 (scurry), hit | idle | eye |
| moth | a fluffy moth with big feathery antennae and soft wings; neutral cream (tinted) | 6 | fly0-3 (wing beats), hit | idle | body |

For candlekin, taper, rat and moth keep the main colours light and neutral, because the game tints them. Sizes:
candlekin about as tall as Wick's body without the hood (Wick span is in chars/wick.py), taper a head taller.

## Music (src/audio.js)

One looping procedural track per realm, in the style of the existing TRACKS (each a different key, mode, tempo and
lead instrument, and an intensity layer for fights):
`warrens` (sticky, lumbering, comic-grotesque), `gloam` (eerie, lush, a creeping waltz), `rime` (clockwork, ticking,
music-box over strings), `dunes` (exotic scale, hand drums, a desert pulse), `maw` (wet, pounding, a heartbeat bass),
`lightless` (sparse, vast, a single fragile melody). Guardian tracks: `boss2` (Circle II Guardians), `finale2` (Vigil),
`boss3` (Circle III Guardians), `finale3` (Nox: the biggest, most heroic piece in the game, with the First Flame's
motif). Optional new effects: `clockTick`, `chomp`, `sporePuff`, `waxSplat`, `sandBurst`, `shadowWhoosh`.
