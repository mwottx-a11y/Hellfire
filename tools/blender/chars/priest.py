"""Bone Priest (priest), chibi style (see STYLE.md): a little skeleton priest with a big round skull under a tall violet
mitre, violet glowing eyes in dark sockets and a stitched toothy grin, in a violet robe with a gold-trimmed capelet,
bony toes peeking out under the hem. He leans on a staff topped with a small grinning skull in a crescent of horn.
Summons imps and throws homing orbs.

Frames
  idle          standing, staff planted, free hand held up in a crooked blessing.
  walk0..walk3  shuffling walk: robe hem swings, bony toes peek out, the staff is lifted and planted.
                Suggested speed: about 5 frames per second.
  windup        the invocation (0.7 s): rears back, staff hoisted, free hand clawing at the sky, mouth open.
  attack        the cast: lunges forwards and thrusts the staff head at the target, free arm flung back, mouth wide.
  hit           (new) wince: >_< eyes glowing in the sockets, squashed, mitre knocked askew.

Anchors
  staff   centre of the skull on top of the staff (orb bullets and the summon flash start here).
  hand    the free (left) hand.

Keep drawing live on top: the staff glow (drawGlow at 'staff', bigger while casting), the summon ring and the orbs.
"""
import math
from lib import *

SPEC = dict(id='priest', span=90, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(cast=1.0)), ('attack', dict(strike=1.0)), ('hit', dict(hit=1.0))]
STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

ROBE = '#7a38b8'; ROBE_D = '#542a8a'; MANTLE = '#a462e8'; BONE = '#fff0dc'; BONE_D = '#d8c0a8'; GOLD = '#ffd060'
VIOLET = '#b848f0'; LILAC = '#e0a0ff'; WOOD = '#7a5040'; SOCKET = '#2a0c3a'
S = 1.22
PROFILE = [(0.95, 0.0), (1.08, 0.1), (1.02, 0.5), (0.86, 1.15), (0.7, 1.7), (0.42, 2.02), (0.15, 2.12)]
HEAD_R = (1.02, 0.94, 0.96)


def _robe_r(z):
    return float(np.interp(z, [q[1] for q in PROFILE], [q[0] for q in PROFILE]))


def _skull(parent, loc, s, rot=(0, 0, 0), jaw=0.0, eyes=None):
    """A small cute skull facing -Y, about 2*s wide, with a stitched grin."""
    bone = mat(BONE, 0.45, spec=0.3, tex=0.1, ground=0)
    n = node('skull', parent, loc, rot, s)
    ball(bone, (1.0, 0.92, 0.92), parent=n, segs=28)
    ball(bone, (0.6, 0.45, 0.32), parent=n, loc=(0, -0.42, -0.62 - jaw * 0.15))
    f = Face(n, (0, 0, 0), (1.0, 0.92, 0.92))
    for side in (-1, 1):
        f.shape(ellipse(side * 0.4, -0.05, 0.3, 0.33), flat(SOCKET, 0.8, spec=0.0), 'socket')
        f.shape(ellipse(side * 0.4, -0.08, 0.14, 0.16), eyes or glow(VIOLET, 3.0), 'glint')
    f.shape(np.array([(-0.08, -0.36), (0.08, -0.36), (0, -0.5)]), flat(SOCKET, 0.8, spec=0.0), 'nose')
    return n


def build(root, p):
    walk = p.get('walk'); cast = p.get('cast', 0.0); strike = p.get('strike', 0.0); hit = p.get('hit', 0.0)
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    s = math.sin(ph) * amp; c = math.cos(ph) * amp
    bob = abs(s) * 0.12

    robe = mat(ROBE, 0.6, sheen=0.5, tex=0.15, ground=0.2); robe_d = mat(ROBE_D, 0.6, sheen=0.4, tex=0.15, ground=0.2)
    mantle = mat(MANTLE, 0.55, sheen=0.5, tex=0.1, ground=0); bone = mat(BONE, 0.45, spec=0.3, tex=0.1, ground=0)
    bone_d = mat(BONE_D, 0.5, tex=0.1, ground=0); gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0)
    wood = mat(WOOD, 0.6, tex=0.2, ground=0); violet = glow(VIOLET, 2.6, base='#9a38d0')

    g = node('g', root, (0, hit * 0.2, 0), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    for side in (-1, 1):                                              # bony toes under the hem
        fo = s * side
        for k in (-1, 0, 1):
            ball(bone_d, (0.09, 0.15, 0.08), parent=g, loc=(side * 0.42 + k * 0.12, -0.95 - fo * 0.35 - abs(k) * -0.04, 0.08 + max(0, fo) * 0.14))

    lean = 0.06 - cast * 0.22 + strike * 0.22 - hit * 0.2
    body = node('body', g, (0, cast * 0.15 - strike * 0.15, bob + hit * 0.08), (lean, s * 0.07, 0))

    def hem(x, y, z, a, i):
        k = max(0.0, 1 - z / 1.0)
        return (x, y + s * 0.3 * k * (x / 1.0) + strike * 0.3 * k - cast * 0.15 * k + hit * 0.25 * k, z + k * 0.05 * math.sin(a * 6) * 0)
    lathe(robe, PROFILE, parent=body, squash=(1, 0.9), subsurf=1, deform=hem, segs=32)
    torus(gold, 1.06, 0.07, parent=body, loc=(0, strike * 0.25 - cast * 0.12 + hit * 0.2, 0.14), scale=(1, 0.9, 1))
    # stole down the front ending in a tassel, and a rope belt with a dangling charm skull
    def stole(u, v):
        z = 1.95 - v * 1.65
        return ((u - 0.5) * 0.42, -(_robe_r(z) * 0.9 + 0.05) + hem(0, 0, z, 0, 0)[1], z)
    surface(mat(LILAC, 0.55, sheen=0.4, tex=0, ground=0), stole, 3, 8, thickness=0.05, parent=body)
    ball(gold, (0.12, 0.08, 0.16), parent=body, loc=(0, stole(0.5, 1)[1] - 0.03, 0.26))
    torus(mat('#e8c890', 0.7, tex=0, ground=0), _robe_r(1.1) + 0.02, 0.06, parent=body, loc=(0, 0, 1.1), scale=(1, 0.9, 1))
    limb(bone_d, (-0.55, -0.6, 1.08), (-0.62, -0.72, 0.8), 0.025, parent=body)
    _skull(body, (-0.62, -0.75, 0.66), 0.14, eyes=flat(SOCKET, 0.8))
    # capelet with a gold rim and a glowing brooch
    lathe(mantle, [(0.78, 1.45), (0.95, 1.5), (0.92, 1.72), (0.68, 1.98), (0.36, 2.12)], parent=body, squash=(1, 0.92), subsurf=1)
    torus(gold, 0.95, 0.055, parent=body, loc=(0, 0, 1.52), scale=(1, 0.92, 1))
    ball(gold, (0.14, 0.08, 0.14), parent=body, loc=(0, -0.86, 1.78))
    ball(violet, (0.08, 0.05, 0.08), parent=body, loc=(0, -0.92, 1.78))

    # staff in the right hand (+X)
    if walk is not None:
        H = (1.05, -0.45 - c * 0.25, 1.35 + max(0, -s) * 0.3); srot = (-c * 0.15, 0.06, 0)
    elif hit:
        H = (1.15, -0.2, 1.55); srot = (-0.3, 0.25, 0)
    else:
        H = (1.05 + cast * 0.05 - strike * 0.2, -0.45 + cast * 0.15 - strike * 0.2, 1.35 + cast * 0.5 + strike * 0.25)
        srot = (strike * 0.6 - cast * 0.1, 0.06 + cast * 0.12 - strike * 0.06, 0)
    staff = node('staff', body, H, srot)
    limb(wood, (0, 0, -1.4), (0, 0, 2.1), 0.075, 0.065, parent=staff)
    ball(gold, (0.1, 0.1, 0.08), parent=staff, loc=(0, 0, -1.38))
    for z in (1.9, 2.05):
        torus(gold, 0.09, 0.04, parent=staff, loc=(0, 0, z))
    for side in (-1, 1):                                              # crescent of horn cradling the skull
        spike(bone_d, (side * 0.08, 0.04, 2.05), (side * 0.48, 0.04, 3.05), 0.13, parent=staff, bend=(side * 0.32, 0, -0.2))
    _skull(staff, (0, -0.02, 2.5), 0.36, rot=(0.1, 0, 0), jaw=0.4 * (cast + strike), eyes=glow(LILAC, 4.0))
    anchor('staff', staff, (0, -0.05, 2.52))
    for k, dx in enumerate((-0.12, 0.12)):                            # swinging bone charms
        sw = c * 0.15 + strike * 0.25 - cast * 0.1
        limb(bone_d, (dx, 0, 1.95), (dx * 2.2, sw, 1.55 - k * 0.12), 0.02, parent=staff)
        ball(violet if k else bone, 0.07, parent=staff, loc=(dx * 2.2, sw, 1.5 - k * 0.12))

    # sleeves and bony hands
    def arm(side, hand, fingers):
        sh = Vector((side * 0.68, -0.02, 1.8)); hand = Vector(hand)
        el = (sh + hand) / 2 + Vector((side * 0.2, 0.15, -0.2))
        tube(robe_d, [tuple(sh), tuple(el), tuple(hand)], [0.2, 0.24, 0.3], parent=body, segs=12)
        torus(gold, 0.27, 0.045, parent=body, loc=tuple(hand), rot=(el - hand).to_track_quat('Z', 'Y').to_euler())
        d = (hand - el).normalized(); hp = hand + d * 0.18
        ball(bone, 0.15, parent=body, loc=tuple(hp))
        for fv in fingers:
            spike(bone, tuple(hp), tuple(hp + Vector(fv)), 0.05, parent=body)
        return hp
    arm(1, (H[0] - 0.05, H[1] + 0.05, H[2] - 0.05), [])
    limb(bone, (H[0] - 0.1, H[1] - 0.02, H[2] - 0.1), (H[0] + 0.1, H[1] - 0.08, H[2] + 0.08), 0.09, parent=body)
    if cast:
        hl, fing = (-1.15, -0.5, 3.25), [(-0.2, -0.08, 0.3), (-0.05, -0.1, 0.36), (0.1, -0.08, 0.32), (0.22, 0, 0.18)]
    elif strike:
        hl, fing = (-1.35, 0.45, 1.75), [(-0.32, 0.08, 0.08), (-0.3, 0.14, -0.08), (-0.28, 0, 0.2)]
    elif hit:
        hl, fing = (-1.25, -0.1, 2.3), [(-0.1, 0, 0.3), (0.05, 0, 0.32), (-0.22, 0, 0.2)]
    else:
        hl, fing = (-0.75, -0.8 + c * 0.15, 1.7 + abs(s) * 0.04), [(-0.06, -0.08, 0.32), (0.06, -0.1, 0.34), (0.17, -0.14, 0.14)]
    anchor('hand', body, tuple(arm(-1, hl, fing)))

    # the big skull head and the mitre
    head = node('head', body, (0, -0.12 - strike * 0.25, 2.88 - strike * 0.08), (-0.06 - cast * 0.3 + strike * 0.15 - lean * 0.5 - hit * 0.1, -s * 0.08, hit * 0.15))
    ball(bone, HEAD_R, parent=head, segs=36)
    jaw = cast * 0.6 + strike * 1.0
    ball(bone, (0.62, 0.5, 0.34), parent=head, loc=(0, -0.42, -0.66 - jaw * 0.1))
    for side in (-1, 1):
        ball(bone, (0.26, 0.26, 0.2), parent=head, loc=(side * 0.6, -0.5, -0.36))
    f = Face(head, (0, 0, 0), HEAD_R)
    for side in (-1, 1):
        f.shape(ellipse(side * 0.38, -0.06, 0.33, 0.37, rot=side * 0.12), flat(SOCKET, 0.8, spec=0.0), 'socket')
    if hit:
        f.ink = glow(VIOLET, 3.0)
        for side in (-1, 1):
            f.closed(side * 0.38, -0.06, 0.18, 0.2, '>' if side < 0 else '<', width=0.085)
        f.ink = flat('#2a1430', 0.7, spec=0.05)
    else:
        lid, tilt, look = (0.0, -0.1, (0, 0.5)) if cast else (0.2, 0.55, (0, -0.2)) if strike else (0.18, -0.3, (0, 0))
        for side in (-1, 1):
            f.eye(side * 0.38, -0.06, 0.27, 0.3, iris=VIOLET, iris2=LILAC, glowing=0.6 + cast * 0.5, pupil='#2a0838', sclera=SOCKET, shade=None,
                  lid=lid, tilt=tilt, look=look, iris_size=0.72, pupil_size=0.42, lash=0.0)
    f.shape(np.array([(-0.08, -0.4), (0.08, -0.4), (0, -0.53)]), flat(SOCKET, 0.8, spec=0.0), 'nose')
    f.blush(-0.68, -0.4, 0.14, 0.07, color='#d890ff'); f.blush(0.68, -0.4, 0.14, 0.07, color='#d890ff')
    mf = Face(head, (0, -0.42, -0.66 - jaw * 0.1), (0.62, 0.5, 0.34))
    if jaw > 0.3:
        mf.mouth(0, 0.05, 0.3, 0.18 + jaw * 0.1, 'open', teeth=True, tongue=False, curve=0.15, inside=SOCKET)
    else:
        mf.mouth(0, 0.02, 0.36, 0.12, 'smile' if not hit else 'wavy', width=0.05)
        for k in range(-2, 3):                                        # stitched teeth
            mf.stroke([(k * 0.12, 0.08 - abs(k) * 0.005), (k * 0.12, -0.08 + abs(k) * 0.012)], 0.035, res=1)
    # the tall mitre, knocked askew when hit
    def pinch(x, y, z, a, i):
        k = min(1.0, max(0.0, z / 1.9))
        return (x, y * (0.92 - 0.6 * k) + 0.1 * k, z)
    m = node('mitre', head, (0.0, 0.08, 0.66), (-0.12, hit * 0.3, 0))
    lathe(robe, [(0.72, 0.0), (0.82, 0.18), (0.86, 0.6), (0.7, 1.12), (0.4, 1.6), (0.03, 1.95)], parent=m, deform=pinch, subsurf=1, segs=28)
    torus(gold, 0.8, 0.09, parent=m, loc=(0, 0, 0.12), scale=(1, 0.92, 1))
    tube(gold, [pinch(0, -0.8, 0.2, 0, 0), pinch(0, -0.87, 0.6, 0, 0), pinch(0, -0.7, 1.12, 0, 0), pinch(0, -0.4, 1.6, 0, 0), pinch(0, -0.05, 1.92, 0, 0)], 0.06, parent=m, segs=8)
    ball(violet, (0.13, 0.07, 0.15), parent=m, loc=(0, pinch(0, -0.88, 0.75, 0, 0)[1] - 0.05, 0.75))
    ball(gold, 0.09, parent=m, loc=(0, 0.2, 2.0))
    for side in (-1, 1):
        fl = s * 0.15 + strike * 0.45 - cast * 0.3
        tube(mat(LILAC, 0.55, sheen=0.4, tex=0, ground=0), [(side * 0.32, 0.55, 0.1), (side * 0.4, 0.82 + fl * 0.4, -0.45), (side * 0.44, 0.82 + fl, -1.05)], [0.12, 0.13, 0.15], parent=m, flat=0.3, segs=8)
