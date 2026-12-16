"""Choir Knight: a squat armoured knight behind a big glowing-edged kite shield, with a broad sword.

Frames
  idle            guard stance: shield squarely in front (it blocks hits from the front), sword upright at the side.
  walk0..walk3    heavy march behind the shield. Suggested speed: about 6 frames per second (one cycle every
                  0.7 s, like the 2D `sin(anim * 9)`).
  windup          `e.shieldDown`: shield swung wide open to its left, sword hauled up and back over the shoulder,
                  torso twisted, chest sigil exposed. Reads as "about to cleave".
  attack          the cleave: lunging forward, sword swept down across the front, shield flung back.
  recover         spent: bent forward, sword tip on the floor, shield hanging open at the side (still shieldDown,
                  so this is the punish window).

Anchors
  shield   centre boss of the shield (block sparks, the guard glow while the shield is up).
  visor    the glowing visor slit (eye glow).
  sword    middle of the blade (swing trail / slash arc origin).
  chest    the tabard sigil (hit flash, weak-point glow while the shield is down).

Keep live in the game: the soft guard glow at `shield` while `!e.shieldDown`, block sparks, the slash arc
(`fx.slash`) on attack, and the red windup telegraph glow.
"""
import math
from lib import *

SPEC = dict(id='knight', span=86, density=2.2)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(act='windup')), ('attack', dict(act='attack')), ('recover', dict(act='recover'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

STEEL = '#55808a'; STEEL_L = '#8fb8be'; STEEL_D = '#2e4a52'; BLUE = '#2c62a0'; BLADE = '#c8d8dc'
BRONZE = '#a07a3c'; GLOW = '#5ce8e0'; SHIELD = '#2a4a54'

BODY = [(0.55, 0.95), (1.1, 1.0), (1.02, 1.5), (0.9, 2.1), (1.0, 2.7), (0.88, 3.1), (0.45, 3.4)]


def _body_r(z):
    return float(np.interp(z, [q[1] for q in BODY], [q[0] for q in BODY]))


def _track(d, up='Y'):
    return Vector(d).normalized().to_track_quat('Z', up).to_euler()


def _shield(parent, lit):
    """Kite shield, curved around the bearer. Local frame: face towards -Y, centre boss at the origin."""
    W, TOP, BOT = 1.12, 1.35, -1.7

    def half(v):                                   # half-width down the shield
        return W * (1.0 if v < 0.45 else math.cos((v - 0.45) / 0.55 * math.pi / 2) ** 0.8)

    def fn(u, v):
        h = half(v); x = (u * 2 - 1) * h
        return (x, 0.3 * (x / W) ** 2 + 0.08 * (v - 0.4) ** 2, TOP + (BOT - TOP) * v)
    face = mat(SHIELD, 0.45, metal=0.3, tex=0.6, ground=0.2)
    surface(face, fn, 11, 14, thickness=0.16, parent=parent)
    edge = glow(GLOW, 2.2 if lit else 0.9, base='#2a8a8a')
    rim = [fn(0, v) for v in np.linspace(0, 0.97, 12)] + [fn(0.5, 1.0)] + [fn(1, v) for v in np.linspace(0.97, 0, 12)]
    rim = [(x, y - 0.04, z) for x, y, z in rim]
    tube(edge, rim + [rim[0]], 0.085, parent=parent, res=1, segs=8)
    # raised cross-bands and the glowing boss
    band = mat(STEEL_L, 0.4, metal=0.3)
    tube(band, [fn(0.5, v) for v in np.linspace(0.04, 0.9, 8)], 0.09, parent=parent, flat=0.5, loc=(0, -0.09, 0))
    tube(band, [fn(u, 0.3) for u in np.linspace(0.06, 0.94, 8)], 0.09, parent=parent, flat=0.5, loc=(0, -0.09, 0))
    ball(band, (0.36, 0.14, 0.36), parent=parent, loc=(0, -0.1, 0.24))
    ball(glow(GLOW, 3.0 if lit else 1.0), (0.23, 0.12, 0.23), parent=parent, loc=(0, -0.2, 0.24))
    anchor('shield', parent, (0, -0.25, 0.24))


def _sword(parent):
    """Broad sword. Local frame: grip at the origin, blade along +Z, flat facing Y."""
    blade = mat(BLADE, 0.3, metal=0.5, tex=0.2, ground=0)
    plate(blade, [(-0.3, 0.3), (0.3, 0.3), (0.34, 2.35), (0, 2.95), (-0.34, 2.35)], 0.17, parent=parent, bevel=0.05)
    for s in (-1, 1):
        box(glow(GLOW, 1.8), (0.1, 0.03, 1.8), parent=parent, loc=(0, s * 0.095, 1.35))
    bronze = mat(BRONZE, 0.4, metal=0.5)
    box(bronze, (1.15, 0.3, 0.22), parent=parent, loc=(0, 0, 0.26), bevel=0.07)
    limb(mat('#4a3428', 0.7), (0, 0, -0.38), (0, 0, 0.2), 0.13, parent=parent)
    ball(bronze, 0.2, parent=parent, loc=(0, 0, -0.48))
    anchor('sword', parent, (0, 0, 1.7))


def build(root, p):
    walk = p.get('walk'); act = p.get('act')
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    steel = mat(STEEL, 0.45, metal=0.25, tex=0.6); light = mat(STEEL_L, 0.4, metal=0.25, tex=0.5)
    dark = mat(STEEL_D, 0.5, metal=0.2); blue = mat(BLUE, 0.75, sheen=0.4); bronze = mat(BRONZE, 0.4, metal=0.5)
    cyan = glow(GLOW, 5)

    # ---- pose numbers
    lean, twist, sink, step = 0.0, 0.0, 0.0, 0.0
    if act == 'windup': lean, twist, sink, step = -0.14, -0.45, 0.12, -0.25
    if act == 'attack': lean, twist, sink, step = 0.2, 0.45, 0.22, 0.4
    if act == 'recover': lean, twist, sink, step = 0.24, 0.15, 0.22, 0.25
    bob = abs(math.sin(ph)) * 0.12 * amp - sink

    # ---- legs and sabatons
    for side in (-1, 1):
        o = ph + (0 if side < 0 else math.pi)
        s = math.sin(o) * amp
        fy = -s * 0.5 + (side * -step * 0.9 if act else 0)        # sword-side (-X) foot leads on the lunge
        fz = max(0.0, math.cos(o)) * 0.3 * amp + 0.26
        fx = side * (0.52 + (0.12 if act else 0))
        limb(dark, (side * 0.45, 0, 1.3 + bob), (fx, fy * 0.6, fz + 0.3), 0.33, 0.3, parent=root)
        ball(light, (0.3, 0.3, 0.26), parent=root, loc=((side * 0.45 + fx) / 2, fy * 0.3 - 0.22, 0.85 + bob * 0.5 + fz * 0.3))   # knee cop
        ball(steel, (0.4, 0.56, 0.3), parent=root, loc=(fx, fy - 0.12, fz))

    hips = node('hips', root, (0, -step * 0.35, bob), (lean, 0, twist))
    # ---- cuirass with a flared fauld, belt and blue tabard front and back
    lathe(steel, BODY, parent=hips, squash=(1, 0.86), subsurf=1)
    torus(dark, 1.0, 0.12, parent=hips, loc=(0, 0, 1.62), scale=(1, 0.86, 1))
    ball(bronze, (0.2, 0.12, 0.2), parent=hips, loc=(0, -0.92, 1.62))
    for fb in (-1, 1):
        def tab(u, v, fb=fb):
            a = (u - 0.5) * 1.0; z = 3.12 - v * 2.3
            r = _body_r(z) + 0.05 + (0.12 * max(0, v - 0.72) / 0.28)
            return (math.sin(a) * r, -fb * math.cos(a) * r * 0.86, z - 0.08 * abs(u - 0.5) * (v > 0.95))
        surface(blue, tab, 7, 12, thickness=0.06, parent=hips)
    ball(glow(GLOW, 2.5), (0.2, 0.08, 0.28), parent=hips, loc=(0, -0.88, 2.5))                   # chest sigil
    box(glow(GLOW, 2.5), (0.5, 0.06, 0.09), parent=hips, loc=(0, -0.87, 2.56))
    anchor('chest', hips, (0, -0.95, 2.5))
    box(glow(GLOW, 1.6), (0.09, 0.06, 0.8), parent=hips, loc=(0, 0.9, 2.3))                      # back stripe
    # gorget
    torus(light, 0.6, 0.16, parent=hips, loc=(0, 0, 3.3), scale=(1, 0.9, 1))

    # ---- helm: a tall bucket helm with a glowing T visor, crest spike and fin
    head = node('head', hips, (0, -0.05, 4.05), (-lean * 0.7 + (0.12 if act == 'recover' else 0), 0, -twist * 0.6))
    lathe(light, [(0.7, -0.78), (0.9, -0.6), (0.93, 0.1), (0.84, 0.62), (0.56, 1.02), (0.12, 1.22)], parent=head, subsurf=1)
    torus(steel, 0.92, 0.09, parent=head, loc=(0, 0, 0.3))
    void = mat('#05080a', 0.9, tex=0, ground=0)

    def band(m, r, half, z0, a0, th):
        surface(m, lambda u, v: (math.sin((u * 2 - 1) * a0) * r, -math.cos((u * 2 - 1) * a0) * r, z0 + (v - 0.5) * half * 2), 12, 3, thickness=th, parent=head)
    band(void, 0.925, 0.2, 0.02, 1.05, 0.05)
    band(cyan, 0.95, 0.085, 0.02, 0.85, 0.04)
    box(void, (0.2, 0.08, 0.52), parent=head, loc=(0, -0.9, -0.36), rot=(-0.1, 0, 0))
    box(glow(GLOW, 4), (0.08, 0.06, 0.4), parent=head, loc=(0, -0.93, -0.36), rot=(-0.1, 0, 0))
    for side in (-1, 1):                                                     # brow ridge
        tube(steel, [(side * 0.08, -0.95, 0.3), (side * 0.5, -0.83, 0.34), (side * 0.86, -0.42, 0.3)], [0.1, 0.09, 0.06], parent=head)
    anchor('visor', head, (0, -0.98, 0.02))
    plate(blue, [(-0.8, 0.5), (-0.5, 1.1), (0.0, 1.55), (0.6, 1.7), (1.15, 1.35), (1.05, 0.7), (0.75, 0.1)], 0.14, parent=head, rot=(0, 0, -math.pi / 2), loc=(0, 0.05, 0), bevel=0.04)

    # ---- shield arm (+X, the knight's left)
    sh = Vector((1.12, 0, 3.0))
    if act == 'windup':   spos, srot = Vector((2.05, -0.1, 2.15)), (0.1, -0.15, 1.75)
    elif act == 'attack': spos, srot = Vector((1.65, 0.4, 2.2)), (0.0, -0.25, 2.0)
    elif act == 'recover': spos, srot = Vector((1.95, -0.15, 1.75)), (0.15, -0.3, 1.5)
    else:                 spos, srot = Vector((0.3, -1.42, 2.02 + math.sin(ph * 2) * 0.05 * amp)), (-0.08, 0, 0.12)
    shield = node('shield', hips, spos, srot)
    _shield(shield, lit=not act)
    grip = shield.matrix_basis @ Vector((0, 0.25, 0.2))
    elbow = (sh + grip) / 2 + Vector((0.35, 0.1, -0.35))
    tube(steel, [sh, elbow, grip], [0.3, 0.27, 0.25], parent=hips)
    ball(light, 0.3, parent=hips, loc=grip)

    # ---- sword arm (-X, the knight's right)
    sh2 = Vector((-1.12, 0, 3.0))
    sw = math.sin(ph) * 0.25 * amp
    if act == 'windup':   hand, d, up = Vector((-1.25, 0.4, 4.05)), (-0.55, 0.3, 0.8), 'Y'
    elif act == 'attack': hand, d, up = Vector((-0.5, -0.75, 2.55)), (0.42, -1.0, -0.12), 'Y'
    elif act == 'recover': hand, d, up = Vector((-1.25, -0.45, 3.28)), (0.0, -0.2, -1.0), 'Y'
    else:                 hand, d, up = Vector((-1.5, -0.45 + sw, 2.0)), (-0.22, -0.12, 1.0), 'Y'
    elbow2 = (sh2 + hand) / 2 + Vector((-0.4, 0.3, -0.25 if act != 'windup' else 0.1))
    tube(steel, [sh2, elbow2, hand], [0.3, 0.27, 0.25], parent=hips)
    ball(light, 0.31, parent=hips, loc=hand)
    sword = node('sword', hips, hand, _track(d, up))
    _sword(sword)

    # ---- pauldrons over the arms
    for side in (-1, 1):
        c = Vector((side * 1.15, 0, 3.08))
        ball(light, (0.62, 0.6, 0.5), parent=hips, loc=c)
        torus(steel, 0.56, 0.08, parent=hips, loc=c + Vector((side * 0.05, 0, -0.18)), scale=(1, 1, 1))
        spike(light, c + Vector((side * 0.25, 0, 0.3)), c + Vector((side * 0.75, 0, 0.85)), 0.16, parent=hips)
