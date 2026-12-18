"""Wick's weapons, each rendered once, flat-on to the camera, for the game to rotate and place itself.

Frames
  blade     Ashbrand: grip at the origin, blade along +X.
  chakram   ring centred on the origin.
  fist      gauntlet centred on the origin, knuckles towards +X.
  spear     Pyrelance: grip at the origin, shaft along +X (butt spike back to x = -1.8), leaf-shaped steel head with
            an ember edge and a gold collar, tip at x = 6.3; a red ribbon hangs from the collar towards -Z.
  bow       Emberstring: recurve bow centred on the origin (the grip), limbs along +-Z, nocks on the -X side.
            No string: the game draws its own between the 'nock' anchors.
  hammer    Anvilfall: grip at the origin, handle along +X, a blocky iron head centred at x = 2.6 (long axis
            along Z, z = -1.3 .. 1.3) with molten cracks and a gold band.
  arrow     centred on the origin, pointing +X, 1.6 units long (x = -0.8 .. 0.8), glowing ember head.

Only the front column is rendered. All frames share one origin, so 1 unit = 10 game px from the grip.

Anchors (screen offset from the origin, game px; only on the frames named)
  tip       spear and arrow: the point (thrust sparks, trail start).
  nockT     bow: top string nock.      nockB   bow: bottom string nock.
  head      hammer: centre of the striking head (impact sparks).
"""
import math
from lib import *

SPEC = dict(id='gear', span=146, density=2.6, target_z=0.0, dirs=[0], scene=dict(rim='#ffd0a0', rim_strength=2.5), bloom=0.7)
FRAMES = [('blade', dict(kind='blade')), ('chakram', dict(kind='chakram')), ('fist', dict(kind='fist')),
          ('spear', dict(kind='spear')), ('bow', dict(kind='bow')), ('hammer', dict(kind='hammer')), ('arrow', dict(kind='arrow'))]
STATES = {}
WALK = []

EMBER = '#ff8a3a'


def build(root, p):
    face = node('face', root, rot=(-ELEV, 0, 0))       # the XZ plane turned to face the camera exactly
    steel = mat('#d6cfe0', 0.25, metal=0.85, tex=0.2, ground=0); dark = mat('#3b2f3f', 0.4, metal=0.6, ground=0)
    gold = mat('#e8c27a', 0.3, metal=0.8, tex=0, ground=0); wrap = mat('#4a352c', 0.8, ground=0); bone = mat('#e8dcc8', 0.45, ground=0)
    k = p['kind']
    if k == 'blade':
        limb(wrap, (-0.55, 0, 0), (0.2, 0, 0), 0.13, parent=face)
        ball(gold, 0.19, parent=face, loc=(-0.62, 0, 0))
        plate(gold, [(0.2, -0.62), (0.52, -0.5), (0.52, 0.5), (0.2, 0.62), (0.3, 0)], 0.2, parent=face, bevel=0.04)
        plate(steel, [(0.5, -0.42), (3.2, -0.33), (3.95, 0), (3.2, 0.33), (0.5, 0.42)], 0.12, parent=face, bevel=0.05)
        plate(dark, [(0.5, -0.1), (3.0, -0.07), (3.3, 0), (3.0, 0.07), (0.5, 0.1)], 0.16, parent=face)   # fuller
    elif k == 'chakram':
        torus(steel, 1.0, 0.2, parent=face, rot=(math.pi / 2, 0, 0), scale=(1, 1, 0.5))
        torus(dark, 0.72, 0.1, parent=face, rot=(math.pi / 2, 0, 0), scale=(1, 1, 0.6))
        for i in range(4):
            a = i / 4 * math.tau
            n = node('b', face, rot=(0, a, 0))
            plate(bone, [(0.95, -0.22), (1.75, 0.34), (1.05, 0.26)], 0.09, parent=n, bevel=0.03)
            ball(gold, 0.13, parent=n, loc=(1.0, -0.12, 0))
    elif k == 'fist':
        ball(mat('#6a5860', 0.4, metal=0.6, ground=0), (0.62, 0.55, 0.58), parent=face)
        ball(dark, (0.5, 0.5, 0.5), parent=face, loc=(-0.3, 0, 0))
        torus(gold, 0.5, 0.1, parent=face, loc=(-0.32, 0, 0), rot=(0, math.pi / 2, 0))
        for i in (-1, 0, 1):
            ball(gold, 0.17, parent=face, loc=(0.5, -0.1, i * 0.3))
    elif k == 'spear':
        _spear(face, steel, dark, gold, wrap)
    elif k == 'bow':
        _bow(face, gold, wrap)
    elif k == 'hammer':
        _hammer(face, gold, wrap)
    else:
        _arrow(face, bone)


def _spear(face, steel, dark, gold, wrap):
    wood = mat('#7a4a30', 0.6, ground=0, tex=0.4)
    limb(wood, (-1.45, 0, 0), (4.7, 0, 0), 0.1, 0.09, parent=face)                    # shaft
    limb(wrap, (-0.5, 0, 0), (0.5, 0, 0), 0.135, parent=face)                          # grip wrap
    for x in (-0.55, 0.55):
        torus(gold, 0.13, 0.045, parent=face, loc=(x, 0, 0), rot=(0, math.pi / 2, 0))
    for x in (2.1, 2.3):
        torus(gold, 0.1, 0.035, parent=face, loc=(x, 0, 0), rot=(0, math.pi / 2, 0))
    # butt spike
    lathe(gold, [(0.13, 0.0), (0.15, 0.08), (0.12, 0.16), (0.05, 0.34), (0.01, 0.4)], parent=face, loc=(-1.4, 0, 0), rot=(0, -math.pi / 2, 0), segs=14)
    hd = node('spearhead', face, (-0.15, 0, 0))                                         # everything from the collar on
    # gold collar: a socket swelling into a ring
    lathe(gold, [(0.11, 0.0), (0.15, 0.12), (0.2, 0.26), (0.2, 0.34), (0.13, 0.42), (0.09, 0.5)], parent=hd, loc=(4.5, 0, 0), rot=(0, math.pi / 2, 0), segs=16)
    ball(glow(EMBER, 3.0), 0.07, parent=hd, loc=(4.8, -0.2, 0))                         # ember set in the collar
    # leaf head: ember rim peeking out round a thicker steel leaf with a dark midrib
    leaf = [(4.95, 0.0), (5.15, 0.26), (5.48, 0.42), (5.85, 0.36), (6.18, 0.18), (6.45, 0.0),
            (6.18, -0.18), (5.85, -0.36), (5.48, -0.42), (5.15, -0.26)]
    rim = [(x * 1.0 + (x - 5.6) * 0.035, z * 1.12) for x, z in leaf]
    plate(glow(EMBER, 2.2, base='#a04010'), rim, 0.05, parent=hd)
    plate(steel, leaf, 0.13, parent=hd, bevel=0.05)
    plate(dark, [(5.0, 0.0), (5.45, 0.055), (6.15, 0.0), (5.45, -0.055)], 0.17, parent=hd)
    anchor('tip', hd, (6.45, 0, 0))
    # ribbon tied under the collar, two swallow-tailed tails hanging and trailing back down the shaft
    red = mat('#c8342c', 0.7, sheen=0.4, ground=0)
    plate(red, _ribbon([(4.62, -0.08), (4.5, -0.45), (4.22, -0.8), (3.85, -1.0), (3.5, -1.06)], [0.09, 0.12, 0.13, 0.13, 0.13]), 0.04, parent=hd, loc=(0, 0.06, 0))
    plate(mat('#a82a26', 0.7, sheen=0.4, ground=0), _ribbon([(4.7, -0.08), (4.74, -0.5), (4.62, -0.85), (4.5, -1.12)], [0.08, 0.11, 0.11, 0.11]), 0.04, parent=hd, loc=(0, 0.1, 0))
    ball(red, (0.13, 0.1, 0.11), parent=hd, loc=(4.66, 0.0, -0.08))


def _ribbon(pts, widths):
    """Outline (x, z) of a flat ribbon along a centre line, ending in a swallow-tail notch."""
    P = np.array(pts, float); n = len(P)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.stack([-T[:, 1], T[:, 0]], 1)
    left = [tuple(P[i] + N[i] * widths[i]) for i in range(n)]
    right = [tuple(P[i] - N[i] * widths[i]) for i in range(n)]
    notch = tuple(P[-1] - T[-1] * widths[-1] * 1.4)
    return left + [notch] + right[::-1]


def _bow(face, gold, wrap):
    wood = mat('#5e3a28', 0.5, ground=0, tex=0.5)
    ember = glow(EMBER, 1.6, base='#8a3010')
    # one limb profile (x, z) from the grip up to the recurved tip, mirrored for the lower limb
    prof = [(0.06, 0.0), (0.02, 0.5), (-0.12, 1.0), (-0.36, 1.5), (-0.6, 1.9), (-0.74, 2.2), (-0.72, 2.42), (-0.56, 2.6)]
    radii = [0.2, 0.18, 0.155, 0.14, 0.12, 0.1, 0.085, 0.07]
    for s in (1, -1):
        pts = [(x, 0, s * z) for x, z in prof]
        tube(wood, pts, radii, parent=face, flat=0.75, segs=12)
        tube(ember, [(x - 0.02, -r * 0.9, s * z) for (x, z), r in zip(prof[1:6], radii[1:6])], 0.035, parent=face, segs=8)   # ember inlay on the face
        # gold tip caps on the recurve, with a little bead
        tube(gold, [(x, 0, s * z) for x, z in prof[5:]], [0.1, 0.09, 0.075], parent=face, segs=10)
        ball(gold, 0.09, parent=face, loc=(-0.54, 0, s * 2.62))
        torus(gold, 0.1, 0.035, parent=face, loc=(-0.74, 0, s * 2.15), rot=(0, -0.2 * s, 0))
        anchor('nockT' if s > 0 else 'nockB', face, (-0.76, 0, s * 2.3))
        torus(gold, 0.19, 0.045, parent=face, loc=(0.07, 0, s * 0.46))
    # leather-wrapped grip with an arrow shelf
    limb(wrap, (0.08, 0, -0.42), (0.08, 0, 0.42), 0.2, parent=face)
    ball(gold, (0.12, 0.09, 0.12), parent=face, loc=(0.0, -0.17, 0.0))
    ball(glow(EMBER, 3.0), 0.06, parent=face, loc=(0.0, -0.25, 0.0))


def _hammer(face, gold, wrap):
    iron = mat('#5c5460', 0.45, metal=0.55, tex=0.5, ground=0); iron_l = mat('#8a8290', 0.35, metal=0.7, tex=0.3, ground=0)
    hot = glow('#ff7a2a', 3.2, base='#a03a10')
    wood = mat('#6a4430', 0.6, ground=0)
    limb(wood, (-0.6, 0, 0), (2.4, 0, 0), 0.13, 0.15, parent=face)                     # haft
    limb(wrap, (-0.5, 0, 0), (0.5, 0, 0), 0.16, parent=face)                            # grip wrap
    ball(iron, 0.2, parent=face, loc=(-0.68, 0, 0))                                     # pommel
    torus(gold, 0.16, 0.05, parent=face, loc=(0.55, 0, 0), rot=(0, math.pi / 2, 0))
    for x in (1.2, 1.55):                                                               # iron langets up the haft
        torus(iron, 0.15, 0.04, parent=face, loc=(x, 0, 0), rot=(0, math.pi / 2, 0))
    # the head: a blocky anvil-iron slab, long axis along Z, steel striking faces at both ends
    hx = 2.6
    box(iron, (1.1, 0.9, 1.9), parent=face, loc=(hx, 0, 0), bevel=0.08)
    for s in (1, -1):
        box(iron_l, (1.28, 1.06, 0.3), parent=face, loc=(hx, 0, s * 1.05), bevel=0.06)     # flared striking face
        box(iron, (0.92, 0.76, 0.1), parent=face, loc=(hx, 0, s * 1.24), bevel=0.03)
    box(gold, (1.16, 0.96, 0.22), parent=face, loc=(hx, 0, 0), bevel=0.04)              # gold band
    ball(glow(EMBER, 3.5), (0.13, 0.06, 0.13), parent=face, loc=(hx, -0.5, 0))            # ember stud on the band
    # molten cracks: jagged, branching seams across the front face
    y = -0.44
    cracks = [[(2.1, 0.9), (2.3, 0.74), (2.25, 0.56), (2.47, 0.42), (2.56, 0.16)], [(2.25, 0.56), (2.08, 0.44)],
              [(3.12, 0.86), (2.93, 0.68), (2.99, 0.5), (2.8, 0.3)], [(2.99, 0.5), (3.13, 0.36)],
              [(2.62, -0.14), (2.5, -0.33), (2.62, -0.5), (2.4, -0.68), (2.46, -0.9)], [(2.62, -0.5), (2.84, -0.6), (2.96, -0.86)],
              [(3.13, -0.18), (2.98, -0.3)], [(2.08, -0.2), (2.2, -0.36)]]
    for c in cracks:
        pts = [(x, y, z) for x, z in c]
        tube(hot, pts, [0.05] + [0.04] * (len(c) - 2) + [0.022], parent=face, segs=8, res=1)
    for s in (1, -1):                                                                       # seams running round the sides
        tube(hot, [(2.06, -0.3, s * 0.62), (2.04, 0.0, s * 0.48), (2.06, 0.3, s * 0.6)], 0.035, parent=face, segs=8, res=1)
        tube(hot, [(3.14, -0.3, s * 0.3), (3.16, 0.05, s * 0.45), (3.14, 0.3, s * 0.36)], 0.035, parent=face, segs=8, res=1)
    anchor('head', face, (hx, 0, 0))


def _arrow(face, bone):
    shaft = mat('#3e2c2c', 0.6, ground=0)
    limb(shaft, (-0.8, 0, 0), (0.6, 0, 0), 0.04, parent=face)
    lathe(mat('#2a2024', 0.5, ground=0), [(0.05, 0.0), (0.07, 0.04), (0.06, 0.1), (0.02, 0.12)], parent=face, loc=(-0.82, 0, 0), rot=(0, math.pi / 2, 0), segs=10)
    plate(glow(EMBER, 3.5, base='#c04a10'), [(0.52, 0.0), (0.6, 0.12), (0.8, 0.0), (0.6, -0.12)], 0.06, parent=face, bevel=0.015)
    anchor('tip', face, (0.8, 0, 0))
    for s in (1, -1):                                                                      # fletching
        plate(bone, [(-0.74, 0.0), (-0.78, s * 0.17), (-0.6, s * 0.17), (-0.38, 0.0)], 0.02, parent=face)
    torus(mat('#b03a2a', 0.6, ground=0), 0.05, 0.02, parent=face, loc=(-0.32, 0, 0), rot=(0, math.pi / 2, 0))
