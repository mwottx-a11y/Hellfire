"""Taper, chibi style (see STYLE.md): a tall, thin taper-candle townsfolk, a little prim. A slender pillar of plain
cream wax that swells gently round its face and tapers to a point with a short wick (no flame: the game draws it),
half-lidded eyes with long lashes, high arched brows and a small prim smile, a shawl of dripping wax over its
shoulders and thin arms with the hands folded neatly in front. Back: a coiled wax bun with two hair sticks at the back
of the head, and the shawl's longest drip down the back ending in a bead.
The wax stays light and neutral because the game tints the sprite.

Frames
  idle       standing straight, hands folded, nose a little in the air.
  walk0-3    small mincing steps, a gentle sway.
  wave       a dainty wave with one hand, eyes closed in a smile.
  sit        sat neatly on the floor, feet out in front, hands in the lap.
  talk       one hand raised mid-gesture, mouth open.
  hit        wince: >_< eyes, squashed, hopping back.

Anchors
  flame   top of the wick, where the game draws the flame.
  mouth   the mouth (speech bubbles).
"""
import math
from lib import *

SPEC = dict(id='taper', span=52, density=2.2, target_z=0.33 * 52 / 10 / math.cos(math.radians(30)), look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('wave', dict(wave=1.0, face='happy')), ('sit', dict(sit=1.0, face='idle')), ('talk', dict(talk=1.0, face='talk')),
           ('hit', dict(hit=1.0, face='hit'))]

STATES = {'idle': 'idle'}
WALK = [f'walk{i}' for i in range(4)]

WAX = '#f6eedc'; WAX_D = '#ece2cc'; WICK = '#3a3034'; EYE = '#4a3a40'; BLUSH = '#ffb4b0'; PIN = '#d8ccb8'
R = 0.72; RZ = 1.4; ZC = 2.3          # the face swell: an ellipsoid this wide and tall, centred here (body-local)
TOP = 3.58
FOOT_H = 0.22
SQ = 0.94


def _r(z):
    if z >= 2.75: return float(np.interp(z, [2.75, 3.1, 3.35, 3.5, TOP], [_r(2.749), 0.53, 0.34, 0.16, 0.02]))
    if z >= 1.3: return R * math.sqrt(max(0.0, 1 - ((z - ZC) / RZ) ** 2))
    return float(np.interp(z, [0.0, 0.12, 0.5, 0.9, 1.3], [0.5, 0.6, 0.56, 0.52, R * math.sqrt(1 - ((1.3 - ZC) / RZ) ** 2)]))


def _surf(a, z, d=0.0):
    r = _r(z) + d
    return (math.sin(a) * r, -math.cos(a) * r * SQ, z)


def build(root, p):
    walk = p.get('walk'); wave = p.get('wave', 0.0); sit = p.get('sit', 0.0); talk = p.get('talk', 0.0)
    hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    sway = math.sin(ph) * 0.06 * amp; hop = abs(math.sin(ph)) * 0.08 * amp
    wax = mat(WAX, 0.45, spec=0.35, sheen=0.2, emit=WAX, estr=0.2); wax_d = mat(WAX_D, 0.5, spec=0.3, emit=WAX_D, estr=0.15)
    wick = mat(WICK, 0.8, tex=0, ground=0)

    # small feet
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        if sit:
            fx, fy, fz, rx = side * 0.28, -0.85, 0.13, -0.9
        else:
            fx = side * (0.27 + hit * 0.05); fy = -s * 0.18 - 0.04 - hit * 0.06
            fz = 0.12 + max(0, s) * 0.1 + (hit * 0.12 if side > 0 else hit * 0.06); rx = -hit * 0.3 * (side > 0)
        fn = node('foot', root, (fx, fy, fz), (rx, 0, 0))
        ball(wax_d, (0.17, 0.25, 0.12), parent=fn, subsurf=1)

    sq = (1 + 0.1 * hit, 1 + 0.1 * hit, 1 - 0.14 * hit)
    bz = FOOT_H - 0.08 + hop + hit * 0.12 - sit * (FOOT_H - 0.02)
    body = node('body', root, (0, hit * 0.1 + sit * 0.2, bz), (-hit * 0.2 - sit * 0.08 + talk * 0.05, sway, hit * 0.08 + wave * 0.06), sq)
    prof = [(0.02, 0.0), (0.4, 0.01), (_r(0.12), 0.08)] + [(_r(z), z) for z in np.linspace(0.3, TOP, 18)]
    lathe(wax, prof, parent=body, squash=(1, SQ), segs=40, subsurf=1)
    tip = TOP
    tube(wick, [(0, 0, tip - 0.04), (0.02, 0, tip + 0.12), (0.06, 0.02, tip + 0.24)], [0.05, 0.045, 0.035], parent=body, segs=8)
    anchor('flame', body, (0.06, 0.02, tip + 0.3))

    # a shawl of dripping wax over the shoulders; its longest drip runs down the back to a bead
    def shawl(x, y, z, a, i):
        if i < 2: return (x, y, z)
        back = 0.5 + 0.5 * math.cos(a - math.pi / 2)                 # 0 at the front, 1 at the back (a is the lathe angle from +X)
        tongue = max(0.0, math.cos(a * 6)) ** 1.5
        return (x, y, z - (0.22 + 0.3 * back) * tongue * (i - 1) / 2)
    zs = 1.36
    lathe(wax_d, [(_r(zs + 0.36) * 0.98, zs + 0.36), (_r(zs + 0.2) + 0.08, zs + 0.22), (_r(zs) + 0.13, zs), (_r(zs - 0.3) + 0.15, zs - 0.32)],
          parent=body, squash=(1, SQ), segs=56, deform=shawl, subsurf=1)
    bk = [_surf(math.pi, zs - 0.25, 0.12), _surf(math.pi, zs - 0.6, 0.05), _surf(math.pi, zs - 0.92, 0.04)]
    tube(wax_d, bk, [0.13, 0.1, 0.08], parent=body, segs=10)
    ball(wax_d, 0.13, parent=body, loc=(bk[-1][0], bk[-1][1] + 0.02, bk[-1][2] - 0.08))
    # back detail: a wax bun with two hairpins
    bun = Vector(_surf(math.pi, 2.62, -0.05))
    ball(wax, (0.3, 0.24, 0.28), parent=body, loc=tuple(bun + Vector((0, 0.08, 0))), subsurf=1)
    torus(wax_d, 0.2, 0.06, parent=body, loc=tuple(bun + Vector((0, 0.2, 0))), rot=(math.pi / 2, 0, 0), segs=20, msegs=8)
    pin = mat(PIN, 0.4, spec=0.5, tex=0, ground=0)
    for side in (-1, 1):
        limb(pin, tuple(bun + Vector((-side * 0.06, 0.14, -0.08))), tuple(bun + Vector((side * 0.34, 0.2, 0.42))), 0.035, 0.025, parent=body)

    # thin arms; hands folded in front
    for side in (-1, 1):
        sw = math.sin(ph + (math.pi if side < 0 else 0)) * 0.16 * amp
        sh = Vector(_surf(side * math.pi / 2, 1.36, -0.04))
        hand = Vector((side * 0.16, -0.62, 0.92))
        el = Vector((side * 0.66, -0.25, 1.05))
        if walk is not None: hand, el = Vector((side * 0.72, -0.1 + sw, 0.82)), Vector((side * 0.72, -0.05, 1.18))
        if wave and side > 0: hand, el = Vector((0.9, -0.3, 2.45)), Vector((0.95, -0.15, 1.75))
        if sit: hand, el = Vector((side * 0.2, -0.72, 0.62)), Vector((side * 0.66, -0.3, 0.95))
        if talk and side > 0: hand, el = Vector((0.95, -0.6, 1.85)), Vector((0.85, -0.25, 1.3))
        if hit: hand, el = Vector((side * 1.0, 0.0, 2.2)), Vector((side * 0.9, 0.0, 1.7))
        tube(wax, [tuple(sh), tuple(el), tuple(hand)], [0.1, 0.09, 0.09], parent=body, segs=10)
        ball(wax, 0.15, parent=body, loc=tuple(hand), subsurf=1)
    if wave:
        for k in range(2):
            a0 = 0.35 + k * 0.32
            pts = [(0.9 + math.cos(a0 + t) * (0.4 + k * 0.08), -0.3, 2.45 + math.sin(a0 + t) * (0.4 + k * 0.08) - 0.05) for t in np.linspace(0, 0.5, 4)]
            tube(wax_d, pts, 0.028, parent=body, segs=6)

    # the face
    f = Face(body, (0, 0, ZC), (R, R * SQ, RZ))
    fz = 2.4 - ZC
    f.blush(-0.45, fz - 0.22, 0.11, 0.06, color=BLUSH); f.blush(0.45, fz - 0.22, 0.11, 0.06, color=BLUSH)
    for side in (-1, 1):
        x = side * 0.26
        if mood == 'hit':
            f.closed(x, fz, 0.13, 0.15, '>' if side < 0 else '<', width=0.06)
            f.brow(x, fz + 0.27, 0.09, -0.3, 0.05, EYE, arch=0.0)
        elif mood == 'happy':
            f.closed(x, fz, 0.13, 0.15, '^', width=0.06)
            f.brow(x, fz + 0.3, 0.1, -0.1, 0.045, EYE, arch=0.35)
        else:
            lid = 0.32 if mood == 'idle' else 0.16
            f.eye(x, fz, 0.17, 0.24, iris=EYE, iris2='#8a7470', pupil='#241a20', lid=lid, tilt=-0.12, iris_size=0.8, lash=1.6, shade='#e0d8e8')
            f.brow(x, fz + 0.33, 0.1, -0.12, 0.045, EYE, arch=0.4)
    mz = fz - 0.33
    if mood == 'idle': f.mouth(0, mz, 0.09, 0.06, 'smile', width=0.045, curve=0.5)
    elif mood == 'happy': f.mouth(0, mz, 0.11, 0.08, 'open', curve=0.5)
    elif mood == 'talk': f.mouth(0, mz + 0.02, 0.08, 0.13, 'o', tongue=False)
    else: f.mouth(0, mz, 0.1, 0.07, 'wavy', width=0.045)
    anchor('mouth', body, tuple(f.at(0, mz - 0.04, 0.05)))
