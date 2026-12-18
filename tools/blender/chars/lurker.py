"""Lurker, chibi style (see STYLE.md): a chubby burrowing worm that pops out of a hole in the floor. A ridged green
neck with cream dorsal spines, a big round head with huge eyes, a round gaping maw ringed with little teeth and two
hooked pincers either side of it. The hole, its dirt lip and the rubble are part of the sprite.

The lurker never walks as a sprite: while it tunnels the game draws its own ripples. The `burrow` frame is an
optional heaved-up rubble mound (with two eyes peeking out of a crack) to draw under them.

Frames
  burrow    no worm: a cracked mound of rubble with light and a pair of eyes peeking through. Optional.
  emerge    partly risen (about 35%), bursting out with rubble in the air, eyes wide. First ~0.15 s of 'attack'.
  idle      fully risen, swaying upright, maw half open towards the target. The resting pose of 'attack'.
  swayL / swayR   idle leaning to either side. Loop idle, swayL, idle, swayR at about 3 frames per second.
  windup    reared back and up, maw stretched wide, pincers splayed, throat alight: about to spit.
  attack    the spit: neck whipped forward and down, maw thrust at the target with a glob of light in it.
  sink      partly risen, pincers folded, sulking as it slides back down. Use for 'recover'.
  hit       (new) wince: fully risen, recoiling with >_< eyes.

Anchors
  maw     mouth opening; bullets leave from here (muzzle flash, drool).
  eye     between the eyes.
  hole    centre of the hole at floor level (dust, ripples).

Keep live in the game: the burrow ripples and dust puffs, the telegraph circle, a muzzle flash at `maw` on each volley.
"""
import math
from lib import *

SPEC = dict(id='lurker', span=78, density=2.2, target_z=2.85, look='toon', samples=48)

FRAMES = [('burrow', dict(pose='burrow')), ('emerge', dict(pose='emerge')), ('idle', dict(pose='idle')),
          ('swayL', dict(pose='idle', sway=-1)), ('swayR', dict(pose='idle', sway=1)),
          ('windup', dict(pose='windup')), ('attack', dict(pose='attack')), ('sink', dict(pose='sink')), ('hit', dict(pose='hit'))]

STATES = {'burrow': 'burrow', 'windup': 'burrow', 'attack': 'idle', 'recover': 'sink'}
WALK = []

SKIN = '#2aa86e'; SKIN_D = '#1a7a5a'; BELLY = '#c4f29a'; BONE = '#fff4d0'; GUM = '#e05a78'; THROAT = '#5a1030'
STONE = '#8a7a90'; STONE_D = '#5e5068'; LURK = '#4fd85a'; GLOW = '#b8ff7a'; BROW = '#0e3a2a'

# neck centre-line (x, y, z, radius), the way the head faces, gape 0..1, pincer spread 0..1, mood
POSES = {
    'idle':   ([(0, 0.1, 0.03, 0.98), (0, 0.15, 0.9, 0.95), (0, 0.38, 1.85, 0.9), (0, 0.32, 2.7, 0.85)], (0, -1.0, 0.1), 0.55, 0.6, 'idle'),
    'windup': ([(0, 0.1, 0.03, 0.98), (0, 0.05, 0.9, 0.95), (0, 0.35, 1.85, 0.9), (0, 0.75, 2.75, 0.85)], (0, -0.75, 0.65), 0.95, 1.0, 'windup'),
    'attack': ([(0, 0.1, 0.03, 0.98), (0, 0.3, 0.9, 0.95), (0, 0.45, 1.75, 0.9), (0, 0.0, 2.45, 0.85)], (0, -1.0, -0.3), 0.9, 0.85, 'attack'),
    'emerge': ([(0, 0.0, 0.03, 0.98), (0, 0.0, 0.45, 0.95), (0, -0.05, 0.8, 0.9)], (0, -0.6, 0.8), 0.6, 1.0, 'emerge'),
    'sink':   ([(0, 0.0, 0.03, 0.98), (0, 0.02, 0.45, 0.95), (0, 0.05, 0.8, 0.9)], (0, -0.6, 0.6), 0.15, 0.0, 'sink'),
    'hit':    ([(0, 0.1, 0.03, 0.98), (0, 0.2, 0.9, 0.95), (0, 0.55, 1.8, 0.9), (0, 0.7, 2.55, 0.85)], (0, -0.85, 0.45), 0.3, 0.3, 'hit'),
}
HEAD_R = (1.18, 1.05, 1.08)


def _rnd(i):
    x = math.sin(i * 127.1 + 311.7) * 43758.5453
    return x - math.floor(x)


def _hole(root, pose):
    dirt = mat(STONE_D, 0.9, tex=0.8, ground=0); stone = mat(STONE, 0.8, tex=0.8, ground=0)
    if pose == 'burrow':
        # heaved-up mound, split by glowing cracks, with a pair of eyes peeking out of the top
        lathe(dirt, [(1.75, 0.0), (1.6, 0.2), (1.15, 0.5), (0.55, 0.68), (0.05, 0.72)], parent=root, segs=14, smooth=False,
              deform=lambda x, y, z, a, i: (x * (1 + 0.1 * math.sin(a * 5 + i)), y * (1 + 0.1 * math.cos(a * 4 + i)), z))
        crack = glow(GLOW, 2.0)
        for k in range(5):
            a = k * 1.26 + 0.4
            pts = [(math.cos(a + 0.12 * j * (-1) ** j) * r, math.sin(a + 0.12 * j * (-1) ** j) * r, 0.75 - r * r * 0.19) for j, r in enumerate((0.1, 0.5, 0.9, 1.3))]
            tube(crack, pts, [0.09, 0.08, 0.06, 0.03], parent=root, segs=6, res=3)
        ball(mat('#0a1814', 1.0, spec=0, tex=0, ground=0), (0.42, 0.14, 0.14), parent=root, loc=(0, -0.86, 0.5), rot=(-0.5, 0, 0))
        for side in (-1, 1):
            ball(glow(GLOW, 4.0), (0.1, 0.06, 0.11), parent=root, loc=(side * 0.16, -0.96, 0.52), rot=(-0.5, 0, 0))
    else:
        ball(mat('#0a1814', 1.0, spec=0, tex=0, ground=0), (1.5, 1.5, 0.04), parent=root, loc=(0, 0, 0.02))
        torus(dirt, 1.5, 0.3, parent=root, loc=(0, 0, 0.02), scale=(1, 1, 0.6), segs=14, msegs=6, smooth=False)
    n = 11
    for i in range(n):                                          # rubble thrown up around the rim
        a = i / n * math.tau + _rnd(i) * 0.4
        r = 1.5 + _rnd(i + 20) * 0.45
        s = 0.2 + _rnd(i + 40) * 0.24
        z = s * 0.5 + (0.3 if pose == 'burrow' and r < 1.6 else 0.02)
        ball(stone if i % 3 else dirt, (s * 1.2, s, s * 0.85), parent=root, loc=(math.cos(a) * r, math.sin(a) * r, z),
             rot=(_rnd(i + 60) * 3, _rnd(i + 80) * 3, _rnd(i + 90) * 3), segs=6, smooth=False)
    if pose == 'emerge':                                       # rubble in the air
        for i in range(7):
            a = i / 7 * math.tau + 0.5
            r = 1.75 + _rnd(i + 5) * 0.5; s = 0.13 + _rnd(i + 7) * 0.14
            ball(stone if i % 2 else dirt, (s * 1.2, s, s), parent=root, loc=(math.cos(a) * r, math.sin(a) * r, 1.0 + _rnd(i + 9) * 1.5),
                 rot=(_rnd(i) * 3, _rnd(i + 1) * 3, 0), segs=6, smooth=False)
    anchor('hole', root, (0, 0, 0))


def build(root, p):
    pose = p.get('pose', 'idle'); sway = p.get('sway', 0)
    _hole(root, pose)
    if pose == 'burrow':
        anchor('maw', root, (0, -0.3, 0.75)); anchor('eye', root, (0, -0.38, 0.78))
        return
    ctrl, hdir, gape, spread, mood = POSES[pose]
    skin = mat(SKIN, 0.45, coat=0.35, tex=0.3, ground=0.2); belly = mat(BELLY, 0.5, tex=0.2, ground=0.2)
    bone = mat(BONE, 0.4, spec=0.3, tex=0, ground=0); gum = mat(GUM, 0.45, coat=0.3, tex=0, ground=0)
    throat = glow(LURK, 1.6 + gape * 1.6, base='#3ab848')

    # ---- neck: chubby ridged segments, pale belly, cream spines down the back
    tall = 1.0 if pose in ('emerge', 'sink') else 1.22                  # fully risen: stand as tall as the old worm
    ctrl = [(x + sway * 0.55 * (z / 3.0) ** 2, y, z * tall, r) for x, y, z, r in ctrl]
    Sp = spline(np.array(ctrl, float), 10)
    C, Rr = Sp[:, :3], Sp[:, 3]
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    B = np.cross(np.array([1.0, 0, 0]), T); B /= np.linalg.norm(B, axis=1)[:, None] + 1e-9      # belly side
    dist = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    groove = np.exp(-(((dist / 0.55) % 1.0 - 0.5) / 0.14) ** 2)
    tube(skin, C, Rr * (1 - 0.12 * groove), parent=root, res=1, caps=False, segs=20)
    tube(belly, C + B * (Rr * 0.3)[:, None], Rr * 0.78 * (1 - 0.18 * groove), parent=root, res=1, caps=False, segs=14)
    k = 0.3
    while k < dist[-1] - 0.2:
        i = int(np.argmin(np.abs(dist - k)))
        base = C[i] - B[i] * Rr[i] * 0.85
        spike(bone, base, base - B[i] * 0.45 - T[i] * 0.18, 0.17, parent=root)
        k += 0.55

    # ---- head: local -Y faces where the maw points
    d = Vector(hdir).normalized()
    hc = Vector(C[-1]) + d * 0.35 + Vector((0, 0, 0.55))
    if sway: hc += Vector((sway * 0.15, 0, 0))
    q = (-d).to_track_quat('Y', 'Z')
    head = node('head', root, hc, q.to_euler())
    if sway: head.rotation_euler.rotate_axis('Y', sway * 0.25)
    ball(skin, HEAD_R, parent=head, segs=36)
    ball(belly, (0.82, 0.6, 0.6), parent=head, loc=(0, -0.5, -0.42))
    for side in (-1, 1):                                       # little ridge frills where ears would be
        spike(bone, (side * 0.95, 0.25, 0.5), (side * 1.45, 0.45, 0.9), 0.2, parent=head, bend=(0, 0.05, -0.1))
    f = Face(head, (0, 0, 0), HEAD_R)
    # the maw: an ink ring, gums, a ring of little teeth and a glowing throat
    mz = -0.36; mr = 0.18 + gape * 0.24
    f.shape(ellipse(0, mz, mr + 0.09, mr * 0.92 + 0.09), f.ink, 'maw_ink')
    f.shape(ellipse(0, mz, mr + 0.04, mr * 0.92 + 0.04), flat(GUM, 0.45), 'gums')
    f.shape(ellipse(0, mz, mr * 0.86, mr * 0.8), flat(THROAT, 0.6), 'throat')
    if gape > 0.3:
        f.shape(ellipse(0, mz - mr * 0.05, mr * 0.45, mr * 0.42), throat, 'throat_glow')
    nt = 9
    for i in range(nt):
        a = (i + 0.5) / nt * math.tau; ca, sa = math.cos(a), math.sin(a)
        b0 = (ca * mr * 0.95 - sa * 0.055, mz + sa * mr * 0.88 + ca * 0.055); b1 = (ca * mr * 0.95 + sa * 0.055, mz + sa * mr * 0.88 - ca * 0.055)
        tip = (ca * mr * 0.62, mz + sa * mr * 0.56)
        f.shape(np.array([b0, b1, tip]), flat('#fffaf0', 0.4, spec=0.3, emit=0.15), 'tooth')
    anchor('maw', head, tuple(f.at(0, mz, 0.1)))
    # two hooked pincers either side of the maw
    for side in (-1, 1):
        b = Vector(f.at(side * (mr + 0.12), mz + 0.02, 0.0))
        o = 0.25 + spread * 0.55
        mid = b + Vector((side * o * 0.55, -0.35, -0.12))
        tip = b + Vector((side * (o * 0.35 - 0.12 * (1 - spread)), -0.62, -0.38 + spread * 0.05))
        tube(bone, [tuple(b), tuple(mid), tuple(tip)], [0.13, 0.1, 0.02], parent=head, segs=10)
    # eyes
    iris = dict(iris='#38c848', iris2='#d8ff80', glowing=0.45, pupil='#0a2a14', iris_size=0.8, pupil_size=0.5)
    for side in (-1, 1):
        x = side * 0.44
        if mood == 'hit':
            f.closed(x, 0.28, 0.22, 0.24, '>' if side < 0 else '<', width=0.09)
            f.brow(x, 0.66, 0.15, -0.3, 0.08, BROW, arch=0.0)
            continue
        lid, tilt, look, brow = dict(idle=(0.1, 0.35, (0, 0), 0.35), windup=(0.0, 0.15, (0, 0.3), 0.6), attack=(0.25, 0.55, (0, -0.3), 0.65),
                                     emerge=(0.0, -0.1, (0, 0), -0.1), sink=(0.45, -0.35, (0, -0.4), -0.35))[mood]
        f.eye(x, 0.28, 0.27, 0.33, lid=lid, tilt=tilt, look=look, **iris)
        f.brow(x, 0.7 - lid * 0.3, 0.15, brow, 0.08, BROW, arch=0.0)
    f.blush(-0.78, -0.1, 0.16, 0.08, color='#ff8ab0'); f.blush(0.78, -0.1, 0.16, 0.08, color='#ff8ab0')
    anchor('eye', head, tuple(f.at(0, 0.28, 0.05)))
    if pose == 'attack':                                       # a glob of light leaving the maw
        ball(glow(GLOW, 3.2), 0.32, parent=head, loc=tuple(f.at(0, mz, 0.3)))
