"""Lurker: a burrowing worm that erupts from a hole in the floor - ridged neck, dorsal spines, and a round gaping
maw ringed with teeth and four hooked mandibles. The hole, its dirt lip and the rubble are part of the sprite.

The lurker never walks as a sprite: while it tunnels (`e.state == 'burrow'`, and 'windup' while `e.untargetable`)
the game draws its own ripples. The `burrow` frame is an optional heaved-up rubble mound to draw under them.

Frames
  burrow    no worm: a cracked mound of rubble with light leaking through. Optional, for burrow / the telegraph.
  emerge    partly risen (about 35%), bursting out maw-first with rubble in the air. Show for the first ~0.15 s of
            'attack' (the 2D art grows the neck over 0.18 s).
  idle      fully risen, swaying upright, maw half open towards the target. The resting pose of 'attack'.
  swayL / swayR   idle leaning to either side. Loop idle, swayL, idle, swayR at about 3 frames per second to
            replace the 2D `sin(anim * 3)` sway.
  windup    reared back and up, maw stretched wide, mandibles splayed, throat alight: about to spit. Show for the
            ~0.25 s before each of the two volleys (they come 0.65 s and 1.3 s into 'attack').
  attack    the spit: neck whipped forward and down, maw thrust at the target with a glob of light in it. Show
            for ~0.15 s at each volley.
  sink      partly risen (about 35%), mandibles folded shut, sliding back down. Use for 'recover' (or idle for the
            first half and sink for the second half, as the 2D art shrinks the neck over the whole second).

Anchors
  maw     mouth opening; bullets leave from here (muzzle flash, drool).
  eye     between the main pair of eyes on top of the head.
  hole    centre of the hole at floor level (dust, ripples).

Keep live in the game: the burrow ripples and dust puffs, the telegraph circle, a muzzle flash at `maw` on each volley.
"""
import math
from lib import *

# the rubble ring needs more room below the origin than the default, so the origin sits 82% down the cell
SPEC = dict(id='lurker', span=78, density=2.2, target_z=2.85)

FRAMES = [('burrow', dict(pose='burrow')), ('emerge', dict(pose='emerge')), ('idle', dict(pose='idle')),
          ('swayL', dict(pose='idle', sway=-1)), ('swayR', dict(pose='idle', sway=1)),
          ('windup', dict(pose='windup')), ('attack', dict(pose='attack')), ('sink', dict(pose='sink'))]

STATES = {'burrow': 'burrow', 'windup': 'burrow', 'attack': 'idle', 'recover': 'sink'}
WALK = []

SKIN = '#2f7d62'; SKIN_L = '#46987a'; BELLY = '#9cc88c'; BONE = '#f0f4cc'; GUM = '#a03348'; THROAT = '#6a1428'
STONE = '#6c6272'; STONE_D = '#4a4250'; GLOW = '#a8ff7a'

# neck centre-line (x, y, z, radius), head direction, gape (mouth radius), mandible spread 0..1
POSES = {
    'idle':   ([(0, 0.1, 0.03, 1.02), (0, 0.15, 0.9, 1.0), (0, 0.45, 2.0, 0.95), (0, 0.4, 3.1, 0.88), (0, -0.05, 4.0, 0.82)], (0, -1.0, 0.22), 0.62, 0.6),
    'windup': ([(0, 0.1, 0.03, 1.02), (0, 0.05, 0.9, 1.0), (0, 0.35, 2.0, 0.95), (0, 0.85, 3.1, 0.88), (0, 0.9, 4.1, 0.82)], (0, -0.62, 0.8), 0.92, 1.0),
    'attack': ([(0, 0.1, 0.03, 1.02), (0, 0.3, 0.9, 1.0), (0, 0.55, 1.9, 0.95), (0, 0.1, 2.85, 0.88), (0, -0.75, 3.3, 0.82)], (0, -1.0, -0.1), 0.9, 0.85),
    'emerge': ([(0, 0.0, 0.03, 1.02), (0, 0.0, 0.5, 1.0), (0, -0.05, 1.0, 0.92)], (0, -0.45, 0.9), 0.88, 1.0),
    'sink':   ([(0, 0.0, 0.03, 1.02), (0, 0.02, 0.5, 1.0), (0, 0.05, 1.05, 0.92)], (0, -0.2, 1.0), 0.22, 0.0),
}


def _rnd(i):
    x = math.sin(i * 127.1 + 311.7) * 43758.5453
    return x - math.floor(x)


def _revolve(material, profile, segs=20, **kw):
    """Open surface of revolution about Z through the (radius, z) profile, as a thin shell."""
    n = len(profile)

    def fn(u, v):
        r, z = profile[min(n - 1, int(round(v * (n - 1))))]
        return (math.cos(u * math.tau) * r, math.sin(u * math.tau) * r, z)
    return surface(material, fn, segs + 1, n, **kw)


def _hole(root, pose):
    dirt = mat(STONE_D, 0.9, tex=1.0, ground=0); stone = mat(STONE, 0.8, tex=1.0, ground=0)
    if pose == 'burrow':
        # heaved-up mound, split by glowing cracks
        lathe(dirt, [(1.75, 0.0), (1.6, 0.2), (1.15, 0.5), (0.55, 0.68), (0.05, 0.72)], parent=root, segs=14, smooth=False,
              deform=lambda x, y, z, a, i: (x * (1 + 0.1 * math.sin(a * 5 + i)), y * (1 + 0.1 * math.cos(a * 4 + i)), z))
        crack = glow(GLOW, 2.0)
        for k in range(5):
            a = k * 1.26 + 0.4
            pts = [(math.cos(a + 0.12 * j * (-1) ** j) * r, math.sin(a + 0.12 * j * (-1) ** j) * r, 0.75 - r * r * 0.19) for j, r in enumerate((0.1, 0.5, 0.9, 1.3))]
            tube(crack, pts, [0.09, 0.08, 0.06, 0.03], parent=root, segs=6, res=3)
        ball(glow(GLOW, 2.0), (0.22, 0.22, 0.1), parent=root, loc=(0, 0, 0.72))
    else:
        ball(mat('#0a1814', 1.0, spec=0, tex=0, ground=0), (1.5, 1.5, 0.04), parent=root, loc=(0, 0, 0.02))
        torus(dirt, 1.5, 0.3, parent=root, loc=(0, 0, 0.02), scale=(1, 1, 0.6), segs=14, msegs=6, smooth=False)
    # rubble thrown up around the rim
    n = 11
    for i in range(n):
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
        anchor('maw', root, (0, 0, 0.7)); anchor('eye', root, (0, 0, 0.7))
        return
    ctrl, hdir, gape, spread = POSES[pose]
    skin = mat(SKIN, 0.5, tex=0.9, coat=0.2, ground=0.3); skin_l = mat(SKIN_L, 0.5, tex=0.8, coat=0.2, ground=0)
    belly = mat(BELLY, 0.55, tex=0.5, ground=0.3); bone = mat(BONE, 0.4, ground=0)
    gum = mat(GUM, 0.45, coat=0.3, ground=0); throat = mat(THROAT, 0.6, tex=0, ground=0)
    eye = glow(GLOW, 5)

    # ---- neck: ridged segments, pale belly plates, dorsal spines
    ctrl = [(x + sway * 0.55 * (z / 4.0) ** 2, y, z, r) for x, y, z, r in ctrl]
    S = spline(np.array(ctrl, float), 10)
    C, Rr = S[:, :3], S[:, 3]
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    B = np.cross(np.array([1.0, 0, 0]), T); B /= np.linalg.norm(B, axis=1)[:, None] + 1e-9      # belly side
    dist = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    groove = np.exp(-(((dist / 0.62) % 1.0 - 0.5) / 0.16) ** 2)
    tube(skin, C, Rr * (1 - 0.13 * groove), parent=root, res=1, caps=False, segs=18)
    tube(belly, C + B * (Rr * 0.3)[:, None], Rr * 0.8 * (1 - 0.2 * groove), parent=root, res=1, caps=False, segs=14)
    k = 0.31
    while k < dist[-1] - 0.3:
        i = int(np.argmin(np.abs(dist - k)))
        base = C[i] - B[i] * Rr[i] * 0.85
        spike(bone, base, base - B[i] * 0.62 - T[i] * 0.22, 0.2, parent=root)
        k += 0.62

    # ---- head: local +Z is the way the maw points, local +Y is its top
    end = Vector(C[-1])
    d = Vector(hdir).normalized()
    head = node('head', root, end - d * 0.15, d.to_track_quat('Z', 'Y').to_euler())
    if sway: head.rotation_euler.rotate_axis('Z', -sway * 0.3)
    g = gape
    _revolve(skin_l, [(0.04, -0.92), (0.6, -0.78), (0.95, -0.35), (1.14, 0.25), (1.12, 0.75), (max(0.98, g + 0.16), 1.12), (g + 0.14, 1.32), (g, 1.26)], segs=20, thickness=0.08, parent=head, subsurf=1)
    _revolve(throat, [(g + 0.03, 1.27), (g * 0.82 + 0.05, 0.95), (g * 0.5 + 0.08, 0.5), (0.06, 0.25)], segs=16, thickness=0.05, parent=head)
    torus(gum, g + 0.08, 0.11, parent=head, loc=(0, 0, 1.3), segs=20, msegs=8)
    # teeth: a ring on the lip and a smaller ring down the gullet
    n = 10
    for i in range(n):
        a = (i + 0.5) / n * math.tau
        ca, sa = math.cos(a), math.sin(a)
        L = 0.42 if g > 0.5 else 0.2
        spike(bone, (ca * (g + 0.04), sa * (g + 0.04), 1.3), (ca * max(0.04, g - L * 0.75), sa * max(0.04, g - L * 0.75), 1.3 + L * 0.7), 0.1, parent=head)
        if g > 0.5 and i % 2 == 0:
            spike(bone, (ca * g * 0.74, sa * g * 0.74, 0.86), (ca * g * 0.4, sa * g * 0.4, 1.02), 0.07, parent=head)
    # four hooked mandibles
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        ca, sa = math.cos(a), math.sin(a)
        r1 = 0.2 + spread * 1.25
        tube(bone, [(ca * 1.0, sa * 1.0, 0.85), (ca * (1.05 + spread * 0.55), sa * (1.05 + spread * 0.55), 1.45), (ca * r1, sa * r1, 2.0 + (1 - spread) * 0.15)],
             [0.2, 0.15, 0.02], parent=head, segs=10)
        ball(gum, 0.24, parent=head, loc=(ca * 1.0, sa * 1.0, 0.85))
    # eyes on top: one big pair and a small pair behind
    for side in (-1, 1):
        for (da, z, r, er) in ((0.42, 0.62, 1.1, 0.22), (0.8, 0.08, 1.06, 0.11)):
            a = math.pi / 2 + side * da
            ball(mat('#143428', 0.6, ground=0), er * 1.35, parent=head, loc=(math.cos(a) * (r - 0.04), math.sin(a) * (r - 0.04), z))
            ball(eye, er, parent=head, loc=(math.cos(a) * (r + 0.07), math.sin(a) * (r + 0.07), z + 0.03))
    anchor('eye', head, (0, 1.2, 0.62))
    # light in the gullet; a glob of it leaves the mouth on the spit
    if pose == 'windup':
        ball(glow(GLOW, 3.0), g * 0.5, parent=head, loc=(0, 0, 0.75))
    elif pose == 'attack':
        ball(glow(GLOW, 3.2), 0.42, parent=head, loc=(0, 0, 1.45))
        ball(glow(GLOW, 2.0), 0.3, parent=head, loc=(0, 0, 0.7))
    elif g > 0.5:
        ball(glow(GLOW, 1.6), g * 0.34, parent=head, loc=(0, 0, 0.62))
    anchor('maw', head, (0, 0, 1.45))
