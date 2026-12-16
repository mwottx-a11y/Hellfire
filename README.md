# Hellfire

An original isometric action roguelite for phones (and desktop browsers). You are Wick, a small flame.
The Ashen King stole the First Flame and sealed it below three realms. Go and take it back.

No build step and no runtime dependencies: about 9,000 lines of plain JavaScript modules.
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

It plays in either orientation, but the rooms are wider than they are tall, so **landscape shows much
more of them**. Held upright, a phone gets a small "turn sideways" tip at the hearth that can be dismissed.

### Controls

| | Touch | Keyboard / mouse |
|---|---|---|
| Move | drag anywhere on the left | WASD / arrows |
| Attack | blade button (hold to keep swinging) | J, Z or left click |
| Special | upper-left action button | K, X or right click |
| Dash | » button | Space or Shift |
| Cast | upper-right action button | L, Q or C |
| Interact | the attack button turns into a hand | E, F or Enter |
| Pause / build | pause button, or tap your boon icons | Esc or P |

Touch play auto-aims at the nearest foe. With a mouse you aim with the cursor. Movement follows the screen:
pushing the stick up walks Wick up the screen, whichever way that is in the room.

On a touch screen the four action buttons can be moved and resized: **Pause → Controls → Move & resize buttons**, then drag
each one to where your thumb rests. Portrait and landscape keep separate layouts, and the movement area switches to whichever
side the attack button is not on, so dragging the buttons to the left gives a left-handed layout.

## The loop

- **The Last Hearth** (hub): talk to Mother Soot, spend soulglass at the Reliquary on permanent
  upgrades, pick a weapon at the Armory, then walk through the Gate.
- **A descent** is three realms of seven chambers: five fights, a peddler's shop with a healing
  font, then a guardian. Each cleared chamber gives the reward shown over the door you chose.
- **Boons** come from five exiled patrons (fire, storm, frost, shadow, blood). Each can rewrite
  your Attack, Special, Dash or Cast, or grant a passive blessing. Holding boons from two patrons
  unlocks their Pact. Boons come in four rarities and can be stoked to higher levels.
- **Anvil runes** change how your weapon itself behaves.
- Death sends you home with the soulglass you found. Winning unlocks **Penance** levels: harder
  descents that pay more.

Three weapons: Ashbrand (three-hit blade), the Halo (returning chakram), Cinder Gauntlets (fast
flurry and an uppercut).

## The view

The simulation is a flat grid (x east, y south); only the drawing is isometric. The camera sits in the south-west, turned
45 degrees and tilted 30 degrees above the floor, the same angle the character sprites were rendered at, so they needed
no re-rendering: a facing is just offset by 45 degrees. `src/gfx.js` has the projection and four ways to draw: flat on
the floor (`applyGround`: telegraphs, pools, slashes), upright at a ground point (`applyBillboard`: characters, props),
on a wall plane (`applyFaceS`: doors), and plain screen space. Effects take world positions; `up(x, y, h)` gives the
point `h` pixels above one. Each room is baked once into a single canvas. Walls stand only on the two far sides, and
step down to a kerb wherever floor lies behind them, so a wall never hides somewhere you can stand.

## Code map

| File | What it holds |
|---|---|
| `src/main.js` | boot, frame loop, camera, the frame renderer (depth-sorts everything that stands up) |
| `src/state.js` | the shared game state object |
| `src/gfx.js` | canvas setup, the isometric projection, particles, effects, lighting, post-processing |
| `src/world.js` | room generation, collision, flow-field pathing, room art (floor, far walls, cliffs, pillars, doors) |
| `src/player.js` | the hero: movement, weapons, dash, cast, drawing |
| `src/enemies.js`, `src/bosses.js` | enemy and boss behaviours (generator-based), sprite presentation, fallback drawings |
| `src/combat.js` | damage, status effects, projectiles, telegraphs, pickups |
| `src/boons.js` | patrons, boons, pacts, runes and the offer logic |
| `src/run.js` | the run: encounters, rewards, shop, bosses, the hub |
| `src/meta.js` | saved progress and permanent upgrades |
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
