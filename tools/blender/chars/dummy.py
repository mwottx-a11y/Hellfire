"""Training dummy (dummy), chibi style (see STYLE.md): a prop for the hub's training yard. A round, straw-stuffed
burlap sack on a wooden post with stubby crossbar arms ending in big straw-tuft hands, bound with rope, a painted target
on its tummy, a dented iron pot jammed on its big sack head with a little sprout growing out of it, and two old arrows
still stuck in it (one in the shoulder, one in its back). Its face is sewn on: one red button eye, one stitched X eye,
a cross-stitched grin and felt blush patches. The post stands in a heavy coil spring on an iron tripod foot, so it
rocks when struck.

Frames
  idle    upright, cheerfully lopsided grin.
  hit     knocked back: rocked away from the camera on its spring, eyes squeezed shut (>_<), the button eye popped
          loose and dangling on its thread, pot jolted askew, straw flying.
  hit2    the rebound: rocked forward and over to its left (+X) the other way, spiral dizzy eyes, felt tongue out,
          pot slipping the other way.
          A hit can play hit (0.12 s) -> hit2 (0.12 s) -> idle.

STATES is empty (no AI states) and WALK is empty (it never walks).

Anchors
  chest   centre of the painted target, where hits sparkle and damage numbers start.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='dummy', span=78, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict()), ('hit', dict(rock=(-0.35, -0.07), pot=(-0.3, 0.25, 0.2), straw=1.0, face='hit')),
          ('hit2', dict(rock=(0.16, 0.26), pot=(0.25, -0.2, -0.15), straw=0.5, face='dizzy'))]
STATES = {}
WALK = []

SACK = '#e2b878'; SACK_D = '#b88a58'; SACK_L = '#f4d8a4'; ROPE = '#9a6438'; STRAW = '#ffd86a'; WOOD = '#9a6a44'; CHAR = '#3a2a30'
IRON = '#8a86a0'; IRON_D = '#5a566e'; RUST = '#c06a3a'; RED = '#e0303e'; CREAM = '#fff0d0'; THREAD = '#4a2a2a'; LEAF = '#7ad04a'

SQ = 0.85
TORSO = [(0.2, 0.55), (0.62, 0.64), (0.84, 0.92), (0.9, 1.32), (0.82, 1.72), (0.52, 1.98), (0.2, 2.07)]
HEAD_C, HEAD_R = (0, -0.04, 2.92), (1.0, 0.9, 0.94)


def _rt(z):
    return float(np.interp(z, [q[1] for q in TORSO], [q[0] for q in TORSO]))


def _frame(x, z):
    """Euler rotation whose local Z points along z and local X as close to x as possible."""
    z = Vector(z).normalized(); x = Vector(x); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def _on_chest(r, phi, z0, off, back=False):
    """Point on the front (or back) of the torso, a disc of radius r around (0, front, z0), pushed out by off."""
    x = r * math.cos(phi); z = z0 + r * math.sin(phi)
    R = _rt(z) + off
    return (x, (1 if back else -1) * SQ * math.sqrt(max(1e-4, R * R - x * x)), z)


def _ring(m, parent, r0, r1, z0, off):
    surface(m, lambda u, v: _on_chest(r0 + (r1 - r0) * u, v * math.tau, z0, off), 3, 25, thickness=0.02, parent=parent)


def _arrow(parent, tip, d, shaft, fletch):
    limb(shaft, tip, tip + d * 1.0, 0.04, parent=parent)
    fl = node('fletch', parent, tip + d * 0.72, _frame(d, Vector((0, 0, 1)) - d * d.z))
    for k in (-1, 1):
        plate(fletch, [(0, 0), (0.07, 0.13 * k), (0.3, 0.13 * k), (0.36, 0)], 0.025, parent=fl)


def build(root, p):
    rx, ry = p.get('rock', (0.0, 0.0)); pot_rot = p.get('pot', (0.0, 0.0, 0.0)); straw_k = p.get('straw', 0.0); mood = p.get('face', 'idle')
    sack = mat(SACK, 0.85, sheen=0.4, tex=0.4, ground=0); sack_d = mat(SACK_D, 0.85, sheen=0.4, tex=0.4, ground=0)
    rope = mat(ROPE, 0.8, sheen=0.3, tex=0.2, ground=0); straw = mat(STRAW, 0.6, sheen=0.3, tex=0.1, ground=0)
    wood = mat(WOOD, 0.7, tex=0.4, ground=0.1); char = mat(CHAR, 0.85, tex=0.2, ground=0)
    iron = mat(IRON, 0.4, metal=0.55, tex=0.15, ground=0); iron_d = mat(IRON_D, 0.45, metal=0.5, tex=0.1, ground=0)
    rust = mat(RUST, 0.8, tex=0.3, ground=0); red = mat(RED, 0.6, tex=0.1, ground=0); cream = mat(CREAM, 0.7, tex=0.1, ground=0)
    thread = mat(THREAD, 0.8, tex=0, ground=0)

    # ---- iron tripod foot (stays put)
    for k in range(3):
        a = k / 3 * math.tau + math.pi / 2 + math.pi / 3
        ft = (math.cos(a) * 0.95, math.sin(a) * 0.9, 0.07)
        tube(iron_d, [(math.cos(a) * 0.2, math.sin(a) * 0.2, 0.5), (math.cos(a) * 0.6, math.sin(a) * 0.58, 0.3), ft], [0.1, 0.09, 0.08], parent=root, segs=10)
        ball(iron_d, (0.22, 0.22, 0.08), parent=root, loc=ft, rot=(0, 0, a))
        ball(iron, 0.07, parent=root, loc=(ft[0], ft[1], 0.15))                              # rivet on the foot pad
    lathe(iron, [(0.24, 0.32), (0.3, 0.36), (0.3, 0.56), (0.24, 0.6)], parent=root, segs=16)  # collar
    # ---- the spring: lower half bends half as far as the post
    sp = node('spring', root, (0, 0, 0.56), (rx / 2, ry / 2, 0))
    coil = [(math.cos(t) * 0.22, math.sin(t) * 0.22, t / math.tau * 0.11) for t in np.linspace(0, math.tau * 4, 64)]
    tube(iron, coil, 0.055, parent=sp, segs=8, res=1)
    post = node('post', sp, (0, 0, 0.44), (rx / 2, ry / 2, 0))
    lathe(iron, [(0.2, -0.08), (0.25, -0.04), (0.25, 0.1), (0.18, 0.14)], parent=post, segs=16)
    limb(char, (0, 0, 0.0), (0, 0, 0.6), 0.16, 0.155, parent=post)                        # scorched foot of the post
    limb(wood, (0, 0, 0.45), (0, 0, 2.3), 0.15, 0.14, parent=post)

    # ---- round stuffed sack body with a straw skirt, rope bindings and patches
    lathe(sack, TORSO, parent=post, squash=(1, SQ), subsurf=1, segs=28,
          deform=lambda x, y, z, a, i: (x * (1 + 0.035 * math.sin(a * 5 + z * 3)), y * (1 + 0.035 * math.sin(a * 5 + z * 3)), z))
    for z in (0.86, 1.86):
        torus(rope, _rt(z) + 0.01, 0.065, parent=post, loc=(0, 0, z), scale=(1, SQ, 1), segs=28, msegs=8)
    for k in range(15):                                                                     # straw skirt
        a = k / 15 * math.tau
        c, s = math.cos(a), math.sin(a)
        L = 0.4 + 0.12 * math.sin(k * 2.7)
        spike(straw, (c * 0.5, s * 0.5 * SQ, 0.7), (c * (0.62 + L * 0.5), s * (0.62 + L * 0.5) * SQ, 0.7 - L), 0.08, parent=post)
    for k in range(3):                                                                      # sewn patches on the sides and back
        a = [-2.3, 0.6, 1.75][k]; z = [1.15, 1.5, 1.2][k]
        R = _rt(z) + 0.005
        pn = node('patch', post, (math.cos(a) * R, math.sin(a) * R * SQ, z), (math.pi / 2, 0, a + math.pi / 2))
        box(sack_d if k != 2 else mat(SACK_L, 0.85, tex=0.3, ground=0), (0.36, 0.3, 0.03), parent=pn, bevel=0.02)
        for j in range(5):                                                                  # running stitches round the edge
            t = j / 5
            limb(thread, (-0.17 + t * 0.34, 0.15, 0.025), (-0.13 + t * 0.34, 0.15, 0.025), 0.018, parent=pn)
            limb(thread, (-0.17 + t * 0.34, -0.15, 0.025), (-0.13 + t * 0.34, -0.15, 0.025), 0.018, parent=pn)
    # painted target on the tummy
    z0 = 1.32
    for i, (r0, r1) in enumerate(((0.0, 0.11), (0.11, 0.22), (0.22, 0.33), (0.33, 0.44))):
        _ring(red if i % 2 == 0 else cream, post, r0 + 0.001, r1, z0, 0.012 + 0.002 * (3 - i))
    anchor('chest', post, _on_chest(0.0, 0.0, z0, 0.03))
    # two old arrows still stuck in it: one in the shoulder, one in the back
    shaft = mat('#5a3a3a', 0.6, tex=0, ground=0); fletch = mat('#ff9a8a', 0.5, tex=0, ground=0)
    _arrow(post, Vector(_on_chest(0.5, 2.5, z0 + 0.12, -0.1)), Vector((-0.5, -0.8, 0.32)).normalized(), shaft, fletch)
    _arrow(post, Vector(_on_chest(0.3, 0.4, z0, -0.1, back=True)), Vector((0.35, 0.85, 0.3)).normalized(), shaft, mat('#8ad8ff', 0.5, tex=0, ground=0))

    # ---- stubby crossbar arms in stuffed sleeves, tied off at the wrists, big straw-tuft hands
    limb(wood, (-1.3, 0, 1.62), (1.3, 0, 1.62), 0.1, parent=post)
    for side in (-1, 1):
        tube(sack, [(side * 0.6, 0, 1.62), (side * 0.9, 0, 1.64), (side * 1.18, 0, 1.6)], [0.3, 0.29, 0.27], parent=post, segs=14)
        torus(rope, 0.28, 0.055, parent=post, loc=(side * 1.16, 0, 1.6), rot=(0, math.pi / 2, 0), segs=16, msegs=6)
        for k in range(9):                                                                  # straw tuft hand
            a = k / 9 * math.tau
            spike(straw, (side * 1.22, math.cos(a) * 0.1, 1.6 + math.sin(a) * 0.1),
                  (side * (1.55 + 0.08 * math.sin(k * 3.1)), math.cos(a) * 0.34, 1.6 + math.sin(a) * 0.34), 0.075, parent=post)

    # ---- big sack head tied at the neck, sewn face, dented pot helmet with a sprout
    torus(rope, 0.24, 0.07, parent=post, loc=(0, 0, 2.07), segs=16, msegs=8)
    for k in range(6):                                                                      # the sack's gathered neck frill
        a = k / 6 * math.tau
        spike(sack, (math.cos(a) * 0.15, math.sin(a) * 0.15, 2.05), (math.cos(a) * 0.38, math.sin(a) * 0.34, 2.18), 0.09, parent=post)
    hd = node('head', post, HEAD_C, (0.0, 0, 0.0))
    ball(sack, HEAD_R, parent=hd, segs=32)
    # a seam over the crown and down the back
    tube(thread, [(0, -0.55, 0.78), (0, 0.0, 0.97), (0, 0.6, 0.72), (0, 0.88, 0.1)], 0.022, parent=hd, segs=6)
    f = Face(hd, (0, 0, 0), HEAD_R, ink=THREAD)
    bx, by = -0.36, 0.04                                                                    # the button eye (its left, -X)
    if mood == 'hit':
        f.closed(bx, by, 0.2, 0.2, '>', width=0.07)
        f.closed(0.36, 0.04, 0.2, 0.2, '<', width=0.07)
        # the button popped loose and dangles on its thread
        b0 = Vector(f.at(bx, by - 0.08, 0.02)); b1 = b0 + Vector((-0.22, -0.32, -0.42))
        tube(thread, [b0, b0 + Vector((-0.12, -0.25, -0.12)), b1], 0.018, parent=hd, segs=6)
        bn = node('button', hd, tuple(b1 + Vector((0, 0, -0.1))), (1.2, 0.3, 0.4))
    elif mood == 'dizzy':
        f.dizzy(bx, by, 0.22, 0.22, sclera=SACK_L)
        f.dizzy(0.36, 0.04, 0.22, 0.22, sclera=SACK_L)
        bn = None
    else:
        f.stroke([(0.24, 0.16), (0.48, -0.08)], 0.06, res=1)                              # stitched X eye
        f.stroke([(0.24, -0.08), (0.48, 0.16)], 0.06, res=1)
        bn = node('button', hd, tuple(Vector(f.at(bx, by, 0.04))), (math.pi / 2 - 0.25, 0, 0.35))
    if bn is not None:                                                                      # a big red sewn-on button
        ball(red, (0.2, 0.2, 0.06), parent=bn, segs=20)
        torus(mat('#b02030', 0.6, tex=0, ground=0), 0.17, 0.03, parent=bn, loc=(0, 0, 0.04), segs=20, msegs=6)
        for hx, hz in ((-0.055, -0.055), (0.055, -0.055), (-0.055, 0.055), (0.055, 0.055)):
            ball(mat('#5a1018', 0.6, tex=0, ground=0), 0.028, parent=bn, loc=(hx, hz, 0.055))
        limb(thread, (-0.055, -0.055, 0.075), (0.055, 0.055, 0.075), 0.014, parent=bn)
        limb(thread, (0.055, -0.055, 0.075), (-0.055, 0.055, 0.075), 0.014, parent=bn)
    # felt blush patches
    f.blush(-0.62, -0.24, 0.14, 0.08, color='#ff9a8a'); f.blush(0.62, -0.24, 0.14, 0.08, color='#ff9a8a')
    if mood == 'hit':
        f.mouth(0.02, -0.38, 0.2, 0.08, 'wavy', width=0.05)
    elif mood == 'dizzy':
        f.mouth(0.02, -0.34, 0.2, 0.18, 'open', curve=0.2, tongue=True, inside='#6a2a30', tongue_color='#ff7a8a')
    else:                                                                                   # cross-stitched lopsided grin
        pts = [(-0.3 + 0.6 * t, -0.3 - 0.13 * math.sin(math.pi * t) + 0.06 * t) for t in np.linspace(0, 1, 9)]
        f.stroke(pts, 0.045, taper=(0.8, 1.0, 0.8), res=3)
        for (x, z) in pts[1:-1:2]:
            f.stroke([(x - 0.03, z + 0.07), (x + 0.03, z - 0.07)], 0.03, taper=(0.8, 1.0, 0.8), res=1)
    pot = node('pot', hd, (0.05, 0.06, 0.6), (-0.14 + pot_rot[0], -0.22 + pot_rot[1], pot_rot[2]))
    pt = lathe(iron, [(0.62, 0.0), (0.66, 0.06), (0.64, 0.36), (0.54, 0.52), (0.16, 0.58), (0.01, 0.58)], parent=pot, segs=28)
    cut(pt, ball(None, 0.24, parent=pot, loc=(-0.36, -0.52, 0.44)))                         # the dent
    torus(iron_d, 0.65, 0.06, parent=pot, loc=(0, 0, 0.02), segs=28, msegs=8)
    ball(rust, (0.18, 0.06, 0.13), parent=pot, loc=(0.4, -0.46, 0.24), rot=(0, 0, 0.7))
    ball(rust, (0.13, 0.05, 0.09), parent=pot, loc=(-0.55, 0.2, 0.2), rot=(0, 0, 1.9))
    tube(iron_d, [(0.6, 0, 0.3), (0.86, 0, 0.36), (1.02, 0, 0.32)], 0.06, parent=pot, segs=8)  # handle
    leaf = mat(LEAF, 0.5, sheen=0.3, tex=0, ground=0)                                         # a sprout through a hole in the pot
    limb(leaf, (0.1, 0.05, 0.5), (0.14, 0.05, 0.86), 0.035, parent=pot)
    for s in (-1, 1):
        ball(leaf, (0.13, 0.05, 0.06), parent=pot, loc=(0.14 + s * 0.12, 0.05, 0.88), rot=(0, s * -0.5, 0))

    # ---- loose straw knocked into the air
    if straw_k:
        for k, (x, y, z, a) in enumerate(((-0.75, -0.9, 3.4, 0.6), (0.6, -1.0, 3.6, -0.4), (0.95, -0.7, 2.6, 1.2), (-1.0, -0.6, 2.4, -1.0), (0.1, -1.15, 3.9, 0.2))):
            if k >= 5 * straw_k: break
            n = node('bit', root, (x, y, z), (0.3 * k, a, 0.5 * k))
            limb(straw, (0, 0, -0.16), (0, 0, 0.16), 0.04, parent=n)
