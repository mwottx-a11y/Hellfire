"""Cinder rat, chibi style (see STYLE.md): a plump little rat critter. A pear-shaped body, a big round head with huge
round ears, bead eyes, a pointy snout with a pink nose and whiskers, tiny pink paws and a long tail curling up at the
end. Back: a scorched patch with a singed tuft on its back (it lives near the cinders).
Light, neutral grey-brown: the game tints it per realm. Tiny (r 6): shapes kept bold and simple.

Frames
  idle       standing, nose up, sniffing.
  walk0-3    scurry: quick little steps, body bobbing, tail swishing.
  hit        wince: >_< eyes, squashed, hopping back.

Anchors
  eye     between the eyes.

SPEC sets target_z so the feet point sits about 72% down the cell (not the usual 85%): read ax/ay from the meta.
"""
import math
from lib import *

SPAN = 34
SPEC = dict(id='rat', span=SPAN, density=2.2, target_z=0.22 * SPAN / 10 / math.cos(math.radians(30)), look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('hit', dict(hit=1.0, face='hit'))]

STATES = {'idle': 'idle'}
WALK = [f'walk{i}' for i in range(4)]

FUR = '#d2c6ba'; BELLY = '#efe8e0'; PINK = '#f2c2bc'; SCORCH = '#8e8078'; EYE = '#2a2028'
BODY_C, BODY_R = (0, 0.12, 0.42), (0.4, 0.5, 0.36)
HEAD_C, HEAD_R = (0, -0.42, 0.62), (0.36, 0.32, 0.33)


class _Top(Face):
    """Decals on the top of an ellipsoid, seen from above: face x = right, face z = towards the back (+Y)."""
    def at(self, x, z, d=0.0):
        rx, ry, rz = self.r
        q = (x / rx) ** 2 + (z / ry) ** 2
        if q > 0.985:
            k = math.sqrt(0.985 / q); x, z = x * k, z * k; q = 0.985
        h = rz * math.sqrt(1 - q)
        n = np.array([x / rx ** 2, z / ry ** 2, h / rz ** 2]); n /= np.linalg.norm(n)
        return self.c + np.array([x, z, h]) + n * d


def build(root, p):
    walk = p.get('walk'); hit = p.get('hit', 0.0); mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    bob = abs(math.sin(ph * 2)) * 0.05 * amp
    fur = mat(FUR, 0.6, sheen=0.4, tex=0.1, ground=0.1); belly = mat(BELLY, 0.6, sheen=0.3, tex=0.05, ground=0)
    pink = mat(PINK, 0.45, spec=0.4, tex=0, ground=0)

    g = node('g', root, (0, hit * 0.08, hit * 0.1), (0, 0, 0), (1 + 0.1 * hit, 1 + 0.1 * hit, 1 - 0.14 * hit))
    body = node('body', g, (0, 0, bob), (-hit * 0.15 + 0.04 * amp, math.sin(ph) * 0.06 * amp, 0))

    # four tiny pink paws (diagonal pairs)
    for fb, by in ((0, -0.18), (1, 0.38)):
        for side in (-1, 1):
            o = ph + (0 if (side < 0) == (fb == 0) else math.pi)
            s = math.sin(o) * amp
            px, py, pz = side * 0.24, by - s * 0.14, 0.06 + max(0.0, math.cos(o)) * 0.08 * amp + hit * 0.05
            limb(fur, (side * 0.2, by * 0.9, 0.3 + bob), (px, py, pz + 0.04), 0.09, 0.07, parent=g)
            ball(pink, (0.08, 0.11, 0.06), parent=g, loc=(px, py - 0.03, pz))

    ball(fur, BODY_R, parent=body, loc=BODY_C, segs=28, subsurf=1)
    ball(belly, (0.3, 0.36, 0.2), parent=body, loc=(0, 0.0, 0.26), subsurf=1)
    # back detail: a scorched patch with a singed tuft
    top = _Top(body, BODY_C, BODY_R)
    top.shape(np.array([(0.13 * math.cos(t) * (1 + 0.25 * math.sin(3 * t)), 0.12 + 0.16 * math.sin(t) * (1 + 0.2 * math.cos(4 * t))) for t in np.linspace(0, math.tau, 30, endpoint=False)]),
              flat(SCORCH, 0.8, spec=0.05), 'scorch')
    for k in (-1, 0, 1):
        b = Vector(top.at(k * 0.05, 0.1, -0.01))
        spike(mat(SCORCH, 0.7, tex=0, ground=0), tuple(b), tuple(b + Vector((k * 0.06, 0.04, 0.16 - abs(k) * 0.04))), 0.04, parent=body)
    # a long tail curling up at the end
    sw = math.sin(ph * 2 + 0.5) * 0.12 * amp + hit * 0.1
    tail = [(0, 0.58, 0.32), (sw * 0.3 + 0.04, 0.86, 0.16), (sw + 0.16, 1.08, 0.14), (sw + 0.36, 1.16, 0.22), (sw * 0.8 + 0.46, 1.06, 0.34), (sw * 0.6 + 0.38, 0.94, 0.38)]
    tube(pink, tail, [0.075, 0.065, 0.055, 0.045, 0.04, 0.035], parent=body, segs=8)

    # the big head
    head = node('head', body, HEAD_C, (-0.12 * (1 - amp) + hit * 0.15 + math.sin(ph * 2) * 0.05 * amp, 0, hit * 0.12))
    ball(fur, HEAD_R, parent=head, segs=28, subsurf=1)
    spike(fur, (0, -0.18, -0.05), (0, -0.54, -0.1), 0.2, parent=head, bend=(0, 0, 0.02))           # the snout
    ball(pink, (0.07, 0.06, 0.06), parent=head, loc=(0, -0.53, -0.08))
    for side in (-1, 1):                                                                       # big round ears
        ear = node('ear', head, (side * 0.26, 0.02, 0.24), (0.15 - hit * 0.4, side * 0.4, side * 0.25))
        ball(fur, (0.24, 0.05, 0.24), parent=ear, loc=(0, 0, 0.16), subsurf=1)
        ball(pink, (0.16, 0.03, 0.16), parent=ear, loc=(0, -0.03, 0.16))
        for k in (-1, 1):                                                                      # whiskers
            w0 = Vector((side * 0.12, -0.42, -0.06 + 0.03 * k))
            limb(mat('#f6f0ea', 0.5, tex=0, ground=0), tuple(w0), tuple(w0 + Vector((side * 0.3, 0.06, 0.06 * k))), 0.012, 0.008, parent=head)

    f = Face(head, (0, 0, 0), HEAD_R)
    for side in (-1, 1):
        x = side * 0.15
        if mood == 'hit':
            f.closed(x, 0.06, 0.08, 0.09, '>' if side < 0 else '<', width=0.045)
        else:
            f.shape(ellipse(x, 0.05, 0.085, 0.11), f.ink, 'eye_ink')
            f.shape(ellipse(x, 0.05, 0.07, 0.095), flat(EYE, 0.4, spec=0.3), 'eye')
            f.shape(ellipse(x - 0.025, 0.09, 0.03, 0.035), glow('#ffffff', 4.0), 'shine')
    f.blush(-0.22, -0.1, 0.06, 0.035, color='#ffb4b0'); f.blush(0.22, -0.1, 0.06, 0.035, color='#ffb4b0')
    anchor('eye', head, tuple(f.at(0, 0.05, 0.05)))
