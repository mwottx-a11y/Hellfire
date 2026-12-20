"""Bryony, the Gloam Gardener (Circle II Guardian, the Gloam Garden), chibi style (see STYLE.md): a tall, sly
witch-gardener. A huge violet mushroom-cap hat with glowing lime spots, a witch's-hat tip flopping back and glowing lime
gills underneath (tipped back so the camera sees them light her face); a pale-green face with long-lashed scheming eyes,
a little pointed nose, freckles and a crooked fanged smile, framed by plum hair and two curling locks; a
mossy green cloak hemmed with leaves over a linen gardening apron with a seed pocket; orange gardening gloves; and
enormous brass hedge shears held in both hands.

From behind (the camera sees her back whenever the player is north of her) a little garden grows on her cloak: glowing
lime and violet mushrooms sprouting at the shoulders and down the back, moss tufts, and three lantern bulb-flowers on
curling stems that rise behind her shoulders (violet bulbs, lit from within, under leafy hoods).

Frames
  idle      shears held closed across her body, blades up at her right shoulder; scowling over a crooked smirk.
  walk0-3   a gliding shuffle under the cloak: the hem sways, the toes of her pointed shoes peek out in turn.
  windup    shears hauled back over her right shoulder, blades parting, body twisted; a scheming grin.
  snip      the cut: shears thrust forward, blades wide open, lunging (the 'shears' anchor is between the tips).
  sow       both arms flung out: the closed shears swung out in her right hand, seeds scattering from her left.
  root      crouched low, both gloved hands pressed to the ground (glowing roots spread from them), the shears
            planted point-down at her side.
  recover   spent: drooping, the shears sagging in her hands with their tips on the floor, cap askew, droopy-eyed.
  roar      the enrage: shears flung high and wide open, arms up, head back, cap and gills blazing.
  hit       wince: >_< eyes, squashed, a small hop backwards, shears flung up.

Anchors
  shears    between the blade tips.
  handL     her left glove (+X).  handR   her right glove (-X).
  cap       the tip of the hat.
  face      the centre of the face.
  bulb      the brightest lantern bulb (the tallest, behind her left shoulder).
  gills     the middle of the glowing gills under the cap (extra).
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='bryony', span=190, density=1.7, target_z=6.1, look='toon', samples=40, toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [('idle', dict(pose='idle'))]
FRAMES += [(f'walk{i}', dict(pose='walk', walk=i / 4)) for i in range(4)]
FRAMES += [(n, dict(pose=n)) for n in ('windup', 'snip', 'sow', 'root', 'recover', 'roar', 'hit')]
STATES = {'idle': 'idle', 'windup': 'windup', 'snip': 'snip', 'sow': 'sow', 'root': 'root', 'recover': 'recover', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

CAP = '#7a3ad0'; CAP_D = '#5a2aa8'; LIME = '#b8ff5a'; GILL = '#e4ffb0'; SKIN = '#c2f09a'; HAIR = '#6a2a7e'
CLOAK = '#4f9a3e'; CLOAK_D = '#3a7a34'; LEAF = '#7fcf4a'; LEAF2 = '#5fae3a'; LINEN = '#ecd8aa'; GLOVE = '#f08a3a'
BRASS = '#f4c860'; STEEL = '#eef0f8'; GRIP = '#7a2a9a'; BULB = '#c46aff'; BULB_HOT = '#f4c8ff'; SHOE = '#5a2a6a'
INK2 = '#3a1440'
S = 2.15
V = Vector
CLOAK_P = [(1.38, 0.1), (1.5, 0.28), (1.42, 0.7), (1.24, 1.3), (1.04, 1.9), (0.9, 2.3), (0.72, 2.6), (0.42, 2.82), (0.2, 2.92)]
SQ = 0.9
HEAD_Z = 3.72
HEAD_R = (1.2, 1.06, 1.12)
SH = 0.86


def _R(z):
    return float(np.interp(z, [b[1] for b in CLOAK_P], [b[0] for b in CLOAK_P]))


def _cloak_pt(th, z, off=0.0, sway=0.0):
    """Point on the cloak: th round from the back (+Y) towards +X, height z."""
    r = _R(z) + off
    k = max(0.0, 1 - z / 1.2)
    return (r * math.sin(th) + sway * k * 0.25, r * math.cos(th) * SQ, z)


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
    P = dict(lean=0.0, twist=0.0, roll=0.0, lift=0.0, squat=0.0, head=(0.0, 0.0, 0.0), cap=(-0.34, 0.0), sway=0.0, hit=0.0, mood='idle',
             piv=(-0.35, -1.25, 2.0), d=(-0.6, -0.12, 0.79), b=(0.79, 0.0, 0.6), theta=0.12, grip='both', free=None,
             toes=(0.0, 0.0), glow=1.0, seeds=False, roots=False, planted=False)
    if walk is not None:
        ph = walk * math.tau; s = math.sin(ph)
        P.update(sway=s * 0.6, lift=abs(math.cos(ph)) * 0.06, roll=s * 0.04, twist=s * 0.05, toes=(max(0.0, s), max(0.0, -s)),
                 piv=(-0.35, -1.25, 2.02 + abs(math.cos(ph)) * 0.05))
    elif name == 'windup':
        P.update(lean=-0.12, twist=0.35, head=(-0.12, 0.0, -0.25), mood='scheme', sway=-0.5,
                 piv=(-1.3, 0.05, 2.82), d=(-0.45, 0.4, 0.8), b=(0.87, 0.1, 0.48), theta=0.45, glow=1.2)
    elif name == 'snip':
        P.update(lean=0.3, twist=-0.15, head=(-0.2, 0.0, 0.1), cap=(-0.42, 0.0), mood='snip', sway=0.9,
                 piv=(-0.2, -1.8, 2.1), d=(-0.42, -0.86, 0.28), b=(0.9, -0.44, 0.0), theta=0.95, glow=1.3)
    elif name == 'sow':
        P.update(lean=-0.06, head=(-0.15, 0.0, 0.12), mood='glee', sway=-0.3, grip='right',
                 piv=(-2.0, -0.45, 2.2), d=(-0.55, -0.25, -0.8), b=(0.0, -1.0, 0.0), theta=0.06, free=(2.15, -0.55, 2.75), seeds=True, glow=1.3)
    elif name == 'root':
        P.update(lean=0.42, squat=0.32, head=(-0.3, 0.0, 0.0), mood='scheme', sway=0.6, grip='none', planted=True, hands=(-1.25, 0.12),
                 piv=(-1.8, -0.7, 1.15), d=(0.0, 0.0, -1.0), b=(0.0, -1.0, 0.0), theta=0.08, roots=True, glow=1.5)
    elif name == 'recover':
        P.update(lean=0.16, roll=0.08, head=(0.12, 0.2, 0.0), cap=(-0.3, 0.28), mood='tired', sway=0.3,
                 piv=(-0.55, -1.15, 1.32), d=(-0.8, -0.25, -0.52), b=(0.3, 0.0, 0.95), theta=0.05, glow=0.45)
    elif name == 'roar':
        P.update(lean=-0.18, head=(-0.4, 0.0, 0.0), cap=(-0.32, 0.0), mood='roar', sway=-0.8,
                 piv=(-1.45, -0.55, 3.05), d=(-0.4, -0.25, 0.88), b=(0.9, 0.0, 0.42), theta=1.05, glow=2.0)
    elif name == 'hit':
        P.update(lean=-0.24, lift=0.18, head=(-0.15, 0.1, 0.12), cap=(-0.35, -0.15), mood='hit', sway=-0.6, hit=1.0,
                 piv=(1.35, -0.35, 2.9), d=(0.45, 0.15, 0.88), b=(0.88, 0.0, -0.45), theta=0.4, glow=1.0)
    return P


def build(root, p):
    P = _pose(p); hit = P['hit']; mood = P['mood']
    M = dict(cloak=mat(CLOAK, 0.65, sheen=0.4, tex=0.25, ground=0.3), cloak_d=mat(CLOAK_D, 0.65, sheen=0.4, tex=0.25, ground=0.3),
             leaf=mat(LEAF, 0.5, sheen=0.3, tex=0.1, ground=0.1), leaf2=mat(LEAF2, 0.5, sheen=0.3, tex=0.1, ground=0.1),
             brass=mat(BRASS, 0.35, metal=0.35, spec=0.6, tex=0, ground=0), steel=mat(STEEL, 0.3, metal=0.3, spec=0.6, tex=0, ground=0),
             grip=mat(GRIP, 0.55, tex=0.1, ground=0), glove=mat(GLOVE, 0.55, sheen=0.3, tex=0.15, ground=0),
             skin=mat(SKIN, 0.5, spec=0.3, emit=SKIN, estr=0.32), hair=mat(HAIR, 0.5, sheen=0.5, tex=0.1, ground=0),
             cap=mat(CAP, 0.45, sheen=0.4, spec=0.5, tex=0.12, ground=0), cap_d=mat(CAP_D, 0.5, sheen=0.3, tex=0.1, ground=0),
             linen=mat(LINEN, 0.7, sheen=0.3, tex=0.12, ground=0.2), shoe=mat(SHOE, 0.45, tex=0.1, ground=0))
    sq = (1 + 0.07 * hit, 1 + 0.07 * hit, 1 - 0.1 * hit - P['squat'] * 0.3)
    g = node('g', root, (0, hit * 0.2, P['lift'] * S), (0, 0, 0), (S * sq[0], S * sq[1], S * sq[2]))
    body = node('body', g, (0, 0, 0), (P['lean'], P['roll'], P['twist']))
    Rb = Euler((P['lean'], P['roll'], P['twist'])).to_matrix()
    W = lambda v: Rb @ V(v)                                           # body space -> g space

    # pointed shoes peeking from under the hem
    for side, t in ((-1, P['toes'][0]), (1, P['toes'][1])):
        y = -1.15 - 0.35 * t
        sh = node('shoe', g, (side * 0.48, y, 0.14 + 0.08 * t), (0.15 * t, 0, side * 0.25))
        ball(M['shoe'], (0.26, 0.5, 0.17), parent=sh)
        spike(M['shoe'], (0, -0.35, 0.0), (0, -0.72, 0.2), 0.13, parent=sh)

    _cloak(body, P, M)
    _apron(body, M)
    _garden(body, P, M)

    # the head, the hair, the cap
    head = node('head', body, (0, -0.08, HEAD_Z), (P['head'][0] - P['lean'] * 0.5 + hit * 0.1, P['head'][1], P['head'][2] - P['twist'] * 0.5))
    _head(head, P, M)

    # the shears and the arms that hold them
    piv, d, b, th = V(P['piv']), V(P['d']).normalized(), V(P['b']), P['theta']
    if P['planted']:                                                    # stuck point-down in the ground
        piv = V((piv.x, piv.y, 2.42))
    tips, handles = _shears(g, piv, d, b, th, M)
    anchor('shears', g, tuple((tips[0] + tips[1]) / 2))
    hands = {}
    if P['grip'] == 'both':
        # half +1's handle is on the -b side: give each hand the handle on its own side of the body
        hs = sorted(handles, key=lambda h: h.x)
        hands[-1], hands[1] = hs[0], hs[1]
    elif P['grip'] == 'right':
        hands[-1] = (handles[0] + handles[1]) / 2
        hands[1] = V(P['free'])
    else:
        y, z = P.get('hands', (-1.45, 0.16)); hands[-1] = V((-0.75, y, z)); hands[1] = V((0.75, y, z))
    for side in (-1, 1):
        _arm(g, W, side, hands[side], M, P)
        anchor('handL' if side > 0 else 'handR', g, tuple(hands[side]))
    if P['seeds']:
        for k, off in enumerate(((0.45, -0.3, 0.45), (0.8, -0.1, 0.1), (0.6, -0.55, -0.2), (1.0, -0.4, 0.55), (0.35, -0.7, 0.05))):
            ball(glow(LIME if k % 2 else '#ffe46a', 2.2), (0.09, 0.07, 0.07), parent=g, loc=tuple(hands[1] + V(off)))
    if P['roots']:
        rg = glow(LIME, 1.8, base='#8ad040')
        for side in (-1, 1):
            h = hands[side]
            for a in (-0.9, -0.2, 0.5, 1.2):
                a2 = a + (0 if side > 0 else math.pi) + side * 0.0
                tube(rg, [(h.x, h.y, 0.04), (h.x + math.cos(a2) * 0.45, h.y + math.sin(a2) * 0.3 - 0.1, 0.03),
                          (h.x + math.cos(a2 + 0.4) * 0.85, h.y + math.sin(a2 + 0.4) * 0.55 - 0.2, 0.02)], [0.07, 0.05, 0.02], parent=g, segs=8, res=3)


def _arm(g, W, side, hand, M, P):
    sh = W((side * SH, -0.05, 2.5))
    el = _ik(sh, hand, 0.95, 0.9, (side * 1.0, 0.6, -0.6))
    hand = V(hand)
    fd = (hand - el).normalized()
    tube(M['cloak'], [tuple(sh), tuple(el), tuple(hand - fd * 0.28)], [0.26, 0.24, 0.34], parent=g, segs=14)
    # a wide sleeve mouth hemmed with little leaves, then the glove
    cuff = hand - fd * 0.3
    q = fd.to_track_quat('Z', 'Y')
    torus(M['leaf2'], 0.33, 0.07, parent=g, loc=tuple(cuff), rot=tuple(q.to_euler()), segs=20)
    tube(M['glove'], [tuple(cuff - fd * 0.02), tuple(hand - fd * 0.05)], [0.22, 0.2], parent=g, segs=12, res=1)
    gl = node('glove', g, tuple(hand), q.to_euler())
    ball(M['glove'], (0.27, 0.24, 0.3), parent=gl)
    ball(M['glove'], (0.11, 0.1, 0.14), parent=gl, loc=(side * -0.2, -0.12, 0.1))
    torus(mat('#ffd08a', 0.6, tex=0, ground=0), 0.21, 0.045, parent=gl, loc=(0, 0, -0.2))


def _shears(g, piv, d, b, theta, M):
    """Hedge shears: two halves crossing at the pivot. Returns the blade tips and the handle ends."""
    n = d.cross(b).normalized(); b = n.cross(d).normalized()
    LB, LH = 2.55, 1.4
    tips, handles = [], []
    for k in (-1, 1):
        a = k * theta / 2
        bd = (d * math.cos(a) + b * math.sin(a)).normalized()
        half = node('half', g, tuple(piv + n * 0.055 * k), _orient(bd, b))
        # the blade: a long brass leaf with a steel cutting edge on the inner side
        edge = -k
        outline = [(0.0, 0.05), (0.27, 0.14), (0.32, 0.8), (0.26, 1.7), (0.12, 2.3), (0.0, LB), (-0.08, 2.1), (-0.12, 1.1), (-0.1, 0.2)]
        plate(M['brass'], [(x * -edge, z) for x, z in outline], 0.09, parent=half, bevel=0.03)
        plate(M['steel'], [(x * -edge, z) for x, z in [(-0.14, 0.25), (-0.03, 0.25), (-0.02, 2.2), (0.0, LB - 0.02), (-0.1, 2.08)]], 0.11, parent=half, bevel=0.02)
        tips.append(piv + bd * LB)
        # the handle: brass shank, violet grip, a knob
        tube(M['brass'], [(0, 0, -0.05), (0, 0, -0.45)], [0.09, 0.08], parent=half, segs=10, res=1)
        tube(M['grip'], [(0, 0, -0.45), (0.0, 0, -LH + 0.08)], [0.15, 0.14], parent=half, segs=12, res=1)
        ball(M['brass'], 0.17, parent=half, loc=(0, 0, -LH))
        handles.append(piv - bd * (LH - 0.32))
    lathe(M['brass'], [(0.2, -0.12), (0.22, -0.08), (0.22, 0.08), (0.2, 0.12), (0.06, 0.16)], parent=node('bolt', g, tuple(piv), _orient(n, d)), segs=16)
    ball(glow(LIME, 1.6), 0.08, parent=g, loc=tuple(piv - n * 0.17))
    ball(glow(LIME, 1.6), 0.08, parent=g, loc=tuple(piv + n * 0.17))
    return tips, handles


# ---- the cloak, the apron and the leaf hem ---------------------------------------------------------------------------
def _cloak(body, P, M):
    sw = P['sway']

    def flow(x, y, z, a, i):
        k = max(0.0, 1 - z / 1.2)
        lobe = 0.06 * math.cos(a * 8) * k
        return (x * (1 + lobe) + sw * k * 0.25, y * (1 + lobe), z - k * 0.05 * (1 + math.cos(a * 8)))
    lathe(M['cloak'], CLOAK_P, parent=body, segs=56, squash=(1, SQ), deform=flow, subsurf=1)
    # leaves round the hem
    for i in range(22):
        th = i / 22 * math.tau
        x, y, z = _cloak_pt(th, 0.16, 0.04, sw)
        out = V((math.sin(th), math.cos(th) * SQ, 0)).normalized()
        n = node('leaf', body, (x, y, z), _orient(V((0, 0, -1)) * 0.75 + out * 0.66, out.cross(V((0, 0, 1)))))
        L = 0.5 + 0.12 * (i % 3)
        plate(M['leaf'] if i % 2 else M['leaf2'], [(0, -0.05), (0.17, L * 0.35), (0.12, L * 0.75), (0, L), (-0.12, L * 0.75), (-0.17, L * 0.35)], 0.05, parent=n, bevel=0.015)


def _apron_pt(x, z, off=0.0):
    r = _R(z) + 0.05 + off
    return np.array([x, -math.sqrt(max(r * r - x * x, 1e-6)) * SQ, z])


class _ApronFace(Face):
    def __init__(self, parent):
        super().__init__(parent, (0, 0, 0), 1.0)
        self.d = 0.035

    def at(self, x, z, d=0.0):
        e = 1e-3
        n = np.cross(_apron_pt(x, z + e) - _apron_pt(x, z - e), _apron_pt(x + e, z) - _apron_pt(x - e, z))
        n /= np.linalg.norm(n)
        if n[1] > 0: n = -n
        return _apron_pt(x, z) + n * d


def _apron(body, M):
    def fn(u, v):
        z = 2.05 - v * 1.6
        hw = 0.5 + 0.35 * v
        return tuple(_apron_pt((2 * u - 1) * hw, z))
    surface(M['linen'], fn, 9, 10, thickness=0.04, parent=body, subsurf=1)
    f = _ApronFace(body)
    hem = [((2 * u - 1) * 0.85, 0.47) for u in np.linspace(0, 1, 9)]
    f.stroke(hem, 0.07, M['grip'], 'hem', taper=(1, 1, 1), res=1)
    f.shape(np.array([(-0.42, 1.25), (0.42, 1.25), (0.4, 0.78), (0.3, 0.7), (-0.3, 0.7), (-0.4, 0.78)]), flat('#d8bc86', 0.7, spec=0.05), 'pocket')
    f.stroke([(-0.42, 1.25), (0.42, 1.25)], 0.06, M['grip'], 'pocket_hem', taper=(1, 1), res=1)
    # seed packets poking out of the pocket
    f.d -= 4 * f.STEP
    f.shape(np.array([(-0.32, 1.2), (-0.05, 1.2), (-0.03, 1.55), (-0.3, 1.52)]), flat('#ff7aa8', 0.6, spec=0.05), 'packet')
    f.shape(np.array([(0.02, 1.2), (0.28, 1.2), (0.3, 1.47), (0.04, 1.5)]), flat('#ffd24a', 0.6, spec=0.05), 'packet')
    f.d += 4 * f.STEP
    # the apron strings over the shoulders
    for side in (-1, 1):
        tube(M['linen'], [tuple(_apron_pt(side * 0.45, 2.0, 0.01)), tuple(_apron_pt(side * 0.5, 2.42, 0.02)), (side * 0.6, 0.0, 2.72)], 0.05, parent=body, segs=6, res=3)


# ---- the head and the cap --------------------------------------------------------------------------------------------
def _head(head, P, M):
    mood = P['mood']; glow_k = P['glow']
    # hair: a plum bob behind the face, with two curling locks
    hair = ball(M['hair'], (1.3, 1.16, 1.2), parent=head, loc=(0, 0.16, 0.08), segs=36)
    cut(hair, ball(None, (1.16, 1.04, 0.96), parent=head, loc=(0, -0.72, -0.14), segs=32))
    for side in (-1, 1):
        tube(M['hair'], [(side * 1.04, -0.36, 0.34), (side * 1.22, -0.44, -0.3), (side * 1.1, -0.52, -0.82), (side * 0.86, -0.6, -0.94), (side * 0.82, -0.66, -0.74)],
             [0.24, 0.23, 0.18, 0.12, 0.07], parent=head, segs=12, res=4)
    ball(M['skin'], HEAD_R, parent=head, segs=40)
    f = Face(head, (0, 0, 0), HEAD_R)
    lash = dict(iris='#9ae830', iris2='#eaffa8', glowing=0.4, pupil='#1e3a10', iris_size=0.8, pupil_size=0.5, lash=1.8, slit=True)
    if mood in ('hit', 'tired', 'idle', 'scheme', 'glee'):
        f.blush(-0.72, -0.28, 0.17, 0.09, color='#ff9ac8'); f.blush(0.72, -0.28, 0.17, 0.09, color='#ff9ac8')
    for side in (-1, 1):                                                # freckles
        for fx, fz in ((0.6, -0.14), (0.74, -0.2), (0.66, -0.34)):
            f.shape(ellipse(side * fx, fz, 0.03, 0.03, n=10), flat('#6a9a50', 0.6), 'freckle')
    for side in (-1, 1):
        x = side * 0.45
        if mood == 'hit':
            f.closed(x, 0.06, 0.24, 0.26, '>' if side < 0 else '<', width=0.09)
            f.brow(x, 0.52, 0.15, -0.3, 0.07, INK2, arch=0.0)
            continue
        lid, tilt, lower, look = dict(idle=(0.34, 0.72, 0.14, (0.15 * -side, 0)), scheme=(0.36, 0.6, 0.2, (-0.3, 0.1)), snip=(0.24, 0.8, 0.1, (0, -0.2)),
                                      glee=(0.3, 0.6, 0.22, (0, 0.2)), tired=(0.5, -0.4, 0.0, (0, -0.5)), roar=(0.06, 0.6, 0.0, (0, 0.3)))[mood]
        f.eye(x, 0.05, 0.27, 0.34, lid=lid, tilt=tilt, lower=lower, look=look, **lash)
        if mood == 'tired':
            f.brow(x, 0.5, 0.16, -0.35, 0.07, INK2, arch=0.15)
        else:
            ang = dict(idle=0.75, scheme=0.6 if side < 0 else 0.85, snip=0.85, glee=0.55, roar=0.7)[mood]
            f.brow(x, 0.52 + (0.05 if side > 0 and mood in ('idle', 'scheme') else 0), 0.2, ang, 0.09, INK2, arch=-0.1)
    # a little pointed witch's nose
    nz = f.at(0.0, -0.16, 0.0)
    spike(M['skin'], tuple(nz + np.array([0, 0.1, 0.06])), tuple(nz + np.array([0.0, -0.24, -0.1])), 0.12, parent=head)
    # the crooked smile
    if mood in ('idle', 'scheme', 'glee', 'snip'):
        w, h, tilt = dict(idle=(0.26, 0.14, 0.35), scheme=(0.28, 0.17, 0.4), glee=(0.3, 0.22, 0.3), snip=(0.26, 0.2, 0.25))[mood]
        _crooked(f, 0.05, -0.45, w * 1.2, h * 1.15, tilt, fang=True)
    elif mood == 'roar':
        f.mouth(0, -0.4, 0.28, 0.34, 'open', fangs=2, teeth=True, tongue=True, curve=0.1, inside='#4a1040', tongue_color='#ff6a9a')
    elif mood == 'tired':
        f.mouth(0.03, -0.48, 0.15, 0.09, 'wavy', width=0.05)
    else:
        f.mouth(0, -0.48, 0.19, 0.09, 'wavy', width=0.055)
    anchor('face', head, tuple(f.at(0, 0.0, 0.05)))

    # the cap: a violet witch's-hat mushroom, tipped back so its glowing gills light her face
    cap = node('cap', head, (0, 0.1, 0.78), (P['cap'][0], P['cap'][1], 0))
    prof = [(2.02, 0.0), (2.06, 0.1), (1.9, 0.4), (1.5, 0.78), (1.0, 1.08), (0.62, 1.38), (0.4, 1.72), (0.24, 2.08), (0.12, 2.38), (0.03, 2.56)]

    def bend(x, y, z, a, i):
        k = max(0.0, z - 1.3) / 1.26
        return (x, y + 0.5 * k * k, z - 0.12 * k * k)
    lathe(M['cap'], prof, parent=cap, segs=48, deform=bend, subsurf=1)
    torus(M['cap_d'], 2.0, 0.08, parent=cap, loc=(0, 0, 0.04), segs=48)
    tip = V((0, 0.5, 2.56 - 0.12))
    anchor('cap', cap, tuple(tip))
    # the underside: a pale glowing disc with lime gills
    lathe(glow(GILL, 0.6 + 0.4 * glow_k, base='#d8f0a0'), [(0.35, 0.36), (1.0, 0.24), (1.6, 0.12), (1.98, 0.02)], parent=cap, segs=48)
    gill = glow('#9aff3a', 0.9 + 0.5 * glow_k, base='#9ad040')
    for i in range(40):
        a = i / 40 * math.tau
        c, s = math.cos(a), math.sin(a)
        tube(gill, [(c * 0.45, s * 0.45, 0.32), (c * 1.2, s * 1.2, 0.19), (c * 1.96, s * 1.96, -0.03)], 0.03, parent=cap, segs=5, res=2, caps=False)
    torus(glow('#9aff3a', 0.9 + 0.5 * glow_k, base='#9ad040'), 1.93, 0.05, parent=cap, loc=(0, 0, -0.03), segs=48)
    anchor('gills', cap, (0, 0, 0.2))
    # glowing lime spots over the top
    spot = glow('#8af03a', 0.75 + 0.35 * glow_k, base='#a8f048')
    spots = [(0.3, 0.38, 0.22), (1.2, 0.32, 0.2), (2.3, 0.3, 0.24), (3.4, 0.36, 0.2), (4.5, 0.3, 0.22), (5.5, 0.35, 0.2),
             (0.9, 0.6, 0.15), (2.0, 0.62, 0.16), (3.0, 0.6, 0.14), (4.1, 0.64, 0.16), (5.2, 0.6, 0.15), (0.0, 0.8, 0.12), (2.6, 0.82, 0.11), (4.6, 0.85, 0.12)]
    for a, t, r in spots:
        # t: 0 = brim .. 1 = top of the dome (along the profile)
        zz = 0.1 + t * 1.15
        rr = float(np.interp(zz, [q[1] for q in prof], [q[0] for q in prof]))
        e = 0.01
        r2 = float(np.interp(zz + e, [q[1] for q in prof], [q[0] for q in prof]))
        pt = V(bend(rr * math.cos(a), rr * math.sin(a), zz, a, 0))
        tang = V((math.cos(a) * (r2 - rr), math.sin(a) * (r2 - rr), e)).normalized()
        nrm = (V((math.cos(a), math.sin(a), 0)) - tang * V((math.cos(a), math.sin(a), 0)).dot(tang)).normalized()
        sp = node('spot', cap, tuple(pt + nrm * 0.01), nrm.to_track_quat('Z', 'Y').to_euler())
        ball(spot, (r, r * 0.9, 0.05), parent=sp, segs=16)


def _crooked(f, x, z, w, h, tilt, fang=True):
    """A crooked, sly open smile: the top lip curls up towards her left (+x) corner, with one fang on that side."""
    us = np.linspace(-1, 1, 21)
    top = lambda u: z + 0.55 * h * u * u - 0.2 * h + tilt * h * u
    bottom = np.array([(x + w * u, top(u) - h * math.sqrt(max(0.0, 1 - u * u)) * (1 + 0.25 * tilt * u)) for u in us])
    upper = np.array([(x + w * u, top(u)) for u in us[::-1]])
    outline = np.vstack([bottom[1:-1], upper])
    c = outline.mean(0)
    e = 0.05 + w * 0.12
    f.shape(c + (outline - c) * np.array([1 + e / w, 1 + e / h]), f.ink, 'mouth_ink')
    f.shape(outline, flat('#4a1040', 0.6), 'mouth')
    tg = [(x + w * 0.1 + 0.45 * w * math.cos(t), top(0.1) - h * 0.85 + 0.3 * h * math.sin(t)) for t in np.linspace(0, math.pi, 12)]
    f.shape(np.array(tg), flat('#ff6a9a', 0.45, spec=0.35), 'tongue')
    white = flat('#fffaf2', 0.4, spec=0.3, emit=0.15)
    row = [(x + w * u, top(u) + 0.005) for u in np.linspace(-0.8, 0.85, 12)] + [(x + w * u, top(u) - h * 0.24) for u in np.linspace(0.85, -0.8, 12)]
    f.shape(np.array(row), white, 'teeth')
    if fang:
        fx = x + w * 0.5; fw = max(w * 0.17, 0.045); tz = top(0.5)
        f.shape(np.array([(fx - fw, tz + 0.01), (fx + fw, tz + 0.01), (fx + fw * 0.1, tz - fw * 2.3)]), white, 'fang')
    # a dimple at the raised corner
    f.stroke([(x + w * 1.0, top(1.0) + 0.03), (x + w * 1.18, top(1.0) + 0.08), (x + w * 1.22, top(1.0) - 0.02)], 0.035, None, 'dimple', taper=(1, 1, 0.4), res=3)


# ---- the back: a little garden growing on the cloak -----------------------------------------------------------------
BULBS = [  # (th, z of the stem root, top offset (x, y, z) in body space, size)
    (0.5, 1.9, (1.25, 1.75, 3.05), 0.42),
    (-0.55, 1.8, (-1.3, 1.6, 2.6), 0.36),
    (0.0, 1.35, (0.1, 1.95, 2.0), 0.3),
]


def _garden(body, P, M):
    sw = P['sway']; k = P['glow']
    stem = mat('#3e8a3a', 0.55, tex=0.1, ground=0)
    # moss tufts
    moss = mat('#6abf3e', 0.8, tex=0.3, ground=0)
    for th, z, r in ((0.3, 2.3, 0.2), (-0.35, 2.15, 0.18), (0.75, 1.25, 0.17), (-0.8, 0.85, 0.2), (0.15, 0.6, 0.18), (-0.15, 1.7, 0.15)):
        c = V(_cloak_pt(th, z, 0.02, sw))
        for j in range(3):
            ball(moss, r * (1 - 0.2 * j), parent=body, loc=tuple(c + V((0.12 * math.cos(j * 2.1), 0.03, 0.1 * math.sin(j * 2.1)))), segs=12)
    # glowing mushrooms sprouting along the back
    for th, z, s, col in ((0.38, 1.55, 1.35, LIME), (-0.55, 1.1, 1.15, LIME), (-0.1, 2.15, 0.8, LIME), (0.75, 0.7, 0.9, LIME)):
        base = V(_cloak_pt(th, z, -0.02, sw))
        out = V((math.sin(th), math.cos(th) * SQ, 0.55)).normalized()
        m = node('shroom', body, tuple(base), out.to_track_quat('Z', 'Y').to_euler())
        tube(mat('#eef8d8', 0.5, emit='#eef8d8', estr=0.2), [(0, 0, 0), (0, 0.03, 0.22 * s), (0, 0, 0.4 * s)], [0.08 * s, 0.07 * s, 0.075 * s], parent=m, segs=8, res=2)
        lathe(glow('#8af03a', 0.8 + 0.4 * k, base=col), [(0.3 * s, 0.36 * s), (0.28 * s, 0.46 * s), (0.18 * s, 0.56 * s), (0.02, 0.6 * s)], parent=m, segs=16)
        for a in (0.4, 2.5, 4.4):
            ball(mat('#f4ffe0', 0.5, emit='#f4ffe0', estr=0.4), (0.06 * s, 0.06 * s, 0.03 * s), parent=m, loc=(math.cos(a) * 0.17 * s, math.sin(a) * 0.17 * s, 0.53 * s))
        lathe(mat('#f4ffd8', 0.5, emit='#e8ffb0', estr=0.5), [(0.05 * s, 0.4 * s), (0.29 * s, 0.36 * s)], parent=m, segs=16)
    # lantern bulb-flowers on curling stems
    bulbs = []
    for i, (th, z, top, s) in enumerate(BULBS):
        base = V(_cloak_pt(th, z, 0.0, sw))
        top = V(top)
        out = V((math.sin(th), math.cos(th) * SQ, 0)).normalized()
        mid = base + out * 0.55 + V((0, 0, 0.5))
        curl = top + V((math.copysign(0.3, top.x) if abs(top.x) > 0.2 else 0.3, 0.25, -0.35))
        tube(stem, [tuple(base), tuple(mid), tuple(curl), tuple(top + V((0, 0, 0.25)))], [0.07, 0.065, 0.055, 0.045], parent=body, segs=8, res=5)
        for lf in (0.35, 0.65):                                         # leaves along the stem
            q = base + (mid - base) * lf * 2 if lf < 0.5 else mid + (curl - mid) * (lf - 0.5) * 2
            n = node('sleaf', body, tuple(q), _orient(out + V((0, 0, 0.6)), out.cross(V((0, 0, 1)))))
            plate(M['leaf'], [(0, 0), (0.12, 0.14), (0.08, 0.32), (0, 0.4), (-0.08, 0.32), (-0.12, 0.14)], 0.04, parent=n, bevel=0.01)
        # the lantern: a glowing bulb hanging under a hood of petals
        bn = node('bulb', body, tuple(top), (0, 0, 0))
        lathe(glow(BULB, 0.9 + 0.5 * k, base='#9a40e0'), [(0.02, -s * 1.15), (s * 0.5, -s * 1.05), (s * 0.92, -s * 0.6), (s, -s * 0.1), (s * 0.85, s * 0.35), (s * 0.4, s * 0.62), (0.02, s * 0.68)], parent=bn, segs=20)
        for j in range(6):                                              # ribs
            a = j / 6 * math.tau
            tube(mat('#6a2a9a', 0.5, tex=0, ground=0), [(math.cos(a) * s * r1, math.sin(a) * s * r1, s * z1) for r1, z1 in ((0.42, 0.6), (0.98, 0.1), (1.0, -0.2), (0.88, -0.65), (0.45, -1.08))],
                 0.025, parent=bn, segs=6, res=3)
        ball(glow(BULB_HOT, 1.8 + 0.8 * k), s * 0.36, parent=bn, loc=(0, 0, -s * 0.2))
        for j in range(5):                                              # a hood of petals over the lantern
            a = j / 5 * math.tau + 0.3
            pn = node('petal', bn, (math.cos(a) * s * 0.25, math.sin(a) * s * 0.25, s * 0.6), (0.0, 0.0, a))
            plate(mat('#3e8a3a', 0.5, sheen=0.3, tex=0.1, ground=0), [(0, -0.05), (s * 0.55, s * 0.2), (s * 0.95, s * 0.05), (s * 1.05, -s * 0.3), (s * 0.7, -s * 0.12), (0, 0.05)], 0.04, parent=pn, rot=(0, 0.35, 0), bevel=0.01)
        ball(stem, 0.06, parent=bn, loc=(0, 0, s * 0.72))
        bulbs.append(top)
    anchor('bulb', body, tuple(bulbs[0]))
