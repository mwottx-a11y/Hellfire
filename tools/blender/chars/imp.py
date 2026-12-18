"""Cinderling: a mischievous little fire imp, chibi style (see STYLE.md). A big round head with stubby horns, pointy ears,
a flickering flame tuft and a toothy grin, a pot belly glowing like an ember, tiny bat wings and a spade-tipped tail.

Frames
  idle       smug grin, claws at the ready.
  walk0-3    bouncy hop, arms swinging, wings flapping.
  windup     crouched with claws hauled back, scheming squint.
  attack     lunging pounce, claws forward, mouth wide.
  hit        (new) wince: >_< eyes, squashed body, recoiling backwards.
"""
import math
from lib import *

SPEC = dict(id='imp', span=58, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(crouch=1.0, arms=-0.6, face='scheme')), ('attack', dict(lunge=1.0, arms=1.0, face='pounce')),
           ('hit', dict(hit=1.0, face='hit'))]

SKIN = '#f0483c'; SKIN_D = '#5c1a48'; WING = '#8a2a5e'; HORN = '#ffe4b0'; CLAW = '#fff2dc'; BROW = '#5a1030'
BELLY = '#ff9a2a'; BELLY_L = '#ffe07a'; FIRE = '#ff8a1c'; FIRE_L = '#ffd84a'
BODY_C, BODY_R = (0, 0, 0.9), (0.6, 0.54, 0.58)
HEAD_R = (0.97, 0.85, 0.83)


def _claws(parent, at, d, r=0.065, n=3, spread=0.1):
    """n little claws at point `at`, pointing along direction d."""
    at = Vector(at); d = Vector(d).normalized()
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-3: side = Vector((1, 0, 0))
    side.normalize()
    cl = mat(CLAW, 0.4, spec=0.4, tex=0, ground=0)
    for k in range(n):
        o = (k - (n - 1) / 2) * spread
        b = at + d * 0.1 + side * o
        spike(cl, tuple(b), tuple(b + d * 0.2 + side * o * 0.6 + Vector((0, 0, -0.03))), r, parent=parent)


def build(root, p):
    walk = p.get('walk'); crouch = p.get('crouch', 0.0); lunge = p.get('lunge', 0.0); arms = p.get('arms', 0.0)
    hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    hop = abs(math.sin(ph)) * 0.3 * amp
    skin = mat(SKIN, 0.5, sheen=0.2, tex=0.12, ground=0.15); skin_d = mat(SKIN_D, 0.5, sheen=0.2, tex=0.12, ground=0.1)
    horn = mat(HORN, 0.4, spec=0.4, tex=0, ground=0); wing = mat(WING, 0.55, sheen=0.3, tex=0.1, ground=0)

    # big round feet with toe claws
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        fy = -s * 0.36 - 0.05 + lunge * 0.32 * side - hit * 0.1
        fz = 0.17 + max(0, s) * 0.2 + (hit * 0.12 if side > 0 else 0)
        fx = side * (0.36 + crouch * 0.08 + hit * 0.06)
        limb(skin_d, (side * 0.26, 0, 0.55 + hop - crouch * 0.25), (fx, fy + 0.05, fz + 0.1), 0.15, 0.13, parent=root)
        ball(skin_d, (0.25, 0.34, 0.19), parent=root, loc=(fx, fy, fz), subsurf=1)

    sq = (1 + 0.12 * hit + 0.05 * crouch, 1 + 0.12 * hit, 1 - 0.18 * hit - 0.08 * crouch)
    body = node('body', root, (0, -lunge * 0.15 + hit * 0.06, hop - crouch * 0.25 - hit * 0.06), (lunge * 0.42 + crouch * 0.15 - hit * 0.24, 0, hit * 0.1), sq)
    ball(skin, BODY_R, parent=body, loc=BODY_C, subsurf=1)
    belly = Face(body, BODY_C, BODY_R)
    belly.shape(ellipse(0, -0.1, 0.4, 0.36), glow(BELLY, 0.75, base='#c85a1c'), 'belly')
    belly.shape(ellipse(0, -0.14, 0.24, 0.2), glow(BELLY_L, 1.1), 'belly_core')

    # spade-tipped tail
    w = math.sin(ph * 2) * 0.22 + hit * 0.12
    tail = [(0, 0.42, 0.62), (w * 0.5, 0.95, 0.5), (w * 1.4, 1.32, 0.86), (w, 1.3, 1.4)]
    if hit: tail = [(0, 0.42, 0.62), (w * 0.5, 0.8, 0.8), (w, 0.95, 1.4), (w * 1.2, 0.9, 1.95)]     # bristling straight up
    tube(skin_d, tail, [0.1, 0.08, 0.065, 0.055], parent=body)
    tip = node('spade', body, tail[-1], (-0.3, 0, math.pi / 2 + w))
    plate(skin_d, [(0, 0.42), (-0.2, 0.18), (-0.24, 0.04), (-0.12, -0.04), (0, 0.02), (0.12, -0.04), (0.24, 0.04), (0.2, 0.18)], 0.07, parent=tip, loc=(0, 0.035, -0.02), bevel=0.03)

    # tiny bat wings on the back, flapping
    flap = math.sin(ph * 2) * 0.35 * amp + crouch * 0.3 - lunge * 0.2 + hit * 0.5
    for side in (-1, 1):
        wn = node('wing', body, (side * 0.3, 0.36, 1.2), (0.3, 0, side * (0.25 + flap)))
        outline = [(0, -0.1), (0.24, 0.24), (0.55, 0.5), (0.84, 0.5), (0.76, 0.22), (0.62, 0.27), (0.52, 0.04), (0.35, 0.13), (0.18, -0.12)]
        plate(wing, [(side * x, z) for x, z in outline], 0.05, parent=wn, bevel=0.02)
        tube(skin_d, [(0, 0, -0.06), (side * 0.24, 0, 0.24), (side * 0.55, 0, 0.5), (side * 0.84, 0, 0.5)], [0.06, 0.05, 0.04, 0.02], parent=wn)

    # stubby arms with big clawed hands
    for side in (-1, 1):
        sw = math.sin(ph + (math.pi if side < 0 else 0)) * 0.3 * amp
        hand = Vector((side * 0.8, -0.28 + sw, 0.78 + abs(sw) * 0.2))
        if arms > 0: hand = Vector((side * 0.55, -1.05, 1.15))
        if arms < 0: hand = Vector((side * 0.88, 0.3, 1.55))
        if hit: hand = Vector((side * 0.98, 0.05, 1.68))
        sh = Vector((side * 0.5, -0.05, 1.2))
        limb(skin, tuple(sh), tuple(hand), 0.13, 0.12, parent=body)
        ball(skin_d, 0.2, parent=body, loc=tuple(hand), subsurf=1)
        reach = Vector((side * 0.3, -1, -0.1)) if not arms and not hit else (Vector((0, -1, 0.1)) if arms > 0 else Vector((side * 0.3, -0.5, 0.8)))
        _claws(body, hand, reach)

    # the head
    head = node('head', body, (0, -0.12, 1.98), (-lunge * 0.32 - crouch * 0.12 + hit * 0.16, 0, hit * 0.15))
    ball(skin, HEAD_R, parent=head, segs=32, subsurf=1)
    for side in (-1, 1):
        spike(horn, (side * 0.42, 0.06, 0.58), (side * 0.66, 0.14, 1.1), 0.19, parent=head, bend=(side * 0.2, 0, -0.04))
        tube(skin, [(side * 0.8, 0.06, 0.04), (side * 1.15, 0.12, 0.2), (side * 1.38, 0.18, 0.46)], [0.18, 0.12, 0.02], parent=head, flat=0.45)
    # a flickering flame tuft between the horns
    fire = glow(FIRE, 2.2); fire_l = glow(FIRE_L, 2.6)
    lick = math.sin(ph * 2 + 1) * 0.08
    tube(fire, [(0, 0.05, 0.7), (0.05, 0.02, 0.92), (-0.04 + lick, 0.1, 1.12), (0.08 + lick, 0.2, 1.28)], [0.2, 0.15, 0.08, 0.01], parent=head)
    tube(fire_l, [(0.12, -0.02, 0.72), (0.2, 0.0, 0.88), (0.26 + lick, 0.06, 1.0)], [0.1, 0.07, 0.01], parent=head)
    tube(fire, [(-0.14, 0.0, 0.7), (-0.22, 0.02, 0.86), (-0.3 + lick, 0.1, 0.98)], [0.1, 0.07, 0.01], parent=head)

    f = Face(head, (0, 0, 0), HEAD_R)
    f.blush(-0.56, -0.2, 0.15, 0.08, color='#ff9cb0'); f.blush(0.56, -0.2, 0.15, 0.08, color='#ff9cb0')
    eye = dict(iris='#ff9a12', iris2='#ffe04a', glowing=0.45, slit=True, pupil='#2a0818', iris_size=0.88)
    for side in (-1, 1):
        x = side * 0.37
        if mood == 'hit':
            f.closed(x, 0.06, 0.18, 0.2, '>' if side < 0 else '<', width=0.075)
            f.brow(x, 0.42, 0.09, -0.3, 0.075, BROW, arch=0.0)
        else:
            lid, tilt, lower, brow = dict(idle=(0.18, 0.32, 0.1, 0.4), scheme=(0.34, 0.5, 0.18, 0.6), pounce=(0.04, 0.5, 0.0, 0.7))[mood]
            f.eye(x, 0.05, 0.22, 0.27, lid=lid, tilt=tilt, lower=lower, **eye)
            f.brow(x, 0.42 - lid * 0.25, 0.09, brow, 0.075, BROW, arch=0.0)
    if mood == 'idle': f.mouth(0, -0.32, 0.3, 0.17, 'open', fangs=2, curve=0.75)
    elif mood == 'scheme': f.mouth(0, -0.31, 0.34, 0.13, 'open', fangs=2, teeth=True, tongue=False, curve=0.85)
    elif mood == 'pounce': f.mouth(0, -0.3, 0.25, 0.27, 'open', fangs=2, curve=0.4)
    else: f.mouth(0, -0.34, 0.2, 0.12, 'wavy', width=0.06)


STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'idle'}
WALK = [f'walk{i}' for i in range(4)]
