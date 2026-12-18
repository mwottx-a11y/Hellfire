"""Training dummy (dummy): a prop for the hub's training yard. A straw-stuffed sackcloth figure on a wooden post with
crossbar arms, bound with rope, a painted target on its chest, a dented iron pot for a helmet and an old arrow still
stuck in its shoulder. The post stands in a heavy coil spring on an iron tripod foot, so it rocks when struck.

Frames
  idle    upright.
  hit     knocked back: rocked away from the camera about 20 degrees on its spring, pot jolted askew, straw flying.
  hit2    the rebound: rocked forward and over to its left (+X) the other way, pot slipping the other way.
          A hit can play hit (0.12 s) -> hit2 (0.12 s) -> idle.

STATES is empty (no AI states) and WALK is empty (it never walks).

Anchors
  chest   centre of the painted target, where hits sparkle and damage numbers start.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='dummy', span=78, density=2.2, scene=dict(rim='#ffd8b0', rim_strength=3.4))

FRAMES = [('idle', dict()), ('hit', dict(rock=(-0.35, -0.07), pot=(-0.3, 0.25, 0.2), straw=1.0)),
          ('hit2', dict(rock=(0.16, 0.26), pot=(0.25, -0.2, -0.15), straw=0.5))]
STATES = {}
WALK = []

SACK = '#c9a874'; SACK_D = '#a8865a'; ROPE = '#7e5632'; STRAW = '#e8c860'; WOOD = '#8a5e3a'; CHAR = '#2a2020'
IRON = '#7a7680'; IRON_D = '#4e4a54'; RUST = '#9a5a34'; RED = '#c8382c'; CREAM = '#efe0c0'; THREAD = '#3a2a24'

SQ = 0.8
TORSO = [(0.18, 1.42), (0.55, 1.52), (0.76, 1.85), (0.82, 2.35), (0.85, 2.85), (0.72, 3.25), (0.38, 3.48), (0.16, 3.55)]


def _rt(z):
    return float(np.interp(z, [q[1] for q in TORSO], [q[0] for q in TORSO]))


def _frame(x, z):
    """Euler rotation whose local Z points along z and local X as close to x as possible."""
    z = Vector(z).normalized(); x = Vector(x); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def _on_chest(r, phi, z0, off):
    """Point on the front of the torso, a disc of radius r around (0, front, z0), pushed out by off."""
    x = r * math.cos(phi); z = z0 + r * math.sin(phi)
    R = _rt(z) + off
    return (x, -SQ * math.sqrt(max(1e-4, R * R - x * x)), z)


def _ring(m, parent, r0, r1, z0, off):
    surface(m, lambda u, v: _on_chest(r0 + (r1 - r0) * u, v * math.tau, z0, off), 3, 25, thickness=0.02, parent=parent)


def build(root, p):
    rx, ry = p.get('rock', (0.0, 0.0)); pot_rot = p.get('pot', (0.0, 0.0, 0.0)); straw_k = p.get('straw', 0.0)
    sack = mat(SACK, 0.9, sheen=0.4, tex=0.8); sack_d = mat(SACK_D, 0.9, sheen=0.4, tex=0.8); rope = mat(ROPE, 0.85, sheen=0.3)
    straw = mat(STRAW, 0.7, sheen=0.3, tex=0.3); wood = mat(WOOD, 0.7, tex=0.7); char = mat(CHAR, 0.9, tex=0.6, ground=0)
    iron = mat(IRON, 0.45, metal=0.6, tex=0.5); iron_d = mat(IRON_D, 0.5, metal=0.5); rust = mat(RUST, 0.8, tex=0.8)
    red = mat(RED, 0.7, tex=0.4); cream = mat(CREAM, 0.75, tex=0.4); thread = mat(THREAD, 0.8, tex=0, ground=0)

    # ---- iron tripod foot (stays put)
    for k in range(3):
        a = k / 3 * math.tau + math.pi / 2 + math.pi / 3
        ft = (math.cos(a) * 1.0, math.sin(a) * 0.95, 0.06)
        tube(iron_d, [(math.cos(a) * 0.2, math.sin(a) * 0.2, 0.5), (math.cos(a) * 0.62, math.sin(a) * 0.6, 0.3), ft], [0.09, 0.08, 0.07], parent=root, segs=10)
        ball(iron_d, (0.2, 0.2, 0.06), parent=root, loc=ft, rot=(0, 0, a))
        ball(iron, 0.06, parent=root, loc=(ft[0], ft[1], 0.13))                              # rivet on the foot pad
    lathe(iron, [(0.24, 0.32), (0.3, 0.36), (0.3, 0.56), (0.24, 0.6)], parent=root, segs=16)  # collar
    # ---- the spring: lower half bends half as far as the post
    sp = node('spring', root, (0, 0, 0.56), (rx / 2, ry / 2, 0))
    coil = [(math.cos(t) * 0.22, math.sin(t) * 0.22, t / math.tau * 0.11) for t in np.linspace(0, math.tau * 4, 64)]
    tube(iron, coil, 0.05, parent=sp, segs=8, res=1)
    post = node('post', sp, (0, 0, 0.44), (rx / 2, ry / 2, 0))
    lathe(iron, [(0.2, -0.08), (0.25, -0.04), (0.25, 0.1), (0.18, 0.14)], parent=post, segs=16)
    limb(char, (0, 0, 0.0), (0, 0, 0.75), 0.16, 0.155, parent=post)                       # scorched foot of the post
    limb(wood, (0, 0, 0.6), (0, 0, 3.75), 0.15, 0.14, parent=post)
    for z, s in ((0.7, 1), (0.95, -1)):                                                     # ragged scorch line
        ball(char, (0.17, 0.17, 0.12), parent=post, loc=(0.0, s * 0.02, z))

    # ---- stuffed sack body with straw poking out, rope bindings
    lathe(sack, TORSO, parent=post, squash=(1, SQ), subsurf=1, segs=24,
          deform=lambda x, y, z, a, i: (x * (1 + 0.04 * math.sin(a * 5 + z * 3)), y * (1 + 0.04 * math.sin(a * 5 + z * 3)), z))
    for z, r in ((1.78, 0.79), (3.2, 0.76)):
        torus(rope, r, 0.06, parent=post, loc=(0, 0, z), scale=(1, SQ, 1), segs=24, msegs=8)
    for k in range(13):                                                                     # straw skirt
        a = k / 13 * math.tau
        c, s = math.cos(a), math.sin(a)
        L = 0.42 + 0.12 * math.sin(k * 2.7)
        spike(straw, (c * 0.5, s * 0.5 * SQ, 1.58), (c * (0.62 + L * 0.5), s * (0.62 + L * 0.5) * SQ, 1.58 - L), 0.07, parent=post)
    for k in range(5):                                                                      # patches and scorch marks
        a = [-1.9, -1.3, 2.4, 0.9, 1.9][k]; z = [2.0, 2.95, 2.3, 2.7, 1.95][k]
        R = _rt(z) + 0.005
        ball(sack_d if k < 3 else char, (0.2, 0.04, 0.17), parent=post, loc=(math.cos(a) * R, math.sin(a) * R * SQ, z), rot=(0, 0, a + math.pi / 2))
    # painted target on the chest
    z0 = 2.5
    for i, (r0, r1) in enumerate(((0.0, 0.12), (0.12, 0.25), (0.25, 0.37), (0.37, 0.5))):
        _ring(red if i % 2 == 0 else cream, post, r0 + 0.001, r1, z0, 0.012 + 0.002 * (3 - i))
    anchor('chest', post, _on_chest(0.0, 0.0, z0, 0.03))
    # an old arrow stuck in its shoulder
    tip = Vector(_on_chest(0.62, 2.45, z0 + 0.35, -0.1))
    d = Vector((-0.45, -0.85, 0.35)).normalized()
    limb(mat('#3e2c2c', 0.6), tip, tip + d * 1.1, 0.035, parent=post)
    fl = node('fletch', post, tip + d * 0.76, _frame(d, Vector((0, 0, 1)) - d * d.z))
    for k in (-1, 1):
        plate(mat('#e8dcc8', 0.5), [(0, 0), (0.06, 0.12 * k), (0.28, 0.12 * k), (0.34, 0)], 0.02, parent=fl)

    # ---- crossbar arms in stuffed sleeves, tied off at the wrists, straw hands
    limb(wood, (-1.72, 0, 3.05), (1.72, 0, 3.05), 0.11, parent=post)
    for side in (-1, 1):
        tube(sack, [(side * 0.55, 0, 3.05), (side * 0.95, 0, 3.07), (side * 1.38, 0, 3.04)], [0.27, 0.25, 0.23], parent=post, segs=14)
        for x in (0.82, 1.36):
            torus(rope, 0.24 if x > 1 else 0.27, 0.05, parent=post, loc=(side * x, 0, 3.05), rot=(0, math.pi / 2, 0), segs=16, msegs=6)
        for k in range(7):                                                                  # straw tuft
            a = k / 7 * math.tau
            spike(straw, (side * 1.42, math.cos(a) * 0.1, 3.05 + math.sin(a) * 0.1),
                  (side * (1.68 + 0.08 * math.sin(k * 3.1)), math.cos(a) * 0.26, 3.05 + math.sin(a) * 0.26), 0.06, parent=post)

    # ---- sack head tied at the neck, stitched face, dented pot helmet
    torus(rope, 0.2, 0.06, parent=post, loc=(0, 0, 3.55), segs=16, msegs=8)
    hd = node('head', post, (0, -0.02, 4.04), (0.0, 0, 0))
    ball(sack, (0.5, 0.46, 0.52), parent=hd, segs=24)
    for side in (-1, 1):                                                                    # X eyes
        e = Vector((side * 0.18, -0.44, 0.04))
        for k in (-1, 1):
            limb(thread, e + Vector((-0.08, 0, -0.08 * k)), e + Vector((0.08, 0, 0.08 * k)), 0.028, parent=hd)
    mouth = [(x, -0.435 + abs(x) * 0.25, -0.2 + (0.025 if i % 2 else -0.025) + x * x * 0.6) for i, x in enumerate(np.linspace(-0.2, 0.2, 7))]
    tube(thread, mouth, 0.018, parent=hd, segs=6, res=1)
    pot = node('pot', hd, (0.02, 0.04, 0.27), (-0.12 + pot_rot[0], -0.2 + pot_rot[1], pot_rot[2]))
    pt = lathe(iron, [(0.5, 0.0), (0.53, 0.06), (0.52, 0.34), (0.44, 0.5), (0.12, 0.56), (0.01, 0.56)], parent=pot, segs=24)
    cut(pt, ball(None, 0.22, parent=pot, loc=(-0.3, -0.42, 0.42)))                          # the dent
    torus(iron_d, 0.52, 0.05, parent=pot, loc=(0, 0, 0.02), segs=24, msegs=8)
    ball(rust, (0.16, 0.06, 0.12), parent=pot, loc=(0.32, -0.38, 0.22), rot=(0, 0, 0.7))
    ball(rust, (0.12, 0.05, 0.08), parent=pot, loc=(-0.45, 0.15, 0.18), rot=(0, 0, 1.9))
    tube(iron_d, [(0.48, 0, 0.3), (0.72, 0, 0.36), (0.9, 0, 0.32)], 0.05, parent=pot, segs=8)  # handle

    # ---- loose straw knocked into the air
    if straw_k:
        for k, (x, y, z, a) in enumerate(((-0.75, -0.9, 3.4, 0.6), (0.6, -1.0, 3.6, -0.4), (0.95, -0.7, 2.6, 1.2), (-1.0, -0.6, 2.4, -1.0), (0.1, -1.15, 3.9, 0.2))):
            if k >= 5 * straw_k: break
            n = node('bit', root, (x, y, z), (0.3 * k, a, 0.5 * k))
            limb(straw, (0, 0, -0.14), (0, 0, 0.14), 0.03, parent=n)
