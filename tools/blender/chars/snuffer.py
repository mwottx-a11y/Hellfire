"""Snuffer, chibi style (see STYLE.md): a hunched little teal wax goblin under a huge brass candle-snuffer cone that it
wears as a hat. Glowing honey eyes peek out from under the brim, above a long carrot nose and a toothy grin; pointy
ears stick out sideways, wax drips run down its cheeks and its sooty hands and feet are too big for it. Under the hat
its head ends in a little snuffed wick. Back: the snuffer's curled brass handle and finger ring stick out behind.

Frames
  idle       hunched, smug grin, hands ready.
  walk0-3    bouncy waddle, arms swinging, the cone wobbling.
  windup     crouched, both hands lifting the cone high over its bare, wick-topped head, scheming squint.
  attack     the cone slammed down mouth-first on the floor in front of it, both hands pressing on top, shouting.
  recover    the cone jammed back on askew, panting, one hand pushing it straight.
  hit        wince: >_< eyes, squashed, hopping back, the cone knocked up off its head.

Anchors
  eye     between the eyes (eye glow).
  cone    centre of the cone's mouth (on the floor in 'attack': the snuff impact point).
  tip     tip of the cone (extra).
"""
import math
from lib import *

SPAN = 64
SPEC = dict(id='snuffer', span=SPAN, density=2.2, target_z=0.27 * SPAN / 10 / math.cos(math.radians(30)), look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(crouch=1.0, lift=1.0, face='scheme')),
           ('attack', dict(slam=1.0, face='shout')),
           ('recover', dict(askew=1.0, face='tired')),
           ('hit', dict(hit=1.0, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = [f'walk{i}' for i in range(4)]

SKIN = '#3cc48a'; SKIN_L = '#a8f4c8'; SOOT = '#4c2c46'; BRASS = '#eab040'; BRASS_D = '#b8762a'; CLAW = '#fff2dc'
BROW = '#173c2c'; WICK = '#2c1c22'
BODY_C, BODY_R = (0, 0, 0.5), (0.6, 0.52, 0.6)
HEAD_C = (0, -0.1, 1.32)
HEAD_R = (0.92, 0.8, 0.78)
# the snuffer cone: a lathe profile (radius, z) from the mouth up; the tip curls back a little
CONE = [(0.94, -0.02), (1.06, 0.02), (1.04, 0.1), (0.92, 0.22), (0.76, 0.46), (0.58, 0.76), (0.41, 1.06), (0.27, 1.33), (0.16, 1.53), (0.06, 1.66)]
TIPZ = 1.68


def _bend(z):
    return 0.34 * (max(0.0, z - 0.45) / 1.23) ** 2


def _cone_r(z):
    return float(np.interp(z, [q[1] for q in CONE], [q[0] for q in CONE]))


def _claws(parent, at, d, r=0.06, n=3, spread=0.1):
    at = Vector(at); d = Vector(d).normalized()
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-3: side = Vector((1, 0, 0))
    side.normalize()
    cl = mat(CLAW, 0.4, spec=0.4, tex=0, ground=0)
    for k in range(n):
        o = (k - (n - 1) / 2) * spread
        b = at + d * 0.1 + side * o
        spike(cl, tuple(b), tuple(b + d * 0.17 + side * o * 0.6 + Vector((0, 0, -0.03))), r, parent=parent)


def _cone(hat, brass, brass_d, soot):
    """The brass snuffer cone in its own node: mouth at the origin, tip up +Z (curling towards +Y)."""
    lathe(brass, CONE, parent=hat, segs=36, deform=lambda x, y, z, a, i: (x, y + _bend(z), z), subsurf=1)
    torus(brass_d, 1.03, 0.07, parent=hat, loc=(0, 0, 0.05), segs=36)                 # rolled lip
    zb = 0.56; torus(brass_d, _cone_r(zb) + 0.02, 0.05, parent=hat, loc=(0, _bend(zb), zb), segs=32)   # a band
    # soot on the tip, where it snuffs candles
    lathe(soot, [(0.28, 1.3), (0.29, 1.34), (0.17, 1.53), (0.07, 1.67), (0.01, 1.7)], parent=hat, segs=24,
          deform=lambda x, y, z, a, i: (x, y + _bend(z) - 0.004, z + 0.012), subsurf=1)
    ball(brass_d, 0.1, parent=hat, loc=(0, _bend(TIPZ), TIPZ + 0.04))
    # the snuffer's handle: a hinge on the back, a curled brass rod and a finger ring (the back detail)
    zh = 0.52; yh = _cone_r(zh) + _bend(zh)
    ball(brass_d, (0.13, 0.1, 0.16), parent=hat, loc=(0, yh, zh))
    tube(brass, [(0, yh, zh), (0, yh + 0.32, zh - 0.06), (0, yh + 0.62, zh + 0.04), (0, yh + 0.78, zh + 0.26)], 0.055, parent=hat)
    torus(brass_d, 0.2, 0.055, parent=hat, loc=(0, yh + 0.84, zh + 0.46), rot=(math.pi / 2, 0, 0), segs=20, msegs=8)
    anchor('cone', hat, (0, 0, 0))
    anchor('tip', hat, (0, _bend(TIPZ), TIPZ + 0.12))


def build(root, p):
    walk = p.get('walk'); crouch = p.get('crouch', 0.0); lift = p.get('lift', 0.0); slam = p.get('slam', 0.0)
    askew = p.get('askew', 0.0); hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    hop = abs(math.sin(ph)) * 0.2 * amp
    skin = mat(SKIN, 0.42, spec=0.5, sheen=0.2, tex=0.12, ground=0.15)
    skin_l = mat(SKIN_L, 0.35, spec=0.5, emit=SKIN_L, estr=0.15)
    soot = mat(SOOT, 0.6, tex=0.12, ground=0.1)
    brass = mat(BRASS, 0.3, metal=0.75, tex=0.05, ground=0); brass_d = mat(BRASS_D, 0.35, metal=0.7, tex=0, ground=0)

    # big sooty feet on short legs
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        fy = -s * 0.34 - 0.04 + slam * 0.05 - hit * 0.08
        fz = 0.16 + max(0, s) * 0.18 + (hit * 0.16 if side > 0 else hit * 0.08) + slam * 0.04
        fx = side * (0.36 + crouch * 0.1 + hit * 0.06)
        limb(soot, (side * 0.24, 0, 0.52 + hop - crouch * 0.2 + slam * 0.08), (fx, fy + 0.05, fz + 0.1), 0.14, 0.12, parent=root)
        ball(soot, (0.23, 0.32, 0.17), parent=root, loc=(fx, fy, fz), rot=(-hit * 0.3 * (side > 0), 0, 0), subsurf=1)

    lean = 0.22 + crouch * 0.12 - slam * 0.02 - hit * 0.3 - lift * 0.18
    sq = (1 + 0.12 * hit + 0.06 * crouch, 1 + 0.12 * hit, 1 - 0.18 * hit - 0.1 * crouch)
    body = node('body', root, (0, hit * 0.1 + slam * 0.2, 0.4 + hop - crouch * 0.24 + hit * 0.12 + slam * 0.3),
                (lean, 0, hit * 0.1 + math.sin(ph) * 0.06 * amp), sq)
    ball(skin, BODY_R, parent=body, loc=BODY_C, subsurf=1)
    ball(skin_l, (0.36, 0.2, 0.34), parent=body, loc=(0, -0.38, 0.42), subsurf=1)          # paler wax belly
    for x, z, l in ((-0.42, 0.86, 0.32), (0.28, 0.98, 0.42), (0.5, 0.74, 0.26)):         # wax drips over the shoulders
        y = -math.sqrt(max(0.0, 1 - (x / 0.62) ** 2 - ((z - 0.5) / 0.62) ** 2)) * 0.5
        tube(skin_l, [(x, y * 0.9, z), (x * 1.02, y * 1.02, z - l * 0.6), (x * 1.03, y * 1.04, z - l)], [0.07, 0.06, 0.075], parent=body, segs=10)

    for x, z, l in ((-0.18, 0.98, 0.46), (0.22, 0.92, 0.3)):                          # ... and down its back
        y = math.sqrt(max(0.0, 1 - (x / 0.62) ** 2 - ((z - 0.5) / 0.62) ** 2)) * 0.5
        tube(skin_l, [(x, y * 0.9, z), (x * 1.02, y * 1.03, z - l * 0.6), (x * 1.03, y * 1.02, z - l)], [0.075, 0.065, 0.085], parent=body, segs=10)

    # stubby arms with big sooty hands
    for side in (-1, 1):
        sw = math.sin(ph + (math.pi if side < 0 else 0)) * 0.3 * amp
        sh = Vector((side * 0.48, -0.04, 0.78))
        hand = Vector((side * 0.8, -0.3 + sw, 0.32 + abs(sw) * 0.2))
        reach = Vector((side * 0.3, -1, -0.15))
        if lift: hand, reach = Vector((side * 0.98, 0.3, 2.42)), Vector((-side, 0, 0.3))
        if slam: hand, reach = Vector((side * 0.36, -0.78, 0.95)), Vector((side * 0.2, -0.6, -0.8))
        if askew: hand, reach = (Vector((0.95, -0.15, 2.05)), Vector((-0.6, 0, 0.6))) if side > 0 else (Vector((-0.78, -0.35, 0.36)), Vector((-0.3, -1, -0.1)))
        if hit: hand, reach = Vector((side * 1.02, 0.08, 1.5)), Vector((side * 0.3, -0.4, 0.8))
        limb(skin, tuple(sh), tuple(hand), 0.13, 0.12, parent=body)
        ball(soot, 0.21, parent=body, loc=tuple(hand), subsurf=1)
        _claws(body, hand, reach)

    # the head
    head = node('head', body, HEAD_C, (-lean * 0.7 - crouch * 0.05 + hit * 0.2 - lift * 0.15 - slam * 0.25, 0, hit * 0.12 + askew * 0.12))
    ball(skin, HEAD_R, parent=head, segs=32, subsurf=1)
    for side in (-1, 1):                                                                   # pointy goblin ears
        droop = hit * 0.3 + askew * (0.25 if side < 0 else -0.1)
        tube(skin, [(side * 0.7, 0.08, 0.02), (side * 1.05, 0.14, 0.1 - droop * 0.3), (side * 1.42, 0.24, 0.3 - droop)], [0.2, 0.12, 0.02], parent=head, flat=0.42)
        tube(soot, [(side * 0.8, 0.06, 0.03), (side * 1.06, 0.1, 0.1 - droop * 0.3), (side * 1.28, 0.18, 0.24 - droop * 0.85)], [0.1, 0.07, 0.015], parent=head, flat=0.3)
    # wax drips running down the cheeks from under the brim
    for x, l in ((-0.66, 0.3), (0.72, 0.2)):
        z0 = 0.3; y0 = -HEAD_R[1] * math.sqrt(max(0.0, 1 - (x / HEAD_R[0]) ** 2 - (z0 / HEAD_R[2]) ** 2))
        tube(skin_l, [(x, y0, z0), (x * 1.01, y0 * 1.02, z0 - l * 0.6), (x * 0.99, y0 * 1.08, z0 - l)], [0.075, 0.06, 0.08], parent=head, segs=10)
    # a little snuffed wick on top of the head (only seen with the hat off)
    tube(mat(WICK, 0.8, tex=0, ground=0), [(0, 0.02, 0.66), (0.04, 0.0, 0.88), (0.15, 0.04, 0.98), (0.17, 0.1, 1.06)], [0.085, 0.07, 0.06, 0.045], parent=head)
    if lift or slam:                                    # a curl of smoke from the snuffed wick
        smoke = mat('#e8e0f0', 0.8, spec=0.1, emit='#e8e0f0', estr=0.25)
        tube(smoke, [(0.18, 0.1, 1.12), (0.08, 0.12, 1.28), (0.2, 0.14, 1.44), (0.06, 0.16, 1.58)], [0.05, 0.07, 0.06, 0.02], parent=head)

    f = Face(head, (0, 0, 0), HEAD_R)
    f.blush(-0.58, -0.22, 0.15, 0.08, color='#ff8a9c'); f.blush(0.58, -0.22, 0.15, 0.08, color='#ff8a9c')
    eye = dict(iris='#ffa418', iris2='#fff07a', glowing=0.5, pupil='#2a0c14', iris_size=0.84, pupil_size=0.48)
    for side in (-1, 1):
        x = side * 0.34
        if mood == 'hit':
            f.closed(x, 0.04, 0.18, 0.2, '>' if side < 0 else '<', width=0.075)
            f.brow(x, 0.38, 0.1, -0.3, 0.075, BROW, arch=0.0)
        else:
            lid, tilt, lower, brow = dict(idle=(0.16, 0.3, 0.12, 0.45), scheme=(0.34, 0.5, 0.2, 0.6), shout=(0.06, 0.45, 0.0, 0.7),
                                          tired=(0.32, -0.25, 0.05, -0.2))[mood]
            if mood == 'tired' and side > 0: lid = 0.5                       # one eye squashed by the crooked brim
            f.eye(x, 0.02, 0.21, 0.27, lid=lid, tilt=tilt, lower=lower, **eye)
            f.brow(x, 0.38 - lid * 0.2, 0.1, brow, 0.075, BROW, arch=0.0)
    anchor('eye', head, tuple(f.at(0, 0.02, 0.05)))
    if mood == 'idle': f.mouth(0, -0.4, 0.32, 0.15, 'open', fangs=2, teeth=True, tongue=False, curve=0.8)
    elif mood == 'scheme': f.mouth(0, -0.4, 0.36, 0.12, 'open', fangs=2, teeth=True, tongue=False, curve=0.9)
    elif mood == 'shout': f.mouth(0, -0.38, 0.26, 0.26, 'open', fangs=2, curve=0.35)
    elif mood == 'tired': f.mouth(0.04, -0.42, 0.16, 0.13, 'open', curve=0.2)
    else: f.mouth(0, -0.42, 0.2, 0.11, 'wavy', width=0.06)
    # a long carrot nose
    nb = Vector(f.at(0, -0.12, -0.05))
    spike(skin, tuple(nb), tuple(nb + Vector((0, -0.42, -0.2))), 0.15, parent=head, bend=(0, 0.02, 0.05))

    # the cone: on the head, lifted high, slammed on the floor, askew or knocked up
    if lift:
        hat = node('hat', body, (0, 0.42, 2.48), (-0.62, 0, 0))
    elif slam:
        hat = node('hat', root, (0, -1.12, 0), (0, 0, 0))
    else:
        hat = node('hat', head, (askew * 0.14, 0.1 + hit * 0.1, 0.5 + hit * 0.45 + askew * 0.02),
                   (-0.1 - hit * 0.3 + math.sin(ph * 2) * 0.05 * amp, askew * 0.34 - hit * 0.2, 0))
    _cone(hat, brass, brass_d, soot)
