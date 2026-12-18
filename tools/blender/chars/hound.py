"""Slag Hound, chibi style (see STYLE.md): a round little pup of cooled slag with magma tiger-stripes, glowing ember
spines, floppy ears and a big head with a fangy grin. Small, cute and absolutely going to bite you. It charges.

Frames
  idle      standing square, head up, grinning with two little fangs.
  walk0-3   bouncy trot (diagonal leg pairs). Suggested speed: one full cycle every 0.42 s at normal chase speed.
  windup    coiled to spring: chest dropped, haunches high, forelegs braced wide, ears pinned, snarling.
  attack    the charge: flat-out stretch, forelegs thrown forward, hind legs kicked back, jaws wide.
  dazed     crashed into a wall: sat back on its haunches, swirly eyes, tongue lolling, head tilted.
  hit       (new) wince: >_< eyes, squashed, hopping back.

Anchors
  eye     between the eyes.
  mouth   at the muzzle (sparks / drool / bite effects).
  back    top of the spine between the shoulder spines (burn / status effects, the dazed stars).

SPEC sets target_z so the feet point sits about 70% down the cell (not the usual 85%): read ax/ay from the meta.
The magma stripes, spines, tail flame and eyes are baked into the sprite.
"""
import math
from lib import *

SPAN = 60
SPEC = dict(id='hound', span=SPAN, density=2.2, target_z=0.2 * SPAN / 10 / math.cos(math.radians(30)), look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pitch=0.3, drop=0.3, shift=0.4, head=0.12, jaw=0.75, bristle=1.0, front=(-0.35, 0.0, 0.18), hind=(0.1, 0.0, 0.06), face='snarl')),
           ('attack', dict(pitch=-0.06, drop=0.1, shift=-0.1, head=0.1, jaw=1.0, front=(-0.7, 0.35, 0.0), hind=(0.7, 0.3, 0.0), face='bite')),
           ('dazed', dict(pitch=-0.36, drop=0.42, shift=0.1, head=0.3, roll=0.3, yaw=0.25, jaw=0.9, front=(-0.1, 0.0, 0.22), hind=(-0.5, 0.0, 0.3), face='dazed')),
           ('hit', dict(hit=1.0, pitch=-0.12, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'idle', 'dazed': 'dazed'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

SLAG = '#74384e'; SLAG_L = '#c07870'; PAW = '#8a4656'; MAGMA = '#ff7a1a'; MAGMA_L = '#ffd04a'; BROW = '#2c1026'
S = 1.22                       # overall scale (keeps the old sprite's size)
BZ = 1.0                       # body centre height
BODY_R = (0.7, 1.02, 0.64)
HEAD_R = (0.9, 0.8, 0.82)
MUZ_C, MUZ_R = (0, -0.66, -0.3), (0.48, 0.38, 0.32)


def build(root, p):
    walk = p.get('walk'); pitch = p.get('pitch', 0.0); drop = p.get('drop', 0.0); shift = p.get('shift', 0.0)
    hd = p.get('head', 0.0); jaw = p.get('jaw', 0.3); bristle = p.get('bristle', 0.0); roll = p.get('roll', 0.0)
    yaw = p.get('yaw', 0.0); hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    front = p.get('front', (0, 0, 0)); hind = p.get('hind', (0, 0, 0))
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    bob = abs(math.cos(ph)) * 0.1 * amp

    slag = mat(SLAG, 0.55, sheen=0.2, tex=0.35, ground=0.2); slag_l = mat(SLAG_L, 0.5, tex=0.2, ground=0)
    paw = mat(PAW, 0.55, tex=0.2, ground=0.2)
    magma = glow(MAGMA, 2.2, base='#ff6a1a'); hot = glow(MAGMA_L, 2.6)

    g = node('g', root, (0, hit * 0.08, hit * 0.12), (0, 0, 0), (S * (1 + 0.08 * hit), S * (1 + 0.08 * hit), S * (1 - 0.12 * hit)))
    bl = Vector((0, shift * 0.5, BZ - drop * 0.5 + bob)); Rb = Euler((pitch, roll * 0.5, yaw * 0.5)).to_matrix()
    W = lambda v: bl + Rb @ Vector(v)
    body = node('body', g, bl, (pitch, roll * 0.5, yaw * 0.5))

    # stubby legs and round paws (diagonal pairs move together)
    for fi, (base_y, off) in enumerate(((-0.5, front), (0.55, hind))):
        for side in (-1, 1):
            o = ph + (0 if (side < 0) == (fi == 0) else math.pi)
            s = math.sin(o) * amp
            px = side * (0.44 + off[2]); py = base_y + off[0] - s * 0.32; pz = 0.17 + off[1] + max(0.0, math.cos(o)) * 0.22 * amp
            sh = W((side * 0.4, base_y * 0.9, -0.3))
            limb(slag, sh, (px, py - 0.04, pz + 0.12), 0.22, 0.18, parent=g)
            ball(paw, (0.25, 0.3, 0.18), parent=g, loc=(px, py - 0.08, pz), rot=(-0.4 * off[1], 0, 0))
            for k in (-1, 0, 1):                                  # little toe bumps
                ball(paw, 0.075, parent=g, loc=(px + k * 0.11, py - 0.34, pz - 0.05))

    # round body with magma tiger-stripes down both flanks
    ball(slag, BODY_R, parent=body, segs=32)
    ball(slag_l, (0.5, 0.75, 0.38), parent=body, loc=(0, -0.05, -0.32))              # paler belly
    for side in (-1, 1):
        fl = node('flank', body, (0, 0, 0), (0, 0, side * math.pi / 2))
        f = Face(fl, (0, 0, 0), (BODY_R[1], BODY_R[0], BODY_R[2]))
        for k, x in enumerate((-0.42, 0.02, 0.44)):
            x = x * side
            f.stroke([(x - 0.06, 0.5), (x + 0.04, 0.25), (x - 0.03, 0.02), (x + 0.04, -0.18)], 0.12 - k * 0.012, magma, 'stripe', taper=(0.3, 1.0, 0.7, 0.2))
    # ember spines along the back; they stand up when it bristles
    for k, y in enumerate((-0.45, -0.05, 0.35)):
        r = BODY_R[2] * math.sqrt(max(0.0, 1 - (y / BODY_R[1]) ** 2))
        ln = 0.36 + 0.06 * (k == 1) + bristle * 0.2
        spike(hot if k == 1 else magma, (0, y, r - 0.08), (0, y + 0.22 - bristle * 0.12, r + ln), 0.17, parent=body)
    anchor('back', body, (0, -0.25, BODY_R[2] + 0.1))
    # stubby tail with a little flame on the end
    wag = math.sin(ph * 2) * 0.25 * amp
    tl = [(0, 0.9, 0.05), (wag * 0.5, 1.25, 0.2 + bristle * 0.1), (wag, 1.5, 0.42 + bristle * 0.2)]
    tube(slag, tl, [0.17, 0.14, 0.11], parent=body, segs=12)
    ball(hot, (0.13, 0.2, 0.15), parent=body, loc=(tl[-1][0], tl[-1][1] + 0.1, tl[-1][2] + 0.08), rot=(-0.6, 0, 0))
    ball(magma, (0.17, 0.17, 0.14), parent=body, loc=(tl[-1][0], tl[-1][1], tl[-1][2] + 0.02))

    # the big head
    head = node('head', body, (0, -0.92, 0.78), (hd - pitch * 0.7 + hit * 0.15, roll * 0.6, yaw * 0.4))
    ball(slag, HEAD_R, parent=head, segs=32)
    ball(slag_l, MUZ_R, parent=head, loc=MUZ_C)
    ball(mat('#2a1020', 0.3, spec=0.6, tex=0, ground=0), (0.15, 0.1, 0.1), parent=head, loc=(0, MUZ_C[1] - MUZ_R[1] + 0.06, MUZ_C[2] + 0.17))
    # floppy ears with glowing inner flaps; pinned back when snarling, drooping when dazed
    pin = bristle * 0.6 + hit * 0.4; droop = 1.0 if mood == 'dazed' else 0.0
    for side in (-1, 1):
        b = (side * 0.5, 0.06, 0.62)
        m = (side * (0.98 - pin * 0.25), 0.02 + pin * 0.35, 0.68 + pin * 0.1 - droop * 0.2)
        t = (side * (1.18 - pin * 0.35 + droop * 0.05), -0.14 + pin * 0.75, 0.18 + pin * 0.4 - droop * 0.3)
        tube(slag, [b, m, t], [0.24, 0.28, 0.08], parent=head, flat=0.42, segs=12)
        tube(magma, [(b[0] * 1.02, b[1] - 0.06, b[2] - 0.02), (m[0] * 0.98, m[1] - 0.1, m[2] - 0.04), (t[0] * 0.96, t[1] - 0.06, t[2] + 0.04)], [0.1, 0.15, 0.04], parent=head, flat=0.35, segs=10)

    f = Face(head, (0, 0, 0), HEAD_R)
    iris = dict(iris=MAGMA, iris2=MAGMA_L, glowing=0.45, pupil='#200814', iris_size=0.8, pupil_size=0.5)
    for side in (-1, 1):
        x = side * 0.36
        if mood == 'hit':
            f.closed(x, 0.12, 0.19, 0.2, '>' if side < 0 else '<', width=0.075)
        elif mood == 'dazed':
            f.dizzy(x, 0.12, 0.2, 0.24, turns=2.0 + 0.3 * side)
        else:
            lid, tilt, brow, look = dict(idle=(0.06, 0.25, 0.25, (0, 0)), snarl=(0.24, 0.55, 0.6, (0, -0.3)), bite=(0.0, 0.3, 0.45, (0, 0)))[mood]
            f.eye(x, 0.12, 0.24, 0.29, lid=lid, tilt=tilt, look=look, **iris)
            f.brow(x, 0.5, 0.12, brow, 0.08, BROW, arch=0.0)
    anchor('eye', head, (0, -HEAD_R[1] - 0.05, 0.12))

    mz = Face(head, MUZ_C, MUZ_R)
    if mood == 'idle':
        mz.mouth(0, -0.04, 0.25, 0.15, 'open', fangs=2, tongue=True, curve=0.5)
    elif mood == 'snarl':
        mz.mouth(0, -0.02, 0.27, 0.16, 'open', fangs=2, teeth=True, tongue=False, curve=-0.15)
    elif mood == 'bite':
        mz.mouth(0, 0.0, 0.3, 0.26 * jaw, 'open', fangs=2, teeth=True, curve=0.25)
    elif mood == 'dazed':
        mz.mouth(0, -0.04, 0.2, 0.14, 'open', curve=0.3)
        tube(mat('#ff6a6a', 0.4, spec=0.4, tex=0, ground=0), [(0.05, MUZ_C[1] - 0.32, MUZ_C[2] - 0.08), (0.12, MUZ_C[1] - 0.4, MUZ_C[2] - 0.25), (0.16, MUZ_C[1] - 0.36, MUZ_C[2] - 0.42)],
             [0.09, 0.1, 0.07], parent=head, flat=0.5, segs=10)
    else:
        mz.mouth(0, -0.06, 0.2, 0.1, 'wavy', width=0.055)
    anchor('mouth', head, (0, MUZ_C[1] - MUZ_R[1] - 0.05, MUZ_C[2] - 0.05))
