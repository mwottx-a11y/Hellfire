# Hellfire character style: whimsy (the chibi look)

The player chose "whimsy plus gore, ramp up both". The game code does the gore; the sprites do the whimsy: adorable but
dangerous little creatures with big faces and clear moods, in bright, saturated colours with cool shadows, warm gold rims
and a dark plum ink line. `chars/wick.py` and `chars/imp.py` are the reference models. A character opts in with
`look='toon'` in its SPEC; everything not yet restyled keeps rendering in the classic look.

## Proportions

* **Head 40-50% of the total height**, body a small rounded bean or bell, limbs short and stubby, **hands and feet
  oversized** (mitten balls: about 0.3 units on a 5-unit character, 0.2 on a 3.3-unit one).
* **Same size as before.** Keep the SPEC `span`, the feet on z = 0 at the origin and roughly the old height and width;
  the gameplay hit radii are tuned to them. Chibi moves volume from the body into the head, it does not grow the
  character. Compare with `review.py` (the feet line is drawn on every cell).
* **Soft, never boxy:** build from `ball`, `lathe`, `tube` and `limb` with `subsurf=1`; use `box` only with a big bevel.
  One continuous lathe (with `deform` for a curl) reads better than a cone stuck on a sphere.
* Wick: hood 2.9 units wide on a 2-unit body, tip at z = 5.1. Imp: head 1.95 wide on a 1.2-unit body, horns at z = 3.2.

## Faces

Every monster gets a face, including armour and wisps. Faces are painted onto the front of an ellipsoid with `Face`:

    f = Face(head, centre, radii)            # the head ellipsoid, in the head node's space
    f.blush(-0.56, -0.2, 0.15, 0.08)          # draw back to front: each shape sits a hair above the previous one
    f.eye(-0.37, 0.05, 0.22, 0.27, iris='#ff9a12', glowing=0.45, slit=True, lid=0.18, tilt=0.32, lower=0.1)
    f.brow(-0.37, 0.42, 0.09, 0.4, 0.075, '#5a1030', arch=0)
    f.mouth(0, -0.32, 0.3, 0.17, 'open', fangs=2, curve=0.75)

Face coordinates are (x, z) as seen from the front (x to the screen right, z up) from the ellipsoid centre, in Blender
units; shapes are projected onto the surface, so they wrap round it and turn with the head.

**Eye construction** (`Face.eye`), back to front: plum ink rim (thicker along the upper lid) and a small lash flick at the
outer corner; white sclera, slightly self-lit so it never goes grey; a lavender lid shadow across the top of the white;
iris in two tones (darker top, lighter bottom); round or slit pupil; one big and one small emissive highlight. Sizes that
read at sprite size: half-height at least 0.25 units at density 2.2 (about 11 sheet pixels tall), half-width about 0.8
of that, eyes about 0.37 out from the centre on a head of radius 1 (wide-set, so the near eye still reads in the 3/4
view). Keep `glowing` at 0.5 or less: brighter irises bloom over the pupil and the highlights.

| mood | eye | brow `angle` | mouth |
|---|---|---|---|
| brave (wick idle) | `lid=0.04, tilt=0.1` | 0.2 | `'open'`, small, `curve=0.45` |
| determined, gritted | `lid=0.24, tilt=0.35` | 0.5 | `'open', teeth=True, tongue=False` |
| shout / pounce | `lid=0.05-0.12, tilt=0.4-0.5` | 0.55-0.7 | `'open'`, deep (`h` about 1.5 w) |
| smug, mischievous | `lid=0.18, tilt=0.32, lower=0.1`, slit pupil | 0.4 | wide `'open'`, `fangs=2, curve=0.75` |
| scheming | `lid=0.34, tilt=0.5, lower=0.18` | 0.6 | wide grin with `teeth` and fangs |
| hit (wince) | `closed('>')` on the left eye, `closed('<')` on the right | -0.3 (worried) | `'wavy'` |
| boss scowl (bosses' idle, walk, attacks and casts) | `lid=0.3-0.36, tilt=0.7-0.8, lower=0.1-0.14` | 0.75-0.9, thicker | wide `'open', fangs=2, teeth=True, curve=0.7-0.85` |

Other features: `Face.closed` also draws `'^'` (happy), `'u'` (peaceful) and `'-'`; `Face.mouth` kinds are `'smile'`,
`'cat'` (an omega), `'frown'`, `'wavy'`, `'open'` and `'o'`; `Face.blush(..., lines=3)` adds hatched ink lines;
`Face.shape(polygon, material)` and `Face.stroke(points, width)` paint anything else (`ellipse()` makes a polygon).
Stone: chiselled rock reads better than smooth balls; `brute.py`'s `_rock()` is a flat-shaded icosphere with jittered
vertices (jitter inward only where a `Face` is painted on it, so the decals stay on the surface).
Bosses sit heavier with a slightly deeper lowest toon band (`toon=dict(bands=((0.0, 0.44), ...))` in SPEC) and
`ground` about 0.3 on their body materials.
`Face.dizzy(x, z, w, h)` draws a spiral 'seeing stars' eye (hound and gorvak dazed, the dummy's rebound).
Hollow armour and skulls: paint the eyes with `sclera=<the socket colour>, shade=None, lash=0` and `glowing` about
0.5-1.2 (knight, priest, wisp, azhkar), or put an inner dark ellipsoid in the helmet and paint them on that (gorvak).
On a dark socket, a closed '>_<' needs a light ink: swap `f.ink` for a pale `flat(...)` while drawing it (exec).
Backs: the camera often sees a character from behind, so give the back of the head or cape one small detail
(wick's stitched hood patch, drawn with a `Face` subclass whose `at()` maps onto the back of the hood; ilsa's goggle
strap and ponytail; azhkar's crest on the cape; the dummy's seam, patch and second arrow). Bosses get a bigger statement: seraphine's halo
is a rose window from behind, and her veil carries sewn sheet music (`_VeilBack` maps `Face` decals onto a `surface`).
Anything that hangs behind the body must clear it in every pose, or the body pokes through and the detail is lost.

## The hit frame

Append `('hit', dict(hit=1.0, ...))` to the end of FRAMES; never reorder or rename frames, and leave STATES and WALK
alone (the game chooses when to show 'hit'). The recipe: >_< eyes and worried brows, a wavy mouth, the body squashed by a
node scale of about (1.1, 1.1, 0.85), arms flung up, and the recoil as a **small hop backwards** (lift the body and
feet a little, lean back by at most about 0.25 rad). Do not pivot hard about the feet: in the back-facing directions that
swings capes and tails towards the camera and out of the bottom of the cell.

## Palette

* One dominant, saturated mid-value hue per character, a darker contrasting colour for the extremities (the imp's plum
  hands, feet, tail and wings; wick's boots), and **warm gold accents** (belt, trim). Cream or bone for horns, claws and
  teeth. Faces: warm cream or peach skin, pink blush.
* **Do not darken albedo to make shadows.** The rig does it: shadows turn cool from the blue sky, rims warm. Avoid
  near-black body colours (the darkest body colour should be about `#4c2c46`); they turn to mud.
* Reds and purples: linear light pushes violets towards blue under the blue sky, so add more red than you think
  (wick's hood is `#8034aa`).
* Little mottling: `tex` 0.1-0.15 and `ground` 0.1-0.3 (classic used 0.5 and 0.4). Face parts use `flat()`.
* Glows: emission blooms only above about 0.9 luma (`LOOK['knee']`). Glowing features (wick's ember, the imp's belly and
  flame tuft) use 0.75-2.5; self-lit parts that must not bloom (eye whites, a candle's wax skin) use 0.2-0.3.

## Outline and ink

`INK = '#2a1430'`, a dark plum. The outline is a disc dilation of the alpha, **1.5 sheet pixels** wide (`LOOK['line']`;
the classic look is about 1). Inner ink lines are drawn where one part overlaps another, at depth jumps over 0.32 units
(`LOOK['crease']`), at 75% opacity. Eye rims, brows, closed eyes and mouth lines use the same ink.

## Shading: toon (chosen)

Rig `'cute'` (`RIGS` in lib.py): a warm key from the front and above, two strong warm-gold rim lights from behind, a
deep-blue sky (ambient) and a faint warm floor bounce, all symmetric so the game can mirror directions. With
`look='toon'` or `'soft'` one Cycles render writes every light pass (Blender 5 writes each pass as its own EXR part);
`process_look` rebuilds the image in numpy:

* **soft**: the plain render (with the new rig, outline, ink lines and bloom).
* **toon**: the diffuse light without the rims is posterised in luminance into four soft-edged tones (shadow, mid, light,
  highlight: `LOOK['bands']`, `soft`, `keep`) while keeping its hue, so shadows stay blue-violet instead of grey. The
  rim lights have their own light group and come back as a crisp warm band, only on surfaces turned away from the camera
  (a fresnel mask from the normal pass). Then albedo, gloss and emission go back on, with saturation x1.12.

Toon was chosen (`$HF_TMP/review/shading.png`): flatter, brighter colour areas that read better at sprite size, a clear
warm rim on every silhouette, and no muddy lower halves. Soft looks like a glossy vinyl toy. Per-character tweaks go in
`SPEC['toon']` (any `LOOK` key) and `SPEC['scene']` (any `RIGS` key).

## Workflow

    HF_TMP=/tmp/hellfire-blender python render.py imp --preview            # draft (quarter samples)
    HF_TMP=/tmp/hellfire-blender python render.py imp --preview --look=soft
    HF_TMP=/tmp/hellfire-blender python render.py imp                      # final: 48 samples
    HF_TMP=/tmp/hellfire-blender python review.py imp                      # old (git HEAD) vs new contact sheet
    HF_TMP=/tmp/hellfire-blender python review.py --shading imp            # soft vs toon from the same render
    python pack.py                                                         # rebuild src/spritedata.js

`render_character` warns when anything (glow included) reaches the edge of a cell. Final renders on 4 CPU cores:
wick (10 frames, 166 px cells) about 70 s, the imp (8 frames, 128 px cells) about 30 s.

## Pitfalls

* Asymmetric details flip side in the three mirrored directions; keep anything that matters symmetric.
* `Face` projects from the front, so it only covers the front half of the ellipsoid; shapes past the rim are pulled back
  onto it.
* A boolean `cut()` leaves a hard edge: cover it (wick's rolled hood lip is a `tube` along the computed cut curve).
* Names starting with `_` are not exported by `from lib import *`; the public face helpers are `Face`, `flat`,
  `ellipse` and `mix_hex`.
