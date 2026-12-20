"""Shade, chibi style (see STYLE.md): Wick's shadow. A little candle-kin of black wax in a black hood whose top twists
up into a flame of three tongues, a dark void of a face with hollow glowing white eyes and
a mean toothy grin, mitten hands and a tattered capelet; below the waist it trails away into a curling wisp, floating.
A white wick stands at the tip of the hood. Moonlight-white rims instead of the usual warm gold.
Back: a white crescent sigil painted on the back of the hood.

Frames
  idle       hovering, arms loose, mean little grin.
  walk0-3    drifting: bobbing, the wisp tail swaying, arms swinging.
  windup     leaning back, the throwing arm hauled back holding a glowing white crescent, scheming squint.
  attack     the throw: lunging forward, throwing arm flung out, the crescent gone, shouting.
  blink      dissolving: stretched thin and breaking up into wisps from the bottom up, eyes shut.
  hit        wince: >_< eyes (white ink), squashed, knocked back.

Anchors
  hand    the throwing hand (the character's right, -X); the crescent is held here in 'windup'.
  eyes    between the eyes.
  flame   top of the white wick.
"""
import math
from lib import *
from lib import _below

SPEC = dict(id='shade', span=56, density=2.2, look='toon', samples=48, scene=dict(rim='#d6d0ff', rim_strength=5.0))

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(lean=-0.22, arm='back', face='scheme')),
           ('attack', dict(lean=0.3, arm='throw', trail=0.6, face='shout')),
           ('blink', dict(blink=1.0, face='blink')),
           ('hit', dict(hit=1.0, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'blink': 'blink'}
WALK = [f'walk{i}' for i in range(4)]

HOOD = '#362c4e'; ROBE = '#2e2844'; CAPE = '#3c3258'; VOID = '#16121f'; HAND = '#463c62'; LIP = '#5e4c8a'
WHITE = '#f4f2ff'; INNER = '#140c20'
S = 0.7                                       # the model is built at Wick's scale, then shrunk
FLOAT = 0.55
HEAD_Z = 3.0
HOOD_P = [(0.5, -1.18), (1.02, -0.98), (1.36, -0.52), (1.45, 0.0), (1.38, 0.42), (1.16, 0.82), (0.82, 1.12), (0.5, 1.38),
          (0.3, 1.6), (0.17, 1.84), (0.08, 2.08), (0.02, 2.22)]
HOOD_SQ = 0.92
CUT_C, CUT_R = (0, -1.0, -0.12), (1.1, 0.95, 0.98)
FACE_C, FACE_R = (0, -0.42, -0.13), (1.04, 0.84, 0.94)


def _bend(z):
    """The hood's tip flickers like a flame: it leans back, then curls forwards at the very top."""
    t = max(0.0, z - 0.6) / 1.62
    return 0.5 * t * t - 0.9 * max(0.0, t - 0.55) ** 2


def _hood_r(z):
    return float(np.interp(z, [q[1] for q in HOOD_P], [q[0] for q in HOOD_P]))


def _rim(n=56):
    """The edge of the face opening: where the cutter ellipsoid meets the front of the hood (as in wick.py)."""
    pts = []
    for t in np.linspace(0, math.tau, n, endpoint=False):
        def f(rho):
            x, z = rho * math.cos(t), CUT_C[2] + rho * math.sin(t)
            y = -HOOD_SQ * math.sqrt(max(_hood_r(z) ** 2 - x * x, 0)) + _bend(z)
            return (x / CUT_R[0]) ** 2 + ((y - CUT_C[1]) / CUT_R[1]) ** 2 + ((z - CUT_C[2]) / CUT_R[2]) ** 2 - 1, (x, y, z)
        lo, hi = 0.0, 1.4
        for _ in range(40):
            mid = (lo + hi) / 2
            if f(mid)[0] < 0: lo = mid
            else: hi = mid
        pts.append(f(lo)[1])
    return pts + [pts[0]]


class _HoodBack(Face):
    """Decals on the back of the hood (as in wick.py): face (x, z) maps onto the hood's back (+Y) surface."""
    @staticmethod
    def _p(x, z):
        r = _hood_r(z)
        return np.array([x, HOOD_SQ * math.sqrt(max(r * r - x * x, 1e-6)) + _bend(z), z])

    def at(self, x, z, d=0.0):
        e = 1e-3
        n = np.cross(self._p(x + e, z) - self._p(x - e, z), self._p(x, z + e) - self._p(x, z - e))
        n /= np.linalg.norm(n)
        if n[1] < 0: n = -n
        return self._p(x, z) + n * d


def _crescent(r=0.5, k=0.62, off=0.36, n=24):
    """Outline of a crescent moon (x, z): the outer circle minus an offset inner one."""
    a0 = math.acos(max(-1.0, min(1.0, (off * off + r * r - (r * k) ** 2) / (2 * off * r))))
    outer = [(r * math.cos(a), r * math.sin(a)) for a in np.linspace(a0, math.tau - a0, n)]
    b0 = math.atan2(r * math.sin(a0), r * math.cos(a0) - off)
    inner = [(off + r * k * math.cos(a), r * k * math.sin(a)) for a in np.linspace(math.tau - b0, b0, n)]
    return outer + inner[1:-1]


def _eye(f, x, z, w, h, lid, tilt, glow_m):
    """A hollow glowing eye: an ink-rimmed white oval, its top clipped by the lid line."""
    inward = 1.0 if x < 0 else -1.0
    slope = -tilt * inward; top = (x, z + h * (1 - 2 * lid))
    f.shape(_below(ellipse(x, z, w + 0.05, h + 0.06), (top[0], top[1] + 0.06), slope), f.ink, 'eye_ink')
    f.shape(_below(ellipse(x, z, w, h), top, slope), glow_m, 'eye')
    f.shape(_below(ellipse(x, z - h * 0.35, w * 0.6, h * 0.4), top, slope), glow('#c8c0ff', 0.6), 'eye_low')


def build(root, p):
    walk = p.get('walk'); lean = p.get('lean', 0.0); arm = p.get('arm'); trail = p.get('trail', 0.0)
    blink = p.get('blink', 0.0); hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    bob = math.sin(ph) * 0.12 * amp + hit * 0.14
    lean = lean + 0.1 * amp - hit * 0.2
    hood = mat(HOOD, 0.5, sheen=0.4, tex=0.12, ground=0); robe = mat(ROBE, 0.55, sheen=0.4, tex=0.12, ground=0)
    cape = mat(CAPE, 0.55, sheen=0.4, tex=0.12, ground=0); hand_m = mat(HAND, 0.45, spec=0.4, tex=0, ground=0)
    void = mat(VOID, 0.6, spec=0.1, tex=0, ground=0); lip = mat(LIP, 0.5, sheen=0.4, tex=0, ground=0)
    white = glow(WHITE, 1.6, base=WHITE)

    g = node('g', root, (0, 0, 0), (0, 0, 0), S)
    st = (1 - 0.16 * blink + 0.09 * hit, 1 - 0.16 * blink + 0.09 * hit, 1 + 0.08 * blink - 0.13 * hit)
    hips = node('hips', g, (0, hit * 0.12 + trail * 0.1, FLOAT + bob + blink * 0.12), (lean, 0, hit * 0.08), st)

    # the robe: a round little body trailing away into a curling wisp
    sway = math.sin(ph + 1.0) * 0.25 * amp
    def tail(x, y, z, a, i):
        k = max(0.0, 0.9 - z) / 1.1
        return (x + sway * k * k, y + (0.55 + trail * 0.6 - lean * 0.6) * k * k, z)
    prof = [(0.02, -0.25), (0.16, -0.08), (0.42, 0.22), (0.72, 0.55), (0.96, 0.9), (1.02, 1.2), (0.9, 1.58), (0.66, 1.9), (0.36, 2.1)]
    if blink: prof = [(0.02, 0.55), (0.3, 0.7), (0.72, 0.9), (0.96, 1.1)] + prof[5:]
    lathe(robe, prof, parent=hips, squash=(1, 0.92), segs=32, deform=tail, subsurf=1)
    # a tattered capelet over the shoulders
    def cape_fn(u, v):
        th = (u - 0.5) * 2 * 2.3
        r = 1.04 + 0.22 * v
        rag = 0.12 * v * (0.5 + 0.5 * math.cos(u * math.pi * 9))
        return (r * math.sin(th), r * math.cos(th) * 0.94 + 0.1 * v + trail * 0.3 * v * v, 1.98 - v * 0.62 + rag + trail * 0.15 * v)
    surface(cape, cape_fn, 15, 6, thickness=0.06, parent=hips, subsurf=1)
    lathe(cape, [(1.06, 1.42), (1.04, 1.6), (0.86, 1.88), (0.5, 2.08), (0.3, 2.18)], parent=hips, squash=(1, 0.94), subsurf=1)

    # arms and mitten hands
    for side in (-1, 1):
        s = math.sin(ph + (math.pi if side < 0 else 0)) * amp
        hand = (side * 1.15, -s * 0.45 - 0.1, 1.0 + abs(s) * 0.1)
        if arm == 'back' and side < 0: hand = (-1.55, 0.45, 2.45)
        if arm == 'back' and side > 0: hand = (1.2, -0.45, 1.5)
        if arm == 'throw' and side < 0: hand = (-1.45, -1.15, 2.15)
        if arm == 'throw' and side > 0: hand = (1.15, 0.55, 1.25)
        if hit: hand = (side * 1.35, -0.1, 2.1)
        if blink: hand = (side * 1.3, 0.05, 1.55 + 0.15 * side)
        limb(robe, (side * 0.8, 0, 1.62), hand, 0.22, 0.2, parent=hips)
        if blink:                                                           # hands already gone to smoke
            for k in range(3):
                ball(hand_m, 0.16 - k * 0.04, parent=hips, loc=(hand[0] + side * (0.25 + k * 0.28), hand[1] + 0.05 * k, hand[2] + 0.12 + k * 0.2))
        else:
            ball(hand_m, 0.3, parent=hips, loc=hand, subsurf=1)
        if side < 0: anchor('hand', hips, hand)
        if side < 0 and arm == 'throw':                                         # a white swoosh where the crescent left the hand
            sw = [(-1.5 + 0.9 * math.cos(t), -0.25 - 0.9 * math.sin(t), 2.3 + 0.35 * math.sin(t)) for t in np.linspace(-1.3, 1.0, 9)]
            tube(glow(WHITE, 0.9, base=WHITE), sw, list(np.interp(np.linspace(0, 1, 9), [0, 0.7, 1], [0.02, 0.11, 0.04])), parent=hips, segs=8, res=2)
        if side < 0 and arm == 'back':                                          # a white crescent ready to throw
            cn = node('crescent', hips, (hand[0] - 0.2, hand[1] + 0.05, hand[2] + 0.5), (-0.2, 0, 0.7))
            plate(glow(WHITE, 1.0, base=WHITE), _crescent(0.62, 0.8, 0.34), 0.12, parent=cn, bevel=0.03)
    if blink:                                                                   # breaking up into wisps from the bottom
        for k, (x, y, z, r) in enumerate(((-0.95, 0.2, 0.75, 0.24), (0.9, -0.2, 0.65, 0.22), (0.25, -0.75, 0.45, 0.18), (-0.45, -0.6, 0.2, 0.16),
                                         (0.6, 0.55, 0.3, 0.15), (-0.2, 0.7, 0.05, 0.13), (1.25, 0.2, 1.3, 0.12), (-1.3, -0.1, 1.45, 0.1))):
            tube(robe, [(x, y, z), (x * 1.08 + 0.06, y, z + r * 1.5), (x * 1.12 - 0.04, y + 0.04, z + r * 2.6)], [r, r * 0.7, 0.02], parent=hips, segs=12)

    # the head: a big hood whose tip burns up into a flame, a void face peeking out
    head = node('head', hips, (0, -0.06 - lean * 0.2, HEAD_Z), (-lean * 0.55 + hit * 0.12, 0, hit * 0.12))
    def flame(x, y, z, a, i):                                   # three tongues twisting up into the tip
        t = min(1.0, max(0.0, z - 0.75) / 1.0)
        k = 1 + 0.2 * t * math.cos(3 * (a - z * 1.3))
        return (x * k, y * k + _bend(z), z)
    h = lathe(hood, HOOD_P, parent=head, segs=48, squash=(1, HOOD_SQ), deform=flame)
    cut(h, ball(None, CUT_R, parent=head, loc=CUT_C, segs=32))
    tube(lip, _rim(), 0.12, parent=head, res=1, segs=12)
    tip = (0, _bend(2.22), 2.22)
    tube(white, [(tip[0], tip[1], tip[2] - 0.08), (tip[0] + 0.03, tip[1] - 0.02, tip[2] + 0.12), (tip[0] - 0.02, tip[1] - 0.05, tip[2] + 0.3)],
         [0.06, 0.05, 0.04], parent=head, segs=10)
    anchor('flame', head, (tip[0] - 0.02, tip[1] - 0.05, tip[2] + 0.36))
    # back detail: a white crescent sigil on the back of the hood
    hb = _HoodBack(head)
    sig = glow(WHITE, 0.6, base=WHITE)
    arc = [(0.04 + 0.3 * math.cos(t + 0.5), 0.3 + 0.3 * math.sin(t + 0.5)) for t in np.linspace(math.radians(95), math.radians(265), 9)]
    hb.stroke(arc, 0.2, sig, 'sigil', taper=(0.15, 0.8, 1.0, 0.8, 0.15))
    hb.shape(ellipse(0.22, 0.42, 0.05, 0.05), sig, 'star')

    ball(void, FACE_R, parent=head, loc=FACE_C, segs=32)
    f = Face(head, FACE_C, FACE_R)
    eye_m = glow(WHITE, 1.2, base=WHITE)
    pale = flat('#e8e4ff', 0.6, spec=0.05, emit=0.6)
    for side in (-1, 1):
        x = side * 0.38
        if mood == 'hit':
            f.ink, keep = pale, f.ink
            f.closed(x, 0.0, 0.2, 0.22, '>' if side < 0 else '<', width=0.09)
            f.ink = keep
        elif mood == 'blink':
            f.ink, keep = pale, f.ink
            f.closed(x, -0.02, 0.22, 0.16, 'u', width=0.08)
            f.ink = keep
        else:
            lid, tilt = dict(idle=(0.12, 0.45), scheme=(0.3, 0.6), shout=(0.04, 0.5))[mood]
            _eye(f, x, 0.0, 0.25, 0.31, lid, tilt, eye_m)
    anchor('eyes', head, tuple(f.at(0, 0.0, 0.05)))
    if mood == 'idle': f.mouth(0, -0.42, 0.26, 0.13, 'open', fangs=2, teeth=True, tongue=False, curve=0.85, inside=INNER)
    elif mood == 'scheme': f.mouth(0, -0.42, 0.3, 0.11, 'open', fangs=2, teeth=True, tongue=False, curve=0.95, inside=INNER)
    elif mood == 'shout': f.mouth(0, -0.4, 0.2, 0.24, 'open', fangs=2, tongue=False, curve=0.35, inside=INNER)
    elif mood == 'hit':
        f.ink, keep = pale, f.ink
        f.mouth(0, -0.44, 0.17, 0.11, 'wavy', width=0.065)
        f.ink = keep
