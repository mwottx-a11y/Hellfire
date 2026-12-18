"""Gorvak, Warden of the Vaults, chibi style (see STYLE.md): a big burly iron jailer. A huge round helm with an open
fiery crown and a barred face-grille, through which two magma eyes and a fiery toothy grin glow; a barrel body with
a furnace belly, spiked round pauldrons, stubby legs, big fists, a jangling ring of oversized keys at his belt and a
spiked flail on a short chain in his right hand.

Frames
  idle      standing guard, flail hanging at his right side, scowling over a fanged grin. Also used for 'recover'.
  walk0-3   heavy stompy walk, flail swaying. Suggested speed: one full cycle per 1.25 s.
  windup    reared up: left fist shaken high, flail cocked back over the right shoulder, head thrown back, shouting.
            Shared by all four attacks (leap, spin, charge, eruptions).
  leap      airborne tuck for the leap slam: knees drawn up, body pitched forward, flail streaming behind. The game
            lifts the sprite by e.z; the feet are already off the ground in this frame.
  spin      the flail spin: braced wide and leaning back, flail flung straight out in front, a wide fanged grin under a scowl.
            The game rotates the sprite's facing through the directions so the whole warden whirls.
  charge    the bull charge: bent low, helm and left pauldron leading, legs at full stride, flail trailing behind.
  dazed     crashed into a wall: knees buckled, slumped to one side, swirly eyes, arms and flail dangling.
  roar      the phase-two enrage: legs planted, arms flung wide, head back, mouth wide, furnace blazing white-hot.
  hit       (new) wince: >_< eyes, squashed, rocked back.

Anchors
  flame   the open crown of the helm: base of the live helm flame.
  helm    centre of the helm.
  eye     between the eyes.
  core    mouth of the furnace belly: the pulsing glow.
  hand    the right fist that holds the flail.
  flail   centre of the spiked ball.
  handL   the free left fist.

Keep live in the game: the helm flame, the furnace glow on 'core', a soft glow on 'flail', slash arcs / bullet rings /
telegraphs, the leap shadow, charge lava trail, the dazed wobble, and the roar's ring, embers and screen flash.
"""
import math
from lib import *

SPEC = dict(id='gorvak', span=154, density=1.7, look='toon', samples=40, toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [
    ('windup', dict(pitch=-0.18, squat=0.3, head=-0.3, handL=(-1.45, -0.55, 4.3), handR=(1.7, 0.3, 4.0), ball=(1.8, 1.3, 3.3), face='shout')),
    ('leap', dict(pitch=0.3, squat=0.3, head=-0.25, handL=(-1.75, -1.0, 2.5), handR=(1.65, 0.6, 3.7), ball=(1.2, 1.75, 3.1),
                  feet=((-0.1, -0.45, 0.7), (0.1, 0.35, 0.55)), face='leap')),
    ('spin', dict(pitch=-0.22, squat=0.45, twist=-0.3, head=0.1, handL=(-1.85, 0.15, 1.9), handR=(0.95, -1.35, 2.75), ball=(0.3, -2.15, 2.65), taut=1.0,
                  feet=((-0.3, -0.15, 0), (0.3, 0.25, 0)), face='grin')),
    ('charge', dict(pitch=0.55, squat=0.35, twist=0.3, head=-0.45, handL=(-1.35, -1.05, 2.0), handR=(1.7, 0.65, 2.3), ball=(1.15, 1.85, 1.8), taut=1.0,
                    feet=((0.0, -0.45, 0), (0.0, 0.65, 0.25)), face='charge')),
    ('dazed', dict(pitch=0.28, roll=0.18, squat=0.65, head=0.45, hroll=0.35, handL=(-1.95, -0.45, 1.2), handR=(1.65, -0.7, 1.9), ball=(1.75, -0.75, 0.75),
                   feet=((-0.25, 0.1, 0), (0.25, -0.15, 0)), face='dazed')),
    ('roar', dict(pitch=-0.26, squat=0.4, head=-0.55, hot=1.0, handL=(-2.05, -0.5, 2.6), handR=(1.9, -0.35, 3.4), ball=(1.95, -0.4, 2.3), face='roar')),
    ('hit', dict(pitch=-0.2, head=-0.2, hit=1.0, handL=(-2.15, 0.1, 2.1), handR=(2.0, 0.1, 2.1), ball=(2.0, 0.45, 1.2), face='hit')),
]

STATES = {'idle': 'idle', 'windup': 'windup', 'leap': 'leap', 'recover': 'idle', 'spin': 'spin', 'charge': 'charge', 'dazed': 'dazed', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

IRON = '#7a7ca8'; IRON_D = '#4a4a78'; STEEL = '#e0dcf4'; LEG = '#3e3a64'; LEATHER = '#9a5a3a'; GOLD = '#ffd060'; MAGMA = '#ff7a1a'; HOT = '#ffd24a'
INSIDE = '#200a0c'; MAW = '#b8381a'
S = 2.34
HIP = 0.85
TORSO_C, TORSO_R = (0, 0, 0.95), (1.4, 1.12, 1.18)
HEAD_C, HEAD_R = (0, -0.1, 2.95), (1.36, 1.2, 1.24)


def build(root, p):
    walk = p.get('walk'); hit = p.get('hit', 0.0); mood = p.get('face', 'idle'); hot = p.get('hot', 0.0); taut = p.get('taut', 0.0)
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    sw = math.sin(ph) * amp
    iron = mat(IRON, 0.4, metal=0.45, tex=0.3, ground=0.3); iron_d = mat(IRON_D, 0.45, metal=0.4, tex=0.3, ground=0.3)
    steel = mat(STEEL, 0.3, metal=0.5, tex=0.1, ground=0); leg = mat(LEG, 0.55, tex=0.2, ground=0.35)
    gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0); magma = glow(MAGMA, 2.4 + hot * 1.5, base='#ff6a1a')
    fire = glow(HOT if hot else MAGMA, 3.0 + hot * 2.0)

    g = node('g', root, (0, hit * 0.15, 0), (0, 0, 0), (S * (1 + 0.06 * hit), S * (1 + 0.06 * hit), S * (1 - 0.09 * hit)))
    squat = p.get('squat', 0.0)
    hip = Vector((0, 0, HIP - squat * 0.3 + abs(math.cos(ph)) * 0.06 * amp))
    rot = (p.get('pitch', 0.06), p.get('roll', 0.0) + sw * 0.06, p.get('twist', 0.0) - sw * 0.05)
    Rt = Euler(rot).to_matrix()
    W = lambda v: hip + Rt @ Vector(v)
    torso = node('torso', g, hip, rot)

    feet = p.get('feet', ((0, 0, 0), (0, 0, 0)))
    for i, side in enumerate((-1, 1)):                                  # stubby legs and big iron boots
        s = math.sin(ph + (0 if side < 0 else math.pi)) * amp
        o = feet[i]
        fx = side * (0.75 + squat * 0.2) + o[0]; fy = -s * 0.4 + o[1]; fz = 0.3 + o[2] + max(0.0, math.cos(ph + (0 if side < 0 else math.pi))) * 0.2 * amp
        limb(leg, W((side * 0.65, 0, 0.2)), (fx, fy, fz + 0.18), 0.42, 0.38, parent=g)
        ball(iron_d, (0.52, 0.68, 0.34), parent=g, loc=(fx, fy - 0.1, fz), rot=(-0.3 * (o[2] > 0.3), 0, 0))
        torus(gold, 0.4, 0.07, parent=g, loc=(fx, fy - 0.05, fz + 0.28))

    # barrel body with the furnace belly
    ball(iron, TORSO_R, parent=torso, loc=TORSO_C, segs=36)
    torus(mat(LEATHER, 0.6, tex=0.2, ground=0), 1.38, 0.16, parent=torso, loc=(0, 0, 0.45), scale=(1, 0.82, 1))
    box(gold, (0.34, 0.12, 0.3), parent=torso, loc=(-0.55, -0.98, 0.45), rot=(0, 0, 0.45), bevel=0.05)
    f = Face(torso, TORSO_C, TORSO_R)
    f.shape(ellipse(0, -0.12, 0.62, 0.55), flat(INSIDE, 0.8, spec=0.0), 'door')
    f.shape(ellipse(0, -0.17, 0.5, 0.42), magma, 'furnace')
    f.shape(ellipse(0, -0.24, 0.3, 0.22), fire, 'furnace_hot')
    for k in (-1, 0, 1):                                               # grate bars
        f.stroke([(-0.5 * math.cos(k * 0.5), -0.15 + k * 0.2), (0.5 * math.cos(k * 0.5), -0.15 + k * 0.2)], 0.07, iron_d, 'grate', taper=(1, 1, 1), res=1)
    f.stroke(list(ellipse(0, -0.12, 0.62, 0.55, n=40)) + [tuple(ellipse(0, -0.12, 0.62, 0.55, n=40)[0])], 0.12, gold, 'door_rim', taper=(1, 1, 1), res=1)
    anchor('core', torso, tuple(f.at(0, -0.15, 0.1)))
    # ring of big keys on the belt
    kr = Vector((0.95, -0.7, 0.4))
    torus(gold, 0.26, 0.05, parent=torso, loc=tuple(kr), rot=(math.pi / 2, 0, 0.6))
    for k, a in enumerate((-0.5, 0.05, 0.6)):
        d = Vector((math.sin(a) * 0.6, -0.1, -math.cos(a))).normalized()
        top = kr + Vector((math.sin(a) * 0.22, 0, -math.cos(a) * 0.22)); end = top + d * 0.6
        limb(gold, tuple(top), tuple(end), 0.05, parent=torso)
        torus(gold, 0.1, 0.04, parent=torso, loc=tuple(top + d * 0.05), rot=(math.pi / 2, 0, 0))
        box(gold, (0.16, 0.05, 0.1), parent=torso, loc=tuple(end - d * 0.08 + Vector((0.07, 0, 0))), bevel=0.02)
    # chimney vents on the back
    for side in (-1, 1):
        limb(iron_d, (side * 0.55, 0.8, 1.6), (side * 0.7, 1.05, 2.25), 0.2, 0.17, parent=torso)
        ball(glow(MAGMA, 2.5), (0.14, 0.14, 0.06), parent=torso, loc=(side * 0.7, 1.06, 2.27))

    # arms and fists
    hands = {}
    for side, key in ((-1, 'handL'), (1, 'handR')):
        dflt = (side * 2.0 + (sw * 0.15 if side > 0 else 0), -0.3 - side * sw * 0.35, 1.25)
        hand = Vector(p.get(key, dflt))
        sh = W((side * 1.32, 0, 1.6))
        el = (sh + hand) / 2 + Vector((side * 0.3, 0.25, -0.1))
        tube(iron_d, [tuple(sh), tuple(el), tuple(hand)], [0.4, 0.36, 0.42], parent=g, segs=14)
        dd = (hand - el).normalized()
        torus(gold, 0.42, 0.08, parent=g, loc=tuple(hand - dd * 0.4), rot=tuple(dd.to_track_quat('Z', 'Y').to_euler()))
        fn = node('fist', g, tuple(hand), dd.to_track_quat('-Z', 'Y').to_euler())
        ball(mat(LEATHER, 0.55, tex=0.2, ground=0), (0.6, 0.55, 0.56), parent=fn)
        for k in (-1.5, -0.5, 0.5, 1.5):
            ball(steel, (0.14, 0.13, 0.13), parent=fn, loc=(k * 0.24, -0.32, -0.42))
        hands[side] = hand
        # spiked round pauldron
        c = W((side * 1.25, 0, 1.75))
        ball(iron_d, (0.66, 0.62, 0.5), parent=g, loc=tuple(c))
        torus(gold, 0.6, 0.06, parent=g, loc=tuple(c - Vector((0, 0, 0.18))))
        for a in (-0.6, 0.0, 0.6):
            v = Vector((side * math.cos(a) * 0.7, math.sin(a) * 0.7, 0.55)).normalized()
            spike(steel, tuple(c + v * 0.45), tuple(c + v * 1.0), 0.16, parent=g)
    anchor('handL', g, tuple(hands[-1])); anchor('hand', g, tuple(hands[1]))

    # flail: haft through the right fist, short chain, spiked ball with ember seams
    fr = hands[1]
    bp = Vector(p.get('ball', (2.12 + sw * 0.08, -0.6 + sw * 0.45, 0.5 + abs(sw) * 0.12)))
    d = (bp - fr).normalized()
    hd = d if taut else (d + Vector((0, -0.5, 0.3))).normalized()
    tip = fr + hd * 0.6
    limb(mat('#6a4a3a', 0.6, tex=0.2, ground=0), tuple(fr - hd * 0.55), tuple(tip), 0.12, 0.14, parent=g)
    ball(steel, 0.17, parent=g, loc=tuple(tip))
    RB = 0.6
    end = bp - (bp - tip).normalized() * RB * 0.9
    n = max(2, int((end - tip).length / 0.18))
    for i in range(1, n + 1):
        q = tip + (end - tip) * (i / (n + 1)) + Vector((0, 0, -0.15 * (1 - taut) * math.sin(math.pi * i / (n + 1))))
        torus(iron, 0.08, 0.035, parent=g, loc=tuple(q), rot=(i * 1.57, 0, 0.3), segs=10, msegs=6)
    bn = node('flail', g, tuple(bp), (0.3, 0.2, 0.4))
    ball(iron_d, RB, parent=bn)
    torus(magma, RB + 0.005, 0.05, parent=bn)
    dirs = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] + [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    for v in dirs:
        v = Vector(v).normalized()
        spike(steel, tuple(v * RB * 0.8), tuple(v * (RB + 0.3)), 0.13, parent=bn)
    anchor('flail', g, tuple(bp))

    # the big helm with a barred grille and a fiery face inside
    head = node('head', torso, HEAD_C, (p.get('head', 0.0) - rot[0] * 0.5 + hit * 0.12, p.get('hroll', 0.0), hit * 0.1))
    ball(iron, HEAD_R, parent=head, segs=40)
    torus(gold, 0.62, 0.1, parent=head, loc=(0, 0.1, HEAD_R[2] - 0.2), scale=(1, 0.92, 1))         # the open crown
    ball(fire, (0.55, 0.5, 0.1), parent=head, loc=(0, 0.1, HEAD_R[2] - 0.17))
    for a in range(0, 360, 45):
        v = (math.cos(math.radians(a)) * 0.66, 0.1 + math.sin(math.radians(a)) * 0.6, HEAD_R[2] - 0.12)
        spike(gold, v, (v[0] * 1.15, 0.1 + (v[1] - 0.1) * 1.15, v[2] + 0.3), 0.08, parent=head)
    anchor('flame', head, (0, 0.1, HEAD_R[2] - 0.1))
    anchor('helm', head, (0, 0, 0))
    hf = Face(head, (0, 0, 0), HEAD_R)
    hf.shape(np.array([(x, min(z, 0.5)) for x, z in ellipse(0, -0.08, 1.02, 0.82, n=56)]), flat(IRON_D, 0.5, spec=0.2, emit=0.0), 'grille_rim')
    hf.shape(np.array([(x, min(z, 0.44)) for x, z in ellipse(0, -0.08, 0.93, 0.74, n=56)]), flat(INSIDE, 0.8, spec=0.0), 'inside')
    eye = dict(iris=MAGMA, iris2=HOT, glowing=1.0 + hot, pupil='#ffe8a0' if hot else '#3a0a04', sclera=INSIDE, shade=None, lash=0.0, iris_size=0.84, pupil_size=0.36, shine=3.0)
    for side in (-1, 1):
        x = side * 0.46
        if mood == 'hit':
            hf.ink = glow(MAGMA, 3.0); hf.closed(x, 0.12, 0.22, 0.22, '>' if side < 0 else '<', width=0.1); hf.ink = flat('#2a1430', 0.7, spec=0.05)
        elif mood == 'glee':
            hf.ink = glow(MAGMA, 3.0); hf.closed(x, 0.12, 0.24, 0.2, '^', width=0.1); hf.ink = flat('#2a1430', 0.7, spec=0.05)
        elif mood == 'dazed':
            hf.ink = glow(MAGMA, 2.5); hf.dizzy(x, 0.12, 0.25, 0.27, turns=2.0 + 0.3 * side, sclera=INSIDE); hf.ink = flat('#2a1430', 0.7, spec=0.05)
        else:
            # the scowl: heavy slanted lids, a squint from below, V brows (roar keeps its wide-eyed fury)
            lid, tilt, lower, look = dict(idle=(0.36, 0.8, 0.12, (0, 0)), grin=(0.32, 0.75, 0.18, (0, 0)), shout=(0.2, 0.75, 0.0, (0, 0.3)),
                                          leap=(0.28, 0.7, 0.1, (0, -0.3)), charge=(0.4, 0.85, 0.1, (0, 0)), roar=(0.0, 0.2, 0.0, (0, 0.4)))[mood]
            hf.eye(x, 0.12, 0.28, 0.3, lid=lid, tilt=tilt, lower=lower, look=look, **eye)
        hf.brow(x, 0.53, 0.26, {'dazed': -0.2, 'hit': -0.3, 'glee': -0.1, 'roar': 0.6}.get(mood, 0.8), 0.16, None, arch=0.0)
    hf.ink = flat('#2a1430', 0.7, spec=0.05)
    mfire = glow(MAGMA, 2.6 + hot)
    if mood in ('idle', 'leap', 'grin'):                                  # a wide, toothy, fanged grin
        hf.mouth(0, -0.3, 0.52 if mood == 'grin' else 0.48, 0.3, 'open', fangs=2, teeth=True, tongue=False, curve=0.7, inside=MAW)
        hf.shape(ellipse(0, -0.52, 0.28, 0.07), mfire, 'mouth_fire')
    elif mood in ('shout', 'roar'):
        hf.mouth(0, -0.3, 0.38 + hot * 0.06, 0.36 + hot * 0.06, 'open', fangs=2, teeth=True, tongue=False, curve=0.1, inside=MAW)
        hf.shape(ellipse(0, -0.48, 0.22, 0.12), mfire, 'mouth_fire')
    elif mood == 'charge':
        hf.mouth(0, -0.32, 0.46, 0.2, 'open', fangs=2, teeth=True, tongue=False, curve=-0.25, inside=MAW)
    elif mood == 'dazed':
        hf.mouth(0, -0.38, 0.2, 0.18, 'o', inside=INSIDE)
    else:
        hf.mouth(0, -0.4, 0.3, 0.12, 'wavy', width=0.08)
    for x in (0.0, -0.84, 0.84):                                        # grille bars
        top = Vector(hf.at(x, 0.44, 0.02)); bot = Vector(hf.at(x * 0.9, -0.78, 0.02))
        mid = Vector(hf.at(x * 0.98, -0.18, 0.1))
        tube(iron, [tuple(top), tuple(mid), tuple(bot)], 0.06, parent=head, segs=8)
    anchor('eye', head, tuple(hf.at(0, 0.12, 0.05)))
