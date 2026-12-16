"""Drowned Cantor: a floating, waterlogged choir-singer in a tall pointed hood, with a halo ringing the hood's tip.

The model floats (its ragged hem hangs about 0.4 units above the floor at z = 0); the game adds the bob.

Frames
  idle      drifting, sleeves hanging open at its sides, kelp trailing.
  windup    the intake of breath: arms flung high overhead with a light kindling in each palm, body arched back,
            mouth opening. Reads as "about to cast".
  attack    the note: pitched forward, both arms thrust out towards the target, mouth wide and glowing, robe tails
            swept back.

Anchors
  halo    centre of the halo ring (pulse / flare it while casting).
  eye     between the eyes in the hood (eye glow).
  mouth   the singing mouth; bullets leave from here.
  handL / handR   the palms (charge glow on windup, muzzle flash on attack).

Keep live in the game: the bob, the soft body glow that grows while casting (`drawGlow` behind the sprite), a pulse
on `halo`, charge glows on the hands, teleport rings and smoke.
"""
import math
from lib import *

# floating and narrow: nothing reaches below the "feet" point, so it sits 93% down the cell to keep the cell small
SPEC = dict(id='cantor', span=80, density=2.2, target_z=3.93)

FRAMES = [('idle', dict()), ('windup', dict(act='windup')), ('attack', dict(act='attack'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = []

ROBE = '#2c6f86'; ROBE_D = '#1f5266'; HOOD = '#245a76'; TRIM = '#5fb4bc'; PALE = '#cfe8e4'; KELP = '#3f7a4c'; GLOW = '#7ff0e8'

BODY = [(0.03, 1.5), (0.8, 1.15), (1.15, 1.8), (1.12, 2.5), (0.95, 3.2), (0.75, 3.8), (0.4, 4.25)]
SEGS = 28


def _body_r(z):
    return float(np.interp(z, [q[1] for q in BODY], [q[0] for q in BODY]))


def build(root, p):
    act = p.get('act')
    lean = {'windup': -0.14, 'attack': 0.24}.get(act, 0.0)
    sweep = {'windup': -0.25, 'attack': 0.6}.get(act, 0.15)          # how far the tails trail behind
    robe = mat(ROBE, 0.75, sheen=0.4, tex=0.8, ground=0.25); robe_d = mat(ROBE_D, 0.8, sheen=0.3, ground=0.2)
    hood = mat(HOOD, 0.7, sheen=0.4, tex=0.7, ground=0); trim = mat(TRIM, 0.6, sheen=0.3, ground=0)
    pale = mat(PALE, 0.5, ground=0); kelp = mat(KELP, 0.6, ground=0.1)
    eye = glow(GLOW, 5); soft = glow(GLOW, 1.5, base='#3aa8a8')

    piv = node('piv', root, (0, 0, 2.6), (lean, 0, 0))
    body = node('body', piv, (0, 0, -2.6))

    # ---- robe: a bell that frays into hanging tatters
    def fray(x, y, z, a, i):
        s = int(round(a / math.tau * SEGS)) % SEGS
        k = max(0.0, 1 - (z - 1.15) / 1.4)                           # 1 at the hem, 0 higher up
        if i == 1:
            t = s % 4
            z += (-0.78, -0.2, 0.12, -0.2)[t] * (1.0 + 0.3 * math.sin(s * 2.3))
            if t == 0: x *= 0.86; y *= 0.86
        f = 1 + 0.06 * math.sin(a * 7) * (0.3 + k)                   # soft folds
        return (x * f, y * f + k * sweep * 0.35 * (0.6 + 0.4 * math.sin(s * 1.7)), z)
    lathe(robe, BODY, parent=body, segs=SEGS, squash=(1, 0.9), deform=fray, subsurf=1)
    # longer rags hanging inside the hem
    for i, a in enumerate(np.linspace(0, math.tau, 7, endpoint=False)):
        a += 0.35
        bx, by = math.sin(a) * 0.5, -math.cos(a) * 0.45
        L = 0.75 + 0.3 * math.sin(i * 2.1)
        tube(robe_d, [(bx, by, 1.6), (bx * 0.9, by * 0.9 + sweep * 0.25, 1.1), (bx * 0.7, by * 0.7 + sweep * 0.6, 1.2 - L)], [0.26, 0.2, 0.03], parent=body, flat=0.5)

    # glowing stole down the front, rope belt with a drowned bell
    def stole(u, v):
        z = 3.9 - v * 2.1; a = (u - 0.5) * 0.3
        r = _body_r(z) * 1.06 + 0.03
        return (math.sin(a) * r, -math.cos(a) * r * 0.9, z)
    surface(soft, stole, 3, 10, thickness=0.05, parent=body)
    ball(soft, (0.17, 0.09, 0.2), parent=body, loc=(0, -_body_r(1.72) * 0.96 - 0.04, 1.7))
    torus(mat('#b89a5a', 0.7), 1.08, 0.08, parent=body, loc=(0, 0, 2.75), scale=(1, 0.9, 1), rot=(0.08, 0, 0))
    tube(mat('#b89a5a', 0.7), [(0.62, -0.82, 2.72), (0.72, -0.95, 2.35), (0.7, -0.93, 2.05)], 0.055, parent=body)
    lathe(mat('#c9a658', 0.4, metal=0.5), [(0.2, 0), (0.24, 0.05), (0.16, 0.25), (0.05, 0.36)], parent=body, loc=(0.7, -0.93, 1.75), segs=12)
    # mantle over the shoulders with a scalloped edge
    lathe(trim, [(1.0, 3.42), (1.04, 3.62), (0.8, 4.02), (0.45, 4.3)], parent=body, segs=SEGS, squash=(1, 0.92), subsurf=1,
          deform=lambda x, y, z, a, i: (x, y, z - (0.16 * abs(math.sin(a * 4)) if i == 0 else 0)))
    # kelp caught on the shoulders and hem
    for (sx, sy, top, L, w) in [(-0.85, 0.4, 3.7, 1.8, 0.13), (0.62, 0.68, 3.7, 2.2, 0.11), (0.95, -0.15, 3.6, 1.2, 0.1), (-0.4, 0.82, 3.6, 1.4, 0.09)]:
        tube(kelp, [(sx, sy, top), (sx * 1.25, sy * 1.25 + sweep * 0.15, top - L * 0.45), (sx * 1.2 + 0.15, sy * 1.3 + sweep * 0.5, top - L * 0.8), (sx * 1.1, sy * 1.2 + sweep * 0.8, top - L)],
             [w, w * 1.2, w, 0.03], parent=body, flat=0.35)

    # ---- arms: wide bell sleeves, pale drowned hands
    for side in (-1, 1):
        sh = Vector((side * 0.68, 0, 3.88))
        if act == 'windup':   el, hand = Vector((side * 1.45, -0.1, 4.35)), Vector((side * 1.4, -0.35, 5.75))
        elif act == 'attack': el, hand = Vector((side * 1.45, -0.5, 3.9)), Vector((side * 1.02, -1.3, 4.95))
        else:                 el, hand = Vector((side * 1.25, -0.1, 3.3)), Vector((side * 1.62, -0.5, 2.6))
        d = (hand - el).normalized()
        tube(robe, [sh, el, hand - d * 0.25], [0.27, 0.28, 0.42], parent=body, segs=14)
        tube(robe_d, [hand - d * 0.5, hand - d * 0.2], [0.3, 0.35], parent=body, res=1, caps=False)
        # hanging sleeve tail
        tube(robe, [hand - d * 0.5 + Vector((0, 0, -0.2)), hand - d * 0.45 + Vector((side * 0.05, sweep * 0.3, -0.75)), hand - d * 0.4 + Vector((side * 0.05, sweep * 0.6, -1.35))], [0.27, 0.19, 0.03], parent=body, flat=0.5)
        ball(pale, 0.23, parent=body, loc=hand)
        # long fingers
        up = Vector((0, 0, 1)) if act == 'windup' else d
        for k in (-1, 0, 1):
            sp = Vector((k * 0.18, 0, 0)) if act != 'attack' else Vector((k * 0.18, 0, 0.0))
            spike(pale, hand + sp * 0.5, hand + sp * 1.2 + up * 0.46 + Vector((side * 0.04, -0.05, 0)), 0.08, parent=body)
        if act:                                                    # light kindling in the palms
            c = hand + (Vector((0, -0.05, 0.45)) if act == 'windup' else d * 0.5)
            ball(glow(GLOW, 2.4 if act == 'windup' else 3.2), 0.2 if act == 'windup' else 0.25, parent=body, loc=c, segs=12)
        anchor('handL' if side > 0 else 'handR', body, hand + up * 0.3)

    # ---- head: the tall hood, limp at the tip, around a dark hollow with two lights and a singing mouth
    head = node('head', body, (0, -0.05, 4.62), ({'windup': -0.3, 'attack': 0.1}.get(act, 0.0), 0, 0))
    droop = {'windup': 0.06, 'attack': 0.2}.get(act, 0.12)
    h = lathe(hood, [(0.5, -0.8), (0.92, -0.42), (1.0, 0.12), (0.93, 0.7), (0.72, 1.3), (0.47, 1.85), (0.25, 2.3), (0.04, 2.65)], parent=head, segs=SEGS, subsurf=1,
              deform=lambda x, y, z, a, i: (x, y + droop * max(0, z - 0.4) ** 2, z))
    cut(h, ball(None, (0.68, 0.8, 0.74), parent=head, loc=(0, -0.8, 0.0)))
    ball(mat('#04080a', 0.95, spec=0.0, tex=0, ground=0), (0.84, 0.8, 0.84), parent=head, loc=(0, 0.04, 0.0))
    torus(trim, 0.72, 0.08, parent=head, loc=(0, -0.62, 0.0), rot=(math.pi / 2, 0, 0), scale=(0.98, 1.02, 1))
    for side in (-1, 1):
        ball(eye, (0.13, 0.08, 0.17 if act != 'attack' else 0.12), parent=head, loc=(side * 0.28, -0.72, 0.16), rot=(0, side * (0.25 if act else -0.2), 0))
    mo = {'windup': 0.6, 'attack': 1.0}.get(act, 0.0)
    if mo:
        ball(glow(GLOW, 3.5), (0.12 + 0.05 * mo, 0.06, 0.1 + 0.14 * mo), parent=head, loc=(0, -0.73, -0.3))
    anchor('eye', head, (0, -0.85, 0.16))
    anchor('mouth', head, (0, -0.9, -0.32))
    # halo ringing the tip of the hood
    hz = 2.2; hy = droop * (hz - 0.4) ** 2
    torus(glow(GLOW, 2.6), 0.74, 0.07, parent=head, loc=(0, hy, hz), rot=(0.12, 0, 0), segs=32)
    anchor('halo', head, (0, hy, hz))
