"""Candlekin, chibi style (see STYLE.md): one of Wick's kin, a hub townsfolk. A small, stout, barrel-plump pillar of
plain cream wax with drips running down from its melted top rim and a short wick (no flame: the game draws it), a
simple happy face, stubby nub arms and feet. Back: a twine string tied round its middle with a bow at the back.
The wax stays light and neutral because the game tints the sprite.

Frames
  idle       standing, small happy smile.
  walk0-3    waddle, rocking side to side, arms swinging.
  wave       one arm raised high, waving, beaming.
  sit        sat on the floor, feet stuck out in front, hands on the floor.
  talk       mouth open, both arms out gesturing.
  hit        wince: >_< eyes, squashed, hopping back.

Anchors
  flame   top of the wick, where the game draws the flame.
  mouth   the mouth (speech bubbles).
"""
import math
from lib import *

SPEC = dict(id='candlekin', span=50, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('wave', dict(wave=1.0, face='beam')), ('sit', dict(sit=1.0, face='idle')), ('talk', dict(talk=1.0, face='talk')),
           ('hit', dict(hit=1.0, face='hit'))]

STATES = {'idle': 'idle'}
WALK = [f'walk{i}' for i in range(4)]

WAX = '#f6eedc'; WAX_D = '#e6dcc6'; WICK = '#3a3034'; TWINE = '#d2bf9c'; EYE = '#3a2c34'; BLUSH = '#ffb4b0'
R = 0.98                    # barrel radius at the face
RZ = 2.1                    # the barrel's curvature (an ellipsoid this tall)
ZC = 1.2                    # barrel centre, body-local
TOP = 2.48                  # top rim, body-local
FOOT_H = 0.26               # the body sits on its feet this high


def _r(z):
    return R * math.sqrt(max(0.0, 1 - ((z - ZC) / RZ) ** 2))


def _surf(a, z, d=0.0):
    """Point on the barrel at azimuth a (0 = front, -Y) and height z, lifted d."""
    r = _r(z) + d
    return (math.sin(a) * r, -math.cos(a) * r * 0.94, z)


def build(root, p):
    walk = p.get('walk'); wave = p.get('wave', 0.0); sit = p.get('sit', 0.0); talk = p.get('talk', 0.0)
    hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    rock = math.sin(ph) * 0.1 * amp; hop = abs(math.sin(ph)) * 0.12 * amp
    wax = mat(WAX, 0.45, spec=0.35, sheen=0.2, emit=WAX, estr=0.2); wax_d = mat(WAX_D, 0.5, spec=0.3, emit=WAX_D, estr=0.15)
    wick = mat(WICK, 0.8, tex=0, ground=0); twine = mat(TWINE, 0.7, sheen=0.3, tex=0.1, ground=0)

    # stubby feet
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        if sit:
            fx, fy, fz, rx = side * 0.42, -0.72, 0.17, -0.9
        else:
            fx = side * (0.42 + hit * 0.06); fy = -s * 0.26 - 0.05 - hit * 0.08
            fz = 0.15 + max(0, s) * 0.14 + (hit * 0.14 if side > 0 else hit * 0.07); rx = -hit * 0.3 * (side > 0)
        fn = node('foot', root, (fx, fy, fz), (rx, 0, 0))
        ball(wax_d, (0.24, 0.32, 0.16), parent=fn, subsurf=1)

    sq = (1 + 0.1 * hit, 1 + 0.1 * hit, 1 - 0.14 * hit)
    bz = FOOT_H - 0.1 + hop + hit * 0.14 - sit * (FOOT_H - 0.04)
    body = node('body', root, (0, hit * 0.1 + sit * 0.22, bz), (-hit * 0.22 - sit * 0.16 + talk * 0.08, rock, hit * 0.08 + wave * 0.06), sq)
    prof = [(0.02, 0.0), (0.5, 0.01), (0.72, 0.06), (_r(0.18) * 0.98, 0.16)] + [(_r(z), z) for z in np.linspace(0.3, TOP - 0.06, 10)]
    prof += [(_r(TOP) * 0.96, TOP + 0.04), (_r(TOP) * 0.82, TOP + 0.1), (0.5, TOP + 0.06), (0.2, TOP + 0.02), (0.02, TOP + 0.01)]
    lathe(wax, prof, parent=body, squash=(1, 0.94), segs=40, subsurf=1)
    # wax drips running down from the rim (short ones over the face)
    for a, l in ((0.42, 0.2), (-0.5, 0.14), (1.15, 0.5), (-1.3, 0.36), (2.05, 0.3), (-2.2, 0.52), (2.75, 0.42), (3.14, 0.62)):
        pts = [_surf(a, TOP + 0.04 - k * l / 3, 0.0) for k in range(4)]
        tube(wax, pts, [0.11, 0.1, 0.09, 0.12], parent=body, segs=10, res=4)
    # the wick
    tube(wick, [(0, 0, TOP - 0.02), (0.02, 0, TOP + 0.16), (0.07, 0.02, TOP + 0.3)], [0.06, 0.05, 0.04], parent=body, segs=8)
    anchor('flame', body, (0.07, 0.02, TOP + 0.36))
    # back detail: a twine string tied round the middle with a bow at the back
    zt = 0.95
    torus(twine, 1.0, 0.045, parent=body, loc=(0, 0, zt), scale=(_r(zt) + 0.02, (_r(zt) + 0.02) * 0.94, 1), segs=40, msegs=8)
    bk = Vector(_surf(math.pi, zt, 0.05))
    for side in (-1, 1):
        tube(twine, [tuple(bk), tuple(bk + Vector((side * 0.16, 0.08, 0.12))), tuple(bk + Vector((side * 0.3, 0.05, 0.04))),
                     tuple(bk + Vector((side * 0.16, 0.06, -0.06))), tuple(bk)], 0.05, parent=body, segs=8, res=3)
        tube(twine, [tuple(bk), tuple(bk + Vector((side * 0.1, 0.06, -0.2))), tuple(bk + Vector((side * 0.16, 0.05, -0.34)))], [0.045, 0.04, 0.03], parent=body, segs=8)
    ball(twine, 0.07, parent=body, loc=tuple(bk))

    # stubby nub arms
    for side in (-1, 1):
        sw = math.sin(ph + (math.pi if side < 0 else 0)) * 0.24 * amp
        sh = Vector(_surf(side * math.pi / 2, 1.3, -0.12))
        hand = Vector((side * 1.22, -0.12 + sw, 0.85))
        if wave and side > 0: hand = Vector((1.15, -0.2, 2.35))
        if sit: hand = Vector((side * 1.2, -0.1, 0.42))
        if talk: hand = Vector((side * 1.2, -0.55, 1.4 + 0.12 * side))
        if hit: hand = Vector((side * 1.3, 0.05, 2.0))
        mid = (sh + hand) / 2 + Vector((side * 0.08, 0, 0))
        tube(wax, [tuple(sh), tuple(mid), tuple(hand)], [0.15, 0.14, 0.14], parent=body, segs=12)
        ball(wax, 0.2, parent=body, loc=tuple(hand), subsurf=1)
    if wave:                                                    # little motion ticks beside the waving hand
        for k in range(2):
            a0 = 0.35 + k * 0.32
            pts = [(1.15 + math.cos(a0 + t) * (0.45 + k * 0.08), -0.2, 2.35 + math.sin(a0 + t) * (0.45 + k * 0.08) - 0.05) for t in np.linspace(0, 0.5, 4)]
            tube(wax_d, pts, 0.03, parent=body, segs=6)

    # the face, painted on the barrel
    f = Face(body, (0, 0, ZC), (R, R * 0.94, RZ))
    fz = 1.62
    f.blush(-0.6, fz - 0.24 - ZC, 0.15, 0.08, color=BLUSH); f.blush(0.6, fz - 0.24 - ZC, 0.15, 0.08, color=BLUSH)
    for side in (-1, 1):
        x = side * 0.34; z = fz - ZC
        if mood == 'hit':
            f.closed(x, z, 0.16, 0.18, '>' if side < 0 else '<', width=0.07)
        elif mood == 'beam':
            f.closed(x, z, 0.16, 0.18, '^', width=0.07)
        else:
            f.shape(ellipse(x, z, 0.13, 0.19), flat(EYE, 0.4, spec=0.3), 'eye')
            f.shape(ellipse(x - 0.04, z + 0.07, 0.05, 0.06), glow('#ffffff', 4.0), 'shine')
            f.shape(ellipse(x + 0.045, z - 0.08, 0.025, 0.025), glow('#ffffff', 4.0), 'shine2')
        if mood == 'hit': f.brow(x, z + 0.3, 0.1, -0.3, 0.06, EYE, arch=0.0)
    mz = fz - 0.36 - ZC
    if mood == 'idle': f.mouth(0, mz, 0.15, 0.1, 'open', curve=0.6)
    elif mood == 'beam': f.mouth(0, mz, 0.2, 0.16, 'open', curve=0.5)
    elif mood == 'talk': f.mouth(0, mz + 0.02, 0.15, 0.2, 'open', curve=0.2)
    else: f.mouth(0, mz, 0.15, 0.09, 'wavy', width=0.055)
    anchor('mouth', body, tuple(f.at(0, mz - 0.06, 0.05)))
