"""Vex the Coin-Eyed (peddler), chibi style (see STYLE.md): the shopkeeper NPC. A round little trader in a green hooded
cloak, two curly horns poking out of the hood; in the shadow of the hood two shiny gold coins for eyes and a wide
glowing grin. He is bent under an overloaded pack: bedroll, frying pan, pouches and a pink potion.

Frames
  idle    hands rubbing together over his belly, grinning.
  idle1   a small gesture: head cocked, one hand flips a coin up beside his face.
          Show it now and then (say for 0.6 s every few seconds, or when the player comes into range).

STATES is empty (no AI states) and WALK is empty (he never walks).

Anchors
  face    centre of the face between the coin eyes (the pulsing gold glow and light).
  coin    the coin he flips in idle1 (in idle it sits in his hands): a spot for a sparkle.

Keep drawing live on top: the pulsing gold face glow, his bob, the shop light.
"""
import math
from lib import *

SPEC = dict(id='peddler', span=82, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict()), ('idle1', dict(flip=1.0))]
STATES = {}
WALK = []

CLOAK = '#30a06c'; CLOAK_D = '#1f7050'; HOOD = '#2a8c60'; HORN = '#fff0d4'; GOLD = '#ffd54a'; PACK = '#a8703e'; PACK_D = '#7a4c2a'
ROLL = '#d0504a'; IRON = '#5a5470'; VOID = '#122a22'; SKIN = '#7ad0a0'; BOOT = '#4a3430'
S = 1.55
HEAD_C = (0, -0.2, 2.75)
FACE_C, FACE_R = (0, -0.35, -0.08), (0.98, 0.82, 0.92)


def _coin(f, x, z, r, gold, name):
    f.shape(ellipse(x, z, r * 1.12, r * 1.12), f.ink, name + '_ink')
    f.shape(ellipse(x, z, r, r), gold, name)
    f.shape(ellipse(x, z, r * 0.72, r * 0.72), glow('#ffef9a', 1.4), name + '_face')
    f.shape(np.array([(x - r * 0.18, z - r * 0.18), (x + r * 0.18, z - r * 0.18), (x + r * 0.18, z + r * 0.18), (x - r * 0.18, z + r * 0.18)]), flat('#8a5a10', 0.5), name + '_hole')
    f.shape(ellipse(x - r * 0.42, z + r * 0.42, r * 0.18, r * 0.18), glow('#ffffff', 4.0), name + '_shine')


def build(root, p):
    flip = p.get('flip', 0.0)
    cloak = mat(CLOAK, 0.6, sheen=0.5, tex=0.15, ground=0.2); cloak_d = mat(CLOAK_D, 0.65, sheen=0.4, tex=0.15, ground=0.2)
    hood = mat(HOOD, 0.6, sheen=0.5, tex=0.15, ground=0); gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0)
    pack = mat(PACK, 0.65, tex=0.3, ground=0.1); pack_d = mat(PACK_D, 0.65, tex=0.3, ground=0.1); skin = mat(SKIN, 0.5, tex=0, ground=0)

    g = node('g', root, (0, 0, 0), (0, 0, 0), S)
    for side in (-1, 1):
        ball(mat(BOOT, 0.5, tex=0.1, ground=0.2), (0.28, 0.38, 0.2), parent=g, loc=(side * 0.42, -0.5, 0.18))
    body = node('body', g, (0, 0, 0), (0.12, 0, 0))
    lathe(cloak, [(1.0, 0.08), (1.16, 0.2), (1.18, 0.7), (1.1, 1.2), (0.9, 1.65), (0.55, 1.95), (0.15, 2.05)], parent=body, squash=(1, 0.92), subsurf=1,
          deform=lambda x, y, z, a, i: (x, y, z - 0.07 * max(0, 1 - z / 0.5) * math.cos(a * 6)))
    torus(mat('#7a4a2a', 0.6, tex=0.2, ground=0), 1.14, 0.09, parent=body, loc=(0, 0, 0.95), scale=(1, 0.92, 1))     # belt
    box(gold, (0.28, 0.1, 0.22), parent=body, loc=(0, -1.06, 0.95), bevel=0.04)
    for side, col in ((-1, '#8a5a30'), (1, '#6a4a7a')):                    # pouches
        ball(mat(col, 0.6, tex=0.2, ground=0), (0.24, 0.18, 0.26), parent=body, loc=(side * 0.72, -0.82, 0.72))
        ball(gold, 0.05, parent=body, loc=(side * 0.72, -1.0, 0.85))

    # the overloaded pack
    pk = node('pack', body, (0, 0.95, 1.45), (0.2, 0, 0))
    ball(pack, (0.95, 0.6, 0.95), parent=pk)
    torus(pack_d, 0.8, 0.07, parent=pk, loc=(0, 0, 0.25), scale=(1.15, 0.75, 1))
    limb(mat(ROLL, 0.7, tex=0.2, ground=0), (-1.05, 0.05, 1.0), (1.05, 0.05, 1.0), 0.32, parent=pk)
    for x in (-0.6, 0.6):
        torus(mat('#e8c890', 0.8, tex=0, ground=0), 0.33, 0.04, parent=pk, loc=(x, 0.05, 1.0), rot=(0, math.pi / 2, 0))
    pan = node('pan', pk, (1.0, 0.1, 0.0), (0, 0.4, 0.3))
    lathe(mat(IRON, 0.4, metal=0.5, tex=0.1, ground=0), [(0.02, 0.0), (0.4, 0.0), (0.45, 0.12)], parent=pan, segs=20, rot=(math.pi / 2, 0, 0))
    limb(mat(IRON, 0.4, metal=0.5, tex=0.1, ground=0), (0, 0.06, -0.4), (0, 0.06, -1.0), 0.05, parent=pan)
    lathe(mat('#ffd8f0', 0.2, spec=0.6, tex=0, ground=0), [(0.12, -0.2), (0.2, -0.15), (0.2, 0.05), (0.08, 0.15), (0.06, 0.3), (0.08, 0.34)], parent=pk, loc=(-0.95, -0.05, 0.1), segs=14)
    ball(glow('#ff7ad8', 2.2), (0.17, 0.17, 0.12), parent=pk, loc=(-0.95, -0.05, -0.05))

    # arms: rubbing hands over the belly, or flipping a coin
    for side in (-1, 1):
        sh = Vector((side * 0.85, -0.1, 1.55))
        if flip and side > 0:
            hand = Vector((1.0, -0.75, 2.05))
        else:
            hand = Vector((side * 0.16, -1.12, 1.3 + side * 0.05))
        el = (sh + hand) / 2 + Vector((side * 0.3, 0.05, -0.25))
        tube(cloak_d, [tuple(sh), tuple(el), tuple(hand)], [0.24, 0.26, 0.28], parent=body, segs=12)
        ball(skin, 0.22, parent=body, loc=tuple(hand + Vector((0, -0.12, 0.02))))
    cp = Vector((1.05, -0.82, 2.85)) if flip else Vector((0.0, -1.32, 1.48))
    coin = node('coin', body, tuple(cp), (math.pi / 2 - 0.6 if flip else math.pi / 2 - 0.3, 0.3, 0))
    lathe(gold, [(0.02, -0.03), (0.17, -0.03), (0.17, 0.03), (0.02, 0.03)], parent=coin, segs=20)
    anchor('coin', body, tuple(cp))

    # the head: a deep hood with curly horns, coin eyes and a glowing grin in the shadow
    head = node('head', body, HEAD_C, (-0.12, flip * 0.25, flip * 0.08))
    h = lathe(hood, [(0.5, -1.15), (1.05, -0.95), (1.25, -0.4), (1.26, 0.2), (1.08, 0.72), (0.7, 1.08), (0.3, 1.28), (0.05, 1.32)], parent=head, segs=40, squash=(1, 0.94))
    cut(h, ball(None, (1.02, 0.95, 1.0), parent=head, loc=(0, -0.95, -0.12), segs=32))
    ball(mat(VOID, 0.8, spec=0.0, tex=0, ground=0), FACE_R, parent=head, loc=FACE_C, segs=32)
    for side in (-1, 1):                                               # curly horns through the hood
        tube(mat(HORN, 0.45, spec=0.3, tex=0.1, ground=0), [(side * 0.6, -0.1, 0.85), (side * 1.0, -0.15, 1.2), (side * 1.25, 0.05, 1.0), (side * 1.15, 0.0, 0.75)],
             [0.17, 0.13, 0.08, 0.02], parent=head, segs=12)
    f = Face(head, FACE_C, FACE_R)
    coin_m = mat(GOLD, 0.3, metal=0.6, emit=GOLD, estr=0.6, tex=0, ground=0)
    for side in (-1, 1):
        _coin(f, side * 0.38, 0.12, 0.25 if not (flip and side > 0) else 0.27, coin_m, 'coin_eye')
    f.brow(-0.38, 0.5, 0.12, -0.2, 0.06, '#5ad8a0', arch=0.3); f.brow(0.38, 0.52 + flip * 0.06, 0.12, -0.2 - flip * 0.3, 0.06, '#5ad8a0', arch=0.3)
    grin = np.array([(x, -0.26 + 0.2 * (x / 0.55) ** 2) for x in np.linspace(-0.55, 0.55, 14)] + [(x, -0.26 - 0.2 * (1 - (x / 0.55) ** 2) ** 0.7 + 0.2 * (x / 0.55) ** 2 * 0.5) for x in np.linspace(0.55, -0.55, 14)])
    f.shape(grin, glow(GOLD, 2.0, base='#ffc030'), 'grin')
    for k in range(-3, 4):                                             # teeth gaps
        x = k * 0.13
        f.stroke([(x, -0.22 + 0.2 * (x / 0.55) ** 2), (x, -0.38 + 0.16 * (x / 0.55) ** 2)], 0.03, flat('#8a5a10', 0.5), 'gap', res=1)
    anchor('face', head, tuple(f.at(0, 0.1, 0.05)))
