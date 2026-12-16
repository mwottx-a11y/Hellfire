"""Wick's weapons, each rendered once, flat-on to the camera, for the game to rotate and place itself.

Frames: 'blade' (Ashbrand: grip at the origin, blade along +X), 'chakram' (ring centred on the origin),
'fist' (gauntlet centred on the origin, knuckles towards +X). Only the front column is rendered.
"""
import math
from lib import *

SPEC = dict(id='gear', span=92, density=2.6, target_z=0.0, dirs=[0], scene=dict(rim='#ffd0a0', rim_strength=2.5), bloom=0.7)
FRAMES = [('blade', dict(kind='blade')), ('chakram', dict(kind='chakram')), ('fist', dict(kind='fist'))]
STATES = {}
WALK = []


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
    else:
        ball(mat('#6a5860', 0.4, metal=0.6, ground=0), (0.62, 0.55, 0.58), parent=face)
        ball(dark, (0.5, 0.5, 0.5), parent=face, loc=(-0.3, 0, 0))
        torus(gold, 0.5, 0.1, parent=face, loc=(-0.32, 0, 0), rot=(0, math.pi / 2, 0))
        for i in (-1, 0, 1):
            ball(gold, 0.17, parent=face, loc=(0.5, -0.1, i * 0.3))
