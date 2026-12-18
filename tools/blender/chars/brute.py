"""Vault Brute, chibi style (see STYLE.md): a big grumpy boulder golem. Its body is chiselled grey-brown stone (faceted,
cracked into plates), with boulders heaped on its shoulders and two enormous rock fists. A huge stone head with stubby
iron horns, an underbite with two tusks and a heavy scowl sits on a barrel body; in the chest a red heart-core glows in
an iron-dark socket, and glowing red seams crack outwards from it through the stone. Short legs; two little chimney
stacks smoulder on its back.

Frames
  idle      standing hunched, huge fists hanging at its sides, scowling.
  walk0-3   stompy waddle: body rocks over the planted foot, fists swing. Suggested speed: one full cycle per 1.05 s.
  windup    both fists hauled up beside its head, chest out, core blazing, roaring: "the slam is coming".
            (Used for both the close slam and the ranged shockwave.)
  attack    the slam: bent forward with both fists driven into the ground in front of it, teeth gritted.
  recover   puffing, heaving itself back up, fists still low and dragging: the punish window after a slam.
  hit       wince: >_< eyes, squashed, rocked back with the fists flung out.

Anchors
  core    the heart-core in the chest.
  eye     between the eyes.
  handL / handR   centre of each fist (charge glow while raised, dust / sparks / shockwave origin on the slam).

SPEC sets target_z so the feet point sits 81% down the cell (not the usual 85%): read ax/ay from the meta.
The core, seams, stack tips and eyes glow in the sprite; the game can still pulse an additive glow on 'core'.
"""
import math, random
import lib
from lib import *

SPAN = 88
SPEC = dict(id='brute', span=SPAN, density=2.2, target_z=0.31 * SPAN / 10 / math.cos(math.radians(30)), look='toon', samples=48)

# pitch: torso lean (+ forwards), fist: (|x|, y, z) of the fists, head: nod (+ down), hot: core heat, squat, face
POSE = dict(idle=dict(pitch=0.08, fist=(2.55, -0.1, 1.62), head=0.05, hot=0.45, squat=0.0, face='idle'),
            windup=dict(pitch=-0.2, fist=(2.5, 0.2, 4.0), head=-0.22, hot=1.0, squat=0.3, face='roar'),
            attack=dict(pitch=0.5, fist=(1.25, -1.5, 1.1), head=-0.35, hot=0.55, squat=0.4, face='grit'),
            recover=dict(pitch=0.3, fist=(2.2, -0.75, 1.55), head=0.12, hot=0.2, squat=0.15, face='puff'),
            hit=dict(pitch=-0.18, fist=(2.25, 0.0, 2.35), head=-0.1, hot=0.6, squat=0.0, face='hit'))

FRAMES = [('idle', dict(pose='idle'))]
FRAMES += [(f'walk{i}', dict(pose='idle', walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pose='windup')), ('attack', dict(pose='attack')), ('recover', dict(pose='recover')), ('hit', dict(pose='hit', hit=1.0))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

STONE = '#8c8078'; STONE_D = '#685e5c'; STONE_L = '#aca298'; IRON = '#4e4c6a'; IRON_L = '#8a88a8'; RED = '#ff2a44'
TUSK = '#fff0d6'; BROW = '#2c1024'
S = 1.12                        # overall scale (keeps the old sprite's size)
HIP = 0.95
TORSO_C, TORSO_R = (0, 0, 1.05), (1.45, 1.12, 1.2)
HEAD_C, HEAD_R = (0, -0.12, 3.05), (1.62, 1.32, 1.4)


def _heart(cx, cz, s):
    t = np.linspace(0, math.tau, 48, endpoint=False)
    return np.stack([cx + s * 16 * np.sin(t) ** 3 / 16, cz + s * (13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)) / 16], -1)


def _rock(material, r, parent, loc=(0, 0, 0), rot=(0, 0, 0), sub=2, jit=0.07, inward=False, seed=0, name='rock'):
    """A chiselled stone lump: a flat-shaded icosphere with jittered vertices (inward only where a face is painted on)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    rng = random.Random(seed)
    rx, ry, rz = (r, r, r) if np.isscalar(r) else r
    for v in bm.verts:
        k = 1 + (rng.uniform(-jit, 0.0) if inward else rng.uniform(-jit, jit))
        v.co.x *= rx * k; v.co.y *= ry * k; v.co.z *= rz * k
    return lib._finish(name, bm, material, **lib._kw(dict(parent=parent, loc=loc, rot=rot), smooth=False))


def _jag(p0, p1, n=4, amp=0.06, seed=0):
    """A jagged crack from p0 to p1 (face coordinates)."""
    rng = random.Random(seed)
    (x0, z0), (x1, z1) = p0, p1
    nx, nz = -(z1 - z0), x1 - x0; L = math.hypot(nx, nz) or 1.0
    return [(x0 + (x1 - x0) * t + nx / L * (rng.uniform(-amp, amp) if 0 < i < n else 0),
             z0 + (z1 - z0) * t + nz / L * (rng.uniform(-amp, amp) if 0 < i < n else 0)) for i, t in enumerate(np.linspace(0, 1, n + 1))]


def build(root, p):
    P = POSE[p['pose']]; walk = p.get('walk'); hit = p.get('hit', 0.0); mood = P['face']
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    sw = math.sin(ph) * amp
    stone = mat(STONE, 0.85, tex=0.35, ground=0.3); stone_d = mat(STONE_D, 0.85, tex=0.35, ground=0.3); stone_l = mat(STONE_L, 0.8, tex=0.3, ground=0.1)
    iron = mat(IRON, 0.4, metal=0.5, tex=0.3, ground=0.1); iron_l = mat(IRON_L, 0.35, metal=0.6, tex=0.2, ground=0)
    red = glow(RED, 2.0 + P['hot'] * 2.0, base='#e0203a'); seam = glow(RED, 1.6 + P['hot'] * 1.6, base='#c81c34'); ember = glow('#ff8a5a', 2.5)
    crack = flat('#2a1a24', 0.8, spec=0.05)

    g = node('g', root, (0, hit * 0.3, hit * 0.15), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    hip = Vector((0, 0, HIP - P['squat'] * 0.35 + abs(math.cos(ph)) * 0.08 * amp))
    rot = (P['pitch'], sw * 0.07, -sw * 0.05)
    Rt = Euler(rot).to_matrix()
    W = lambda v: hip + Rt @ Vector(v)
    torso = node('torso', g, hip, rot)

    # stubby legs and chunky stone feet
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        fy = -s * 0.45 - (0.3 if P['squat'] and side < 0 else 0); fz = 0.32 + max(0.0, math.cos(ph + (0 if side < 0 else math.pi))) * 0.25 * amp
        fx = side * (0.85 + P['squat'] * 0.25)
        limb(stone_d, W((side * 0.7, 0, 0.3)), (fx, fy, fz + 0.2), 0.5, 0.46, parent=g)
        _rock(stone, (0.64, 0.8, 0.4), g, (fx, fy - 0.12, fz), (-s * 0.2, 0, 0), sub=1, jit=0.08, seed=10 + side)
        for k in (-1, 0, 1):
            _rock(stone_l, (0.18, 0.16, 0.15), g, (fx + k * 0.3, fy - 0.85, fz - 0.12), sub=1, jit=0.1, seed=20 + k + side * 5)

    # barrel body of chiselled stone with an iron belly band, the heart-core and red seams cracking out from it
    _rock(stone, TORSO_R, torso, TORSO_C, sub=3, jit=0.05, inward=True, seed=1)
    torus(iron, 1.44, 0.17, parent=torso, loc=(0, 0, 0.55), scale=(1, 0.8, 1))
    for k in range(-3, 4):
        a = k * 0.32
        ball(iron_l, 0.09, parent=torso, loc=(math.sin(a) * 1.52, -math.cos(a) * 1.22, 0.55))
    for (x, y, z, r, sd) in ((0.75, 0.75, 1.75, 0.4, 3), (-0.85, 0.6, 1.5, 0.34, 4), (0.0, 1.0, 1.1, 0.36, 5), (-1.2, -0.2, 1.75, 0.3, 6)):
        _rock(stone_l, (r, r * 0.9, r * 0.7), torso, (x, y, z), (0.3, -x * 0.4, sd), sub=1, jit=0.12, seed=sd)     # loose plates / chunks
    f = Face(torso, TORSO_C, TORSO_R)
    f.shape(_heart(0, 0.25, 0.66), flat('#2a1430', 0.7, spec=0.05), 'socket')
    f.shape(_heart(0, 0.25, 0.48), red, 'core')
    f.shape(_heart(-0.12, 0.38, 0.14), glow('#ffd0d4', 3.0), 'core_hl')
    f.stroke(list(_heart(0, 0.25, 0.74)[::3]) + [tuple(_heart(0, 0.25, 0.74)[0])], 0.05, seam, 'seam_ring', taper=(1, 1, 1), res=1)
    for k, (a, L) in enumerate(((0.5, 0.75), (1.35, 0.6), (2.3, 0.7), (3.6, 0.65), (4.4, 0.8), (5.5, 0.6))):     # seams cracking outwards
        x0, z0 = 0.62 * math.cos(a), 0.25 + 0.58 * math.sin(a)
        x1, z1 = (0.62 + L) * math.cos(a), 0.25 + (0.58 + L) * math.sin(a)
        f.stroke(_jag((x0, z0), (x1, z1), 4, 0.07, seed=k), 0.07, seam, 'seam', taper=(1.0, 0.9, 0.35))
    for k, (p0, p1) in enumerate((((-1.2, 0.0), (-0.75, -0.75)), ((1.25, 0.6), (0.95, 1.05)), ((0.5, -0.55), (1.05, -0.8)))):   # dark cracks
        f.stroke(_jag(p0, p1, 3, 0.08, seed=30 + k), 0.05, crack, 'crack', taper=(1.0, 0.8, 0.3))
    anchor('core', torso, tuple(f.at(0, 0.2, 0.05)))
    # chimney stacks on the back
    for side in (-1, 1):
        b = (side * 0.6, 0.85, 1.75)
        limb(iron, b, (side * 0.75, 1.15, 2.75), 0.26, 0.22, parent=torso)
        torus(iron_l, 0.25, 0.08, parent=torso, loc=(side * 0.75, 1.15, 2.75), rot=(-0.3, side * 0.15, 0))
        ball(ember, (0.17, 0.17, 0.08), parent=torso, loc=(side * 0.75, 1.17, 2.78))

    # arms: short and thick, ending in enormous rock fists; boulders heaped on the shoulders
    fx, fy, fz = P['fist']
    for side in (-1, 1):
        s = math.sin(ph + (math.pi if side < 0 else 0)) * amp
        fist = Vector((side * fx, fy - s * 0.5, fz + abs(s) * 0.1))
        sh = W((side * 1.38, 0, 1.6))
        el = (sh + fist) / 2 + Vector((side * 0.35, 0.25, 0))
        tube(stone_d, [tuple(sh), tuple(el), tuple(fist)], [0.46, 0.44, 0.55], parent=g, segs=8)
        _rock(stone_d, (0.5, 0.46, 0.44), g, tuple(el), (0.4, side, 0.2), sub=1, jit=0.1, seed=40 + side)          # elbow knob
        _rock(stone, (0.9, 0.82, 0.74), g, tuple(sh + Vector((side * 0.12, 0, 0.12))), (0.2, side * 0.3, 0.5), sub=2, jit=0.09, seed=50 + side)   # boulder
        _rock(stone_l, (0.42, 0.38, 0.34), g, tuple(sh + Vector((side * 0.35, -0.15, 0.72))), (0.5, 0.2, side), sub=1, jit=0.12, seed=60 + side)
        _rock(stone, (0.3, 0.28, 0.25), g, tuple(sh + Vector((-side * 0.2, 0.3, 0.68))), (0.1, 0.6, side), sub=1, jit=0.12, seed=70 + side)
        limb(seam, tuple(sh + Vector((side * 0.55, -0.62, 0.35))), tuple(sh + Vector((side * 0.85, -0.42, -0.1))), 0.035, parent=g)   # a glowing crack
        d = (fist - el).normalized()
        torus(iron, 0.56, 0.14, parent=g, loc=tuple(fist - d * 0.62), rot=tuple(d.to_track_quat('Z', 'Y').to_euler()))
        fn = node('fist', g, tuple(fist), d.to_track_quat('-Z', 'Y').to_euler())
        _rock(stone, (1.0, 0.92, 0.88), fn, sub=2, jit=0.08, seed=80 + side)
        for k in (-1.5, -0.5, 0.5, 1.5):                                                  # knuckles
            _rock(stone_l, (0.26, 0.24, 0.24), fn, (k * 0.38, -0.52, -0.7), sub=1, jit=0.1, seed=90 + int(k * 2) + side * 7)
        _rock(stone_l, (0.3, 0.26, 0.38), fn, (side * 0.85, -0.3, -0.18), sub=1, jit=0.1, seed=99 + side)     # thumb
        anchor('handL' if side < 0 else 'handR', fn)

    # the big stone head
    head = node('head', torso, HEAD_C, (P['head'] - P['pitch'] * 0.5 + hit * 0.15, 0, hit * 0.1))
    _rock(stone, HEAD_R, head, sub=3, jit=0.045, inward=True, seed=2)
    for k, (x, y, z, r) in enumerate(((0.95, 0.35, 0.95, 0.42), (-0.55, 0.85, 1.0, 0.36), (-1.2, -0.05, 0.7, 0.3), (0.35, 1.05, 0.6, 0.32), (0.1, 0.3, 1.32, 0.34))):
        _rock(stone_l, (r, r, r * 0.65), head, (x, y, z), (0.6 * (y > 0.5), -x * 0.6, k), sub=1, jit=0.12, seed=110 + k)     # rock lumps
    for side in (-1, 1):                                                                 # stubby iron horns
        spike(iron, (side * 0.98, 0.05, 0.85), (side * 1.62, -0.05, 1.7), 0.32, parent=head, bend=(side * 0.18, 0, -0.1))
        torus(iron_l, 0.26, 0.07, parent=head, loc=(side * 1.06, 0.04, 0.96), rot=(0, side * 0.75, 0))
    hf = Face(head, (0, 0, 0), HEAD_R)
    for k, (p0, p1) in enumerate((((-0.45, 1.25), (-0.2, 0.7)), ((0.95, 0.75), (1.3, 0.2)), ((-1.2, -0.2), (-0.95, -0.7)))):   # cracks in the stone
        hf.stroke(_jag(p0, p1, 3, 0.07, seed=120 + k), 0.06, crack, 'crack', taper=(1.0, 0.8, 0.3))
    iris = dict(iris=RED, iris2='#ffb07a', glowing=0.5, pupil='#1e0610', iris_size=0.78, pupil_size=0.46)
    for side in (-1, 1):
        x = side * 0.55
        if mood == 'hit':
            hf.closed(x, 0.12, 0.28, 0.28, '>' if side < 0 else '<', width=0.1)
            hf.brow(x, 0.5, 0.2, -0.25, 0.12, BROW, arch=0.0)
            continue
        lid, tilt, brow, look = dict(idle=(0.3, 0.65, 0.6, (0, 0)), roar=(0.05, 0.4, 0.75, (0, 0.3)), grit=(0.3, 0.7, 0.7, (0, -0.2)), puff=(0.42, -0.25, -0.15, (0, -0.4)))[mood]
        hf.eye(x, 0.12, 0.33, 0.38, lid=lid, tilt=tilt, look=look, **iris)
        hf.brow(x, 0.58 - lid * 0.3, 0.28, brow, 0.15, BROW, arch=0.0)
    mz = -0.5
    if mood == 'idle':
        hf.mouth(0, mz, 0.4, 0.12, 'frown', width=0.09)
    elif mood == 'roar':
        hf.mouth(0, mz + 0.08, 0.36, 0.42, 'open', teeth=True, curve=0.1)
    elif mood == 'grit':
        hf.mouth(0, mz + 0.04, 0.42, 0.2, 'open', teeth=True, tongue=False, curve=-0.2)
    elif mood == 'puff':
        hf.mouth(0, mz, 0.22, 0.2, 'o')
    else:
        hf.mouth(0, mz, 0.32, 0.14, 'wavy', width=0.08)
    # two tusks jutting up from the underbite
    tusk = mat(TUSK, 0.4, spec=0.4, tex=0.1, ground=0)
    for side in (-1, 1):
        b = hf.at(side * 0.33, mz - (0.33 if mood == 'roar' else 0.12), 0.0)
        spike(tusk, tuple(b), (b[0] + side * 0.05, b[1] - 0.12, b[2] + 0.42), 0.13, parent=head, bend=(0, -0.06, 0))
    anchor('eye', head, tuple(hf.at(0, 0.1, 0.05)))
