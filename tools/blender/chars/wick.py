"""Wick, the player: a little hooded candle spirit, chibi style (see STYLE.md). A wax-pale face with big amber eyes peeks
out of a violet hood whose tip melts into a candle stub; the game draws the flame burning on it and the weapon in the hand.

Frames
  idle       standing ready, small brave smile.
  run0-5     bouncy run, arms pumping, cape streaming.
  dash       low forward lunge, gritted grin, cape flying.
  attack     weapon hand thrust forward, shouting.
  hit        (new) wince: >_< eyes, squashed body, recoiling backwards with the arms flung up.

Anchors
  flame   top of the candle wick on the hood tip, where the game's flame burns.
  hand    the weapon hand (the character's right, -X).
"""
import math
from lib import *

SPEC = dict(id='wick', span=64, density=2.6, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'run{i}', dict(run=i / 6, lean=0.2, cape=0.5)) for i in range(6)]
FRAMES += [('dash', dict(lean=0.45, cape=0.9, split=1.0, crouch=0.2, face='dash')),
           ('attack', dict(lean=0.3, cape=0.3, reach=1.0, split=0.5, face='shout')),
           ('hit', dict(hit=1.0, cape=0.25, face='hit'))]

HOOD = '#8034aa'; TUNIC = '#33408e'; CAPE = '#e23a43'; GOLD = '#f4c45a'; WAX = '#ffdcbc'; BOOT = '#4c2c46'
BROW = '#3c1c44'; LIP = '#9c58c8'; EMBER = '#ff9a3a'

HEAD_Z = 3.05                                  # head centre above the hips node
# the hood: a lathe that swells round the face and tapers into a tip curling backwards
HOOD_P = [(0.5, -1.18), (1.02, -0.98), (1.36, -0.52), (1.45, 0.0), (1.38, 0.42), (1.16, 0.82), (0.82, 1.14), (0.48, 1.42), (0.25, 1.64), (0.13, 1.78)]
HOOD_SQ = 0.92
CUT_C, CUT_R = (0, -1.0, -0.12), (1.1, 0.95, 0.98)
FACE_C, FACE_R = (0, -0.46, -0.13), (1.04, 0.84, 0.94)
TIP = (0, 0.62, 1.78)


def _bend(z):
    return 0.62 * (max(0.0, z - 0.55) / 1.23) ** 2


def _hood_r(z):
    return float(np.interp(z, [q[1] for q in HOOD_P], [q[0] for q in HOOD_P]))


def _rim(n=56):
    """The edge of the face opening: where the cutter ellipsoid meets the front of the hood."""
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
    """Decals painted on the back of the hood: face coordinates (x, z) map onto the hood's back (+Y) surface."""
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


def _patch(head):
    """A sewn-on patch on the back of the hood, so Wick has something to show when he runs away from the camera."""
    t = np.linspace(0, math.tau, 40, endpoint=False)
    def sq(a, b, k=0.62):                                   # a tilted, slightly lopsided rounded square
        c, s = np.cos(t), np.sin(t)
        x = a * np.sign(c) * np.abs(c) ** k; z = b * np.sign(s) * np.abs(s) ** k
        r = 0.22
        return np.stack([0.05 + x * math.cos(r) - z * math.sin(r), 0.22 + x * math.sin(r) + z * math.cos(r)], -1)
    f = _HoodBack(head)
    f.shape(sq(0.4, 0.35), flat('#4a1866', 0.7, spec=0.05), 'patch_rim')
    f.shape(sq(0.345, 0.3), mat('#64248e', 0.66, sheen=0.25, tex=0.15, ground=0.2), 'patch')
    loop = sq(0.28, 0.235)
    thread = flat('#ffe0a8', 0.5, spec=0.2, emit=0.1)
    for i in range(0, 40, 4):                              # running stitches round the edge
        f.stroke([loop[i], loop[(i + 2) % 40]], 0.045, thread, 'stitch', taper=(0.8, 1.0, 0.8), res=1)


def build(root, p):
    run = p.get('run'); lean = p.get('lean', 0.0); cape = p.get('cape', 0.0); hit = p.get('hit', 0.0)
    split = p.get('split', 0.0); crouch = p.get('crouch', 0.0); reach = p.get('reach', 0.0); mood = p.get('face', 'idle')
    ph = (run or 0) * math.tau
    amp = 1.0 if run is not None else 0.0
    bob = abs(math.sin(ph)) * 0.16 * amp - crouch * 0.4 + hit * 0.14         # the hit is a little hop backwards
    lean = lean - hit * 0.2
    hood = mat(HOOD, 0.62, sheen=0.25, tex=0.15, ground=0.2); tunic = mat(TUNIC, 0.7, sheen=0.3, tex=0.15, ground=0.3)
    red = mat(CAPE, 0.6, sheen=0.35, tex=0.15, ground=0.2); gold = mat(GOLD, 0.32, metal=0.75, tex=0, ground=0)
    wax = mat(WAX, 0.5, spec=0.3, emit=WAX, estr=0.22)   # a candle's skin glows a little from inside
    boot = mat(BOOT, 0.55, tex=0.1, ground=0.15)

    # big round boots on short stubby legs
    for side in (-1, 1):
        o = ph + (0 if side < 0 else math.pi)
        s = math.sin(o) * amp
        fy = -s * 0.6 + side * split * 0.62
        fz = max(0.0, math.cos(o)) * 0.4 * amp + 0.29 + hit * (0.14 if side > 0 else 0.08)
        fx = side * (0.44 + hit * 0.1)
        limb(tunic, (side * 0.36, 0, 0.85 + bob), (fx, fy * 0.6, fz + 0.18), 0.24, 0.22, parent=root)
        b = node('boot', root, (fx, fy - 0.08, fz), (-s * 0.25 - hit * 0.3 * (side > 0), 0, 0))
        ball(boot, (0.4, 0.54, 0.31), parent=b, subsurf=1)
        torus(gold, 0.27, 0.06, parent=b, loc=(0, 0.06, 0.2), scale=(1, 0.95, 1))

    sq = (1 + 0.09 * hit, 1 + 0.09 * hit, 1 - 0.13 * hit)
    hips = node('hips', root, (0, hit * 0.08, bob), (lean, 0, hit * 0.08), sq)
    # round little tunic, gold belt with an ember heart
    lathe(tunic, [(0.3, 0.58), (0.84, 0.63), (1.0, 0.86), (1.0, 1.2), (0.88, 1.58), (0.66, 1.9), (0.36, 2.1)], parent=hips, squash=(1, 0.92), subsurf=1)
    torus(gold, 1.0, 0.085, parent=hips, loc=(0, 0, 1.06), scale=(1, 0.92, 1))
    ball(glow(EMBER, 5), (0.17, 0.11, 0.19), parent=hips, loc=(0, -0.95, 1.06))
    torus(gold, 0.19, 0.04, parent=hips, loc=(0, -0.95, 1.06), rot=(math.pi / 2, 0, 0))
    # capelet over the shoulders with a clasp, and the cape down the back
    lathe(red, [(1.07, 1.4), (1.06, 1.58), (0.86, 1.88), (0.5, 2.1), (0.3, 2.2)], parent=hips, squash=(1, 0.94), subsurf=1)

    def cape_fn(u, v):              # a cloak round the back half, tucked under the capelet, flaring with soft folds
        th = (u - 0.5) * 2 * 1.45 * (1 - 0.45 * cape * v)        # as it lifts it opens out into a fan instead of a sack
        r = 1.0 + 0.26 * v + 0.05 * math.sin(u * math.pi * 6 + ph) * v
        y = r * math.cos(th) * 0.96 + cape * (0.35 * v + 1.1 * v * v)
        z = 1.62 - v * (1.18 - hit * 0.3) + cape * 0.75 * v * v + 0.04 * math.sin(u * 13 + ph * 2) * v * cape
        return (r * math.sin(th) + (u - 0.5) * cape * 1.0 * v, y, z)
    surface(red, cape_fn, 13, 9, thickness=0.07, parent=hips, subsurf=1)

    # short sleeves and big wax mitten hands
    for side in (-1, 1):
        s = math.sin(ph + (math.pi if side < 0 else 0)) * amp
        hand = (side * 1.12, -s * 0.55 - 0.05, 1.05 + abs(s) * 0.12)
        if reach: hand = (-0.55, -1.3, 1.65) if side < 0 else (1.05, 0.4, 1.15)
        if split and not reach: hand = (side * 1.0, 0.75, 1.3)
        if hit: hand = (side * 1.3, -0.15, 2.05)
        limb(tunic, (side * 0.8, 0, 1.6), hand, 0.22, 0.2, parent=hips)
        ball(wax, 0.3, parent=hips, loc=hand, subsurf=1)
        if side < 0: anchor('hand', hips, hand)

    # the head: a big hood with a candle-stub tip, a wax face peeking out
    head = node('head', hips, (0, -0.06 - lean * 0.2, HEAD_Z), (-lean * 0.55 + hit * 0.12, 0, hit * 0.12))
    h = lathe(hood, HOOD_P, parent=head, segs=40, squash=(1, HOOD_SQ), deform=lambda x, y, z, a, i: (x, y + _bend(z), z))
    cut(h, ball(None, CUT_R, parent=head, loc=CUT_C, segs=32))
    tube(mat(LIP, 0.6, sheen=0.3, tex=0, ground=0), _rim(), 0.12, parent=head, res=1, segs=12)            # rolled lip of the hood
    # the hood tip melts into a little candle stub with a wick
    lathe(wax, [(0.15, -0.12), (0.15, 0.12), (0.12, 0.19), (0.02, 0.21)], parent=head, loc=TIP, segs=16)
    ball(wax, (0.06, 0.06, 0.1), parent=head, loc=(TIP[0] + 0.12, TIP[1] - 0.05, TIP[2] + 0.02))      # a wax drip
    limb(mat('#2a1a1e', 0.8, tex=0, ground=0), (TIP[0], TIP[1], TIP[2] + 0.15), (TIP[0], TIP[1] + 0.02, TIP[2] + 0.31), 0.035, 0.025, parent=head)
    anchor('flame', head, (TIP[0], TIP[1] + 0.02, TIP[2] + 0.33))
    _patch(head)

    ball(wax, FACE_R, parent=head, loc=FACE_C, segs=32)
    f = Face(head, FACE_C, FACE_R)
    f.blush(-0.64, -0.27, 0.16, 0.09); f.blush(0.64, -0.27, 0.16, 0.09)
    iris = dict(iris='#e4661a', iris2='#ffc436', glowing=0.5, pupil='#2a0c1c', iris_size=0.86, pupil_size=0.56)
    for side in (-1, 1):
        x = side * 0.38
        if mood == 'hit':
            f.closed(x, 0.0, 0.2, 0.22, '>' if side < 0 else '<', width=0.08)
            f.brow(x, 0.4, 0.1, -0.35, 0.085, BROW, arch=0.0)
        else:
            lid, tilt, brow = dict(idle=(0.04, 0.1, 0.2), dash=(0.24, 0.35, 0.5), shout=(0.12, 0.4, 0.55))[mood]
            f.eye(x, -0.02, 0.25, 0.32, lid=lid, tilt=tilt, **iris)
            f.brow(x, 0.44, 0.1, brow, 0.085, BROW, arch=0.0)
    if mood == 'idle': f.mouth(0, -0.4, 0.15, 0.13, 'open', curve=0.45)
    elif mood == 'dash': f.mouth(0, -0.38, 0.19, 0.12, 'open', teeth=True, tongue=False, curve=0.5)
    elif mood == 'shout': f.mouth(0, -0.36, 0.17, 0.22, 'open', curve=0.3)
    else: f.mouth(0, -0.42, 0.15, 0.12, 'wavy', width=0.06)


STATES = {'idle': 'idle', 'dash': 'dash', 'attack': 'attack', 'special': 'attack', 'cast': 'attack'}
WALK = [f'run{i}' for i in range(6)]
