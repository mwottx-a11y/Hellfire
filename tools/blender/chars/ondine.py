"""Ondine, the Last Voice (ondine), chibi style (see STYLE.md): hub NPC. The one chorister of a drowned cathedral choir
who never stopped singing. A little sea-glass girl with a big round head, soft fin-shaped ears peeking out of long wet
dark-teal hair strung with pearls (and a coral starfish clip), a ruffled white surplice with a torn, dripping hem over
a teal cassock, bare toes in a small puddle. She carries a conch-shell lantern, nearly as big as her head, that burns
with a cold cyan flame.

Frames
  idle    lantern cradled at her chest in both hands, head bowed over it, eyes peacefully closed, a small smile.
  idle1   a small gesture: singing. Head lifted, big sea-green eyes open and looking up, mouth a round 'o', lantern
          raised on one palm beside her head, the other hand held out. Show it now and then (say for 0.8-1.2 s every
          few seconds, or when the player comes into range).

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

SPEC = dict(id='ondine', span=84, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict()), ('idle1', dict(sing=1.0))]
STATES = {}
WALK = []

SKIN = '#d6f8ee'; SKIN_D = '#9ad8cc'; FIN = '#7ad8d0'; WHITE = '#eef6f4'; WHITE_D = '#c8e0e2'; TEAL = '#2f8a86'; TEAL_D = '#1f6a6c'
HAIR = '#2a7896'; PEARL = '#fff6ee'; SHELL = '#f6dcc4'; SHELL_P = '#ff9a96'; FLAME = '#8ff8ff'; WATER = '#c8f6f4'; STAR = '#ff8a6a'
S = 1.55
HEAD_C, HEAD_R = (0, -0.05, 2.8), (0.95, 0.88, 0.9)
SQ = 0.88
CASSOCK = [(0.74, 0.04), (0.78, 0.25), (0.72, 0.7), (0.6, 1.2), (0.5, 1.6), (0.36, 1.85), (0.2, 1.95)]
SURPLICE = [(0.86, 0.5), (0.82, 0.75), (0.7, 1.2), (0.57, 1.6), (0.4, 1.86), (0.22, 1.96)]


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


def _lantern(parent, loc, water, scale=1.3):
    """Conch-shell lantern: spire down, flared pink lip, a cold cyan flame burning in the mouth."""
    ln = node('lantern', parent, loc, (0.15, 0, 0.3), scale)
    shell = mat(SHELL, 0.4, sheen=0.3, coat=0.5, tex=0.2, ground=0)
    pink = mat(SHELL_P, 0.35, coat=0.6, tex=0.1, ground=0)
    lathe(shell, [(0.01, -0.46), (0.07, -0.38), (0.15, -0.24), (0.23, -0.08), (0.28, 0.06), (0.27, 0.15), (0.2, 0.2), (0.12, 0.21)], parent=ln, segs=20,
          deform=lambda x, y, z, a, i: (x * (1 + 0.07 * math.sin(a * 2 + z * 22)), y * (1 + 0.07 * math.sin(a * 2 + z * 22)), z))
    for k in range(3):                                                     # pink spiral bands
        torus(pink, 0.12 + k * 0.055, 0.018, parent=ln, loc=(0, 0, -0.3 + k * 0.12), segs=14, msegs=5)
    for k in range(7):                                                     # knobbed crown of the conch
        a = k / 7 * math.tau
        spike(shell, (math.cos(a) * 0.24, math.sin(a) * 0.24, 0.08), (math.cos(a) * 0.36, math.sin(a) * 0.36, 0.2), 0.06, parent=ln)
    ball(pink, (0.24, 0.12, 0.2), parent=ln, loc=(0.0, -0.2, 0.1), rot=(0.5, 0, 0))     # flared lip
    ball(glow('#40d8ff', 2.5, base='#2a8aa0'), (0.17, 0.17, 0.06), parent=ln, loc=(0, 0, 0.2))
    fl = node('flame', ln, (0, 0, 0.24), (-0.15, 0, -0.3))
    hot = glow(FLAME, 5.0)
    ball(hot, (0.11, 0.11, 0.13), parent=fl, loc=(0, 0, 0.1))
    spike(hot, (0, 0, 0.12), (0.02, 0, 0.5), 0.11, parent=fl, bend=(-0.03, 0, 0))
    anchor('lantern', fl, (0, 0, 0.16))
    ball(water, (0.03, 0.03, 0.055), parent=ln, loc=(0.02, -0.06, -0.52))          # a drip off the spire
    return ln


def build(root, p):
    sing = p.get('sing', 0.0)
    skin = mat(SKIN, 0.5, sheen=0.3, emit=SKIN, estr=0.12, tex=0, ground=0); skin_d = mat(SKIN_D, 0.5, tex=0, ground=0)
    fin = mat(FIN, 0.4, sheen=0.4, coat=0.3, tex=0, ground=0)
    white = mat(WHITE, 0.7, sheen=0.2, tex=0.15, ground=0.1); white_d = mat(WHITE_D, 0.75, sheen=0.2, tex=0.15, ground=0)
    teal = mat(TEAL, 0.6, sheen=0.4, coat=0.2, tex=0.1, ground=0.1); teal_d = mat(TEAL_D, 0.6, sheen=0.4, coat=0.2, tex=0.1, ground=0)
    hair = mat(HAIR, 0.42, sheen=0.5, coat=0.3, tex=0.15, ground=0)
    pearl = mat(PEARL, 0.15, coat=1.0, tex=0, ground=0)
    water = mat(WATER, 0.05, spec=0.8, coat=1.0, tex=0, ground=0)

    g = node('g', root, (0, 0, 0), (0, 0, 0), S)
    # ---- the puddle she stands in, and bare toes peeking from under the hem
    puddle = mat('#2a6a78', 0.05, spec=0.8, coat=1.0, tex=0.1, ground=0)
    for (x, y, rx, ry) in ((0.05, -0.25, 0.95, 0.72), (-0.6, -0.5, 0.38, 0.28), (0.62, -0.18, 0.36, 0.28), (0.22, -0.78, 0.3, 0.18)):
        ball(puddle, (rx, ry, 0.012), parent=g, loc=(x, y, 0.004), segs=24)
    for side in (-1, 1):
        ball(skin, (0.17, 0.26, 0.1), parent=g, loc=(side * 0.24, -0.58, 0.08))
        for k in range(3):
            ball(skin, 0.05, parent=g, loc=(side * (0.17 + k * 0.08), -0.82 + abs(k - 1) * 0.02, 0.06))

    body = node('body', g, (0, 0, 0), (0.03 if not sing else -0.04, 0, 0))
    # ---- teal cassock to the floor with a ragged hem
    hem = lambda x, y, z, a, i: (x, y, z + (_tatter(a, 13, 0.1) if i == 0 else 0))
    lathe(teal, CASSOCK, parent=body, squash=(1, SQ), subsurf=1, segs=32, deform=hem)
    # ---- ruffled white surplice over it, torn into tatters at the hem
    def sur(x, y, z, a, i):
        if i == 0:
            t = _tatter(a, 9, 0.26)
            return (x * (1 - t * 0.25), y * (1 - t * 0.25), z + t)
        return (x, y, z)
    lathe(white, SURPLICE, parent=body, squash=(1, SQ), subsurf=1, segs=36, deform=sur)
    for k in range(9):                                                      # drips off the tatter points
        a = (k + 0.5) / 9 * math.tau
        if math.sin(a) > 0.35: continue                                    # only the ones the camera tends to see
        r = SURPLICE[0][0]
        ball(water, (0.035, 0.035, 0.065), parent=body, loc=(math.cos(a) * r, math.sin(a) * r * SQ, 0.42))
    torus(teal_d, _r(SURPLICE, 0.8) + 0.01, 0.05, parent=body, loc=(0, 0, 0.8), scale=(1, SQ, 1))     # teal band above the tatters
    for k in range(14):                                                     # ruff collar: a ring of soft white frills
        a = k / 14 * math.tau
        ball(white, (0.16, 0.13, 0.1), parent=body, loc=(math.cos(a) * 0.42, math.sin(a) * 0.38, 1.9 + 0.03 * (k % 2)), rot=(0, 0, a))
    ball(pearl, 0.08, parent=body, loc=(0, -0.5, 1.8))

    # ---- long wet hair down her back (hangs from the body, so it stays down when she lifts her head)
    for k in range(7):                                                       # wet strands, clumped, uneven ends
        x0 = (k - 3) * 0.2
        L = 2.0 + 0.22 * math.sin(k * 2.3) + 0.12 * (k % 2)
        pts = []
        for j in range(5):
            z = 2.75 - L * j / 4
            x = x0 * (1 + 0.3 * j / 4) + 0.05 * math.sin(j * 1.7 + k)
            rr = _r(SURPLICE, max(z, 0.5)) if z < 1.95 else 0.75
            y = max(0.55, math.sqrt(max(0.0, rr * rr - x * x)) * SQ + 0.1)
            pts.append((x, y, z))
        tube(hair, pts, [0.22, 0.2, 0.17, 0.13, 0.04], parent=body, flat=0.6, segs=10)
        if k % 3 == 1:
            ball(water, (0.035, 0.035, 0.06), parent=body, loc=(pts[-1][0], pts[-1][1], pts[-1][2] - 0.12))
        if k in (1, 4):
            ball(pearl, 0.07, parent=body, loc=(pts[2][0], pts[2][1] + 0.12, pts[2][2]))
    for side in (-1, 1):                                                     # two locks over the shoulders, ending in curls
        lk = [(side * 0.78, -0.05, 2.35), (side * 0.72, -0.4, 1.85), (side * 0.7, -0.52, 1.35), (side * 0.58, -0.55, 1.15)]
        tube(hair, lk, [0.17, 0.17, 0.13, 0.07], parent=body)
        torus(hair, 0.09, 0.045, parent=body, loc=(side * 0.55, -0.56, 1.08), rot=(0, side * 1.2, 0), segs=12, msegs=6)
        ball(pearl, 0.065, parent=body, loc=(side * 0.76, -0.55, 1.65))
        ball(water, (0.035, 0.035, 0.06), parent=body, loc=(side * 0.5, -0.56, 0.94))

    # ---- arms in wide bell sleeves, teal-edged; a raised arm lets its sleeve fall back to the elbow
    def arm(side, E, H, bare=False):
        Sh = Vector((side * 0.5, 0, 1.72)); E = Vector(E); H = Vector(H)
        if bare:
            tube(white, [Sh, (Sh + E) / 2, E], [0.17, 0.2, 0.24], parent=body)
            torus(teal_d, 0.24, 0.045, parent=body, loc=E, rot=_frame((1, 0, 0), E - Sh))
            limb(skin, E, H, 0.1, 0.09, parent=body)
            return H, (H - E).normalized()
        cuff = H + (E - H).normalized() * 0.18
        tube(white, [Sh, E, cuff], [0.17, 0.2, 0.26], parent=body)
        d = (cuff - E).normalized()
        sl = node('sleeve', body, cuff, _frame((0, 0, -1), d))
        lathe(white, [(0.27, -0.1), (0.31, 0.0), (0.29, 0.04)], parent=sl, segs=16)        # open bell mouth
        torus(teal_d, 0.3, 0.04, parent=sl, loc=(0, 0, 0.0), segs=20)
        tube(white_d, [cuff + Vector((0, 0.05, -0.15)), cuff + Vector((0, 0.08, -0.38)), cuff + Vector((0.02 * side, 0.1, -0.52))], [0.16, 0.12, 0.04], parent=body)
        ball(water, (0.03, 0.03, 0.055), parent=body, loc=cuff + Vector((0.02 * side, 0.1, -0.62)))
        limb(skin, cuff - d * 0.1, H, 0.1, 0.09, parent=body)
        return H, d

    if not sing:
        for side in (-1, 1):
            H, d = arm(side, (side * 0.72, -0.35, 1.25), (side * 0.3, -0.88, 1.02))
            ball(skin, 0.13, parent=body, loc=tuple(H))
        _lantern(body, (0, -1.0, 0.98), water)
    else:
        H, d = arm(1, (0.85, -0.25, 1.95), (1.25, -0.42, 2.3), bare=True)
        ball(skin, (0.16, 0.15, 0.08), parent=body, loc=H + Vector((0, 0, 0.06)))              # palm up under the shell
        _lantern(body, H + Vector((0, 0, 0.6)), water)
        H, d = arm(-1, (-0.82, -0.3, 1.45), (-1.18, -0.55, 1.45))
        ball(skin, (0.17, 0.14, 0.08), parent=body, loc=H + Vector((-0.06, -0.03, 0.02)), rot=(0, 0.15, 0))
        for k in range(4):
            limb(skin, H + Vector((-0.1, -0.08 + k * 0.05, 0.02)), H + Vector((-0.26, -0.12 + k * 0.08, 0.06)), 0.04, parent=body)

    # ---- the big head: sea-glass face, fin ears, wet hair parted in the middle
    head = node('head', body, HEAD_C, (0.1 if not sing else -0.2, 0, 0.0 if not sing else -0.08))
    ball(skin, HEAD_R, parent=head, segs=36)
    for side in (-1, 1):                                                     # soft fin ears with ribs
        e = node('fin', head, (side * 0.94, 0.12, 0.0), (0, side * -0.3, side * -0.35))
        ball(fin, (0.06, 0.28, 0.3), parent=e, loc=(side * 0.12, 0.14, 0.04))
        for k in range(3):
            spike(skin_d, (side * 0.04, 0.0, 0.0), (side * 0.18, 0.34 + 0.04 * (k == 1), 0.34 - k * 0.32), 0.045, parent=e)
    hc = lathe(hair, [(0.55, -0.62), (1.0, -0.25), (1.04, 0.2), (0.9, 0.65), (0.5, 0.95), (0.05, 1.02)], parent=head, segs=36, loc=(0, 0.05, 0))
    cut(hc, ball(None, (1.25, 0.9, 0.86), parent=head, loc=(0, -0.92, -0.14), segs=28))
    for side in (-1, 1):                                                     # parted fringe sweeping to either side
        tube(hair, [(side * 0.04, -0.55, 0.82), (side * 0.38, -0.72, 0.62), (side * 0.72, -0.58, 0.32), (side * 0.86, -0.42, -0.05)], [0.08, 0.15, 0.13, 0.06], parent=head)
        tube(hair, [(side * 0.2, -0.45, 0.88), (side * 0.55, -0.62, 0.6), (side * 0.85, -0.38, 0.2)], [0.06, 0.12, 0.05], parent=head)
    ball(pearl, 0.07, parent=head, loc=(0.42, -0.8, 0.55))
    ball(pearl, 0.06, parent=head, loc=(0.28, 0.8, 0.6))
    # a coral starfish clip
    n = Vector((-0.6, -0.62, 0.5)).normalized()
    st = node('star', head, tuple(n * 1.04), n.to_track_quat('Z', 'Y').to_euler())
    coral = mat(STAR, 0.45, sheen=0.3, tex=0, ground=0)
    ball(coral, (0.09, 0.09, 0.05), parent=st)
    for k in range(5):
        a = k / 5 * math.tau + 0.3
        spike(coral, (0, 0, 0.01), (math.cos(a) * 0.22, math.sin(a) * 0.22, 0.0), 0.07, parent=st)
    anchor('head', head, (0, 0.06, 1.06))

    f = Face(head, (0, 0, 0), HEAD_R)
    for side in (-1, 1):
        x = side * 0.37
        if sing:
            f.eye(x, -0.02, 0.22, 0.27, iris='#22b8b0', iris2='#b8fff0', pupil='#0e3a40', look=(0.0, 0.4), lid=0.0, tilt=-0.1,
                  iris_size=0.82, pupil_size=0.46, lash=1.0)
            f.brow(x, 0.36, 0.11, -0.12, 0.05, '#1e4a5a', arch=0.18)
        else:
            f.closed(x, -0.04, 0.18, 0.17, 'u', width=0.065)
            f.stroke([(x + side * 0.16, -0.02), (x + side * 0.25, 0.06)], 0.035, taper=(0.8, 1.0, 0.4), res=1)     # lash flick
            f.brow(x, 0.26, 0.11, -0.1, 0.045, '#1e4a5a', arch=0.18)
        for k in range(3):                                                   # a few sea-glass scales at the temples
            f.shape(ellipse(side * (0.66 + 0.05 * (k % 2)), 0.16 - k * 0.09, 0.035, 0.03, n=10), flat(FIN, 0.4, emit=0.2), 'scale')
    f.blush(-0.56, -0.24, 0.14, 0.07, color='#ff9aa8'); f.blush(0.56, -0.24, 0.14, 0.07, color='#ff9aa8')
    if sing:
        f.mouth(0, -0.32, 0.1, 0.18, 'o', tongue=True)
    else:
        f.mouth(0, -0.33, 0.09, 0.06, 'smile', curve=0.5)
