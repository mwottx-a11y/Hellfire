"""Mother Soot (keeper): the friendly hub NPC, keeper of the pyre. A tiny hunched crone bundled in soot-grey
shawls and a knotted kerchief, kindling strapped to her back, leaning on a crooked stick with a little lantern.

Frames
  idle    leaning on her stick, watching you with two warm ember eyes.
  idle1   a small gesture: head cocked, free hand out of the shawl in a little beckoning wave, lantern lifted.
          Show it now and then (say for 0.6 s every few seconds, or while the player is in talking range).

STATES is empty (she has no AI states) and WALK is empty (she never walks). She faces the camera in the game but
all five directions are rendered.

Anchors
  lantern   the lantern on the crook of her stick: draw the live flame (drawFlame) and its light here.
  head      top of her kerchief, where the 2D art starts its smoke wisp.

Keep drawing live on top: the lantern flame, the smoke wisp, her gentle bob, the hub light. Her eyes and a small
ember inside the lantern are baked in.
"""
import math
from lib import *

SPEC = dict(id='keeper', span=64, density=2.2, scene=dict(rim='#ffd0a8', rim_strength=3.6))

FRAMES = [('idle', dict()), ('idle1', dict(wave=1.0))]
STATES = {}
WALK = []

SHAWL = '#5e525a'; SHAWL_L = '#7a6c74'; WRAP = '#9a7868'; TRIM = '#b4a098'; APRON = '#a05c3e'; SKIN = '#a8948c'
WOOD = '#7c5a40'; IRON = '#4a424a'; EMBER = '#ffb35a'; VOID = '#1c1418'


def build(root, p):
    wave = p.get('wave', 0.0)
    shawl = mat(SHAWL, 0.9, sheen=0.4); shawl_l = mat(SHAWL_L, 0.9, sheen=0.5); wrap = mat(WRAP, 0.85, sheen=0.4)
    trim = mat(TRIM, 0.8); apron = mat(APRON, 0.85, sheen=0.3); skin = mat(SKIN, 0.6); wood = mat(WOOD, 0.75, ground=0.15)
    iron = mat(IRON, 0.5, metal=0.4); void = mat(VOID, 0.9, spec=0, tex=0, ground=0); eye = glow(EMBER, 4)

    # little shoes
    for side in (-1, 1):
        ball(iron, (0.26, 0.4, 0.2), parent=root, loc=(side * 0.42, -0.95, 0.16))

    body = node('body', root, (0, 0, 0), (0.1, 0, wave * 0.05))
    # skirts: a soft bell, patched apron in front
    lathe(shawl, [(1.1, 0.0), (1.32, 0.12), (1.3, 0.6), (1.12, 1.5), (0.95, 2.2), (0.6, 2.75)], parent=body, squash=(1, 0.92), subsurf=1, segs=24)
    torus(trim, 1.3, 0.07, parent=body, loc=(0, 0, 0.3), scale=(1, 0.92, 1))

    def apron_fn(u, v):
        a = (u - 0.5) * 1.3
        z = 1.95 - v * 1.5
        r = 1.33 - 0.2 * (z - 0.4) / 1.5 + 0.02
        return (math.sin(a) * r, -math.cos(a) * r * 0.92, z)
    surface(apron, apron_fn, 7, 5, thickness=0.05, parent=body, subsurf=1)
    box(mat('#c47a4c', 0.85), (0.42, 0.08, 0.38), parent=body, loc=(-0.3, -1.2, 1.0), rot=(-0.12, 0, 0.1), bevel=0.03)
    # hump, and the shawl over it with a fringe of tassels
    ball(shawl_l, (1.0, 0.95, 0.85), parent=body, loc=(0, 0.3, 2.3))
    lathe(shawl_l, [(1.08, 1.55), (1.22, 1.68), (1.12, 2.2), (0.8, 2.75), (0.4, 3.0)], parent=body, squash=(1, 0.98), subsurf=1, segs=24)
    for k in range(14):
        a = k / 14 * math.tau + 0.2
        ball(trim, 0.1, parent=body, loc=(math.cos(a) * 1.24, math.sin(a) * 1.2, 1.56 - 0.05 * (k % 2)))
    ball(mat('#d8b070', 0.4, metal=0.6, tex=0.2), (0.14, 0.09, 0.14), parent=body, loc=(0, -1.0, 2.5))      # shawl pin

    # kindling for the pyre strapped across her back
    kn = node('kindling', body, (0, 1.12, 2.35), (0.15, 0.35, 0))
    for k, (dx, dz, ln) in enumerate(((-0.2, 0.0, 1.5), (0.02, 0.12, 1.75), (0.22, -0.02, 1.4), (0.0, -0.18, 1.6), (-0.1, 0.2, 1.3))):
        limb(wood, (-ln, dx * 0.6 + 0.05, dz), (ln, dx * 0.6 + 0.05, dz + 0.05), 0.11, 0.09, parent=kn)
        ball(mat('#2a2024', 0.9), 0.1, parent=kn, loc=(ln + 0.03, dx * 0.6 + 0.05, dz + 0.05))
    for x in (-0.55, 0.55):
        torus(trim, 0.3, 0.05, parent=kn, loc=(x, 0.05, 0.03), rot=(0, math.pi / 2, 0))
    ball(glow('#ff8a3a', 2.5), 0.08, parent=kn, loc=(1.82, 0.06, 0.17))                     # one stick still smoulders

    # head: kerchief knotted under the chin, dark face, ember eyes, a long nose
    head = node('head', body, (0, -0.5, 3.25), (-0.02 + wave * 0.05, wave * 0.22, wave * 0.12))
    h = ball(wrap, (1.0, 0.98, 0.95), parent=head, segs=32)
    cut(h, ball(None, (0.7, 0.7, 0.6), parent=head, loc=(0, -0.72, -0.08)))
    ball(void, (0.8, 0.76, 0.74), parent=head, loc=(0, -0.02, -0.04))
    torus(trim, 0.7, 0.08, parent=head, loc=(0, -0.66, -0.08), rot=(math.pi / 2, 0, 0), scale=(1, 0.86, 1))
    for side in (-1, 1):
        ball(eye, (0.11, 0.07, 0.15), parent=head, loc=(side * 0.3, -0.72, 0.0))
    spike(skin, (0, -0.68, -0.14), (0, -1.12, -0.36), 0.15, parent=head, bend=(0, -0.1, 0.06))
    ball(wrap, (0.26, 0.2, 0.2), parent=head, loc=(0, -0.82, -0.72))                        # knot
    for side in (-1, 1):
        tube(wrap, [(side * 0.08, -0.85, -0.75), (side * 0.3, -0.98, -1.0), (side * 0.42, -0.95, -1.35)], [0.12, 0.13, 0.04], parent=head, flat=0.4, segs=8)
    tube(wrap, [(0, 0.55, 0.5), (0, 0.95, 0.4), (0.08, 1.12, 0.1)], [0.36, 0.22, 0.05], parent=head, flat=0.6)   # kerchief point at the back
    anchor('head', head, (0, 0, 0.95))

    # crooked stick with a lantern on its hook (right hand, +X)
    st = node('stick', body, (1.5, -0.62, 0), (wave * -0.12, 0.03 - wave * 0.1, 0))
    lz = wave * 0.35
    tube(wood, [(0.05, 0, 0.0 + lz), (-0.05, 0.02, 1.4 + lz), (0.06, -0.02, 2.7 + lz), (-0.02, 0, 3.6 + lz), (0.05, -0.1, 4.15 + lz), (0.3, -0.3, 4.3 + lz), (0.45, -0.42, 4.05 + lz)],
         [0.1, 0.11, 0.1, 0.09, 0.08, 0.07, 0.05], parent=st, segs=10)
    ball(wood, 0.13, parent=st, loc=(-0.02, 0.02, 2.05 + lz))
    lp = (0.45, -0.42, 3.55 + lz)
    limb(iron, (0.45, -0.42, 4.05 + lz), (lp[0], lp[1], lp[2] + 0.3), 0.025, parent=st)
    lathe(iron, [(0.03, 0.3), (0.2, 0.22), (0.24, 0.17)], parent=st, loc=lp, segs=10)
    lathe(iron, [(0.2, -0.26), (0.24, -0.2), (0.1, -0.16)], parent=st, loc=lp, segs=10)
    for k in range(4):
        a = k / 4 * math.tau + 0.4
        limb(iron, (lp[0] + math.cos(a) * 0.2, lp[1] + math.sin(a) * 0.2, lp[2] - 0.2), (lp[0] + math.cos(a) * 0.2, lp[1] + math.sin(a) * 0.2, lp[2] + 0.2), 0.025, parent=st)
    ball(glow('#ff9a3a', 3.0), (0.13, 0.13, 0.16), parent=st, loc=lp)
    anchor('lantern', st, lp)

    # arms: short sleeves of shawl, mitten hands
    hr = (1.48, -0.66, 2.0 + lz * 0.9)
    tube(shawl_l, [(0.85, -0.2, 2.45), (1.3, -0.35, 2.1 + lz * 0.4), hr], [0.3, 0.27, 0.22], parent=body)
    ball(skin, 0.2, parent=body, loc=hr)
    if wave:
        hl = (-1.5, -0.95, 2.55)
        tube(shawl_l, [(-0.85, -0.2, 2.45), (-1.4, -0.5, 2.0), hl], [0.3, 0.26, 0.2], parent=body)
        ball(skin, 0.2, parent=body, loc=(hl[0], hl[1] - 0.02, hl[2] + 0.12))
        for k in (-1, 0, 1):
            limb(skin, (hl[0] + k * 0.1, hl[1] - 0.02, hl[2] + 0.2), (hl[0] + k * 0.17 - 0.05, hl[1] - 0.08, hl[2] + 0.46 - abs(k) * 0.05), 0.065, 0.05, parent=body)
    else:
        hl = (-0.5, -1.12, 1.85)
        tube(shawl_l, [(-0.85, -0.2, 2.45), (-1.05, -0.75, 2.0), hl], [0.3, 0.26, 0.2], parent=body)
        ball(skin, 0.2, parent=body, loc=hl)
