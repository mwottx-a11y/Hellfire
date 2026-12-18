"""Brimstone Eye (seer), chibi style (see STYLE.md): a floating round pink cyclops. One huge lashy eye fills its face,
a little fanged mouth sits under it, a lilac armour cap with a gold trim and a tiny tilted crown sits on top,
bolted fins flare at its sides and chubby tendrils with glowing tips dangle below.

It never walks: the game bobs the sprite itself, so the model only floats at a fixed height (orb centre about
35 px above the ground, tendril tips just clear of the floor).

Frames
  idle    eye half-lidded and smug, tendrils hanging loose.
  windup  charging (0.7 s): lids clamp down to a hot glaring slit, the orb rears back, the fins flare and the
          tendrils clench up and forwards like a claw.
  attack  firing: eye snapped wide open, the iris blazes round a pin-prick pupil, mouth wide, the orb kicks forwards
          and the tendrils are blown out sideways.
  hit     (new) wince: eye squeezed shut, squashed.

Anchors
  eye     the pupil (bullets and beams should originate here; also the place for the charge glow).

Keep drawing live on top: the charge glow during windup (drawGlow at 'eye'), any beam / muzzle flash on attack.
"""
import math
from lib import *

SPEC = dict(id='seer', span=76, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict()), ('windup', dict(charge=1.0)), ('attack', dict(fire=1.0)), ('hit', dict(hit=1.0))]
STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = []

FLESH = '#e060b8'; FLESH_D = '#a03a92'; STEEL = '#9a8ad0'; STEEL_D = '#6a5aa8'; GOLD = '#ffd060'; PINK = '#f048c8'
BROW = '#4a1040'
CZ = 3.55     # height of the orb centre
RO = 1.55     # orb radius


def build(root, p):
    charge = p.get('charge', 0.0); fire = p.get('fire', 0.0); hit = p.get('hit', 0.0)
    flesh = mat(FLESH, 0.45, coat=0.3, tex=0.2, ground=0); flesh_d = mat(FLESH_D, 0.5, coat=0.2, tex=0.2, ground=0)
    steel = mat(STEEL, 0.35, metal=0.4, tex=0.1, ground=0); steel_d = mat(STEEL_D, 0.45, metal=0.35, tex=0.1, ground=0)
    gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0)

    tilt = -0.22 - charge * 0.2 + fire * 0.16 - hit * 0.15
    sq = (1 + 0.08 * hit, 1 + 0.08 * hit, 1 - 0.12 * hit)
    orb = node('orb', root, (0, charge * 0.25 - fire * 0.3 + hit * 0.25, CZ + charge * 0.12 - fire * 0.05), (tilt, 0, 0), sq)
    ball(flesh, RO, parent=orb, segs=40)

    # armour cap with a gold trim, and a tiny crown perched on it at an angle
    RA = RO + 0.06
    cap = [(RA * math.cos(math.radians(a)), RA * math.sin(math.radians(a))) for a in (46, 56, 66, 76, 84, 89)]
    lathe(steel, [(cap[0][0] - 0.2, cap[0][1] - 0.05)] + cap + [(0.02, RA + 0.01)], parent=orb, segs=36)
    torus(gold, cap[0][0] + 0.02, 0.08, parent=orb, loc=(0, 0, cap[0][1]))
    for a in range(-60, 61, 30):
        ball(gold, 0.07, parent=orb, loc=(math.sin(math.radians(a)) * (cap[0][0] + 0.06), -math.cos(math.radians(a)) * (cap[0][0] + 0.06), cap[0][1] + 0.12))
    cr = node('crown', orb, (0.35, 0.15, RA - 0.05), (0.1, 0.3, -0.15))
    torus(gold, 0.36, 0.08, parent=cr, segs=24)
    for k in range(5):
        a = k / 5 * math.tau
        spike(gold, (math.cos(a) * 0.36, math.sin(a) * 0.36, 0.02), (math.cos(a) * 0.4, math.sin(a) * 0.4, 0.38), 0.1, parent=cr)
        ball(glow(PINK, 2.5), 0.06, parent=cr, loc=(math.cos(a) * 0.4, math.sin(a) * 0.4, 0.4))
    # bolted fins that flare when it charges and snap out when it fires
    flare = charge * 0.55 + fire * 0.9
    for side in (-1, 1):
        fin = node('fin', orb, (side * (RO - 0.08), 0.15, 0.1), (0, -side * (0.25 + flare * 0.5), side * (-0.25 - flare * 0.15)))
        ball(steel, (0.18, 0.52, 0.55), parent=fin, loc=(side * 0.08, 0, 0))
        ball(gold, 0.12, parent=fin, loc=(side * 0.26, 0, 0))
        tube(steel_d, [(side * 0.1, 0.25, 0.2), (side * 0.42, 0.62, 0.5), (side * 0.58, 0.85, 1.05)], [0.26, 0.19, 0.03], parent=fin, flat=0.4, segs=10)
        tube(steel_d, [(side * 0.1, 0.3, -0.2), (side * 0.38, 0.7, -0.28), (side * 0.5, 1.0, -0.1)], [0.2, 0.15, 0.03], parent=fin, flat=0.4, segs=10)

    # the face: one huge eye and a little mouth
    f = Face(orb, (0, 0, 0), RO)
    ez = 0.2
    if hit:
        f.shape(ellipse(0, ez, 0.88, 0.62), flat('#f8d8f0', 0.5, emit=0.2), 'lid')
        f.stroke([(-0.62, ez + 0.08), (-0.3, ez - 0.06), (0, ez - 0.1), (0.3, ez - 0.06), (0.62, ez + 0.08)], 0.12)
        for side in (-1, 1):                                           # wince creases
            for k in (-1, 1):
                f.stroke([(side * 0.78, ez + k * 0.08), (side * 1.0, ez + k * 0.26)], 0.07, res=1)
        f.brow(0, ez + 0.78, 0.5, 0.0, 0.12, BROW, arch=-0.25)
        f.mouth(0, -0.92, 0.26, 0.12, 'wavy', width=0.07)
    else:
        lid = 0.3 - charge * 0.0 + (0.32 if charge else 0) - fire * 0.3
        tilt_e = 0.0 + charge * 0.5
        f.eye(0, ez, 0.86, 0.8, iris='#d42aa8', iris2='#ff7ad8', glowing=0.22 + charge * 0.35 + fire * 0.3, pupil='#2a0828',
              lid=lid, tilt=tilt_e, iris_size=0.66 + fire * 0.04, pupil_size=0.5 - fire * 0.3 + charge * 0.06, lash=0.0, shine=1.6)
        # one sweeping unibrow
        if charge:
            f.stroke([(-0.7, ez + 0.6), (0, ez + 0.36), (0.7, ez + 0.6)], 0.13, flat(BROW, 0.7, spec=0.05))
        else:
            f.brow(0, ez + 0.8 * (1 - 2 * lid) + 0.24, 0.5, 0.0, 0.12, BROW, arch=0.15 + fire * 0.2)
        if fire:
            f.mouth(0, -0.86, 0.3, 0.3, 'open', fangs=2, teeth=False, curve=0.2)
        elif charge:
            f.mouth(0, -0.86, 0.34, 0.14, 'open', teeth=True, tongue=False, curve=-0.25)
        else:
            f.mouth(0, -0.9, 0.24, 0.12, 'open', fangs=1, curve=0.6)
    f.blush(-0.72, -0.7, 0.2, 0.09, color='#ff9ad8'); f.blush(0.72, -0.7, 0.2, 0.09, color='#ff9ad8')
    anchor('eye', orb, tuple(f.at(0, ez, 0.1)))

    # chubby tendrils hanging plumb below
    hang = node('hang', root, (0, charge * 0.2 - fire * 0.2 + hit * 0.25, CZ + charge * 0.12))
    tip_glow = glow(PINK, 1.8 + charge * 1.5, base='#d040b0')
    spots = [(-0.9, 0.1, 0.0), (0.9, 0.1, 0.4), (-0.45, -0.5, 0.8), (0.45, -0.5, 1.3), (-0.42, 0.65, 2.0), (0.42, 0.65, 2.6), (0.0, 0.05, 3.3)]
    for i, (x, y, ph) in enumerate(spots):
        ln = 1.9 if i == 6 else 1.7 - 0.15 * (i % 2)
        z0 = -1.15
        s1, s2 = math.sin(ph * 2.1), math.cos(ph * 1.7)
        ox, oy = x / 0.9, y / 0.9
        pts = [(x, y, z0), (x * 1.12 + s1 * 0.12, y * 1.12 + s2 * 0.1, z0 - ln * 0.35), (x * 1.02 - s1 * 0.18, y * 1.02 - s2 * 0.14, z0 - ln * 0.7),
               (x * 1.2 + s1 * 0.2 + ox * 0.15, y * 1.2 + s2 * 0.1 - 0.1, z0 - ln)]
        if charge:
            pts = [(x, y, z0), (x * 1.45, y * 1.25 - 0.1, z0 - ln * 0.36), (x * 1.65, y * 1.15 - 0.5, z0 - ln * 0.66), (x * 1.3, y * 0.9 - 1.05, z0 - ln * 0.6 + 0.25 * (i % 2))]
        if fire:
            pts = [(x, y, z0), (x * 1.45 + ox * 0.25, y * 1.45 + oy * 0.25 + 0.15, z0 - ln * 0.3),
                   (x * 1.6 + ox * 0.7, y * 1.6 + oy * 0.55 + 0.35, z0 - ln * 0.52), (x * 1.65 + ox * 0.95, y * 1.65 + oy * 0.75 + 0.5, z0 - ln * 0.56)]
        if hit:
            pts = [(q[0] * 1.1, q[1] + 0.15 * k, q[2] + 0.1 * k) for k, q in enumerate(pts)]
        tube(flesh_d if i % 2 else flesh, pts, [0.3, 0.24, 0.18, 0.12], parent=hang, segs=12)
        ball(tip_glow, 0.15, parent=hang, loc=pts[-1])
