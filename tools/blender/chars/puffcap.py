"""Puffcap, chibi style (see STYLE.md): a grumpy waddling mushroom. A big violet cap with glowing lime spots sits on a
round cream body that is mostly face (heavy-lidded lime eyes, thick cross brows, a pouty frown); tiny nub arms and stubby plum feet. Back: a baby mushroom sprouting from the back of its cap.

Frames
  idle       planted, arms folded in at its sides, scowling.
  walk0-3    waddle: rocking side to side on its stubby feet, cap wobbling.
  windup     cap puffed up big and round, spots blazing, cheeks stuffed full, eyes wide and furious.
  attack     cap squashed down flat, blowing out a puff of spores, eyes squeezed.
  hit        wince: >_< eyes, squashed, hopping back, nub arms flung up.

Anchors
  cap     top of the cap (spore puff origin).
  mouth   the mouth.
"""
import math
from lib import *

SPEC = dict(id='puffcap', span=60, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(puff=1.0, face='puff')), ('attack', dict(squash=1.0, face='blow')), ('hit', dict(hit=1.0, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = [f'walk{i}' for i in range(4)]

CAP = '#9a3ad8'; CAP_D = '#6a2a9a'; GILL = '#e6b4ff'; SPOT = '#b8ff5a'; STEM = '#fff2c4'; FRILL = '#f0d0ff'
FOOT = '#5a2a5e'; BROW = '#3a1450'
BODY_C, BODY_R = (0, 0, 1.18), (0.98, 0.86, 0.94)
# cap dome profile (radius, z) from the curled-under rim up to the crown
CAP_P = [(0.86, -0.12), (1.24, -0.1), (1.4, 0.0), (1.42, 0.14), (1.33, 0.42), (1.1, 0.74), (0.76, 0.98), (0.4, 1.1), (0.05, 1.13)]
# glowing spots: (azimuth from the front, height on the dome 0..1, radius)
SPOTS = [(0.0, 0.62, 0.2), (0.95, 0.42, 0.17), (-0.95, 0.42, 0.17), (0.55, 0.9, 0.13), (-0.6, 0.9, 0.12), (1.8, 0.7, 0.16),
         (-1.8, 0.7, 0.16), (2.4, 0.38, 0.15), (-2.5, 0.4, 0.14), (3.14, 0.75, 0.15), (2.9, 0.15, 0.1), (-1.5, 0.12, 0.1), (1.4, 0.12, 0.1)]


def _cap_r(z):
    return float(np.interp(z, [q[1] for q in CAP_P[2:]], [q[0] for q in CAP_P[2:]]))


def _on_cap(az, h, lift=0.0):
    """Point on the cap dome at azimuth az (0 = front, -Y) and dome height h (0 = rim, 1 = crown), with its normal."""
    z = 0.06 + h * 1.0
    r = _cap_r(z)
    p = Vector((math.sin(az) * r, -math.cos(az) * r, z))
    e = 0.02
    dr = (_cap_r(z + e) - _cap_r(z - e)) / (2 * e)
    n = Vector((math.sin(az), -math.cos(az), -dr)).normalized()
    return p + n * lift, n


def build(root, p):
    walk = p.get('walk'); puff = p.get('puff', 0.0); squash = p.get('squash', 0.0); hit = p.get('hit', 0.0)
    mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    rock = math.sin(ph) * 0.13 * amp
    hop = abs(math.sin(ph)) * 0.12 * amp
    stem = mat(STEM, 0.5, sheen=0.3, emit=STEM, estr=0.16); foot = mat(FOOT, 0.55, tex=0.12, ground=0.1)
    cap = mat(CAP, 0.45, sheen=0.35, tex=0.15, ground=0); cap_d = mat(CAP_D, 0.5, sheen=0.3, tex=0.1, ground=0)
    gill = mat(GILL, 0.5, emit=GILL, estr=0.25); frill = mat(FRILL, 0.5, sheen=0.4, tex=0.1, ground=0)
    spot = glow(SPOT, 0.9 + puff * 0.9 + squash * 0.4, base='#9ae84a')

    # stubby feet
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        fy = -s * 0.3 - 0.02 - hit * 0.08
        fz = 0.15 + max(0, s) * 0.16 + (hit * 0.16 if side > 0 else hit * 0.08)
        fx = side * (0.42 + squash * 0.1 + hit * 0.06)
        limb(foot, (side * 0.3, 0, 0.5 + hop), (fx, fy + 0.04, fz + 0.08), 0.16, 0.14, parent=root)
        ball(foot, (0.26, 0.34, 0.17), parent=root, loc=(fx, fy, fz), rot=(-hit * 0.3 * (side > 0), 0, 0), subsurf=1)

    k = 1 + puff * 0.06
    sq = (k * (1 + 0.12 * hit + 0.12 * squash), k * (1 + 0.12 * hit + 0.1 * squash), k * (1 - 0.16 * hit - 0.14 * squash))
    body = node('body', root, (0, hit * 0.1, hop + hit * 0.14 - squash * 0.02), (-hit * 0.22 + squash * 0.1, rock, hit * 0.1), sq)
    ball(stem, BODY_R, parent=body, loc=BODY_C, segs=36, subsurf=1)
    # tiny nub arms
    for side in (-1, 1):
        sw = math.sin(ph + (math.pi if side < 0 else 0)) * 0.25 * amp
        hand = (side * 1.12, -0.2 + sw, 0.95)
        if puff: hand = (side * 1.22, 0.0, 1.35)
        if squash: hand = (side * 1.28, 0.1, 0.8)
        if hit: hand = (side * 1.22, 0.1, 1.85)
        limb(stem, (side * 0.8, 0, 1.15), hand, 0.15, 0.14, parent=body)
        ball(stem, 0.19, parent=body, loc=hand, subsurf=1)

    # the face
    f = Face(body, BODY_C, BODY_R)
    if mood != 'blow':
        f.blush(-0.6, -0.2, 0.16, 0.09, color='#ff8ab0'); f.blush(0.6, -0.2, 0.16, 0.09, color='#ff8ab0')
    eye = dict(iris='#3a9a22', iris2='#c8ff5a', glowing=0.3, pupil='#14240c', iris_size=0.82, pupil_size=0.5)
    for side in (-1, 1):
        x = side * 0.37
        if mood == 'hit':
            f.closed(x, 0.12, 0.19, 0.21, '>' if side < 0 else '<', width=0.08)
            f.brow(x, 0.48, 0.12, -0.3, 0.09, BROW, arch=0.0)
        elif mood == 'blow':
            f.closed(x, 0.12, 0.18, 0.16, '-', width=0.08)
            f.brow(x, 0.42, 0.13, 0.6, 0.1, BROW, arch=0.0)
        else:
            lid, tilt, lower, brow, h = dict(idle=(0.3, 0.45, 0.12, 0.55, 0.31), puff=(0.04, 0.55, 0.0, 0.75, 0.34))[mood]
            f.eye(x, 0.1, 0.25, h, lid=lid, tilt=tilt, lower=lower, **eye)
            f.brow(x, 0.5 - lid * 0.2, 0.14, brow, 0.11, BROW, arch=0.0)
    if mood == 'idle':
        f.mouth(0, -0.34, 0.2, 0.13, 'frown', width=0.07)
    elif mood == 'puff':
        f.mouth(0, -0.36, 0.1, 0.1, 'wavy', width=0.06)
        for side in (-1, 1):                                    # cheeks stuffed full
            c = Vector(f.at(side * 0.62, -0.3, -0.12))
            ball(stem, (0.38, 0.3, 0.32), parent=body, loc=tuple(c))
            ball(mat('#ff8ab0', 0.6, emit='#ff8ab0', estr=0.15), (0.17, 0.05, 0.1), parent=body, loc=tuple(Vector(f.at(side * 0.66, -0.3, 0.16))),
                 rot=(0, 0, -side * 0.5))
    elif mood == 'blow':
        f.mouth(0, -0.26, 0.12, 0.18, 'o', tongue=False)
    else:
        f.mouth(0, -0.36, 0.2, 0.11, 'wavy', width=0.065)
    anchor('mouth', body, tuple(f.at(0, -0.34, 0.06)))

    # the cap
    wob = math.sin(ph * 2 + 0.6) * 0.06 * amp
    cz = 2.1 + puff * 0.04 - squash * 0.04
    cs = (1 + puff * 0.14 + squash * 0.14, 1 + puff * 0.14 + squash * 0.14, 1 + puff * 0.22 - squash * 0.34)
    capn = node('cap', body, (0, 0.12 + squash * 0.1, cz), (-0.2 + wob - hit * 0.2 - squash * 0.14, -rock * 0.4 + hit * 0.08, 0), cs)
    lathe(cap, CAP_P, parent=capn, segs=40, subsurf=1)
    ball(gill, (1.22, 1.22, 0.14), parent=capn, loc=(0, 0, -0.1))                 # the gills underneath
    for i in range(20):                                                       # gill ridges
        a = i / 20 * math.tau
        limb(mat('#c890f0', 0.5, emit='#c890f0', estr=0.2), (math.sin(a) * 0.5, -math.cos(a) * 0.5, -0.17), (math.sin(a) * 1.2, -math.cos(a) * 1.2, -0.12), 0.03, parent=capn)
    for az, h, r in SPOTS:
        pt, n = _on_cap(az, h, -0.03)
        ball(spot, (r * (1 + puff * 0.25), r * (1 + puff * 0.25), 0.07), parent=capn, loc=tuple(pt), rot=n.to_track_quat('Z', 'Y').to_euler(), segs=16)
    anchor('cap', capn, (0, 0, 1.18))

    # back: a baby mushroom sprouting from the back of the cap
    pt, n = _on_cap(math.pi, 0.5, -0.04)
    sp = node('sprout', capn, tuple(pt), n.to_track_quat('Z', 'Y').to_euler())
    limb(stem, (0, 0, 0), (0, 0.06, 0.36), 0.09, 0.08, parent=sp)
    bc = node('babycap', sp, (0, 0.07, 0.36), (-0.3, 0, 0))
    lathe(cap, [(0.18, -0.05), (0.31, -0.03), (0.32, 0.05), (0.26, 0.17), (0.13, 0.25), (0.01, 0.26)], parent=bc, segs=20, subsurf=1)
    ball(spot, (0.07, 0.07, 0.03), parent=bc, loc=(0, 0.13, 0.2), rot=(-0.6, 0, 0)); ball(spot, (0.05, 0.05, 0.03), parent=bc, loc=(0.2, 0.06, 0.12), rot=(-0.3, 0.9, 0))
    if squash:                                                                # a ring of spores puffing out from under the cap
        for i in range(10):
            a = i / 10 * math.tau + 0.3
            ball(glow('#d8ff8a', 1.2), 0.09 + 0.04 * (i % 3), parent=body, loc=(math.sin(a) * 1.95, -math.cos(a) * 1.8, 1.95 + 0.12 * (i % 2)), segs=12)
