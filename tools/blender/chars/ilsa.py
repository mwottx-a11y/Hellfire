"""Ilsa the Chainsmith (ilsa): hub NPC, the smith. A big, broad-shouldered woman who was once made to forge the
Ashen King's chains: soot-black leather apron over a rust-red tunic, bare scarred forearms, broken iron shackles
still on both wrists with short chain stubs hanging, short cropped dark hair with one ember-orange streak, and a
heavy smithing hammer.

Frames
  idle    weight on one leg, hammer resting on her shoulder, free fist on her hip.
  idle1   a small gesture: hammer lowered to her side (head on the floor), free hand raised open in greeting,
          head lifted. Show it now and then (say for 0.6-0.8 s every few seconds, or when the player comes
          into range).

STATES is empty (no AI states) and WALK is empty (she never walks). She faces the camera in the game but all five
directions are rendered.

Anchors
  hammer  centre of the hammer head: where the game may throw sparks (on the shoulder in idle, by her foot in idle1).
  head    top of her head (speech bubble / emote marker).

Keep drawing live on top: sparks off the hammer, her gentle bob, the forge light. The ember streak in her hair has a
faint baked glow.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='ilsa', span=84, density=2.2, scene=dict(rim='#ffd0a8', rim_strength=3.6))

FRAMES = [('idle', dict()), ('idle1', dict(gesture=1.0))]
STATES = {}
WALK = []

TUNIC = '#a8442e'; TUNIC_D = '#86321f'; APRON = '#342e2e'; TRIM = '#6a4e3c'; SKIN = '#d09670'; SCAR = '#f0c4ac'
HAIR = '#262028'; EMBER = '#ff8a3a'; TROUSER = '#4c3e3a'; BOOT = '#3a2e2a'; IRON = '#78727e'; IRON_L = '#a49eaa'
WOOD = '#8a6040'; BRASS = '#d8a850'; RAG = '#d8c8b0'

W = 2.3                                     # waist height: the chest turns about it

TORSO = [(0.95, 2.1), (0.97, 2.4), (1.03, 2.8), (1.18, 3.35), (1.26, 3.8), (1.14, 4.15), (0.72, 4.45), (0.38, 4.6)]
SKIRT = [(1.14, 0.92), (1.12, 1.2), (1.04, 1.7), (0.98, 2.2), (0.96, 2.45)]
SQ = 0.78                                   # front-to-back squash of the body


def _bust(z, front):
    """Forward bulge of the chest at height z; front is 1 at the centre front, 0 at the sides."""
    return 0.16 * math.exp(-((z - 3.35) / 0.32) ** 2) * max(0.0, front) ** 2


def _r(z):
    prof = SKIRT[:-1] + TORSO[1:]
    return float(np.interp(z, [q[1] for q in prof], [q[0] for q in prof]))


def _frame(x, z):
    """Euler rotation whose local Z points along z and local X as close to x as possible."""
    z = Vector(z).normalized(); x = Vector(x); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def _chain(m, parent, start, n=3, sway=0.0):
    """Short broken chain hanging from `start`: n whole links and a snapped half link."""
    d = Vector((sway, 0, -1)).normalized(); p = Vector(start)
    for i in range(n):
        c = p + d * (0.12 + i * 0.2)
        side = Vector((1, 0, 0)) if i % 2 else Vector((0, 1, 0))
        torus(m, 0.09, 0.04, parent=parent, loc=c, rot=_frame(d, side), scale=(1.45, 1, 1), segs=14, msegs=6)
    c = p + d * (0.12 + n * 0.2 - 0.03)
    tube(m, [c + Vector((0.07, 0, 0.08)), c + Vector((0.1, 0, -0.05)), c + Vector((0.0, 0, -0.13)), c + Vector((-0.08, 0, -0.07))], 0.038, parent=parent, segs=6, res=3)


def _hammer(parent, grip, up, side):
    """Smithing hammer: local origin at the grip, +Z along the haft to the head, +X along the head (face end)."""
    h = node('hammer', parent, grip, _frame(side, up))
    iron = mat(IRON, 0.45, metal=0.6, tex=0.5); face = mat(IRON_L, 0.3, metal=0.75, tex=0.3)
    wood = mat(WOOD, 0.65); wrap = mat('#5a3e2c', 0.8)
    limb(wood, (0, 0, -0.5), (0, 0, 2.0), 0.085, 0.1, parent=h)
    limb(wrap, (0, 0, -0.38), (0, 0, 0.3), 0.115, parent=h)
    ball(iron, 0.13, parent=h, loc=(0, 0, -0.55))
    hz = 2.05
    box(iron, (1.15, 0.52, 0.52), parent=h, loc=(0.27, 0, hz), bevel=0.05)
    box(face, (0.16, 0.62, 0.62), parent=h, loc=(0.9, 0, hz), bevel=0.04)
    plate(iron, [(-0.3, -0.26), (-0.62, -0.06), (-0.62, 0.06), (-0.3, 0.26)], 0.52, parent=h, loc=(0, 0, hz), bevel=0.02)   # cross peen
    box(mat(BRASS, 0.35, metal=0.7, tex=0.2), (0.12, 0.56, 0.56), parent=h, loc=(0.0, 0, hz), bevel=0.02)
    anchor('hammer', h, (0.27, 0, hz))


def build(root, p):
    g = p.get('gesture', 0.0)
    root = node('fig', root, scale=1.08)
    tunic = mat(TUNIC, 0.8, sheen=0.4); tunic_d = mat(TUNIC_D, 0.8, sheen=0.4)
    apron = mat(APRON, 0.5, spec=0.55, sheen=0.2, tex=0.7); trim = mat(TRIM, 0.7)
    skin = mat(SKIN, 0.55, sheen=0.2, tex=0.2); scar = mat(SCAR, 0.5); hair = mat(HAIR, 0.7, sheen=0.3)
    trouser = mat(TROUSER, 0.85, sheen=0.3); boot = mat(BOOT, 0.6); iron = mat(IRON, 0.45, metal=0.6, tex=0.5)
    brass = mat(BRASS, 0.35, metal=0.7, tex=0.2)

    # ---- pose numbers: idle stands on her right (+X) leg, idle1 square on both
    sx, hip_roll, chest_roll = (0.1, -0.05, 0.09) if not g else (0.0, 0.0, -0.03)

    # ---- legs and boots (feet planted)
    for side in (-1, 1):
        hip = Vector((side * 0.5 + sx, 0, 1.55 + side * hip_roll * -0.5))
        if not g and side < 0:                    # the resting leg: knee bent, foot forward and out
            ank, knee = Vector((-0.74, -0.28, 0.4)), Vector((-0.66, -0.3, 0.98))
        else:
            ank = Vector((side * 0.6, -0.04, 0.4)); knee = (hip + ank) / 2 + Vector((side * 0.03, -0.05, 0))
        tube(trouser, [hip, knee, ank], [0.4, 0.34, 0.3], parent=root)
        limb(boot, ank + Vector((0, 0, 0.32)), (ank.x, ank.y, 0.2), 0.33, 0.3, parent=root)
        ball(boot, (0.34, 0.5, 0.24), parent=root, loc=(ank.x, ank.y - 0.18, 0.2))
        ball(iron, (0.28, 0.2, 0.18), parent=root, loc=(ank.x, ank.y - 0.52, 0.2))         # iron toe cap
        torus(trim, 0.33, 0.05, parent=root, loc=(ank.x, ank.y, 0.55))

    # ---- pelvis: tunic skirt, apron skirt, belt
    body = node('body', root, (sx, 0, 0), (0, hip_roll, 0))
    lathe(tunic, [(0.6, 0.9)] + SKIRT, parent=body, squash=(1, SQ), subsurf=1, segs=24)
    torus(tunic_d, 1.14, 0.06, parent=body, loc=(0, 0, 0.95), scale=(1, SQ, 1))

    def apron_fn(z0, z1, a0, a1, flare=0.0):
        def fn(u, v):
            z = z1 + (z0 - z1) * v
            half = a1 + (a0 - a1) * v
            a = (u - 0.5) * 2 * half
            r = _r(max(z, 0.92)) + 0.07 + flare * max(0, 0.95 - z)
            return (math.sin(a) * r, -math.cos(a) * r * SQ - _bust(z, math.cos(a * 1.6)), z)
        return fn
    surface(apron, apron_fn(0.62, 2.5, 1.25, 1.12, 0.35), 9, 10, thickness=0.06, parent=body, subsurf=1)
    torus(mat('#4a3e3a', 0.6, sheen=0.2), 1.08, 0.1, parent=body, loc=(0, 0, 2.45), scale=(1, SQ, 1))   # belt
    box(brass, (0.28, 0.08, 0.26), parent=body, loc=(0, -0.95, 2.45), bevel=0.03)
    box(mat(APRON, 0.6), (0.14, 0.06, 0.12), parent=body, loc=(0, -0.99, 2.45), bevel=0.02)
    # apron pocket with tongs, and a rag tucked in the belt at the back
    box(mat('#2c2626', 0.55, spec=0.5), (0.55, 0.08, 0.45), parent=body, loc=(0.42, -0.85, 1.75), rot=(-0.05, 0, 0.42), bevel=0.04)
    for k in (-1, 1):
        limb(iron, (0.36 + k * 0.05, -0.9, 1.8), (0.45 + k * 0.1, -0.95, 2.25), 0.035, parent=body)
    surface(mat(RAG, 0.85, sheen=0.4), lambda u, v: (-0.95 + u * 0.4, 0.55 + u * 0.2 + v * 0.05, 2.5 - v * 0.75 + math.sin(u * 5) * 0.04), 4, 5, thickness=0.05, parent=body)

    # ---- chest: turns about the waist
    ch = node('chest', body, (0, 0, W), (0, chest_roll, 0))
    c0 = node('chest0', ch, (0, 0, -W))
    lathe(tunic, TORSO, parent=c0, squash=(1, SQ), subsurf=1, segs=24, deform=lambda x, y, z, a, i: (x, y - _bust(z, -math.sin(a)), z))
    surface(apron, apron_fn(2.35, 3.95, 1.12, 0.5), 7, 7, thickness=0.06, parent=c0, subsurf=1)               # bib
    for side in (-1, 1):                                                                                     # neck strap
        tube(mat('#2a2424', 0.6), [(side * 0.48, -0.9, 3.95), (side * 0.48, -0.62, 4.35), (side * 0.42, -0.1, 4.55), (side * 0.2, 0.42, 4.45)], 0.07, parent=c0, segs=8)
        ball(brass, 0.07, parent=c0, loc=(side * 0.47, -0.97, 3.9))
    for side in (-1, 1):                                                                                     # big shoulders
        ball(tunic, (0.52, 0.5, 0.5), parent=c0, loc=(side * 1.3, 0, 4.0))

    # ---- arms: rust sleeves to above the elbow, bare forearms, shackles with broken chain
    def arm(side, E, H, hand=True):
        S = Vector((side * 1.32, 0, 4.0)); E = Vector(E); H = Vector(H)
        Wr = H + (E - H).normalized() * 0.24
        mid = S + (E - S) * 0.72
        tube(tunic, [S, (S + mid) / 2, mid], [0.42, 0.41, 0.38], parent=c0)
        torus(tunic_d, 0.37, 0.07, parent=c0, loc=mid, rot=_frame((1, 0, 0), mid - S))
        tube(skin, [S + (E - S) * 0.6, E, Wr], [0.34, 0.33, 0.25], parent=c0)
        f = (Wr - E)
        for t, k in ((0.3, 1), (0.55, -1)):                                     # scars across the forearm
            q = E + f * t + Vector((0, -0.3, 0))
            limb(scar, q + Vector((-0.12 * k, 0, 0.06)), q + Vector((0.12 * k, 0, -0.06)), 0.035, parent=c0)
        cuff = node('cuff', c0, Wr - f.normalized() * 0.05, _frame((1, 0, 0), f))
        lathe(iron, [(0.3, -0.17), (0.36, -0.13), (0.36, 0.13), (0.3, 0.17)], parent=cuff, segs=16)
        for z in (-0.15, 0.15):
            torus(mat(IRON_L, 0.35, metal=0.7), 0.34, 0.03, parent=cuff, loc=(0, 0, z), segs=20, msegs=6)
        ball(mat(IRON_L, 0.35, metal=0.7), 0.08, parent=cuff, loc=(0, -0.36, 0))                      # rivet
        bot = cuff.matrix_basis @ Vector((0, 0, 0))
        _chain(iron, c0, (bot.x, bot.y, bot.z - 0.3), 3 if side > 0 else 2, sway=0.15 * side)
        if hand:
            ball(skin, (0.25, 0.24, 0.26), parent=c0, loc=H)
        return H

    if not g:
        Hh = arm(1, (1.78, -0.25, 2.85), (1.18, -0.98, 3.45))
        arm(-1, (-2.02, 0.2, 3.1), (-1.25, -0.25, 2.55))
        _hammer(c0, Hh, (0.15, 1.5, 1.7), (1, 0, 0))
    else:
        Hh = arm(1, (1.75, 0.08, 3.1), (1.82, -0.22, 2.3))
        Hl = arm(-1, (-2.05, -0.35, 4.2), (-1.92, -0.72, 5.05), hand=False)
        # open hand raised in greeting, palm to the front, thumb towards her
        ball(skin, (0.24, 0.12, 0.26), parent=c0, loc=Hl + Vector((0, -0.04, 0.1)))
        for k, a in enumerate((-0.32, -0.1, 0.12, 0.34)):
            b = Hl + Vector((math.sin(a) * 0.2 - 0.02, -0.06, 0.28))
            limb(skin, b, b + Vector((math.sin(a) * 0.26, -0.02, math.cos(a) * 0.26 - (0.04 if k in (0, 3) else 0))), 0.07, 0.06, parent=c0)
        limb(skin, Hl + Vector((0.15, -0.06, 0.06)), Hl + Vector((0.4, -0.1, 0.22)), 0.08, 0.065, parent=c0)
        _hammer(c0, Hh, (0.03, -0.03, -1), (0, -1, 0))

    # ---- head: square jaw, cropped dark hair with an ember streak, plain eyes with a glint
    limb(skin, (0, -0.02, 4.3), (0, -0.12, 4.95), 0.36, 0.32, parent=c0)
    head = node('head', c0, (0, -0.15, 5.25), (-0.14 * g, -0.04 if not g else 0.06, 0.06 - 0.22 * g))
    ball(skin, (0.55, 0.57, 0.63), parent=head, segs=32)
    ball(skin, (0.44, 0.42, 0.32), parent=head, loc=(0, -0.13, -0.3))
    cap = ball(hair, (0.6, 0.63, 0.58), parent=head, loc=(0, 0.06, 0.14), segs=32)
    cut(cap, ball(None, (0.6, 0.6, 0.74), parent=head, loc=(0, -0.64, -0.26)))
    # a short tousled crop on top, and one ember-orange lock swept forward over the brow
    ball(hair, (0.34, 0.34, 0.16), parent=head, loc=(-0.1, -0.22, 0.66), rot=(0.35, -0.15, 0.2))
    ball(hair, (0.3, 0.34, 0.14), parent=head, loc=(0.1, 0.08, 0.72), rot=(0.1, 0.1, -0.2))
    for side in (-1, 1):                                                                            # sideburns
        ball(hair, (0.07, 0.12, 0.2), parent=head, loc=(side * 0.53, -0.18, 0.02))
    tube(glow(EMBER, 0.9, base='#e8702a'), [(0.05, 0.3, 0.72), (0.15, -0.1, 0.8), (0.3, -0.42, 0.62), (0.42, -0.5, 0.36), (0.47, -0.42, 0.16)],
         [0.07, 0.095, 0.09, 0.065, 0.03], parent=head, segs=8)
    for side in (-1, 1):
        ball(skin, (0.08, 0.1, 0.14), parent=head, loc=(side * 0.57, 0.02, -0.04))                  # ears
        torus(mat(BRASS, 0.3, metal=0.8, tex=0, ground=0), 0.07, 0.02, parent=head, loc=(side * 0.6, -0.02, -0.22), rot=(0, math.pi / 2, 0), segs=12, msegs=6)
        ball(mat('#2a1a18', 0.3, tex=0, ground=0), (0.075, 0.04, 0.09), parent=head, loc=(side * 0.2, -0.53, 0.02))
        ball(mat('#ffffff', 0.2, tex=0, ground=0), 0.024, parent=head, loc=(side * 0.2 + 0.025, -0.565, 0.05))
        tube(hair, [(side * 0.1, -0.56, 0.16), (side * 0.2, -0.56, 0.2), (side * 0.31, -0.5, 0.17)], [0.03, 0.035, 0.02], parent=head, segs=6)
    ball(skin, (0.09, 0.11, 0.12), parent=head, loc=(0, -0.58, -0.08))
    for z, w in ((-0.27, 0.11), (-0.31, 0.09)):                                                       # lips
        limb(mat('#b0564a', 0.45, tex=0), (-w, -0.535, z), (w, -0.535, z), 0.03, parent=head)
    anchor('head', head, (0, 0.06, 0.8))
