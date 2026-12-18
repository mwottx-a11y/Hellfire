"""Vault Brute, chibi style (see STYLE.md): a big grumpy boulder of a golem. A huge round stone head with stubby iron
horns, an underbite with two tusks and a heavy scowl sits on a little barrel body with a glowing red heart-core in
an iron ring; short legs, and two enormous fists it raises and slams. Two little chimney stacks smoulder on its back.

Frames
  idle      standing hunched, fists hanging by its feet, scowling.
  walk0-3   stompy waddle: body rocks over the planted foot, fists swing. Suggested speed: one full cycle per 1.05 s.
  windup    both fists hauled up beside its head, chest out, core blazing, roaring: "the slam is coming".
            (Used for both the close slam and the ranged shockwave.)
  attack    the slam: bent forward with both fists driven into the ground in front of it, teeth gritted.
  recover   puffing, heaving itself back up, fists still low and dragging: the punish window after a slam.
  hit       (new) wince: >_< eyes, squashed, rocked back with the fists flung out.

Anchors
  core    the heart-core in the chest.
  eye     between the eyes.
  handL / handR   centre of each fist (charge glow while raised, dust / sparks / shockwave origin on the slam).

SPEC sets target_z so the feet point sits 81% down the cell (not the usual 85%): read ax/ay from the meta.
The core, cracks, stack tips and eyes glow in the sprite; the game can still pulse an additive glow on 'core'.
"""
import math
from lib import *

SPAN = 88
SPEC = dict(id='brute', span=SPAN, density=2.2, target_z=0.31 * SPAN / 10 / math.cos(math.radians(30)), look='toon', samples=48)

# pitch: torso lean (+ forwards), fist: (|x|, y, z) of the fists, head: nod (+ down), hot: core heat, squat, face
POSE = dict(idle=dict(pitch=0.08, fist=(2.05, -0.3, 1.05), head=0.05, hot=0.45, squat=0.0, face='idle'),
            windup=dict(pitch=-0.2, fist=(2.25, 0.2, 4.05), head=-0.22, hot=1.0, squat=0.3, face='roar'),
            attack=dict(pitch=0.5, fist=(1.2, -1.6, 0.85), head=-0.35, hot=0.55, squat=0.4, face='grit'),
            recover=dict(pitch=0.3, fist=(1.95, -1.05, 0.95), head=0.12, hot=0.2, squat=0.15, face='puff'),
            hit=dict(pitch=-0.18, fist=(2.4, 0.0, 2.0), head=-0.1, hot=0.6, squat=0.0, face='hit'))

FRAMES = [('idle', dict(pose='idle'))]
FRAMES += [(f'walk{i}', dict(pose='idle', walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pose='windup')), ('attack', dict(pose='attack')), ('recover', dict(pose='recover')), ('hit', dict(pose='hit', hit=1.0))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

STONE = '#b4707e'; STONE_D = '#84506a'; STONE_L = '#d8a0a4'; IRON = '#5a5c88'; IRON_L = '#8e92c0'; RED = '#ff2a44'
TUSK = '#fff0d6'; BROW = '#2c1024'
S = 1.12                        # overall scale (keeps the old sprite's size)
HIP = 0.95
TORSO_C, TORSO_R = (0, 0, 1.05), (1.45, 1.12, 1.2)
HEAD_C, HEAD_R = (0, -0.12, 3.05), (1.62, 1.32, 1.4)


def _heart(cx, cz, s):
    t = np.linspace(0, math.tau, 48, endpoint=False)
    return np.stack([cx + s * 16 * np.sin(t) ** 3 / 16, cz + s * (13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)) / 16], -1)


def build(root, p):
    P = POSE[p['pose']]; walk = p.get('walk'); hit = p.get('hit', 0.0); mood = P['face']
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    sw = math.sin(ph) * amp
    stone = mat(STONE, 0.7, tex=0.6, ground=0.2); stone_d = mat(STONE_D, 0.7, tex=0.6, ground=0.2); stone_l = mat(STONE_L, 0.7, tex=0.5, ground=0)
    iron = mat(IRON, 0.4, metal=0.5, tex=0.3, ground=0.1); iron_l = mat(IRON_L, 0.35, metal=0.6, tex=0.2, ground=0)
    red = glow(RED, 2.0 + P['hot'] * 2.0, base='#e0203a'); ember = glow('#ff8a5a', 2.5)

    g = node('g', root, (0, hit * 0.3, hit * 0.15), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    hip = Vector((0, 0, HIP - P['squat'] * 0.35 + abs(math.cos(ph)) * 0.08 * amp))
    rot = (P['pitch'], sw * 0.07, -sw * 0.05)
    Rt = Euler(rot).to_matrix()
    W = lambda v: hip + Rt @ Vector(v)
    torso = node('torso', g, hip, rot)

    # stubby legs and round stone feet
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        fy = -s * 0.45 - (0.3 if P['squat'] and side < 0 else 0); fz = 0.32 + max(0.0, math.cos(ph + (0 if side < 0 else math.pi))) * 0.25 * amp
        fx = side * (0.85 + P['squat'] * 0.25)
        limb(stone_d, W((side * 0.7, 0, 0.3)), (fx, fy, fz + 0.2), 0.5, 0.46, parent=g)
        ball(stone, (0.62, 0.78, 0.38), parent=g, loc=(fx, fy - 0.12, fz), rot=(-s * 0.2, 0, 0))
        for k in (-1, 0, 1):
            ball(stone_l, (0.17, 0.15, 0.14), parent=g, loc=(fx + k * 0.3, fy - 0.85, fz - 0.12))

    # barrel body with an iron belly band and the heart-core
    ball(stone, TORSO_R, parent=torso, loc=TORSO_C, segs=32)
    torus(iron, 1.42, 0.17, parent=torso, loc=(0, 0, 0.55), scale=(1, 0.8, 1))
    for k in range(-3, 4):
        a = k * 0.32
        ball(iron_l, 0.09, parent=torso, loc=(math.sin(a) * 1.5, -math.cos(a) * 1.2, 0.55))
    f = Face(torso, TORSO_C, TORSO_R)
    f.shape(_heart(0, 0.25, 0.62), flat('#2a1430', 0.7, spec=0.05), 'socket')
    f.shape(_heart(0, 0.25, 0.48), red, 'core')
    f.shape(_heart(-0.12, 0.38, 0.14), glow('#ffd0d4', 3.0), 'core_hl')
    for x, z0, z1 in ((-0.95, 0.75, 0.15), (0.9, 0.55, -0.05)):          # glowing cracks
        f.stroke([(x, z0), (x + 0.14, (z0 + z1) / 2 + 0.05), (x - 0.04, z1)], 0.08, red, 'crack')
    anchor('core', torso, tuple(f.at(0, 0.2, 0.05)))
    # chimney stacks on the back
    for side in (-1, 1):
        b = (side * 0.6, 0.85, 1.75)
        limb(iron, b, (side * 0.75, 1.15, 2.75), 0.26, 0.22, parent=torso)
        torus(iron_l, 0.25, 0.08, parent=torso, loc=(side * 0.75, 1.15, 2.75), rot=(-0.3, side * 0.15, 0))
        ball(ember, (0.17, 0.17, 0.08), parent=torso, loc=(side * 0.75, 1.17, 2.78))

    # arms: short and thick, ending in enormous fists
    fx, fy, fz = P['fist']
    for side in (-1, 1):
        s = math.sin(ph + (math.pi if side < 0 else 0)) * amp
        fist = Vector((side * fx, fy - s * 0.5, fz + abs(s) * 0.1))
        sh = W((side * 1.3, 0, 1.55))
        ball(iron, (0.58, 0.55, 0.5), parent=g, loc=sh)                                  # pauldron
        ball(iron_l, 0.1, parent=g, loc=sh + Vector((side * 0.3, -0.35, 0.3)))
        el = (sh + fist) / 2 + Vector((side * 0.35, 0.25, 0))
        tube(stone_d, [tuple(sh), tuple(el), tuple(fist)], [0.42, 0.4, 0.5], parent=g, segs=14)
        d = (fist - el).normalized()
        torus(iron, 0.5, 0.13, parent=g, loc=tuple(fist - d * 0.55), rot=tuple(d.to_track_quat('Z', 'Y').to_euler()))
        fn = node('fist', g, tuple(fist), d.to_track_quat('-Z', 'Y').to_euler())
        ball(stone, (0.85, 0.78, 0.8), parent=fn)
        for k in (-1.5, -0.5, 0.5, 1.5):                                                  # knuckles
            ball(stone_l, (0.22, 0.2, 0.2), parent=fn, loc=(k * 0.32, -0.45, -0.6))
        ball(stone_l, (0.25, 0.22, 0.32), parent=fn, loc=(side * 0.72, -0.25, -0.15))     # thumb
        anchor('handL' if side < 0 else 'handR', fn)

    # the big head
    head = node('head', torso, HEAD_C, (P['head'] - P['pitch'] * 0.5 + hit * 0.15, 0, hit * 0.1))
    ball(stone, HEAD_R, parent=head, segs=36)
    for (x, y, z, r) in ((0.95, 0.35, 0.85, 0.32), (-0.55, 0.85, 0.95, 0.28), (-1.25, -0.05, 0.6, 0.22), (0.35, 1.05, 0.55, 0.24)):
        ball(stone_l, (r, r, r * 0.6), parent=head, loc=(x, y, z), rot=(0.6 * (y > 0.5), -x * 0.6, 0))      # pebble bumps
    for side in (-1, 1):                                                                 # stubby iron horns
        spike(iron, (side * 0.98, 0.05, 0.85), (side * 1.62, -0.05, 1.7), 0.32, parent=head, bend=(side * 0.18, 0, -0.1))
        torus(iron_l, 0.26, 0.07, parent=head, loc=(side * 1.06, 0.04, 0.96), rot=(0, side * 0.75, 0))
    hf = Face(head, (0, 0, 0), HEAD_R)
    iris = dict(iris=RED, iris2='#ffb07a', glowing=0.5, pupil='#1e0610', iris_size=0.78, pupil_size=0.46)
    for side in (-1, 1):
        x = side * 0.55
        if mood == 'hit':
            hf.closed(x, 0.12, 0.28, 0.28, '>' if side < 0 else '<', width=0.1)
            hf.brow(x, 0.5, 0.2, -0.25, 0.12, BROW, arch=0.0)
            continue
        lid, tilt, brow, look = dict(idle=(0.26, 0.6, 0.55, (0, 0)), roar=(0.05, 0.4, 0.75, (0, 0.3)), grit=(0.3, 0.7, 0.7, (0, -0.2)), puff=(0.42, -0.25, -0.15, (0, -0.4)))[mood]
        hf.eye(x, 0.12, 0.33, 0.38, lid=lid, tilt=tilt, look=look, **iris)
        hf.brow(x, 0.58 - lid * 0.3, 0.26, brow, 0.13, BROW, arch=0.0)
    hf.blush(-0.98, -0.28, 0.2, 0.09, color='#ff7a8a'); hf.blush(0.98, -0.28, 0.2, 0.09, color='#ff7a8a')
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
