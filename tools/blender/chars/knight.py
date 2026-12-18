"""Choir Knight, chibi style (see STYLE.md): a squat little hollow knight. A big round helm with a dark visor where two
round ghost-teal eyes glow, a teal plume, a stubby cuirass with a glowing music-note sigil on its tabard, an oversized
kite shield with a glowing edge, and a broad sword.

Frames
  idle            guard stance: shield squarely in front (it blocks hits from the front), sword upright at the side.
  walk0..walk3    stompy march behind the shield. Suggested speed: about 6 frames per second.
  windup          `e.shieldDown`: shield swung wide open to its left, sword hauled up over the shoulder, torso twisted,
                  chest sigil exposed, eyes narrowed. Reads as "about to cleave".
  attack          the cleave: lunging forward, sword swept down across the front, shield flung back.
  recover         spent: bent forward, sword tip on the floor, shield hanging open, eyes droopy (punish window).
  hit             (new) wince: helm knocked back, >_< eyes glowing in the visor, squashed.

Anchors
  shield   centre boss of the shield (block sparks, the guard glow while the shield is up).
  visor    between the glowing eyes in the visor (eye glow).
  sword    middle of the blade (swing trail / slash arc origin).
  chest    the tabard sigil (hit flash, weak-point glow while the shield is down).

Keep live in the game: the soft guard glow at `shield` while `!e.shieldDown`, block sparks, the slash arc
(`fx.slash`) on attack, and the red windup telegraph glow.
"""
import math
from lib import *

SPEC = dict(id='knight', span=86, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(act='windup')), ('attack', dict(act='attack')), ('recover', dict(act='recover')), ('hit', dict(act='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'recover': 'recover'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

STEEL = '#7aa4bc'; STEEL_L = '#b4d4e4'; STEEL_D = '#3a5870'; BLUE = '#2a5ab0'; BLADE = '#e0f0f4'; BRONZE = '#e0aa50'
ECTO = '#62f0e2'; SHIELD = '#2c6078'; VISOR = '#0c1824'; PLUME = '#4ee0d4'
S = 1.2
HEAD_R = (1.12, 1.02, 1.06)


def _track(d, up='Y'):
    return Vector(d).normalized().to_track_quat('Z', up).to_euler()


def _shield(parent, lit):
    """Kite shield, curved round the bearer. Local frame: face towards -Y, centre boss at the origin."""
    W, TOP, BOT = 0.98, 1.05, -1.3

    def half(v):
        return W * (1.0 if v < 0.45 else math.cos((v - 0.45) / 0.55 * math.pi / 2) ** 0.8)

    def fn(u, v):
        h = half(v); x = (u * 2 - 1) * h
        return (x, 0.28 * (x / W) ** 2 + 0.08 * (v - 0.4) ** 2, TOP + (BOT - TOP) * v)
    surface(mat(SHIELD, 0.45, metal=0.3, tex=0.3, ground=0.1), fn, 11, 14, thickness=0.15, parent=parent)
    edge = glow(ECTO, 2.4 if lit else 1.0, base='#3ac8c0')
    rim = [fn(0, v) for v in np.linspace(0, 0.97, 12)] + [fn(0.5, 1.0)] + [fn(1, v) for v in np.linspace(0.97, 0, 12)]
    rim = [(x, y - 0.04, z) for x, y, z in rim]
    tube(edge, rim + [rim[0]], 0.09, parent=parent, res=1, segs=8)
    band = mat(STEEL_L, 0.35, metal=0.4, tex=0, ground=0)
    tube(band, [fn(0.5, v) for v in np.linspace(0.04, 0.9, 8)], 0.085, parent=parent, flat=0.5, loc=(0, -0.09, 0))
    tube(band, [fn(u, 0.3) for u in np.linspace(0.06, 0.94, 8)], 0.085, parent=parent, flat=0.5, loc=(0, -0.09, 0))
    ball(band, (0.34, 0.14, 0.34), parent=parent, loc=(0, -0.1, 0.36))
    ball(glow(ECTO, 3.0 if lit else 1.2), (0.22, 0.12, 0.22), parent=parent, loc=(0, -0.2, 0.36))
    anchor('shield', parent, (0, -0.25, 0.36))


def _sword(parent):
    """Broad sword. Local frame: grip at the origin, blade along +Z, flat facing Y."""
    blade = mat(BLADE, 0.3, metal=0.5, tex=0, ground=0)
    plate(blade, [(-0.26, 0.25), (0.26, 0.25), (0.3, 1.85), (0, 2.35), (-0.3, 1.85)], 0.15, parent=parent, bevel=0.05)
    for s in (-1, 1):
        box(glow(ECTO, 1.8), (0.08, 0.03, 1.4), parent=parent, loc=(0, s * 0.085, 1.1))
    bronze = mat(BRONZE, 0.35, metal=0.6, tex=0, ground=0)
    box(bronze, (0.95, 0.26, 0.2), parent=parent, loc=(0, 0, 0.22), bevel=0.07)
    limb(mat('#5a3a30', 0.7, tex=0, ground=0), (0, 0, -0.32), (0, 0, 0.16), 0.11, parent=parent)
    ball(bronze, 0.17, parent=parent, loc=(0, 0, -0.4))
    anchor('sword', parent, (0, 0, 1.35))


def build(root, p):
    walk = p.get('walk'); act = p.get('act'); hit = 1.0 if act == 'hit' else 0.0
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    steel = mat(STEEL, 0.4, metal=0.35, tex=0.2, ground=0.1); light = mat(STEEL_L, 0.35, metal=0.35, tex=0.1, ground=0)
    dark = mat(STEEL_D, 0.5, metal=0.2, tex=0.2, ground=0.1); blue = mat(BLUE, 0.7, sheen=0.4, tex=0.2, ground=0)
    ecto = glow(ECTO, 2.6, base='#3ac8c0')

    lean, twist, sink, step = 0.0, 0.0, 0.0, 0.0
    if act == 'windup': lean, twist, sink, step = -0.12, -0.45, 0.1, -0.25
    if act == 'attack': lean, twist, sink, step = 0.2, 0.45, 0.18, 0.4
    if act == 'recover': lean, twist, sink, step = 0.25, 0.15, 0.18, 0.25
    if act == 'hit': lean, twist, sink, step = -0.2, 0.1, 0.0, 0.0
    bob = abs(math.sin(ph)) * 0.1 * amp - sink + hit * 0.1
    g = node('g', root, (0, hit * 0.22, 0), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))

    # stubby legs and round sabatons
    for side in (-1, 1):
        o = ph + (0 if side < 0 else math.pi)
        s = math.sin(o) * amp
        fy = -s * 0.42 + (side * -step * 0.8 if act and act != 'hit' else 0)
        fz = max(0.0, math.cos(o)) * 0.25 * amp + 0.22 + hit * 0.06
        fx = side * (0.42 + (0.1 if act else 0))
        limb(dark, (side * 0.36, 0, 0.75 + bob), (fx, fy * 0.6, fz + 0.2), 0.27, 0.24, parent=g)
        ball(steel, (0.33, 0.46, 0.25), parent=g, loc=(fx, fy - 0.1, fz))
        ball(light, (0.2, 0.2, 0.12), parent=g, loc=(fx, fy - 0.3, fz + 0.12))

    hips = node('hips', g, (0, -step * 0.3, bob), (lean, 0, twist))
    lathe(steel, [(0.4, 0.5), (0.8, 0.62), (0.9, 1.05), (0.86, 1.55), (0.7, 1.9), (0.36, 2.08)], parent=hips, squash=(1, 0.88), subsurf=1)
    torus(dark, 0.88, 0.1, parent=hips, loc=(0, 0, 0.72), scale=(1, 0.88, 1))
    ball(mat(BRONZE, 0.35, metal=0.6, tex=0, ground=0), (0.17, 0.08, 0.13), parent=hips, loc=(0, -0.79, 0.72))
    # tabard front and back with a glowing music-note sigil
    for fb in (-1, 1):
        def tab(u, v, fb=fb):
            x = (u - 0.5) * (0.85 - 0.15 * v)
            return (x, fb * (0.8 + 0.08 * v - 0.12 * (1 - v)) + (0.12 * step * v if fb < 0 else 0), 1.55 - v * 1.32)
        surface(blue, tab, 5, 7, thickness=0.07, parent=hips)
    nz = 1.12
    ball(ecto, (0.13, 0.05, 0.1), parent=hips, loc=(-0.07, -0.95, nz - 0.2), rot=(0, 0.4, 0))
    limb(ecto, (0.04, -0.95, nz - 0.18), (0.04, -0.95, nz + 0.22), 0.035, parent=hips)
    tube(ecto, [(0.04, -0.95, nz + 0.22), (0.17, -0.96, nz + 0.12), (0.2, -0.95, nz - 0.02)], 0.035, parent=hips)
    anchor('chest', hips, (0, -0.98, nz))

    # shield arm (+X, the knight's left)
    sh = Vector((0.85, 0, 1.78))
    if act == 'windup':    spos, srot = Vector((1.6, -0.1, 1.45)), (0.1, -0.15, 1.75)
    elif act == 'attack':  spos, srot = Vector((1.35, 0.35, 1.45)), (0.0, -0.25, 2.0)
    elif act == 'recover': spos, srot = Vector((1.5, -0.15, 1.4)), (0.15, -0.3, 1.5)
    elif act == 'hit':     spos, srot = Vector((0.55, -1.0, 1.7)), (0.35, 0.0, 0.3)
    else:                  spos, srot = Vector((0.22, -1.08, 1.58 + math.sin(ph * 2) * 0.04 * amp)), (-0.08, 0, 0.12)
    shield = node('shield', hips, spos, srot)
    _shield(shield, lit=act is None)
    grip = shield.matrix_basis @ Vector((0, 0.25, 0.25))
    elbow = (sh + grip) / 2 + Vector((0.28, 0.1, -0.25))
    tube(steel, [sh, elbow, grip], [0.24, 0.22, 0.2], parent=hips)
    ball(light, 0.25, parent=hips, loc=grip)

    # sword arm (-X, the knight's right)
    sh2 = Vector((-0.85, 0, 1.78))
    sw = math.sin(ph) * 0.2 * amp
    if act == 'windup':    hand, d = Vector((-0.95, 0.3, 2.85)), (-0.55, 0.3, 0.8)
    elif act == 'attack':  hand, d = Vector((-0.45, -0.7, 1.65)), (0.75, -0.6, -0.15)
    elif act == 'recover': hand, d = Vector((-0.85, -0.15, 2.15)), (0.08, -0.15, -0.98)
    elif act == 'hit':     hand, d = Vector((-1.3, 0.1, 1.9)), (-0.6, 0.2, 0.8)
    else:                  hand, d = Vector((-1.15, -0.35 + sw, 1.15)), (-0.22, -0.12, 1.0)
    elbow2 = (sh2 + hand) / 2 + Vector((-0.3, 0.25, -0.2 if act != 'windup' else 0.1))
    tube(steel, [sh2, elbow2, hand], [0.24, 0.22, 0.2], parent=hips)
    ball(light, 0.26, parent=hips, loc=hand)
    _sword(node('sword', hips, hand, _track(d)))

    for side in (-1, 1):                                              # round pauldrons
        c = Vector((side * 0.88, 0, 1.85))
        ball(light, (0.44, 0.42, 0.36), parent=hips, loc=c)
        torus(steel, 0.4, 0.06, parent=hips, loc=c + Vector((side * 0.04, 0, -0.13)))

    # the big round helm
    hn = {'windup': 0.12, 'attack': 0.05, 'recover': 0.2, 'hit': -0.3}.get(act, -0.04)
    head = node('head', hips, (0, -0.05, 2.95), (hn - lean * 0.5, 0, -twist * 0.4 + hit * 0.12))
    ball(steel, HEAD_R, parent=head, segs=36)
    tube(light, [(0, -HEAD_R[1] * 0.55, HEAD_R[2] * 0.85), (0, -0.2, HEAD_R[2] + 0.06), (0, 0.45, HEAD_R[2] * 0.92), (0, HEAD_R[1] * 0.9, 0.45)],
         [0.08, 0.13, 0.13, 0.08], parent=head, flat=0.6)                                       # crest ridge
    torus(dark, 1.07, 0.07, parent=head, loc=(0, 0, -0.62), scale=(1, 0.95, 1))                # gorget rim
    # plume
    for k, dx in enumerate((-0.1, 0.0, 0.1)):
        tube(mat(PLUME, 0.6, sheen=0.5, tex=0, ground=0), [(dx, 0.0, HEAD_R[2] + 0.05), (dx * 2, 0.4, HEAD_R[2] + 0.55 - k * 0.05), (dx * 3, 0.95, HEAD_R[2] + 0.5), (dx * 3.5, 1.3, HEAD_R[2] + 0.1)],
             [0.1, 0.16, 0.13, 0.04], parent=head, flat=0.55, segs=10)
    f = Face(head, (0, 0, 0), HEAD_R)
    visor = np.array([(x, z) for x, z in ellipse(0, -0.04, 0.82, 0.42, n=48)])
    visor[:, 1] = np.clip(visor[:, 1], -0.36, 0.3)
    f.shape(visor * np.array([1.06, 1]) + np.array([0, -0.0]), flat(STEEL_D, 0.5, spec=0.2), 'visor_rim')
    f.shape(visor, flat(VISOR, 0.8, spec=0.0), 'visor')
    if hit:
        f.ink = glow(ECTO, 3.0)
        for side in (-1, 1):
            f.closed(side * 0.38, -0.04, 0.19, 0.2, '>' if side < 0 else '<', width=0.085)
        f.ink = flat('#2a1430', 0.7, spec=0.05)
    else:
        lid, tilt, look = {'windup': (0.3, 0.6, (0, 0)), 'attack': (0.25, 0.7, (0.2, -0.3)), 'recover': (0.45, -0.35, (0, -0.5))}.get(act, (0.1, 0.25, (0, 0)))
        for side in (-1, 1):
            f.eye(side * 0.38, -0.04, 0.23, 0.26, iris=ECTO, iris2='#d8fffa', glowing=1.2, pupil='#e8fffc', sclera=VISOR, shade=None,
                  lid=lid, tilt=tilt, look=look, iris_size=0.82, pupil_size=0.32, lash=0.0, shine=4.0)
    for side in (-1, 1):                                              # breathing holes on the cheeks
        for k in range(3):
            f.shape(ellipse(side * (0.55 + k * 0.1), -0.55 + k * 0.03, 0.035, 0.035, n=10), flat(VISOR, 0.8, spec=0.0), 'hole')
    anchor('visor', head, tuple(f.at(0, -0.04, 0.05)))
