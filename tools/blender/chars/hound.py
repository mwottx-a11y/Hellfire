"""Slag Hound: a low, heavy-shouldered hound of cooled slag, seamed with molten cracks and ridged with spikes. It charges.

Frames
  idle      standing square, head level, jaw ajar. Used for idle / facing the player / recover.
  walk0-3   trot cycle (diagonal leg pairs). Suggested speed: one full cycle every 0.42 s at normal chase speed
            (about 9.5 frames per second; the 2D art ran its legs at 12 rad/s = one cycle per 0.52 s).
  windup    coiled to spring: chest dropped, haunches high, forelegs braced wide, head low and snarling.
  attack    the charge: flat-out gallop stretch, forelegs thrown forward, hind legs kicked back, jaws wide.
            It is a single held frame; the 720 px/s dash, smoke puffs and telegraph line sell the motion.
  dazed     crashed into a wall: sat back on its haunches, forelegs splayed, head lolling, tongue out, eyes dimmed.

Anchors
  eye     between the eyes (2D art drew a glow there).
  mouth   in the jaws (sparks / drool / bite effects).
  back    top of the spine between the shoulder spikes (burn / status effects, the dazed stars).

SPEC sets target_z so the feet point sits 70% down the cell (not the usual 85%): read ax/ay from the meta.

Keep live in the game: the red line telegraph, charge smoke, crash sparks and the wobble + stun stars while dazed.
The molten cracks, spine seam, eyes and throat glow are baked into the sprite (the game can still add a soft
additive glow at 'eye' if it wants the eyes to pulse).
"""
import math
from lib import *
from mathutils import Matrix

SPAN = 60
# target_z puts the feet 70% down the cell instead of the default 85%: the hound is long, not tall, and when it faces
# the camera its forequarters reach well below the feet point. (meta ax/ay carry the actual feet position.)
SPEC = dict(id='hound', span=SPAN, density=2.2, target_z=0.2 * SPAN / 10 / math.cos(math.radians(30)))

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pitch=0.38, drop=0.3, shift=0.4, head=0.12, jaw=0.75, bristle=1.0, front=(-0.4, 0.0, 0.25), hind=(0.1, 0.0, 0.08))),
           ('attack', dict(pitch=-0.06, drop=0.15, shift=-0.1, head=0.12, jaw=1.0, front=(-1.05, 0.5, 0.0), hind=(0.95, 0.4, 0.0))),
           ('dazed', dict(pitch=-0.42, drop=0.5, shift=0.1, head=0.55, roll=0.5, yaw=0.35, jaw=0.9, dazed=1.0, front=(-0.1, 0.0, 0.3), hind=(-0.75, 0.0, 0.42)))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'idle', 'dazed': 'dazed'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

SLAG = '#806676'; SLAG_D = '#604c5c'; SPIKE = '#57475c'; BONE = '#e8dcc8'; LAVA = '#ff5a1a'
S = 0.9          # overall scale
BODY_Z = 1.7


def _on(c, r, lon, lat, k=1.0):
    """Point on an ellipsoid (centre c, radii r); lon 0 faces the front (-Y), lat is up."""
    return (c[0] + r[0] * k * math.cos(lat) * math.sin(lon), c[1] - r[1] * k * math.cos(lat) * math.cos(lon), c[2] + r[2] * k * math.sin(lat))


def _vein(m, parent, c, r, path, w=0.075, side=1):
    tube(m, [_on(c, r, side * lo, la, 0.99) for lo, la in path], [w] * (len(path) - 1) + [w * 0.4], parent=parent, res=2, segs=8)


def build(root, p):
    walk = p.get('walk'); pitch = p.get('pitch', 0.0); drop = p.get('drop', 0.0); shift = p.get('shift', 0.0)
    hp = p.get('head', 0.0); roll = p.get('roll', 0.0); yaw = p.get('yaw', 0.0); jaw = p.get('jaw', 0.25); dz = p.get('dazed', 0.0)
    front = p.get('front', (0, 0, 0)); hind = p.get('hind', (0, 0, 0)); br = p.get('bristle', 0.0)
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    bob = abs(math.sin(ph)) * 0.12 * amp
    slag = mat(SLAG, 0.7, tex=0.9); slag_d = mat(SLAG_D, 0.75, tex=0.9); spk = mat(SPIKE, 0.45, spec=0.7, tex=0.4, ground=0.0)
    bone = mat(BONE, 0.4); lava = glow(LAVA, 2.2); lava_s = glow('#ff7a2a', 1.6, base='#a8401c')
    eye = glow('#ffa030', 1.3 if dz else 5)

    g = node('g', root, (0, 0.24, 0), scale=S)
    bloc = (0, shift, BODY_Z - drop + bob); brot = (pitch + math.sin(ph * 2) * 0.03 * amp, 0, 0)
    body = node('body', g, bloc, brot)
    M = Matrix.Translation(bloc) @ Euler(brot).to_matrix().to_4x4()

    # barrel chest, waist and haunches
    cc, cr = (0, -0.7, 0.14), (1.0, 1.0, 0.98)
    mc, mr = (0, 0.3, 0.02), (0.68, 0.92, 0.64)
    hc, hr = (0, 1.0, 0.0), (0.8, 0.8, 0.76)
    ball(slag, cr, parent=body, loc=cc); ball(slag_d, mr, parent=body, loc=mc); ball(slag, hr, parent=body, loc=hc)
    for side in (-1, 1):
        ball(slag_d, (0.4, 0.56, 0.62), parent=body, loc=(side * 0.7, -0.82, 0.2), segs=10, smooth=False)   # shoulder slab
        ball(slag_d, (0.38, 0.5, 0.56), parent=body, loc=(side * 0.56, 1.08, 0.02), segs=10, smooth=False)   # hip slab
        _vein(lava, body, cc, cr, [(0.55, 0.8), (0.95, 0.62), (0.7, 0.3), (1.2, 0.12), (0.9, -0.3)], side=side)
        _vein(lava, body, mc, mr, [(1.35, 0.75), (1.75, 0.45), (1.4, 0.15), (1.8, -0.2)], side=side)
        _vein(lava, body, hc, hr, [(2.6, 0.85), (2.75, 0.5), (2.45, 0.25), (2.8, -0.05)], side=side)
    # molten seam along the spine with spikes erupting from it
    tube(lava, [(0, -1.3, 0.9), (0, -0.7, 1.1), (0, 0.0, 0.72), (0, 0.6, 0.68), (0, 1.1, 0.74), (0, 1.55, 0.5)], 0.1, parent=body, segs=8)
    for y, z, h, r in [(-0.95, 1.05, 0.85, 0.24), (-0.3, 0.98, 1.15, 0.3), (0.45, 0.66, 0.95, 0.26), (1.1, 0.7, 0.62, 0.2)]:
        h *= 1 + br * 0.25
        spike(spk, (0, y, z - 0.1), (0, y + h * (0.42 - br * 0.3), z + h), r, parent=body, bend=(0, -0.08, 0.1))
    for side in (-1, 1):
        spike(spk, (side * 0.8, -0.85, 0.6), (side * (1.45 + br * 0.1), -0.5, 1.35 + br * 0.15), 0.24, parent=body, bend=(side * 0.12, 0, 0.1))
        spike(spk, (side * 0.6, 1.1, 0.42), (side * 1.02, 1.45, 0.9), 0.15, parent=body, bend=(side * 0.08, 0, 0.06))
    # stub tail with a hot tip
    tube(slag_d, [(0, 1.55, 0.1), (0, 2.0, 0.28), (0, 2.25, 0.7)], [0.26, 0.2, 0.13], parent=body)
    spike(spk, (0, 2.25, 0.68), (0, 2.2, 1.2), 0.16, parent=body)
    anchor('back', body, (0, -0.2, 1.1))

    # legs: hips ride the body, paws stay planted
    def leg(hip, foot, L, thick, hindleg):
        h = M @ Vector(hip); f = Vector(foot); a = f + Vector((0, 0.12, 0.22))
        v = a - h; d = v.length
        L = max(L, d * 1.02)
        k = (h + a) / 2 + Vector((0, -v.z, v.y)).normalized() * math.sqrt((L / 2) ** 2 - (d / 2) ** 2)
        limb(slag_d, tuple(h), tuple(k), thick, thick * 0.8, parent=g)
        limb(slag_d, tuple(k), tuple(a), thick * 0.8, thick * 0.62, parent=g)
        ball(slag, thick * 0.85, parent=g, loc=tuple(k), segs=10, smooth=False)
        ball(slag, (0.3, 0.4, 0.22), parent=g, loc=(f.x, f.y - 0.08, f.z + 0.2))
        for c in (-1, 0, 1):
            spike(bone, (f.x + c * 0.15, f.y - 0.36, f.z + 0.16), (f.x + c * 0.2, f.y - 0.62, f.z + 0.04), 0.07, parent=g)

    for side in (-1, 1):
        for hindleg in (0, 1):
            o = ph + (0 if (side < 0) == bool(hindleg) else math.pi)
            sy = -math.sin(o) * 0.42 * amp; sz = max(0.0, math.cos(o)) * 0.32 * amp
            if hindleg:
                leg((side * 0.56, 1.1, -0.22), (side * (0.66 + hind[2]), 1.3 + shift + hind[0] + sy, hind[1] + sz), 1.7, 0.31, 1)
            else:
                leg((side * 0.66, -0.85, -0.25), (side * (0.76 + front[2]), -0.9 + shift + front[0] + sy, front[1] + sz), 1.55, 0.33, 0)

    # neck and head
    hn = (0, -1.48, 0.72)
    limb(slag_d, (0, -0.95, 0.4), hn, 0.7, 0.58, parent=body)
    head = node('head', body, hn, (hp - pitch + math.sin(ph * 2 + 1) * 0.05 * amp, roll, yaw), scale=1.22)
    ball(slag, (0.58, 0.6, 0.52), parent=head, loc=(0, -0.1, 0.02))
    ball(slag_d, (0.4, 0.58, 0.28), parent=head, loc=(0, -0.62, -0.02))                      # snout
    ball(spk, (0.16, 0.12, 0.12), parent=head, loc=(0, -1.16, 0.04))                         # nose
    ball(slag_d, (0.62, 0.2, 0.16), parent=head, loc=(0, -0.52, 0.3), rot=(0.25, 0, 0))      # brow
    _vein(lava, head, (0, -0.1, 0.02), (0.58, 0.6, 0.52), [(0.2, 1.1), (-0.15, 0.85), (0.1, 0.62)], w=0.05)
    for side in (-1, 1):
        ball(eye, (0.11, 0.09, 0.1), parent=head, loc=(side * 0.34, -0.62, 0.17))
        if dz: ball(slag_d, (0.16, 0.12, 0.1), parent=head, loc=(side * 0.34, -0.6, 0.25))    # drooping lid
        spike(spk, (side * 0.38, 0.05, 0.3), (side * 0.66, 0.6, 0.86), 0.2, parent=head, bend=(side * 0.05, 0, 0.1))   # ear
        for k in range(3):
            spike(bone, (side * (0.3 - k * 0.05), -0.55 - k * 0.22, -0.2), (side * (0.3 - k * 0.05), -0.57 - k * 0.22, -0.42 if k else -0.5), 0.07, parent=head)
    anchor('eye', head, (0, -0.72, 0.17))
    ball(lava_s, (0.28, 0.42, 0.12), parent=head, loc=(0, -0.55, -0.26 - jaw * 0.06))        # throat glow
    jn = node('jaw', head, (0, -0.12, -0.3), (jaw * 0.6, 0, 0))
    ball(slag, (0.38, 0.56, 0.15), parent=jn, loc=(0, -0.5, -0.05))
    for side in (-1, 1):
        spike(bone, (side * 0.27, -0.88, 0.02), (side * 0.29, -0.92, 0.36), 0.085, parent=jn)
        spike(bone, (side * 0.3, -0.55, 0.04), (side * 0.3, -0.55, 0.22), 0.06, parent=jn)
    if dz:
        tube(mat('#d8506a', 0.5), [(0.1, -0.7, 0.08), (0.2, -1.1, 0.06), (0.28, -1.3, -0.15)], [0.13, 0.13, 0.09], parent=jn, flat=0.45)
    anchor('mouth', head, (0, -0.85, -0.3))
