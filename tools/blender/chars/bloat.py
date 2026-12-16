"""Blightbomb: a scuttling, pustule-covered bomb creature with a fuse-stalk that swells and bursts.

Frames
  idle            standing, glaring.
  walk0..walk3    four-legged scuttle (diagonal leg pairs), body wobbling. The bloat only ever chases, so the
                  game shows this cycle for the whole 'idle' state while it moves. Suggested speed: about 10
                  frames per second (one full cycle every 0.4 s, like the 2D `sin(anim * 16)`).
  windup          fuse lit: braced on splayed legs, swollen, pustules bulging, glowing cracks opening, eyes wide.
  attack          the instant before the burst: lifted on tiptoe, swollen to splitting, cracks wide, eyes screwed
                  shut. The brain has no 'attack' state (it dies when the fuse ends); use this for the last
                  0.2 s or so of 'windup'.

Anchors
  fuse   tip of the fuse-stalk on top (sparks / fuse flame).
  core   centre of the body (fuse glow, explosion origin).

Keep live in the game: the pulsing scale and white flash during the fuse, the green body glow behind the sprite,
fuse sparks at `fuse`, and of course the telegraph ring and the explosion.
"""
import math
from lib import *

SPEC = dict(id='bloat', span=52, density=2.2, target_z=1.75)   # low, wide creature: feet sit 79% down the cell

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(swell=0.5)), ('attack', dict(swell=1.0))]

STATES = {'idle': 'idle', 'windup': 'windup'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

SKIN = '#5f7d2e'; SKIN_D = '#3b5220'; SKIN_L = '#7c9a3a'; LEG = '#33431c'; GLOW = '#c8ff4a'; PALE = '#f4ffd0'

# pustules: (azimuth from the front, elevation, radius). Azimuth 0 = front (-Y), positive towards +X.
PUSTULES = [(-1.05, 0.12, 0.33), (1.0, 0.5, 0.25), (0.8, -0.45, 0.28), (-0.55, 1.08, 0.22), (1.85, -0.05, 0.34),
            (-1.95, 0.5, 0.27), (2.75, 0.55, 0.31), (-2.75, -0.12, 0.29), (3.45, -0.45, 0.2), (1.55, 1.05, 0.18),
            (-1.55, -0.6, 0.18)]
# glowing cracks that open between pustules while it swells: (az0, el0, az1, el1, az2, el2)
CRACKS = [(-1.05, 0.12, -0.85, 0.65, -0.55, 1.08), (1.0, 0.5, 1.45, 0.25, 1.85, -0.05), (0.8, -0.45, 0.95, 0.0, 1.0, 0.5),
          (-1.95, 0.5, -2.4, 0.2, -2.75, -0.12), (2.75, 0.55, 2.2, 0.85, 1.55, 1.05), (-1.05, 0.12, -1.35, -0.25, -1.55, -0.6),
          (2.75, 0.55, 3.1, 0.05, 3.45, -0.45), (-0.55, 1.08, -1.3, 0.85, -1.95, 0.5)]


def _dir(az, el):
    return Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))


def _aim(n):
    return Vector(n).normalized().to_track_quat('Z', 'Y').to_euler()


def build(root, p):
    walk = p.get('walk'); swell = p.get('swell', 0.0)
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    skin = mat(SKIN, 0.5, tex=1.0, coat=0.3); skin_d = mat(SKIN_D, 0.55, tex=0.8); leg = mat(LEG, 0.5)
    pus = glow(GLOW, 1.05 + swell * 0.6, base='#9ccc34'); crack = glow(GLOW, 1.8 + swell * 0.6)
    eye = glow(PALE, 6); dark = mat('#141c0c', 0.8, tex=0, ground=0)

    R0 = 1.2
    k = 1 + swell * 0.24                                   # body swell
    wob = math.sin(ph * 2) * 0.05 * amp                    # squash and stretch while scuttling
    bz = 1.5 + abs(math.sin(ph)) * 0.12 * amp - swell * 0.1 + (0.2 if swell >= 1 else 0)
    tilt = (-0.1 * swell if swell < 1 else -0.22, math.sin(ph) * 0.13 * amp, 0)
    body = node('body', root, (0, 0, bz), tilt, scale=(k * (1 - wob), k * (1 - wob), k * (1 + wob * 1.6)))

    # ---- legs: four stubby crab legs, diagonal pairs move together
    for side in (-1, 1):
        for fb in (-1, 1):
            o = ph + (0 if side * fb > 0 else math.pi)
            s = math.sin(o) * amp; lift = max(0.0, math.cos(o)) * 0.42 * amp
            spread = 1.0 + swell * 0.22
            hip = (side * 0.72 * k, fb * 0.5 * k, bz - 0.62 * k)
            foot = (side * 1.08 * spread, fb * 0.6 * spread - s * 0.42, 0.14 + lift)
            if swell >= 1:                                  # tiptoe, legs pulled in under the balloon
                foot = (side * 0.85, fb * 0.5, 0.12)
            knee = (side * 1.3 * spread if swell < 1 else side * 1.2, (hip[1] + foot[1]) / 2 + fb * 0.12, max(0.8, (hip[2] + foot[2]) / 2 + 0.38 - swell * 0.1))
            tube(leg, [hip, knee, foot], [0.24, 0.2, 0.13], parent=root)
            ball(skin_d, 0.25, parent=root, loc=knee)
            ball(leg, (0.2, 0.26, 0.14), parent=root, loc=(foot[0] + side * 0.04, foot[1] - 0.05, foot[2] - 0.02), rot=(0, 0, -side * fb * 0.5))

    # ---- body: a tight, shiny bag with a darker saggy underside
    ball(skin, R0, parent=body, segs=32)
    ball(skin_d, (R0 * 0.93, R0 * 0.93, R0 * 0.6), parent=body, loc=(0, 0, -0.58), segs=28)
    # pustules, each in a swollen ring of skin
    pk = 1 + swell * 0.22
    for i, (az, el, pr) in enumerate(PUSTULES):
        n = _dir(az, el)
        r = pr * pk
        ball(pus, (r, r, r * 0.8), parent=body, loc=n * (R0 - r * 0.1), rot=_aim(n), segs=16)
        torus(skin_d if i % 2 else mat(SKIN_L, 0.5, tex=0.6), r * 0.98, r * 0.3, parent=body, loc=n * (R0 - r * 0.2), rot=_aim(n), segs=16, msegs=6)
        if pr > 0.29:                                       # wet highlight
            h = _dir(az + 0.12, el + 0.16)
            ball(glow(PALE, 3.0), r * 0.26, parent=body, loc=n * (R0 + r * 0.3) + (h - n) * 1.4, segs=8)
    if swell > 0:
        for a0, e0, a1, e1, a2, e2 in CRACKS:
            pts = [_dir(a, e) * (R0 + 0.01) for a, e in ((a0, e0), (a1, e1), (a2, e2))]
            w = 0.05 + swell * 0.05
            tube(crack, pts, [w * 0.6, w, w * 0.6], parent=body, segs=6)

    # ---- face: small furious eyes under a heavy brow, a clenched frown with two fangs
    wide = swell if swell < 1 else 0.0
    for side in (-1, 1):
        n = _dir(side * 0.4, 0.4)
        if swell >= 1:                                      # screwed shut: > <
            for dy in (-1, 1):
                c0 = _dir(side * 0.2, 0.42) * (R0 + 0.02); c1 = _dir(side * 0.52, 0.42 + dy * 0.15) * (R0 + 0.02)
                limb(dark, c0, c1, 0.06, 0.05, parent=body)
        else:
            ball(dark, (0.33 + wide * 0.03, 0.14, 0.26 + wide * 0.08), parent=body, loc=n * (R0 - 0.07), rot=(0.4, 0, -side * 0.4 * (1 - wide)))
            ball(eye, (0.2 + wide * 0.03, 0.09, 0.12 + wide * 0.12), parent=body, loc=n * (R0 + 0.07) - Vector((0, 0, 0.04)), rot=(0.4, 0, -side * 0.4 * (1 - wide)))
            b0 = _dir(side * 0.08, 0.46) * (R0 + 0.07); b1 = _dir(side * 0.66, 0.74 + wide * 0.08) * (R0 + 0.03)
            limb(skin_d, b0 + Vector((0, 0, wide * 0.16)), b1, 0.14, 0.1, parent=body)
    mz = 0.02 - wide * 0.04
    tube(dark, [_dir(-0.42, mz - 0.12) * (R0 + 0.01), _dir(0, mz + 0.06) * (R0 + 0.02), _dir(0.42, mz - 0.12) * (R0 + 0.01)], [0.04, 0.07, 0.04], parent=body, segs=8)
    for side in (-1, 1):
        b = _dir(side * 0.2, mz + 0.0) * (R0 + 0.02)
        spike(mat('#e8e6c0', 0.4), b, b + Vector((0, -0.05, 0.2)), 0.07, parent=body)

    # ---- fuse-stalk on top with a glowing bud; it burns down as the bomb swells
    L = 1 - swell * 0.55
    tip = Vector((0.3 * L, 0.12 * L, R0 + 0.62 * L))
    tube(leg, [(0, 0.05, R0 - 0.12), (0.02, 0.08, R0 + 0.3 * L), tip], [0.2, 0.13, 0.1], parent=body)
    torus(skin_d, 0.24, 0.1, parent=body, loc=(0, 0.05, R0 - 0.06), segs=14, msegs=6)
    ball(glow('#eaff8a' if swell else GLOW, 3.0 + swell * 2.0), 0.17 + swell * 0.06, parent=body, loc=tip, segs=12)
    anchor('fuse', body, tip)
    anchor('core', body, (0, 0, 0))
