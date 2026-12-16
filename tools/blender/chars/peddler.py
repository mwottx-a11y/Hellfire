"""Vex the Coin-Eyed (peddler): the shopkeeper NPC. A stout horned trader in a green hooded cloak with two gold
coins for eyes and a wide glowing grin, bent under an overloaded pack (bedroll, pan, pouches, potion).

Frames
  idle    hands rubbing together over his belly, grinning.
  idle1   a small gesture: head cocked, one hand flips a coin up beside his face.
          Show it now and then (say for 0.6 s every few seconds, or when the player comes into range).

STATES is empty (no AI states) and WALK is empty (he never walks). He faces the camera in the game but all five
directions are rendered.

Anchors
  face    centre of the face between the coin eyes (the 2D art's pulsing gold glow and light).
  coin    the coin he flips in idle1 (in idle it sits in his hands): a spot for a sparkle.

Keep drawing live on top: the pulsing gold face glow, his bob, the shop light. Coin eyes and grin are baked in.
"""
import math
from lib import *

SPEC = dict(id='peddler', span=82, density=2.2, scene=dict(rim='#ffe0a0', rim_strength=3.6))

FRAMES = [('idle', dict()), ('idle1', dict(flip=1.0))]
STATES = {}
WALK = []

CLOAK = '#2f8060'; CLOAK_D = '#236448'; HOOD = '#297252'; BONE = '#e8dcc8'; GOLD = '#f0c860'; COIN = '#ffd54a'
PACK = '#946844'; PACK_D = '#6e4a30'; ROLL = '#b04e3e'; IRON = '#5a525e'; VOID = '#0c1812'


def build(root, p):
    flip = p.get('flip', 0.0)
    cloak = mat(CLOAK, 0.8, sheen=0.4); cloak_d = mat(CLOAK_D, 0.8, sheen=0.3); hood = mat(HOOD, 0.8, sheen=0.4)
    bone = mat(BONE, 0.45, tex=0.6); gold = mat(GOLD, 0.3, metal=0.85, tex=0.2, ground=0)
    pack = mat(PACK, 0.75); pack_d = mat(PACK_D, 0.8); roll = mat(ROLL, 0.85, sheen=0.3); iron = mat(IRON, 0.45, metal=0.5)
    void = mat(VOID, 0.9, spec=0, tex=0, ground=0); coin = glow(COIN, 2.0, base='#e0b030'); grin = glow(COIN, 3.0)

    # curly-toed boots
    for side in (-1, 1):
        ball(pack_d, (0.3, 0.46, 0.22), parent=root, loc=(side * 0.5, -1.05, 0.18))
        spike(pack_d, (side * 0.5, -1.35, 0.2), (side * 0.5, -1.62, 0.62), 0.16, parent=root, bend=(0, -0.2, -0.08))

    body = node('body', root, (0, 0, 0), (0.06, 0, flip * -0.04))
    # cloak: a round bell, gold-edged down the front and round the hem
    lathe(cloak, [(1.25, 0.0), (1.5, 0.14), (1.5, 0.8), (1.3, 2.0), (1.0, 3.0), (0.6, 3.5)], parent=body, squash=(1, 0.9), subsurf=1, segs=24)
    torus(gold, 1.5, 0.07, parent=body, loc=(0, 0, 0.32), scale=(1, 0.9, 1))
    tube(gold, [(0, -1.36, 0.3), (0, -1.37, 1.0), (0, -1.22, 2.0), (0, -0.95, 3.0), (0, -0.7, 3.4)], 0.065, parent=body, segs=8)
    # shoulder cape and coin clasp
    lathe(cloak_d, [(1.2, 2.5), (1.34, 2.62), (1.2, 3.05), (0.8, 3.45), (0.4, 3.65)], parent=body, squash=(1, 0.92), subsurf=1, segs=24)
    ball(gold, (0.2, 0.07, 0.2), parent=body, loc=(0, -1.2, 2.85))
    # belt purse
    torus(pack_d, 1.34, 0.09, parent=body, loc=(0, 0, 1.75), scale=(1, 0.9, 1))
    ball(pack, (0.34, 0.26, 0.38), parent=body, loc=(0.85, -1.0, 1.45))
    ball(gold, (0.12, 0.08, 0.1), parent=body, loc=(0.85, -1.22, 1.62))

    # --- the pack ------------------------------------------------------------------------------------------
    pk = node('pack', body, (-0.15, 1.25, 2.3), (-0.12, 0, 0.06))
    ball(pack, (1.25, 0.95, 1.4), parent=pk, segs=24)
    ball(pack_d, (1.0, 0.5, 0.85), parent=pk, loc=(0, 0.62, -0.2))                           # back pocket
    box(gold, (0.2, 0.1, 0.2), parent=pk, loc=(0, 1.1, 0.1), bevel=0.04)
    for side in (-1, 1):
        ball(pack_d, (0.36, 0.5, 0.55), parent=pk, loc=(side * 1.15, 0.1, -0.45))            # side pouches
        tube(pack_d, [(side * 0.7, -0.6, 1.0), (side * 0.8, -1.5, 1.05), (side * 0.85, -2.0, 0.3), (side * 0.9, -1.6, -0.5)], 0.1, parent=pk, flat=0.5, segs=8)   # straps
    limb(roll, (-1.35, 0.0, 1.45), (1.35, 0.0, 1.45), 0.46, parent=pk)                       # bedroll
    for x in (-0.7, 0.7):
        torus(pack_d, 0.47, 0.06, parent=pk, loc=(x, 0, 1.45), rot=(0, math.pi / 2, 0))
    for x in (-1.72, 1.72):
        torus(mat('#d07a60', 0.8), 0.2, 0.08, parent=pk, loc=(x * 1.02, 0, 1.45), rot=(0, math.pi / 2, 0))
    # frying pan and a potion swinging off the sides
    pan = node('pan', pk, (1.5, 0.35, 0.15), (0.2, 0.25, 0.3))
    lathe(iron, [(0.02, -0.06), (0.42, -0.06), (0.5, 0.06), (0.44, 0.06), (0.4, 0.0), (0.02, 0.0)], parent=pan, rot=(0, math.pi / 2, 0), segs=16)
    limb(iron, (0, 0, 0.45), (0, 0, 1.0), 0.07, parent=pan)
    pot = node('potion', pk, (-1.5, 0.3, -0.1), (0, -0.2, 0))
    limb(pack_d, (0, 0, 0.75), (0, 0, 0.25), 0.025, parent=pot)
    ball(mat('#d84a5a', 0.15, coat=1.0, tex=0, ground=0), (0.28, 0.28, 0.3), parent=pot)
    limb(mat('#d8d0c0', 0.3, tex=0), (0, 0, 0.2), (0, 0, 0.36), 0.1, parent=pot)
    ball(pack_d, 0.1, parent=pot, loc=(0, 0, 0.42))
    # a rolled rug standing up out of the pack
    limb(mat('#c8a050', 0.85, sheen=0.3), (0.55, 0.5, 0.8), (0.75, 0.75, 2.35), 0.24, parent=pk)
    limb(mat('#8a3a5a', 0.85), (0.74, 0.74, 2.3), (0.76, 0.77, 2.42), 0.17, parent=pk)

    # --- head: hood, horns, coin eyes, grin ------------------------------------------------------------------
    head = node('head', body, (0, -0.25, 4.3), (-0.04, flip * 0.18, flip * -0.15))
    h = ball(hood, (1.18, 1.12, 1.08), parent=head, segs=32)
    cut(h, ball(None, (0.86, 0.8, 0.72), parent=head, loc=(0, -0.82, -0.05)))
    ball(void, (0.96, 0.9, 0.86), parent=head, loc=(0, 0.0, -0.02))
    torus(mat('#3a9a74', 0.7), 0.88, 0.09, parent=head, loc=(0, -0.72, -0.05), rot=(math.pi / 2, 0, 0), scale=(1, 0.84, 1))
    tube(hood, [(0, 0.5, 0.6), (0, 1.05, 0.55), (0, 1.4, 0.1)], [0.55, 0.34, 0.06], parent=head)       # hood tail
    for side in (-1, 1):
        # horns sweep out and up through the hood, banded in gold
        spike(bone, (side * 0.7, 0.05, 0.7), (side * 1.25, 0.1, 2.35), 0.3, parent=head, bend=(side * 0.55, 0, -0.1))
        torus(gold, 0.27, 0.06, parent=head, loc=(side * 0.96, 0.06, 1.05), rot=(0, side * 0.75, 0))
        # coin eyes: gold discs with a square hole
        e = node('eye', head, (side * 0.36, -0.86, 0.06), (0, 0, side * 0.2))
        ball(coin, (0.27, 0.07, 0.27), parent=e, segs=20)
        box(mat('#3a2808', 0.7, tex=0, ground=0), (0.17, 0.1, 0.17), parent=e, loc=(0, -0.035, 0))
    gp = [(math.sin(a) * 0.5, -0.9 + abs(a) * 0.12, -0.3 - math.cos(a) * 0.22) for a in (-1.25, -0.7, 0, 0.7, 1.25)]
    tube(grin, gp, [0.02, 0.05, 0.06, 0.05, 0.02], parent=head, segs=8, res=5)
    anchor('face', head, (0, -0.95, -0.05))

    # --- arms ----------------------------------------------------------------------------------------------
    def arm(side, hand, out=0.3):
        sh = (side * 1.0, -0.15, 3.1)
        el = ((sh[0] + hand[0]) / 2 + side * out, (sh[1] + hand[1]) / 2 - 0.1, (sh[2] + hand[2]) / 2 - 0.35)
        tube(cloak, [sh, el, hand], [0.34, 0.33, 0.3], parent=body, segs=12)
        ball(pack_d, 0.27, parent=body, loc=hand)
        torus(gold, 0.3, 0.05, parent=body, loc=((el[0] + hand[0] * 3) / 4, (el[1] + hand[1] * 3) / 4, (el[2] + hand[2] * 3) / 4),
              rot=tuple((Vector(hand) - Vector(el)).to_track_quat('Z', 'Y').to_euler()))

    arm(-1, (-0.28, -1.5, 2.2), 0.5)
    if flip:
        hr = (1.45, -1.05, 3.55)
        arm(1, hr, 0.45)
        limb(pack_d, hr, (hr[0] + 0.05, hr[1] - 0.05, hr[2] + 0.38), 0.11, 0.09, parent=body)     # thumb up
        cp = (1.55, -1.1, 4.75)
        ball(coin, (0.24, 0.06, 0.24), parent=body, loc=cp, rot=(0.5, 0.3, 0))
    else:
        arm(1, (0.28, -1.5, 2.25), 0.5)
        cp = (0.0, -1.68, 2.42)
        ball(coin, (0.2, 0.06, 0.2), parent=body, loc=cp, rot=(0.3, 0, 0))
    anchor('coin', body, cp)
