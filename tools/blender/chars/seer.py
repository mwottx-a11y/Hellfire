"""Brimstone Eye (seer): a floating armoured orb that is one huge eye, with dangling tendrils.

It never walks: the game bobs the sprite itself, so the model only floats at a fixed height (orb centre about
35 px above the ground, tendril tips just clear of the floor).

Frames
  idle    eye half-lidded and watchful, tendrils hanging loose.
  windup  charging (0.7 s): armoured lids clamp down to a hot slit, the orb rears back, the side fins flare and
          the tendrils clench up and forwards like a claw.
  attack  firing: lids snap wide open, the iris blazes around a pin-prick pupil, the orb kicks forwards and the
          tendrils are blown out sideways.

STATES maps e.state to a frame. WALK is empty (it does not move; no walk-cycle speed).

Anchors
  eye     the pupil (bullets and beams should originate here; also the place for the charge glow).

Keep drawing live on top: the growing charge glow during windup (drawGlow at 'eye'), any beam / muzzle flash on
attack, and the bullets. The soft magenta halo around the iris is baked in, so the big idle drawGlow can be
dropped or made much fainter.
"""
import math
from lib import *

SPEC = dict(id='seer', span=76, density=2.2)

FRAMES = [('idle', dict()), ('windup', dict(charge=1.0)), ('attack', dict(fire=1.0))]
STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = []

FLESH = '#6a3a86'; FLESH_D = '#4a2862'; STEEL = '#8a7aa2'; STEEL_D = '#5c4e74'; GOLD = '#f0c860'
SCLERA = '#f4eaff'; MAGENTA = '#f06bff'

CZ = 3.6      # height of the orb centre
RO = 1.6      # orb radius
EC = (0, -0.68, 0.0); ER = 1.3  # eyeball centre and radius (in orb space)


def _lid(material, lo, hi, r, parent, name, nu=17, nv=9, half=68, thickness=0.12, peak=0.0):
    """Armoured eyelid: a patch of a sphere around the eyeball, hinged on the X axis.
    lo..hi are degrees above the forward (-Y) direction; `peak` lowers the centre of the free edge (a frown)."""
    def fn(u, v):
        th = R(-half + 2 * half * u)
        edge = lo - peak * math.cos(th) ** 2 * (1 if hi > lo else -1)
        ph = R(edge + (hi - edge) * v)
        return (EC[0] + r * math.sin(th), EC[1] - r * math.cos(th) * math.cos(ph), EC[2] + r * math.cos(th) * math.sin(ph))
    return surface(material, fn, nu, nv, thickness=thickness, parent=parent, name=name, subsurf=1)


def _lid_rim(material, edge, r, parent, half=62, peak=0.0, sign=1, rad=0.085):
    pts = []
    for i in range(13):
        th = R(-half + 2 * half * i / 12)
        ph = R(edge - sign * peak * math.cos(th) ** 2)
        pts.append((EC[0] + r * math.sin(th), EC[1] - r * math.cos(th) * math.cos(ph), EC[2] + r * math.cos(th) * math.sin(ph)))
    return tube(material, pts, rad, parent=parent, res=3, segs=8)


def build(root, p):
    charge = p.get('charge', 0.0); fire = p.get('fire', 0.0)
    flesh = mat(FLESH, 0.5, coat=0.3); flesh_d = mat(FLESH_D, 0.55)
    steel = mat(STEEL, 0.38, metal=0.55, tex=0.7); steel_d = mat(STEEL_D, 0.45, metal=0.5, tex=0.7)
    gold = mat(GOLD, 0.3, metal=0.85, tex=0.2, ground=0)

    # the orb leans back a little so the eye looks up at the camera; it rears on windup and kicks forward on fire
    tilt = -0.30 - charge * 0.22 + fire * 0.16
    orb = node('orb', root, (0, charge * 0.25 - fire * 0.3, CZ + charge * 0.12 - fire * 0.05), (tilt, 0, 0))
    ball(flesh, RO, parent=orb, segs=32)

    # --- armour: skull cap, chin bowl, gold trims, crest spike -------------------------------------------
    RA = RO + 0.1
    cap = [(RA * math.cos(R(a)), RA * math.sin(R(a))) for a in (24, 34, 46, 58, 70, 80, 88)]
    lathe(steel, [(RA * math.cos(R(24)) - 0.25, RA * math.sin(R(24)) - 0.05)] + cap + [(0.02, RA + 0.01)], parent=orb, segs=32)
    torus(gold, RA * math.cos(R(24)) + 0.02, 0.09, parent=orb, loc=(0, 0, RA * math.sin(R(24))))
    bowl = [(RA * math.cos(R(a)), RA * math.sin(R(a))) for a in (-88, -78, -66, -54, -44, -36)]
    lathe(steel_d, [(0.02, -RA - 0.01)] + bowl + [(RA * math.cos(R(-36)) - 0.25, RA * math.sin(R(-36)) + 0.05)], parent=orb, segs=32)
    torus(gold, RA * math.cos(R(-36)) + 0.02, 0.08, parent=orb, loc=(0, 0, RA * math.sin(R(-36))))
    # crest: one tall gold spike flanked by two small ones
    spike(gold, (0, 0.05, RA - 0.12), (0, 0.22, RA + 0.9), 0.3, parent=orb, bend=(0, -0.05, 0))
    for side in (-1, 1):
        spike(gold, (side * 0.62, 0.1, RA - 0.32), (side * 1.02, 0.22, RA + 0.3), 0.19, parent=orb, bend=(side * 0.04, 0, 0.06))
    # riveted seam over the top of the cap, and plates down the spine
    for a in (40, 62, 118, 140):
        ball(gold, 0.1, parent=orb, loc=(0, -RA * math.cos(R(a)) * 1.0, RA * math.sin(R(a)) + 0.01))
    for k, a in enumerate((28, 2, -24)):
        b = (0, RA * math.cos(R(a)) - 0.1, RA * math.sin(R(a)))
        t = (0, (RA + 0.62 - k * 0.1) * math.cos(R(a - 10)), (RA + 0.62 - k * 0.1) * math.sin(R(a - 10)))
        tube(steel_d, [b, t], [0.3, 0.03], parent=orb, res=1, flat=0.45, segs=10)
    # ember vent glowing between the back plates
    ball(glow(MAGENTA, 1.6, base='#8a3aa0'), (0.2, 0.12, 0.34), parent=orb, loc=(0.34, RO * 0.93, 0.12), rot=(0.1, 0, -0.25))
    ball(glow(MAGENTA, 1.6, base='#8a3aa0'), (0.2, 0.12, 0.34), parent=orb, loc=(-0.34, RO * 0.93, 0.12), rot=(0.1, 0, 0.25))

    # side fins: bolted cheek plates that flare when it charges and snap out when it fires
    flare = charge * 0.55 + fire * 0.9
    for side in (-1, 1):
        fin = node('fin', orb, (side * (RO - 0.08), 0.15, 0.05), (0, -side * (0.25 + flare * 0.5), side * (-0.25 - flare * 0.15)))
        ball(steel, (0.2, 0.62, 0.66), parent=fin, loc=(side * 0.1, 0, 0))
        ball(gold, 0.15, parent=fin, loc=(side * 0.3, 0, 0))
        tube(steel_d, [(side * 0.12, 0.3, 0.2), (side * 0.5, 0.75, 0.55), (side * 0.72, 1.0, 1.25)], [0.3, 0.22, 0.03], parent=fin, flat=0.4, segs=10)
        tube(steel_d, [(side * 0.12, 0.35, -0.2), (side * 0.45, 0.8, -0.3), (side * 0.6, 1.2, -0.1)], [0.24, 0.17, 0.03], parent=fin, flat=0.4, segs=10)

    # --- the eye ------------------------------------------------------------------------------------------
    ball(mat(SCLERA, 0.25, coat=0.6, tex=0.15, ground=0), ER, parent=orb, loc=EC, segs=32)
    # blood-shot ring where the eyeball meets the socket
    torus(mat('#b04a9a', 0.5, tex=0), 1.36, 0.2, parent=orb, loc=(0, EC[1] + 0.5, 0), rot=(math.pi / 2, 0, 0))
    fy = EC[1] - ER                                   # front pole of the eyeball
    ir = 0.66 + fire * 0.1 - charge * 0.04
    ball(glow(MAGENTA, 2.0 + charge * 1.4 + fire * 0.3, base='#a03cc0'), (ir, 0.26, ir), parent=orb, loc=(0, fy + 0.16, 0), segs=28)
    torus(mat('#7a1c9a', 0.4, tex=0, ground=0), ir - 0.02, 0.07, parent=orb, loc=(0, fy + 0.2, 0), rot=(math.pi / 2, 0, 0))
    pw = 0.17 + charge * 0.15 - fire * 0.07; phh = 0.46 - fire * 0.1
    ball(mat('#12041a', 0.2, tex=0, ground=0, coat=1.0), (pw, 0.1, phh), parent=orb, loc=(0, fy - 0.06, 0))
    if fire:   # white-hot ring around the pin-prick pupil
        torus(glow('#ffe0ff', 3.5), 0.3, 0.06, parent=orb, loc=(0, fy - 0.02, 0), rot=(math.pi / 2, 0, 0), scale=(0.8, 1, 1.3))
    ball(glow('#ffffff', 1.2), (0.13, 0.06, 0.11), parent=orb, loc=(-0.3, fy + 0.02, 0.33))
    anchor('eye', orb, (0, fy - 0.15, 0))

    # armoured lids
    up = 40 - charge * 24 + fire * 28; lo = -34 + charge * 16 - fire * 22
    peak = 6 + charge * 4 - fire * 6
    _lid(steel, up, 118, ER + 0.1, orb, 'lid_up', peak=peak)
    hot = glow('#ff8cff', 3.0, base='#c060d0') if charge else gold      # the lid edges run hot while it charges
    _lid_rim(hot, up, ER + 0.13, orb, peak=peak, sign=1)
    _lid(steel_d, lo, -112, ER + 0.1, orb, 'lid_lo', peak=-peak * 0.3)
    _lid_rim(hot if charge else steel, lo, ER + 0.13, orb, peak=peak * 0.3, sign=1, rad=0.07)
    # heavy brow ridge riding on the upper lid
    _lid_rim(steel_d, up + 13, ER + 0.2, orb, half=50, peak=peak, sign=1, rad=0.15)

    # --- tendrils: hang plumb from the chin bowl (not tilted with the orb) -------------------------------
    hang = node('hang', root, (0, charge * 0.2 - fire * 0.2, CZ + charge * 0.12))
    tip_glow = glow(MAGENTA, 1.8 + charge * 1.5, base='#b050d0')
    spots = [(-0.95, 0.1, 0.0), (0.95, 0.1, 0.4), (-0.5, -0.55, 0.8), (0.5, -0.55, 1.3), (-0.45, 0.7, 2.0), (0.45, 0.7, 2.6), (0.0, 0.05, 3.3)]
    for i, (x, y, ph) in enumerate(spots):
        ln = 2.1 if i == 6 else 1.85 - 0.2 * (i % 2)
        z0 = -1.25
        s1, s2 = math.sin(ph * 2.1), math.cos(ph * 1.7)
        ox, oy = (x / 0.95, y / 0.95)
        # idle: lazy S-curves; windup: clenched forwards and up like a claw; attack: blown outwards
        pts = [(x, y, z0),
               (x * 1.15 + s1 * 0.12, y * 1.15 + s2 * 0.1, z0 - ln * 0.33),
               (x * 1.05 - s1 * 0.2, y * 1.05 - s2 * 0.16, z0 - ln * 0.68),
               (x * 1.25 + s1 * 0.22 + ox * 0.15, y * 1.25 + s2 * 0.12 - 0.12, z0 - ln)]
        if charge:
            pts = [(x, y, z0),
                   (x * 1.5, y * 1.3 - 0.1, z0 - ln * 0.36),
                   (x * 1.75, y * 1.2 - 0.55, z0 - ln * 0.66),
                   (x * 1.35, y * 0.9 - 1.15, z0 - ln * 0.6 + 0.25 * (i % 2))]
        if fire:
            pts = [(x, y, z0),
                   (x * 1.5 + ox * 0.25, y * 1.5 + oy * 0.25 + 0.15, z0 - ln * 0.3),
                   (x * 1.7 + ox * 0.75, y * 1.7 + oy * 0.6 + 0.35, z0 - ln * 0.52),
                   (x * 1.75 + ox * 1.0, y * 1.75 + oy * 0.8 + 0.5, z0 - ln * 0.56)]
        tube(flesh_d if i % 2 else flesh, pts, [0.24, 0.19, 0.14, 0.09], parent=hang, segs=10)
        ball(tip_glow, 0.14, parent=hang, loc=pts[-1])
