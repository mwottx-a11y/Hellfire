"""Executioner (exec): a fast, broad-shouldered headsman in a peaked hood with a great axe and a noose for a collar.
He blinks to a flank, hoists the axe, then dash-chops along a line; after his combo he is spent.

Frames
  idle          hunched and ready, axe held across the body with the blade up by his shoulder.
  walk0..walk3  loping run, leaning in, cloak streaming, axe carried across the body.
                Suggested speed: about 10 frames per second (a full cycle every 0.4 s); he is quick.
  windup        (0.5 s, during the line telegraph) rears up with the axe hoisted high over his head in both hands.
  attack        the dash-chop: deep lunge, axe driven down and forwards in front of him, cloak thrown up behind.
  recover       tired (1.5 s): slumped over the axe, its head grounded, one arm hanging, hood bowed.

STATES maps e.state to a frame; WALK lists the cycle.

Anchors
  axe     centre of the axe blade (for a swing trail or a glint).
  eyes    between the two eye slits.

Keep drawing live on top: the red line telegraph, the thrust streak of the dash (fx.thrust), blink rings and smoke.
The red-hot axe edge and the eyes are baked in.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='exec', span=100, density=2.0)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pose='windup')), ('attack', dict(pose='attack')), ('recover', dict(pose='recover'))]
STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

TUNIC = '#5a4288'; KILT = '#3e2c50'; HOOD = '#8c4468'; HOOD_D = '#6a3050'; CLOAK = '#4c3668'; SKIN = '#9686ac'
BOOT = '#33263c'; GOLD = '#f0c860'; STEEL = '#9c94b0'; WOOD = '#6a5248'; ROPE = '#b89e72'; RED = '#ff3a5a'

HIP = 1.5


def _v(x):
    return Vector(x)


def _ik(a, c, l1, l2, pole):
    """Elbow / knee position for a two-bone limb from a to c, bending towards `pole`."""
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


def _axe(parent, loc, rot, steel, wood, gold, edge):
    """Great axe: shaft along local Z (grip at the origin), crescent blade towards local +X."""
    n = node('axe', parent, loc, rot)
    limb(wood, (0, 0, -1.7), (0, 0, 3.05), 0.11, 0.1, parent=n)
    ball(gold, 0.17, parent=n, loc=(0, 0, -1.75))
    for z in (-0.95, 1.55):
        torus(gold, 0.12, 0.05, parent=n, loc=(0, 0, z))
    blade = [(0.0, 2.35), (0.55, 2.25), (1.2, 1.55), (1.62, 2.0), (1.8, 2.75), (1.62, 3.5), (1.2, 3.95), (0.55, 3.2), (0.0, 3.1)]
    plate(steel, blade, 0.2, parent=n, bevel=0.06)
    plate(mat('#8e86a0', 0.4, metal=0.6), [(0.1, 2.5), (0.6, 2.5), (1.0, 2.1), (1.25, 2.75), (1.0, 3.4), (0.6, 3.0), (0.1, 3.0)], 0.26, parent=n, bevel=0.04)
    tube(edge, [(1.2, 0, 1.55), (1.62, 0, 2.0), (1.8, 0, 2.75), (1.62, 0, 3.5), (1.2, 0, 3.95)], [0.03, 0.075, 0.085, 0.075, 0.03], parent=n, res=5, segs=8)
    box(steel, (0.42, 0.3, 0.9), parent=n, loc=(0, 0, 2.72), bevel=0.06)
    spike(steel, (-0.15, 0, 2.72), (-0.95, 0, 2.85), 0.2, parent=n)
    spike(steel, (0, 0, 3.05), (0, 0, 3.4), 0.14, parent=n)
    anchor('axe', n, (1.1, 0, 2.75))
    return n


def _pose(p):
    walk = p.get('walk'); name = p.get('pose', 'idle')
    ph = (walk or 0) * math.tau
    P = dict(lean=0.12, twist=0.0, by=0.0, bz=0.0, head=0.0, flare=0.0, sway=0.0,
             grip=(0.25, -1.05, 2.75), d=(0.72, -0.12, 1.0), b=(0.9, -0.45, -0.6), hr=0.85, hl=-0.55, lfree=None,
             feet=[(-0.55, -0.05, 0.0), (0.55, -0.05, 0.0)], ph=ph, amp=0.0)
    if walk is not None:
        s = math.sin(ph)
        feet = []
        for side in (-1, 1):
            o = ph + (0 if side < 0 else math.pi)
            feet.append((side * 0.5, -math.sin(o) * 0.95 + 0.15, max(0.0, math.cos(o)) * 0.55))
        P.update(lean=0.34, by=-0.15, bz=abs(s) * 0.2 - 0.08, twist=s * 0.14, head=-0.12, flare=0.75, sway=s, feet=feet, amp=1.0,
                 grip=(0.25 + s * 0.08, -1.2, 2.65 + abs(s) * 0.2), d=(0.72, -0.2 + s * 0.1, 1.0))
    elif name == 'windup':
        P.update(lean=-0.26, by=0.15, bz=-0.15, head=0.12, flare=0.25,
                 grip=(1.15, 0.3, 4.1), d=(0.3, 0.8, 0.42), b=(0.7, -0.45, 0.5), hr=0.6, hl=-0.5,
                 feet=[(-0.7, -0.45, 0.0), (0.65, 0.5, 0.0)])
    elif name == 'attack':
        P.update(lean=0.6, by=-0.3, bz=-0.4, twist=-0.2, head=-0.42, flare=1.15,
                 grip=(0.35, -0.75, 2.75), d=(-0.25, -0.9, -0.1), b=(-0.85, -0.2, -0.3), hr=0.2, hl=-0.9,
                 feet=[(-0.6, -1.1, 0.0), (0.6, 1.15, 0.12)])
    elif name == 'recover':
        P.update(lean=0.5, by=0.05, bz=-0.3, head=0.25, flare=-0.1,
                 grip=(0.65, -0.75, 2.95), d=(0.38, -0.2, -0.82), b=(0.75, -0.2, 0.6), hr=-0.5, hl=None, lfree=(-1.35, -0.75, 1.15),
                 feet=[(-0.6, 0.2, 0.0), (0.55, -0.35, 0.0)])
    return P


def build(root, p):
    P = _pose(p)
    tunic = mat(TUNIC, 0.7, sheen=0.2); kilt = mat(KILT, 0.7); hood = mat(HOOD, 0.75, sheen=0.4); hood_d = mat(HOOD_D, 0.8)
    cloak = mat(CLOAK, 0.8, sheen=0.3); skin = mat(SKIN, 0.55); boot = mat(BOOT, 0.55)
    gold = mat(GOLD, 0.3, metal=0.85, tex=0.2, ground=0); steel = mat(STEEL, 0.6, metal=0.3, tex=0.5, ground=0.1)
    wood = mat(WOOD, 0.7, ground=0.1); rope = mat(ROPE, 0.85); void = mat('#160a18', 0.9, spec=0, tex=0, ground=0)
    eye = glow(RED, 5); edge = glow(RED, 2.4, base='#ff8090')

    hip = _v((0, P['by'], HIP + P['bz']))
    Rb = Euler((P['lean'], 0, P['twist'])).to_matrix()
    W = lambda v: hip + Rb @ _v(v)                       # body space (origin at the hips) -> root space
    body = node('body', root, hip, (P['lean'], 0, P['twist']))

    # legs: thick thighs, heavy boots
    for i, side in enumerate((-1, 1)):
        fx, fy, fz = P['feet'][i]
        ankle = (fx, fy + 0.12, fz + 0.42)
        h = W((side * 0.48, 0.05, 0.05))
        knee = _ik(h, ankle, 0.72, 0.72, (0, -1, 0.15))
        tube(kilt, [h, knee, ankle], [0.4, 0.34, 0.3], parent=root, segs=12)
        ball(boot, (0.38, 0.56, 0.3), parent=root, loc=(fx, fy - 0.1, fz + 0.27), rot=(-0.5 if fz > 0.3 else 0, 0, 0))
        torus(gold, 0.31, 0.06, parent=root, loc=(fx, fy + 0.1, fz + 0.52))

    # torso: wedge-shaped, belt and baldric in gold, leather kilt
    lathe(tunic, [(0.6, -0.25), (0.92, -0.1), (0.98, 0.45), (1.2, 1.5), (1.32, 2.15), (1.0, 2.55), (0.5, 2.8)], parent=body, squash=(1, 0.78), subsurf=1)
    lathe(kilt, [(1.12, -0.62), (1.2, -0.5), (1.04, 0.3), (0.96, 0.5)], parent=body, squash=(1, 0.8), subsurf=1)
    for k in range(10):
        a = k / 10 * math.tau + 0.31
        box(kilt, (0.5, 0.12, 0.62), parent=body, loc=(math.cos(a) * 1.14, math.sin(a) * 0.92, -0.62), rot=(0, 0, a + math.pi / 2), bevel=0.04)
    torus(gold, 1.03, 0.12, parent=body, loc=(0, 0, 0.42), scale=(1, 0.8, 1))
    box(gold, (0.46, 0.14, 0.42), parent=body, loc=(0, -0.84, 0.42), bevel=0.05)
    ball(glow(RED, 3), (0.1, 0.06, 0.1), parent=body, loc=(0, -0.93, 0.42))
    tube(gold, [(0, -0.84, 0.6), (0, -0.98, 1.4), (0, -1.02, 2.0), (0, -0.82, 2.5)], 0.085, parent=body, segs=8, flat=0.6)

    # tattered cloak
    fl = P['flare']; sw = P['sway']

    def cloak_fn(u, v):
        x = (u - 0.5) * (2.0 + 1.0 * v)
        wrap = (abs(u - 0.5) * 2) ** 2
        y = 0.82 - wrap * 0.5 * (1 - v * 0.5) + v * (0.35 + fl * 1.5) + math.sin(u * 9 + P['ph']) * 0.1 * v
        z = 2.5 - v * (3.3 - max(0.0, fl) * 1.5) + math.sin(u * 7 + P['ph'] * 2) * 0.08 * v
        if v > 0.99: z += 0.55 * (round(u * 12) % 2) + 0.2 * math.sin(u * 23)
        return (x + sw * 0.3 * v, y, z)
    surface(cloak, cloak_fn, 13, 9, thickness=0.07, parent=body, subsurf=1)

    # hood: a peaked sack over head and shoulders, the tip flopping back
    head = node('head', body, (0, -0.08, 2.35), (P['head'], 0, -P['twist'] * 0.6))

    def flop(x, y, z, a, i):
        k = max(0.0, (z - 1.2) / 1.5)
        return (x * (1 - 0.15 * k), y + k * k * 0.55, z - k * k * 0.12)
    lathe(hood, [(1.2, -0.02), (1.3, 0.14), (1.12, 0.5), (0.92, 0.95), (0.9, 1.5), (0.8, 2.0), (0.52, 2.4), (0.2, 2.72), (0.03, 2.9)],
          parent=head, squash=(1, 0.86), deform=flop, subsurf=1, segs=24)
    # ragged points along the hood's hem
    for k in range(12):
        a = k / 12 * math.tau + 0.26
        spike(hood_d, (math.cos(a) * 1.2, math.sin(a) * 1.03, 0.1), (math.cos(a) * 1.3, math.sin(a) * 1.12, -0.4 - 0.15 * (k % 2)), 0.28, parent=head, flat=0.4)
    # eye holes with burning slits, a stitched seam, and the noose he wears as a collar
    for side in (-1, 1):
        ball(void, (0.3, 0.14, 0.2), parent=head, loc=(side * 0.36, -0.7, 1.52), rot=(0, side * 0.35, side * -0.2))
        ball(eye, (0.2, 0.09, 0.09), parent=head, loc=(side * 0.36, -0.78, 1.5), rot=(0, side * 0.42, side * -0.2))
    anchor('eyes', head, (0, -0.82, 1.5))
    for k in range(4):
        z = 0.72 + k * 0.17
        limb(rope, (-0.1, -0.83 - k * 0.0, z), (0.1, -0.83, z + 0.06), 0.03, parent=head)
    torus(rope, 1.02, 0.11, parent=head, loc=(0, 0.0, 0.52), rot=(0.12, 0, 0), scale=(1, 0.88, 1))
    box(rope, (0.3, 0.26, 0.5), parent=head, loc=(0.42, -0.84, 0.36), rot=(0, 0.2, 0.3), bevel=0.08)
    tube(rope, [(0.42, -0.88, 0.2), (0.5, -1.05, -0.3), (0.42 - sw * 0.15, -1.05, -0.9)], 0.09, parent=head, segs=8)

    # axe
    rot = _orient(P['d'], P['b'])
    axe = _axe(root, P['grip'], rot, steel, wood, gold, edge)
    Ra = Euler(rot).to_matrix()
    G = lambda z: _v(P['grip']) + Ra @ Vector((0, 0, z))

    # arms: bare and heavy, with studded bracers and dark gloves
    def arm(side, hand, pole):
        sh = W((side * 1.32, 0.0, 2.15))
        ball(skin, 0.5, parent=root, loc=sh)
        el = _ik(sh, hand, 1.2, 1.15, pole)
        hand = _v(hand)
        tube(skin, [sh, el, hand], [0.44, 0.36, 0.32], parent=root, segs=12)
        f = (hand - el).normalized()
        limb(boot, hand - f * 0.62, hand - f * 0.05, 0.36, 0.33, parent=root)
        torus(gold, 0.36, 0.06, parent=root, loc=hand - f * 0.62, rot=tuple(f.to_track_quat('Z', 'Y').to_euler()))
        ball(boot, 0.33, parent=root, loc=hand)

    arm(1, G(P['hr']), (1, 0.4, -0.6))
    if P['hl'] is not None:
        arm(-1, G(P['hl']), (-1, 0.4, -0.6))
    else:
        arm(-1, P['lfree'], (-1, 0.5, 0.2))
