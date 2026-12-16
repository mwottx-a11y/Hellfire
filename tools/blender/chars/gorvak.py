"""Gorvak, Warden of the Vaults: a towering iron-and-slag jailer with a furnace for a belly, spiked pauldrons, a cage
helm full of fire, a ring of keys at his belt and a spiked flail on a short chain in his right hand.

Frames
  idle      standing guard, flail hanging at his right side. Also used for 'recover'.
  walk0-3   heavy stomping walk, flail swaying. Suggested speed: one full cycle per 1.25 s (3.2 frames per second;
            the 2D art stepped at 5 rad/s).
  windup    reared up: left fist shaken high, flail cocked back over the right shoulder, head thrown back. Shared by
            all four attacks (leap, spin, charge, eruptions), as in the 2D art.
  leap      airborne tuck for the leap slam: knees drawn up, body pitched forward, flail streaming behind. The game
            lifts the sprite by e.z; the feet are already off the ground in this frame.
  spin      the flail spin: braced wide and leaning back with the flail flung straight out in front at chest height.
            It is one frame: the game should rotate the sprite's facing through the 8 directions at the 2D rate
            (16 rad/s, about 20 facings per second) so the whole warden whirls like a hammer thrower.
  charge    the bull charge: bent low, helm and left pauldron leading, legs at full stride, flail trailing behind.
  dazed     crashed into a wall: knees buckled, slumped to one side, arms and flail dangling, helm fire guttering.
  roar      the phase-two enrage: legs planted, arms flung wide, head back, furnace blazing white-hot.

Anchors
  flame   the open crown of the cage helm: base of the live helm flame (it should rise out of the helm; the fire
          seen through the bars is baked).
  helm    centre of the cage helm (if the game would rather centre a glow on the head).
  eye     between the eyes.
  core    mouth of the furnace belly: the pulsing glow, bigger and yellower in phase two.
  hand    the right fist that holds the flail.
  flail   centre of the spiked ball: its ember glow and, during 'spin', the slash arc.
  handL   the free left fist.

Keep live in the game: the helm flame (taller in phase two), the additive furnace glow on 'core' (0.7 + 0.2 sin 6t,
radius and colour change in phase two), a soft glow on 'flail', the slash arcs / bullet rings / telegraphs, the leap
shadow, charge lava trail, the dazed wobble, and the roar's ring, embers and screen flash. Phase two needs no extra
sprites: it is carried by those live glows.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='gorvak', span=128, density=1.7)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [
    ('windup', dict(pitch=-0.2, squat=0.35, head=-0.35, handL=(-2.2, -1.3, 8.9), bendL=(-0.45, 0.8, -0.5), handR=(3.1, 0.3, 8.5), bendR=(0.4, 0.8, -0.6),
                    ball=(3.2, 1.9, 6.7), feet=((-0.25, 0.0, 0), (0.25, 0.0, 0)))),
    ('leap', dict(pitch=0.3, squat=0.3, head=-0.3, handL=(-3.2, -2.0, 4.6), bendL=(-0.5, 0.8, 0.3), handR=(3.1, 1.2, 7.2), bendR=(0.4, 0.5, -0.7),
                  ball=(2.3, 3.2, 5.9), feet=((-0.2, -0.9, 1.3), (0.2, 0.7, 1.0)))),
    ('spin', dict(pitch=-0.24, squat=0.5, twist=-0.3, head=0.1, handL=(-3.5, 0.2, 3.5), bendL=(-0.5, 0.8, 0.0), handR=(1.7, -2.5, 5.2), bendR=(0.5, 0.3, -0.8),
                  ball=(0.5, -4.05, 5.1), taut=1.0, feet=((-0.6, -0.3, 0), (0.6, 0.5, 0)))),
    ('charge', dict(pitch=0.62, squat=0.35, twist=0.3, head=-0.5, handL=(-2.5, -2.0, 3.8), bendL=(-0.4, 0.9, 0.2), handR=(3.2, 1.2, 4.4), bendR=(0.3, 0.6, 0.7),
                    ball=(2.1, 3.5, 3.4), taut=1.0, feet=((0.0, -0.85, 0), (0.0, 1.3, 0.5)))),
    ('dazed', dict(pitch=0.3, roll=0.2, squat=0.75, head=0.5, hroll=0.4, dim=1.0, handL=(-3.7, -0.9, 2.3), bendL=(-0.5, 0.8, 0.2), handR=(3.1, -1.3, 3.9), bendR=(0.5, 0.8, 0.2),
                   ball=(3.1, -1.35, 2.5), feet=((-0.5, 0.2, 0), (0.45, -0.3, 0)))),
    ('roar', dict(pitch=-0.28, squat=0.45, head=-0.6, hot=1.0, handL=(-3.8, -1.0, 4.3), bendL=(-0.15, 1, 0.3), handR=(3.5, -0.7, 6.7), bendR=(0.1, 1, 0.0),
                  ball=(3.5, -0.75, 4.8), feet=((-0.6, 0.0, 0), (0.6, 0.0, 0)))),
]

STATES = {'idle': 'idle', 'windup': 'windup', 'leap': 'leap', 'recover': 'idle', 'spin': 'spin', 'charge': 'charge', 'dazed': 'dazed', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

BODY = '#74657a'; BODY_D = '#574a60'; IRON = '#a39aa8'; IRON_D = '#6c6272'; STEEL = '#d2cad6'; FIST = '#8c8092'; LEG = '#4a3e52'
GOLD = '#e8c27a'; FIRE = '#ff5a1a'
PROF = [(1.7, 0.0), (2.5, 0.7), (2.9, 2.0), (3.2, 3.6), (2.9, 4.7), (1.9, 5.4), (0.8, 5.6)]
SQ = 0.8
HIP_Z = 2.0


def _surf(th, z, k=1.0):
    """Point on the torso lathe at angle th (0 = front, towards -Y) and local height z."""
    for (r0, z0), (r1, z1) in zip(PROF[:-1], PROF[1:]):
        if z0 <= z <= z1:
            r = (r0 + (r1 - r0) * (z - z0) / (z1 - z0)) * k
            return (r * math.sin(th), -r * SQ * math.cos(th), z)
    return (0, 0, z)


def _on(c, r, lon, lat, k=1.0):
    """Point on a sphere / ellipsoid (centre c, radii r); lon 0 faces the front (-Y), lat is up."""
    r = (r, r, r) if np.isscalar(r) else r
    return (c[0] + r[0] * k * math.cos(lat) * math.sin(lon), c[1] - r[1] * k * math.cos(lat) * math.cos(lon), c[2] + r[2] * k * math.sin(lat))


def build(root, p):
    walk = p.get('walk'); pitch = p.get('pitch', 0.05); roll = p.get('roll', 0.0); twist = p.get('twist', 0.0); squat = p.get('squat', 0.0)
    hp = p.get('head', 0.0); hroll = p.get('hroll', 0.0); hot = p.get('hot', 0.0); dim = p.get('dim', 0.0); taut = p.get('taut', 0.0)
    feet = p.get('feet', ((0, 0, 0), (0, 0, 0)))
    ph = (walk or 0) * math.tau
    amp = 1.0 if walk is not None else 0.0
    bob = abs(math.cos(ph)) * 0.3 * amp
    sway = math.sin(ph) * amp
    body = mat(BODY, 0.7, tex=0.9); body_d = mat(BODY_D, 0.75, tex=0.9); legm = mat(LEG, 0.75, tex=0.8); fistm = mat(FIST, 0.6, metal=0.3, tex=0.7)
    iron = mat(IRON, 0.42, metal=0.7, tex=0.5); iron_d = mat(IRON_D, 0.5, metal=0.6, tex=0.5); steel = mat(STEEL, 0.3, metal=0.8, tex=0.2, ground=0.0)
    gold = mat(GOLD, 0.35, metal=0.8, tex=0, ground=0.0); pit = mat('#2a1210', 0.9, spec=0.0, tex=0, ground=0)
    coals = glow('#ffb347' if hot else FIRE, 2.0 + hot * 0.6, base='#a8401c'); lava = glow('#ff6a1a', 1.7 + hot * 0.6)
    helmfire = glow('#ff4a12', 0.35 if dim else 0.9, base='#5a1a10'); eye = glow('#fff3c4', 1.5 if dim else 5)
    ember = glow(FIRE, 1.6)

    # legs: iron-shod pillars
    for i, side in enumerate((-1, 1)):
        o = ph + (0 if side < 0 else math.pi)
        fx = side * 1.5 + feet[i][0]; fy = -math.sin(o) * 0.85 * amp + feet[i][1]; fz = max(0.0, math.cos(o)) * 0.75 * amp + feet[i][2]
        limb(legm, (side * 1.35, 0.05, HIP_Z - squat + bob + 0.2), (fx, fy + 0.15, 1.0 + fz), 1.1, 0.95, parent=root)
        ball(iron_d, (0.8, 0.7, 0.75), parent=root, loc=((side * 1.35 + fx) / 2 + side * 0.25, fy * 0.5 - 0.6, (HIP_Z - squat + bob + 1.3 + fz) / 2))   # knee cop
        box(body_d, (1.9, 2.4, 1.15), parent=root, loc=(fx, fy - 0.15, 0.58 + fz), bevel=0.36)
        box(iron, (2.0, 0.8, 0.8), parent=root, loc=(fx, fy - 1.1, 0.45 + fz), bevel=0.24)

    tloc = (sway * 0.3, 0, HIP_Z - squat + bob); trot = (pitch, roll - sway * 0.09, twist + sway * 0.12)
    torso = node('torso', root, tloc, trot)
    M = Matrix.Translation(tloc) @ Euler(trot).to_matrix().to_4x4()
    ball(body_d, (2.1, 1.6, 1.2), parent=torso, loc=(0, 0, 0.2))
    t = lathe(body, PROF, parent=torso, squash=(1, SQ), subsurf=1)
    # furnace belly: a barred firebox let into the gut
    fz0 = 1.95
    cut(t, ball(None, (1.5, 1.2, 1.4), parent=torso, loc=(0, -2.45, fz0)))
    ball(pit, (1.6, 0.9, 1.5), parent=torso, loc=(0, -1.05, fz0))
    ball(coals, (1.25, 0.5, 1.15), parent=torso, loc=(0, -1.72, fz0 - 0.08))
    torus(iron, 1.5, 0.22, parent=torso, loc=(0, -2.3, fz0), rot=(math.pi / 2, 0, 0), scale=(1, 0.93, 1))
    for k in range(-2, 3):
        h = math.sqrt(max(0.05, 1 - (k * 0.56 / 1.5) ** 2)) * 1.4
        limb(iron_d, (k * 0.56, -2.36, fz0 - h), (k * 0.56, -2.36, fz0 + h), 0.12, parent=torso)
    anchor('core', torso, (0, -2.45, fz0))
    # belt, key ring, breast band, gorget
    torus(iron_d, 2.42, 0.24, parent=torso, loc=(0, 0, 0.55), scale=(1, SQ, 1))
    torus(iron, 3.22, 0.2, parent=torso, loc=(0, 0, 3.75), scale=(1, SQ, 1))
    torus(iron_d, 1.35, 0.42, parent=torso, loc=(0, -0.1, 5.5))
    kx, ky, kz = -1.75, -1.72, 0.25
    torus(gold, 0.42, 0.08, parent=torso, loc=(kx, ky, kz), rot=(math.pi / 2, 0, 0.5))
    for j, a in enumerate((-0.5, 0.0, 0.45)):
        e = (kx + math.sin(a) * 1.1, ky - 0.1 - j * 0.04, kz - 0.4 - math.cos(a) * 0.9)
        limb(gold, (kx + math.sin(a) * 0.3, ky - 0.08, kz - 0.42), e, 0.075, parent=torso)
        box(gold, (0.3, 0.08, 0.24), parent=torso, loc=(e[0] + 0.12, e[1], e[2] + 0.1), bevel=0.02)
    # molten seams round the firebox and vents in the back
    for side in (-1, 1):
        for path in ([(0.72, 2.9), (0.95, 3.25), (1.2, 2.95), (1.5, 3.3)], [(0.85, 1.5), (1.15, 1.2), (1.4, 1.6), (1.75, 1.3)], [(0.5, 4.3), (0.8, 4.6), (1.1, 4.25)]):
            tube(lava, [_surf(side * th, z, 0.99) for th, z in path], [0.11] * (len(path) - 1) + [0.05], parent=torso, res=2, segs=8)
    for j in range(3):
        z = 1.6 + j * 0.8
        tube(lava, [_surf(math.pi + a, z, 0.99) for a in (-0.42, -0.14, 0.14, 0.42)], 0.14, parent=torso, res=3, segs=8)
        tube(iron_d, [_surf(math.pi + a, z + 0.3, 1.0) for a in (-0.55, -0.18, 0.18, 0.55)], 0.13, parent=torso, res=3, segs=8)
    # spiked pauldrons
    for side in (-1, 1):
        pc = (side * 3.15, 0, 4.85)
        ball(iron, (1.5, 1.45, 1.25), parent=torso, loc=pc)
        torus(iron_d, 1.42, 0.16, parent=torso, loc=(pc[0], 0, 4.5), scale=(1.03, 1.0, 1))
        spike(steel, (side * 3.3, 0, 5.7), (side * 3.85, 0, 7.25), 0.42, parent=torso, bend=(side * 0.12, 0, 0))
        for a in (-1.0, 1.0):
            spike(steel, (side * 3.5, a * 0.75, 5.4), (side * 4.15, a * 1.25, 6.15), 0.26, parent=torso)

    # cage helm: an iron brazier-cage round a ball of fire, open at the crown
    head = node('head', torso, (0, -0.45, 6.45), (hp - pitch * 0.8, hroll, -twist * 0.6))
    hc, hr = (0, 0, 0.5), 1.45
    ball(helmfire, 1.1, parent=head, loc=hc)
    for i in range(8):
        lon = i * math.pi / 4
        tube(iron, [_on(hc, hr, lon, la) for la in (-1.2, -0.6, 0.0, 0.55, 1.0)], 0.15 if i else 0.2, parent=head, segs=8)
    torus(iron, hr + 0.02, 0.17, parent=head, loc=(0, 0, 0.42))
    torus(iron_d, 0.72, 0.22, parent=head, loc=(0, 0, hc[2] - 1.32))
    torus(iron, 0.8, 0.15, parent=head, loc=(0, 0, hc[2] + 1.23))
    for i in range(6):
        a = (i + 0.5) * math.pi / 3
        spike(steel, (math.sin(a) * 0.8, -math.cos(a) * 0.8, hc[2] + 1.25), (math.sin(a) * 1.0, -math.cos(a) * 1.0, hc[2] + 1.85), 0.14, parent=head)
    ball(iron_d, (0.95, 0.5, 0.52), parent=head, loc=(0, -1.12, hc[2] - 0.62))                       # jaw guard
    for side in (-1, 1):
        ball(eye, (0.25, 0.12, 0.19), parent=head, loc=_on(hc, 1.16, side * 0.42, 0.3), rot=(0, -side * 0.3, 0))
        spike(steel, (side * 0.6, -1.3, hc[2] - 0.5), (side * 0.72, -1.5, hc[2] + 0.0), 0.13, parent=head)
    anchor('eye', head, _on(hc, 1.3, 0, 0.3))
    anchor('helm', head, hc)
    anchor('flame', head, (0, 0, hc[2] + 1.2))

    # arms
    def arm(side, f, pref):
        sh = M @ Vector((side * 3.2, 0, 4.5))
        f = Vector(f); v = f - sh; d = v.length; L = max(4.5, d * 1.01)
        pref = Vector(pref); pref = (pref - v * (pref.dot(v) / (d * d))).normalized()
        el = (sh + f) / 2 + pref * math.sqrt((L / 2) ** 2 - (d / 2) ** 2)
        limb(body_d, tuple(sh), tuple(el), 0.9, 0.82, parent=root)
        ball(iron_d, 0.9, parent=root, loc=tuple(el))
        limb(iron, tuple(el + (f - el) * 0.12), tuple(el + (f - el) * 0.74), 0.9, 1.05, parent=root)    # vambrace
        fn = node('fist', root, tuple(f), (f - el).to_track_quat('-Z', 'Y').to_euler())
        box(fistm, (1.95, 1.9, 1.7), parent=fn, bevel=0.42)
        torus(iron_d, 1.08, 0.18, parent=fn, loc=(0, 0, 0.85))
        return f

    sw = math.sin(ph) * amp
    fl = arm(-1, p.get('handL', (-3.75 + sway * 0.3, -0.6 - sw * 1.1, 2.75 + bob * 0.5 + abs(sw) * 0.3)), p.get('bendL', (-0.4, 0.9, 0)))
    fr = arm(1, p.get('handR', (3.5 + sway * 0.3, -1.1 + sw * 0.8, 4.2 + bob * 0.5)), p.get('bendR', (0.4, 0.9, 0)))
    anchor('handL', root, tuple(fl)); anchor('hand', root, tuple(fr))

    # flail: haft through the right fist, short chain, spiked ball with ember seams
    bp = Vector(p.get('ball', (3.5 + sway * 0.3, -1.2 + sw * 0.9, 2.6 + bob * 0.5 + abs(sw) * 0.25)))
    d = (bp - fr).normalized()
    hd = d if taut else (d + Vector((0, -0.5, 0.3))).normalized()
    tip = fr + hd * 1.25
    limb(iron_d, tuple(fr - hd * 1.25), tuple(tip), 0.26, 0.3, parent=root)
    ball(steel, 0.36, parent=root, loc=tuple(tip))
    R_B = 1.28
    end = bp - (bp - tip).normalized() * R_B * 0.9
    n = max(2, int((end - tip).length / 0.34))
    for i in range(1, n + 1):
        q = tip + (end - tip) * (i / (n + 1)) + Vector((0, 0, -0.25 * (1 - taut) * math.sin(math.pi * i / (n + 1))))
        ball(iron, (0.2, 0.2, 0.2), parent=root, loc=tuple(q))
    bn = node('flail', root, tuple(bp), (0.3, 0.2, 0.4))
    ball(mat('#4e4254', 0.5, metal=0.5, tex=0.6, ground=0.0), R_B, parent=bn)
    torus(ember, R_B + 0.01, 0.08, parent=bn)
    dirs = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] + [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    for v in dirs:
        v = Vector(v).normalized()
        spike(steel, tuple(v * R_B * 0.85), tuple(v * (R_B + 0.5)), 0.24, parent=bn)
    anchor('flail', root, tuple(bp))
