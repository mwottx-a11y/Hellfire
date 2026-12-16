"""Bone Priest (priest): a hunched, robed skeleton in a tall mitre, leaning on a skull-topped staff. Summons imps
and throws homing orbs.

Frames
  idle          standing, staff planted, free hand held up in a crooked blessing.
  walk0..walk3  shuffling walk cycle: robe hem swings, bony toes peek out, the staff is lifted and planted.
                Suggested speed: about 5 frames per second (one full cycle every 0.8 s) at his normal speed.
  windup        the invocation (0.7 s): rears back, staff hoisted off the ground, free hand clawing at the sky,
                jaw hanging open.
  attack        the cast: lunges forwards and thrusts the staff head at the target, free arm flung back, jaw wide.

STATES maps e.state to a frame; WALK lists the cycle.

Anchors
  staff   centre of the skull on top of the staff (orb bullets and the summon flash start here).
  hand    the free (left) hand.

Keep drawing live on top: the staff glow (drawGlow at 'staff', bigger while casting), the summon ring and the
orbs. The staff skull's eyes and the priest's own eyes are baked in.
"""
import math
from lib import *

SPEC = dict(id='priest', span=84, density=2.2)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(cast=1.0)), ('attack', dict(strike=1.0))]
STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

ROBE = '#523478'; ROBE_D = '#3c2560'; MANTLE = '#6c3ea8'; BONE = '#e8dcc8'; BONE_D = '#b8a78e'; GOLD = '#f0c860'
LILAC = '#d890ff'; WOOD = '#7a6250'; VOID = '#12041a'

PROFILE = [(1.2, 0.0), (1.38, 0.1), (1.32, 0.5), (1.08, 1.7), (0.92, 2.8), (0.84, 3.5), (0.5, 3.95)]


def _robe_r(z):
    for (r0, z0), (r1, z1) in zip(PROFILE[:-1], PROFILE[1:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return PROFILE[-1][0]


def _rot(v, rot):
    return tuple(Euler(rot).to_matrix() @ Vector(v))


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _skull(parent, loc, s, bone, void, eye, jaw_open=0.0, rot=(0, 0, 0), teeth=True):
    """A chunky skull facing -Y, about 2*s wide. Returns its node."""
    n = node('skull', parent, loc, rot, s)
    ball(bone, (0.98, 1.0, 0.94), parent=n, loc=(0, 0.05, 0.08), segs=28)
    ball(bone, (0.7, 0.55, 0.5), parent=n, loc=(0, -0.42, -0.5))                       # muzzle
    for side in (-1, 1):
        ball(bone, (0.3, 0.3, 0.22), parent=n, loc=(side * 0.62, -0.45, -0.28))        # cheekbones
        ball(void, (0.3, 0.2, 0.33), parent=n, loc=(side * 0.4, -0.8, 0.08), rot=(0, side * 0.25, 0))
        ball(eye, (0.13, 0.08, 0.15), parent=n, loc=(side * 0.4, -0.93, 0.06))
    ball(void, (0.1, 0.08, 0.15), parent=n, loc=(0, -0.93, -0.3))                       # nose
    jaw = node('jaw', n, (0, -0.2, -0.72), (jaw_open * 0.5, 0, 0))
    ball(bone, (0.56, 0.5, 0.26), parent=jaw, loc=(0, -0.22, -0.16 - jaw_open * 0.12))
    if jaw_open:
        ball(void, (0.4, 0.3, 0.2), parent=n, loc=(0, -0.55, -0.86))
    if teeth:
        for k in range(-2, 3):
            box(bone, (0.15, 0.1, 0.2), parent=n, loc=(k * 0.17, -0.9 + abs(k) * 0.05, -0.72), bevel=0.03)
    return n


def build(root, p):
    walk = p.get('walk'); cast = p.get('cast', 0.0); strike = p.get('strike', 0.0)
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    s = math.sin(ph) * amp; c = math.cos(ph) * amp
    bob = abs(s) * 0.2

    robe = mat(ROBE, 0.8, sheen=0.4); robe_d = mat(ROBE_D, 0.8, sheen=0.3); mantle = mat(MANTLE, 0.7, sheen=0.4)
    bone = mat(BONE, 0.45, tex=0.6); bone_d = mat(BONE_D, 0.5); gold = mat(GOLD, 0.3, metal=0.85, tex=0.2, ground=0)
    wood = mat(WOOD, 0.7); void = mat(VOID, 0.9, spec=0.0, tex=0, ground=0)
    eye = glow(LILAC, 5); lilac = mat('#c88cf0', 0.6, sheen=0.5, tex=0.2, ground=0.15)

    # bony toes peeking from under the hem
    for side in (-1, 1):
        f = s * side
        ball(bone_d, (0.24, 0.36, 0.15), parent=root, loc=(side * 0.48, -0.92 - f * 0.42, 0.14 + max(0, -f) * 0.0 + max(0, f) * 0.16))

    lean = 0.12 - cast * 0.22 + strike * 0.15
    body = node('body', root, (0, cast * 0.2 - strike * 0.25, bob), (lean, s * 0.08, 0))

    # robe: a bell with a swinging hem
    def hem(x, y, z, a, i):
        k = max(0.0, 1 - z / 1.6)
        return (x, y + s * 0.42 * k * (x / 1.3) + strike * 0.3 * k - cast * 0.15 * k, z)
    lathe(robe, PROFILE, parent=body, squash=(1, 0.86), subsurf=1, deform=hem, segs=24)
    torus(mat('#8a5cc8', 0.6, sheen=0.4), 1.36, 0.09, parent=body, loc=(0, strike * 0.25 - cast * 0.12, 0.28), scale=(1, 0.86, 1))

    # stole down the front, ending in a gold tassel
    def stole(u, v):
        z = 3.7 - v * 2.9
        return ((u - 0.5) * 0.5, -(_robe_r(z) * 0.86 + 0.07) + hem(0, 0, z, 0, 0)[1], z)
    surface(lilac, stole, 3, 8, thickness=0.06, parent=body)
    box(gold, (0.56, 0.1, 0.18), parent=body, loc=(0, stole(0.5, 1)[1], 0.78), bevel=0.03)

    # rib cage strapped over the chest, and a spine down the back
    for k, z in enumerate((3.05, 2.65, 2.28)):
        rr = _robe_r(z) + 0.07
        w = 1.05 - k * 0.12
        pts = [(math.sin(a) * rr, -math.cos(a) * rr * 0.86, z + abs(a) * 0.22) for a in (-w, -w * 0.55, -0.18, 0.18, w * 0.55, w)]
        tube(bone, pts[:3], [0.07, 0.11, 0.09], parent=body, segs=8)
        tube(bone, pts[3:], [0.09, 0.11, 0.07], parent=body, segs=8)
    for k in range(5):
        z = 3.1 - k * 0.42
        ball(bone, (0.17, 0.13, 0.14), parent=body, loc=(0, _robe_r(z) * 0.86 + 0.04, z))
    # belt with a dangling charm skull
    torus(gold, _robe_r(1.9) + 0.03, 0.08, parent=body, loc=(0, 0, 1.9), scale=(1, 0.86, 1))
    limb(bone_d, (-0.62, -0.78, 1.9), (-0.7, -0.92, 1.5), 0.03, parent=body)
    _skull(body, (-0.7, -0.95, 1.32), 0.2, bone, void, mat('#2a1838', 0.8, tex=0), teeth=False)

    # mantle over the shoulders
    lathe(mantle, [(1.0, 3.25), (1.22, 3.3), (1.2, 3.55), (0.9, 3.9), (0.45, 4.15)], parent=body, squash=(1, 0.9), subsurf=1)
    torus(gold, 1.22, 0.07, parent=body, loc=(0, 0, 3.36), scale=(1, 0.9, 1))
    ball(gold, (0.2, 0.1, 0.2), parent=body, loc=(0, -1.02, 3.6))
    ball(glow(LILAC, 2.5), (0.1, 0.06, 0.1), parent=body, loc=(0, -1.1, 3.6))

    # --- staff (right hand, +X) ---------------------------------------------------------------------------
    if walk is not None:
        H = (1.42, -0.6 - c * 0.36, 2.7 + max(0, -s) * 0.45); srot = (-c * 0.18, 0.06, 0)
    else:
        H = (1.42 + cast * 0.05 - strike * 0.42, -0.6 + cast * 0.2 - strike * 0.2, 2.7 + cast * 0.85 + strike * 0.6)
        srot = (strike * 0.5 - cast * 0.1, 0.06 + cast * 0.12 - strike * 0.12, 0)
    staff = node('staff', body, H, srot)
    limb(wood, (0, 0, -2.75), (0, 0, 2.3), 0.1, 0.085, parent=staff)
    ball(gold, (0.14, 0.14, 0.1), parent=staff, loc=(0, 0, -2.7))
    for z in (2.05, 2.25):
        torus(gold, 0.12, 0.05, parent=staff, loc=(0, 0, z))
    # a crescent of horn cradling the skull
    for side in (-1, 1):
        spike(bone_d, (side * 0.1, 0.05, 2.25), (side * 0.6, 0.05, 3.55), 0.17, parent=staff, bend=(side * 0.42, 0, -0.25))
    sk = _skull(staff, (0, -0.02, 2.82), 0.46, bone, void, glow(LILAC, 4), jaw_open=0.4 * (cast + strike))
    anchor('staff', staff, (0, -0.05, 2.85))
    # two bone charms swinging from the staff
    for k, dx in enumerate((-0.14, 0.14)):
        sw = (c * 0.2 + strike * 0.3 - cast * 0.1)
        e = _rot((dx * 2.2, sw, -0.55 - k * 0.15), (-srot[0], 0, 0))
        limb(bone_d, (dx, 0, 2.1), (dx + e[0] * 0.5, e[1], 2.1 + e[2]), 0.025, parent=staff)
        ball(bone, 0.09, parent=staff, loc=(dx + e[0] * 0.5, e[1], 2.1 + e[2]))

    # --- arms: wide sleeves, bony hands -------------------------------------------------------------------
    def arm(side, hand, fingers):
        sh = (side * 0.92, -0.05, 3.72)
        el = ((sh[0] + hand[0]) / 2 + side * 0.28, (sh[1] + hand[1]) / 2 + 0.2, (sh[2] + hand[2]) / 2 - 0.3)
        tube(robe_d, [sh, el, hand], [0.3, 0.34, 0.4], parent=body, segs=12)
        torus(gold, 0.36, 0.06, parent=body, loc=hand, rot=_aim(el, hand))
        d = Vector(hand) - Vector(el); d.normalize()
        hp = tuple(Vector(hand) + d * 0.3)
        ball(bone, 0.2, parent=body, loc=hp)
        for f in fingers:
            spike(bone, hp, _add(hp, f), 0.065, parent=body)
        return hp

    arm(1, _add(H, (-0.02, 0.05, 0.0)), [])
    limb(bone, _add(H, (-0.12, -0.02, -0.12)), _add(H, (0.14, -0.1, 0.1)), 0.11, parent=body)   # knuckles round the staff
    if cast:
        hl = (-1.5, -0.75, 5.0); fing = [(-0.3, -0.1, 0.42), (-0.08, -0.15, 0.52), (0.14, -0.1, 0.46), (0.3, 0.0, 0.25)]
    elif strike:
        hl = (-1.75, 0.55, 3.0); fing = [(-0.45, 0.1, 0.1), (-0.42, 0.2, -0.12), (-0.38, 0.0, 0.3)]
    else:
        hl = (-0.95, -1.05 + c * 0.2, 2.95 + abs(s) * 0.05); fing = [(-0.1, -0.12, 0.46), (0.08, -0.14, 0.5), (0.24, -0.2, 0.2)]
    hp = arm(-1, hl, fing)
    anchor('hand', body, hp)

    # --- skull head and mitre -----------------------------------------------------------------------------
    head = node('head', body, (0, -0.32 - strike * 0.25, 4.72 - strike * 0.08), (-0.1 - cast * 0.35 + strike * 0.12 - lean * 0.5, -s * 0.1, 0))
    limb(bone_d, (0, 0.15, -0.9), (0, 0.1, -0.3), 0.2, parent=head)
    _skull(head, (0, 0, 0), 0.86, bone, void, eye, jaw_open=cast * 0.7 + strike * 1.0)
    # mitre: pointed arch, pinched front-to-back, gold band and orphrey, lappets down the back
    def pinch(x, y, z, a, i):
        k = min(1.0, max(0.0, z / 2.2))
        return (x, y * (0.92 - 0.62 * k) + 0.12 * k, z)
    m = node('mitre', head, (0, 0.08, 0.55), (-0.08, 0, 0))
    lathe(mantle, [(0.8, 0.0), (0.9, 0.2), (0.98, 0.7), (0.8, 1.3), (0.45, 1.85), (0.03, 2.25)], parent=m, deform=pinch, subsurf=1, segs=24)
    torus(gold, 0.88, 0.11, parent=m, loc=(0, 0, 0.14), scale=(1, 0.92, 1))
    tube(gold, [pinch(0, -0.9, 0.2, 0, 0), pinch(0, -0.99, 0.7, 0, 0), pinch(0, -0.8, 1.3, 0, 0), pinch(0, -0.45, 1.85, 0, 0), pinch(0, -0.05, 2.22, 0, 0)], 0.07, parent=m, segs=8)
    ball(glow(LILAC, 3), (0.14, 0.08, 0.17), parent=m, loc=_add(pinch(0, -0.97, 0.85, 0, 0), (0, -0.06, 0)))
    ball(gold, 0.1, parent=m, loc=(0, 0.26, 2.3))
    for side in (-1, 1):
        fl = s * 0.15 + strike * 0.5 - cast * 0.3
        tube(lilac, [(side * 0.35, 0.62, 0.1), (side * 0.45, 0.95 + fl * 0.4, -0.6), (side * 0.5, 0.95 + fl, -1.35)], [0.14, 0.15, 0.17], parent=m, flat=0.3, segs=8)


def _aim(a, b):
    """Euler rotation that points local +Z from a towards b."""
    d = Vector(b) - Vector(a)
    return tuple(d.to_track_quat('Z', 'Y').to_euler())
