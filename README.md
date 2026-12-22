# Hellfire

An original isometric action roguelite for phones (and desktop browsers). You are Wick, a small flame.
The Ashen King stole the First Flame and sealed it below nine realms in three Circles. Go and take it back.

No build step and no runtime dependencies: about 15,000 lines of plain JavaScript modules.
The world, effects, icons, music and sound are drawn and synthesised at runtime. The characters
are small 3D models, scripted and rendered in Blender, shipped as sprite sheets in
`assets/sprites/` (see `tools/blender/README.md`).

## Play

Any static file server works:

```
python3 -m http.server 8000
# then open http://localhost:8000 on your phone or desktop
```

It can also be hosted as-is on GitHub Pages or any static host. On a phone, use "Add to Home
Screen" for a full-screen app.

It always plays in **landscape**: held upright, the whole game is turned sideways on the screen.

A descent is saved at every chamber door and again when a chamber is won, so the game can be closed at any
time: the title screen and the Gate Below then offer to continue it.

### Controls

| | Touch | Keyboard / mouse |
|---|---|---|
| Move | drag anywhere on the left | WASD / arrows |
| Attack | blade button (hold to keep swinging) | J, Z or left click |
| Special | upper-left action button | K, X or right click |
| Dash | » button | Space or Shift |
| Cast | upper-right action button | L, Q or C |
| Wrath | the round button above Special, once it blazes | R or V |
| Interact | the attack button turns into a hand | E, F or Enter |
| Pause / build | pause button, or tap your boon icons | Esc or P |

Touch play auto-aims at the nearest foe. With a mouse you aim with the cursor. Movement follows the screen:
pushing the stick up walks Wick up the screen, whichever way that is in the room.

On a touch screen the five action buttons can be moved and resized: **Pause → Controls → Move & resize buttons**, then drag
each one to where your thumb rests. The movement area switches to whichever
side the attack button is not on, so dragging the buttons to the left gives a left-handed layout.

## The loop

- **The Last Hearth** (home) is four rooms, joined by doors in their north walls and causeways back
  off their south edges. Candle folk live there: they wander, sit by the pyre, cheer at the training
  yard and chatter. A "!" over a door means someone behind it has something new.
  - **The Hearth**: the pyre, **Mother Soot**, and the Gate Below.
  - **The Sanctum**: the **Reliquary** (permanent upgrades for soulglass, with deeper ranks and new
    relics as each Circle opens), the **Shrine of Mementos** (carry one keepsake into each descent) and
    the **Oathstone** (twenty long-term goals that pay soulglass or mementos).
  - **The Forge**: weapons, **Ilsa the Chainsmith** once she is freed from the Vaults (she forges the bow
    and hammer), and a training yard with three dummies that can't die and a damage-per-second readout.
  - **The Archive**: the **Chronicle** (Embers of Memory and records), **Ondine, the Last Voice** once
    she rises from the Choir, and the **Hall of Guardians**: a plinth for each of the nine, which gets a
    stone likeness once that Guardian has fallen.
- **Three Circles** of three realms each, nine Guardians in all. A descent is one Circle: three realms
  of seven chambers (five fights, a peddler's shop with a healing font, then a Guardian). Beating a
  Circle's last Guardian opens the next one at the Gate; deeper Circles hit harder and pay more.
  - **I, the Sealed Realms**: the Cinder Vaults, the Drowned Choir, the Ashen Court
    (Gorvak, Seraphine, the Ashen King Azhkar).
  - **II, the Guttering**: the Tallow Warrens, the Gloam Garden, the Rime Clockworks
    (Old Tallow, Bryony, Vigil).
  - **III, the Lightless Deep**: the Ossuary Dunes, the Crimson Maw, the Lightless Throne
    (Ossira, Gullet, Nox).
- **Rats and moths** share every room. They run from you and go splat if you catch them.
- **Fighting well pays.** Dash *through* a blow for a **close call**: a burst of Wrath, and your next strike is a sure
  critical. Knock foes into walls, or into each other, to hurt them. Chains of quick kills feed Wrath and drop healing.
  Close-range weapons are **braced**: less damage taken mid-swing.
- **Elites** carry one of six traits (Molten, Crackling, Frenzied, Nesting, Fuming, Gilded), and some doors lead to a
  **twisted** chamber (Swarm, Powder Keg, Gold Fever, Overgrown, Crockery), shown on the door and better paid.
- **Boons** come from five exiled patrons (fire, storm, frost, shadow, blood). Each can rewrite
  your Attack, Special, Dash or Cast, or grant a passive blessing. Holding boons from two patrons
  unlocks their Pact. Boons come in four rarities and can be stoked to higher levels.
- **Anvil runes** change how your weapon itself behaves.
- **Wrath** fills as you deal and take damage. Unleash it for the ultimate of the patron you carry the
  most boons from (Pyrefall, Storm Crown, Long Winter, Night of Knives, Feeding Frenzy), or Wick's own
  Flare before any patron has answered. Holding two boons from one patron can bring a **Legendary** boon.
- **Dash strike**: attack right out of a dash for a harder, lunging hit with any weapon.
- **The story** comes in pieces: twenty-seven Embers of Memory (two wait behind doors in each realm, the
  third is the Guardian's to give), conversations at the Hearth, and Guardians whose words change each
  time you return.
- Death sends you home with the soulglass you found. Winning unlocks **Penance** levels: harder
  descents that pay more.

Six weapons: Ashbrand (three-hit blade), the Halo (returning chakram), Cinder Gauntlets (fast
flurry and an uppercut), Pyrelance (long thrusts; throw it and it bursts where it lands), Emberstring
(hold to draw; release in the flash for a perfect, piercing shot; a seven-arrow volley) and Anvilfall
(slow crushing swings with shockwaves; leap onto a foe from above).

## The view

The simulation is a flat grid (x east, y south); only the drawing is isometric. The camera sits in the south-west, turned
45 degrees and tilted 30 degrees above the floor, the same angle the character sprites were rendered at, so they needed
no re-rendering: a facing is just offset by 45 degrees. `src/gfx.js` has the projection and four ways to draw: flat on
the floor (`applyGround`: telegraphs, pools, slashes), upright at a ground point (`applyBillboard`: characters, props),
on a wall plane (`applyFaceS`: doors), and plain screen space. Effects take world positions; `up(x, y, h)` gives the
point `h` pixels above one. Each room is baked once into a single canvas. Walls stand only on the two far sides, and
step down to a kerb wherever floor lies behind them, so a wall never hides somewhere you can stand.

## Whimsy and gore

The tone is cartoon: cute, chunky and splattery. Every foe bleeds its own colour (cinderlings red, slag hounds magma,
drowned things ectoplasm, the training dummy straw) and comes apart into bouncing, outlined bits: meat, bones, googly
eyes, teeth, horns, armour plates. Droplets and settled bits are painted once into the room's floor art, so a chamber
keeps its mess for free. Overkills pop with a comic word, streaks of kills earn callouts, Wick bleeds wax and tracks
footprints out of fresh pools, and characters squash and stretch on a spring when hit, winding up, dashing or spawning.
Glowing toadstools grow against the walls of every room. The pause menu's Gore setting turns it down (mild) or off.

## Code map

| File | What it holds |
|---|---|
| `src/main.js` | boot, frame loop, camera, the frame renderer (depth-sorts everything that stands up) |
| `src/state.js` | the shared game state object |
| `src/gfx.js` | canvas setup, the isometric projection, particles, effects, lighting, post-processing |
| `src/world.js` | room generation, collision, flow-field pathing, room art (floor, far walls, cliffs, pillars, doors) |
| `src/player.js` | the hero: movement, the first three weapons, dash, cast, drawing |
| `src/arsenal.js` | the spear, bow and hammer: combos, specials, drawing |
| `src/wrath.js` | the Wrath meter and the six ultimates |
| `src/story.js` | memories, conversations, Guardian lines, rescues, migrating older saves |
| `src/oaths.js` | the Oathstone's goals and rewards |
| `src/enemies.js`, `src/bosses.js`, `src/bosses2.js` | enemy and Guardian behaviours (generator-based), sprite presentation, fallback drawings |
| `src/circles.js` | the three Circles: their realms, Guardians, music and difficulty |
| `src/combat.js` | damage, status effects, projectiles, telegraphs, pickups |
| `src/gore.js` | blood, gibs, floor splatter, footprints, screen splats, kill callouts |
| `src/boons.js` | patrons, boons, pacts, runes and the offer logic |
| `src/run.js` | the run: encounters, rewards, shop, Guardians |
| `src/hub.js` | the Last Hearth: its four rooms, stations, doors and the Hall of Guardians |
| `src/ambient.js` | candle folk, rats and moths |
| `src/meta.js` | saved progress, permanent upgrades, weapons, mementos |
| `src/props.js` | hub stations, shop wares and the people of the Hearth |
| `src/ui.js` | HUD and every menu (DOM) |
| `src/audio.js` | WebAudio music sequencer and sound effects |
| `src/icons.js` | every icon and portrait, drawn in code |
| `src/sprites.js`, `src/spritedata.js` | character sprite sheets: loading, eight-way facing, tinting; generated metadata |
| `tools/blender/` | the character models (one Python script each) and the Blender render pipeline |
| `src/input.js` | touch stick, buttons, keyboard, mouse |
| `src/layout.js` | player-arranged touch buttons (drag to move, resize, per orientation) |

Fonts are Cinzel and Alegreya Sans (SIL Open Font License, see `fonts/LICENSE.txt`).

### Debugging

`window.__game` exposes the state and modules in the console. `__game.G.debug.god = true`
makes you unkillable and `__game.G.debug.speed = 4` fast-forwards the simulation.
