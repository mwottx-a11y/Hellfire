"""Cinderling: a small horned imp with a glowing belly."""
import math
from lib import *

SPEC = dict(id='imp', span=58, density=2.2)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(crouch=1.0, arms=-0.6)), ('attack', dict(lunge=1.0, arms=1.0))]

SKIN = '#6a2a26'; SKIN_D = '#3a1614'; BONE = '#e8dcc8'


def build(root, p):
    walk = p.get('walk'); crouch = p.get('crouch', 0.0); lunge = p.get('lunge', 0.0); arms = p.get('arms', 0.0)
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    hop = abs(math.sin(ph)) * 0.35 * amp
    skin = mat(SKIN, 0.55); dark = mat(SKIN_D, 0.6); bone = mat(BONE, 0.4)
    eye = glow('#ffb03a', 5)

    for side in (-1, 1):
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        ball(dark, (0.26, 0.4, 0.2), parent=root, loc=(side * 0.42, -s * 0.4 - 0.1 + lunge * 0.3 * side, 0.2 + max(0, s) * 0.2))

    body = node('body', root, (0, -lunge * 0.15, hop - crouch * 0.3), (lunge * 0.4 + crouch * 0.15, 0, 0))
    ball(skin, (0.85, 0.8, 0.8 - crouch * 0.08), parent=body, loc=(0, 0, 0.95))
    ball(glow('#ff7a2a', 1.6, base='#a8401c'), (0.5, 0.3, 0.45), parent=body, loc=(0, -0.58, 0.9))
    # tail
    w = math.sin(ph * 2) * 0.25
    tube(dark, [(0, 0.6, 0.7), (w, 1.25, 0.75), (w * 1.6, 1.6, 1.3), (w, 1.5, 1.8)], [0.16, 0.12, 0.09, 0.05], parent=body)
    spike(bone, (w, 1.5, 1.8), (w * 0.6, 1.3, 2.2), 0.14, parent=body)
    # arms with claws
    for side in (-1, 1):
        sw = math.sin(ph + (math.pi if side < 0 else 0)) * 0.3 * amp
        hand = (side * (0.95 - arms * 0.25), -0.35 - arms * 0.95 + sw, 0.85 + arms * 0.25)
        limb(dark, (side * 0.7, -0.1, 1.2), hand, 0.17, 0.14, parent=body)
        for k in (-1, 0, 1):
            spike(bone, hand, (hand[0] + k * 0.12, hand[1] - 0.32, hand[2] - 0.08 + abs(k) * 0.03), 0.07, parent=body)

    head = node('head', body, (0, -0.22, 2.0), (-lunge * 0.35 - crouch * 0.1, 0, 0))
    ball(mat('#5a2422', 0.55), (0.88, 0.8, 0.76), parent=head)
    for side in (-1, 1):
        spike(bone, (side * 0.45, 0.05, 0.55), (side * 0.8, 0.1, 1.45), 0.2, parent=head, bend=(side * 0.22, 0, 0.05))
        ball(eye, (0.17, 0.1, 0.21), parent=head, loc=(side * 0.33, -0.7, 0.08), rot=(0, side * 0.35, 0))
        tube(dark, [(side * 0.72, 0, 0.1), (side * 1.15, 0.05, 0.3), (side * 1.35, 0.1, 0.62)], [0.16, 0.13, 0.03], parent=head, flat=0.4)   # ear
    # snout and jagged grin
    ball(mat('#4a1c1a', 0.55), (0.42, 0.3, 0.26), parent=head, loc=(0, -0.66, -0.3))
    for k in range(-2, 3):
        spike(bone, (k * 0.13, -0.86, -0.36), (k * 0.13, -0.9, -0.52), 0.06, parent=head)

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'idle'}
WALK = [f'walk{i}' for i in range(4)]
