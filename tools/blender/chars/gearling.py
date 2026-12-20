"""Gearling, chibi style (see STYLE.md): a frosted clockwork mouse-beetle. A domed ice-blue enamel shell with a brass
seam, rivets and hoarfrost, a big round head with brass disc ears, angry 'dial' eyes ringed with brass bezels (gauges pinned in the red), a cream
muzzle with a pink bead nose, brass whiskers and gritted teeth; six little brass legs and a coiled-spring tail.
Back: a big brass wind-up key standing out of its back, and the spring tail.

Frames
  idle       standing square, glaring.
  walk0-3    scuttle (tripod gait), the key turning a little each frame as it unwinds.
  windup     crouched low, head down, the key spinning (motion arcs), eyes narrowed.
  attack     the charge: pitched forward, legs thrown out, jaws open.
  dazed      run down: sat back on its rear, swirly eyes, tongue out, the key drooping, a spring popped out of its head.
  hit        wince: >_< eyes, squashed, hopping back.

Anchors
  key     top of the wind-up key's bow.
  eye     between the eyes.
  mouth   at the muzzle (extra).

SPEC sets target_z so the feet point sits about 75% down the cell (not the usual 85%): read ax/ay from the meta.
"""
import math
from mathutils import Matrix
from lib import *

SPAN = 60
SPEC = dict(id='gearling', span=SPAN, density=2.2, target_z=0.25 * SPAN / 10 / math.cos(math.radians(30)), look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pitch=0.22, drop=0.32, head=0.18, spin=1.0, face='narrow')),
           ('attack', dict(pitch=0.3, drop=0.08, head=-0.1, lunge=1.0, face='charge')),
           ('dazed', dict(pitch=-0.42, drop=0.2, head=-0.25, roll=0.22, dazed=1.0, face='dazed')),
           ('hit', dict(hit=1.0, pitch=-0.15, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'dazed': 'dazed'}
WALK = [f'walk{i}' for i in range(4)]

SHELL = '#3c9ee8'; FROST = '#eef9ff'; BRASS = '#e6ac42'; BRASS_D = '#a8692a'; MUZ = '#fff4e4'; NAVY = '#2e3c6c'
ICE = '#9adcff'; BROW = '#1c2450'; NOSE = '#ff6a92'
BZ = 0.86                                     # shell centre height
SHELL_C, SHELL_R = (0, 0.3, 0.0), (0.8, 0.88, 0.6)
HEAD_R = (0.9, 0.78, 0.84)
MUZ_C, MUZ_R = (0, -0.62, -0.34), (0.44, 0.36, 0.3)


def _xf(loc, rot, scale=(1, 1, 1)):
    return Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal(Vector(scale + (1,) if len(scale) == 3 else scale)).to_4x4()


def _shell_z(x, y):
    """Height of the shell top above the shell centre at (x, y) (shell-local)."""
    q = 1 - (x / SHELL_R[0]) ** 2 - ((y - SHELL_C[1]) / SHELL_R[1]) ** 2
    return SHELL_R[2] * math.sqrt(max(q, 0.0))


def build(root, p):
    walk = p.get('walk'); pitch = p.get('pitch', 0.0); drop = p.get('drop', 0.0); hd = p.get('head', 0.0)
    spin = p.get('spin', 0.0); lunge = p.get('lunge', 0.0); dazed = p.get('dazed', 0.0); roll = p.get('roll', 0.0)
    hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    bob = abs(math.cos(ph)) * 0.07 * amp

    shell = mat(SHELL, 0.32, spec=0.6, coat=0.4, tex=0.12, ground=0.1); 
    brass = mat(BRASS, 0.3, metal=0.75, tex=0.05, ground=0); brass_d = mat(BRASS_D, 0.35, metal=0.7, tex=0, ground=0)
    muz = mat(MUZ, 0.45, spec=0.4, emit=MUZ, estr=0.1); navy = mat(NAVY, 0.45, spec=0.5, tex=0.1, ground=0)
    ice = glow(ICE, 0.6, base='#7ac8f0')

    g = node('g', root, (0, hit * 0.1, hit * 0.14), (0, 0, 0), (1 + 0.1 * hit, 1 + 0.1 * hit, 1 - 0.14 * hit))
    bl = (0, -lunge * 0.15 + dazed * 0.2, BZ - drop * 0.5 + bob); br = (pitch, roll, 0)
    body = node('body', g, bl, br)
    M = _xf(bl, br)

    # six little brass legs (tripod gait: front-left, middle-right and back-left move together)
    for i, by in enumerate((-0.36, 0.2, 0.7)):
        for side in (-1, 1):
            grp = (i % 2 == 0) == (side < 0)
            o = ph + (0 if grp else math.pi)
            s = math.sin(o) * amp
            hip = M @ Vector((side * 0.5, by, -0.3))
            spread = 0.86 + 0.06 * (i == 1)
            fy = by * 1.15 - s * 0.24 + lunge * (-0.55, -0.1, 0.45)[i] + dazed * (-0.55, -0.2, 0.25)[i] + drop * (0.0, 0.05, 0.1)[i]
            fz = 0.09 + max(0.0, math.cos(o)) * 0.16 * amp + lunge * (0.2, 0.0, 0.08)[i] + dazed * (0.42, 0.18, 0.0)[i] + hit * 0.1
            foot = Vector((side * spread, fy, fz))
            knee = (hip + foot) / 2 + Vector((side * 0.14, 0, 0.16))
            tube(brass, [tuple(hip), tuple(knee), tuple(foot + Vector((0, 0, 0.06)))], [0.11, 0.1, 0.09], parent=g, res=4, segs=10)
            ball(brass_d, 0.11, parent=g, loc=tuple(knee))
            ball(navy, (0.16, 0.21, 0.11), parent=g, loc=tuple(foot), subsurf=1)

    # the shell: domed ice-blue enamel with a brass rim and seam, rivets, frost and icicles
    ball(navy, (0.72, 0.86, 0.3), parent=body, loc=(0, 0.3, -0.28), subsurf=1)             # belly plate
    ball(shell, SHELL_R, parent=body, loc=SHELL_C, segs=36, subsurf=1)
    torus(brass, 1.0, 0.07, parent=body, loc=(0, SHELL_C[1], -0.1), scale=(SHELL_R[0] * 0.98, SHELL_R[1] * 0.98, 1), segs=40)
    seam = [(0, y, _shell_z(0, y) + 0.01) for y in np.linspace(-0.45, 1.15, 9)]
    tube(brass, seam, 0.055, parent=body, res=3)
    for x, y in ((-0.5, -0.1), (0.5, -0.1), (-0.58, 0.5), (0.58, 0.5), (-0.4, 0.95), (0.4, 0.95)):
        ball(brass_d, 0.055, parent=body, loc=(x, y, _shell_z(x, y) - 0.005))
    for a in (0.6, 1.35, 2.4, 3.14, 3.9, 4.93, 5.7):                                   # icicles round the rim
        x = math.sin(a) * SHELL_R[0] * 0.95; y = SHELL_C[1] - math.cos(a) * SHELL_R[1] * 0.95
        if y < -0.3: continue
        l = 0.22 + 0.08 * math.sin(a * 3)
        spike(ice, (x, y, -0.14), (x * 1.02, y, -0.14 - l), 0.07, parent=body)

    # the wind-up key on its back
    key = node('key', body, (0, 0.55, _shell_z(0, 0.55) - 0.05), (-0.22 + dazed * 0.1 - pitch * 0.5, dazed * 0.6, 0))
    limb(brass, (0, 0, 0), (0, 0, 0.62), 0.09, 0.08, parent=key)
    torus(brass_d, 0.12, 0.05, parent=key, loc=(0, 0, 0.06), segs=16, msegs=8)
    turn = 0.35 + (walk or 0) * math.pi + spin * 0.7 + dazed * 0.4
    bow = node('bow', key, (0, 0, 0.76), (0, 0, turn))
    for side in (-1, 1):
        ball(brass, (0.34, 0.09, 0.29), parent=bow, loc=(side * 0.32, 0, 0.08), subsurf=1)
        for d in (-1, 1):
            ball(navy, (0.14, 0.025, 0.12), parent=bow, loc=(side * 0.37, d * 0.075, 0.09))
    ball(brass_d, (0.15, 0.12, 0.15), parent=bow, loc=(0, 0, -0.04))
    anchor('key', bow, (0, 0, 0.38))
    if spin:                                                                          # motion arcs round the spinning key
        arc = mat('#ffffff', 0.5, emit='#e8f8ff', estr=0.9)
        for k in range(2):
            a0 = k * math.pi
            pts = [(math.cos(a0 + t) * 0.62, math.sin(a0 + t) * 0.62, 0.08) for t in np.linspace(0.2, 1.7, 6)]
            tube(arc, pts, [0.015, 0.035, 0.04, 0.035, 0.02, 0.01], parent=bow, segs=8)

    # a coiled-spring tail
    t = np.linspace(0, 1, 40)
    wag = math.sin(ph * 2) * 0.15 * amp
    pts = [(0.12 * math.cos(u * 4.5 * math.tau) * (1 - 0.4 * u) + wag * u, 1.22 + u * 0.75, -0.05 + 0.12 * math.sin(u * 4.5 * math.tau) + u * 0.4 + dazed * u * 0.2) for u in t]
    tube(brass, pts, 0.04, parent=body, res=1, segs=8)
    ball(brass_d, 0.08, parent=body, loc=pts[-1])

    # the head
    head = node('head', body, (0, -0.74, 0.3), (hd - pitch * 0.6 + hit * 0.15, roll * 0.5, 0))
    ball(shell, HEAD_R, parent=head, segs=32, subsurf=1)
    ball(muz, MUZ_R, parent=head, loc=MUZ_C, subsurf=1)
    ball(mat(NOSE, 0.3, spec=0.6, tex=0, ground=0), (0.1, 0.08, 0.08), parent=head, loc=(0, MUZ_C[1] - MUZ_R[1] + 0.03, MUZ_C[2] + 0.13))
    for side in (-1, 1):                                                              # brass disc ears
        ear = node('ear', head, (side * 0.6, 0.12, 0.64), (0.1 - hit * 0.3, side * 0.35 + dazed * side * 0.4, 0))
        ball(brass, (0.38, 0.08, 0.38), parent=ear, loc=(0, 0, 0.18), subsurf=1)
        ball(mat(ICE, 0.4, spec=0.5, tex=0, ground=0), (0.26, 0.05, 0.26), parent=ear, loc=(0, -0.05, 0.18))
        for k in (-1, 1):                                                             # brass whiskers
            w0 = Vector((side * 0.3, MUZ_C[1] - 0.12, MUZ_C[2] + 0.02 * k))
            tube(brass, [tuple(w0), tuple(w0 + Vector((side * 0.3, -0.04, 0.06 * k))), tuple(w0 + Vector((side * 0.55, 0.02, 0.14 * k)))], [0.025, 0.02, 0.012], parent=head, segs=6)

    f = Face(head, (0, 0, 0), HEAD_R)
    eye = dict(iris='#ff4a2a', iris2='#ffd06a', glowing=0.45, pupil='#2a0810', iris_size=0.8)
    for side in (-1, 1):
        x = side * 0.35
        ring = ellipse(x, 0.14, 0.35, 0.39, n=28)
        f.stroke(list(ring) + [ring[0]], 0.09, brass, 'bezel', taper=(1, 1), res=1)            # dial bezels
        if mood == 'hit':
            f.closed(x, 0.14, 0.18, 0.2, '>' if side < 0 else '<', width=0.075)
            f.brow(x, 0.56, 0.13, -0.3, 0.085, BROW, arch=0.0)
        elif mood == 'dazed':
            f.dizzy(x, 0.14, 0.22, 0.26, turns=2.0 + 0.3 * side)
        else:
            lid, tilt, brow = dict(idle=(0.16, 0.5, 0.6), narrow=(0.36, 0.6, 0.75), charge=(0.04, 0.45, 0.7))[mood]
            f.eye(x, 0.14, 0.23, 0.27, lid=lid, tilt=tilt, slit=True, **eye)
            f.brow(x, 0.58 - lid * 0.15, 0.14, brow, 0.09, BROW, arch=0.0)
    anchor('eye', head, tuple(f.at(0, 0.14, 0.05)))

    mz = Face(head, MUZ_C, MUZ_R)
    if mood == 'idle': mz.mouth(0, -0.06, 0.24, 0.12, 'open', teeth=True, tongue=False, curve=-0.1)
    elif mood == 'narrow': mz.mouth(0, -0.06, 0.26, 0.1, 'open', teeth=True, tongue=False, curve=0.2)
    elif mood == 'charge': mz.mouth(0, -0.03, 0.27, 0.24, 'open', fangs=2, teeth=True, curve=0.2)
    elif mood == 'dazed':
        mz.mouth(0, -0.05, 0.2, 0.14, 'open', curve=0.3)
        tube(mat('#ff6a8a', 0.4, spec=0.4, tex=0, ground=0), [(0.05, MUZ_C[1] - 0.3, MUZ_C[2] - 0.08), (0.12, MUZ_C[1] - 0.38, MUZ_C[2] - 0.22), (0.15, MUZ_C[1] - 0.34, MUZ_C[2] - 0.36)],
             [0.08, 0.09, 0.06], parent=head, flat=0.5, segs=10)
    else: mz.mouth(0, -0.07, 0.2, 0.1, 'wavy', width=0.055)
    anchor('mouth', head, (0, MUZ_C[1] - MUZ_R[1] - 0.05, MUZ_C[2] - 0.05))

    if dazed:                                                                         # a spring popped out of its head
        pts = [(0.1 * math.cos(u * 5 * math.tau) + 0.1 * u, 0.1 * math.sin(u * 5 * math.tau) - 0.05, 0.62 + u * 0.6) for u in np.linspace(0, 1, 44)]
        tube(brass, pts, 0.035, parent=head, res=1, segs=8)
        ball(brass_d, 0.08, parent=head, loc=pts[-1])
