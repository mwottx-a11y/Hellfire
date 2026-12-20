"""Vigil, the Frozen Hour (Circle II finale, the Rime Clockworks), chibi style (see STYLE.md): a clockwork
knight-clockmaker frozen at the last minute before midnight. His head is a big brass pocket watch: a white enamel dial
under frosted glass with twelve gold hour dots, whose two blued clock hands make his angry slanted brows (the short hour
hand over his right eye, the long minute hand over his left), two small glowing ice-blue dial eyes under them and a
barred grille mouth with two icicle fangs; the watch's crown and bow ring stand on top of his head. Body: brass and
frosted-blue plate over deep navy, a spinning-top skirt that tapers to a pendulum tip floating above the floor,
icicles hanging from the pauldrons and the skirt, a round glass window in his chest with a golden pendulum swinging
inside, and long arms that end in two great clock-hand blades (left: the long minute hand; right: the short hour hand).

From behind (the camera sees his back whenever the player is north of him): a big brass wind-up key in his back, the
brass case back of the watch engraved with rings and a frosted snowflake, and a frosted cape of gears: three brass
gears meshing on pale ice-blue cloth, with a gear-tooth hem.

Frames
  idle      floating, blades lowered and angled out, pendulum at rest; scowling under hand-brows, grille clenched.
  walk0-3   a stiff glide: leaning in, arms swinging like pendulums, the chest pendulum swinging.
  windup    arms raised in a 10-past-10 V, blades high, chest drawn back: every attack starts here.
  sweep     the cut: twisted hard, both blades swung wide across his front.
  toll      striking the hour: chest thrust out, arms flung back, head back, grille open, the pendulum at full swing.
  rewind    twisted mid-spin, arms wrapped round himself, blades trailing round his sides, the key turned.
  recover   run down: slumped, head drooping, blades hanging to the floor, eyes dim, hands drooping.
  roar      the enrage: arms flung up and wide, head back, grille wide open and glowing, eyes blazing.
  hit       wince: >_< eyes on the dial, squashed, a small hop backwards.

Anchors
  face      the centre of the clock face (the hands' pivot).
  handL     the tip of his left blade (+X, the long minute hand).
  handR     the tip of his right blade (-X, the short hour hand).
  pendulum  the golden bob in his chest window.
  key       the bow of the wind-up key in his back.
  crown     the watch crown on top of his head (under the bow ring).
  back      the middle of his back, between the shoulder blades (extra).
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='vigil', span=188, density=1.7, look='toon', samples=40, toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [('idle', dict(pose='idle'))]
FRAMES += [(f'walk{i}', dict(pose='walk', walk=i / 4)) for i in range(4)]
FRAMES += [(n, dict(pose=n)) for n in ('windup', 'sweep', 'toll', 'rewind', 'recover', 'roar', 'hit')]
STATES = {'idle': 'idle', 'windup': 'windup', 'sweep': 'sweep', 'toll': 'toll', 'rewind': 'rewind', 'recover': 'recover', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

BRASS = '#d8a850'; BRASS_L = '#f0c870'; FROST = '#bfe8ff'; FROST_L = '#e4f6ff'; NAVY = '#2a3c6a'; NAVY_D = '#1e2c52'
ENAMEL = '#f6f9ff'; ICE = '#dcf4ff'; EYE = '#6ad4ff'; BLUED = '#24306a'; INSIDE = '#142048'
S = 2.15
V = Vector
SKIRT_P = [(0.05, 0.36), (0.26, 0.5), (0.56, 0.8), (0.86, 1.18), (1.08, 1.52), (1.14, 1.7), (1.02, 1.86), (0.8, 1.96)]
TORSO_Z = 1.75
TR = (1.08, 0.86, 1.0)                     # torso ellipsoid, centred at (0, 0, 0.85) in torso space
HEAD_Z = 4.62
DR = (1.2, 0.3, 1.2)                       # the dial ellipsoid, centred at DC in head space
DC = (0, -0.1, 0)
SHOULDER = (1.2, 0.0, 3.2)


def _ik(a, c, l1, l2, pole):
    a, c = V(a), V(c)
    d = c - a; L = max(1e-4, d.length); u = d / L
    L = min(L, (l1 + l2) * 0.999)
    along = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(0.0, l1 * l1 - along * along))
    pv = V(pole); pv = pv - u * pv.dot(u)
    if pv.length < 1e-4: pv = V((0, 0, -1))
    pv.normalize()
    return a + u * along + pv * h


def _orient(d, b):
    z = V(d).normalized(); x = V(b); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def _pose(p):
    walk = p.get('walk'); name = p.get('pose', 'idle')
    P = dict(lean=0.0, twist=0.0, roll=0.0, lift=0.0, head=(0.0, 0.0, 0.0), hit=0.0, mood='idle', swing=0.22, key=0.6, cape=0.0, brows=0.34,
             # per side (+X = left: minute hand, -X = right: hour hand): wrist position, blade direction, blade flat vector
             wL=(1.6, -0.8, 2.25), dL=(0.4, -0.5, -0.77), bL=(0.9, 0.0, 0.45),
             wR=(-1.6, -0.8, 2.25), dR=(-0.4, -0.5, -0.77), bR=(-0.9, 0.0, 0.45), glow=1.0)
    if walk is not None:
        ph = walk * math.tau; s = math.sin(ph)
        P.update(lean=0.12, lift=abs(math.cos(ph)) * 0.08, roll=s * 0.03, swing=s * 0.45, cape=0.35, key=0.6 + walk * math.tau / 2,
                 wL=(1.6, -0.8 - 0.35 * s, 2.25), dL=(0.4, -0.5 - 0.4 * s, -0.75), wR=(-1.6, -0.8 + 0.35 * s, 2.25), dR=(-0.4, -0.5 + 0.4 * s, -0.75))
    elif name == 'windup':
        P.update(lean=-0.12, head=(-0.12, 0.0, 0.0), mood='windup', swing=-0.4, cape=0.2, brows=0.42,
                 wL=(1.65, -0.25, 3.95), dL=(0.68, 0.1, 0.73), bL=(0.73, 0.0, -0.68),
                 wR=(-1.65, -0.25, 3.95), dR=(-0.68, 0.1, 0.73), bR=(-0.73, 0.0, -0.68), glow=1.3)
    elif name == 'sweep':
        P.update(lean=0.18, twist=-0.55, head=(0.0, 0.0, 0.3), mood='sweep', swing=0.5, cape=0.6, brows=0.4,
                 wL=(1.5, -1.55, 2.45), dL=(-0.65, -0.75, -0.08), bL=(0.0, 0.0, 1.0),
                 wR=(-1.2, -1.1, 2.1), dR=(-0.85, -0.5, -0.1), bR=(0.0, 0.0, 1.0), glow=1.4)
    elif name == 'toll':
        P.update(lean=-0.26, head=(-0.3, 0.0, 0.0), mood='toll', swing=0.55, cape=0.7, brows=0.45,
                 wL=(1.6, 1.35, 2.55), dL=(0.3, 0.75, -0.6), bL=(1.0, 0.0, 0.3),
                 wR=(-1.6, 1.35, 2.55), dR=(-0.3, 0.75, -0.6), bR=(-1.0, 0.0, 0.3), glow=1.6)
    elif name == 'rewind':
        P.update(lean=0.06, twist=0.8, head=(0.0, 0.0, -0.45), mood='rewind', swing=-0.5, key=2.2, cape=0.9, brows=0.4,
                 wL=(-0.75, -1.3, 2.3), dL=(-0.85, 0.5, -0.15), bL=(0.0, 0.0, 1.0),
                 wR=(0.95, -1.05, 1.95), dR=(0.75, 0.65, -0.1), bR=(0.0, 0.0, 1.0), glow=1.3)
    elif name == 'recover':
        P.update(lean=0.22, roll=0.08, head=(0.1, 0.22, 0.0), mood='tired', swing=0.0, key=0.0, cape=0.0, brows=-0.3,
                 wL=(1.45, -0.6, 2.08), dL=(0.62, -0.3, -0.72), bL=(0.72, 0.0, 0.62),
                 wR=(-1.45, -0.6, 2.08), dR=(-0.62, -0.3, -0.72), bR=(-0.72, 0.0, 0.62), glow=0.4)
    elif name == 'roar':
        P.update(lean=-0.2, head=(-0.4, 0.0, 0.0), mood='roar', swing=0.5, cape=0.5, brows=0.5,
                 wL=(2.1, -0.5, 3.85), dL=(0.55, -0.1, 0.83), bL=(0.83, 0.0, -0.55),
                 wR=(-2.1, -0.5, 3.85), dR=(-0.55, -0.1, 0.83), bR=(-0.83, 0.0, -0.55), glow=2.0)
    elif name == 'hit':
        P.update(lean=-0.24, lift=0.2, head=(-0.2, 0.1, 0.12), mood='hit', hit=1.0, swing=-0.45, cape=0.45, brows=-0.25,
                 wL=(2.0, 0.0, 3.3), dL=(0.55, 0.3, 0.78), bL=(0.8, 0.0, -0.55),
                 wR=(-2.0, 0.05, 3.2), dR=(-0.55, 0.3, 0.78), bR=(-0.8, 0.0, -0.55))
    return P


def build(root, p):
    P = _pose(p); hit = P['hit']
    M = dict(brass=mat(BRASS, 0.32, metal=0.6, spec=0.5, tex=0.05, ground=0), brass_l=mat(BRASS_L, 0.3, metal=0.55, spec=0.5, tex=0, ground=0),
             frost=mat(FROST, 0.35, metal=0.15, spec=0.6, sheen=0.3, tex=0.12, ground=0.3), frost_l=mat(FROST_L, 0.3, spec=0.6, tex=0.1, ground=0),
             navy=mat(NAVY, 0.5, metal=0.2, tex=0.15, ground=0.3), navy_d=mat(NAVY_D, 0.5, metal=0.2, tex=0.15, ground=0.3),
             ice=mat(ICE, 0.12, spec=0.9, emit=ICE, estr=0.25), enamel=mat(ENAMEL, 0.3, spec=0.5, emit=ENAMEL, estr=0.18),
             blade=mat(BRASS_L, 0.3, metal=0.45, spec=0.6, tex=0, ground=0), blued=mat(BLUED, 0.3, metal=0.5, spec=0.6, tex=0, ground=0),
             cape=mat('#7ab8e8', 0.55, sheen=0.6, tex=0.1, ground=0.2))
    sq = (1 + 0.07 * hit, 1 + 0.07 * hit, 1 - 0.1 * hit)
    g = node('g', root, (0, hit * 0.2, P['lift'] * S), (0, 0, 0), (S * sq[0], S * sq[1], S * sq[2]))
    body = node('body', g, (0, 0, 0), (P['lean'], P['roll'], P['twist']))
    Rb = Euler((P['lean'], P['roll'], P['twist'])).to_matrix()
    W = lambda v: Rb @ V(v)

    # the spinning-top skirt tapering to a pendulum tip, icicles round its rim
    lathe(M['navy'], SKIRT_P, parent=body, segs=40, subsurf=1)
    lathe(M['frost'], [(1.1, 1.42), (1.17, 1.6), (1.16, 1.72), (1.04, 1.86), (0.8, 1.98)], parent=body, segs=40, subsurf=1)
    for z, r in ((1.42, 1.1), (0.96, 0.74), (0.62, 0.48)):
        torus(M['brass'], r, 0.06, parent=body, loc=(0, 0, z), segs=40)
    ball(M['brass_l'], (0.2, 0.2, 0.26), parent=body, loc=(0, 0, 0.34))
    for i in range(12):
        a = i / 12 * math.tau + 0.13
        L = 0.3 + 0.22 * ((i * 5) % 3) / 2
        c = (math.cos(a) * 1.1, math.sin(a) * 1.1, 1.42)
        spike(M['ice'], c, (c[0] * 1.03, c[1] * 1.03, 1.42 - L), 0.09, parent=body, segs=8)

    # torso: frosted breastplate over navy, brass belt and collar, the chest window with the pendulum
    torso = node('torso', body, (0, 0, TORSO_Z), (0, 0, 0))
    ball(M['navy'], (0.95, 0.8, 0.5), parent=torso, loc=(0, 0, 0.12))
    ball(M['frost'], TR, parent=torso, loc=(0, 0, 0.85), segs=36)
    torus(M['brass'], 0.98, 0.09, parent=torso, loc=(0, 0, 0.2), scale=(1, 0.82, 1), segs=40)
    torus(M['brass'], 0.62, 0.11, parent=torso, loc=(0, 0, 1.68), scale=(1, 0.86, 1), segs=32)
    _window(torso, P, M)
    anchor('back', torso, (0, 0.85, 1.0))
    _key(torso, P, M)
    _cape(torso, P, M)

    # pauldrons with icicles, long arms, blades
    for side in (-1, 1):
        c = V((side * SHOULDER[0], 0.0, SHOULDER[2] - TORSO_Z))
        pn = node('pauldron', torso, tuple(c), (0, side * 0.3, 0))
        ball(M['frost'], (0.6, 0.56, 0.44), parent=pn)
        torus(M['brass'], 0.56, 0.06, parent=pn, loc=(0, 0, -0.12), scale=(1, 0.95, 1), segs=28)
        _gear_disc(pn, (side * 0.42, 0.0, 0.12), (0, side * math.pi / 2, 0), 0.22, M['brass_l'], 10)
        for k, a in enumerate((-1.1, -0.45, 0.3, 0.95)):
            q = (math.sin(a) * 0.5 * side + side * 0.08, -math.cos(a) * 0.5, -0.16)
            spike(M['ice'], q, (q[0], q[1], -0.16 - (0.32 + 0.12 * (k % 2))), 0.075, parent=pn, segs=8)
    for side in (-1, 1):
        key = 'L' if side > 0 else 'R'
        _arm(g, W, side, V(P['w' + key]), V(P['d' + key]).normalized(), V(P['b' + key]), M, P)

    head = node('head', torso, (0, -0.05, HEAD_Z - TORSO_Z), (P['head'][0] - P['lean'] * 0.4 + hit * 0.12, P['head'][1], P['head'][2] - P['twist'] * 0.35 + hit * 0.08))
    limb(M['navy_d'], (0, 0, -1.2), (0, 0, -0.7), 0.36, parent=head)
    _clock(head, P, M)


# ---- arms and clock-hand blades --------------------------------------------------------------------------------------
def _arm(g, W, side, wrist, d, b, M, P):
    sh = W((side * SHOULDER[0], 0.0, SHOULDER[2]))
    el = _ik(sh, wrist, 1.0, 1.0, (side * 0.8, 0.7, -0.5))
    tube(M['navy'], [tuple(sh), tuple(el)], [0.24, 0.22], parent=g, segs=12, res=1)
    ball(M['brass'], 0.27, parent=g, loc=tuple(el))
    fd = (wrist - el).normalized()
    tube(M['frost'], [tuple(el + fd * 0.12), tuple(wrist - fd * 0.1)], [0.28, 0.35], parent=g, segs=14, res=1)
    torus(M['brass'], 0.34, 0.07, parent=g, loc=tuple(wrist - fd * 0.12), rot=tuple(fd.to_track_quat('Z', 'Y').to_euler()), segs=20)
    _blade(g, wrist, d, b, side, M, P)


def _blade(g, wrist, d, b, side, M, P):
    """A great clock hand: hub at the wrist, a counterweight tail, a long shaft, a hollow moon ring and a spear tip.
    Left (+X) is the long minute hand, right (-X) the short, broad hour hand."""
    n = node('blade', g, tuple(wrist), _orient(d, b))
    hub = node('hub', n, (0, 0, 0), (math.pi / 2, 0, 0))
    lathe(M['brass'], [(0.3, -0.12), (0.33, -0.06), (0.33, 0.06), (0.3, 0.12), (0.1, 0.15), (0.02, 0.16)], parent=hub, segs=20)
    ball(glow(EYE, 1.6 * P['glow'] + 0.3), 0.1, parent=n, loc=(0, -0.16, 0))
    ball(glow(EYE, 1.6 * P['glow'] + 0.3), 0.1, parent=n, loc=(0, 0.16, 0))
    if side > 0:          # minute hand
        L = 2.75
        plate(M['blade'], [(0.15, 0.1), (0.19, 0.45), (0.11, 1.45), (-0.11, 1.45), (-0.19, 0.45), (-0.15, 0.1)], 0.12, parent=n, bevel=0.035)
        torus(M['blade'], 0.3, 0.085, parent=n, loc=(0, 0, 1.72), rot=(math.pi / 2, 0, 0), segs=28)
        plate(M['blade'], [(0.11, 1.98), (0.42, 2.22), (0.0, L), (-0.42, 2.22), (-0.11, 1.98)], 0.12, parent=n, bevel=0.035)
        plate(M['blade'], [(0.14, -0.1), (0.12, -0.5), (-0.12, -0.5), (-0.14, -0.1)], 0.1, parent=n, bevel=0.02)
        ball(M['blade'], (0.22, 0.07, 0.22), parent=n, loc=(0, 0, -0.62))
    else:                 # hour hand
        L = 2.05
        plate(M['blade'], [(0.2, 0.1), (0.22, 0.55), (0.14, 0.86), (-0.14, 0.86), (-0.22, 0.55), (-0.2, 0.1)], 0.12, parent=n, bevel=0.035)
        torus(M['blade'], 0.36, 0.1, parent=n, loc=(0, 0, 1.15), rot=(math.pi / 2, 0, 0), segs=28)
        plate(M['blade'], [(0.14, 1.42), (0.58, 1.7), (0.0, L), (-0.58, 1.7), (-0.14, 1.42)], 0.12, parent=n, bevel=0.035)
        plate(M['blade'], [(0.16, -0.1), (0.14, -0.36), (-0.14, -0.36), (-0.16, -0.1)], 0.1, parent=n, bevel=0.02)
        ball(M['blade'], (0.25, 0.07, 0.25), parent=n, loc=(0, 0, -0.46))
    # a glowing frost groove down the blade
    for y in (-0.065, 0.065):
        tube(glow(EYE, 1.2 + 0.6 * P['glow'], base='#9ae4ff'), [(0, y, 0.25), (0, y, (1.42 if side > 0 else 0.82))], 0.04, parent=n, segs=6, res=1)
    anchor('handL' if side > 0 else 'handR', n, (0, 0, L))


def _gear_disc(parent, loc, rot, r, material, teeth):
    n = node('gear', parent, loc, rot)
    pts = []
    for i in range(teeth * 4):
        a = i / (teeth * 4) * math.tau
        rr = r if (i % 4) in (1, 2) else r * 0.8
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    plate(material, pts, 0.06, parent=n, bevel=0.01)
    ball(material, (r * 0.35, 0.06, r * 0.35), parent=n)


# ---- the chest window and its pendulum ------------------------------------------------------------------------------
def _window(torso, P, M):
    f = Face(torso, (0, 0, 0.85), TR)
    cx, cz, r = 0.0, 0.1, 0.5
    f.shape(ellipse(cx, cz, r, r, n=40), flat(INSIDE, 0.6), 'glass')
    f.shape(ellipse(cx, cz, r * 0.82, r * 0.82, n=40), flat('#1e3060', 0.6, emit=0.1), 'glass2')
    for i in range(12):                                                 # tick marks round the window
        a = i / 12 * math.tau
        f.stroke([(cx + math.sin(a) * r * 0.78, cz + math.cos(a) * r * 0.78), (cx + math.sin(a) * r * 0.9, cz + math.cos(a) * r * 0.9)], 0.035, flat(FROST_L, 0.5, emit=0.3), 'tick', taper=(1, 1), res=1)
    # the pendulum: a rod from the top of the window to a golden bob
    a = P['swing']
    top = (cx, cz + r * 0.7)
    bob = (cx + math.sin(a) * r * 0.95, cz + r * 0.7 - math.cos(a) * r * 0.95)
    rod = [f.at(top[0] + (bob[0] - top[0]) * t, top[1] + (bob[1] - top[1]) * t, 0.04) for t in np.linspace(0, 1, 5)]
    tube(M['brass_l'], rod, 0.035, parent=torso, segs=8, res=1)
    bp = f.at(*bob, 0.07)
    nrm = (np.array(f.at(*bob, 1.0)) - np.array(f.at(*bob, 0.0)))
    bn = node('bob', torso, tuple(bp), V(tuple(nrm)).to_track_quat('Z', 'Y').to_euler())
    ball(glow('#ffd46a', 1.4 + 0.6 * P['glow'], base='#e0a840'), (0.2, 0.2, 0.07), parent=bn, segs=20)
    ball(glow('#fff4c8', 2.6), (0.07, 0.07, 0.03), parent=bn, loc=(-0.06, 0.06, 0.05))
    anchor('pendulum', torso, tuple(bp))
    # the brass rim and a glint of frosted glass
    f.d += 0.06
    loop = ellipse(cx, cz, r * 1.02, r * 1.02, n=36)
    f.stroke(list(loop) + [tuple(loop[0])], 0.11, M['brass_l'], 'rim', taper=(1, 1, 1), res=1)
    f.stroke([(cx - r * 0.62, cz + r * 0.1), (cx - r * 0.5, cz + r * 0.45), (cx - r * 0.2, cz + r * 0.65)], 0.05, glow('#ffffff', 1.0), 'glint', taper=(0.3, 1.0, 0.3))
    # frosted plates either side of the window
    for side in (-1, 1):
        f.stroke([(side * 0.72, 0.62), (side * 0.85, 0.1), (side * 0.72, -0.42)], 0.08, M['brass'], 'trim', taper=(0.6, 1, 0.6))


# ---- the head: a big pocket watch ----------------------------------------------------------------------------------
def _clock(head, P, M):
    mood = P['mood']; k = P['glow']
    case = node('case', head, (0, 0, 0), (math.pi / 2, 0, 0))            # the case's axis is the head's -Y (towards the camera)
    lathe(M['brass'], [(0.02, -1.0), (0.66, -0.96), (1.1, -0.82), (1.34, -0.55), (1.42, -0.2), (1.4, 0.08), (1.3, 0.16)], parent=case, segs=48, subsurf=1)
    torus(M['brass_l'], 1.4, 0.07, parent=head, loc=(0, 0.45, 0), rot=(math.pi / 2, 0, 0), segs=48)
    torus(M['brass_l'], 1.29, 0.13, parent=head, loc=(0, -0.2, 0), rot=(math.pi / 2, 0, 0), segs=56, msegs=10)
    ball(M['enamel'], DR, parent=head, loc=DC, segs=48)
    # the crown and the bow ring on top
    lathe(M['brass'], [(0.16, 1.28), (0.2, 1.32), (0.2, 1.52), (0.16, 1.56), (0.08, 1.6)], parent=head, segs=16)
    for i in range(8):
        a = i / 8 * math.tau
        limb(M['brass_l'], (math.cos(a) * 0.2, math.sin(a) * 0.2, 1.34), (math.cos(a) * 0.2, math.sin(a) * 0.2, 1.5), 0.03, parent=head)
    ball(M['brass_l'], 0.1, parent=head, loc=(0, 0, 1.62))
    torus(M['brass'], 0.44, 0.08, parent=head, loc=(0, 0, 1.92), rot=(math.pi / 2, 0, 0), segs=32)
    anchor('crown', head, (0, 0, 1.62))
    _caseback(head, M)

    f = Face(head, DC, DR)
    gold = flat('#e8b040', 0.35, spec=0.5)
    # frost creeping in at the rim of the glass
    for i in range(12):                                                 # twelve gold hour dots
        a = i / 12 * math.tau
        rr = 0.12 if i == 0 else 0.075
        f.shape(ellipse(math.sin(a) * 0.98, math.cos(a) * 0.98, rr, rr, n=16), gold, 'hour')
    # the dial eyes: small glowing ice-blue dials in gold rings
    for side in (-1, 1):
        x, z = side * 0.46, -0.24
        loop = ellipse(x, z, 0.36, 0.36, n=28)
        f.stroke(list(loop) + [tuple(loop[0])], 0.05, gold, 'eyering', taper=(1, 1, 1), res=1)
        for j in range(4):
            a = j / 4 * math.tau
            f.stroke([(x + math.sin(a) * 0.38, z + math.cos(a) * 0.38), (x + math.sin(a) * 0.45, z + math.cos(a) * 0.45)], 0.045, gold, 'tick', taper=(1, 1), res=1)
        if mood == 'hit':
            f.closed(x, z, 0.23, 0.24, '>' if side < 0 else '<', width=0.09)
            continue
        lid, tilt, lower, look = dict(idle=(0.3, 0.75, 0.12, (0, 0)), windup=(0.2, 0.75, 0.05, (0, 0.3)), sweep=(0.3, 0.8, 0.12, (0.4, -0.2)),
                                      toll=(0.04, 0.5, 0.0, (0, 0.4)), rewind=(0.28, 0.7, 0.14, (-0.5, 0)), tired=(0.52, -0.4, 0.0, (0, -0.5)),
                                      roar=(0.0, 0.45, 0.0, (0, 0.3)))[mood]
        f.eye(x, z, 0.26, 0.3, iris=EYE, iris2='#e0faff', glowing=0.6 * k + 0.3, pupil='#0e2a4a', sclera=INSIDE, shade=None, lash=0.0,
              lid=lid, tilt=tilt, lower=lower, look=look, iris_size=0.82, pupil_size=0.34, shine=3.0)
    # the grille mouth with two icicle fangs
    gw, gh = dict(idle=(0.42, 0.15), windup=(0.4, 0.22), sweep=(0.44, 0.15), toll=(0.36, 0.26), rewind=(0.4, 0.16), tired=(0.22, 0.09),
                  roar=(0.42, 0.28), hit=(0.3, 0.1))[mood]
    gz = -0.74
    if mood == 'hit':
        f.mouth(0, gz, 0.3, 0.12, 'wavy', width=0.06)
    else:
        def rrect(w, h, rad=0.08, n=6):
            pts = []
            for cx, cz, a0 in ((w - rad, h - rad, 0), (-w + rad, h - rad, 90), (-w + rad, -h + rad, 180), (w - rad, -h + rad, 270)):
                for t in np.linspace(math.radians(a0), math.radians(a0 + 90), n):
                    pts.append((cx + rad * math.cos(t), gz + cz + rad * math.sin(t)))
            return np.array(pts)
        f.shape(rrect(gw + 0.07, gh + 0.07, 0.12), f.ink, 'grille_ink')
        f.shape(rrect(gw, gh, 0.08), flat(INSIDE, 0.6), 'grille')
        if mood in ('toll', 'roar', 'windup'):
            f.shape(ellipse(0, gz - gh * 0.2, gw * 0.6, gh * 0.55), glow(EYE, 1.6 * k), 'grille_glow')
        nb = 5
        for i in range(nb):
            x = -gw + 2 * gw * (i + 0.5) / nb
            f.stroke([(x, gz + gh + 0.02), (x, gz - gh - 0.02)], 0.065, M['brass_l'], 'bar', taper=(1, 1), res=1)
        for side in (-1, 1):                                            # icicle fangs from the top of the grille
            fx = side * gw * 0.55
            f.shape(np.array([(fx - 0.07, gz + gh + 0.04), (fx + 0.07, gz + gh + 0.04), (fx + 0.01, gz + gh - 0.2 - 0.06 * (mood == 'roar'))]), flat(ICE, 0.3, spec=0.6, emit=0.3), 'fang')
    # the clock hands are his brows: blued steel, pivoting at the centre of the dial
    br = P['brows']
    for side, L, w in ((-1, 0.92, 0.15), (1, 1.1, 0.1)):
        a = br
        d = np.array([side * math.cos(a), math.sin(a)])
        nrm = np.array([-d[1], d[0]])
        pts = [(0, 0) + nrm * w * 0.5, d * L * 0.62 + nrm * w * 0.5, d * (L * 0.62) + nrm * w * 1.3, d * L, d * (L * 0.62) - nrm * w * 1.3,
               d * L * 0.62 - nrm * w * 0.5, -d * 0.18 - nrm * w * 0.5, -d * 0.18 + nrm * w * 0.5]
        poly = np.array([p + np.array([0, 0.05]) for p in pts])
        f.shape(poly, flat(BLUED, 0.35, spec=0.5), 'hand')
    f.shape(ellipse(0, 0.05, 0.11, 0.11, n=20), flat('#e8b040', 0.3, spec=0.6), 'pivot')
    f.shape(ellipse(0, 0.05, 0.045, 0.045, n=12), flat(BLUED, 0.3, spec=0.5), 'pivot2')
    anchor('face', head, tuple(f.at(0, 0.05, 0.05)))


class _BackFace(Face):
    """Decals on the back (+Y) of an ellipsoid; face point (x, z) as seen from behind (so +x is the model's -X)."""
    def at(self, x, z, d=0.0):
        p = super().at(-x, z, d)
        p = np.array(p) - self.c
        p[1] = -p[1]
        return self.c + p


def _caseback(head, M):
    """The back of the watch: brass, engraved with rings, a frosted snowflake in the middle."""
    BR = (1.1, 0.5, 1.1)
    ball(M['brass'], BR, parent=head, loc=(0, 0.52, 0), segs=40)
    f = _BackFace(head, (0, 0.52, 0), BR)
    eng = flat('#9a6a2a', 0.5, spec=0.3)
    for r in (0.92, 0.74):
        loop = ellipse(0, 0, r, r, n=40)
        f.stroke(list(loop) + [tuple(loop[0])], 0.04, eng, 'engrave', taper=(1, 1, 1), res=1)
    f.shape(ellipse(0, 0, 0.56, 0.56, n=40), flat('#6a8ac8', 0.5, spec=0.3), 'snow_bg')
    snow = flat(FROST_L, 0.4, spec=0.4, emit=0.35)
    for i in range(6):
        a = i / 6 * math.tau
        d = np.array([math.sin(a), math.cos(a)])
        nrm = np.array([-d[1], d[0]])
        f.stroke([tuple(d * 0.06), tuple(d * 0.46)], 0.07, snow, 'snow', taper=(1, 1), res=1)
        for t in (0.22, 0.34):
            f.stroke([tuple(d * t), tuple(d * (t + 0.12) + nrm * 0.1)], 0.045, snow, 'snow', taper=(1, 0.6), res=1)
            f.stroke([tuple(d * t), tuple(d * (t + 0.12) - nrm * 0.1)], 0.045, snow, 'snow', taper=(1, 0.6), res=1)
    f.shape(ellipse(0, 0, 0.08, 0.08, n=12), snow, 'snow_c')


# ---- the back: the wind-up key and the frosted cape of gears ---------------------------------------------------------
def _key(torso, P, M):
    base = V((0, TR[1] * 0.9, 1.3))
    ax = V((0, 0.93, -0.36)).normalized()
    end = base + ax * 1.05
    limb(M['brass'], tuple(base - ax * 0.25), tuple(end), 0.12, parent=torso)
    torus(M['brass_l'], 0.18, 0.06, parent=torso, loc=tuple(base + ax * 0.22), rot=tuple(ax.to_track_quat('Z', 'Y').to_euler()))
    # the bow lies in the plane of the shaft and the body's X axis, turned about the shaft by P['key']
    kn = node('key', torso, tuple(end), _orient(ax, V((1, 0, 0))))
    spin = node('spin', kn, (0, 0, 0), (0, 0, P['key']))
    ball(M['brass_l'], 0.18, parent=spin)
    lobe = [(0.0, -0.12), (0.35, -0.3), (0.7, -0.32), (0.92, -0.08), (0.92, 0.2), (0.72, 0.42), (0.38, 0.38), (0.0, 0.14)]
    for side in (-1, 1):
        # plate() draws in its XZ plane: x across the bow, z along the shaft; it is thick along local Y
        b = node('lobe', spin, (0, 0, 0.12), (-math.pi / 2, 0, 0))
        plate(M['brass_l'], [(side * x, z) for x, z in lobe], 0.14, parent=b, bevel=0.04)
        ball(mat(INSIDE, 0.6, tex=0, ground=0), (0.17, 0.1, 0.15), parent=b, loc=(side * 0.55, 0, 0.04))
    anchor('key', spin, (0, 0, 0.2))


Z_TOP, Z_HEM = 1.55, -0.62                                           # the cape, in torso space


def _cape_fn(P):
    fl = P['cape']

    def f(u, v):
        th = (u - 0.5) * 2 * 1.25
        r = 0.98 + 0.25 * v
        z = Z_TOP - (Z_TOP - Z_HEM) * v + fl * 0.35 * v * v
        tooth = 0.1 if (int(u * 10 + 0.5) % 2 == 0) else 0.0
        z -= tooth * max(0.0, (v - 0.92) / 0.08)
        y = r * math.cos(th) * 0.9 + 0.08 + fl * 0.6 * v * v
        return (r * math.sin(th), y, z)
    return f


class _CapeBack(Face):
    """Decals on the back of the cape: (x, z) as seen from behind (+x is the model's -X), z in torso space."""
    def __init__(self, parent, fn):
        super().__init__(parent, (0, 0, 0), 1.0)
        self.fn = fn; self.d = 0.04

    def _p(self, x, z):
        v = min(1.0, max(0.0, (Z_TOP - z) / (Z_TOP - Z_HEM)))
        r = 0.98 + 0.25 * v
        th = math.asin(max(-0.95, min(0.95, -x / r)))
        return np.array(self.fn(0.5 + th / 2.5, v))

    def at(self, x, z, d=0.0):
        e = 1e-3
        n = np.cross(self._p(x, z + e) - self._p(x, z - e), self._p(x + e, z) - self._p(x - e, z))
        n /= np.linalg.norm(n)
        p = self._p(x, z)
        if n[1] < 0: n = -n
        return p + n * d


def _cape(torso, P, M):
    fn = _cape_fn(P)
    # the cape's surface is sampled finely along u so the gear-tooth hem stays crisp
    surface(M['cape'], fn, 41, 12, thickness=0.05, parent=torso, subsurf=0)
    tube(M['brass'], [fn(u, 0.0) for u in np.linspace(0, 1, 15)], 0.06, parent=torso, segs=8, res=2)
    f = _CapeBack(torso, fn)
    gear = flat('#e0b050', 0.35, spec=0.5)
    hole = flat('#4a7ab8', 0.5, spec=0.2)
    for cx, cz, r, n, rot in ((0.02, 0.3, 0.46, 12, 0.1), (-0.5, 0.88, 0.3, 9, 0.3), (0.52, -0.22, 0.27, 8, 0.0)):
        pts = []
        for i in range(n * 4):
            a = i / (n * 4) * math.tau + rot
            rr = r if (i % 4) in (1, 2) else r * 0.8
            pts.append((cx + rr * math.cos(a), cz + rr * math.sin(a)))
        f.shape(np.array([(cx + (x - cx) * (1 + 0.07 / r), cz + (z - cz) * (1 + 0.07 / r)) for x, z in pts]), f.ink, 'gear_ink')
        f.shape(np.array(pts), gear, 'gear')
        f.shape(ellipse(cx, cz, r * 0.62, r * 0.62, n=28), hole, 'gear_hole')
        for j in range(4 if r > 0.35 else 3):
            a = j / (4 if r > 0.35 else 3) * math.tau + rot
            f.stroke([(cx, cz), (cx + math.cos(a) * r * 0.66, cz + math.sin(a) * r * 0.66)], r * 0.16, gear, 'spoke', taper=(1, 1), res=1)
        f.shape(ellipse(cx, cz, r * 0.2, r * 0.2, n=16), gear, 'gear_hub')
    sparkle = glow('#ffffff', 1.2)
    for x, z in ((0.55, 1.15), (-0.62, -0.1), (0.3, -0.45), (-0.2, 1.3)):
        f.stroke([(x - 0.08, z), (x + 0.08, z)], 0.03, sparkle, 'sparkle', taper=(0.3, 1, 0.3), res=1)
        f.stroke([(x, z - 0.08), (x, z + 0.08)], 0.03, sparkle, 'sparkle', taper=(0.3, 1, 0.3), res=1)
