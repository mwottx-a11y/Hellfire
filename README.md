# Hellfire

An original action roguelite for phones (and desktop browsers). You are Wick, a small flame.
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

Touch play auto-aims at the nearest foe. With a mouse you aim with the cursor.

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

## Code map

| File | What it holds |
|---|---|
| `src/main.js` | boot, frame loop, camera, the frame renderer |
| `src/state.js` | the shared game state object |
| `src/gfx.js` | canvas setup, particles, effects, lighting, post-processing |
| `src/world.js` | room generation, collision, flow-field pathing, tile art |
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
