"""Vault Brute: a huge stone-and-iron golem with a molten core in its chest, a small horned head sunk between
riveted pauldrons, two smoking back stacks and a pair of massive fists it raises and slams.

Frames
  idle      standing hunched, fists hanging to its knees. Used for idle.
  walk0-3   lumbering walk: body sways over the planted foot, arms swing against the legs. Suggested speed: one full
            cycle per 1.05 s (about 3.8 frames per second; the 2D art stepped at 6 rad/s).
  windup    both fists hauled high overhead, chest thrown out, core blazing: "the slam is coming".
            (Used for both the close slam and the ranged shockwave, exactly like the 2D art.)
  attack    the slam: bent double with both fists driven into the ground in front of it.
  recover   heaving itself back up, fists still low and dragging: the punish window after a slam.

Anchors
  core    the molten core in the chest (2D art pulsed a glow here).
  eye     between the eyes.
  handL / handR   centre of each fist (charge glow while raised, dust / sparks / shockwave origin on the slam).

SPEC sets target_z so the feet point sits 81% down the cell (not the usual 85%): read ax/ay from the meta.

Keep live in the game: the circular telegraphs, the slam shockwave / dust / screen shake, and an additive pulse on
'core' (0.5 + 0.2 sin t in the 2D art). The baked core, chest cracks, stack tips and eyes already glow.
"""
import math
from lib import *
from mathutils import Matrix

SPAN = 88
# target_z puts the feet 81% down the cell instead of the default 85%: the fists hang and slam well in front of the
# feet point, so the side and three-quarter views need more room below it. (meta ax/ay carry the actual feet position.)
SPEC = dict(id='brute', span=SPAN, density=2.2, target_z=0.31 * SPAN / 10 / math.cos(math.radians(30)))

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pitch=-0.22, hands=(0.82, 0.15, 5.6), bend=(1.0, 0.2, -0.8), head=-0.25, hot=1.0, squat=0.4)),
           ('attack', dict(pitch=0.6, hands=(0.86, -1.25, 0.72), bend=(1.0, 0.2, 0.6), head=-0.2, squat=0.3, hot=0.4)),
           ('recover', dict(pitch=0.34, hands=(1.55, -1.1, 1.35), bend=(1.0, 0.6, 0.3), head=0.05, squat=0.15))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

STONE = '#84505e'; STONE_D = '#653e4c'; IRON = '#a497a2'; IRON_D = '#6e6270'; FIST = '#94707c'; BONE = '#e8dcc8'
PROF = [(1.2, 0.0), (1.75, 0.5), (2.0, 1.5), (2.25, 2.6), (2.0, 3.3), (1.2, 3.8), (0.5, 3.95)]
SQ = 0.8
HIP_Z = 1.5


def _surf(th, z, k=1.0):
    """Point on the torso lathe at angle th (0 = front, towards -Y) and local height z."""
    for (r0, z0), (r1, z1) in zip(PROF[:-1], PROF[1:]):
        if z0 <= z <= z1:
            r = (r0 + (r1 - r0) * (z - z0) / (z1 - z0)) * k
            return (r * math.sin(th), -r * SQ * math.cos(th), z)
    return (0, 0, z)


def build(root, p):
    walk = p.get('walk'); pitch = p.get('pitch', 0.06); hp = p.get('head', 0.0); hot = p.get('hot', 0.0); squat = p.get('squat', 0.0)
    hands = p.get('hands'); bend = p.get('bend', (0.7, 0.7, 0.0))
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    bob = abs(math.cos(ph)) * 0.16 * amp
    sway = math.sin(ph) * amp
    stone = mat(STONE, 0.75, tex=0.9); stone_d = mat(STONE_D, 0.8, tex=0.9); fistm = mat(FIST, 0.7, tex=0.8)
    iron = mat(IRON, 0.42, metal=0.7, tex=0.5); iron_d = mat(IRON_D, 0.5, metal=0.6, tex=0.5); bone = mat(BONE, 0.4)
    core = glow('#ff7a2a', 1.7 + hot * 0.7, base='#a8401c'); lava = glow('#ff6a1a', 1.7 + hot * 0.7); vent = glow('#ff6a1a', 1.4 + hot * 0.8, base='#a8401c'); eye = glow('#ffc04a', 5)

    # legs: short stone pillars on iron-shod feet
    for side in (-1, 1):
        o = ph + (0 if side < 0 else math.pi)
        fy = -math.sin(o) * 0.55 * amp; fz = max(0.0, math.cos(o)) * 0.4 * amp
        limb(stone_d, (side * 0.9, 0.05, HIP_Z - squat + bob), (side * 1.05, fy + 0.1, 0.75 + fz), 0.78, 0.7, parent=root)
        box(stone, (1.35, 1.7, 0.85), parent=root, loc=(side * 1.08, fy - 0.12, 0.44 + fz), bevel=0.28)
        box(iron_d, (1.45, 0.6, 0.6), parent=root, loc=(side * 1.08, fy - 0.78, 0.34 + fz), bevel=0.18)

    tloc = (sway * 0.12, 0, HIP_Z - squat + bob); trot = (pitch, 0, -sway * 0.06)
    torso = node('torso', root, tloc, trot)
    M = Matrix.Translation(tloc) @ Euler(trot).to_matrix().to_4x4()
    ball(stone_d, (1.5, 1.15, 0.9), parent=torso, loc=(0, 0, 0.2))
    lathe(stone, PROF, parent=torso, squash=(1, SQ), subsurf=1)
    torus(iron, 1.97, 0.17, parent=torso, loc=(0, 0, 1.3), scale=(1, SQ, 1))
    box(iron_d, (1.1, 0.3, 1.3), parent=torso, loc=(0, -1.38, 0.55), rot=(-0.12, 0, 0), bevel=0.1)        # loin plate
    # chest plate with the molten core set in an iron ring, cracks spreading out from it
    ball(iron_d, (1.3, 0.5, 1.05), parent=torso, loc=(0, -1.42, 2.5))
    ball(core, (0.52, 0.3, 0.52), parent=torso, loc=(0, -1.84, 2.5))
    torus(iron, 0.6, 0.14, parent=torso, loc=(0, -1.9, 2.5), rot=(math.pi / 2, 0, 0))
    anchor('core', torso, (0, -2.1, 2.5))
    for side in (-1, 1):
        for path in ([(0.7, 2.9), (0.95, 3.15), (1.15, 2.8), (1.45, 2.95)], [(0.75, 2.0), (1.0, 1.75), (1.2, 2.05), (1.5, 1.7)],
                     [(2.55, 3.0), (2.8, 2.6), (2.5, 2.2), (2.75, 1.75)]):
            tube(lava, [_surf(side * th, z, 0.99) for th, z in path], [0.09, 0.09, 0.08, 0.04], parent=torso, res=2, segs=8)
        # riveted pauldron
        ball(iron, (1.08, 1.02, 0.88), parent=torso, loc=(side * 2.25, 0, 3.3))
        torus(iron_d, 1.0, 0.12, parent=torso, loc=(side * 2.25, 0, 3.02), scale=(1.04, 1.0, 1))
        for a in (-1.9, -1.2, -0.5, 0.6, 1.6):
            ball(iron_d, 0.13, parent=torso, loc=(side * (2.25 + math.sin(a) * 0.3 + 0.55), math.cos(a) * 0.8 * (1 if abs(a) < 1.4 else 0.6), 3.55 + (0.2 if abs(a) > 1.4 else 0)))
        # smoking stacks on the back
        limb(iron_d, (side * 0.85, 1.2, 2.9), (side * 1.02, 1.7, 3.95), 0.4, 0.36, parent=torso)
        torus(iron, 0.4, 0.1, parent=torso, loc=(side * 1.02, 1.7, 4.0), rot=(-0.4, 0, 0))
        ball(vent, (0.27, 0.27, 0.16), parent=torso, loc=(side * 1.04, 1.76, 4.12), rot=(-0.4, 0, 0))

    # head sunk between the shoulders
    head = node('head', torso, (0, -0.85, 3.75), (hp - pitch * 0.75, 0, 0))
    ball(stone_d, (0.84, 0.82, 0.7), parent=head)
    box(stone, (1.2, 0.8, 0.44), parent=head, loc=(0, -0.3, -0.44), bevel=0.16)                           # jaw
    box(iron, (1.36, 0.5, 0.26), parent=head, loc=(0, -0.55, 0.24), rot=(0.22, 0, 0), bevel=0.1)          # brow
    for side in (-1, 1):
        ball(eye, (0.16, 0.08, 0.11), parent=head, loc=(side * 0.34, -0.76, 0.02))
        spike(bone, (side * 0.55, 0.0, 0.38), (side * 1.1, -0.2, 1.25), 0.25, parent=head, bend=(side * 0.2, 0, -0.05))
        spike(bone, (side * 0.42, -0.66, -0.3), (side * 0.48, -0.74, 0.02), 0.1, parent=head)
    anchor('eye', head, (0, -0.85, 0.02))

    # arms: shoulders ride the torso, fists go where the pose puts them
    for side in (-1, 1):
        sh = M @ Vector((side * 2.35, 0, 3.1))
        if hands:
            f = Vector((side * hands[0], hands[1], hands[2]))
        else:
            sw = math.sin(ph + (math.pi if side < 0 else 0)) * amp
            f = Vector((side * 2.62 + sway * 0.12, -0.45 - sw * 0.55, 1.52 + bob * 0.5 + abs(sw) * 0.12))
        v = f - sh; d = v.length; L = max(3.7, d * 1.01)
        pref = Vector((side * bend[0], bend[1], bend[2]))
        pref = (pref - v * (pref.dot(v) / (d * d))).normalized()
        el = (sh + f) / 2 + pref * math.sqrt((L / 2) ** 2 - (d / 2) ** 2)
        limb(stone_d, tuple(sh), tuple(el), 0.6, 0.56, parent=root)
        ball(iron_d, 0.62, parent=root, loc=tuple(el))
        wr = el + (f - el) * 0.72
        limb(stone, tuple(el), tuple(wr), 0.6, 0.78, parent=root)
        fn = node('fist', root, tuple(f), (f - el).to_track_quat('-Z', 'Y').to_euler())
        box(fistm, (1.55, 1.5, 1.35), parent=fn, bevel=0.32)
        torus(iron, 0.8, 0.16, parent=fn, loc=(0, 0, 0.62))
        for k in (-1.5, -0.5, 0.5, 1.5):
            ball(iron_d, (0.2, 0.2, 0.16), parent=fn, loc=(k * 0.36, -0.62, -0.5))
        anchor('handL' if side < 0 else 'handR', fn)
