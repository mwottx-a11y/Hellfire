"""Executioner (exec), chibi style (see STYLE.md): a stocky little headsman with a huge head in a pointed crimson hood.
Big red-irised eyes glare out of two eye holes and a grin is stitched onto the hood; a noose is knotted round his neck
for a collar. Bare lilac arms, big dark gloves and boots, a ragged little cloak, and a great crescent axe with a
red-hot edge. He blinks to a flank, hoists the axe, then dash-chops along a line; after his combo he is spent.

Frames
  idle          hunched and ready, axe held across the body with the blade up by his shoulder.
  walk0..walk3  loping run, leaning in, cloak streaming. Suggested speed: about 10 frames per second.
  windup        (0.5 s, during the line telegraph) rears up with the axe hoisted high over his head in both hands.
  attack        the dash-chop: deep lunge, axe driven down and forwards in front of him, cloak thrown up behind.
  recover       tired (1.5 s): slumped over the axe, its head grounded, one arm hanging, panting.
  hit           (new) wince: >_< eyes, squashed, knocked back with the axe flung up.

Anchors
  axe     centre of the axe blade (for a swing trail or a glint).
  eyes    between the two eye holes.

Keep drawing live on top: the red line telegraph, the thrust streak of the dash (fx.thrust), blink rings and smoke.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='exec', span=100, density=2.0, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pose='windup')), ('attack', dict(pose='attack')), ('recover', dict(pose='recover')), ('hit', dict(pose='hit'))]
STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

HOOD = '#d02a44'; HOOD_D = '#8a1a36'; SKIN = '#b49cd8'; KILT = '#4a3870'; CLOAK = '#3c2c5c'; BOOT = '#352640'
GOLD = '#ffd060'; STEEL = '#cfc8e4'; WOOD = '#7a5040'; ROPE = '#e0c088'; RED = '#ff3a5a'; HOLE = '#1a0814'
S = 1.25
HIP = 0.9
HEAD_C, HEAD_R = (0, -0.05, 2.35), (1.12, 1.0, 1.02)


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


def _axe(parent, loc, rot):
    """Great axe: shaft along local Z (grip at the origin), crescent blade towards local +X."""
    steel = mat(STEEL, 0.3, metal=0.5, tex=0, ground=0); wood = mat(WOOD, 0.6, tex=0.2, ground=0)
    gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0)
    n = node('axe', parent, loc, rot)
    limb(wood, (0, 0, -1.2), (0, 0, 2.3), 0.09, 0.08, parent=n)
    ball(gold, 0.14, parent=n, loc=(0, 0, -1.25))
    for z in (-0.7, 1.15):
        torus(gold, 0.1, 0.045, parent=n, loc=(0, 0, z))
    blade = [(0.0, 1.72), (0.42, 1.65), (0.9, 1.15), (1.22, 1.48), (1.36, 2.05), (1.22, 2.62), (0.9, 2.95), (0.42, 2.4), (0.0, 2.32)]
    plate(steel, blade, 0.17, parent=n, bevel=0.05)
    plate(mat('#a49cc0', 0.4, metal=0.5, tex=0, ground=0), [(0.08, 1.86), (0.45, 1.86), (0.75, 1.58), (0.94, 2.05), (0.75, 2.52), (0.45, 2.24), (0.08, 2.24)], 0.22, parent=n, bevel=0.03)
    tube(glow(RED, 2.6, base='#ff8090'), [(0.9, 0, 1.15), (1.22, 0, 1.48), (1.36, 0, 2.05), (1.22, 0, 2.62), (0.9, 0, 2.95)], [0.025, 0.065, 0.075, 0.065, 0.025], parent=n, res=5, segs=8)
    ball(steel, (0.22, 0.17, 0.42), parent=n, loc=(0, 0, 2.05))
    spike(steel, (-0.1, 0, 2.05), (-0.65, 0, 2.15), 0.15, parent=n)
    anchor('axe', n, (0.85, 0, 2.05))


def _pose(p):
    walk = p.get('walk'); name = p.get('pose', 'idle')
    ph = (walk or 0) * math.tau
    P = dict(lean=0.1, twist=0.0, by=0.0, bz=0.0, head=0.05, flare=0.0, sway=0.0, hit=0.0,
             grip=(0.3, -0.8, 1.5), d=(0.72, -0.12, 1.0), b=(0.9, -0.45, -0.6), hr=0.5, hl=-0.42, lfree=None,
             feet=[(-0.45, -0.05, 0.0), (0.45, -0.05, 0.0)], ph=ph, mood='idle')
    if walk is not None:
        s = math.sin(ph)
        feet = [(side * 0.42, -math.sin(ph + (0 if side < 0 else math.pi)) * 0.7 + 0.1, max(0.0, math.cos(ph + (0 if side < 0 else math.pi))) * 0.4) for side in (-1, 1)]
        P.update(lean=0.3, by=-0.1, bz=abs(s) * 0.15 - 0.05, twist=s * 0.12, head=-0.05, flare=0.7, sway=s, feet=feet,
                 grip=(0.3 + s * 0.06, -0.85, 1.45 + abs(s) * 0.12), d=(0.72, -0.2 + s * 0.1, 1.0))
    elif name == 'windup':
        P.update(lean=-0.22, by=0.12, bz=-0.1, head=-0.05, flare=0.25, mood='windup',
                 grip=(0.75, 0.3, 3.05), d=(0.3, 0.8, 0.42), b=(0.7, -0.45, 0.5), hr=0.42, hl=-0.32,
                 feet=[(-0.6, -0.4, 0.0), (0.55, 0.42, 0.0)])
    elif name == 'attack':
        P.update(lean=0.5, by=-0.25, bz=-0.3, twist=-0.2, head=-0.15, flare=1.1, mood='attack',
                 grip=(0.25, -0.6, 1.45), d=(-0.55, -0.8, 0.08), b=(-0.85, -0.2, -0.3), hr=0.15, hl=-0.62,
                 feet=[(-0.5, -0.8, 0.0), (0.5, 0.8, 0.1)])
    elif name == 'recover':
        P.update(lean=0.42, by=0.05, bz=-0.22, head=0.25, flare=-0.1, mood='recover',
                 grip=(0.5, -0.55, 2.3), d=(0.25, -0.3, -0.92), b=(0.75, -0.2, 0.6), hr=-0.25, hl=None, lfree=(-1.0, -0.55, 0.75),
                 feet=[(-0.5, 0.15, 0.0), (0.45, -0.3, 0.0)])
    elif name == 'hit':
        P.update(lean=-0.25, by=0.2, bz=0.08, head=-0.15, flare=0.4, hit=1.0, mood='hit',
                 grip=(0.75, -0.25, 2.0), d=(0.55, 0.3, 1.0), b=(1.0, -0.3, 0), hr=0.3, hl=None, lfree=(-1.2, 0.05, 2.1),
                 feet=[(-0.45, 0.1, 0.08), (0.45, 0.2, 0.0)])
    return P


def build(root, p):
    P = _pose(p); hit = P['hit']; mood = P['mood']
    hood = mat(HOOD, 0.6, sheen=0.4, tex=0.15, ground=0.1); hood_d = mat(HOOD_D, 0.65, sheen=0.3, tex=0.15, ground=0.1)
    skin = mat(SKIN, 0.5, tex=0.1, ground=0.1); kilt = mat(KILT, 0.65, sheen=0.2, tex=0.15, ground=0.2)
    cloak = mat(CLOAK, 0.65, sheen=0.3, tex=0.15, ground=0.1); boot = mat(BOOT, 0.5, tex=0.1, ground=0.2)
    gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0); rope = mat(ROPE, 0.75, tex=0.2, ground=0)

    g = node('g', root, (0, 0, 0), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    hip = _v((0, P['by'], HIP + P['bz']))
    Rb = Euler((P['lean'], 0, P['twist'])).to_matrix()
    W = lambda v: hip + Rb @ _v(v)
    body = node('body', g, hip, (P['lean'], 0, P['twist']))

    for i, side in enumerate((-1, 1)):                                 # stubby legs and big boots
        fx, fy, fz = P['feet'][i]
        ankle = (fx, fy + 0.08, fz + 0.32)
        h = W((side * 0.38, 0.05, 0.05))
        knee = _ik(h, ankle, 0.42, 0.42, (0, -1, 0.15))
        tube(kilt, [h, knee, ankle], [0.3, 0.26, 0.24], parent=g, segs=12)
        ball(boot, (0.32, 0.46, 0.27), parent=g, loc=(fx, fy - 0.08, fz + 0.24), rot=(-0.4 if fz > 0.2 else 0, 0, 0))
        torus(gold, 0.25, 0.05, parent=g, loc=(fx, fy + 0.08, fz + 0.42))

    # chunky torso, leather kilt, gold belt with a red gem and a baldric
    lathe(skin, [(0.5, -0.15), (0.78, -0.05), (0.84, 0.35), (0.95, 0.85), (1.0, 1.2), (0.78, 1.5), (0.4, 1.68)], parent=body, squash=(1, 0.8), subsurf=1)
    lathe(kilt, [(0.9, -0.5), (0.96, -0.4), (0.84, 0.25), (0.8, 0.4)], parent=body, squash=(1, 0.82), subsurf=1)
    for k in range(9):
        a = k / 9 * math.tau + 0.35
        box(kilt, (0.38, 0.1, 0.45), parent=body, loc=(math.cos(a) * 0.92, math.sin(a) * 0.76, -0.48), rot=(0, 0, a + math.pi / 2), bevel=0.04)
    torus(gold, 0.84, 0.09, parent=body, loc=(0, 0, 0.32), scale=(1, 0.8, 1))
    box(gold, (0.36, 0.12, 0.32), parent=body, loc=(0, -0.68, 0.32), bevel=0.05)
    ball(glow(RED, 3), (0.08, 0.05, 0.08), parent=body, loc=(0, -0.75, 0.32))
    tube(mat('#5a3a30', 0.6, tex=0.1, ground=0), [(-0.62, -0.62, 0.45), (-0.2, -0.85, 0.85), (0.4, -0.82, 1.25), (0.78, -0.45, 1.5)], 0.07, parent=body, flat=0.5, segs=8)

    # ragged little cloak
    fl = P['flare']; sw = P['sway']

    def cloak_fn(u, v):
        x = (u - 0.5) * (1.6 + 0.7 * v)
        wrap = (abs(u - 0.5) * 2) ** 2
        y = 0.68 - wrap * 0.4 * (1 - v * 0.5) + v * (0.25 + fl * 1.1) + math.sin(u * 9 + P['ph']) * 0.08 * v
        z = 1.5 - v * (2.0 - max(0.0, fl) * 1.0) + math.sin(u * 7 + P['ph'] * 2) * 0.06 * v
        if v > 0.99: z += 0.35 * (round(u * 10) % 2)
        return (x + sw * 0.2 * v, y, z)
    surface(cloak, cloak_fn, 11, 8, thickness=0.06, parent=body, subsurf=1)

    # the big hooded head
    head = node('head', body, HEAD_C, (P['head'] - P['lean'] * 0.4 + hit * 0.1, 0, -P['twist'] * 0.5 + hit * 0.12))
    ball(hood, HEAD_R, parent=head, segs=36)

    def flop(x, y, z, a, i):
        k = max(0.0, (z - 0.5) / 1.0)
        return (x, y + k * k * 0.5, z - k * k * 0.1)
    lathe(hood, [(0.9, 0.0), (0.82, 0.45), (0.62, 0.85), (0.38, 1.2), (0.15, 1.5), (0.03, 1.62)], parent=head, loc=(0, 0.05, 0.45), squash=(1, 0.92), deform=flop, subsurf=1, segs=24)
    for k in range(12):                                                 # ragged points round the hem
        a = k / 12 * math.tau + 0.26
        spike(hood_d, (math.cos(a) * 1.0, math.sin(a) * 0.9, -0.62), (math.cos(a) * 1.12, math.sin(a) * 1.0, -1.0 - 0.12 * (k % 2)), 0.24, parent=head, flat=0.4)
    f = Face(head, (0, 0, 0), HEAD_R)
    for side in (-1, 1):                                                # eye holes with big glaring eyes in them
        x = side * 0.4
        f.shape(ellipse(x, 0.05, 0.38, 0.37, rot=side * 0.25), flat(HOLE, 0.8, spec=0.0), 'hole')
        if mood == 'hit':
            f.ink = flat('#ffd8e0', 0.5, emit=0.3)
            f.closed(x, 0.05, 0.2, 0.2, '>' if side < 0 else '<', width=0.09)
            f.ink = flat('#2a1430', 0.7, spec=0.05)
            continue
        lid, tilt, look = dict(idle=(0.22, 0.6, (0, 0)), windup=(0.05, 0.45, (0, 0.3)), attack=(0.3, 0.75, (0, -0.3)), recover=(0.45, -0.3, (0, -0.5)))[mood]
        f.eye(x, 0.05, 0.3, 0.31, iris=RED, iris2='#ffb0a0', glowing=0.35, pupil='#200610', lid=lid, tilt=tilt, look=look, iris_size=0.78, pupil_size=0.45, lash=0.0)
    for side in (-1, 1):                                                # stitched seam round the eye holes
        f.stroke([(side * 0.12, 0.46), (side * 0.4, 0.52), (side * 0.7, 0.4)], 0.05, flat(HOOD_D, 0.6), 'seam')
    if mood == 'idle':
        f.mouth(0, -0.48, 0.36, 0.14, 'smile', width=0.07)
        for k in range(-2, 3):
            f.stroke([(k * 0.14, -0.43 - abs(k) * 0.02), (k * 0.14, -0.6 + abs(k) * 0.04)], 0.04, res=1)
    elif mood == 'windup':
        f.mouth(0, -0.42, 0.32, 0.24, 'open', fangs=2, curve=0.4, inside=HOLE)
    elif mood == 'attack':
        f.mouth(0, -0.42, 0.38, 0.22, 'open', teeth=True, tongue=False, curve=-0.1, inside=HOLE)
    elif mood == 'recover':
        f.mouth(0, -0.48, 0.15, 0.17, 'o', inside=HOLE)
    else:
        f.mouth(0, -0.5, 0.26, 0.12, 'wavy', width=0.06)
    anchor('eyes', head, tuple(f.at(0, 0.05, 0.05)))
    # the noose, worn as a collar
    torus(rope, 0.82, 0.1, parent=head, loc=(0, 0.0, -0.95), rot=(0.12, 0, 0), scale=(1, 0.9, 1))
    ball(rope, (0.22, 0.2, 0.32), parent=head, loc=(0.36, -0.75, -1.02), rot=(0, 0.2, 0.3))
    tube(rope, [(0.36, -0.8, -1.15), (0.44, -0.95, -1.5), (0.36 - sw * 0.12, -0.95, -1.85)], 0.075, parent=head, segs=8)

    # the axe and the arms holding it
    rot = _orient(P['d'], P['b'])
    _axe(g, P['grip'], rot)
    Ra = Euler(rot).to_matrix()
    G = lambda z: _v(P['grip']) + Ra @ Vector((0, 0, z))

    def arm(side, hand, pole):
        sh = W((side * 0.98, 0.0, 1.22))
        ball(skin, 0.36, parent=g, loc=sh)
        el = _ik(sh, hand, 0.7, 0.66, pole)
        hand = _v(hand)
        tube(skin, [sh, el, hand], [0.3, 0.26, 0.24], parent=g, segs=12)
        fdir = (hand - el).normalized()
        limb(boot, hand - fdir * 0.4, hand - fdir * 0.04, 0.27, 0.25, parent=g)
        torus(gold, 0.27, 0.05, parent=g, loc=hand - fdir * 0.4, rot=tuple(fdir.to_track_quat('Z', 'Y').to_euler()))
        ball(boot, 0.27, parent=g, loc=hand)

    arm(1, G(P['hr']), (1, 0.4, -0.6))
    if P['hl'] is not None:
        arm(-1, G(P['hl']), (-1, 0.4, -0.6))
    else:
        arm(-1, P['lfree'], (-1, 0.5, 0.2))
