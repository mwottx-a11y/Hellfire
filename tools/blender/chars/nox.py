"""Nox, the Hunger Below the Flame (the final Guardian, the Lightless Throne), chibi style (see STYLE.md): the dark itself,
floating. A tall cloak of shadow, deep violet-black with violet-grey sheen and a few stars caught in it, whose ragged
hem is rimmed with pale light and frays into curling wisps above the floor; a ragged mantle; long thin arms with big
clawed hands; a deep hood holding a pale porcelain crescent-moon mask with its horns up (hollow glowing white eyes
under a scowl, a too-wide thin smile, a hairline crack, a violet Pierrot tear); behind the head an eclipse: a black disc
in a blazing gold ring, crowned with black thorny rays rimmed in gold. On its chest, hung from a gold clasp, a small
iron birdcage holding a golden flame: the First Flame.

From behind (the camera sees its back whenever the player is north of it): the eclipse corona (rimmed in gold on both
faces, the rays longest at the top so the back of the cloak stays visible), a big glowing white crescent sigil on the
back of the cloak among a few stars, and a long torn tail of cloak trailing behind and fraying into wisps.

The model floats (the lowest wisp tips stay a little above the floor); the game adds the bob.

Frames
  idle      hovering, hunched a little, long arms hanging with the claws half curled, scowling over the wide smile.
  windup    rearing back: both arms raised high behind the head, claws spread, the corona's rays lengthening, eyes
            narrowed, the smile widening.
  grasp     lunging forward, both arms reaching out towards the target, hands open wide.
  eclipse   arms wrapped round itself, hunched, the mask glowing white, the corona blazing at full size.
  crescent  one arm (its right, -X) swept across the body to the far side, the other flung back: the throw.
  recover   spent: sagging lower, head bowed, arms dangling, mask eyes half shut, corona dimmed with short rays.
  roar      phase change: arms flung wide and up, head back, the smile split open in a fanged howl, corona at full
            blaze, cloak flared.
  hit       wince: >_< eyes, squashed, recoiling backwards with the arms flung up.

Anchors
  face    the mask.
  cage    the First Flame inside the cage (the game draws the live flame here).
  handL   its left palm (+X).   handR   its right palm (-X).
  crown   top of the corona (the tip of the top ray).
  corona  centre of the eclipse disc (extra; for a back-view glow).
"""
import math
from lib import *
from lib import _finish, _kw
from mathutils import Matrix

SPEC = dict(id='nox', span=230, density=1.7, target_z=9.55, look='toon', samples=40,
            toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [(n, dict(pose=n)) for n in ('idle', 'windup', 'grasp', 'eclipse', 'crescent', 'recover', 'roar', 'hit')]
STATES = {'idle': 'idle', 'windup': 'windup', 'grasp': 'grasp', 'eclipse': 'eclipse', 'crescent': 'crescent', 'recover': 'recover', 'roar': 'roar'}
WALK = []

CLOAK = '#241e38'; CLOAK_L = '#3a3058'; LIMB = '#342a50'; HAND = '#40365e'; VOID = '#150f26'; CLAW = '#ece6ff'
PORCELAIN = '#f4f0ff'; WHITE = '#f0f0ff'; GOLD = '#ffc850'; GOLD_B = '#e0a030'; THORN = '#16121e'; IRON = '#8a82aa'; FLAME = '#ffd060'
TEAR = '#8a5ad8'; RIM = '#c8c0ff'; INSIDE = '#16081c'
S = 2.22
V = Vector

# per pose: hover, lean, twist, head pitch, head roll, corona power, cloak flare, mask glow, mood,
#           left hand (wrist, finger dir, back-of-hand dir, curl, spread), right hand (same)
POSES = {
    'idle':     dict(hover=0.62, lean=0.08, pitch=0.12, power=0.0, mood='idle',
                     L=((1.55, -0.55, 1.75), (0.15, -0.35, -1), (1, 0.3, 0.1), 0.55, 0.6), R=None),
    'windup':   dict(hover=0.78, lean=-0.2, pitch=-0.25, power=0.55, mood='windup', flare=0.25,
                     L=((1.55, 0.35, 5.15), (0.25, 0.4, 1), (0.4, 1, -0.2), 0.75, 1.0), R=None),
    'grasp':    dict(hover=0.7, lean=0.32, pitch=0.05, power=0.3, mood='grasp', flare=-0.2,
                     L=((0.95, -2.2, 2.95), (0.1, -1, 0.05), (0.1, 0.1, 1), 0.15, 1.0), R=None),
    'eclipse':  dict(hover=0.7, lean=0.12, pitch=0.25, power=1.4, mood='eclipse', glow=1.0,
                     L=((-0.85, -0.95, 3.15), (-0.6, 0.35, 0.55), (0.0, -1, 0.2), 0.65, 0.35), R=None),
    'crescent': dict(hover=0.7, lean=0.15, twist=0.45, pitch=0.0, power=0.6, mood='crescent', flare=0.15,
                     L=((1.95, 0.85, 3.55), (0.55, 0.65, 0.3), (0.2, -0.4, 1), 0.5, 0.9),
                     R=((1.05, -1.7, 2.4), (0.75, -0.5, -0.1), (0.15, 0.1, 1), 0.25, 0.9)),       # R in world space: swept across
    'recover':  dict(hover=0.42, lean=0.3, pitch=0.22, roll=0.15, power=-0.6, mood='tired',
                     L=((1.35, -0.7, 1.2), (0.05, -0.2, -1), (1, 0.2, 0.0), 0.3, 0.3), R=None),
    'roar':     dict(hover=0.85, lean=-0.18, pitch=-0.4, power=1.5, mood='roar', flare=0.5, glow=0.4,
                     L=((2.55, -0.3, 4.55), (0.7, -0.05, 0.7), (0.2, 1, -0.1), 0.55, 1.0), R=None),
    'hit':      dict(hover=0.8, lean=-0.25, pitch=-0.2, roll=0.1, power=0.15, mood='hit', hit=1.0, flare=0.2,
                     L=((1.85, 0.05, 4.3), (0.35, 0.2, 1), (1, 0.2, -0.2), 0.3, 0.8), R=None),
}

CLOAK_P = [(1.42, 0.0), (1.4, 0.3), (1.28, 0.85), (1.12, 1.5), (1.0, 2.1), (0.95, 2.6), (0.92, 2.95), (0.7, 3.28), (0.38, 3.45), (0.1, 3.52)]
HEAD_Z = 4.22
HOOD_P = [(0.62, -1.15), (1.12, -0.98), (1.36, -0.45), (1.4, 0.2), (1.24, 0.82), (0.95, 1.2), (0.6, 1.48), (0.32, 1.72), (0.13, 1.88), (0.04, 1.95)]
HEAD_S = 1.2                                     # the head node's scale: a big chibi head
HOOD_SQ = 0.94
CUT_C, CUT_R = (0, -1.0, -0.12), (1.06, 0.95, 1.08)
MASK_C, MASK_R = (0, -0.44, -0.12), (0.98, 0.84, 1.02)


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


def _cloak_r(z):
    return float(np.interp(z, [q[1] for q in CLOAK_P], [q[0] for q in CLOAK_P]))


def _tooth(a, n=11):
    """Ragged hem: 0 at the notches, 1 at the points (uneven, but left/right symmetric)."""
    t = (a / math.tau * n) % 1.0
    k = int(abs(math.cos(a)) * 3.7 + abs(math.sin(a * 2)) * 2.1) % 3
    return (1 - abs(2 * t - 1)) ** 1.6 * (0.7 + 0.3 * k / 2)


def _hood_droop(z):
    k = max(0.0, z - 0.4)
    return 0.42 * k * k


def _hood_r(z):
    return float(np.interp(z, [q[1] for q in HOOD_P], [q[0] for q in HOOD_P]))


def _hood_rim(n=56):
    """The edge of the hood's face opening (like wick's): where the cutter ellipsoid meets the front of the hood."""
    pts = []
    for t in np.linspace(0, math.tau, n, endpoint=False):
        def f(rho):
            x, z = rho * math.cos(t), CUT_C[2] + rho * math.sin(t)
            y = -HOOD_SQ * math.sqrt(max(_hood_r(z) ** 2 - x * x, 0)) + _hood_droop(z)
            return (x / CUT_R[0]) ** 2 + ((y - CUT_C[1]) / CUT_R[1]) ** 2 + ((z - CUT_C[2]) / CUT_R[2]) ** 2 - 1, (x, y, z)
        lo, hi = 0.0, 1.5
        for _ in range(40):
            mid = (lo + hi) / 2
            if f(mid)[0] < 0: lo = mid
            else: hi = mid
        pts.append(f(lo)[1])
    return pts + [pts[0]]


class _CloakFace(Face):
    """Decals on the cloak lathe: face point (x, z) is x across and z up the front (side=-1) or the back (side=+1)
    of the cloak; on the back +x is the model's -X (as seen from behind)."""
    def __init__(self, parent, side, sweep=0.0, ink=INK):
        super().__init__(parent, (0, 0, 0), 1.0, ink)
        self.side = side; self.sweep = sweep; self.d = 0.012

    def _p(self, x, z):
        r = _cloak_r(z) * (1 + 0.035 * max(0.0, 1.6 - z))
        xx = -x if self.side > 0 else x
        xx = max(-r * 0.97, min(r * 0.97, xx))
        y = self.side * 0.94 * math.sqrt(max(r * r - xx * xx, 1e-6))
        k = max(0.0, 1 - z / 1.3)
        return np.array([xx, y + self.sweep * k * k * 0.8, z])

    def at(self, x, z, d=0.0):
        e = 1e-3
        n = np.cross(self._p(x + e, z) - self._p(x - e, z), self._p(x, z + e) - self._p(x, z - e))
        n /= np.linalg.norm(n)
        p = self._p(x, z)
        if n[1] * self.side < 0: n = -n
        return p + n * d


def _star(cx, cz, r, k=0.38, rot=0.0):
    pts = []
    for i in range(8):
        a = rot + i * math.pi / 4
        rr = r if i % 2 == 0 else r * k
        pts.append((cx + rr * math.sin(a), cz + rr * math.cos(a)))
    return np.array(pts)


def _crescent(f, outer, inner, n=40, m=4, d=0.08, thick=0.06, material=None, name='mask'):
    """A solid crescent mask on Face f's ellipsoid: the part of ellipse `outer` (cx, cz, a, b) outside circle `inner`
    (cx, cz, r); built as a strip from horn to horn, projected onto the surface, lifted d and given thickness."""
    ox, oz, oa, ob = outer; ix, iz, ir = inner
    # horn tips: where the two curves meet (on the right side), by bisection on the outer ellipse's angle
    def gap(th):
        x, z = ox + oa * math.cos(th), oz + ob * math.sin(th)
        return math.hypot(x - ix, z - iz) - ir
    lo, hi = -math.pi / 2, math.pi / 2
    for _ in range(50):
        mid = (lo + hi) / 2
        if gap(mid) > 0: lo = mid
        else: hi = mid
    th_r = lo
    hx, hz = ox + oa * math.cos(th_r), oz + ob * math.sin(th_r)
    ph_r = math.atan2(hz - iz, hx - ix); ph_l = math.pi - ph_r
    sweep_o = math.pi + 2 * th_r                    # clockwise from the right horn round the bottom to the left horn
    sweep_i = ph_r - (ph_l - math.tau)
    bm = bmesh.new()
    rows = []
    for i in range(n + 1):
        t = 0.004 + 0.992 * i / n
        th = th_r - t * sweep_o; ph = ph_r - t * sweep_i
        po = np.array([ox + oa * math.cos(th), oz + ob * math.sin(th)])
        pi_ = np.array([ix + ir * math.cos(ph), iz + ir * math.sin(ph)])
        rows.append([bm.verts.new(tuple(f.at(*(pi_ + (po - pi_) * j / m), d))) for j in range(m + 1)])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(m):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    return _finish(name, bm, material, **_kw(dict(parent=f.parent, solidify=thick, subsurf=1)), weld=False)


def _hand(parent, wrist, fdir, back, curl, spread, M, side, scale=1.45):
    """A big clawed hand: palm at the wrist, four long fingers pointing along fdir (curling towards the palm, which faces
    away from `back`), a thumb on the inner side, and pale claws. Returns the palm centre."""
    z = V(fdir).normalized(); y = V(back); y = (y - z * y.dot(z)).normalized(); x = y.cross(z)
    Rm = Matrix((x, y, z)).transposed()
    hn = node('hand', parent, tuple(wrist), Rm.to_euler(), scale)
    ball(M['hand'], (0.27, 0.15, 0.27), parent=hn, loc=(0, 0, 0.2))
    for k in range(4):
        u = (k - 1.5) / 1.5
        base = V((u * 0.19, 0.02, 0.36))
        dirn = Matrix.Rotation(u * spread * 0.32, 3, 'Y') @ V((0, 0, 1))
        pts = [base]; p = base; d = dirn
        lens = (0.24, 0.2, 0.16) if abs(u) < 0.9 else (0.2, 0.17, 0.14)
        for j, l in enumerate(lens):
            ax = V((1, 0, 0)) if abs(d.x) < 0.9 else V((0, 1, 0))
            ax = d.cross(V((0, 1, 0))).normalized() if d.cross(V((0, 1, 0))).length > 1e-3 else ax
            d = Matrix.Rotation(-curl * 0.62, 3, ax) @ d
            p = p + d * l; pts.append(p)
        tube(M['hand'], [tuple(q) for q in pts], [0.075, 0.065, 0.055, 0.045], parent=hn, segs=8, res=3)
        spike(M['claw'], tuple(pts[-1] - d * 0.02), tuple(pts[-1] + d * 0.2 + V((0, -0.05, 0)) * curl), 0.05, parent=hn)
    # thumb on the inner side
    ts = -side
    tb = V((ts * 0.22, -0.04, 0.12)); td = V((ts * 0.75, -0.35, 0.55)).normalized()
    t1 = tb + td * 0.2; t2 = t1 + (Matrix.Rotation(-ts * curl * 0.5, 3, 'Z') @ td) * 0.17
    tube(M['hand'], [tuple(tb), tuple(t1), tuple(t2)], [0.08, 0.065, 0.05], parent=hn, segs=8)
    spike(M['claw'], tuple(t2), tuple(t2 + (t2 - t1).normalized() * 0.16), 0.045, parent=hn)
    return V(wrist) + Rm @ V((0, -0.12, 0.26)) * scale


def _cage(parent, loc, M, glow_k):
    """A small iron birdcage with a golden flame inside, hung from a ring on top."""
    c = node('cage', parent, loc, (0, 0, 0), 1.25)
    torus(M['iron'], 0.34, 0.045, parent=c, loc=(0, 0, 0), segs=28, msegs=8)
    lathe(M['iron'], [(0.001, -0.06), (0.36, -0.06), (0.36, 0.0), (0.001, 0.0)], parent=c, segs=24)
    torus(M['gold'], 0.36, 0.03, parent=c, loc=(0, 0, -0.03), segs=28, msegs=6)
    for i in range(10):
        a = i / 10 * math.tau
        pts = [(math.cos(a) * 0.34, math.sin(a) * 0.34, 0.0), (math.cos(a) * 0.36, math.sin(a) * 0.36, 0.3),
               (math.cos(a) * 0.26, math.sin(a) * 0.26, 0.58), (math.cos(a) * 0.06, math.sin(a) * 0.06, 0.74)]
        tube(M['iron'], pts, 0.024, parent=c, segs=6, res=4)
    torus(M['iron'], 0.33, 0.03, parent=c, loc=(0, 0, 0.32), segs=28, msegs=6)
    ball(M['gold'], 0.08, parent=c, loc=(0, 0, 0.76))
    torus(M['gold'], 0.09, 0.025, parent=c, loc=(0, 0, 0.88), rot=(math.pi / 2, 0, 0), segs=14, msegs=6)
    # the First Flame: a little teardrop of golden fire on a bright core
    lathe(glow(FLAME, 3.2 + glow_k * 1.5, base='#ffb030'), [(0.001, 0.08), (0.13, 0.16), (0.15, 0.24), (0.11, 0.36), (0.05, 0.48), (0.001, 0.56)], parent=c, segs=16)
    ball(glow('#fff6d8', 4.0 + glow_k * 2.0), 0.07, parent=c, loc=(0, 0, 0.22))
    return c


def _corona(parent, loc, power, M):
    """The eclipse: a black disc in a blazing gold ring, crowned with black thorny rays rimmed in gold on both faces
    (longest at the top, short at the bottom so the back of the cloak stays in view)."""
    co = node('corona', parent, loc, (0, 0, 0))
    k = max(0.0, power)
    dim = power < 0
    ring = glow(GOLD, 1.0 if dim else 2.6 + k * 1.2, base=GOLD_B)
    rimg = glow(GOLD, 0.8 if dim else 1.7 + k * 0.6, base=GOLD_B)
    R0 = 1.22
    disc = [(R0 * math.sin(a), R0 * math.cos(a)) for a in np.linspace(0, math.tau, 48, endpoint=False)]
    plate(M['thorn'], disc, 0.1, parent=co, rot=(0, 0, 0))
    torus(ring, R0 + 0.02, 0.075, parent=co, rot=(math.pi / 2, 0, 0), segs=56, msegs=8)
    torus(glow('#fff4d0', 1.2 if dim else 3.0 + k), R0 - 0.12, 0.025, parent=co, rot=(math.pi / 2, 0, 0), segs=48, msegs=6)
    ball(glow('#fffbe8', 2.0 if dim else 5.0), (0.11, 0.08, 0.11), parent=co, loc=(0, 0, R0 + 0.02))       # the diamond-ring bead
    n = 14
    tip_top = None
    for i in range(n):
        a = i / n * math.tau                                   # 0 = straight up
        up = 0.5 + 0.5 * math.cos(a)
        L = (0.25 + 1.05 * up ** 1.4) * (0.55 if dim else 1.0 + 0.28 * k) * (1.0 if i % 2 == 0 else 0.62)
        w = 0.2 if i % 2 == 0 else 0.15
        ca, sa = math.cos(a), math.sin(a)
        def P(r, off):                                         # polar point r out, off sideways
            return (sa * r + ca * off, ca * r - sa * off)
        b0 = R0 - 0.05
        thorn = [P(b0, -w), P(b0 + L * 0.35, -w * 0.62), P(b0 + L * 0.45, -w * 1.15), P(b0 + L * 0.52, -w * 0.45),
                 P(b0 + L, 0.0), P(b0 + L * 0.52, w * 0.45), P(b0 + L * 0.45, w * 1.15), P(b0 + L * 0.35, w * 0.62), P(b0, w)]
        rim = [P(b0 - 0.02, -w - 0.07), P(b0 + L * 0.35, -w * 0.62 - 0.07), P(b0 + L * 0.45, -w * 1.15 - 0.08), P(b0 + L * 0.52, -w * 0.45 - 0.06),
               P(b0 + L + 0.1, 0.0), P(b0 + L * 0.52, w * 0.45 + 0.06), P(b0 + L * 0.45, w * 1.15 + 0.08), P(b0 + L * 0.35, w * 0.62 + 0.07), P(b0 - 0.02, w + 0.07)]
        _star_plate(rimg, rim, 0.05, co, 0.0)
        for y in (-0.045, 0.045):
            _star_plate(M['thorn'], thorn, 0.035, co, y)
        if i == 0: tip_top = P(b0 + L + 0.1, 0.0)
    anchor('crown', co, (tip_top[0], 0, tip_top[1]))
    anchor('corona', co, (0, 0, 0))
    # the back of the disc is engraved like an astrolabe: gold rings, hour ticks and a white star at the centre
    eng = M['gold']; bk = 0.055
    for r in (0.95, 0.55):
        torus(eng, r, 0.022, parent=co, loc=(0, bk, 0), rot=(math.pi / 2, 0, 0), segs=48, msegs=5)
    for i in range(12):
        a = i / 12 * math.tau
        r0, r1 = (0.6, 0.9) if i % 3 else (0.3, 1.05)
        tube(eng, [(math.sin(a) * r0, bk, math.cos(a) * r0), (math.sin(a) * r1, bk, math.cos(a) * r1)], 0.02, parent=co, res=1, segs=5)
    st = _star(0, 0, 0.3, 0.3)
    _star_plate(glow(WHITE, 1.4 if dim else 2.4), np.vstack([st, st[:1]]), 0.02, co, bk + 0.01, centre=(0, 0))
    return co


def _star_plate(material, poly, thick, parent, y, centre=None):
    """A flat polygon (in the XZ plane) that is star-shaped round its base midpoint (or `centre`), fanned from there
    (plate() needs a convex outline to triangulate cleanly)."""
    poly = np.asarray(poly, float)
    c = (poly[0] + poly[-1]) / 2 if centre is None else np.array(centre, float)
    bm = bmesh.new()
    mid = bm.verts.new((c[0], 0, c[1]))
    vs = [bm.verts.new((x, 0, z)) for x, z in poly]
    for i in range(len(vs) - 1):
        bm.faces.new((mid, vs[i], vs[i + 1]))
    return _finish('thorn', bm, material, **_kw(dict(parent=parent, loc=(0, y, 0), smooth=False, solidify=thick)))


def _thrown_moon(g, palm, M):
    """The crescent frame's projectile: a glowing white crescent blade rimmed in gold, just flung from the right hand,
    with a pale streak of light behind it."""
    c = V(palm) + V((1.05, -0.8, 0.5))
    n = node('moon', g, tuple(c), (0.5, 0.3, -0.35), 1.35)
    outer = [(0.75 * math.cos(a), 0.75 * math.sin(a)) for a in np.linspace(math.radians(60), math.radians(300), 25)]
    cx, r = 0.3, math.hypot(0.375 - 0.3, 0.65)
    a0 = math.atan2(-0.65, 0.375 - cx); a1 = math.atan2(0.65, 0.375 - cx)
    inner = [(cx + r * math.cos(a), r * math.sin(a)) for a in np.linspace(a0 + math.tau, a1, 25)[1:-1]]
    if inner and inner[0][1] > 0: inner = inner[::-1]
    poly = outer + inner
    bm = bmesh.new()
    vs = [bm.verts.new((x, 0, z)) for x, z in poly]
    bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    _finish('moonblade', bm, glow(WHITE, 2.4, base='#e8e4ff'), **_kw(dict(parent=n, smooth=False, solidify=0.07)))
    tube(glow(GOLD, 2.2, base=GOLD_B), [(x, 0, z) for x, z in poly + [poly[0]]], 0.04, parent=n, res=1, segs=6, caps=False)
    # the streak it leaves, curving back to the hand
    for k, (off, rr) in enumerate((((0, 0, 0.18), 0.05), ((0, 0, -0.2), 0.035))):
        p0 = V(palm) + V((0.1, -0.1, 0.05)) + V(off) * 0.4
        p1 = (V(palm) + c) / 2 + V((-0.05, -0.25, 0.18)) + V(off)
        p2 = c + V((-0.55, 0.2, -0.05)) + V(off) * 0.9
        tube(glow(RIM, 1.6 - 0.4 * k, base='#b0a8f0'), [tuple(p0), tuple(p1), tuple(p2)], [rr * 0.15, rr * 0.7, rr], parent=g, segs=8)


def build(root, p):
    name = p['pose']
    P = dict(twist=0.0, roll=0.0, flare=0.0, glow=0.0, hit=0.0); P.update(POSES[name])
    hit = P['hit']; power = P['power']; mood = P['mood']; gl = P['glow']
    M = dict(cloak=mat(CLOAK, 0.6, sheen=0.55, tex=0.1, ground=0.15), cloak_l=mat(CLOAK_L, 0.55, sheen=0.6, tex=0.1, ground=0.1),
             limb=mat(LIMB, 0.5, sheen=0.8, tex=0.05, ground=0), hand=mat(HAND, 0.45, sheen=0.7, spec=0.5, tex=0, ground=0),
             claw=mat(CLAW, 0.3, spec=0.6, emit=CLAW, estr=0.25, tex=0, ground=0), gold=mat(GOLD, 0.3, metal=0.75, tex=0, ground=0),
             iron=mat(IRON, 0.35, metal=0.6, tex=0, ground=0), thorn=mat(THORN, 0.3, spec=0.7, coat=0.4, tex=0, ground=0),
             void=flat(VOID, 0.9, spec=0.0), rim=glow(RIM, 1.1, base='#9088d0'))

    g = node('g', root, (0, hit * 0.22, 0), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    body = node('body', g, (0, 0, P['hover']), (P['lean'], 0, P['twist'] * 0.6))
    Rb = Euler((P['lean'], 0, P['twist'] * 0.6)).to_matrix()
    Bw = lambda v: V((0, 0, P['hover'])) + Rb @ V(v)                      # body space -> g space
    sweep = {'roar': -0.3, 'grasp': 0.35, 'hit': -0.25, 'windup': -0.15}.get(name, 0.1)
    fl = P['flare']

    # ---- the cloak: a tall bell of shadow with soft folds, a ragged hem rimmed in pale light, and wisps -------------
    def hem(x, y, z, a, i):
        k = max(0.0, 1 - z / 1.3)
        fold = 1 + 0.045 * math.cos(a * 9) * k
        flare = (1 + fl * 0.25 * k) * fold
        dz = -0.42 * _tooth(a) * (i == 0) - 0.12 * _tooth(a) * (i == 1)
        q = V((x * flare, y * flare + sweep * k * k * 0.8, z + dz))
        gz = P['hover'] + (Rb @ q).z                                       # keep the hem clear of the floor when leaning
        if gz < 0.2: q.z += (0.2 - gz) / max(Rb[2][2], 0.5)
        return tuple(q)
    lathe(M['cloak'], CLOAK_P, parent=body, segs=66, squash=(1, 0.94), deform=hem, subsurf=1)
    hem_pts = []
    for a in np.linspace(0, math.tau, 133)[:-1]:
        x, y, z = math.cos(a) * CLOAK_P[0][0], math.sin(a) * CLOAK_P[0][0] * 0.94, CLOAK_P[0][1]
        hem_pts.append(hem(x, y, z, a, 0))
    tube(M['rim'], hem_pts + [hem_pts[0]], 0.035, parent=body, res=1, segs=6, caps=False)
    # wisps curling down from the lowest points of the hem
    n = 11
    for i in range(n):
        a = (i + 0.5) / n * math.tau
        x, y, z = hem(math.cos(a) * CLOAK_P[0][0], math.sin(a) * CLOAK_P[0][0] * 0.94, 0.0, a, 0)
        p0 = V((x, y, z + 0.08)); out = V((x, y / 0.94, 0)).normalized()
        L = 0.3 + 0.12 * ((i * 7) % 3)
        curl = V((-out.y, out.x, 0)) * (0.18 if i % 2 else -0.18)
        pts = [p0, p0 + out * 0.1 + V((0, 0, -L * 0.45)) + curl * 0.3, p0 + out * 0.22 + V((0, 0, -L * 0.8)) + curl, p0 + out * 0.3 + V((0, 0, -L)) + curl * 1.4]
        pts = [tuple(Bw(q)) for q in pts]
        pts = [(q[0], q[1], max(q[2], 0.12)) for q in pts]
        _wisp(g, pts, M)

    # stars caught in the cloak, front and back, and the white crescent sigil on its back
    star = glow('#ffffff', 2.4); star2 = glow('#d8d4ff', 1.4)
    ff = _CloakFace(body, -1, sweep)
    for x, z, r in ((-0.72, 0.72, 0.1), (0.55, 0.5, 0.075), (0.92, 1.05, 0.06), (-0.35, 1.25, 0.055), (0.25, 0.95, 0.09), (-1.0, 0.35, 0.06), (0.78, 1.55, 0.05)):
        ff.shape(_star(x, z, r * 1.25), star if r > 0.07 else star2, 'star')
    bf = _CloakFace(body, 1, sweep)
    moon = glow(WHITE, 1.1, base='#d8d4f0')
    SZ = 1.72
    bf.shape(ellipse(0.0, SZ, 0.66, 0.66, n=64), M['cloak_l'], 'sigil_halo')
    _crescent_back(bf, 0.0, SZ, 0.58, (0.24, SZ + 0.17, 0.49), moon)
    for x, z, r in ((0.62, 2.3, 0.08), (0.85, 1.45, 0.06), (-0.72, 2.25, 0.07), (-0.55, 0.85, 0.09), (0.4, 0.62, 0.06), (-0.98, 1.3, 0.06), (0.98, 0.9, 0.07)):
        bf.shape(_star(x, z, r * 1.25), star if r > 0.07 else star2, 'star')
    _tail(g, body, Bw, sweep, M, name)

    # ---- the ragged mantle over the shoulders, a gold clasp, and the cage on its chest -----------------------------
    def mantle(x, y, z, a, i):
        dz = -0.22 * _tooth(a * 1.0 + 0.3, 9) * (i == 0)
        return (x, y, z + dz)
    lathe(M['cloak_l'], [(1.14, 2.42), (1.16, 2.6), (1.05, 2.9), (0.8, 3.2), (0.5, 3.38), (0.3, 3.46)], parent=body, segs=54, squash=(1, 0.96), deform=mantle, subsurf=1)
    mpts = []
    for a in np.linspace(0, math.tau, 109)[:-1]:
        mpts.append(mantle(math.cos(a) * 1.14, math.sin(a) * 1.14 * 0.96, 2.42, a, 0))
    tube(M['rim'], mpts + [mpts[0]], 0.025, parent=body, res=1, segs=6, caps=False)
    clasp = V((0, -0.98, 3.05))
    ball(M['gold'], (0.18, 0.1, 0.18), parent=body, loc=tuple(clasp))
    ball(glow(FLAME, 2.0), (0.07, 0.05, 0.07), parent=body, loc=tuple(clasp + V((0, -0.08, 0))))
    cage_loc = V((0, -1.4, 1.92))
    _cage(body, tuple(cage_loc), M, gl + max(0.0, power) * 0.3)
    anchor('cage', body, tuple(cage_loc + V((0, 0, 0.38))))

    # ---- arms and big clawed hands ------------------------------------------------------------------------------
    for side, key in ((1, 'L'), (-1, 'R')):
        h = P[key] if (key == 'L' or P['R'] is not None) else None
        if h is None:
            w, fd, bk, curl, spread = P['L']
            w = (-w[0], w[1], w[2]); fd = (-fd[0], fd[1], fd[2]); bk = (-bk[0], bk[1], bk[2])
            if name == 'eclipse':                                       # arms crossed: the right arm goes over the left
                w = (-P['L'][0][0], P['L'][0][1] - 0.12, P['L'][0][2] - 0.4)
        else:
            w, fd, bk, curl, spread = h
        sh = Bw((side * 0.92, 0.0, 2.95))
        wv = V(w) + V((0, 0, P['hover'] - 0.62))
        pole = (side * 1.0, 0.6, -0.6) if name not in ('eclipse',) else (side * 1.0, -0.2, -0.8)
        el = _ik(sh, wv, 1.1, 1.08, pole)
        tube(M['limb'], [tuple(sh), tuple(el), tuple(wv)], [0.25, 0.17, 0.14], parent=g, segs=12)
        ball(M['limb'], 0.19, parent=g, loc=tuple(el))
        # a ragged sleeve cuff and a pale ring at the wrist
        dd = (wv - el).normalized()
        q = wv - dd * 0.32
        lathe(M['cloak_l'], [(0.14, -0.05), (0.3, 0.12), (0.24, 0.2)], parent=g, loc=tuple(q), rot=tuple(dd.to_track_quat('Z', 'Y').to_euler()), segs=16,
              deform=lambda x, y, z, a, i: (x, y, z - 0.12 * _tooth(a, 6) * (i == 1)))
        torus(M['rim'], 0.13, 0.025, parent=g, loc=tuple(wv - dd * 0.12), rot=tuple(dd.to_track_quat('Z', 'Y').to_euler()), segs=16, msegs=6)
        palm = _hand(g, wv, fd, bk, curl, spread, M, side)
        anchor('hand' + key, g, tuple(palm))
        if name == 'crescent' and key == 'R':
            _thrown_moon(g, palm, M)

    # ---- the head: a deep hood round a porcelain crescent mask ----------------------------------------------------
    head = node('head', body, (0, -0.1, HEAD_Z + 0.15), (P['pitch'] - P['lean'] * 0.35 + hit * 0.1, P['roll'], -P['twist'] * 0.3 + hit * 0.1), HEAD_S)
    hood = lathe(M['cloak'], HOOD_P, parent=head, segs=44, squash=(1, HOOD_SQ), deform=lambda x, y, z, a, i: (x, y + _hood_droop(z), z))
    cut(hood, ball(None, CUT_R, parent=head, loc=CUT_C, segs=32))
    tube(M['cloak_l'], _hood_rim(), 0.09, parent=head, res=1, segs=10)
    VC, VR = (0, -0.3, -0.12), (1.0, 0.86, 1.04)
    ball(M['void'], VR, parent=head, loc=VC, segs=32)
    vf = Face(head, VC, VR)                               # the night inside the hood, with a few stars in it
    for x, z, r in ((0.02, 0.6, 0.07), (-0.3, 0.42, 0.045), (0.3, 0.5, 0.05), (0.14, 0.78, 0.035)):
        vf.shape(_star(x, z, r * 1.3, 0.34), glow('#ffffff', 2.2), 'vstar')
    mf = Face(head, MASK_C, MASK_R)
    pk = mat(PORCELAIN, 0.25, spec=0.6, coat=0.6, emit=PORCELAIN, estr=0.28 + gl * 0.9, tex=0, ground=0)
    _crescent(mf, (0.0, -0.08, 0.92, 0.94), (0.0, 0.86, 0.58), material=pk)
    for sd in (-1, 1):                                    # the crescent's horns rise on up over the hood's brim
        b0 = V(mf.at(sd * 0.6, 0.44, 0.1))
        horn = [b0, V((sd * 0.73, -1.05, 0.7)), V((sd * 0.75, -1.1, 0.98)), V((sd * 0.66, -1.1, 1.22)), V((sd * 0.5, -1.06, 1.38))]
        tube(pk, [tuple(q) for q in horn], [0.12, 0.11, 0.085, 0.05, 0.012], parent=head, segs=12, res=5)
    mf.d = 0.118
    _mask_face(mf, mood, gl, power)
    anchor('face', head, tuple(mf.at(0, -0.3, 0.2)))

    # ---- the eclipse behind the head -----------------------------------------------------------------------------
    _corona(body, (0, 1.98, HEAD_Z + 0.4), power, M)


def _crescent_back(f, cx, cz, r, bite, material):
    """The white crescent sigil: the part of circle (cx, cz, r) outside the circle `bite`, drawn on Face f as a strip
    from horn to horn (like the mask) so the inner edge stays clean."""
    bx, bz, br = bite
    gap = lambda th: math.hypot(cx + r * math.cos(th) - bx, cz + r * math.sin(th) - bz) - br
    c = math.atan2(bz - cz, bx - cx)                       # the bite's direction: inside there, outside opposite

    def cross(lo, hi):                                     # gap(lo) < 0 < gap(hi)
        for _ in range(50):
            mid = (lo + hi) / 2
            if gap(mid) < 0: lo = mid
            else: hi = mid
        return (lo + hi) / 2
    th0 = cross(c, c + math.pi); th1 = cross(c + math.tau, c + math.pi)
    ph = lambda th: math.atan2(cz + r * math.sin(th) - bz, cx + r * math.cos(th) - bx)
    ph0, ph1 = ph(th0), ph(th1)
    while ph1 < ph0: ph1 += math.tau                       # the inner edge runs the same way round as the outer one
    n = 36
    ts = np.linspace(0.004, 0.996, n)
    outer = [(cx + r * math.cos(th0 + (th1 - th0) * t), cz + r * math.sin(th0 + (th1 - th0) * t)) for t in ts]
    inner = [(bx + br * math.cos(ph0 + (ph1 - ph0) * t), bz + br * math.sin(ph0 + (ph1 - ph0) * t)) for t in ts]
    d = f._lift()
    bm = bmesh.new()
    ro = [bm.verts.new(tuple(f.at(x, z, d))) for x, z in outer]
    ri = [bm.verts.new(tuple(f.at(x, z, d))) for x, z in inner]
    for i in range(n - 1):
        bm.faces.new((ro[i], ro[i + 1], ri[i + 1], ri[i]))
    return _finish('sigil', bm, material, **_kw(dict(parent=f.parent)), weld=False)


def _wisp(g, pts, M):
    """A curling wisp of shadow whose tip turns to pale light."""
    mats = [M['cloak'], glow('#5a4a90', 0.5, base='#4a3a78'), glow(RIM, 1.2, base='#a098e0')]
    rings, ts = _tube_rings(pts, [0.09, 0.07, 0.045, 0.012])
    bm = bmesh.new()
    vr = [[bm.verts.new(tuple(q)) for q in ring] for ring in rings]
    nn = len(vr[0])
    for k, (a, b) in enumerate(zip(vr[:-1], vr[1:])):
        t = (ts[k] + ts[k + 1]) / 2
        for i in range(nn):
            j = (i + 1) % nn
            f = bm.faces.new((a[i], a[j], b[j], b[i])); f.material_index = 0 if t < 0.5 else (1 if t < 0.8 else 2)
    ob = _finish('wisp', bm, mats[0], **_kw(dict(parent=g)), weld=False)
    for m in mats[1:]: ob.data.materials.append(m)
    return ob


def _tube_rings(points, radii, segs=10, res=5):
    pts = np.array(points, float)
    rad = np.array(radii, float)
    Sp = spline(np.hstack([pts, rad[:, None]]), res)
    C, Rr = Sp[:, :3], np.maximum(Sp[:, 3], 1e-4)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    ref = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N = np.cross(T[0], ref); N /= np.linalg.norm(N)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); s /= max(s[-1], 1e-6)
    rings, ts = [], []
    for i in range(len(C)):
        if i:
            N = N - T[i] * np.dot(N, T[i]); N /= np.linalg.norm(N) + 1e-9
        b = np.cross(T[i], N)
        rings.append([C[i] + Rr[i] * (math.cos(a) * N + math.sin(a) * b) for a in np.linspace(0, math.tau, segs, endpoint=False)])
        ts.append(s[i])
    return rings, ts


def _tail(g, body, Bw, sweep, M, name):
    """The long torn tail of the cloak: a tapering train hung from the lower back, trailing behind and curling, with
    torn notches along both edges and a frayed end."""
    lift = {'roar': 0.25, 'hit': 0.3, 'windup': 0.15, 'grasp': -0.05}.get(name, 0.0)

    def fn(u, v):                                   # u across (0..1), v along (0 at the cloak)
        w = 0.9 * (1 - 0.7 * v)
        x = (u - 0.5) * 2 * w
        notch = 0.12 * v * max(0.0, math.sin(v * 21 + (0 if u < 0.5 else 1.7))) * (abs(u - 0.5) * 2) ** 3
        x *= 1 - notch
        y = 0.95 + v * 1.75 - 0.18 * (u - 0.5) ** 2 * 4
        z = 0.95 - v * 0.95 + 0.4 * v * v * (1 + lift * 2) + 0.1 * math.sin(v * 7) * v
        y += sweep * 0.3 * v
        q = Bw((x + 0.18 * math.sin(v * 4.5) * v, y, z))
        return (q[0], q[1], max(q[2], 0.14 + 0.05 * v))
    surface(M['cloak'], fn, 9, 14, thickness=0.06, parent=g, subsurf=1)
    us = np.linspace(0, 1, 30)
    edge = [fn(0.0, v) for v in np.linspace(0, 1, 18)][::-1] + [fn(u, 1.0) for u in us] + [fn(1.0, v) for v in np.linspace(0, 1, 18)]
    tube(M['rim'], edge, 0.03, parent=g, res=1, segs=6)
    for u in (0.12, 0.5, 0.88):                                              # the frayed end turns to wisps
        a = V(fn(u, 1.0)); b = V(fn(u, 0.93))
        dd = (a - b).normalized()
        pts = [tuple(a), tuple(a + dd * 0.25 + V((0.08 * (u - 0.5), 0, 0.05))), tuple(a + dd * 0.45 + V((0.2 * (u - 0.5), 0, 0.15)))]
        _wisp(g, pts + [tuple(V(pts[-1]) + dd * 0.12 + V((0, 0, 0.1)))], M)


def _mask_face(f, mood, gl, power):
    """Hollow glowing eyes, the too-wide thin smile, a hairline crack and a violet tear on the porcelain mask."""
    socket = '#140c22'
    bright = 1.3 + gl * 1.5 + max(0.0, power) * 0.3
    eye = dict(iris=WHITE, iris2='#ffffff', glowing=bright, pupil='#ffffff', sclera=socket, shade=None, lash=0.0, iris_size=0.72, pupil_size=0.3, shine=0.0)
    for side in (-1, 1):
        x = side * 0.36
        if mood == 'hit':
            f.shape(ellipse(x, -0.12, 0.22, 0.2), flat(socket, 0.8, spec=0.0), 'socket')
            f.ink = glow(WHITE, 2.2)
            f.closed(x, -0.12, 0.17, 0.17, '>' if side < 0 else '<', width=0.075)
            f.ink = flat(INK, 0.7, spec=0.05)
            continue
        lid, tilt, lower, look = dict(idle=(0.3, 0.78, 0.12, (0, 0)), windup=(0.36, 0.82, 0.16, (0, 0.2)), grasp=(0.16, 0.7, 0.08, (0, 0)),
                                      eclipse=(0.42, 0.75, 0.2, (0, 0)), crescent=(0.32, 0.85, 0.12, (side * 0.3, 0)),
                                      tired=(0.52, -0.3, 0.0, (0, -0.4)), roar=(0.06, 0.6, 0.0, (0, 0.2)))[mood]
        f.eye(x, -0.12, 0.25, 0.26, lid=lid, tilt=tilt, lower=lower, look=look, **eye)
    # brows: two thin painted arcs, slanted into the scowl
    for side in (-1, 1):
        ang = dict(hit=-0.35, tired=-0.3, roar=0.6).get(mood, 0.8)
        f.brow(side * 0.36, 0.17 if mood != 'tired' else 0.13, 0.17, ang, 0.06, '#3a2858', arch=0.0)
    # the violet Pierrot tear under its left eye (+X)
    f.shape(np.array([(0.4, -0.37), (0.445, -0.445), (0.4, -0.52), (0.355, -0.445)]), flat(TEAR, 0.5, emit=0.25), 'tear')
    # the too-wide thin smile
    ins = '#14061c'
    if mood in ('idle', 'eclipse', 'crescent', 'windup', 'grasp'):
        w, h = dict(idle=(0.58, 0.12), eclipse=(0.52, 0.1), crescent=(0.6, 0.15), windup=(0.64, 0.14), grasp=(0.62, 0.2))[mood]
        f.mouth(0, -0.56, w, h, 'open', fangs=2, teeth=True, tongue=False, curve=0.95, inside=ins)
        for side in (-1, 1):                                                # the corners curl on up the cheeks
            f.stroke([(side * (w + 0.02), -0.56 + 0.95 * h * 0.6), (side * (w + 0.09), -0.44), (side * (w + 0.07), -0.34)], 0.04, None, 'curl', taper=(1, 0.8, 0.2))
    elif mood == 'roar':
        f.mouth(0, -0.5, 0.48, 0.34, 'open', fangs=2, teeth=True, tongue=False, curve=0.3, inside=ins)
    elif mood == 'tired':
        f.stroke([(-0.42, -0.56), (-0.2, -0.6), (0.2, -0.6), (0.42, -0.56)], 0.04, None, 'smile', taper=(0.5, 1, 1, 0.5))
    else:
        f.mouth(0, -0.58, 0.36, 0.1, 'wavy', width=0.05)
    # the hairline crack, from the right horn down past the right eye
    f.stroke([(-0.55, 0.42), (-0.5, 0.22), (-0.56, 0.06), (-0.47, -0.12), (-0.52, -0.3)], 0.026, None, 'crack', taper=(1, 1, 1, 0.8, 0.2), res=1)
    f.stroke([(-0.5, 0.22), (-0.4, 0.28)], 0.02, None, 'crack2', taper=(1, 0.2), res=1)
