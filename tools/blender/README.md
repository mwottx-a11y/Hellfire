# Character art pipeline (Blender -> sprite sheets)

Every character in Hellfire is a small 3D model built by a Python script, rendered by Blender (Cycles, CPU,
headless) from five directions per animation frame, and packed into one sprite sheet per character.
The game mirrors three of the five directions to get all eight facings.

    pip install bpy numpy pillow OpenEXR
    python tools/blender/render.py imp --preview      # fast draft sheet -> $HF_TMP/imp_preview.png
    python tools/blender/render.py imp                # final -> assets/sprites/imp.webp + tools/blender/meta/imp.json
    python tools/blender/render.py --all && python tools/blender/pack.py   # everything, then rebuild src/spritedata.js

## Writing a character (`chars/<id>.py`)

A module defines three things (see `chars/wick.py` and `chars/imp.py`):

* `SPEC = dict(id=..., span=..., density=...)` - `span` is the width and height of one cell in game pixels
  (1 Blender unit = 10 game pixels); `density` is sprite pixels per game pixel (2.2 for ordinary enemies,
  about 1.7 for bosses). Optional: `scene=dict(rim='#hex', rim_strength=..)`, `bloom`, `outline`, `exposure`, `target_z`,
  `samples`, and `look='toon'` for the chibi look (with `toon=dict(...)` overrides); see [STYLE.md](STYLE.md).
* `FRAMES = [(name, pose_dict), ...]` - one row of the sheet per entry.
* `build(root, pose)` - creates the model for that pose, parented (directly or through nodes) to `root`.
* `STATES` and `WALK` - which frame the game shows for each AI state, and the walk-cycle frames in order.
  `pack.py` copies them into `src/spritedata.js`. Anything more specific (sub-timing, live effects on anchors)
  lives in the `SPR` table in `src/enemies.js` / `src/bosses.js`.

Conventions:

* Feet on z = 0 at the origin. The character faces **-Y** (towards the camera); +X is screen right; +Z is up.
* No armatures. Parts are separate meshes that overlap at the joints, parented to `node()` empties; a pose is just
  different numbers for positions and rotations. Rotation is XYZ Euler in radians; a positive X rotation leans forwards.
* The cell is square and the feet sit 85% of the way down it. Everything, in every pose and every direction, must fit
  inside the cell with a few pixels to spare, including glow. Do not translate the whole body far from the origin:
  the game moves the character, the sprite only poses it.
* Lighting is symmetric and fixed in `lib.py`; do not add lights. Glowing parts use `glow()`; their bloom is automatic.
* Characters are being restyled to the chibi look described in [STYLE.md](STYLE.md) (faces with `Face`, a 'hit' frame,
  toon shading). `review.py` makes old-vs-new and soft-vs-toon review sheets.

Primitives in `lib.py` (all take `parent, loc, rot, scale, smooth, subsurf, bevel, solidify`):
`ball`, `box`, `lathe`, `tube`, `limb`, `spike`, `plate`, `surface`, `torus`, `cut` (boolean), plus `mat`, `glow`,
`node` and `anchor`. `anchor('name', parent, loc)` exports that point's screen offset from the feet for every frame
and direction, so the game can attach live effects (a flame, a charging glow) to it.

## Camera study

`study.py` builds one mock Cinder Vaults room from the same models and renders it from several candidate game cameras
(phone landscape and portrait), to compare views before changing the game's projection:

    HF_TMP=/some/tmp python study.py [--preview] [--land] [--port] [camera ids...]

It is a look test only: the room in it is hand-placed, not built the way the game builds rooms. The game adopted
camera **D** from it (orthographic, turned 45 degrees, 30 degrees above the floor).

## Environment textures (`env.py`)

`env.py` makes the floor, wall and cliff textures for each realm (hub, vaults, choir, court). Each texture starts
as numpy maps on a grid that wraps: stone layout, height, colour, roughness, glow and metal. The height map becomes a
dense mesh with a margin that repeats the tile, so the shadows and ambient occlusion wrap too. Cycles renders one
period with an orthographic camera at twice the size, and the result is scaled down. The exposure is set so the
median stone value matches the realm's palette colour in `src/world.js`.

    pip install scipy                                   # on top of the packages above
    HF_TMP=/some/tmp python tools/blender/env.py --preview        # quick drafts -> $HF_TMP/env/*.png
    HF_TMP=/some/tmp python tools/blender/env.py choir --only floor,wall
    HF_TMP=/some/tmp python tools/blender/env.py                  # final -> assets/env/*.webp + src/envdata.js

| texture | pixels | game px | view |
|---|---|---|---|
| `floor_<realm>.webp` | 480 x 480 | 192 x 192 (4 x 4 tiles) | top down, image right = east, image down = south; seamless both ways |
| `wall_<realm>.webp`  | 240 x 300 | 96 x 120 | front view of a north wall; bottom row = foot of the wall; seamless left-right |
| `cliff_<realm>.webp` | 240 x 260 | 96 x 104 | front view; top row = the floor's edge (a slab lip), then rock strata fading to transparent; seamless left-right |

Lighting: floors are lit by a soft key from game north (the top of the image) at 58 degrees plus a fill. Walls and
cliffs are lit by a key from above and slightly in front. Neither casts hard shadows. The layouts and flavour of
each realm are set in the `FLOOR` and `WALL` tables and in the `if bn == ...` blocks of `floor_maps`, `wall_maps`
and `cliff_maps`. Change `SEEDS` to get a different layout.

## Props (`props/`)

Props are built in Blender like the characters, but with a single direction (`dirs=[0]`), because they look the
same from every side that matters. Every realm has these props:

| id | frames | what |
|---|---|---|
| `pillar_<realm>`  | a, b | free-standing pillar on one floor tile (4.8 x 4.8 units, turned 45 degrees to the grid); b is weathered |
| `brazier_<realm>` | a | bowl of glowing coals, no flame; anchor `fire` at the rim centre, for the game's live flame |
| `urn_<realm>`     | v0, v1, v2 | three urn shapes |
| `decor_<realm>`   | d0 .. d5 | low floor clutter (at most 4 units across and 3 tall) |
| `column_<realm>`  | a | column set into the wall, facing game south; origin at the middle of its back edge on the floor; symmetric, so the game mirrors it for east walls |

`props/_kit.py` holds the shared models, materials, palettes and cell sizes (`CELL`). Each `props/<id>.py` is a
short module with the same `SPEC / FRAMES / build / STATES / WALK` interface as a character:

    HF_TMP=/some/tmp python tools/blender/render.py pillar_vaults --preview
    HF_TMP=/some/tmp python tools/blender/render.py --props --all && python tools/blender/pack.py

`render.py` looks for an id in `chars/` first, then in `props/`. With `--props`, `--all` renders every prop.
`pack.py` adds props to `src/spritedata.js` like characters, with empty `states` and `walk`.

## Mock-up (`mockup.py`)

`mockup.py` puts the textures and sprites together into a fake room for each realm, using the game's projection
and an imitation of its lighting pass, to check scale, value and readability next to the characters:

    HF_TMP=/some/tmp python tools/blender/mockup.py [realms] [--scale=2] [--raw]   # -> $HF_TMP/review/mock_<realm>.png
    HF_TMP=/some/tmp python tools/blender/mockup.py --sheet                         # every prop frame -> $HF_TMP/review/props_sheet.png

`--raw` leaves out the lighting pass. The mock-up uses the final textures in `assets/env` if they exist, and the
preview textures in `$HF_TMP/env` otherwise.

The fake room only roughly follows the game's room drawing, so use it as a look test, not as a reference.
