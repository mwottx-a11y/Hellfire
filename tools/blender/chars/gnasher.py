"""Gnasher, chibi style (see STYLE.md): a walking mouth. A glossy pink ball that is mostly gums and big white teeth,
hinged at the back like a chattering-teeth toy, with one huge eye on top under an angry V brow, a lolling tongue, a
string of acid-green drool and two big stompy feet. Back: three little bone spikes down its back and a curly tail.

Frames
  idle       jaws a little open on a toothy grin, tongue out, drooling.
  walk0-3    stomping waddle on its two feet, jaws chattering.
  windup     mouth gaping wide open (upper jaw thrown back), eye wide.
  attack     chomp: lunging forward, jaws slammed shut with the teeth interlocked.
  hit        wince: the eye squeezed shut, squashed, hopping back.

Anchors
  mouth   centre of the mouth opening (bite effects).
  eye     the eye.
"""
import math
from lib import *

SPEC = dict(id='gnasher', span=60, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(jaw=0.95, lean=-0.18, face='gape')), ('attack', dict(jaw=0.04, lunge=1.0, face='chomp')),
           ('hit', dict(hit=1.0, jaw=0.35, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = [f'walk{i}' for i in range(4)]

PINK = '#ff6a8c'; PINK_D = '#c83a64'; GUM = '#e0365c'; INSIDE = '#5c1030'; TOOTH = '#fff4dc'; FOOT = '#7a2048'
TONGUE = '#ff3a5c'; BILE = '#c8ff4a'; BROW = '#4a0c24'; BONE = '#f4ead0'
R0 = 1.12            # radius of the ball
BZ = 1.42            # height of the hinge plane
HB = 0.55            # hinge sits this far behind the centre
EYE_R = (0.58, 0.48, 0.6)


def _teeth(parent, n, a0, a1, r, z, down, tooth, fangs=()):
    """A row of chunky teeth round the front arc of a jaw (angles from the front, -Y)."""
    for i in range(n):
        a = a0 + (a1 - a0) * i / (n - 1)
        r = R0 * (0.97 - 0.06 * abs(a) / 1.3)
        big = i in fangs
        h = 0.2 if big else 0.15
        x, y = math.sin(a) * r, -HB - math.cos(a) * r
        ball(tooth, (0.1 if big else 0.11, 0.08, h), parent=parent, loc=(x, y, z - down * h * 0.7), rot=(0, 0, a), subsurf=1)
        if big:
            spike(tooth, (x, y, z - down * 0.18), (x * 1.0, y, z - down * 0.42), 0.09, parent=parent)


def build(root, p):
    walk = p.get('walk'); jaw = p.get('jaw', 0.28); lean = p.get('lean', 0.0); lunge = p.get('lunge', 0.0)
    hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    hop = abs(math.sin(ph)) * 0.16 * amp
    if walk is not None: jaw = 0.22 + 0.16 * abs(math.sin(ph))               # chattering as it stomps
    pink = mat(PINK, 0.3, spec=0.6, coat=0.5, tex=0.1, ground=0.15); pink_d = mat(PINK_D, 0.35, spec=0.5, coat=0.4, tex=0.1, ground=0.1)
    gum = mat(GUM, 0.3, spec=0.6, coat=0.5, tex=0.1, ground=0); inside = mat(INSIDE, 0.4, spec=0.4, tex=0, ground=0)
    tooth = mat(TOOTH, 0.3, spec=0.6, emit=TOOTH, estr=0.12); foot = mat(FOOT, 0.45, spec=0.4, tex=0.1, ground=0.1)
    tongue = mat(TONGUE, 0.3, spec=0.6, coat=0.5, tex=0, ground=0); bile = glow(BILE, 0.9, base='#a8e030')
    bone = mat(BONE, 0.4, spec=0.4, tex=0, ground=0)

    # two big stompy feet
    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        fy = -s * 0.36 - 0.05 - lunge * 0.3 * side - hit * 0.1
        fz = 0.2 + max(0, s) * 0.26 + (hit * 0.16 if side > 0 else hit * 0.08)
        fx = side * (0.5 + hit * 0.08)
        limb(foot, (side * 0.4, 0, BZ - 0.9 + hop + lunge * 0.05), (fx, fy + 0.05, fz + 0.12), 0.16, 0.15, parent=root)
        fn = node('foot', root, (fx, fy - 0.08, fz), (-s * 0.2 - hit * 0.3 * (side > 0), 0, side * 0.12))
        ball(foot, (0.32, 0.44, 0.22), parent=fn, subsurf=1)
        for k in (-1, 0, 1):
            ball(tooth, (0.06, 0.07, 0.06), parent=fn, loc=(k * 0.14, -0.42, -0.05))     # little claws

    sq = (1 + 0.12 * hit + 0.06 * lunge, 1 + 0.12 * hit + 0.1 * lunge, 1 - 0.16 * hit - 0.08 * lunge)
    body = node('body', root, (0, -lunge * 0.35 + hit * 0.12, hop + hit * 0.15 - lunge * 0.04),
                (lean + lunge * 0.12 - hit * 0.22, math.sin(ph) * 0.08 * amp, hit * 0.1), sq)

    # lower jaw: a bowl of gums and teeth with the tongue lolling out
    lower = node('lower', body, (0, HB, BZ), (jaw * 0.12, 0, 0))
    bowl = [(R0 * math.cos(t), R0 * math.sin(t) * 0.92) for t in np.linspace(-math.pi / 2, 0, 9)]
    lathe(pink, bowl, parent=lower, loc=(0, -HB, 0), segs=40, subsurf=1)
    ball(inside, (R0 * 0.88, R0 * 0.84, 0.05), parent=lower, loc=(0, -HB, 0.01))
    torus(gum, R0 * 0.9, 0.14, parent=lower, loc=(0, -HB, 0.02), segs=40)
    _teeth(lower, 7, -1.17, 1.17, R0, 0.1, -1, tooth, fangs=(1, 5))
    out = 0.5 if mood in ('idle', 'hit') or walk is not None else (0.2 if mood == 'gape' else 0.0)
    tg = [(0.05, -HB + 0.1, 0.05), (0.08, -HB - 0.5, 0.1), (0.12, -HB - 0.85 - out * 0.2, 0.12 - out * 0.1), (0.16, -HB - 1.0 - out * 0.3, -0.12 - out * 0.4)]
    if mood == 'chomp': tg = tg[:2]
    tube(tongue, tg, [0.32, 0.3, 0.24, 0.2][:len(tg)], parent=lower, flat=0.4, segs=14)
    if out:                                                    # a string of acid drool from the corner of the lip
        dx, dy = -0.62, -HB - 0.82
        tube(bile, [(dx, dy, 0.05), (dx - 0.02, dy - 0.02, -0.25), (dx + 0.01, dy - 0.02, -0.45)], [0.05, 0.04, 0.03], parent=lower, segs=8)
        ball(bile, (0.08, 0.08, 0.1), parent=lower, loc=(dx + 0.01, dy - 0.02, -0.5))
    # curly little tail at the back (back detail)
    t = np.linspace(0, 1, 16)
    tube(pink_d, [(0.18 * math.sin(u * 7) * u, 0.5 + u * 0.4, -0.45 + 0.25 * math.sin(u * 5.5) + u * 0.2) for u in t], list(np.interp(t, [0, 0.5, 1], [0.11, 0.08, 0.05])), parent=lower, segs=10, res=2)

    # upper jaw: a dome with gums and teeth, hinged at the back; the eye on top
    upper = node('upper', body, (0, HB, BZ), (-jaw, 0, 0))
    dome = [(R0 * math.cos(t), R0 * math.sin(t) * 1.02) for t in np.linspace(0, math.pi / 2, 10)]
    lathe(pink, dome, parent=upper, loc=(0, -HB, 0), segs=40, subsurf=1)
    ball(inside, (R0 * 0.88, R0 * 0.84, 0.05), parent=upper, loc=(0, -HB, -0.01))
    torus(gum, R0 * 0.9, 0.14, parent=upper, loc=(0, -HB, -0.02), segs=40)
    _teeth(upper, 8, -1.3, 1.3, R0, -0.1, 1, tooth, fangs=(2, 5))
    anchor('mouth', body, (0, -HB - R0 * 0.5 - lunge * 0.4, BZ + 0.1 + jaw * 0.35))
    # three little bone spikes down the back (back detail)
    for k, a in enumerate((0.55, 0.95, 1.3)):
        c = Vector((0, -HB + math.cos(a) * R0 * 0.98, math.sin(a) * R0 * 0.98))
        n = Vector((0, math.cos(a), math.sin(a)))
        spike(bone, tuple(c - n * 0.05), tuple(c + n * (0.3 - k * 0.05) + Vector((0, 0.08, 0))), 0.11 - k * 0.015, parent=upper)

    # the big eye on top, set into a fleshy socket
    en = node('eye', upper, (0, -HB - 0.5, R0 * 0.8), (-0.45 + jaw * 0.85 - lunge * 0.2, 0, 0))
    torus(pink_d, 0.56, 0.13, parent=en, loc=(0, 0.14, 0), rot=(math.pi / 2, 0, 0), segs=32)
    ball(mat('#fffaf4', 0.4, spec=0.4, emit='#fffaf4', estr=0.2), EYE_R, parent=en, segs=32)
    f = Face(en, (0, 0, 0), EYE_R)
    if mood == 'hit':
        f.closed(-0.12, 0.0, 0.14, 0.2, '>', width=0.07); f.closed(0.12, 0.0, 0.14, 0.2, '<', width=0.07)
        for s in (-1, 1): f.brow(s * 0.18, 0.4, 0.16, -0.35, 0.08, BROW, arch=0.0)
    else:
        lid, lower_, look, brow = dict(idle=(0.16, 0.08, (0, -0.1), 0.6), gape=(0.0, 0.0, (0, 0.1), 0.7), chomp=(0.26, 0.12, (0, -0.25), 0.85))[mood]
        f.eye(0, -0.06, 0.36, 0.4, iris='#3a9a1a', iris2='#c8ff5a', glowing=0.35, pupil='#101a06', lid=lid, lower=lower_, look=look,
              iris_size=0.86, pupil_size=0.46, lash=0.6)
        for s in (-1, 1): f.brow(s * 0.2, 0.44 - lid * 0.25, 0.19, brow, 0.11, BROW, arch=0.0)
    anchor('eye', en, tuple(f.at(0, -0.04, 0.05)))
