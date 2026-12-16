"""Ash Wisp: a floating, fire-filled skull with a snapping jaw and a stub of charred spine. It kites and spits fire.

Frames
  idle    hovering, jaw nearly shut in a clenched grin, small ember eyes. Used for idle / kiting / recover.
  windup  reared back with the jaw dropped wide and fire welling up in the throat, eyes flared ("about to spit").
  attack  head snapped forwards and down, jaw at full gape: the spit. The game spawns the fire bolt at 'mouth'.

Anchors
  flame   centre of the skull: base point for the live flame that wreathes it (draw the flame BEHIND the sprite).
  eye     between the two eyes: charge glow during windup.
  mouth   inside the open jaw: muzzle point for the fire bolt.

It does not walk (WALK is empty): the model already floats (skull centre about 23 px above the feet point) and the
game adds the sine bob itself. Keep live in the game: the flame wreath, the additive charge glow that swells during
windup, and the bolt muzzle flash. Everything solid (skull, jaw, teeth, spine, the baked glow in the sockets, the
forehead crack and the throat) is in the sprite.
"""
import math
from lib import *

SPEC = dict(id='wisp', span=50, density=2.2, scene=dict(rim='#ffc890', rim_strength=3.4))

FRAMES = [('idle', dict()),
          ('windup', dict(jaw=0.42, tilt=-0.5, back=0.35, flare=1.0, fire=0.3)),
          ('attack', dict(jaw=1.0, tilt=-0.16, back=-0.5, flare=0.4, fire=1.0))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = []

BONE = '#e6dcc6'; BONE_D = '#b8a888'; CHAR = '#5a4238'; SOCKET = '#2a0e08'
SKULL_Z = 2.7


def _on(c, r, lon, lat, k=1.0):
    """Point on an ellipsoid (centre c, radii r); lon 0 faces the front (-Y), lat is up."""
    return (c[0] + r[0] * k * math.cos(lat) * math.sin(lon), c[1] - r[1] * k * math.cos(lat) * math.cos(lon), c[2] + r[2] * k * math.sin(lat))


def build(root, p):
    jaw = p.get('jaw', 0.08); tilt = p.get('tilt', 0.0); back = p.get('back', 0.0)
    flare = p.get('flare', 0.0); fire = p.get('fire', 0.0)
    bone = mat(BONE, 0.5, tex=0.6, ground=0.0); bone_d = mat(BONE_D, 0.6, ground=0.0); char = mat(CHAR, 0.8, ground=0.0)
    socket = mat(SOCKET, 0.9, spec=0.0, tex=0, ground=0, emit='#ff4a10', estr=0.16)
    eye = glow('#ffe9a0', 5)
    ember = glow('#ff7a1a', 1.6 + fire * 0.9, base='#a8401c')

    skull = node('skull', root, (0, back, SKULL_Z - abs(back) * 0.15), (tilt, 0, 0))
    anchor('flame', skull, (0, 0.1, 0.1))
    anchor('eye', skull, (0, -1.05, 0.02))

    # cranium, hollowed at the sockets so the fire inside shows through, with a broken crown where the flame vents
    cc, cr = (0, 0.14, 0.22), (1.08, 1.14, 1.0)
    cran = ball(bone, cr, parent=skull, loc=cc, segs=32)
    for side in (-1, 1):
        cut(cran, ball(None, (0.43, 0.5, 0.38), parent=skull, loc=(side * 0.47, -0.9, -0.02), rot=(0, -side * 0.38, 0)))
    cut(cran, ball(None, (0.5, 0.55, 0.4), parent=skull, loc=(0.18, 0.62, 1.08), rot=(0.5, 0.3, 0.4), segs=6))
    ball(socket, (cr[0] * 0.95, cr[1] * 0.95, cr[2] * 0.95), parent=skull, loc=cc)
    ball(ember, (0.4, 0.42, 0.3), parent=skull, loc=(0.16, 0.5, 0.8))
    for side in (-1, 1):
        s = 0.1 + flare * 0.07
        ball(eye, (s, 0.07, s * 1.15), parent=skull, loc=(side * 0.45, -0.86, -0.02))
        # heavy angry brow and cheekbone
        tube(bone, [_on(cc, cr, side * lo, la, 1.0) for lo, la in [(0.04, 0.12), (0.42, 0.34), (0.95, 0.3)]], [0.13, 0.17, 0.08], parent=skull)
        ball(bone_d, (0.16, 0.34, 0.2), parent=skull, loc=(side * 0.8, -0.5, -0.38))
    # upper jaw with the nose hole and a row of teeth
    ball(bone, (0.62, 0.5, 0.42), parent=skull, loc=(0, -0.62, -0.56))
    for side in (-1, 1):
        ball(socket, (0.09, 0.06, 0.17), parent=skull, loc=(side * 0.075, -1.09, -0.42), rot=(0, side * 0.35, 0))
    for k in range(5):
        a = (k - 2) * 0.4
        box(bone, (0.2, 0.14, 0.3 if k in (0, 4) else 0.22), parent=skull, loc=(math.sin(a) * 0.52, -0.62 - math.cos(a) * 0.42, -0.98), rot=(0, 0, -a), bevel=0.035)
    # glowing crack running from the broken crown down the forehead
    crk = [_on(cc, cr, lo, la, 1.0) for lo, la in [(0.9, 1.2), (0.42, 1.0), (0.3, 0.82), (0.5, 0.7), (0.36, 0.52)]]
    tube(glow('#ff6a1a', 1.8), crk, [0.06, 0.06, 0.06, 0.05, 0.02], parent=skull, res=2)
    # fire in the throat
    ball(ember, (0.4, 0.36 + fire * 0.08, 0.2 + jaw * 0.25), parent=skull, loc=(0, -0.42 - fire * 0.2, -1.0 - jaw * 0.16))
    anchor('mouth', skull, (0, -0.95, -1.05 - jaw * 0.3))

    # lower jaw, hinged behind the cheekbones
    jn = node('jaw', skull, (0, 0.1 - jaw * 0.22, -0.5 - jaw * 0.12), (jaw * 0.62, 0, 0))
    tube(bone, [(-0.84, 0.0, 0.08), (-0.76, -0.4, -0.4), (-0.42, -0.94, -0.6), (0, -1.1, -0.64), (0.42, -0.94, -0.6), (0.76, -0.4, -0.4), (0.84, 0.0, 0.08)],
         [0.13, 0.17, 0.17, 0.2, 0.17, 0.17, 0.13], parent=jn)
    for k in range(5):
        a = (k - 2) * 0.34
        box(bone, (0.15, 0.12, 0.22), parent=jn, loc=(math.sin(a) * 0.5, -0.6 - math.cos(a) * 0.4, -0.44), rot=(0, 0, -a), bevel=0.03)

    # charred stub of spine trailing below and behind
    sp = [(0, 0.5 + back * 0.6, SKULL_Z - 0.95)]
    for i in range(1, 4):
        sp.append((0, sp[0][1] + i * 0.06 + i * i * 0.04 - back * 0.25 * i, SKULL_Z - 0.95 - i * 0.36))
    tube(char, sp, [0.14, 0.12, 0.09, 0.04], parent=root)
    for i, q in enumerate(sp[:3]):
        r = 0.27 - i * 0.055
        ball(bone_d if i < 2 else char, (r, r, r * 0.62), parent=root, loc=q, rot=(-0.3 - i * 0.12, 0, 0))
