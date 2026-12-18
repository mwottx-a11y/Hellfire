"""Ash Wisp, chibi style (see STYLE.md): a round little floating skull, nearly all cranium, with big glowing amber
eyes in its sockets, a heart-shaped nose hole, blushing cheekbones, a glowing crack on its crown, a snappy toothy
jaw and a stub of spine trailing below like a tail. It kites and spits fire.

Frames
  idle    hovering, jaw nearly shut in a toothy grin. Used for idle / kiting / recover.
  windup  reared back with the jaw dropped and fire welling in the throat, eyes flared ("about to spit").
  attack  head snapped forwards and down, jaw at full gape: the spit. The game spawns the fire bolt at 'mouth'.
  hit     (new) wince: >_< eyes glowing in the sockets, knocked back, jaw rattled loose.

Anchors
  flame   centre of the skull: base point for the live flame that wreathes it (draw the flame BEHIND the sprite).
  eye     between the two eyes: charge glow during windup.
  mouth   inside the open jaw: muzzle point for the fire bolt.

It does not walk (WALK is empty): the model already floats (skull centre about 23 px above the feet point) and the
game adds the sine bob itself. Keep live in the game: the flame wreath, the charge glow and the bolt muzzle flash.
"""
import math
from lib import *

SPEC = dict(id='wisp', span=50, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict()),
          ('windup', dict(jaw=0.55, tilt=-0.45, back=0.35, flare=1.0, fire=0.4, face='flare')),
          ('attack', dict(jaw=1.0, tilt=-0.1, back=-0.5, flare=0.5, fire=1.0, face='spit')),
          ('hit', dict(jaw=0.3, tilt=-0.35, back=0.4, hit=1.0, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = []

BONE = '#fff0dc'; BONE_D = '#e0c0a8'; CHAR = '#6a4438'; SOCKET = '#3a1410'; AMBER = '#ffb347'; AMBER_L = '#fff2a8'
SKULL_Z = 2.65
CRAN_C, CRAN_R = (0, 0.06, 0.22), (1.12, 1.02, 1.04)


def _nose(cx, cz, s):
    t = np.linspace(0, math.tau, 40, endpoint=False)          # an upside-down heart
    return np.stack([cx + s * np.sin(t) ** 3, cz - s * (13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)) / 16], -1)


def build(root, p):
    jaw = p.get('jaw', 0.12); tilt = p.get('tilt', 0.0); back = p.get('back', 0.0); flare = p.get('flare', 0.0)
    fire = p.get('fire', 0.0); hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    bone = mat(BONE, 0.45, spec=0.35, tex=0.15, ground=0); bone_d = mat(BONE_D, 0.5, tex=0.2, ground=0)
    char = mat(CHAR, 0.7, tex=0.3, ground=0)
    ember = glow(AMBER, 2.0 + fire * 1.2, base='#ff8a2a'); hot = glow(AMBER_L, 3.0)

    sq = (1 + 0.08 * hit, 1 + 0.08 * hit, 1 - 0.12 * hit)
    skull = node('skull', root, (0, back, SKULL_Z - abs(back) * 0.15), (tilt, 0, hit * 0.15), sq)
    anchor('flame', skull, (0, 0.1, 0.1))

    ball(bone, CRAN_R, parent=skull, loc=CRAN_C, segs=36)
    for side in (-1, 1):                                                    # round cheekbones
        ball(bone, (0.3, 0.3, 0.24), parent=skull, loc=(side * 0.66, -0.55, -0.38))
    f = Face(skull, CRAN_C, CRAN_R)
    # the eyes: amber lights in dark sockets
    for side in (-1, 1):
        x = side * 0.42
        f.shape(ellipse(x, -0.14, 0.37 + flare * 0.02, 0.4 + flare * 0.03, rot=side * 0.15), flat(SOCKET, 0.8, spec=0.0), 'socket')
    if mood == 'hit':
        f.ink = glow(AMBER, 3.0)
        for side in (-1, 1):
            f.closed(side * 0.42, -0.14, 0.2, 0.22, '>' if side < 0 else '<', width=0.09)
        f.ink = flat('#2a1430', 0.7, spec=0.05)
    else:
        lid, tilt_e, look, size = dict(idle=(0.12, 0.3, (0, 0), 0.7), flare=(0.0, 0.1, (0, 0.3), 0.8), spit=(0.25, 0.55, (0, -0.4), 0.66))[mood]
        for side in (-1, 1):
            f.eye(side * 0.42, -0.14, 0.31, 0.34, iris=AMBER, iris2=AMBER_L, glowing=0.55 + flare * 0.5, pupil='#4a1404', sclera=SOCKET, shade=None,
                  lid=lid, tilt=tilt_e, look=look, iris_size=size, pupil_size=0.42 - flare * 0.12, lash=0.0)
    for side in (-1, 1):                                                    # a mean little bony brow
        ang = dict(idle=0.35, flare=0.1, spit=0.6, hit=-0.3)[mood]
        f.brow(side * 0.42, 0.33, 0.2, ang, 0.1, '#c8a08c', arch=0.1)
    f.shape(_nose(0, -0.46, 0.1), flat(SOCKET, 0.8, spec=0.0), 'nose')
    f.blush(-0.72, -0.5, 0.16, 0.08, color='#ff9a7a'); f.blush(0.72, -0.5, 0.16, 0.08, color='#ff9a7a')
    # a glowing crack on the crown
    f.stroke([(0.62, 0.86), (0.42, 0.7), (0.5, 0.56), (0.3, 0.44)], 0.08, glow(AMBER, 2.4), 'crack', taper=(1.0, 1.0, 0.8, 0.3))
    anchor('eye', skull, tuple(f.at(0, -0.14, 0.05)))

    # upper jaw with a row of teeth, fire in the throat behind it
    ball(bone, (0.56, 0.42, 0.3), parent=skull, loc=(0, -0.55, -0.6))
    for k in range(5):
        a = (k - 2) * 0.38
        ball(bone, (0.11, 0.08, 0.14), parent=skull, loc=(math.sin(a) * 0.46, -0.58 - math.cos(a) * 0.36, -0.86))
    ball(ember, (0.36, 0.3, 0.16 + jaw * 0.22), parent=skull, loc=(0, -0.45 - fire * 0.15, -0.9 - jaw * 0.2))
    if fire > 0.5:
        ball(hot, (0.2, 0.15, 0.14), parent=skull, loc=(0, -0.72, -1.05 - jaw * 0.12))
    anchor('mouth', skull, (0, -0.85, -0.98 - jaw * 0.3))
    # lower jaw, hinged behind the cheeks
    jn = node('jaw', skull, (0, 0.05 - jaw * 0.15, -0.62 - jaw * 0.1), (jaw * 0.6, 0, 0))
    tube(bone, [(-0.72, 0.0, 0.08), (-0.66, -0.36, -0.26), (-0.36, -0.8, -0.38), (0, -0.92, -0.4), (0.36, -0.8, -0.38), (0.66, -0.36, -0.26), (0.72, 0.0, 0.08)],
         [0.13, 0.16, 0.17, 0.19, 0.17, 0.16, 0.13], parent=jn)
    for k in range(4):
        a = (k - 1.5) * 0.36
        ball(bone, (0.1, 0.08, 0.12), parent=jn, loc=(math.sin(a) * 0.48, -0.52 - math.cos(a) * 0.34, -0.22))

    # a little spine trailing below like a tail
    sp = [(0, 0.45 + back * 0.6, SKULL_Z - 0.92)]
    for i in range(1, 4):
        sp.append((math.sin(i * 1.3) * 0.08, sp[0][1] + i * 0.08 + i * i * 0.05 - back * 0.25 * i + hit * 0.1 * i, SKULL_Z - 0.92 - i * 0.33))
    tube(char, sp, [0.13, 0.11, 0.08, 0.04], parent=root)
    for i, q in enumerate(sp[:3]):
        r = 0.25 - i * 0.05
        ball(bone_d, (r, r, r * 0.62), parent=root, loc=q, rot=(-0.3 - i * 0.12, 0, 0))
