"""Ossira, the Bone Sphinx (Circle III boss, the Ossuary Dunes), chibi style (see STYLE.md): a haughty little sphinx-cat.
A lion-cat body of ivory bone (rib plates on the flanks, a row of vertebra knobs down the spine), a big cat head in a
striped gold-and-lapis nemes headdress with cat ears poking through it, a blue soulfire gem on the gold brow band, big
kohl-winged slit-pupil eyes glowing soulfire blue, a little muzzle with two fangs, a broad gold-lapis-turquoise collar,
gold cuffs on all four legs, small folded wings of gold, lapis and turquoise feathers, and a long bone tail ringed with
gold that ends in an ankh.

From behind (the camera sees her back whenever the player is north of her): the two striped wings folded along her
back, the nemes' striped back and its banded queue hanging down her neck, and a gold scarab with lapis wings pushing a
little red sun along her spine, between the vertebra knobs.

Frames
  idle      seated upright like a temple cat, tail curled round her side with the ankh raised, scowling over a fanged
            smirk.
  walk0-3   a low prowl (diagonal leg pairs), head forward, tail up behind. Suggested speed: one cycle per 0.9 s.
  windup    crouched to spring: chest and head down, rump up, ears pinned, tail lashing up, snarling.
  pounce    airborne (the model is already lifted): body stretched, forepaws thrown out with claws, hind legs kicked
            back, wings spread, shouting.
  riddle    sitting tall, one forepaw raised like a lecturer, wings half open, eyes and forehead gem blazing blue,
            a scheming grin.
  sand      head low, forepaws scrabbling at the sand (one stretched forward, one pulled back), rump up, gritting.
  recover   spent: lying down in the classic sphinx pose, head drooping, droopy eyes, tongue out.
  roar      rearing up on her hind legs, forepaws clawing the air, wings spread wide, head thrown back, roaring.
  hit       wince: >_< eyes, squashed, hopping back with the forepaws flung up.

Anchors
  eyes    between the eyes (the riddle glow, phase-two eye effects).
  mouth   front of the muzzle.
  gem     the forehead gem.
  tail    the ankh at the tail tip.
  back    the scarab on her spine.

The model is sized to a gameplay radius of 36 (compare gorvak, r 37). SPEC's target_z puts the feet point about 75%
down the cell, because the long body and tail reach towards and away from the camera: read ax / ay from the meta.
"""
import math
from lib import *
from lib import _finish, _kw, _rings
from mathutils import Matrix

SPEC = dict(id='ossira', span=174, density=1.7, target_z=5.8, look='toon', samples=40,
            toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [('idle', dict(pose='idle'))]
FRAMES += [(f'walk{i}', dict(pose='walk', walk=i / 4)) for i in range(4)]
FRAMES += [(n, dict(pose=n)) for n in ('windup', 'pounce', 'riddle', 'sand', 'recover', 'roar', 'hit')]
STATES = {'idle': 'idle', 'windup': 'windup', 'pounce': 'pounce', 'riddle': 'riddle', 'sand': 'sand', 'recover': 'recover', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

BONE = '#f6e0b4'; BONE_D = '#dcbf8a'; RIB = '#c8a470'; GOLD = '#e8a830'; GOLD_L = '#ffd060'; LAPIS = '#2a4aa0'; TURQ = '#2ec4c0'
CARNELIAN = '#e0502a'; SOUL = '#2456f0'; SOUL_L = '#7eb0ff'; PINK = '#ff9ab0'; BROW = '#1c2450'; INSIDE = '#4a1430'
S = 2.85
V = Vector


# ---- helpers ---------------------------------------------------------------------------------------------------------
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


def _frame(x, y, z):
    """Euler rotation of the frame whose local axes are the (orthonormal) world vectors x, y, z."""
    return Matrix((x, y, z)).transposed().to_euler()


def _banded(mats, rings, band, name='banded', caps=(True, True), **kw):
    """Mesh through rings of points; band(i) gives the material index of the faces between ring i and i + 1."""
    bm = bmesh.new()
    vr = [[bm.verts.new(tuple(p)) for p in ring] for ring in rings]
    n = len(vr[0])
    for k, (a, b) in enumerate(zip(vr[:-1], vr[1:])):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i])); f.material_index = band(k)
    if caps[0]: bm.faces.new(vr[0][::-1]).material_index = band(0)
    if caps[1]: bm.faces.new(vr[-1]).material_index = band(len(rings) - 2)
    ob = _finish(name, bm, mats[0], **_kw(kw), weld=False)
    for m in mats[1:]: ob.data.materials.append(m)
    return ob


def _tube_rings(points, radii, segs=12, res=6, flat=1.0, caps=True, normal=None):
    """The rings of lib.tube (same spline and frames), returned with the arc-length fraction of each ring.
    normal: the direction the cross-section is widest in, for a flat ribbon (default: like lib.tube)."""
    pts = np.array(points, float)
    rad = np.full(len(pts), radii, float) if np.isscalar(radii) else np.array(radii, float)
    Sp = spline(np.hstack([pts, rad[:, None]]), res)
    C, Rr = Sp[:, :3], np.maximum(Sp[:, 3], 1e-4)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    ref = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N = np.cross(T[0], ref); N /= np.linalg.norm(N)
    if normal is not None:
        N = np.array(normal, float); N = N - T[0] * np.dot(N, T[0]); N /= np.linalg.norm(N)
    frames = []
    for i in range(len(C)):
        if i:
            N = N - T[i] * np.dot(N, T[i]); N /= np.linalg.norm(N) + 1e-9
        frames.append(N.copy())
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); s /= max(s[-1], 1e-6)

    def ring(c, t, n, r):
        b = np.cross(t, n)
        return [c + r * (math.cos(a) * n + math.sin(a) * b * flat) for a in np.linspace(0, math.tau, segs, endpoint=False)]
    rings, ts = [], []
    if caps:
        for k in (0.96, 0.78, 0.45):
            rings.append(ring(C[0] - T[0] * Rr[0] * k, T[0], frames[0], Rr[0] * math.sqrt(1 - k * k))); ts.append(0.0)
    for i in range(len(C)):
        rings.append(ring(C[i], T[i], frames[i], Rr[i])); ts.append(s[i])
    if caps:
        for k in (0.45, 0.78, 0.96):
            rings.append(ring(C[-1] + T[-1] * Rr[-1] * k, T[-1], frames[-1], Rr[-1] * math.sqrt(1 - k * k))); ts.append(1.0)
    return rings, ts


def _band_tube(mats, points, radii, band_t, name='btube', segs=12, res=6, flat=1.0, normal=None, **kw):
    """A tube like lib.tube whose material changes along its length: band_t(t) -> material index, t = 0..1."""
    rings, ts = _tube_rings(points, radii, segs, res, flat, normal=normal)
    return _banded(mats, rings, lambda k: band_t((ts[k] + ts[k + 1]) / 2), name=name, **kw)


# ---- the nemes headdress ---------------------------------------------------------------------------------------------
HEAD_R = (1.12, 1.0, 1.0)
NEM_Z = [-0.82, -0.56, -0.3, -0.05, 0.2, 0.45, 0.68, 0.86, 1.0, 1.06, 1.09]
NEM_RB = [1.08, 1.12, 1.16, 1.18, 1.17, 1.1, 0.96, 0.76, 0.5, 0.26, 0.02]     # hugs the cranium (a flattish crown)...
NEM_FL = [0.3, 0.24, 0.16, 0.08, 0.03, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]           # ...and flares into flaps at the sides
NEM_SQ = 0.93
CUT_C, CUT_R = (0, -0.95, -0.35), (1.08, 0.95, 0.98)


def _shell(a, z):
    """Point of the nemes at angle a (a = -pi/2 is the front, +pi/2 the back) and height z, in head space."""
    rb = float(np.interp(z, NEM_Z, NEM_RB)); fl = float(np.interp(z, NEM_Z, NEM_FL))
    c, s = math.cos(a), math.sin(a)
    r = rb + fl * abs(c) ** 1.3
    r *= 1 - 0.2 * max(0.0, s) ** 2 * max(0.0, -z) / 0.82                     # the back tucks in towards the queue
    return (r * c, r * s * NEM_SQ, z)


def _front(x, z):
    """The point on the front of the shell at height z whose x is x (bisection on the angle)."""
    lo, hi = -math.pi, 0.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if _shell(mid, z)[0] < x: lo = mid
        else: hi = mid
    return _shell(lo, z)


def _nemes_rim(n=48):
    """The edge of the face opening of the nemes (the gold brow band), from the bottom of one flap over the brow to the
    bottom of the other: where the cutter ellipsoid meets the front of the headdress."""
    z0 = NEM_Z[0] + 0.03
    pts = []
    for t in np.linspace(-0.45, math.pi + 0.45, n):
        def f(rho):
            x, z = rho * math.cos(t), CUT_C[2] + rho * math.sin(t)
            p = _front(x, z)
            return (p[0] / CUT_R[0]) ** 2 + ((p[1] - CUT_C[1]) / CUT_R[1]) ** 2 + ((z - CUT_C[2]) / CUT_R[2]) ** 2 - 1, p
        lo, hi = 0.0, 1.8
        for _ in range(36):
            mid = (lo + hi) / 2
            if f(mid)[0] < 0: lo = mid
            else: hi = mid
        p = f(lo)[1]
        if p[2] >= z0: pts.append(p)
    return pts


def _hang(start, dirs, lengths, floor=0.16):
    pts = [V(start)]
    for dd, l in zip(dirs, lengths):
        q = pts[-1] + V(dd).normalized() * l
        q.z = max(q.z, floor)
        pts.append(q)
    return [tuple(q) for q in pts]


def _nemes(head, M, g, Hh, Rh, back):
    """The striped headdress: a banded shell over the head with flaring side flaps, cut open at the front; the gold brow
    band along the cut; striped lappets hanging onto the chest; a banded queue down the back of the neck. The lappets
    and the queue hang by gravity in g space (Hh, Rh: the head's position and rotation; back: towards the tail)."""
    W = lambda v: Hh + Rh @ V(v)
    down = V((0, 0, -1))
    zs = np.concatenate([np.linspace(NEM_Z[0], 0.8, 24), np.linspace(0.8, NEM_Z[-1], 12)[1:]])
    rings = [[_shell(a, z) for a in np.linspace(-math.pi, math.pi, 64, endpoint=False)] for z in zs]
    # stripes of even width along the profile, from the flaps right over the crown
    rb = np.interp(zs, NEM_Z, NEM_RB)
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(rb), np.diff(zs)))])
    wst = arc[-1] / 17.0
    band = lambda k: int(((arc[k] + arc[k + 1]) / 2) / wst) % 2
    sh = _banded([M['gold'], M['lapis']], rings, band, name='nemes', caps=(False, True), parent=head, solidify=0.05, subsurf=1)
    cut(sh, ball(None, CUT_R, parent=head, loc=CUT_C, segs=32))
    rim = _nemes_rim()
    tube(M['gold_l'], rim, 0.06, parent=head, res=1, segs=10)
    # forehead gem in a gold setting at the top of the band
    top = max(rim, key=lambda p: p[2])
    gem_c = V((0, top[1] - 0.05, top[2] - 0.02))
    ball(M['gold_l'], (0.2, 0.1, 0.22), parent=head, loc=tuple(gem_c + V((0, 0.03, 0))))
    ball(M['gem'], (0.13, 0.09, 0.15), parent=head, loc=tuple(gem_c + V((0, -0.04, 0))))
    ball(glow('#ffffff', 3.0), (0.035, 0.02, 0.04), parent=head, loc=tuple(gem_c + V((-0.04, -0.13, 0.05))))
    anchor('gem', head, tuple(gem_c + V((0, -0.14, 0))))
    # lappets: striped bands hanging from the flaps onto the chest
    fwd = Rh @ V((0, -1, 0))
    for side in (-1, 1):
        d1 = (Rh @ V((side * -0.05, -0.3, -1))).normalized() + down
        e = rim[0] if side * rim[0][0] > 0 else rim[-1]                      # the bottom front corner of the flap
        pts = _hang(W((e[0] + side * 0.12, e[1] + 0.16, e[2] + 0.12)), [d1, down + fwd * 0.25], [0.34, 0.3])
        _band_tube([M['gold'], M['lapis']], pts, [0.26, 0.25, 0.22], lambda t: int(t * 3.99) % 2, name='lappet', segs=12, res=4, flat=0.34,
                   normal=tuple(Rh @ V((1, 0, 0))), parent=g)
    # the queue: a banded braid gathered at the back of the nemes, hanging down the neck between the wings
    q0 = W(tuple(V(_shell(math.pi / 2, -0.4)) + V((0, -0.1, 0))))
    q = _hang(q0, [Rh @ V((0, 0.45, -1)), down + back * 0.5, down + back * 0.8], [0.45, 0.45, 0.35], floor=0.2)
    _band_tube([M['gold'], M['lapis']], q, [0.24, 0.2, 0.17, 0.14], lambda t: int(t * 7.99) % 2, name='queue', segs=12, res=4, parent=g)
    ball(M['gold_l'], 0.16, parent=g, loc=tuple(V(q[-1]) + (V(q[-1]) - V(q[-2])).normalized() * 0.1))
    torus(M['gold_l'], 0.22, 0.06, parent=g, loc=tuple(V(q[0]) + (V(q[1]) - V(q[0])).normalized() * 0.08), rot=tuple((V(q[1]) - V(q[0])).to_track_quat('Z', 'Y').to_euler()))


def _ear(head, side, back, M):
    """A cat ear poking up through the nemes, with a pink inside and a gold hoop."""
    e = node('ear', head, (side * 0.52, 0.04, 0.62), (-0.1 - back * 0.7, side * (0.4 + back * 0.5), 0))
    lathe(M['bone'], [(0.4, 0.0), (0.36, 0.25), (0.22, 0.62), (0.04, 0.95), (0.0, 0.97)], parent=e, squash=(1, 0.5), segs=20, subsurf=1)
    lathe(M['pink'], [(0.27, 0.1), (0.23, 0.3), (0.12, 0.62), (0.0, 0.82)], parent=e, loc=(0, -0.09, 0), squash=(1, 0.32), segs=16)
    torus(M['gold_l'], 0.11, 0.032, parent=e, loc=(side * 0.33, -0.02, 0.2), rot=(0, math.pi / 2, 0), segs=14, msegs=6)


def _wing(body, root, s_dir, t_dir, M, length=1.7, width=0.74):
    """A small bone wing, Egyptian style: a bone arm along the leading edge, rows of gold coverts, a lapis and a turquoise
    band, and long bone primaries with a scalloped trailing edge. root is in the parent's space; s_dir runs along the
    wing, t_dir across it."""
    s = V(s_dir).normalized(); t = V(t_dir); t = (t - s * t.dot(s)).normalized(); n = s.cross(t)
    R0 = V(root)

    def fn(u, v):
        w = width * (0.55 + 0.75 * math.sin(math.pi * min(1.0, u * 0.8 + 0.2)))     # broad in the middle, rounded tip
        v2 = v * (1 + 0.16 * abs(math.sin(u * math.pi * 4.5)) * v ** 3)             # scalloped trailing edge
        bow = 0.12 * math.sin(math.pi * u) - 0.05 * v                                 # a gentle camber
        p = R0 + s * (length * u) + t * (w * v2) + n * bow
        return tuple(p)
    nu, nv = 13, 7
    bm = bmesh.new()
    g = [[bm.verts.new(fn(i / (nu - 1), j / (nv - 1))) for i in range(nu)] for j in range(nv)]
    for j in range(nv - 1):
        for i in range(nu - 1):
            f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            f.material_index = (0, 0, 1, 2, 3, 3)[j]
    ob = _finish('wing', bm, M['gold'], **_kw(dict(parent=body, solidify=0.06, subsurf=1)))
    for m in (M['lapis'], M['turq'], M['bone']): ob.data.materials.append(m)
    # feather lines across the rows, and the bone arm on the leading edge
    for u in np.linspace(0.1, 0.94, 7):
        tube(M['ink_l'], [fn(u, 0.36), fn(u + 0.02, 1.02)], 0.022, parent=body, res=1, segs=6)
    tube(M['bone'], [fn(u, -0.06) for u in (0.0, 0.35, 0.7, 1.0)], [0.12, 0.1, 0.08, 0.06], parent=body, segs=10)


def _ankh(parent, loc, rot, M):
    a = node('ankh', parent, loc, rot)
    tube(M['gold_l'], [(0, 0, 0.0), (0, 0, 0.3)], [0.075, 0.06], parent=a, segs=10, res=1)        # stem
    tube(M['gold_l'], [(-0.2, 0, 0.32), (0.2, 0, 0.32)], 0.06, parent=a, segs=10, res=1)          # cross bar
    torus(M['gold_l'], 0.14, 0.055, parent=a, loc=(0, 0, 0.5), rot=(math.pi / 2, 0, 0), scale=(0.8, 1.15, 1), segs=20, msegs=8)
    ball(M['gem'], (0.075, 0.05, 0.1), parent=a, loc=(0, 0, 0.5))
    return a


def _scarab(body, loc, rot, M):
    """A gold scarab with spread lapis wings, pushing a little red sun, lying on the spine (local +z is up the back)."""
    sc = node('scarab', body, loc, rot, 1.9)
    ball(M['gold_l'], (0.2, 0.26, 0.09), parent=sc, loc=(0, 0.04, 0.0))
    ball(M['gold'], (0.12, 0.1, 0.07), parent=sc, loc=(0, -0.24, 0.0))
    tube(M['ink_l'], [(0, -0.12, 0.085), (0, 0.27, 0.07)], 0.018, parent=sc, res=1, segs=6)
    for side in (-1, 1):
        plate(M['lapis'], [(0, 0), (side * 0.46, 0.1), (side * 0.52, 0.02), (side * 0.38, -0.12), (side * 0.12, -0.14)], 0.04,
              parent=sc, loc=(side * 0.05, -0.04, 0.03), rot=(math.pi / 2, 0, 0))
        plate(M['gold'], [(0, 0), (side * 0.3, 0.08), (side * 0.34, 0.03), (side * 0.1, -0.06)], 0.045,
              parent=sc, loc=(side * 0.05, -0.02, 0.05), rot=(math.pi / 2, 0, 0))
    ball(M['sun'], 0.11, parent=sc, loc=(0, -0.43, 0.04))
    return sc


# ---- poses -----------------------------------------------------------------------------------------------------------
# P pelvis, C chest, H head centre (model units, feet on z = 0); paws FL/FR/HL/HR are x > 0 for her left (+X).
def _pose(p):
    name = p['pose']
    P = dict(P=(0, 0.32, 0.62), C=(0, -0.15, 1.55), H=(0, -0.42, 2.92), hp=(0.0, 0.0, 0.0),
             FL=(0.36, -0.5, 0.15), FR=(-0.36, -0.5, 0.15), HL=(0.52, -0.32, 0.14), HR=(-0.52, -0.32, 0.14),
             tail=[(0.55, 1.05, 0.12), (1.08, 0.55, 0.12), (1.22, -0.12, 0.22), (1.05, -0.5, 0.66)], ankh=(0.25, 0, -0.35),
             wing=((0.45, 0.6, 0.65), (0.15, 0.55, -0.8)), ears=0.0, mood='idle', lift=0.0, hit=0.0, glow=0.0, claws=0.0, seated=True, muzzle=0.0)
    if name == 'walk':
        ph = p['walk'] * math.tau
        s, c = math.sin(ph), math.cos(ph)
        st = lambda o: (-math.sin(ph + o) * 0.36, max(0.0, math.cos(ph + o)) * 0.24)     # stride, lift
        fl, fr, hl, hr = st(0), st(math.pi), st(math.pi), st(0)
        bob = abs(c) * 0.05
        P.update(P=(0, 0.62, 0.92 + bob), C=(0, -0.52, 1.0 + bob), H=(0, -1.05, 1.95 + bob), hp=(0.12, 0.0, s * 0.06), seated=False,
                 FL=(0.4, -0.62 + fl[0], 0.15 + fl[1]), FR=(-0.4, -0.62 + fr[0], 0.15 + fr[1]),
                 HL=(0.42, 0.62 + hl[0], 0.15 + hl[1]), HR=(-0.42, 0.62 + hr[0], 0.15 + hr[1]),
                 tail=[(s * 0.12, 1.55, 1.25), (s * 0.3, 1.7, 1.85), (s * 0.15, 1.45, 2.3)], ankh=(-0.4, 0, 0), wing=((0.35, 0.85, 0.45), (0.25, 0.3, -0.9)))
    elif name == 'windup':
        P.update(P=(0, 0.68, 1.22), C=(0, -0.48, 0.82), H=(0, -1.05, 1.5), hp=(0.18, 0.0, 0.0), seated=False,
                 FL=(0.5, -0.98, 0.15), FR=(-0.5, -0.98, 0.15), HL=(0.45, 0.72, 0.15), HR=(-0.45, 0.72, 0.15),
                 tail=[(0.3, 1.6, 1.75), (-0.15, 1.7, 2.35), (0.1, 1.38, 2.7)], ankh=(-0.6, 0, 0), ears=1.0, wing=((0.45, 0.75, 0.6), (0.3, 0.45, -0.85)), mood='snarl')
    elif name == 'pounce':
        P.update(P=(0, 0.75, 1.55), C=(0, -0.55, 1.82), H=(0, -1.22, 2.55), hp=(-0.15, 0.0, 0.0), seated=False,
                 FL=(0.62, -1.62, 1.5), FR=(-0.62, -1.62, 1.5), HL=(0.4, 1.55, 0.95), HR=(-0.4, 1.55, 0.95),
                 tail=[(0.0, 1.55, 2.0), (0.0, 1.62, 2.55), (0.0, 1.35, 2.9)], ankh=(-0.7, 0, 0), wing=((0.85, 0.3, 0.45), (0.0, 1.0, 0.05)), ears=0.6,
                 mood='shout', claws=1.0, muzzle=1.0)
    elif name == 'riddle':
        P.update(P=(0, 0.3, 0.66), C=(0, -0.12, 1.72), H=(0, -0.36, 3.08), hp=(-0.06, 0.12, 0.08),
                 FL=(0.72, -0.85, 1.72), FR=(-0.36, -0.48, 0.15), wing=((0.62, 0.45, 0.7), (0.15, 0.7, -0.6)), mood='riddle', glow=1.0)
    elif name == 'sand':
        P.update(P=(0, 0.62, 1.12), C=(0, -0.52, 0.86), H=(0, -1.12, 1.28), hp=(0.3, 0.0, 0.1), seated=False,
                 FL=(0.45, -1.3, 0.3), FR=(-0.42, -0.42, 0.16), HL=(0.48, 0.7, 0.15), HR=(-0.48, 0.7, 0.15),
                 tail=[(0.3, 1.55, 1.55), (0.6, 1.6, 2.1), (0.4, 1.38, 2.5)], ankh=(-0.5, 0.2, 0), ears=0.5, wing=((0.35, 0.85, 0.45), (0.25, 0.3, -0.9)), mood='grit')
    elif name == 'recover':
        P.update(P=(0, 0.58, 0.55), C=(0, -0.42, 0.66), H=(0, -1.12, 1.62), hp=(0.38, 0.2, -0.1),
                 FL=(0.42, -1.25, 0.13), FR=(-0.42, -1.25, 0.13), HL=(0.66, -0.12, 0.13), HR=(-0.66, -0.12, 0.13),
                 tail=[(0.35, 1.35, 0.12), (0.95, 1.15, 0.12), (1.2, 0.55, 0.14)], ankh=(1.3, 0, -0.4), ears=0.3, wing=((0.65, 0.6, -0.05), (0.2, 0.35, -0.9)), mood='tired')
    elif name == 'roar':
        P.update(P=(0, 0.42, 0.78), C=(0, -0.02, 2.08), H=(0, -0.2, 3.4), hp=(-0.22, 0.0, 0.0),
                 FL=(0.78, -1.05, 2.15), FR=(-0.78, -1.05, 2.15), HL=(0.5, -0.2, 0.15), HR=(-0.5, -0.2, 0.15),
                 tail=[(0.45, 1.3, 0.12), (0.9, 1.3, 0.35), (1.25, 1.0, 0.75)], ankh=(0.0, 0.4, -0.3), wing=((0.8, 0.22, 0.75), (0.0, 1.0, -0.2)), ears=0.9,
                 mood='roar', claws=1.0, muzzle=1.0)
    elif name == 'hit':
        P.update(P=(0, 0.42, 0.72), C=(0, 0.02, 1.62), H=(0, -0.12, 2.92), hp=(-0.2, 0.0, 0.1), hit=1.0,
                 FL=(0.82, -0.42, 1.55), FR=(-0.82, -0.42, 1.55), HL=(0.55, -0.22, 0.2), HR=(-0.55, -0.22, 0.2), wing=((0.65, 0.5, 0.55), (0.1, 0.8, -0.5)), ears=0.7, mood='hit')
    return P


def build(root, p):
    P = _pose(p); hit = P['hit']; mood = P['mood']; gl = P['glow']
    M = dict(bone=mat(BONE, 0.5, spec=0.3, tex=0.12, ground=0.3), bone_d=mat(BONE_D, 0.5, spec=0.3, tex=0.12, ground=0.3),
             gold=mat(GOLD, 0.35, metal=0.45, tex=0, ground=0), gold_l=mat(GOLD_L, 0.3, metal=0.75, tex=0, ground=0),
             lapis=mat(LAPIS, 0.4, spec=0.5, tex=0.08, ground=0), turq=mat(TURQ, 0.4, spec=0.5, tex=0.05, ground=0),
             pink=flat(PINK, 0.6), ink_l=flat('#4a2a40', 0.7, spec=0.05), sun=glow(CARNELIAN, 1.6, base='#d04020'),
             gem=glow(SOUL, 1.6 + gl * 2.2, base='#2a50e0'))

    g = node('g', root, (0, hit * 0.16, P['lift'] + hit * 0.14), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    Pp, Cc = V(P['P']), V(P['C'])
    a = (Cc - Pp).normalized()                                             # towards the chest
    d = V((0, 0, 1)) - a * a[2]; d = d.normalized() if d.length > 1e-3 else V((0, 1, 0))   # up the back
    sd = d.cross(a)                                                        # +X side
    L = (Cc - Pp).length
    Mid = (Pp + Cc) / 2
    rot = _frame(sd, -a, d)
    body = node('body', g, tuple(Mid), rot)                               # local: +x her left, +y towards the tail, +z up the back
    BR = (0.7, L / 2 + 0.55, 0.66)
    B = lambda v: Mid + sd * v[0] - a * v[1] + d * v[2]                 # body-local -> g space

    # the bone body, with rib plates on the flanks and vertebra knobs down the spine
    ball(M['bone'], BR, parent=body, segs=32)
    ball(M['bone'], (0.6, 0.55, 0.62), parent=body, loc=(0, -BR[1] + 0.45, -0.06))      # a puffed-out chest
    for side in (-1, 1):
        fl = node('flank', body, (0, 0, 0), (0, 0, side * math.pi / 2))
        f = Face(fl, (0, 0, 0), (BR[1], BR[0], BR[2]))
        for k, x in enumerate((-0.32, 0.0, 0.32)):
            x = x * side * BR[1] / 1.0
            f.stroke([(x - side * 0.05, 0.46), (x + side * 0.06, 0.18), (x + side * 0.02, -0.12), (x - side * 0.08, -0.32)], 0.075, flat(RIB, 0.6), 'rib',
                     taper=(0.3, 1.0, 0.8, 0.2))
    ys = BR[1] * 0.34                                                       # the scarab sits low on the spine, below the queue
    for k in range(4):
        y = -BR[1] * 0.6 + k * BR[1] * 0.25
        zz = BR[2] * math.sqrt(max(0.0, 1 - (y / BR[1]) ** 2))
        ball(M['bone_d'], (0.11, 0.09, 0.08), parent=body, loc=(0, y, zz - 0.01))
    zz = BR[2] * math.sqrt(max(0.0, 1 - (ys / BR[1]) ** 2))
    nrm = V((0, ys / BR[1] ** 2, zz / BR[2] ** 2)).normalized()
    _scarab(body, (0, ys, zz + 0.03), nrm.to_track_quat('Z', 'Y').to_euler(), M)
    anchor('back', body, tuple(V((0, ys, zz)) + nrm * 0.15))

    # haunches and hind legs
    for side, key in ((1, 'HL'), (-1, 'HR')):
        th = Pp + sd * (side * 0.42) - d * 0.06 + a * 0.05
        if P['seated']: th = V((th.x, th.y, max(th.z, 0.5)))
        ball(M['bone'], (0.46, 0.56, 0.5), parent=g, loc=tuple(th), rot=rot)
        paw = V(P[key])
        if P['seated']:
            tube(M['bone'], [tuple(th - d * 0.1), tuple((th + paw) / 2 + V((0, 0, -0.06))), tuple(paw)], [0.28, 0.22, 0.2], parent=g, segs=12)
        else:
            knee = _ik(th, paw + V((0, 0, 0.12)), 0.55, 0.6, (0, 1, 0.1))
            tube(M['bone'], [tuple(th), tuple(knee), tuple(paw + V((0, 0, 0.1)))], [0.28, 0.17, 0.16], parent=g, segs=12)
        _paw(g, paw, M, 0.0, side, -0.05 if P['lift'] or hit else 0.0)

    # front legs
    for side, key in ((1, 'FL'), (-1, 'FR')):
        sh = Cc + sd * (side * 0.34) - d * 0.12 + a * 0.12
        paw = V(P[key])
        el = _ik(sh, paw + V((0, 0.02, 0.12)), 0.62, 0.66, (side * 0.15, 1, 0.35))
        tube(M['bone'], [tuple(sh), tuple(el), tuple(paw + V((0, 0.02, 0.12)))], [0.25, 0.18, 0.17], parent=g, segs=12)
        cuff = paw + (el - paw).normalized() * 0.3 + V((0, 0, 0.02))
        torus(M['gold_l'], 0.18, 0.055, parent=g, loc=tuple(cuff), rot=tuple(((el - paw).normalized()).to_track_quat('Z', 'Y').to_euler()), segs=18, msegs=6)
        _paw(g, paw, M, P['claws'] if paw.z > 0.5 else 0.0, side, 0.0, front=True, raise_=paw.z > 0.5)

    # tail: a bone tail ringed with gold, ending in an ankh
    base = B((0, BR[1] - 0.1, 0.12))
    tp = [tuple(base)] + [tuple(V(q)) for q in P['tail']]
    tube(M['bone'], tp, [0.15, 0.13, 0.11, 0.1, 0.09][:len(tp)], parent=g, segs=12, res=6)
    S_ = spline(np.array(tp, float), 6)
    for k in range(3, len(S_) - 2, 5):
        dd = V(S_[min(k + 1, len(S_) - 1)]) - V(S_[k - 1])
        torus(M['gold_l'], 0.12, 0.035, parent=g, loc=tuple(S_[k]), rot=tuple(dd.normalized().to_track_quat('Z', 'Y').to_euler()), segs=14, msegs=6)
    ar = P['ankh']
    an = V(S_[-1]) + Euler(ar).to_matrix() @ V((0, 0, -0.02))
    _ankh(g, tuple(an), ar, M)
    anchor('tail', g, tuple(an + Euler(ar).to_matrix() @ V((0, 0, 0.45))))

    # the folded wings (spread in the pounce and the roar)
    ws, wt = P['wing']
    for side in (-1, 1):
        _wing(g, B((side * 0.46, -BR[1] * 0.42, BR[2] * 0.66)), (ws[0] * side, ws[1], ws[2]), (wt[0] * side, wt[1], wt[2]), M)

    # neck, broad collar and the head
    Hh = V(P['H']) + V((0, 0, 0.22))
    nb = Cc + a * 0.3 + d * 0.2
    nd = (Hh - nb).normalized()
    tube(M['bone'], [tuple(nb), tuple(nb + (Hh - nb) * 0.6)], [0.46, 0.42], parent=g, segs=14)
    col = node('collar', g, tuple(nb + nd * 0.32), tuple(nd.to_track_quat('Z', 'Y').to_euler()))
    prof = [(0.45, 0.14), (0.58, 0.1), (0.72, 0.02), (0.84, -0.07), (0.94, -0.16), (1.0, -0.22)]
    rings = [[(math.cos(t) * r, math.sin(t) * r * 0.92, z) for t in np.linspace(0, math.tau, 40, endpoint=False)] for r, z in spline(np.array(prof), 3)]
    _banded([M['gold_l'], M['lapis'], M['turq'], mat(CARNELIAN, 0.4, spec=0.4, tex=0, ground=0)], rings,
            lambda k: (0, 1, 1, 0, 2, 2, 0, 3, 3, 0, 1, 1, 0, 0, 0, 0)[min(k, 15)], name='collar', parent=col, solidify=0.05)
    for i in range(20):
        t = i / 20 * math.tau
        ball(M['gold_l'] if i % 2 else M['lapis'], (0.07, 0.06, 0.1), parent=col, loc=(math.cos(t) * 1.03, math.sin(t) * 0.95, -0.3))

    hrot = (P['hp'][0] + hit * 0.12, P['hp'][1], P['hp'][2] + hit * 0.1)
    head = node('head', g, tuple(Hh), hrot)
    ball(M['bone'], HEAD_R, parent=head, segs=40)
    _nemes(head, M, g, Hh, Euler(hrot).to_matrix(), -a)
    for side in (-1, 1):
        _ear(head, side, P['ears'], M)
    _face(head, mood, gl, P['muzzle'], M)
    if p.get('pose') == 'sand':
        _sand_spray(g, V(P['FL']), V(P['FR']))


def _sand_spray(g, fl, fr):
    """Clods and puffs of sand flung up by the digging paws (the sand frame): a spray arcing out behind between the hind
    legs, like a digging cat, and a few clods kicked out to the sides of the front paws."""
    sand = mat('#f0c47c', 0.8, tex=0.2, ground=0); dust = mat('#f8dca6', 0.9, tex=0.1, ground=0)
    for i in range(11):                                                      # the spray behind
        t = i / 10
        x = 0.35 * math.sin(i * 2.4) * (0.4 + t)
        q = V((x, 1.15 + 1.35 * t, 0.35 + 1.6 * t - 1.1 * t * t))
        r = 0.13 - 0.06 * t
        ball(sand, (r * 1.25, r, r * 0.9), parent=g, loc=tuple(q), rot=(i * 0.7, i * 1.3, 0), segs=12)
    for sd, p0 in ((1, fl), (-1, fr)):                                       # clods kicked out at the sides of the forepaws
        for i, (dx, dy, dz, r) in enumerate(((0.55, -0.1, 0.35, 0.11), (0.85, 0.15, 0.62, 0.085), (1.05, 0.4, 0.42, 0.07))):
            ball(sand, (r * 1.2, r, r * 0.9), parent=g, loc=tuple(p0 + V((sd * dx, dy, dz))), rot=(i * 0.9, i * 0.4, 0), segs=12)
    for (q, r) in (((0.0, 1.05, 0.1), 0.34), ((0.55, -1.0, 0.08), 0.26), ((-0.45, -0.7, 0.08), 0.24)):   # low puffs of dust
        ball(dust, (r * 1.3, r * 1.3, r * 0.6), parent=g, loc=(q[0], q[1], q[2] + r * 0.3), segs=16)


def _paw(g, paw, M, claws, side, tilt, front=False, raise_=False):
    rot = (-0.9, 0, 0) if raise_ else (tilt, 0, 0)
    pn = node('paw', g, tuple(paw), rot)
    ball(M['bone'], (0.27, 0.33, 0.18), parent=pn, loc=(0, -0.04, 0))
    for k in (-1, 0, 1):                                                     # toe bumps
        ball(M['bone'], 0.085, parent=pn, loc=(k * 0.12, -0.32, -0.03))
        if claws:
            spike(mat('#fff6e0', 0.35, spec=0.5, tex=0, ground=0), (k * 0.12, -0.36, -0.02), (k * 0.14, -0.5, -0.1), 0.045, parent=pn)


def _face(head, mood, gl, open_, M):
    f = Face(head, (0, 0, 0), HEAD_R)
    eye = dict(iris=SOUL, iris2=SOUL_L, glowing=0.18 + gl * 0.8, pupil='#0a0a30' if not gl else '#e8f0ff', slit=True, iris_size=0.84, lash=1.3,
               shade='#c8d4f4', shine=6.0)
    for side in (-1, 1):
        x = side * 0.43
        if mood == 'hit':
            f.closed(x, 0.02, 0.24, 0.25, '>' if side < 0 else '<', width=0.095)
            f.brow(x, 0.43, 0.17, -0.3, 0.09, BROW, arch=0.0)
            continue
        lid, tilt, lower, look, brow = dict(idle=(0.32, 0.75, 0.12, (0, 0), 0.8), snarl=(0.24, 0.8, 0.1, (0, -0.35), 0.88),
                                            shout=(0.1, 0.5, 0.0, (0, 0.1), 0.7), riddle=(0.34, 0.55, 0.18, (side * -0.25, 0.1), 0.62),
                                            grit=(0.3, 0.82, 0.12, (0, -0.5), 0.85), tired=(0.5, -0.4, 0.0, (0, -0.5), -0.3),
                                            roar=(0.14, 0.78, 0.0, (0, 0.2), 0.88))[mood]
        if mood == 'riddle' and side > 0: lid, brow = 0.22, 0.25                 # one brow arched: smug
        f.eye(x, -0.04, 0.3, 0.35, lid=lid, tilt=tilt, lower=lower, look=look, **eye)
        # the kohl wing out from the outer corner
        z_top = -0.04 + 0.35 * (1 - 2 * lid) - 0.02
        f.stroke([(x + side * 0.24, z_top - 0.03), (x + side * 0.36, z_top - 0.08), (x + side * 0.48, z_top - 0.03)], 0.075, None, 'kohl', taper=(1.0, 0.9, 0.3))
        bz = 0.43 - (0.06 if mood == 'tired' else 0.0)
        f.brow(x, bz, 0.19, brow, 0.11 if mood not in ('tired',) else 0.08, BROW, arch=0.0 if mood != 'tired' else 0.15)
    anchor('eyes', head, tuple(f.at(0, 0.0, 0.05)))
    # the muzzle: pink nose, fanged mouth
    MC, MR = (0, -0.84, -0.47), (0.46, 0.32, 0.3 + 0.07 * open_)
    ball(M['bone'], MR, parent=head, loc=MC, segs=28)
    mz = Face(head, MC, MR)
    mz.shape(np.array([(-0.1, 0.17), (0.1, 0.17), (0.0, 0.07)]), flat('#e86a8a', 0.5, spec=0.3), 'nose')
    mz.stroke([(0, 0.08), (0, 0.0)], 0.035)
    if mood in ('idle', 'riddle'):
        mz.mouth(0.0, 0.0, 0.36, 0.2, 'open', fangs=2, teeth=True, tongue=False, curve=0.8 if mood == 'idle' else 0.85, inside=INSIDE)
    elif mood == 'snarl':
        mz.mouth(0, 0.0, 0.34, 0.18, 'open', fangs=2, teeth=True, tongue=False, curve=-0.1, inside=INSIDE)
    elif mood in ('shout', 'roar'):
        mz.mouth(0, 0.03, 0.32, 0.36, 'open', fangs=2, teeth=mood == 'roar', tongue=True, curve=0.15, inside=INSIDE)
    elif mood == 'grit':
        mz.mouth(0, -0.01, 0.32, 0.14, 'open', teeth=True, tongue=False, curve=-0.2, inside=INSIDE)
    elif mood == 'tired':
        mz.mouth(0, 0.0, 0.16, 0.14, 'open', curve=0.2, inside=INSIDE)
        tube(mat('#ff7a9a', 0.4, spec=0.4, tex=0, ground=0), [tuple(mz.at(0.04, -0.08, 0.0)), tuple(mz.at(0.07, -0.2, 0.08)), tuple(mz.at(0.09, -0.27, 0.12))],
             [0.06, 0.07, 0.05], parent=head, flat=0.5, segs=10)
    else:
        mz.mouth(0, -0.02, 0.2, 0.1, 'wavy', width=0.05)
    anchor('mouth', head, tuple(mz.at(0, -0.05, 0.05)))
    for side in (-1, 1):                                                     # gold whiskers
        for k, dz in enumerate((0.04, -0.06)):
            p0 = V(mz.at(side * 0.3, dz, 0.0))
            tube(M['gold_l'], [tuple(p0), tuple(p0 + V((side * 0.32, -0.04, dz * 0.8 + 0.02 - k * 0.04)))], [0.022, 0.012], parent=head, res=1, segs=6)
