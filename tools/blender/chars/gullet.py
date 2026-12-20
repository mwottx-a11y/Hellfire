"""Gullet, the Hungering Deep (Circle III boss, the Crimson Maw), chibi style (see STYLE.md): a giant worm rising out of
the floor. Only its front end shows, from a ring of torn flesh on the floor up to a big round head: glossy pink-crimson
segments with dark grooves between them and pale belly plates down its front; a round lamprey mouth on a fat sucker of a
lip, ringed with two rows of bone teeth around a glowing acid-green throat, drooling acid; two big angry eyes bulging on
top of its head under heavy brow ridges.

From behind (the camera sees its back whenever the player is north of it): a row of barbed bone spines down its back and
the back of its head, and the old weapons of those who tried: two swords and a spear with a tattered red pennant stuck
in its hide.

Its base sits on the floor (z = 0) like feet: the flesh ring is at the origin and everything below the floor is cut
away, so the 'submerge' frame really is sunk into it.

Frames
  idle      reared up in a question-mark curve, mouth puckered, scowling (the game adds the sway).
  windup    rearing back, head high and pulled back, mouth clenched, eyes narrowed: about to strike.
  bite      lunging forward and low, mouth gaping wide, teeth out.
  spit      head thrown back so the mouth points up and forward, throat blazing acid green.
  submerge  sunk: only the top of the head and the eyes peek above the flesh ring.
  emerge    bursting straight up out of the ring, mouth to the sky.
  recover   spent: slumped over to one side, head on the floor, droopy eyes, tongue lolling.
  roar      reared high, mouth wide at the player, spines raised, furious.
  hit       wince: >_< eyes, worried brows, squashed, recoiling backwards.

Anchors
  mouth   centre of the mouth ring.
  eyes    between the eyes.
  throat  the glowing throat deep in the mouth (the spit glow).
  back    the middle of its back, among the spines (extra).
"""
import math
from lib import *
from lib import _finish, _kw, _rings
from mathutils import Matrix

SPEC = dict(id='gullet', span=180, density=1.7, target_z=5.1, look='toon', samples=40,
            toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [(n, dict(pose=n)) for n in ('idle', 'windup', 'bite', 'spit', 'submerge', 'emerge', 'recover', 'roar', 'hit')]
STATES = {'idle': 'idle', 'windup': 'windup', 'bite': 'bite', 'spit': 'spit', 'submerge': 'submerge', 'emerge': 'emerge',
          'recover': 'recover', 'roar': 'roar'}
WALK = []

SKIN = '#e06a7a'; DORSAL = '#c84462'; GROOVE = '#a02040'; BELLY = '#f8b4b8'; LIP = '#f27c8e'; BONE = '#f4ead0'; THROAT = '#c8ff4a'
INSIDE = '#3a0a1c'; FLESH = '#c03a58'; FLESH_D = '#8a1c38'; HOLE = '#20040c'; BROW = '#8a1838'; STEEL = '#cfd2e8'
BRONZE = '#d8a040'; WOOD = '#8a5a36'; RAG = '#d83040'; IRIS = '#ffd23a'; TONGUE = '#ff7aa0'
S = 2.34
V = Vector

# per pose: spine control points (from below the floor up towards the neck), head centre, head pitch (0: the mouth faces
# forward, > 0 tips it down, < 0 up), head roll, mouth open (0..1), mood, throat glow, spines raised, drool
POSES = {
    'idle':     dict(spine=[(0, 0, -0.6), (0, 0.05, 0.7), (0, 0.26, 1.55), (0, 0.32, 2.3)], H=(0, -0.3, 3.3), hp=0.1, open=0.4, mood='idle', drool=0.5),
    'windup':   dict(spine=[(0, 0, -0.6), (0, 0.1, 0.7), (0, 0.45, 1.55), (0, 0.85, 2.45)], H=(0, 0.62, 3.58), hp=-0.25, open=0.2, mood='windup', spines=0.7),
    'bite':     dict(spine=[(0, 0, -0.6), (0, 0.0, 0.6), (0, -0.35, 1.5), (0, -1.15, 2.0)], H=(0, -2.25, 1.95), hp=0.2, open=1.0, mood='bite', drool=1.0,
                     spines=0.5),
    'spit':     dict(spine=[(0, 0, -0.6), (0, 0.05, 0.7), (0, 0.3, 1.6), (0, 0.4, 2.5)], H=(0, -0.1, 3.45), hp=-0.85, open=0.85, mood='spit', glow=1.0),
    'submerge': dict(spine=[(0, 0, -3.2), (0, 0.05, -2.2), (0, 0.1, -1.3)], H=(0, 0.0, -0.32), hp=-0.12, open=0.3, mood='submerge'),
    'emerge':   dict(spine=[(0, 0, -0.6), (0, 0, 0.95), (0, 0, 2.0), (0, 0.05, 2.85)], H=(0, -0.05, 3.85), hp=-1.12, open=0.9, mood='emerge', spines=1.0,
                     glow=0.4),
    'recover':  dict(spine=[(0, 0, -0.6), (0, 0.05, 0.6), (0.15, -0.12, 1.45), (0.45, -0.75, 1.75)], H=(0.75, -1.55, 1.3), hp=0.45, roll=0.35, open=0.3,
                     mood='tired', drool=0.6, tongue=1.0),
    'roar':     dict(spine=[(0, 0, -0.6), (0, 0.1, 0.7), (0, 0.34, 1.7), (0, 0.42, 2.7)], H=(0, -0.1, 3.75), hp=-0.38, open=1.0, mood='roar', spines=1.0,
                     glow=0.5, drool=0.7),
    'hit':      dict(spine=[(0, 0, -0.6), (0, 0.1, 0.6), (0, 0.34, 1.45), (0, 0.6, 2.2)], H=(0, 0.5, 3.12), hp=-0.18, open=0.25, mood='hit', hit=1.0),
}
HEAD_C = (0, 0.1, 0.05)
HEAD_R = (1.52, 1.3, 1.4)
BODY_R = 1.02


def _desc(o):
    for c in o.children:
        yield c
        yield from _desc(c)


def _frames(C, up0=(0, 1, 0)):
    """Tangents and parallel-transported normals (starting from up0, the back) along a polyline."""
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    N = np.array(up0, float); N = N - T[0] * np.dot(N, T[0]); N /= np.linalg.norm(N)
    Ns = []
    for i in range(len(C)):
        if i:
            N = N - T[i] * np.dot(N, T[i]); N /= np.linalg.norm(N) + 1e-9
        Ns.append(N.copy())
    return T, np.array(Ns)


def _body(g, pts, radii, M, seg_len=0.55):
    """The segmented worm body: rings swept along the spine, each segment swelling a little, dark grooves between the
    segments, and pale belly plates down the front (the side away from the back normal). Returns the spine samples, their
    tangents, back normals, arc lengths and radii."""
    P = np.array(pts, float); R = np.array(radii, float)
    Sp = spline(np.hstack([P, R[:, None]]), 10)
    C, Rr = Sp[:, :3], Sp[:, 3]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    n = max(30, int(s[-1] / 0.04))                                          # resample evenly so the segments are even
    ss = np.linspace(0, s[-1], n)
    C = np.stack([np.interp(ss, s, C[:, k]) for k in range(3)], -1); Rr = np.interp(ss, s, Rr)
    T, N = _frames(C)
    segs = 40
    bm = bmesh.new()
    rings, kinds = [], []
    for i in range(n):
        f = ((s[-1] - ss[i]) / seg_len) % 1.0                               # segments counted down from the head
        groove = f < 0.1 or f > 0.95
        swell = 1 + 0.075 * math.sin(math.pi * f) ** 0.7 - (0.05 if groove else 0)
        b = np.cross(T[i], N[i])
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            d = math.cos(a) * N[i] + math.sin(a) * b
            ring.append(bm.verts.new(tuple(C[i] + d * Rr[i] * swell)))
        rings.append(ring); kinds.append(groove)
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(segs):
            j = (k + 1) % segs
            face = bm.faces.new((r0[k], r0[j], r1[j], r1[k]))
            a = (k + 0.5) / segs * math.tau                                 # a = pi is the belly (away from the back)
            belly = abs(a - math.pi) < 0.9
            back = abs(a - math.pi) > math.pi - 0.62
            face.material_index = 1 if kinds[i] else (2 if belly else (3 if back else 0))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    ob = _finish('body', bm, M['skin'], **_kw(dict(parent=g, subsurf=1)), weld=False)
    ob.data.materials.append(M['groove']); ob.data.materials.append(M['belly']); ob.data.materials.append(M['dorsal'])
    return C, T, N, ss, Rr


def _open_lathe(material, profile, parent, loc=(0, 0, 0), segs=32, name='lathe', **kw):
    """A surface of revolution round z with no caps (a funnel or a collar you can look into)."""
    bm = bmesh.new()
    rings = [[(math.cos(a) * r, math.sin(a) * r, z) for a in np.linspace(0, math.tau, segs, endpoint=False)] for r, z in profile]
    _rings(bm, rings, False, False)
    return _finish(name, bm, material, **_kw(dict(parent=parent, loc=loc, **kw)), weld=False, recalc=False)


def _sword(parent, base, direction, side_vec, M, length=1.5):
    """An old sword stuck in the hide: base is where the blade enters, direction points out along the grip."""
    d = V(direction).normalized(); sv = V(side_vec); sv = (sv - d * sv.dot(d)).normalized(); y = d.cross(sv)
    n = node('sword', parent, tuple(V(base) - d * 0.25), Matrix((sv, y, d)).transposed().to_euler())
    plate(M['steel'], [(-0.15, 0.0), (0.15, 0.0), (0.14, length * 0.6), (-0.14, length * 0.6)], 0.06, parent=n, bevel=0.02)
    plate(M['steel_d'], [(-0.025, 0.0), (0.025, 0.0), (0.025, length * 0.58), (-0.025, length * 0.58)], 0.08, parent=n)
    box(M['bronze'], (0.78, 0.16, 0.14), parent=n, loc=(0, 0, length * 0.62), bevel=0.045)
    for sd in (-1, 1):
        ball(M['bronze'], 0.1, parent=n, loc=(sd * 0.4, 0, length * 0.62))
    limb(M['wood'], (0, 0, length * 0.64), (0, 0, length * 0.88), 0.08, parent=n)
    for k in range(3):
        torus(M['bronze'], 0.085, 0.02, parent=n, loc=(0, 0, length * (0.68 + 0.07 * k)), segs=10, msegs=5)
    ball(M['bronze'], 0.14, parent=n, loc=(0, 0, length * 0.92))


def _spear(parent, base, direction, M, length=2.6):
    """An old spear stuck in the hide, with a tattered red pennant near its butt end."""
    d = V(direction).normalized()
    n = node('spear', parent, tuple(V(base) - d * 0.3), d.to_track_quat('Z', 'Y').to_euler())
    limb(M['wood'], (0, 0, 0.1), (0, 0, length), 0.08, parent=n)
    torus(M['bronze'], 0.1, 0.035, parent=n, loc=(0, 0, 0.32), segs=10, msegs=6)
    ball(M['bronze'], 0.11, parent=n, loc=(0, 0, length))

    def fn(u, v):
        x = 0.06 + u * 0.66 * (1 - 0.3 * v)
        notch = 0.14 * u * u * (1 if int(v * 2.99) % 2 else -0.3)
        return (x - notch, 0.06 * math.sin(u * 5 + v * 2), length - 0.14 - v * 0.5 - 0.14 * u * u)
    surface(M['rag'], fn, 8, 6, thickness=0.035, parent=n)


def _arrow(parent, base, direction, M, length=1.0):
    """An old arrow stuck in the hide, with red and white fletching."""
    d = V(direction).normalized()
    n = node('arrow', parent, tuple(V(base) - d * 0.15), d.to_track_quat('Z', 'Y').to_euler())
    limb(M['wood'], (0, 0, 0), (0, 0, length), 0.04, parent=n)
    for k in range(3):
        a = k / 3 * math.tau
        plate(M['rag'] if k else M['bone'], [(0.0, length - 0.32), (0.16, length - 0.2), (0.16, length + 0.02), (0.0, length - 0.06)], 0.02,
              parent=n, rot=(0, 0, a))


def build(root, p):
    name = p['pose']
    P = dict(roll=0.0, glow=0.0, spines=0.0, drool=0.0, hit=0.0, tongue=0.0); P.update(POSES[name])
    hit = P['hit']; mood = P['mood']
    M = dict(skin=mat(SKIN, 0.3, spec=0.75, coat=0.55, tex=0.12, ground=0.3), groove=mat(GROOVE, 0.4, spec=0.5, coat=0.3, tex=0.1, ground=0.3),
             dorsal=mat(DORSAL, 0.3, spec=0.75, coat=0.55, tex=0.12, ground=0.3),
             belly=mat(BELLY, 0.35, spec=0.6, coat=0.4, tex=0.1, ground=0.25), lip=mat(LIP, 0.25, spec=0.8, coat=0.6, tex=0.04, ground=0),
             bone=mat(BONE, 0.4, spec=0.5, tex=0.06, ground=0), inside=flat(INSIDE, 0.6), steel=mat(STEEL, 0.28, metal=0.75, tex=0.1, ground=0),
             steel_d=mat('#8a8cab', 0.35, metal=0.7, tex=0.1, ground=0),
             bronze=mat(BRONZE, 0.35, metal=0.7, tex=0.05, ground=0), wood=mat(WOOD, 0.7, tex=0.3, ground=0), rag=mat(RAG, 0.7, sheen=0.4, tex=0.2, ground=0),
             drool=mat('#e8ffa8', 0.15, spec=0.8, coat=0.5, emit='#c8ff4a', estr=0.6, tex=0, ground=0),
             flesh=mat(FLESH, 0.35, spec=0.6, coat=0.3, tex=0.2, ground=0.2), flesh_d=mat(FLESH_D, 0.45, spec=0.4, tex=0.2, ground=0.2),
             brow=mat(BROW, 0.35, spec=0.6, coat=0.4, tex=0.05, ground=0), tongue=mat(TONGUE, 0.3, spec=0.6, coat=0.4, tex=0, ground=0))

    g = node('g', root, (0, hit * 0.2, 0), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    H = V(P['H']); hp = P['hp']
    hrot = Euler((hp + hit * 0.1, P['roll'], hit * 0.1))
    Rh = hrot.to_matrix()
    neck = H + Rh @ V((0, 0.3, -0.6))
    pts = [tuple(q) for q in P['spine']] + [tuple(neck)]
    radii = [BODY_R * k for k in (1.0, 0.99, 0.95, 0.9, 0.88)][:len(pts) - 1] + [BODY_R * 0.86]
    C, T, N, ss, Rr = _body(g, pts, radii, M)

    # the ring of torn flesh on the floor, and the dark hole inside it
    i0 = int(np.argmin(np.abs(C[:, 2])))
    r_body = Rr[i0] * 1.08 if abs(C[i0, 2]) < 0.2 else 0.0
    _ring(g, max(r_body, _head_section(H) + 0.04, 1.0), M)

    # barbed bone spines down the back, and the weapons stuck in the hide
    above = [i for i in range(len(C)) if C[i, 2] > 0.4 and ss[i] < ss[-1] - 0.55]
    sp = P['spines']
    if len(above) > 6:
        ks = np.linspace(above[0], above[-1], 6).astype(int)
        for j, i in enumerate(ks):
            out = V(N[i]); t = V(T[i]); bn = V(np.cross(T[i], N[i]))
            base = V(C[i]) + out * Rr[i] * 0.84
            L = 0.68 + 0.12 * (j % 2) + 0.1 * j / 5 + 0.22 * sp
            tip = base + out * L - t * (0.42 - 0.26 * sp)
            spike(M['bone'], tuple(base), tuple(tip), 0.25, parent=g, bend=tuple(t * 0.1), segs=12)
            for sd in (-1, 1):                                             # a barb on each side, hooking down
                mid = base + (tip - base) * 0.42
                spike(M['bone'], tuple(mid), tuple(mid + bn * sd * 0.26 - t * 0.16 + out * 0.04), 0.075, parent=g, segs=8)
        mi = above[len(above) // 2]
        anchor('back', g, tuple(V(C[mi]) + V(N[mi]) * (Rr[mi] + 0.25)))

        def on(i, ang):                                                    # a point on the hide, ang round from the back
            b = np.cross(T[i], N[i])
            d = math.cos(ang) * N[i] + math.sin(ang) * b
            return V(C[i]) + V(d) * Rr[i] * 0.95, V(d)
        n_ = len(above)
        i1, i2, i3 = above[int(n_ * 0.62)], above[int(n_ * 0.28)], above[int(n_ * 0.82)]
        p1, d1 = on(i1, 1.05); _sword(g, p1, d1 + V(T[i1]) * 0.45, V(T[i1]), M, 1.9)
        p2, d2 = on(i2, -1.1); _sword(g, p2, d2 + V(T[i2]) * 0.35 + V((0, 0, 0.3)), V((0, 0, 1)), M, 1.6)
        p3, d3 = on(i3, -0.5); _spear(g, p3, d3 * 0.7 + V(T[i3]) * 0.8, M, 2.35)
    else:
        anchor('back', g, tuple(H + Rh @ V((0, 1.0, 0.6))))

    # the head: a big round head with the sucker mouth in front and the eyes bulging on top
    head = node('head', g, tuple(H), hrot)
    hb = ball(M['skin'], HEAD_R, parent=head, loc=HEAD_C, segs=44)
    # a crest of bone spines down the back of the head
    for j, (a, L) in enumerate(((0.3, 0.5), (0.72, 0.66), (1.14, 0.7), (1.56, 0.62), (1.98, 0.5))):
        c = V(HEAD_C) + V((0, math.sin(a) * HEAD_R[1] * 0.9, math.cos(a) * HEAD_R[2] * 0.9))
        out = V((0, math.sin(a) * HEAD_R[2], math.cos(a) * HEAD_R[1])).normalized()
        tip = c + out * (L + 0.18 * sp) + V((0, 0.12, -0.16))
        spike(M['bone'], tuple(c), tuple(tip), 0.21, parent=head, segs=10, bend=(0, 0, 0.06))
    # two old arrows stuck in the back of its head
    for sd, a, b in ((-1, 0.95, 0.55), (1, 1.35, 0.45)):
        c = V(HEAD_C) + V((sd * math.sin(b) * HEAD_R[0], math.sin(a) * math.cos(b) * HEAD_R[1], math.cos(a) * math.cos(b) * HEAD_R[2])) * 0.96
        d = (c - V(HEAD_C)).normalized() + V((0, 0.3, 0.25 - 0.3 * sd))
        _arrow(head, c, d, M)
    # darker crimson spots on the back of the head
    bf = _BackFace(head, HEAD_C, HEAD_R)
    for (x, z, r) in ((-0.62, 0.42, 0.2), (0.55, 0.72, 0.16), (0.72, 0.05, 0.22), (-0.45, -0.3, 0.15), (-0.95, 0.0, 0.12), (0.38, -0.42, 0.12),
                      (-0.3, 0.92, 0.12), (1.0, 0.5, 0.1)):
        bf.shape(ellipse(x, z, r, r * 0.9, n=24), M['dorsal'], 'spot')
    _mouth(g, head, hb, H, Rh, P, M)
    _eyes(g, H, Rh, hp, mood, M)
    _clip(root)


class _BackFace(Face):
    """A Face painted on the back of the ellipsoid (x and z as seen from behind)."""
    def at(self, x, z, d=0.0):
        p = super().at(-x, z, d) - self.c
        return self.c + np.array([p[0], -p[1], p[2]])


def _head_section(H):
    """Half-width of the head where it crosses the floor (for the flesh ring when the head is sunk)."""
    zc = H.z + HEAD_C[2]
    if zc - HEAD_R[2] > 0: return 0.0
    return HEAD_R[0] * math.sqrt(max(0.0, 1 - (zc / HEAD_R[2]) ** 2))


def _mouth(g, head, hb, H, Rh, P, M):
    """The lamprey mouth on the front of the head: a fat sucker of a lip, a dark funnel of a throat with a glowing
    acid-green core, two rows of bone teeth pointing inwards, and acid drool hanging from the lower lip."""
    op = P['open']; Rm = 0.46 + 0.38 * op
    mc = V((0, HEAD_C[1] - HEAD_R[1] * 0.86, -0.36))
    mrot = Euler((math.pi / 2 - 0.12, 0, 0))                                 # local +z points out of the mouth, a little up
    Rmo = mrot.to_matrix()
    m = node('mouth', head, tuple(mc), mrot)
    # hollow the head out behind the mouth, then line the hollow with a dark funnel down to the throat
    cutter = ball(None, (Rm + 0.04, Rm + 0.04, 0.9), parent=m, loc=(0, 0, -0.25), segs=32, name='mouthcut')
    cut(hb, cutter)
    _open_lathe(M['inside'], [(Rm + 0.1, 0.12), (Rm + 0.02, 0.0), (Rm * 0.82, -0.2), (Rm * 0.5, -0.46), (Rm * 0.2, -0.62), (0.01, -0.68)], m, segs=36)
    # sucker collar and the glossy lip on top
    torus(M['skin'], Rm + 0.2, 0.24 + 0.04 * op, parent=m, loc=(0, 0, -0.16), segs=44, msegs=12)
    torus(M['lip'], Rm + 0.06, 0.13 + 0.03 * op, parent=m, loc=(0, 0, 0.04), segs=44, msegs=12)
    ball(glow(THROAT, 2.0 + P['glow'] * 3.0, base='#a8e030'), (Rm * 0.42, Rm * 0.42, 0.12), parent=m, loc=(0, 0, -0.55), segs=20)
    ball(glow('#f4ffb8', 2.5 + P['glow'] * 3.5), (Rm * 0.18, Rm * 0.18, 0.06), parent=m, loc=(0, 0, -0.5), segs=12)
    if P['glow'] > 0.5:                                                    # the acid welling up the throat
        _open_lathe(glow(THROAT, 1.2 + P['glow']), [(Rm * 0.48, -0.42), (Rm * 0.62, -0.3), (Rm * 0.72, -0.16)], m, segs=36, name='acid')
    # two rows of bone teeth pointing in towards the throat
    for row, (n, r, L, w, z0) in enumerate(((16, Rm * 0.98, 0.17 + 0.1 * op, 0.075, -0.02), (12, Rm * 0.7, 0.12 + 0.06 * op, 0.06, -0.24))):
        for i in range(n):
            a = (i + 0.5 * row) / n * math.tau
            c = V((math.cos(a) * r, math.sin(a) * r, z0))
            inward = V((-math.cos(a), -math.sin(a), 0))
            tip = c + inward * L + V((0, 0, 0.05 - 0.1 * row))
            spike(M['bone'], tuple(c - inward * 0.04), tuple(tip), w, parent=m, segs=8)
    anchor('mouth', m, (0, 0, 0.1))
    anchor('throat', m, (0, 0, -0.5))

    def gpt(local):                                                        # mouth space -> g space
        return H + Rh @ (mc + Rmo @ V(local))
    # acid drool hanging from the lower lip, straight down
    if P['drool']:
        for k, (a, L) in enumerate(((-1.95, 0.5), (-1.45, 0.85), (-1.1, 0.38))):
            if k == 1 and P['drool'] < 0.8: L = 0.55
            p0 = gpt((math.cos(a) * (Rm + 0.1), math.sin(a) * (Rm + 0.1), 0.1))
            bot = max(0.08, p0.z - L)
            pts = [p0, V((p0.x, p0.y - 0.04, (p0.z + bot) / 2 + 0.05)), V((p0.x, p0.y - 0.05, bot))]
            tube(M['drool'], [tuple(q) for q in pts], [0.06, 0.04, 0.035], parent=g, segs=8)
            ball(M['drool'], (0.075, 0.075, 0.09), parent=g, loc=tuple(pts[-1] - V((0, 0, 0.04))))
    if P['tongue']:                                                        # a tongue lolling out over the lower lip, flopping down
        t0 = gpt((0, -Rm * 0.2, -0.15)); t1 = gpt((0.06, -Rm - 0.3, 0.55))
        t1.z = max(t1.z, 0.26); t2 = t1 + V((0.1, -0.35, 0)); t2.z = max(0.22, t1.z - 0.3)
        tube(M['tongue'], [tuple(t0), tuple(t1), tuple(t2)], [0.22, 0.22, 0.19], parent=g, segs=14, flat=0.42)


def _ring(g, r, M):
    """A lumpy ring of torn flesh round the hole, with ragged flaps curling out over the floor."""
    segs, msegs = 56, 12
    rings = []
    for i in range(segs + 1):
        a = i / segs * math.tau
        lump = 1 + 0.2 * math.sin(a * 5 + 0.7) * math.cos(a * 3 - 0.4)
        mr = 0.24 * lump
        rings.append([(math.cos(a) * (r + 0.24 + mr * math.cos(b)), math.sin(a) * (r + 0.24 + mr * math.cos(b)), 0.1 + mr * 0.8 * math.sin(b))
                      for b in np.linspace(0, math.tau, msegs, endpoint=False)])
    bm = bmesh.new()
    _rings(bm, rings, False, False)
    _finish('ring', bm, M['flesh'], **_kw(dict(parent=g, subsurf=1)))
    lathe(flat(HOLE, 0.8, spec=0.1), [(0.001, 0.015), (r + 0.3, 0.015), (r + 0.3, 0.03), (0.001, 0.03)], parent=g, segs=48)
    for i in range(10):                                                     # torn flaps of skin round the edge
        a = (i + 0.3) / 10 * math.tau + 0.15 * math.sin(i * 2.3)
        w = 0.26 + 0.08 * (i % 3)
        c, s_ = math.cos(a), math.sin(a)
        out = V((c, s_, 0)); side = V((-s_, c, 0))
        base = out * (r + 0.42) + V((0, 0, 0.12))
        L = 0.36 + 0.14 * ((i * 7) % 3) / 2

        def fn(u, v, base=base, out=out, side=side, w=w, L=L):
            x = (u - 0.5) * 2 * w * (1 - 0.75 * v)
            return tuple(base + side * x + out * (L * v) + V((0, 0, 0.06 - 0.1 * v * v + 0.05 * math.sin(u * math.pi))))
        surface(M['flesh_d'], fn, 5, 4, thickness=0.06, parent=g, subsurf=1)
    for i in range(7):                                                      # a few bone shards and gore lumps on the rim
        a = (i * 0.9 + 0.4) % math.tau
        c, s_ = math.cos(a), math.sin(a)
        ball(M['flesh_d'], (0.16, 0.14, 0.1), parent=g, loc=(c * (r + 0.55), s_ * (r + 0.55), 0.3), rot=(0, 0, a))
        if i % 2 == 0:
            b0 = V((c * (r + 0.4), s_ * (r + 0.4), 0.3))
            spike(M['bone'], tuple(b0), tuple(b0 + V((c * 0.3, s_ * 0.3, 0.28))), 0.07, parent=g, segs=8)


def _eyes(g, H, Rh, hp, mood, M):
    """Two big angry eyes bulging on top of the head under heavy brow ridges. The eyes pitch only part of the way with
    the head, so they keep glaring at the player even when the head is thrown back."""
    ep = hp * 0.4
    for side in (-1, 1):
        loc = H + Rh @ V((side * 0.64, -0.5, 1.02))
        en = node('eye', g, tuple(loc), Euler((ep, 0, side * 0.16)))
        ER = (0.56, 0.48, 0.58)
        ball(M['skin'], ER, parent=en, segs=32)
        f = Face(en, (0, 0, 0), ER)
        x = side * 0.015
        if mood == 'hit':
            f.shape(ellipse(x, 0.0, 0.42, 0.45), flat('#f4c0c8', 0.6), 'lidskin')
            f.closed(x, 0.02, 0.29, 0.31, '>' if side < 0 else '<', width=0.13)
        else:
            lid, tilt, lower, look = dict(idle=(0.33, 0.8, 0.12, (0, -0.25)), windup=(0.42, 0.9, 0.18, (0, -0.15)), bite=(0.24, 0.85, 0.1, (0, -0.35)),
                                          spit=(0.3, 0.8, 0.1, (0, 0.0)), submerge=(0.3, 0.8, 0.14, (side * -0.5, -0.2)),
                                          emerge=(0.12, 0.6, 0.0, (0, 0.3)), tired=(0.5, -0.4, 0.0, (0, -0.5)), roar=(0.1, 0.75, 0.0, (0, 0.0)))[mood]
            f.eye(x, 0.0, 0.38, 0.42, iris=IRIS, iris2='#fff6a0', glowing=0.3, pupil='#2a0614', look=look, lid=lid, tilt=tilt, lower=lower,
                  iris_size=0.7, pupil_size=0.42, lash=0.5)
        # a heavy brow ridge: a thick lump of hide over each eye, slanted into a scowl (worried when hit or tired)
        ang = {'hit': -0.5, 'tired': -0.45, 'emerge': 0.4, 'roar': 0.75, 'submerge': 0.9}.get(mood, 0.85)
        inner = loc + Rh @ V((-side * 0.42, -0.36, 0.44 - ang * 0.24))
        outer = loc + Rh @ V((side * 0.5, -0.16, 0.46 + ang * 0.16))
        midp = (inner + outer) / 2 + Rh @ V((0, -0.12, 0.12))
        tube(M['brow'], [tuple(inner), tuple(midp), tuple(outer)], [0.18, 0.19, 0.12], parent=g, segs=14)
    anchor('eyes', g, tuple(H + Rh @ V((0, -0.98, 1.02))))


def _clip(root):
    """Cut everything below the floor away (the worm rises out of a hole; the sprite has no floor to hide it)."""
    bpy.context.view_layer.update()
    cutter = None
    for o in list(_desc(root)):
        if o.type != 'MESH' or o.hide_render: continue
        zs = [(o.matrix_world @ V(c)).z for c in o.bound_box]
        if max(zs) < 0.0:
            o.hide_render = True
            continue
        if min(zs) < -0.005:
            if cutter is None:
                cutter = box(None, (400, 400, 200), name='floorcut', parent=root, loc=(0, 0, -100.0))
                cutter.hide_render = True; cutter.display_type = 'WIRE'
            m = o.modifiers.new('floor', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = cutter; m.solver = 'EXACT'
