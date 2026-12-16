"""Wick, the player: a small hooded flame spirit. The head flame and the weapon are drawn by the game."""
import math
from lib import *

SPEC = dict(id='wick', span=64, density=2.6, scene=dict(rim='#ffc9a0', rim_strength=4.0))

FRAMES = [('idle', dict())]
FRAMES += [(f'run{i}', dict(run=i / 6, lean=0.2, cape=0.5)) for i in range(6)]
FRAMES += [('dash', dict(lean=0.55, cape=0.9, split=1.0, crouch=0.3)),
           ('attack', dict(lean=0.3, cape=0.3, reach=1.0, split=0.5))]

CLOTH = '#4a3454'; HOOD = '#6a4a74'; HOOD_L = '#8a6a94'; DARK = '#1c1420'; RED = '#b0222e'; GOLD = '#e8c27a'


def build(root, p):
    run = p.get('run'); lean = p.get('lean', 0.0); cape = p.get('cape', 0.0)
    split = p.get('split', 0.0); crouch = p.get('crouch', 0.0); reach = p.get('reach', 0.0)
    ph = (run or 0) * math.tau
    amp = 1.0 if run is not None else 0.0
    bob = abs(math.sin(ph)) * 0.14 * amp - crouch * 0.45
    cloth = mat(CLOTH, 0.75, sheen=0.3); hood = mat(HOOD, 0.7, sheen=0.3); dark = mat(DARK, 0.6)
    red = mat(RED, 0.65, sheen=0.4); gold = mat(GOLD, 0.35, metal=0.8, tex=0)

    # legs and boots
    for side in (-1, 1):
        o = ph + (0 if side < 0 else math.pi)
        s = math.sin(o) * amp
        fy = -s * 0.62 + side * split * 0.7
        fz = max(0.0, math.cos(o)) * 0.42 * amp + 0.3
        limb(dark, (side * 0.42, 0, 1.25 + bob), (side * 0.42, fy * 0.6, fz + 0.25), 0.3, 0.27, parent=root)
        ball(dark, (0.36, 0.52, 0.3), parent=root, loc=(side * 0.42, fy - 0.12, fz))

    hips = node('hips', root, (0, 0, bob), (lean, 0, 0))
    # tunic with a flared hem, belt and ember core
    lathe(cloth, [(0.55, 0.78), (1.1, 0.82), (1.0, 1.3), (0.9, 1.95), (0.74, 2.45), (0.4, 2.8)], parent=hips, squash=(1, 0.9), subsurf=1)
    torus(gold, 0.95, 0.11, parent=hips, loc=(0, 0, 1.5), scale=(1, 0.9, 1))
    ball(glow('#ff9a3a', 5), 0.21, parent=hips, loc=(0, -0.88, 1.5))
    # capelet over the shoulders with a clasp, and the cape down the back
    lathe(red, [(1.22, 2.02), (1.2, 2.28), (0.92, 2.62), (0.45, 2.92)], parent=hips, squash=(1, 0.92), subsurf=1)
    ball(gold, (0.16, 0.1, 0.16), parent=hips, loc=(0, -1.08, 2.3))

    def cape_fn(u, v):
        x = (u - 0.5) * (1.7 + 0.8 * v)
        wrap = (abs(u - 0.5) * 2) ** 2
        y = 0.7 - wrap * 0.4 * (1 - v * 0.6) + v * (0.3 + cape * 1.7) + math.sin(u * 7 + v * 5 + ph) * 0.07 * v
        z = 2.75 - v * (2.2 - cape * 1.2) + math.sin(u * 9 + ph * 2) * 0.05 * v * cape
        return (x, y, z)
    surface(red, cape_fn, 9, 9, thickness=0.07, parent=hips, subsurf=1)

    # sleeves and hands
    for side in (-1, 1):
        s = math.sin(ph + (math.pi if side < 0 else 0)) * amp
        hand = (side * 1.1, -s * 0.5, 1.7)
        if side < 0 and reach:
            hand = (-0.5, -1.3 * reach, 2.05)
        limb(cloth, (side * 0.8, 0, 2.3), hand, 0.26, 0.22, parent=hips)
        ball(dark, 0.26, parent=hips, loc=hand)

    # head: a peaked hood around a dark face with two ember eyes
    head = node('head', hips, (0, -0.05 - lean * 0.25, 3.5), (-lean * 0.6, 0, 0))
    h = ball(hood, (1.14, 1.1, 1.06), parent=head, segs=32)
    cut(h, ball(None, (0.84, 0.8, 0.68), parent=head, loc=(0, -0.8, -0.06)))
    tube(hood, [(0, 0.1, 0.3), (0, 0.5, 1.0), (0, 0.82, 1.5)], [0.98, 0.5, 0.1], parent=head)   # the peak the flame burns on
    ball(mat('#070409', 0.9, spec=0.0, tex=0, ground=0), (0.92, 0.86, 0.84), parent=head, loc=(0, 0.02, -0.02))
    for side in (-1, 1):
        ball(glow('#ffd98a', 5), (0.14, 0.09, 0.21), parent=head, loc=(side * 0.31, -0.76, -0.02))
    torus(mat(HOOD_L, 0.6), 0.88, 0.08, parent=head, loc=(0, -0.6, -0.06), rot=(math.pi / 2, 0, 0), scale=(1, 0.82, 1))
    anchor('flame', head, (0, 0.84, 1.56))
    anchor('hand', hips, (-0.9, -0.9, 1.9))

STATES = {'idle': 'idle', 'dash': 'dash', 'attack': 'attack', 'special': 'attack', 'cast': 'attack'}
WALK = [f'run{i}' for i in range(6)]
