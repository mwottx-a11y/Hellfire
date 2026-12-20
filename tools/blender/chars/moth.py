"""Hearth moth, chibi style (see STYLE.md): a round fluffy moth hovering at knee height. A fuzzy ball of a body with a
big fluffy ruff, a round head with huge glossy dark eyes and a tiny smile, two big feathery antennae, soft rounded
wings with a scalloped tan edge and an eye-spot on each forewing. Back: a fluffy tail tuft on the abdomen.
Light, neutral cream: the game tints it. Tiny (r 6): shapes kept bold and simple.

Frames
  fly0-3     wing beats: wings up, level, down, level; the body bobs against the stroke. Loop them for both idle and
             moving (STATES idle -> fly0, WALK = fly0-3).
  hit        wince: >_< eyes, wings crumpled, knocked back and tipped.

Anchors
  body    centre of the fluffy body (thorax).

It hovers (body centre about 12 px above the feet point); the game may add its own bob and flutter on top.
"""
import math
from lib import *

SPAN = 36
SPEC = dict(id='moth', span=SPAN, density=2.2, look='toon', samples=48)

FRAMES = [(f'fly{i}', dict(fly=i / 4)) for i in range(4)]
FRAMES += [('hit', dict(fly=0.2, hit=1.0, face='hit'))]

STATES = {'idle': 'fly0'}
WALK = [f'fly{i}' for i in range(4)]

FUZZ = '#f4ecdc'; FLUFF = '#fffaf0'; WING = '#fbf4e6'; EDGE = '#d8c2a2'; SPOT = '#b49c86'; SPOT_C = '#5e4c52'
EYE = '#2a2230'; LEG = '#c8b49c'
HOVER = 1.2
HEAD_C, HEAD_R = (0, -0.44, 0.16), (0.37, 0.32, 0.34)


def _fore():
    """Forewing outline, x outwards from the root, z forwards: a rounded triangle with its tip out and a little forward."""
    t = np.linspace(0, math.tau, 48, endpoint=False)
    p = np.stack([0.58 + 0.56 * np.cos(t), 0.06 + 0.3 * np.sin(t)], -1)
    c, s = math.cos(0.22), math.sin(0.22)
    p = np.stack([0.58 + (p[:, 0] - 0.58) * c - (p[:, 1] - 0.06) * s, 0.06 + (p[:, 0] - 0.58) * s + (p[:, 1] - 0.06) * c], -1)
    k = np.clip(p[:, 0] / 0.45, 0.35, 1.0)                     # narrow towards the root
    p[:, 1] = 0.04 + (p[:, 1] - 0.04) * k
    return p


def _hind():
    t = np.linspace(0, math.tau, 40, endpoint=False)
    p = np.stack([0.4 + 0.4 * np.cos(t), -0.2 + 0.26 * np.sin(t)], -1)
    c, s = math.cos(-0.5), math.sin(-0.5)
    p = np.stack([0.4 + (p[:, 0] - 0.4) * c - (p[:, 1] + 0.2) * s, -0.2 + (p[:, 0] - 0.4) * s + (p[:, 1] + 0.2) * c], -1)
    k = np.clip(p[:, 0] / 0.35, 0.35, 1.0)
    p[:, 1] = -0.06 + (p[:, 1] + 0.06) * k
    return p


def _inset(p, k, dx=0.0):
    c = p.mean(0)
    return c + (p - c) * k + np.array([dx, 0])


def _scallop(p, n=7, amt=0.03):
    """Soft scallops along the outer edge of a wing outline."""
    c = p.mean(0)
    a = np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0])
    d = p - c
    w = np.clip(p[:, 0] / p[:, 0].max(), 0, 1) ** 2
    return c + d * (1 + amt * w * np.abs(np.sin(a * n)))[:, None]


def _wing(parent, side, flap, sweep, mats):
    wing_m, edge_m, spot_m, spotc_m = mats
    w = node('wing', parent, (side * 0.18, -0.02, 0.06), (math.pi / 2 + 0.24, -side * flap, side * sweep))
    sx = np.array([side, 1.0])
    for outline, z0 in ((_hind(), -0.012), (_fore(), 0.0)):
        o = _scallop(outline)
        sub = node('w', w, (0, z0, 0))
        plate(edge_m, o * sx, 0.03, parent=sub, name='wing_edge')
        plate(wing_m, _inset(o, 0.8, -0.03) * sx, 0.042, parent=sub, name='wing')
    # an eye-spot on each forewing, both faces
    for k, m, th in ((0.15, spot_m, 0.05), (0.075, spotc_m, 0.058)):
        plate(m, ellipse(side * 0.66, 0.08, k, k * 0.9, 24), th, parent=w, name='spot')
    plate(mat(FLUFF, 0.4, tex=0, ground=0), ellipse(side * 0.63, 0.11, 0.03, 0.03, 16), 0.064, parent=w, name='spot_shine')


def _antenna(parent, side, droop, m):
    """A feathery antenna: a curved stalk with a comb of little barbs, longest in the middle."""
    pts = np.array([(side * 0.08, -0.08, 0.22), (side * 0.2, -0.2, 0.5), (side * (0.38 + droop * 0.1), -0.12, 0.72 - droop * 0.2),
                    (side * (0.56 + droop * 0.2), 0.04 + droop * 0.1, 0.78 - droop * 0.4)]) + np.array([0, 0, 0.06])
    tube(m, pts, [0.03, 0.028, 0.024, 0.02], parent=parent, segs=8, res=4)
    S = spline(pts, 8)
    n = len(S)
    for i in range(2, n - 1, 2):
        u = i / (n - 1)
        L = 0.16 * math.sin(math.pi * min(1.0, u * 1.05)) ** 0.7
        if L < 0.04:
            continue
        t = S[min(i + 1, n - 1)] - S[i - 1]; t /= np.linalg.norm(t)
        out = np.cross(t, np.array([0.0, 1.0, 0.0])); out /= np.linalg.norm(out) + 1e-9
        for sgn in (-1, 1):
            tip = S[i] + (out * sgn * 0.85 + t * 0.5) * L
            limb(m, tuple(S[i]), tuple(tip), 0.022, 0.014, parent=parent)


def build(root, p):
    ph = p.get('fly', 0.0) * math.tau; hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    flap = 0.15 + 0.55 * math.cos(ph)
    bob = -0.08 * math.cos(ph)                                     # body rises on the downstroke
    fuzz = mat(FUZZ, 0.75, emit=FUZZ, estr=0.14, sheen=0.7, tex=0.12, ground=0.05)
    fluff = mat(FLUFF, 0.8, emit=FLUFF, estr=0.14, sheen=0.8, tex=0.08, ground=0)
    mats = (mat(WING, 0.55, emit=WING, estr=0.12, sheen=0.5, tex=0.05, ground=0), mat(EDGE, 0.6, emit=EDGE, estr=0.08, sheen=0.3, tex=0.05, ground=0),
            mat(SPOT, 0.6, tex=0, ground=0), mat(SPOT_C, 0.5, spec=0.3, tex=0, ground=0))

    g = node('g', root, (0, hit * 0.16, HOVER + bob + hit * 0.05), (0, 0, 0))
    body = node('body', g, (0, 0, 0), (-0.22 - hit * 0.3, hit * 0.35, 0))

    # wings: forewing over hindwing; the hit crumples them out of step
    for side in (-1, 1):
        f = flap if not hit else (0.95 if side < 0 else 0.4)
        _wing(body, side, f, 0.12 + 0.1 * math.sin(ph) + hit * 0.2 * side, mats)

    # fuzzy thorax, fluffy ruff, fuzzy abdomen with bands and a tail tuft (back detail)
    ball(fuzz, (0.3, 0.3, 0.3), parent=body, segs=28, subsurf=1)
    for i in range(12):
        a = i / 12 * math.tau
        r = 0.25 + 0.03 * (i % 2)
        ball(fluff, 0.13 - 0.02 * (i % 2), parent=body, loc=(r * math.cos(a), -0.2, 0.04 + r * 0.95 * math.sin(a)), segs=16)
    ab = node('abdomen', body, (0, 0.34, -0.1), (0.45 + 0.06 * math.sin(ph) - hit * 0.2, 0, 0))
    ball(fuzz, (0.24, 0.38, 0.24), parent=ab, loc=(0, 0.12, 0), segs=24, subsurf=1)
    for yy, rr in ((0.02, 0.22), (0.2, 0.19)):
        torus(fluff, rr, 0.05, parent=ab, loc=(0, yy, 0), rot=(math.pi / 2, 0, 0), segs=20, msegs=8)
    for k in (-1, 0, 1):
        spike(fluff, (k * 0.05, 0.42, 0.02), (k * 0.12, 0.62, 0.08 - abs(k) * 0.04), 0.07, parent=ab, bend=(0, 0, 0.04))
    # little dangling legs
    for side in (-1, 1):
        for yy in (-0.06, 0.12):
            limb(mat(LEG, 0.6, tex=0, ground=0), (side * 0.14, yy, -0.24), (side * 0.2, yy - 0.04, -0.42 + 0.03 * math.sin(ph)), 0.045, 0.035, parent=body)

    # the round head
    head = node('head', body, HEAD_C, (-0.18 + 0.04 * math.sin(ph) + hit * 0.25, 0, hit * 0.15))
    ball(fuzz, HEAD_R, parent=head, segs=28, subsurf=1)
    am = mat(FUZZ, 0.6, sheen=0.4, tex=0, ground=0)
    for side in (-1, 1):
        _antenna(head, side, 0.2 + hit * 1.0 + 0.08 * math.sin(ph + 1), am)

    f = Face(head, (0, 0, 0), HEAD_R)
    for side in (-1, 1):
        x = side * 0.15
        if mood == 'hit':
            f.closed(x, 0.03, 0.1, 0.11, '>' if side < 0 else '<', width=0.045)
        else:
            f.shape(ellipse(x, 0.04, 0.12, 0.14), f.ink, 'eye_ink')
            f.shape(ellipse(x, 0.04, 0.104, 0.124), flat(EYE, 0.5, spec=0.2), 'eye')
            f.shape(ellipse(x - side * 0.04, 0.1, 0.034, 0.038), glow('#ffffff', 2.5), 'shine')
            f.shape(ellipse(x + side * 0.035, -0.03, 0.016, 0.016), glow('#ffffff', 2.0), 'shine2')
    f.mouth(0, -0.15, 0.06, 0.035, kind='o' if mood == 'hit' else 'cat', tongue=False)
    f.blush(-0.24, -0.11, 0.055, 0.032, color='#ffb4b0'); f.blush(0.24, -0.11, 0.055, 0.032, color='#ffb4b0')
    anchor('body', body, (0, 0, 0))
