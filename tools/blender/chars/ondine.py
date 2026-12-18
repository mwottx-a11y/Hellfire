"""Ondine, the Last Voice (ondine): hub NPC. The one chorister of a drowned cathedral choir who never stopped
singing. Slender, sea-glass skin, long wet dark-teal hair strung with a few pearls, a tattered white surplice and
teal bands over a teal cassock, all dripping, bare feet in a small puddle. She carries a conch-shell lantern that burns
with a cold cyan flame.

Frames
  idle    lantern cradled at her chest in both hands, head bowed over it, eyes closed.
  idle1   a small gesture: singing. Head lifted, mouth open, lantern raised high on one palm, the other hand held
          out. Show it now and then (say for 0.8-1.2 s every few seconds, or when the player comes into range).

STATES is empty (no AI states) and WALK is empty (she never walks). She faces the camera in the game but all five
directions are rendered.

Anchors
  lantern   the flame in the conch shell: draw the live flicker and its cold light here.
  head      top of her head (speech bubble / the notes of her song).

Keep drawing live on top: the flame flicker and its light, drifting music notes or water drips, her gentle sway.
The flame and a faint glow in the shell are baked in.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='ondine', span=84, density=2.2, scene=dict(rim='#bfe8ff', rim_strength=3.6))

FRAMES = [('idle', dict()), ('idle1', dict(sing=1.0))]
STATES = {}
WALK = []

SKIN = '#cdf2e6'; SKIN_D = '#8fc8be'; WHITE = '#e4f0f0'; WHITE_D = '#c0d8da'; TEAL = '#2f7f80'; TEAL_D = '#1d6264'
HAIR = '#1a5256'; PEARL = '#f4f0ea'; SHELL = '#f0dcc6'; SHELL_P = '#ec9e96'; FLAME = '#8ff8ff'; WATER = '#c8f6f4'

CASSOCK = [(0.95, 0.06), (0.93, 0.4), (0.8, 1.1), (0.66, 2.0), (0.58, 2.7), (0.6, 3.1), (0.68, 3.6), (0.7, 3.95), (0.56, 4.25), (0.26, 4.45)]
SURPLICE = [(1.08, 1.2), (1.0, 1.6), (0.86, 2.3), (0.75, 2.85), (0.77, 3.4), (0.81, 3.8), (0.66, 4.18), (0.3, 4.42)]
SQ = 0.84


def _r(prof, z):
    return float(np.interp(z, [q[1] for q in prof], [q[0] for q in prof]))


def _frame(x, z):
    """Euler rotation whose local Z points along z and local X as close to x as possible."""
    z = Vector(z).normalized(); x = Vector(x); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def _tatter(a, k=11, depth=0.3):
    """Ragged hem: how far the hem is torn up at angle a (0 .. depth)."""
    t = (a * k / math.tau) % 1.0
    return depth * (0.5 + 0.5 * math.sin(a * 3.0 + 1.0)) * abs(t * 2 - 1) ** 1.5


def _lantern(parent, loc, water):
    """Conch-shell lantern: spire down, flared pink lip, a cold cyan flame burning in the mouth."""
    ln = node('lantern', parent, loc, (0.15, 0, 0.3))
    shell = mat(SHELL, 0.4, sheen=0.3, coat=0.5, tex=0.4, ground=0)
    pink = mat(SHELL_P, 0.35, coat=0.6, tex=0.2, ground=0)
    lathe(shell, [(0.01, -0.46), (0.07, -0.38), (0.15, -0.24), (0.23, -0.08), (0.28, 0.06), (0.27, 0.15), (0.2, 0.2), (0.12, 0.21)], parent=ln, segs=20,
          deform=lambda x, y, z, a, i: (x * (1 + 0.07 * math.sin(a * 2 + z * 22)), y * (1 + 0.07 * math.sin(a * 2 + z * 22)), z))
    for k in range(7):                                                     # knobbed crown of the conch
        a = k / 7 * math.tau
        spike(shell, (math.cos(a) * 0.24, math.sin(a) * 0.24, 0.08), (math.cos(a) * 0.36, math.sin(a) * 0.36, 0.2), 0.06, parent=ln)
    ball(pink, (0.24, 0.12, 0.2), parent=ln, loc=(0.0, -0.2, 0.1), rot=(0.5, 0, 0))     # flared lip
    ball(glow('#40d8ff', 2.5, base='#2a8aa0'), (0.17, 0.17, 0.06), parent=ln, loc=(0, 0, 0.2))
    fl = node('flame', ln, (0, 0, 0.24), (-0.15, 0, -0.3))
    hot = glow(FLAME, 6.0)
    ball(hot, (0.1, 0.1, 0.12), parent=fl, loc=(0, 0, 0.1))
    spike(hot, (0, 0, 0.12), (0.02, 0, 0.46), 0.1, parent=fl, bend=(-0.03, 0, 0))
    anchor('lantern', fl, (0, 0, 0.16))
    ball(water, (0.03, 0.03, 0.055), parent=ln, loc=(0.02, -0.06, -0.52))          # a drip off the spire
    return ln


def build(root, p):
    sing = p.get('sing', 0.0)
    root = node('fig', root, scale=1.08)
    skin = mat(SKIN, 0.5, sheen=0.3, tex=0.15); skin_d = mat(SKIN_D, 0.5, tex=0.2)
    white = mat(WHITE, 0.7, sheen=0.2, tex=0.3); white_d = mat(WHITE_D, 0.75, sheen=0.2, tex=0.3)
    teal = mat(TEAL, 0.6, sheen=0.4, coat=0.2); teal_d = mat(TEAL_D, 0.6, sheen=0.4, coat=0.2)
    hair = mat(HAIR, 0.42, sheen=0.4, coat=0.25, tex=0.4, ground=0.2)
    pearl = mat(PEARL, 0.15, coat=1.0, tex=0, ground=0)
    water = mat(WATER, 0.05, spec=0.8, coat=1.0, tex=0, ground=0)

    # ---- the puddle she stands in, and bare feet peeking from under the hem
    puddle = mat('#1e4a50', 0.05, spec=0.8, coat=1.0, tex=0.3, ground=0)
    for (x, y, rx, ry) in ((0.05, -0.35, 0.95, 0.8), (-0.55, -0.6, 0.45, 0.32), (0.62, -0.25, 0.4, 0.34), (0.2, -0.95, 0.35, 0.22)):
        ball(puddle, (rx, ry, 0.012), parent=root, loc=(x, y, 0.004), segs=24)
    for side in (-1, 1):
        ball(skin, (0.16, 0.3, 0.1), parent=root, loc=(side * 0.27, -0.72, 0.09))
        for k in range(3):
            ball(skin, 0.045, parent=root, loc=(side * (0.2 + k * 0.07), -0.98 + abs(k - 1) * 0.02, 0.07))

    body = node('body', root, (0, 0, 0), (0.03 if not sing else -0.04, 0, 0))
    # ---- teal cassock to the floor with a ragged hem
    hem = lambda x, y, z, a, i: (x, y, z + (_tatter(a, 13, 0.16) if i == 0 else 0))
    lathe(teal, CASSOCK, parent=body, squash=(1, SQ), subsurf=1, segs=32, deform=hem)
    # ---- white surplice over it, torn into tatters at the hem
    def sur(x, y, z, a, i):
        if i == 0:
            t = _tatter(a, 9, 0.42)
            return (x * (1 - t * 0.25), y * (1 - t * 0.25), z + t)
        return (x, y, z)
    lathe(white, SURPLICE, parent=body, squash=(1, SQ), subsurf=1, segs=36, deform=sur)
    for k in range(9):                                                      # drips off the tatter points
        a = (k + 0.5) / 9 * math.tau
        if math.sin(a) > 0.35: continue                                    # only the ones the camera tends to see
        r = SURPLICE[0][0]
        ball(water, (0.035, 0.035, 0.065), parent=body, loc=(math.cos(a) * r * 1.0, math.sin(a) * r * SQ, 1.08))
    torus(teal_d, 1.0, 0.07, parent=body, loc=(0, 0, 1.68), scale=(1, SQ, 1))              # teal band above the tatters
    torus(teal_d, 0.42, 0.06, parent=body, loc=(0, 0, 4.28), scale=(1, 0.95, 1))            # teal collar band
    ball(pearl, 0.075, parent=body, loc=(0, -0.42, 4.2))
    # ---- ruff collar: a ring of soft white frills
    for k in range(14):
        a = k / 14 * math.tau
        ball(white, (0.13, 0.11, 0.09), parent=body, loc=(math.cos(a) * 0.36, math.sin(a) * 0.34, 4.38 + 0.03 * (k % 2)), rot=(0, 0, a))

    # ---- long wet hair down her back (hangs from the body, so it stays down when she lifts her head)
    for k in range(7):                                                       # wet strands, clumped, uneven ends
        x0 = (k - 3) * 0.13
        L = 2.0 + 0.3 * math.sin(k * 2.3) + 0.15 * (k % 2)
        pts = []
        for j in range(5):
            z = 4.95 - L * j / 4
            x = x0 * (1 + 0.35 * j / 4) + 0.04 * math.sin(j * 1.7 + k)
            rr = _r(SURPLICE, max(z, 1.3)) if z < 4.25 else 0.5
            y = max(0.4, math.sqrt(max(0.0, rr * rr - x * x)) * SQ + 0.07)
            pts.append((x, y, z))
        tube(hair, pts, [0.13, 0.12, 0.11, 0.09, 0.03], parent=body, flat=0.6, segs=10)
        if k % 3 == 1:
            ball(water, (0.03, 0.03, 0.055), parent=body, loc=(pts[-1][0], pts[-1][1], pts[-1][2] - 0.12))
    for side in (-1, 1):                                                     # two locks over the shoulders
        tube(hair, [(side * 0.38, -0.12, 4.95), (side * 0.5, -0.3, 4.45), (side * 0.52, -0.52, 3.85), (side * 0.44, -0.66, 3.35)], [0.12, 0.13, 0.11, 0.05], parent=body)
        ball(water, (0.035, 0.035, 0.06), parent=body, loc=(side * 0.43, -0.68, 3.24))
        ball(pearl, 0.06, parent=body, loc=(side * 0.53, -0.47, 3.95))
    for x, z in ((-0.2, 3.9), (0.25, 3.4), (-0.05, 2.95)):
        ball(pearl, 0.06, parent=body, loc=(x, math.sqrt(max(0, _r(SURPLICE, z) ** 2 - x * x)) * SQ + 0.15, z))

    # ---- arms in wide bell sleeves, teal-edged; a raised arm lets its sleeve fall back to the elbow
    def arm(side, E, H, bare=False):
        S = Vector((side * 0.68, 0, 3.98)); E = Vector(E); H = Vector(H)
        if bare:
            tube(white, [S, (S + E) / 2, E], [0.22, 0.26, 0.3], parent=body)
            torus(teal_d, 0.3, 0.05, parent=body, loc=E, rot=_frame((1, 0, 0), E - S))
            tube(white_d, [E + Vector((0.05 * side, 0.05, -0.1)), E + Vector((0.12 * side, 0.1, -0.45)), E + Vector((0.1 * side, 0.12, -0.72))], [0.26, 0.18, 0.05], parent=body)
            ball(water, (0.03, 0.03, 0.055), parent=body, loc=E + Vector((0.1 * side, 0.12, -0.84)))
            limb(skin, E, H, 0.1, 0.075, parent=body)
            return H, (H - E).normalized()
        cuff = H + (E - H).normalized() * 0.2
        tube(white, [S, E, cuff], [0.22, 0.25, 0.34], parent=body)
        d = (cuff - E).normalized()
        sl = node('sleeve', body, cuff, _frame((0, 0, -1), d))
        lathe(white, [(0.35, -0.12), (0.4, 0.0), (0.38, 0.05)], parent=sl, segs=16)       # open bell mouth
        torus(teal_d, 0.39, 0.045, parent=sl, loc=(0, 0, 0.0), segs=20)
        tube(white_d, [cuff + Vector((0, 0.05, -0.2)), cuff + Vector((0, 0.1, -0.5)), cuff + Vector((0.02 * side, 0.12, -0.72))], [0.2, 0.16, 0.05], parent=body)   # hanging cuff
        ball(water, (0.03, 0.03, 0.055), parent=body, loc=cuff + Vector((0.02 * side, 0.12, -0.84)))
        limb(skin, cuff - d * 0.1, H, 0.09, 0.08, parent=body)
        return H, d

    if not sing:
        for side in (-1, 1):
            H, d = arm(side, (side * 0.86, -0.3, 3.05), (side * 0.25, -0.86, 3.02))
            ball(skin, (0.1, 0.14, 0.16), parent=body, loc=H + Vector((0, -0.05, 0.02)), rot=(0, side * 0.4, 0))
        _lantern(body, (0, -0.98, 3.08), water)
    else:
        H, d = arm(1, (1.12, -0.25, 3.9), (1.08, -0.55, 4.7), bare=True)
        ball(skin, (0.16, 0.14, 0.07), parent=body, loc=H + Vector((0, 0, 0.06)))              # palm up under the shell
        _lantern(body, H + Vector((0, 0, 0.47)), water)
        H, d = arm(-1, (-1.12, -0.3, 3.62), (-1.55, -0.62, 3.5))
        ball(skin, (0.17, 0.14, 0.07), parent=body, loc=H + Vector((-0.08, -0.03, 0.02)), rot=(0, 0.15, 0))
        for k in range(4):
            limb(skin, H + Vector((-0.12, -0.08 + k * 0.05, 0.02)), H + Vector((-0.3, -0.12 + k * 0.08, 0.06)), 0.035, parent=body)

    # ---- head: slender neck, sea-glass face, eyes closed, wet hair parted in the middle
    limb(skin, (0, 0, 4.3), (0, -0.05, 4.85), 0.16, 0.15, parent=body)
    head = node('head', body, (0, -0.06, 5.08), (0.07 if not sing else -0.3, 0, 0.0 if not sing else -0.08))
    ball(skin, (0.42, 0.45, 0.5), parent=head, segs=32)
    ball(skin, (0.26, 0.28, 0.22), parent=head, loc=(0, -0.12, -0.24))                             # chin
    cap = ball(hair, (0.45, 0.48, 0.45), parent=head, loc=(0, 0.05, 0.08), segs=32)
    cut(cap, ball(None, (0.44, 0.52, 0.68), parent=head, loc=(0, -0.55, -0.2)))
    for a in (-2.4, -1.75, -1.1, 1.1, 1.75, 2.4):                                                # wet clumps over the crown
        tube(hair, [(0.04 * math.copysign(1, a), -0.18, 0.53), (math.sin(a) * 0.3, -math.cos(a) * 0.3 + 0.05, 0.47), (math.sin(a) * 0.47, -math.cos(a) * 0.47 + 0.05, 0.12)],
             [0.05, 0.08, 0.07], parent=head, segs=8)
    for side in (-1, 1):                                                                        # parted fringe framing the face
        tube(hair, [(side * 0.04, -0.4, 0.46), (side * 0.27, -0.4, 0.36), (side * 0.42, -0.26, 0.08), (side * 0.45, -0.14, -0.3)], [0.05, 0.065, 0.07, 0.05], parent=head)
    ball(pearl, 0.055, parent=head, loc=(0.3, -0.33, 0.36))
    ball(pearl, 0.045, parent=head, loc=(-0.38, -0.12, 0.3))
    lid = mat('#2e6c6c', 0.5, tex=0, ground=0)
    for side in (-1, 1):                                                                        # closed eyes: soft arcs
        tube(lid, [(side * 0.09, -0.43, 0.03), (side * 0.16, -0.445, 0.0), (side * 0.24, -0.425, 0.03), (side * 0.27, -0.41, 0.06)], 0.019, parent=head, segs=6, res=3)
    if sing:
        ball(mat('#2a5a5c', 0.6, tex=0, ground=0), (0.045, 0.03, 0.06), parent=head, loc=(0, -0.42, -0.21))
    anchor('head', head, (0, 0.06, 0.6))
