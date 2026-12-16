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
  about 1.7 for bosses). Optional: `scene=dict(rim='#hex', rim_strength=..)`, `bloom`, `outline`, `exposure`, `target_z`.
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
