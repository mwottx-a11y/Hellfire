"""Seraphine, the Hollow Cantor (boss): a towering drowned choir-mistress. A hollow hood with a ring of light where a
face should be, four arms, a frayed bell of a robe banded with light, and a great spiked halo standing behind her head.

The model floats (ragged hem about 0.3 units above the floor at z = 0); the game adds the bob.

Frames
  idle      hovering: lower arms open with palms up, upper arms raised in a blessing.
  windup    drawing breath: lower hands cup a kindling light at her chest, upper arms rise overhead, head tilts
            back, halo spikes start to lengthen. Reads as "about to cast".
  cast0     the song, beat A: upper arms flung wide and high, lower arms thrust forward, all four palms alight, face
            ring flared.
  cast1     the song, beat B: upper arms thrown forward over her head, lower arms swept wide. Alternate cast0/cast1
            at about 4 frames per second for the whole 'cast' state (casts last 1.2 - 2.5 s).
  recover   spent: head bowed, all four arms hanging, halo dimmed with its spikes drawn in. The punish window.
  roar      phase-two enrage ('roar', invulnerable): arched back, hood thrown up, arms flung out, halo blazing with
            its longest spikes, robe flared.
  ('gone' draws nothing, as in the 2D art.)

Anchors
  halo    centre of the spiked halo (it stands behind the head, so from the side it is edge-on).
  face    the ring of light in the hood. In phase 2 the 2D art turns the ring white: draw a white ring / glow here.
  core    the pendant on her chest.
  handUL, handUR, handLL, handLR   the four palms (upper/lower, her left = +X / right = -X): charge glows, note spawns.

Keep live in the game: the bob, the big soft body glow that grows with the cast, hand glows while casting (the cast
frames already carry small palm lights; add the pulsing on top), the phase-2 white face ring, blink rings / smoke,
beams and bullets. The halo is baked into the sprite and does not spin; if a slow spin is wanted, pulse a glow at
`halo` instead.
"""
import math
from lib import *

# floating: little reaches below the origin, so it sits 95% down the cell to keep the cell small
SPEC = dict(id='seraphine', span=146, density=1.7, target_z=7.62)

FRAMES = [('idle', dict(pose='idle')), ('windup', dict(pose='windup')), ('cast0', dict(pose='cast0')),
          ('cast1', dict(pose='cast1')), ('recover', dict(pose='recover')), ('roar', dict(pose='roar'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'cast': 'cast0', 'recover': 'recover', 'roar': 'roar', 'gone': None}
WALK = []

ROBE = '#16768e'; ROBE_D = '#125a70'; HOOD = '#12627c'; TRIM = '#4fbcc0'; PALE = '#d0f4f0'; GOLD = '#c9a658'; GLOW = '#5cf0d8'

BODY = [(0.05, 2.5), (1.8, 1.9), (2.5, 2.7), (2.45, 3.5), (2.0, 5.2), (1.62, 7.0), (1.42, 8.2), (0.8, 8.9)]
SEGS = 36
SQ = 0.88

# per pose: lean, head pitch, halo power (spike extension), face ring size, lit palms,
#           upper arm (elbow, hand, palm direction), lower arm (elbow, hand, palm direction)   [for the +X side]
V = Vector
POSES = {
    'idle':    (0.0, 0.0, 0.0, 0.0, False, (V((2.6, 0.0, 8.8)), V((3.1, -0.7, 10.1)), V((0.2, -0.3, 1))), (V((2.5, -0.5, 6.9)), V((3.7, -1.3, 6.4)), V((0.3, -0.2, 1)))),
    'windup':  (-0.07, -0.22, 0.5, 0.5, True, (V((2.4, 0.1, 9.6)), V((1.9, -0.3, 11.2)), V((-0.2, -0.2, 1))), (V((2.2, -1.0, 6.9)), V((0.95, -2.3, 7.3)), V((-0.4, 0, 1)))),
    'cast0':   (0.1, 0.05, 1.0, 1.0, True, (V((2.6, 0.0, 9.4)), V((3.7, -0.5, 10.7)), V((0.5, -0.4, 1))), (V((2.2, -1.2, 7.4)), V((2.5, -2.7, 7.9)), V((0.2, -1, 0.5)))),
    'cast1':   (0.1, 0.05, 1.0, 1.0, True, (V((2.2, -0.5, 9.9)), V((1.7, -1.9, 11.0)), V((0, -0.8, 0.8))), (V((2.9, -0.5, 7.3)), V((4.1, -0.9, 7.6)), V((0.6, -0.3, 1)))),
    'recover': (0.13, 0.42, -0.6, -0.4, False, (V((2.5, -0.1, 7.6)), V((2.7, -0.5, 6.4)), V((0.1, -0.2, -1))), (V((2.1, -0.4, 6.6)), V((2.3, -0.7, 5.2)), V((0, -0.2, -1)))),
    'roar':    (-0.08, -0.5, 1.5, 1.6, True, (V((2.7, 0.5, 9.7)), V((4.0, 0.6, 11.0)), V((0.5, 0, 1))), (V((2.9, 0.1, 7.6)), V((4.3, 0.0, 8.3)), V((0.6, -0.2, 1)))),
}


def _body_r(z):
    return float(np.interp(z, [q[1] for q in BODY], [q[0] for q in BODY]))


def build(root, p):
    pose = p.get('pose', 'idle')
    lean, pitch, power, ringk, lit, upper, lower = POSES[pose]
    flare = 0.35 if pose == 'roar' else 0.0
    sweep = {'cast0': 0.4, 'cast1': 0.4, 'roar': -0.3, 'recover': 0.25}.get(pose, 0.1)
    robe = mat(ROBE, 0.7, sheen=0.15, tex=0.8, ground=0.12); robe_d = mat(ROBE_D, 0.75, sheen=0.1, ground=0.1)
    hood = mat(HOOD, 0.65, sheen=0.15, tex=0.7, ground=0); trim = mat(TRIM, 0.6, sheen=0.15, ground=0)
    pale = mat(PALE, 0.5, ground=0); gold = mat(GOLD, 0.4, metal=0.5, ground=0)
    soft = glow(GLOW, 1.2, base='#2aa89a')

    piv = node('piv', root, (0, 0, 4.5), (lean, 0, 0))
    body = node('body', piv, (0, 0, -4.5))

    # ---- robe: a tall bell fraying into long tatters
    def fray(x, y, z, a, i):
        s = int(round(a / math.tau * SEGS)) % SEGS
        k = max(0.0, 1 - (z - 1.9) / 2.6)
        if i == 1:
            t = s % 4
            z += (-1.3, -0.45, 0.25, -0.45)[t] * (1.0 + 0.25 * math.sin(s * 2.3))
            if t == 0: x *= 0.84; y *= 0.84
        f = 1 + (0.07 * math.sin(a * 9) + 0.03 * math.sin(a * 4 + 1)) * (0.3 + k) + flare * k
        return (x * f, y * f + k * sweep * 0.5 * (0.6 + 0.4 * math.sin(s * 1.7)), z)
    lathe(robe, BODY, parent=body, segs=SEGS, squash=(1, SQ), deform=fray, subsurf=1)
    for i, a in enumerate(np.linspace(0, math.tau, 9, endpoint=False)):
        a += 0.3
        bx, by = math.sin(a) * 1.15, -math.cos(a) * 1.0
        L = 1.4 + 0.5 * math.sin(i * 2.1)
        tube(robe_d, [(bx, by, 2.6), (bx * 1.0, by * 1.0 + sweep * 0.3, 1.7), (bx * 0.8, by * 0.8 + sweep * 0.8, 2.15 - L * 0.9)], [0.55, 0.42, 0.04], parent=body, flat=0.5)

    # bands of light: a stole down the front and two hoops round the skirt
    def stole(u, v):
        z = 8.0 - v * 5.6; a = (u - 0.5) * 0.14
        r = _body_r(z) * 1.05 + 0.04
        return (math.sin(a) * r, -math.cos(a) * r * SQ, z)
    surface(soft, stole, 3, 14, thickness=0.06, parent=body)
    for z, sag, wid in ((5.0, 0.55, 1.25), (2.95, 0.5, 1.45)):                  # sagging across the front only
        pts = []
        for t in np.linspace(-1, 1, 13):
            zz = z - sag * (1 - t * t); r = _body_r(zz) * (1.07 + flare * max(0.0, 1 - (zz - 1.9) / 2.6)) + 0.03
            pts.append((math.sin(t * wid) * r, -math.cos(t * wid) * r * SQ, zz))
        tube(soft, pts, 0.07, parent=body, res=2, segs=6)
    # mantle with a scalloped edge, pendant
    lathe(trim, [(2.0, 7.25), (2.08, 7.6), (1.62, 8.45), (0.9, 9.0)], parent=body, segs=SEGS, squash=(1, 0.9), subsurf=1,
          deform=lambda x, y, z, a, i: (x, y, z - (0.3 * abs(math.sin(a * 4.5)) if i == 0 else 0)))
    torus(gold, 2.02, 0.09, parent=body, loc=(0, 0, 7.5), scale=(1, 0.9, 1), segs=36, msegs=6)
    ball(gold, (0.4, 0.16, 0.4), parent=body, loc=(0, -1.86, 7.5))
    ball(glow(GLOW, 3.0), (0.22, 0.1, 0.22), parent=body, loc=(0, -1.99, 7.5))
    anchor('core', body, (0, -2.0, 7.5))
    # gold girdle with a drowned bell on a chain, kelp caught on the shoulders
    torus(gold, _body_r(6.3) * 1.04, 0.1, parent=body, loc=(0, 0, 6.3), scale=(1, SQ, 1), rot=(0.06, 0, 0), segs=36, msegs=6)
    tube(gold, [(1.25, -1.2, 6.25), (1.5, -1.45, 5.6), (1.5, -1.45, 5.1)], 0.06, parent=body)
    lathe(gold, [(0.34, 0), (0.4, 0.08), (0.27, 0.42), (0.08, 0.6)], parent=body, loc=(1.5, -1.45, 4.55), segs=12)
    kelp = mat('#3f8a52', 0.6, ground=0.1)
    for (sx, sy, top, L, w) in [(-1.7, 0.7, 7.7, 3.4, 0.2), (1.2, 1.3, 7.7, 2.6, 0.17), (1.85, -0.3, 7.6, 2.2, 0.16), (-1.3, -1.2, 7.5, 1.8, 0.15)]:
        tube(kelp, [(sx, sy, top), (sx * 1.2, sy * 1.2 + sweep * 0.2, top - L * 0.45), (sx * 1.22 + 0.2, sy * 1.25 + sweep * 0.5, top - L * 0.8), (sx * 1.2, sy * 1.2 + sweep * 0.8, top - L)],
             [w, w * 1.2, w, 0.04], parent=body, flat=0.35)
    # two long ribbons drifting from the back of the mantle
    for side in (-1, 1):
        tube(trim, [(side * 0.9, 1.3, 8.4), (side * 2.0, 2.0 + sweep, 6.6), (side * 2.6, 2.4 + sweep * 1.5, 4.4), (side * 2.2, 2.9 + sweep * 2, 2.6)],
             [0.32, 0.36, 0.3, 0.05], parent=body, flat=0.22)

    # ---- four arms
    def arm(name, side, el, hand, palm, bell):
        el = Vector((el.x * side, el.y, el.z)); hand = Vector((hand.x * side, hand.y, hand.z))
        palm = Vector((palm.x * side, palm.y, palm.z)).normalized()
        sh = Vector((side * 1.35, 0, 8.3 if bell else 8.55))
        d = (hand - el).normalized()
        if bell:
            tube(robe, [sh, el, hand - d * 0.35], [0.55, 0.52, 0.8], parent=body, segs=14)
            tube(robe_d, [hand - d * 0.7, hand - d * 0.28], [0.58, 0.7], parent=body, res=1, caps=False)
            w = hand - d * 0.7
            tube(robe, [w + Vector((0, 0, -0.3)), w + Vector((side * 0.1, sweep * 0.4, -1.3)), w + Vector((side * 0.1, sweep * 0.9, -2.2))], [0.52, 0.36, 0.04], parent=body, flat=0.5)
        else:
            tube(robe_d, [sh, el, hand - d * 0.3], [0.5, 0.42, 0.34], parent=body, segs=12)
            torus(gold, 0.37, 0.11, parent=body, loc=hand - d * 0.5, rot=d.to_track_quat('Z', 'Y').to_euler(), segs=14, msegs=6)
        ball(pale, 0.42, parent=body, loc=hand)
        perp = palm.cross(Vector((0, 1, 0)))
        perp = Vector((1, 0, 0)) if perp.length < 0.2 else perp.normalized()
        for k in (-1.5, -0.5, 0.5, 1.5):
            spike(pale, hand + perp * k * 0.16, hand + perp * k * 0.36 + palm * (0.95 - abs(k) * 0.1), 0.11, parent=body, bend=tuple(-d * 0.1))
        if lit:
            ball(glow(GLOW, 2.6), 0.34, parent=body, loc=hand + palm * 0.75, segs=12)
        anchor(name, body, hand + palm * 0.75)
    for side in (-1, 1):
        arm('handU' + ('L' if side > 0 else 'R'), side, *upper, bell=False)
        arm('handL' + ('L' if side > 0 else 'R'), side, *lower, bell=True)

    # ---- the hollow hood
    head = node('head', body, (0, -0.1, 9.4), (pitch, 0, 0), scale=1.12)
    h = lathe(hood, [(0.9, -1.4), (1.5, -0.8), (1.68, 0.0), (1.56, 0.9), (1.18, 1.7), (0.62, 2.35), (0.08, 2.8)], parent=head, segs=SEGS, subsurf=1,
              deform=lambda x, y, z, a, i: (x, y + 0.07 * max(0, z) ** 2, z))
    cut(h, ball(None, (1.08, 1.2, 1.22), parent=head, loc=(0, -1.3, -0.05)))
    ball(mat('#03080a', 0.95, spec=0.0, tex=0, ground=0), (1.4, 1.2, 1.42), parent=head, loc=(0, 0.25, -0.05))
    torus(trim, 1.14, 0.12, parent=head, loc=(0, -1.0, -0.05), rot=(math.pi / 2, 0, 0), scale=(0.97, 1.08, 1), segs=32)
    rr = 0.5 + 0.13 * ringk
    torus(glow(GLOW, 4.0 + max(0, ringk)), rr, 0.1, parent=head, loc=(0, -1.12, -0.05), rot=(math.pi / 2, 0, 0), segs=28)
    anchor('face', head, (0, -1.15, -0.05))

    # ---- spiked halo standing behind the head
    halo = node('halo', body, (0, 1.15, 9.45), (-0.06, 0, 0))
    hm = glow(GLOW, 2.0 if power >= 0 else 0.9, base='#2aa89a')
    torus(hm, 2.8, 0.12, parent=halo, rot=(math.pi / 2, 0, 0), segs=48, msegs=8)
    torus(hm, 2.45, 0.05, parent=halo, rot=(math.pi / 2, 0, 0), segs=48, msegs=6)
    for i in range(12):
        a = i / 12 * math.tau
        L = max(0.3, 0.8 + (i % 2) * 0.7 + power * 0.35)
        ca, sa = math.sin(a), math.cos(a)
        tube(hm, [(ca * 2.8, 0, sa * 2.8), (ca * (2.8 + L * 0.5), 0, sa * (2.8 + L * 0.5)), (ca * (2.8 + L), 0, sa * (2.8 + L))], [0.18, 0.12, 0.02], parent=halo, segs=8)
    anchor('halo', halo, (0, 0, 0))
