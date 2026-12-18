"""Blightbomb (bloat), chibi style (see STYLE.md): a pudgy round blob of bile with a bomb fuse sprouting from its head,
big eyes, a fangy drooling grin, glowing green blisters and four stubby legs. It waddles up to you and pops.

Frames
  idle            standing, grinning.
  walk0..walk3    four-legged waddle (diagonal leg pairs), body wobbling. The game shows this cycle for the whole
                  'idle' state while it chases. Suggested speed: about 10 frames per second.
  windup          fuse lit: braced on splayed legs, swollen, blisters bulging, glowing cracks opening, eyes wide.
  attack          the instant before the burst: on tiptoe, swollen to splitting, cheeks puffed, eyes screwed shut.
                  The brain has no 'attack' state; use this for the last 0.2 s or so of 'windup'.
  hit             (new) wince: >_< eyes, squashed.

Anchors
  fuse   tip of the fuse on top (sparks / fuse flame).
  core   centre of the body (fuse glow, explosion origin).

Keep live in the game: the pulsing scale and white flash during the fuse, the green body glow behind the sprite,
fuse sparks at `fuse`, the telegraph ring and the explosion.
"""
import math
from lib import *

SPEC = dict(id='bloat', span=52, density=2.2, target_z=1.75, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(swell=0.5)), ('attack', dict(swell=1.0)), ('hit', dict(hit=1.0))]

STATES = {'idle': 'idle', 'windup': 'windup'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

SKIN = '#7cc236'; SKIN_D = '#3e8a3a'; BELLY = '#c8ec6a'; LEG = '#2e6a3a'; GLOW = '#c8ff4a'; PALE = '#f4ffd0'; BROW = '#1c3a1c'
R0 = 1.25
# blisters: (azimuth from the front, elevation, radius); the face area at the front is kept clear
BLISTERS = [(1.35, 0.55, 0.26), (1.9, 0.05, 0.22), (2.6, 0.6, 0.3), (3.3, 0.2, 0.24), (3.9, 0.75, 0.2), (4.5, 0.25, 0.28),
            (5.0, 0.62, 0.22), (2.2, -0.35, 0.18), (4.1, -0.3, 0.2), (0.95, 1.05, 0.17), (5.5, 1.0, 0.16), (3.1, 1.15, 0.2)]


def _dir(az, el):
    return Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))


def build(root, p):
    walk = p.get('walk'); swell = p.get('swell', 0.0); hit = p.get('hit', 0.0)
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    skin = mat(SKIN, 0.4, coat=0.4, tex=0.3, ground=0.2); skin_d = mat(SKIN_D, 0.5, tex=0.3, ground=0.2)
    leg = mat(LEG, 0.5, tex=0.2, ground=0.2)
    pus = glow(GLOW, 0.75 + swell * 0.6, base='#9ae830'); crack = glow('#eaff8a', 2.4 + swell)

    k = 1 + swell * 0.18
    tiptoe = 0.25 if swell >= 1 else 0.0
    bz = 1.35 + abs(math.sin(ph)) * 0.1 * amp - swell * 0.05 + tiptoe
    sq = (k * (1 + 0.1 * hit), k * (1 + 0.1 * hit), k * (1 - 0.15 * hit))
    body = node('body', root, (0, hit * 0.12, bz - hit * 0.12), (-0.08 * swell - 0.1 * hit, math.sin(ph) * 0.12 * amp, 0), sq)

    # four stubby legs, diagonal pairs
    for fb in (-1, 1):
        for side in (-1, 1):
            o = ph + (0 if side * fb > 0 else math.pi)
            s = math.sin(o) * amp
            spread = 1.0 + swell * 0.25 - (0.2 if swell >= 1 else 0)
            foot = (side * 0.82 * spread, fb * 0.6 * spread - s * 0.3, 0.14 + max(0.0, math.cos(o)) * 0.25 * amp + tiptoe * 0.4)
            top = (side * 0.6, fb * 0.45, bz - 0.7)
            limb(leg, top, (foot[0], foot[1], foot[2] + 0.12), 0.2, 0.16, parent=root)
            ball(leg, (0.22, 0.27, 0.15), parent=root, loc=(foot[0], foot[1] - 0.06, foot[2]))

    ball(skin, R0, parent=body, segs=36)
    ball(mat(BELLY, 0.45, coat=0.3, tex=0.2, ground=0), (R0 * 0.78, R0 * 0.5, R0 * 0.62), parent=body, loc=(0, -R0 * 0.52, -0.34))
    ball(skin_d, (R0 * 0.92, R0 * 0.92, R0 * 0.5), parent=body, loc=(0, 0, -0.62))
    pk = 1 + swell * 0.3
    for i, (az, el, r) in enumerate(BLISTERS):
        n = _dir(az, el); r *= pk
        rot = n.to_track_quat('Z', 'Y').to_euler()
        ball(pus, (r, r, r * 0.75), parent=body, loc=n * (R0 - r * 0.15), rot=rot, segs=16)
        torus(skin_d, r * 0.95, r * 0.22, parent=body, loc=n * (R0 - r * 0.15), rot=rot, segs=16, msegs=6)
        if r > 0.22:
            ball(glow(PALE, 3.0), r * 0.25, parent=body, loc=n * (R0 + r * 0.5) + Vector((-0.06, -0.06, 0.08)), segs=8)

    # the face
    f = Face(body, (0, 0, 0), R0)
    if swell >= 1 or hit:
        for side in (-1, 1):
            f.closed(side * 0.42, 0.28, 0.24, 0.26, '>' if side < 0 else '<', width=0.1)
            f.brow(side * 0.42, 0.64, 0.17, -0.3, 0.09, BROW, arch=0.0)
        if hit:
            f.mouth(0, -0.2, 0.3, 0.14, 'wavy', width=0.07)
        else:                                                         # cheeks puffed, lips pressed tight
            f.mouth(0, -0.2, 0.16, 0.08, 'wavy', width=0.07)
            for side in (-1, 1):
                ball(skin, (0.36, 0.3, 0.3), parent=body, loc=tuple(_dir(side * 0.62, -0.12) * (R0 - 0.12)))
    else:
        for side in (-1, 1):
            f.eye(side * 0.42, 0.26, 0.3 + swell * 0.04, 0.35 + swell * 0.05, iris='#62c02a', iris2='#d6ff6a', pupil='#102a10',
                  lid=0.18 * (1 - swell * 2), tilt=0.4 * (1 - swell * 2), iris_size=0.78 - swell * 0.12, pupil_size=0.5 - swell * 0.2, glowing=0.3)
            f.brow(side * 0.42, 0.68 + swell * 0.08, 0.17, 0.45 - swell * 1.0, 0.09, BROW, arch=0.0)
        f.mouth(0, -0.2, 0.4 - swell * 0.08, 0.24 + swell * 0.06, 'open', fangs=2, curve=0.55 - swell * 0.4)
        ball(pus, (0.07, 0.06, 0.12), parent=body, loc=tuple(f.at(0.28, -0.52, 0.04)))          # a drip of drool
    f.blush(-0.78, -0.12, 0.17, 0.08, color='#ff8a7a'); f.blush(0.78, -0.12, 0.17, 0.08, color='#ff8a7a')
    if swell > 0:                                                     # glowing cracks opening as it swells
        for (x0, z0), (x1, z1), (x2, z2) in (((-0.95, 0.5), (-0.8, 0.2), (-1.0, -0.1)), ((0.92, 0.6), (1.04, 0.3), (0.86, 0.02)), ((-0.25, 0.98), (0.05, 0.86), (0.3, 1.02))):
            f.stroke([(x0, z0), (x1, z1), (x2, z2)], 0.05 + swell * 0.06, crack, 'crack')

    # the fuse: a curly stalk on top with a spark bud; it burns down as the bomb swells
    L = 1 - swell * 0.5
    tip = Vector((0.32 * L, 0.18 * L, R0 + 0.72 * L))
    tube(mat('#5a3a2a', 0.7, tex=0.2, ground=0), [(0, 0.06, R0 - 0.1), (-0.12 * L, 0.1, R0 + 0.35 * L), (0.1 * L, 0.18, R0 + 0.6 * L), tip], [0.11, 0.09, 0.08, 0.07], parent=body)
    torus(skin_d, 0.22, 0.09, parent=body, loc=(0, 0.06, R0 - 0.06), segs=14, msegs=6)
    ball(glow('#fff2a0' if swell else GLOW, 3.0 + swell * 2.0), 0.15 + swell * 0.06, parent=body, loc=tip, segs=12)
    anchor('fuse', body, tuple(tip))
    anchor('core', body, (0, 0, 0))
