"""Mother Soot (keeper), chibi style (see STYLE.md): the friendly hub NPC, keeper of the pyre. A tiny round granny
bundled in a soot-plum shawl and a rust apron, with a big head in a knotted kerchief (its knot sticks up like two
little ears), wisps of white hair, a round nose, rosy cheeks and warm ember eyes. A bundle of kindling is strapped to
her back and she leans on a crooked stick with a little lantern hanging from its crook.

Frames
  idle    leaning on her stick, smiling, watching you with two warm ember eyes.
  idle1   a small gesture: head cocked, free hand out of the shawl in a little beckoning wave, lantern lifted.
          Show it now and then (say for 0.6 s every few seconds, or while the player is in talking range).

STATES is empty (she has no AI states) and WALK is empty (she never walks).

Anchors
  lantern   the lantern on the crook of her stick: draw the live flame (drawFlame) and its light here.
  head      top of her kerchief, where the game starts its smoke wisp.

Keep drawing live on top: the lantern flame, the smoke wisp, her gentle bob, the hub light.
"""
import math
from lib import *

SPEC = dict(id='keeper', span=64, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict()), ('idle1', dict(wave=1.0))]
STATES = {}
WALK = []

SHAWL = '#7a6488'; SHAWL_D = '#56466a'; KERCHIEF = '#c05a4a'; APRON = '#c8784a'; SKIN = '#f0c8b0'; HAIR = '#fffaf0'
WOOD = '#8a6040'; IRON = '#4a4458'; EMBER = '#ffb35a'; BOOT = '#4a3440'
S = 1.1
HEAD_C, HEAD_R = (0, -0.25, 2.35), (0.95, 0.86, 0.9)


def build(root, p):
    wave = p.get('wave', 0.0)
    shawl = mat(SHAWL, 0.7, sheen=0.5, tex=0.2, ground=0.2); shawl_d = mat(SHAWL_D, 0.7, sheen=0.4, tex=0.2, ground=0.2)
    kerchief = mat(KERCHIEF, 0.6, sheen=0.4, tex=0.15, ground=0); skin = mat(SKIN, 0.5, spec=0.25, tex=0, ground=0)
    wood = mat(WOOD, 0.6, tex=0.3, ground=0); iron = mat(IRON, 0.4, metal=0.5, tex=0.1, ground=0)

    g = node('g', root, (0, 0, 0), (0, 0, 0), S)
    for side in (-1, 1):                                               # little boots peeking out
        ball(mat(BOOT, 0.5, tex=0.1, ground=0.2), (0.26, 0.36, 0.2), parent=g, loc=(side * 0.36, -0.55, 0.18))
    body = node('body', g, (0, 0, 0), (0.18, 0, 0))                    # hunched forwards
    lathe(shawl, [(0.95, 0.05), (1.1, 0.15), (1.05, 0.6), (0.95, 1.1), (0.78, 1.55), (0.45, 1.85), (0.15, 1.95)], parent=body, squash=(1, 0.92), subsurf=1,
          deform=lambda x, y, z, a, i: (x, y, z - 0.08 * max(0, 1 - z / 0.6) * math.cos(a * 7)))
    lathe(shawl_d, [(1.0, 1.2), (1.08, 1.3), (1.0, 1.55), (0.7, 1.85), (0.35, 2.0)], parent=body, squash=(1, 0.94), subsurf=1)   # shawl over the shoulders
    for i in range(14):                                                # tassels on the shawl's edge
        a = i / 14 * math.tau
        ball(shawl_d, (0.08, 0.08, 0.12), parent=body, loc=(math.cos(a) * 1.07, math.sin(a) * 1.0, 1.14))
    def apron(u, v):
        x = (u - 0.5) * (0.9 + 0.3 * v)
        return (x, -1.0 - 0.08 * v + 0.12 * (abs(u - 0.5) * 2) ** 2, 1.25 - v * 1.05)
    surface(mat(APRON, 0.65, sheen=0.3, tex=0.2, ground=0), apron, 5, 6, thickness=0.05, parent=body)
    ball(mat('#ffd27a', 0.5, tex=0, ground=0), (0.12, 0.05, 0.12), parent=body, loc=(0.18, -1.08, 0.7))     # a patch on the apron
    # kindling bundle strapped to her back
    for k in range(6):
        x = (k - 2.5) * 0.12
        limb(wood, (x, 0.95, 0.75 + (k % 2) * 0.08), (x * 1.3, 1.05, 2.25 + (k % 3) * 0.12), 0.06, 0.05, parent=body)
    torus(mat('#d8b070', 0.8, tex=0, ground=0), 0.38, 0.05, parent=body, loc=(0, 1.0, 1.4), rot=(0, 0, 0), scale=(1, 0.6, 1))

    # the stick with its lantern (her right hand, -X)
    lift = wave * 0.35
    st = node('stick', body, (-1.0, -0.18, 1.2 + lift), (0.0, 0.1, 0))
    tube(wood, [(0, 0, -1.2 - lift), (0.05, 0, 0.2), (-0.05, 0, 0.9), (-0.15, 0, 1.25), (-0.4, 0, 1.25), (-0.48, 0, 1.05)], [0.07, 0.065, 0.06, 0.055, 0.05, 0.045], parent=st, segs=8)
    lp = (-0.48, 0, 0.62)
    limb(iron, (-0.48, 0, 1.02), (-0.48, 0, 0.82), 0.02, parent=st)
    lathe(iron, [(0.05, 0.38), (0.17, 0.4), (0.16, 0.48)], parent=st, loc=(-0.48, 0, 0.0), segs=12)
    lathe(iron, [(0.15, 0.76), (0.15, 0.82), (0.05, 0.87)], parent=st, loc=(-0.48, 0, 0.0), segs=12)
    for k in range(4):
        a = k / 4 * math.tau + 0.4
        limb(iron, (-0.48 + math.cos(a) * 0.14, math.sin(a) * 0.14, 0.46), (-0.48 + math.cos(a) * 0.14, math.sin(a) * 0.14, 0.78), 0.018, parent=st)
    ball(glow(EMBER, 3.0), (0.11, 0.11, 0.14), parent=st, loc=lp)
    anchor('lantern', st, lp)
    ball(skin, 0.2, parent=body, loc=(-1.0, -0.18, 1.25 + lift))                                  # hand on the stick
    limb(shawl_d, (-0.7, -0.1, 1.6), (-0.97, -0.16, 1.3 + lift), 0.17, 0.16, parent=body)
    # the free hand: tucked in the shawl, or out in a little wave
    if wave:
        limb(shawl_d, (0.7, -0.1, 1.6), (1.0, -0.5, 2.05), 0.17, 0.16, parent=body)
        ball(skin, 0.2, parent=body, loc=(1.05, -0.55, 2.22))
        for k in range(3):
            spike(skin, (1.0 + k * 0.07, -0.6, 2.3), (0.98 + k * 0.1, -0.78, 2.4 + k * 0.03), 0.05, parent=body)
    else:
        ball(skin, 0.19, parent=body, loc=(0.42, -0.98, 1.3))

    # the big head
    head = node('head', body, HEAD_C, (-0.15 - wave * 0.05, wave * 0.28, wave * 0.1))
    ball(skin, HEAD_R, parent=head, segs=36)
    kc = lathe(kerchief, [(0.3, -0.75), (0.85, -0.55), (1.0, -0.1), (1.0, 0.35), (0.82, 0.7), (0.45, 0.92), (0.05, 0.98)], parent=head, segs=36, squash=(1.02, 0.98))
    cut(kc, ball(None, (0.9, 0.85, 0.82), parent=head, loc=(0, -0.95, -0.2), segs=28))
    for side in (-1, 1):                                               # the knot, sticking up like two little ears
        tube(kerchief, [(side * 0.08, 0.15, 0.9), (side * 0.3, 0.15, 1.15), (side * 0.48, 0.2, 1.3)], [0.12, 0.13, 0.04], parent=head, flat=0.45, segs=10)
    ball(kerchief, 0.14, parent=head, loc=(0, 0.12, 0.96))
    for k in range(5):
        tube(kerchief, [(-0.35 + k * 0.17, -0.1, 0.92 - 0.02 * k), (-0.35 + k * 0.17, -0.12, 0.88)], 0.03, parent=head)
    anchor('head', head, (0, 0.1, 1.1))
    hair = mat(HAIR, 0.7, tex=0, ground=0)
    for side in (-1, 1):                                               # wisps of white hair under the kerchief
        for k in range(2):
            ball(hair, (0.16, 0.1, 0.2), parent=head, loc=(side * (0.72 + k * 0.12), -0.5 + k * 0.15, 0.25 - k * 0.15), rot=(0, side * 0.4, 0))
    f = Face(head, (0, 0, 0), HEAD_R)
    for side in (-1, 1):
        x = side * 0.34
        if wave:
            f.eye(x, 0.08, 0.2, 0.22, iris='#e07a1a', iris2='#ffd060', glowing=0.4, pupil='#3a1408', lid=0.2, tilt=-0.35, iris_size=0.84, pupil_size=0.5)
        else:
            f.closed(x, 0.08, 0.2, 0.18, '^', width=0.065)
        f.stroke([(side * 0.58, 0.02), (side * 0.66, -0.06)], 0.03, res=1)          # smile wrinkles
        f.brow(x, 0.38, 0.1, -0.2, 0.06, '#e0d8d0', arch=0.2)
    f.blush(-0.55, -0.22, 0.16, 0.09, color='#ff9a8a'); f.blush(0.55, -0.22, 0.16, 0.09, color='#ff9a8a')
    f.mouth(0, -0.4, 0.14, 0.08, 'open' if wave else 'smile', curve=0.6, width=0.045)
    ball(mat('#f4b4a0', 0.5, spec=0.3, tex=0, ground=0), (0.16, 0.13, 0.13), parent=head, loc=tuple(f.at(0, -0.17, 0.05)))   # round nose
