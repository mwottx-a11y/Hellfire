"""Azhkar, the Ashen King (final boss): a towering armoured king in a spiked crown and a great purple cape,
ash-pale mask, a violet heart-gem burning in his breastplate, wielding a rune-lit greatsword.

Frames
  idle          standing tall, sword held upright at his right side.
  walk0..walk3  heavy stride, cape swaying, sword carried upright. Suggested speed: about 7 frames per second
                (one cycle every 0.55 s) at full speed.
  windup        sword wound back high over the right shoulder in both hands, torso coiled: every sword attack
                (dash-slash, sword wave volley) starts here.
  slash         the cut delivered: deep lunge, blade swept down across his front to the lower left, cape flying.
  channel       levitating (the model itself is lifted about 7 px, so do not also raise the sprite; only add the
                small sine bob), sword held point-up before his face in both hands, cape billowing: meteor rain and
                the crown of flames.
  recover       spent: down on one knee, leaning on the sword planted in front of him, head bowed. The big
                damage window.
  roar          the enrage (phase change): feet planted wide, chest out, head thrown back, both arms flung up in a V,
                sword thrust at the sky, free hand clawed.

STATES maps e.state to a frame; WALK lists the cycle.

Anchors
  crown   top centre of the crown: draw the live crown flame here (bigger in phase two).
  back    between the shoulder blades: origin of the phase-two flame wings.
  core    the heart-gem in the chest (pulsing glow).
  eyes    between the eyes (phase two can overlay white eyes here).
  blade   middle of the sword blade (sword glow, wave spawn).
  tip     sword tip.

Keep drawing live on top: the crown flame, the phase-two flame wings, the pulsing chest glow, the sword's glow
and slash / thrust streaks, telegraphs. Baked in: violet eyes, the gem, the lit fuller of the sword.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='azhkar', span=130, density=1.7, scene=dict(rim='#d0b8ff', rim_strength=4.0))

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [(n, dict(pose=n)) for n in ('windup', 'slash', 'channel', 'recover', 'roar')]
STATES = {'idle': 'idle', 'windup': 'windup', 'slash': 'slash', 'channel': 'channel', 'recover': 'recover', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

ARMOUR = '#62508e'; ARMOUR_L = '#806cb0'; ARMOUR_D = '#483a66'; CAPE = '#5c28a4'; CAPE_D = '#44207c'
GOLD = '#f0c860'; ASH = '#d8d0e0'; VIOLET = '#c060ff'; BLADE = '#b4a8d0'; LEATHER = '#4a3440'

HIP = 3.0


def _v(x):
    return Vector(x)


def _ik(a, c, l1, l2, pole):
    a, c = _v(a), _v(c)
    d = c - a; L = max(1e-4, d.length); u = d / L
    L = min(L, (l1 + l2) * 0.999)
    along = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(0.0, l1 * l1 - along * along))
    pv = _v(pole); pv = pv - u * pv.dot(u)
    if pv.length < 1e-4: pv = Vector((0, 0, -1))
    pv.normalize()
    return a + u * along + pv * h


def _orient(d, b):
    """Euler rotation taking local +Z to d and local +X as near b as possible."""
    z = _v(d).normalized(); x = _v(b); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def _aim(f):
    return tuple(_v(f).to_track_quat('Z', 'Y').to_euler())


def _sword(parent, loc, rot, M):
    """Greatsword: grip at the origin, blade along local +Z, flat of the blade in the local XZ plane."""
    n = node('sword', parent, loc, rot)
    limb(M['leather'], (0, 0, -0.8), (0, 0, 0.5), 0.13, parent=n)
    ball(M['gold'], 0.24, parent=n, loc=(0, 0, -0.95))
    box(M['gold'], (1.9, 0.3, 0.26), parent=n, loc=(0, 0, 0.62), bevel=0.07)
    for side in (-1, 1):
        spike(M['gold'], (side * 0.85, 0, 0.62), (side * 1.25, 0, 1.0), 0.14, parent=n)
    ball(M['gem'], (0.17, 0.2, 0.17), parent=n, loc=(0, 0, 0.62))
    plate(M['blade'], [(-0.42, 0.7), (0.42, 0.7), (0.4, 4.4), (0.0, 5.4), (-0.4, 4.4)], 0.18, parent=n, bevel=0.07)
    plate(M['armour_d'], [(-0.17, 0.75), (0.17, 0.75), (0.15, 4.0), (0.0, 4.5), (-0.15, 4.0)], 0.24, parent=n, bevel=0.03)
    for y in (-0.13, 0.13):
        limb(M['rune'], (0, y, 1.0), (0, y, 4.1), 0.05, 0.03, parent=n)
    anchor('blade', n, (0, 0, 3.0)); anchor('tip', n, (0, 0, 5.4))
    return n


def _pose(p):
    walk = p.get('walk'); name = p.get('pose', 'idle')
    ph = (walk or 0) * math.tau
    P = dict(lean=0.03, twist=0.0, by=0.0, bz=0.0, lift=0.0, head=(0.0, 0.0), flare=0.0, spread=0.0, sway=0.0, cape_len=1.0,
             grip=(2.05, -0.85, 4.75), d=(0.42, -0.25, -0.87), b=(1.0, 0.3, 0.4), hr=0.2, hl=None, lfree=(-2.15, -0.6, 3.2),
             feet=[(-0.8, 0.0, 0.0), (0.8, -0.1, 0.0)], toe=0.0, knee=[(0, -1, 0.2), (0, -1, 0.2)], ph=ph)
    if walk is not None:
        s = math.sin(ph)
        feet = []
        for side in (-1, 1):
            o = ph + (0 if side < 0 else math.pi)
            feet.append((side * 0.75, -math.sin(o) * 1.25 + 0.1, max(0.0, math.cos(o)) * 0.6))
        P.update(lean=0.1, bz=abs(s) * 0.22 - 0.12, twist=s * 0.1, flare=0.35, sway=s, feet=feet,
                 grip=(2.35, -0.2 + s * 0.3, 4.0 + abs(s) * 0.2), d=(0.2, 0.62, -0.75 + s * 0.05), b=(1.0, -0.1, 0.2),
                 lfree=(-2.2, -0.5 - s * 0.9, 3.3 + abs(s) * 0.15))
    elif name == 'windup':
        P.update(lean=-0.12, twist=0.45, bz=-0.3, head=(0.05, -0.35), flare=0.2,
                 grip=(1.5, 0.35, 6.7), d=(0.45, 0.82, 0.33), b=(0.75, -0.55, 0.35), hr=0.2, hl=-0.45,
                 feet=[(-0.9, -1.0, 0.0), (0.9, 0.85, 0.0)])
    elif name == 'slash':
        P.update(lean=0.42, twist=-0.5, by=-0.5, bz=-0.75, head=(-0.3, 0.35), flare=1.0, sway=-0.5,
                 grip=(0.3, -1.9, 4.0), d=(-0.75, -0.48, -0.44), b=(0.4, -0.85, 0.3), hr=0.2, hl=-0.45,
                 feet=[(-0.95, -1.7, 0.0), (0.95, 1.5, 0.15)])
    elif name == 'channel':
        P.update(lean=-0.06, lift=0.8, head=(-0.25, 0.0), flare=0.45, spread=1.0,
                 grip=(0.0, -1.35, 4.8), d=(0.0, 0.12, 1.0), b=(1.0, 0.0, 0.0), hr=0.2, hl=-0.45,
                 feet=[(-0.6, 0.25, 0.25), (0.6, -0.2, 0.55)], toe=1.0)
    elif name == 'recover':
        P.update(lean=0.42, twist=0.0, by=0.3, bz=-1.15, head=(0.32, 0.0), flare=0.25, cape_len=0.8,
                 grip=(0.95, -1.5, 4.9), d=(0.22, -0.2, -0.95), b=(1.0, 0.0, 0.2), hr=0.2, hl=-0.5,
                 feet=[(-0.9, -1.25, 0.0), (0.85, 1.6, 0.0)], knee=[(0, -1, 0.4), (0.2, -0.3, -1)])
    elif name == 'roar':
        P.update(lean=-0.22, by=0.15, bz=-0.35, head=(-0.5, 0.0), flare=0.5, spread=1.3,
                 grip=(2.45, -0.6, 4.4), d=(0.42, -0.1, 0.9), b=(0.9, 0.3, -0.4), hr=0.2, hl=None, lfree=(-3.0, -0.7, 6.3),
                 feet=[(-1.3, -0.2, 0.0), (1.3, 0.1, 0.0)])
    return P


def build(root, p):
    P = _pose(p)
    M = dict(
        armour=mat(ARMOUR, 0.45, metal=0.3, tex=0.6), armour_l=mat(ARMOUR_L, 0.4, metal=0.3, tex=0.6),
        armour_d=mat(ARMOUR_D, 0.5, metal=0.25), cape=mat(CAPE, 0.75, sheen=0.5), cape_d=mat(CAPE_D, 0.8, sheen=0.3),
        gold=mat(GOLD, 0.3, metal=0.85, tex=0.2, ground=0), ash=mat(ASH, 0.5, tex=0.7, ground=0),
        void=mat('#100818', 0.9, spec=0, tex=0, ground=0), leather=mat(LEATHER, 0.7),
        blade=mat(BLADE, 0.55, metal=0.35, tex=0.4, ground=0), eye=glow(VIOLET, 5),
        gem=glow(VIOLET, 2.6, base='#9040d0'), rune=glow(VIOLET, 2.2, base='#a050e0'))
    A, AL, AD, gold = M['armour'], M['armour_l'], M['armour_d'], M['gold']

    lift = P['lift']
    hip = _v((0, P['by'], HIP + P['bz'] + lift))
    Rb = Euler((P['lean'], 0, P['twist'])).to_matrix()
    W = lambda v: hip + Rb @ _v(v)
    body = node('body', root, hip, (P['lean'], 0, P['twist']))

    # --- legs: armoured greaves and sabatons ----------------------------------------------------------------
    for i, side in enumerate((-1, 1)):
        fx, fy, fz = P['feet'][i]; fz += lift
        toe = P['toe']
        ankle = _v((fx, fy + 0.2, fz + 0.62 + toe * 0.1))
        h = W((side * 0.72, 0.05, 0.05))
        knee = _ik(h, ankle, 1.45, 1.45, P['knee'][i])
        tube(AD, [h, knee], [0.6, 0.5], parent=root, res=1, segs=12)
        tube(A, [knee, ankle], [0.56, 0.42], parent=root, res=1, segs=12)
        f = (knee - h).normalized()
        ball(gold, (0.42, 0.42, 0.42), parent=root, loc=knee + _v((0, -0.28, 0.05)))
        spike(gold, knee + _v((0, -0.4, 0.1)), knee + _v((0, -0.62, 0.75)), 0.2, parent=root)
        ball(AD, (0.56, 0.86, 0.44), parent=root, loc=(fx, fy - 0.15, fz + 0.4 - toe * 0.1), rot=(-0.7 * toe - (0.5 if fz - lift > 0.3 else 0), 0, 0))
        torus(gold, 0.45, 0.08, parent=root, loc=tuple(ankle + _v((0, 0, 0.15))))

    # --- torso ----------------------------------------------------------------------------------------------
    lathe(A, [(0.85, -0.45), (1.3, -0.2), (1.25, 0.6), (1.5, 1.6), (1.82, 2.5), (1.6, 3.05), (0.8, 3.4)], parent=body, squash=(1, 0.74), subsurf=1, segs=24)
    torus(gold, 1.3, 0.14, parent=body, loc=(0, 0, 0.55), scale=(1, 0.76, 1))
    # tassets and a tabard between them
    for k in range(8):
        a = (k + 0.5) / 8 * math.tau
        if abs(math.cos(a)) < 0.3 and math.sin(a) < 0: continue
        n = node('tasset', body, (math.cos(a) * 1.3, math.sin(a) * 1.0, 0.2), (0, 0, a + math.pi / 2))
        box(AL, (0.85, 0.16, 1.5), parent=n, loc=(0, -0.1, -0.75), rot=(-0.18, 0, 0), bevel=0.07)
        box(gold, (0.9, 0.2, 0.14), parent=n, loc=(0, -0.22, -1.45), rot=(-0.18, 0, 0), bevel=0.04)
    sw = P['sway']

    def tabard(u, v):
        return ((u - 0.5) * (0.95 + 0.2 * v) + sw * 0.25 * v, -1.02 - 0.12 * v - P['flare'] * 0.0 + abs(sw) * 0.2 * v, 0.5 - v * 2.3)
    surface(M['cape'], tabard, 4, 6, thickness=0.08, parent=body, subsurf=1)
    box(gold, (1.2, 0.12, 0.16), parent=body, loc=(sw * 0.25, -1.14 + abs(sw) * 0.2, -1.78), bevel=0.04)
    # breastplate ridge, gold filigree and the heart-gem
    tube(gold, [(0, -1.0, 0.7), (0, -1.22, 1.6), (0, -1.34, 2.4), (0, -1.1, 3.1)], 0.07, parent=body, segs=8)
    for side in (-1, 1):
        tube(gold, [(side * 0.12, -1.3, 1.5), (side * 0.75, -1.12, 1.25), (side * 1.3, -0.72, 1.45)], 0.065, parent=body, segs=8)
        tube(gold, [(side * 0.25, -1.3, 2.75), (side * 0.9, -1.12, 2.95), (side * 1.45, -0.7, 2.8)], 0.065, parent=body, segs=8)
    gem = node('gem', body, (0, -1.33, 2.15), (0.1, math.pi / 4, 0))
    box(gold, (0.62, 0.2, 0.62), parent=gem, bevel=0.05)
    box(M['gem'], (0.44, 0.3, 0.44), parent=gem, bevel=0.08)
    anchor('core', body, (0, -1.5, 2.15))
    anchor('back', body, (0, 1.2, 2.7))

    # --- cape and high collar -------------------------------------------------------------------------------
    fl = P['flare']; sp = P['spread']; cl = P['cape_len']

    def cape_fn(u, v):
        x = (u - 0.5) * (3.5 + (1.9 + sp * 1.6) * v)
        wrap = (abs(u - 0.5) * 2) ** 2
        y = 1.05 - wrap * (0.9 - 0.5 * v) + v * (0.5 + fl * 2.3) + math.sin(u * 8 + P['ph']) * 0.16 * v
        z = 3.05 - v * (5.5 * cl - fl * 1.6 - sp * 0.5) - wrap * sp * 0.5 * v + math.sin(u * 11 + P['ph'] * 2) * 0.1 * v
        if v > 0.99: z += 0.5 * (round(u * 14) % 2) * (0.6 + 0.4 * math.sin(u * 31))
        return (x + sw * 0.5 * v, y, z)
    surface(M['cape'], cape_fn, 15, 10, thickness=0.09, parent=body, subsurf=1)
    tube(gold, [cape_fn(u, 0.9) for u in (0.0, 0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88, 1.0)], 0.07, parent=body, segs=6)

    cx, cy, cz = cape_fn(0.5, 0.42)
    sig = node('sigil', body, (cx, cy + 0.1, cz), (math.atan2(0.5 + fl * 2.3, 5.5 * cl - fl * 1.6), 0, 0))
    torus(gold, 0.62, 0.07, parent=sig, rot=(math.pi / 2, 0, 0))
    for k in range(5):
        a = math.pi / 2 + (k - 2) * 0.5
        tube(gold, [(math.cos(a) * 0.62, 0, math.sin(a) * 0.62), (math.cos(a) * 1.05, 0, math.sin(a) * (1.25 if k == 2 else 1.0))], [0.13, 0.02], parent=sig, res=1, segs=6, flat=0.5)
    ball(M['gem'], (0.2, 0.1, 0.2), parent=sig)

    def collar(u, v):
        a = R(-35 + 250 * u)
        r = 1.1 + 0.4 * v
        return (math.cos(a) * r * 1.15, math.sin(a) * r * 0.85 + 0.25, 3.0 + v * (0.75 + 0.55 * max(0.0, math.sin(a))))
    surface(M['cape_d'], collar, 11, 4, thickness=0.1, parent=body, subsurf=1)
    tube(gold, [collar(u / 8, 1.0) for u in range(9)], 0.07, parent=body, segs=6)

    # --- pauldrons ------------------------------------------------------------------------------------------
    for side in (-1, 1):
        pa = node('pauldron', body, (side * 1.95, 0.0, 2.95), (0, side * 0.3, 0))
        ball(AL, (1.05, 0.95, 0.72), parent=pa)
        torus(gold, 0.98, 0.1, parent=pa, loc=(0, 0, -0.12), scale=(1.02, 0.95, 1))
        ball(AL, (0.85, 0.8, 0.5), parent=pa, loc=(side * 0.3, 0, -0.5))
        torus(gold, 0.8, 0.08, parent=pa, loc=(side * 0.3, 0, -0.62), scale=(1.02, 0.95, 1))
        spike(gold, (side * 0.45, 0, 0.45), (side * 1.25, 0.1, 1.55), 0.34, parent=pa, bend=(side * 0.35, 0, -0.1))
        spike(gold, (side * 0.2, 0.5, 0.4), (side * 0.75, 0.85, 1.15), 0.22, parent=pa, bend=(side * 0.15, 0.1, 0))

    # --- head: helm, ashen mask, crown ----------------------------------------------------------------------
    lathe(AD, [(0.75, 3.2), (0.62, 3.5), (0.6, 3.9)], parent=body, segs=16)
    head = node('head', body, (0, -0.12, 4.35), (P['head'][0], 0, P['head'][1] - P['twist'] * 0.6))
    ball(AD, (0.86, 0.92, 0.96), parent=head, segs=28)
    ball(M['ash'], (0.66, 0.42, 0.78), parent=head, loc=(0, -0.62, -0.1))
    box(M['ash'], (0.5, 0.3, 0.5), parent=head, loc=(0, -0.72, -0.75), rot=(0.25, 0, 0), bevel=0.1)       # jutting chin guard
    for side in (-1, 1):
        ball(M['void'], (0.26, 0.14, 0.17), parent=head, loc=(side * 0.3, -0.93, 0.08), rot=(0, side * 0.35, 0))
        ball(M['eye'], (0.17, 0.08, 0.075), parent=head, loc=(side * 0.3, -1.0, 0.07), rot=(0, side * 0.4, 0))
        box(AD, (0.2, 0.5, 0.95), parent=head, loc=(side * 0.74, -0.42, -0.3), rot=(0, 0, side * 0.3), bevel=0.07)   # cheek guards
        tube(AD, [(side * 0.12, -0.98, 0.3), (side * 0.36, -0.98, 0.36), (side * 0.6, -0.84, 0.22)], [0.09, 0.1, 0.06], parent=head, segs=8)   # brow
    for k in (-1, 0, 1):
        box(M['void'], (0.06, 0.1, 0.3), parent=head, loc=(k * 0.15, -0.96, -0.52), rot=(0.2, 0, 0))
    anchor('eyes', head, (0, -1.02, 0.07))
    torus(gold, 0.84, 0.15, parent=head, loc=(0, 0, 0.5), scale=(1, 1.04, 1.3))
    for k in range(8):
        a = k / 8 * math.tau - math.pi / 2
        hgt = 1.55 if k == 0 else (0.95 if k % 2 else 1.25)
        b0 = (math.cos(a) * 0.84, math.sin(a) * 0.87, 0.55)
        tube(gold, [b0, (math.cos(a) * 0.98, math.sin(a) * 1.0, 0.55 + hgt)], [0.28, 0.03], parent=head, res=1, segs=8)
    ball(M['gem'], (0.14, 0.1, 0.16), parent=head, loc=(0, -0.99, 0.55))
    ball(glow(VIOLET, 1.6, base='#8040c0'), (0.3, 0.3, 0.2), parent=head, loc=(0, 0, 1.0))     # embers in the crown; the flame is live
    anchor('crown', head, (0, 0, 1.55))

    # --- sword and arms -------------------------------------------------------------------------------------
    rot = _orient(P['d'], P['b'])
    grip = _v(P['grip']) + _v((0, 0, lift))
    _sword(root, grip, rot, M)
    Ra = Euler(rot).to_matrix()
    G = lambda z: grip + Ra @ Vector((0, 0, z))

    def arm(side, hand, pole, claw=False):
        sh = W((side * 1.85, 0.0, 2.6))
        hand = _v(hand)
        el = _ik(sh, hand, 1.55, 1.5, pole)
        tube(AD, [sh, el], [0.52, 0.44], parent=root, res=1, segs=12)
        f = (hand - el).normalized()
        tube(A, [el, hand - f * 0.1], [0.5, 0.42], parent=root, res=1, segs=12)
        ball(gold, 0.36, parent=root, loc=el - f * 0.05)
        torus(gold, 0.47, 0.08, parent=root, loc=hand - f * 0.75, rot=_aim(f))
        ball(AD, 0.44, parent=root, loc=hand)
        if claw:
            up = Vector((0, 0, 1))
            for k in (-1, 0, 1):
                spike(AL, hand, hand + f * 0.45 + up * 0.55 + Vector((k * 0.3, -0.15, 0)), 0.13, parent=root)

    arm(1, G(P['hr']), (1, 0.5, -0.5))
    if P['hl'] is not None:
        arm(-1, G(P['hl']), (-1, 0.3, -0.6))
    else:
        arm(-1, _v(P['lfree']) + _v((0, 0, lift)), (-1, 0.6, -0.2), claw=P.get('lfree')[2] > 4.5)
