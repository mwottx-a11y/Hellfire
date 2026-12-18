"""Azhkar, the Ashen King (final boss), chibi style (see STYLE.md): a little tyrant king with a big head. An ash-pale
face with a cracked cheek, violet eyes glowing in dark sockets, sharp brows and a smug fanged smirk sits in a dark
armoured cowl under a spiked gold crown; an ermine collar, a big violet cape, round spiked pauldrons, a violet
heart-gem in his breastplate and an oversized rune-lit greatsword.

Frames
  idle          standing tall, scowling over a sharp-toothed grin, sword held upright at his right side.
  walk0..walk3  strutting stride, cape swaying, sword carried on the shoulder. Suggested speed: about 7 frames per second.
  windup        sword wound back high over the right shoulder in both hands, torso coiled, snarling: every sword
                attack (dash-slash, sword wave volley) starts here.
  slash         the cut delivered: deep lunge, blade swept down across his front to the lower left, cape flying.
  channel       levitating (the model itself is lifted a few px, so do not also raise the sprite; only add the small
                sine bob), sword held point-up before him in both hands, cape billowing: meteor rain and the crown
                of flames.
  recover       spent: down on one knee, leaning on the sword planted in front of him, panting. The damage window.
  roar          the enrage (phase change): feet planted wide, head thrown back, sword thrust at the sky, free hand
                clawed, mouth wide.
  hit           (new) wince: >_< eyes, squashed, knocked back.

Anchors
  crown   top centre of the crown: draw the live crown flame here (bigger in phase two).
  back    between the shoulder blades: origin of the phase-two flame wings.
  core    the heart-gem in the chest (pulsing glow).
  eyes    between the eyes (phase two can overlay white eyes here).
  blade   middle of the sword blade (sword glow, wave spawn).
  tip     sword tip.

Keep drawing live on top: the crown flame, the phase-two flame wings, the pulsing chest glow, the sword's glow and
slash / thrust streaks, telegraphs.
"""
import math
from lib import *
from mathutils import Matrix

SPEC = dict(id='azhkar', span=156, density=1.7, look='toon', samples=40, toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [(n, dict(pose=n)) for n in ('windup', 'slash', 'channel', 'recover', 'roar', 'hit')]
STATES = {'idle': 'idle', 'windup': 'windup', 'slash': 'slash', 'channel': 'channel', 'recover': 'recover', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

ARMOUR = '#6c5aaa'; ARMOUR_L = '#a08ee0'; ARMOUR_D = '#3e3470'; CAPE = '#8a2ad0'; CAPE_D = '#5a1c96'; GOLD = '#ffd060'
ASH = '#f4ecf6'; VIOLET = '#b848f0'; BLADE = '#dcd4f4'; LEATHER = '#5a3a4a'; SOCKET = '#1c0a26'; FUR = '#fffaf4'
S = 2.28
HIP = 0.95
HEAD_R = (1.12, 1.0, 1.06)


def _v(x):
    return Vector(x)


def _ik(a, c, l1, l2, pole):
    a, c = _v(a), _v(c)
    d = c - a; L = max(1e-4, d.length); u = d / L
    L = min(L, (l1 + l2) * 0.999)
    along = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(0.0, l1 * l1 - along * along))
    pv = _v(pole); pv = pv - u * pv.dot(u)
    if pv.length < 1e-4: pv = Vector((0, 0, -1))
    pv.normalize()
    return a + u * along + pv * h


def _orient(d, b):
    z = _v(d).normalized(); x = _v(b); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_euler()


def _sword(parent, loc, rot, M):
    """Greatsword: grip at the origin, blade along local +Z, flat of the blade in the local XZ plane."""
    n = node('sword', parent, loc, rot)
    limb(M['leather'], (0, 0, -0.42), (0, 0, 0.25), 0.075, parent=n)
    ball(M['gold'], 0.13, parent=n, loc=(0, 0, -0.5))
    box(M['gold'], (1.0, 0.17, 0.15), parent=n, loc=(0, 0, 0.32), bevel=0.05)
    for side in (-1, 1):
        spike(M['gold'], (side * 0.45, 0, 0.32), (side * 0.66, 0, 0.55), 0.08, parent=n)
    ball(M['gem'], (0.1, 0.12, 0.1), parent=n, loc=(0, 0, 0.32))
    plate(M['blade'], [(-0.24, 0.38), (0.24, 0.38), (0.23, 2.2), (0.0, 2.75), (-0.23, 2.2)], 0.11, parent=n, bevel=0.04)
    plate(M['armour_d'], [(-0.09, 0.42), (0.09, 0.42), (0.08, 1.95), (0.0, 2.25), (-0.08, 1.95)], 0.14, parent=n, bevel=0.02)
    for y in (-0.075, 0.075):
        limb(M['rune'], (0, y, 0.55), (0, y, 2.0), 0.03, 0.02, parent=n)
    anchor('blade', n, (0, 0, 1.55)); anchor('tip', n, (0, 0, 2.75))


def _pose(p):
    walk = p.get('walk'); name = p.get('pose', 'idle')
    ph = (walk or 0) * math.tau
    P = dict(lean=0.0, twist=0.0, by=0.0, bz=0.0, lift=0.0, head=(0.0, 0.0), flare=0.0, spread=0.0, sway=0.0, hit=0.0, mood='idle',
             grip=(1.15, -0.4, 1.25), d=(0.1, -0.12, 1.0), b=(0.0, -1.0, 0.0), hr=0.0, hl=None, lfree=(-1.05, -0.45, 1.25),
             feet=[(-0.45, 0.0, 0.0), (0.45, -0.05, 0.0)], knee=[(0, -1, 0.2), (0, -1, 0.2)], ph=ph)
    if walk is not None:
        s = math.sin(ph)
        feet = [(side * 0.42, -math.sin(ph + (0 if side < 0 else math.pi)) * 0.55 + 0.05, max(0.0, math.cos(ph + (0 if side < 0 else math.pi))) * 0.3) for side in (-1, 1)]
        P.update(lean=0.08, bz=abs(s) * 0.1 - 0.05, twist=s * 0.1, flare=0.35, sway=s, feet=feet,
                 grip=(1.15, -0.3 + s * 0.15, 1.5 + abs(s) * 0.08), d=(0.05, 0.65, 0.76), b=(1.0, 0.0, 0.0),
                 lfree=(-1.1, -0.35 - s * 0.45, 1.3 + abs(s) * 0.08))
    elif name == 'windup':
        P.update(lean=-0.12, twist=0.45, bz=-0.12, head=(0.0, -0.3), flare=0.2, mood='snarl',
                 grip=(0.75, 0.25, 2.75), d=(0.45, 0.82, 0.33), b=(0.75, -0.55, 0.35), hr=0.1, hl=-0.28,
                 feet=[(-0.5, -0.5, 0.0), (0.5, 0.45, 0.0)])
    elif name == 'slash':
        P.update(lean=0.4, twist=-0.5, by=-0.25, bz=-0.3, head=(-0.25, 0.3), flare=1.0, sway=-0.5, mood='grit',
                 grip=(0.1, -0.9, 1.5), d=(-0.8, -0.46, -0.1), b=(0.4, -0.85, 0.3), hr=0.1, hl=-0.28,
                 feet=[(-0.5, -0.8, 0.0), (0.5, 0.75, 0.08)])
    elif name == 'channel':
        P.update(lean=-0.05, lift=0.4, head=(-0.15, 0.0), flare=0.45, spread=1.0, mood='channel',
                 grip=(0.0, -1.35, 1.4), d=(0.0, 0.1, 1.0), b=(1.0, 0.0, 0.0), hr=0.1, hl=-0.28,
                 feet=[(-0.32, 0.12, 0.15), (0.32, -0.1, 0.3)])
    elif name == 'recover':
        P.update(lean=0.35, by=0.15, bz=-0.5, head=(0.3, 0.0), flare=0.25, mood='tired',
                 grip=(0.5, -0.7, 2.4), d=(0.12, -0.12, -0.985), b=(1.0, 0.0, 0.2), hr=0.08, hl=-0.2,
                 feet=[(-0.45, -0.6, 0.0), (0.45, 0.75, 0.0)], knee=[(0, -1, 0.4), (0.2, -0.3, -1)])
    elif name == 'roar':
        P.update(lean=-0.14, by=0.0, bz=-0.12, head=(-0.45, 0.0), flare=0.0, spread=0.45, mood='roar',
                 grip=(1.25, -0.3, 2.65), d=(0.42, -0.1, 0.9), b=(0.9, 0.3, -0.4), lfree=(-1.5, -0.35, 2.85),
                 feet=[(-0.65, -0.1, 0.0), (0.65, 0.05, 0.0)])
    elif name == 'hit':
        P.update(lean=-0.25, by=0.15, bz=0.05, head=(-0.2, 0.1), flare=0.4, hit=1.0, mood='hit',
                 grip=(1.35, 0.05, 2.0), d=(0.6, 0.35, 0.72), b=(0.0, -1.0, 0.0), lfree=(-1.4, 0.05, 2.15),
                 feet=[(-0.45, 0.1, 0.06), (0.45, 0.15, 0.0)])
    return P


def build(root, p):
    P = _pose(p); hit = P['hit']; mood = P['mood']
    M = dict(armour=mat(ARMOUR, 0.4, metal=0.35, tex=0.2, ground=0.3), armour_l=mat(ARMOUR_L, 0.35, metal=0.35, tex=0.1, ground=0),
             armour_d=mat(ARMOUR_D, 0.45, metal=0.3, tex=0.2, ground=0.3), cape=mat(CAPE, 0.6, sheen=0.5, tex=0.1, ground=0.3),
             cape_d=mat(CAPE_D, 0.65, sheen=0.4, tex=0.1, ground=0.3), gold=mat(GOLD, 0.3, metal=0.75, tex=0, ground=0),
             ash=mat(ASH, 0.5, spec=0.3, tex=0, ground=0), leather=mat(LEATHER, 0.6, tex=0.1, ground=0),
             blade=mat(BLADE, 0.3, metal=0.5, tex=0, ground=0), gem=glow(VIOLET, 2.6, base='#9040d0'), rune=glow(VIOLET, 2.4, base='#a050e0'))
    A, AL, AD, gold = M['armour'], M['armour_l'], M['armour_d'], M['gold']

    g = node('g', root, (0, 0, P['lift'] * 1.2), (0, 0, 0), (S * (1 + 0.06 * hit), S * (1 + 0.06 * hit), S * (1 - 0.09 * hit)))
    hip = _v((0, P['by'], HIP + P['bz']))
    Rb = Euler((P['lean'], 0, P['twist'])).to_matrix()
    W = lambda v: hip + Rb @ _v(v)
    body = node('body', g, hip, (P['lean'], 0, P['twist']))

    for i, side in enumerate((-1, 1)):                                    # armoured stubby legs
        fx, fy, fz = P['feet'][i]
        h = W((side * 0.38, 0.0, 0.0))
        ankle = _v((fx, fy + 0.05, fz + 0.28))
        knee = _ik(h, ankle, 0.5, 0.48, P['knee'][i])
        tube(AD, [h, knee, ankle], [0.3, 0.26, 0.24], parent=g, segs=12)
        ball(AL, 0.25, parent=g, loc=knee)
        ball(A, (0.3, 0.44, 0.24), parent=g, loc=(fx, fy - 0.08, fz + 0.2), rot=(-0.4 if fz > 0.12 else 0, 0, 0))
        spike(gold, (fx, fy - 0.42, fz + 0.18), (fx, fy - 0.62, fz + 0.3), 0.07, parent=g)

    # breastplate, tassets, belt and the heart-gem
    lathe(A, [(0.55, -0.22), (0.82, -0.1), (0.9, 0.35), (0.98, 0.85), (1.0, 1.2), (0.78, 1.48), (0.4, 1.62)], parent=body, squash=(1, 0.82), subsurf=1)
    lathe(AD, [(0.92, -0.55), (0.98, -0.45), (0.86, 0.12), (0.8, 0.25)], parent=body, squash=(1, 0.84), subsurf=1)
    torus(gold, 0.88, 0.07, parent=body, loc=(0, 0, 0.22), scale=(1, 0.82, 1))
    torus(gold, 0.95, 0.05, parent=body, loc=(0, 0, -0.5), scale=(1, 0.84, 1))
    ball(gold, (0.32, 0.12, 0.3), parent=body, loc=(0, -0.8, 0.85))
    ball(M['gem'], (0.24, 0.12, 0.22), parent=body, loc=(0, -0.86, 0.85))
    ball(glow('#f0d0ff', 3.0), (0.07, 0.04, 0.06), parent=body, loc=(-0.07, -0.97, 0.92))
    anchor('core', body, (0, -0.95, 0.85))
    anchor('back', body, (0, 0.85, 1.2))
    for i in range(16):                                                    # ermine collar
        a = i / 16 * math.tau
        ball(mat(FUR, 0.8, tex=0, ground=0), (0.26, 0.24, 0.2), parent=body, loc=(math.cos(a) * 0.62, math.sin(a) * 0.55, 1.55))
        if i % 3 == 0:
            ball(mat('#2a1a30', 0.7, tex=0, ground=0), 0.045, parent=body, loc=(math.cos(a) * 0.84, math.sin(a) * 0.76, 1.6))

    # the big violet cape
    fl = P['flare']; sp = P['spread']; sw = P['sway']

    def cape_fn(u, v):
        th = (u - 0.5) * 2 * (1.35 + sp * 0.35)
        r = 0.85 + 0.35 * v + sp * 0.5 * v
        y = r * math.cos(th) * 0.85 + v * (0.2 + fl * 1.0) + 0.06 * math.sin(u * 13 + P['ph']) * v
        z = 1.45 - v * (2.25 - fl * 0.8) + (0.1 * sp * v)
        return (r * math.sin(th) + sw * 0.15 * v, y, z)
    surface(M['cape'], cape_fn, 14, 9, thickness=0.06, parent=body, subsurf=1)
    tube(gold, [cape_fn(u, 1.0) for u in np.linspace(0.02, 0.98, 14)], 0.045, parent=body, res=2, segs=6)
    # a gold crown crest on the back of the cape, so the back view is not a blank sheet of violet
    c0 = Vector(cape_fn(0.5, 0.38)); dv = Vector(cape_fn(0.5, 0.40)) - c0; du = Vector(cape_fn(0.52, 0.38)) - c0
    nrm = du.cross(dv).normalized()
    if nrm.y < 0: nrm = -nrm
    crest = node('crest', body, tuple(c0 + nrm * 0.05), nrm.to_track_quat('Y', 'Z').to_euler())
    box(gold, (0.52, 0.06, 0.12), parent=crest, loc=(0, 0, 0), bevel=0.03)
    for x, h in ((-0.2, 0.26), (0.0, 0.36), (0.2, 0.26)):
        spike(gold, (x, 0, 0.04), (x * 1.15, 0, 0.04 + h), 0.07, parent=crest)
        ball(gold, 0.05, parent=crest, loc=(x * 1.15, 0, 0.06 + h))
    ball(glow(VIOLET, 2.0), (0.08, 0.05, 0.08), parent=crest, loc=(0, 0.04, 0.0))

    # the head: a pale face in a dark armoured cowl, under a spiked crown
    head = node('head', body, (0, -0.05, 2.45), (P['head'][0] - P['lean'] * 0.4 + hit * 0.12, 0, P['head'][1] - P['twist'] * 0.4 + hit * 0.1))
    cowl = lathe(AD, [(0.6, -1.1), (1.08, -0.85), (1.2, -0.25), (1.2, 0.35), (1.0, 0.85), (0.55, 1.12), (0.08, 1.2)], parent=head, segs=40, squash=(1, 0.95))
    cut(cowl, ball(None, (1.0, 0.9, 0.98), parent=head, loc=(0, -0.92, -0.08), segs=32))
    FC = (0, -0.3, -0.06)
    ball(M['ash'], HEAD_R, parent=head, loc=FC, segs=36)
    f = Face(head, FC, HEAD_R)
    for side in (-1, 1):
        f.shape(ellipse(side * 0.4, 0.02, 0.32, 0.3, rot=side * 0.3), flat(SOCKET, 0.8, spec=0.0), 'socket')
    if mood == 'hit':
        f.ink = glow(VIOLET, 3.0)
        for side in (-1, 1):
            f.closed(side * 0.4, 0.02, 0.19, 0.19, '>' if side < 0 else '<', width=0.085)
        f.ink = flat('#2a1430', 0.7, spec=0.05)
    else:
        # the scowl: heavy slanted lids, a squint from below (recover stays spent, roar wide with fury)
        lid, tilt, lower, look = dict(idle=(0.36, 0.72, 0.14, (0, 0)), snarl=(0.26, 0.8, 0.1, (0, 0.2)), grit=(0.34, 0.85, 0.12, (0.3, -0.3)),
                                      channel=(0.26, 0.7, 0.12, (0, 0.3)), tired=(0.45, -0.3, 0.0, (0, -0.5)), roar=(0.0, 0.5, 0.0, (0, 0.5)))[mood]
        for side in (-1, 1):
            f.eye(side * 0.4, 0.02, 0.26, 0.25, iris=VIOLET, iris2='#f0c8ff', glowing=0.9, pupil='#fff0ff', sclera=SOCKET, shade=None,
                  lid=lid, tilt=tilt, lower=lower, look=look, iris_size=0.8, pupil_size=0.3, lash=0.0, shine=3.0)
    for side in (-1, 1):
        ang = dict(idle=0.85, snarl=0.9, grit=0.9, channel=0.8, tired=-0.25, roar=0.7, hit=-0.3)[mood]
        f.brow(side * 0.4, 0.4, 0.22, ang, 0.1 if mood not in ('tired', 'hit') else 0.085, '#3a2050', arch=0.0)
    f.stroke([(0.62, -0.2), (0.7, -0.35), (0.64, -0.45), (0.72, -0.6)], 0.035, flat('#9a88b0', 0.6), 'crack', taper=(1, 1, 0.8, 0.3))
    if mood in ('idle', 'channel'):                                       # a wide, sharp-toothed tyrant's grin
        f.mouth(0.04, -0.4, 0.32, 0.16, 'open', fangs=2, teeth=True, tongue=False, curve=0.85, inside='#3a1040')
    elif mood in ('snarl', 'roar'):
        f.mouth(0, -0.38, 0.3, 0.26 if mood == 'roar' else 0.2, 'open', fangs=2, teeth=True, tongue=False, curve=0.2, inside='#3a1040')
    elif mood == 'grit':
        f.mouth(0, -0.4, 0.3, 0.14, 'open', teeth=True, tongue=False, curve=-0.2, inside='#3a1040')
    elif mood == 'tired':
        f.mouth(0, -0.42, 0.12, 0.15, 'o', inside='#3a1040')
    else:
        f.mouth(0, -0.44, 0.2, 0.09, 'wavy', width=0.055)
    anchor('eyes', head, tuple(f.at(0, 0.02, 0.05)))
    # spiked crown
    cr = node('crown', head, (0.0, 0.0, 0.95), (-0.08, 0.06 + hit * 0.25, 0))
    torus(gold, 0.66, 0.11, parent=cr, segs=36)
    for k in range(7):
        a = k / 7 * math.tau - math.pi / 2
        L = 0.62 if k == 0 else 0.42
        spike(gold, (math.cos(a) * 0.66, math.sin(a) * 0.66, 0.05), (math.cos(a) * 0.7, math.sin(a) * 0.7, L), 0.13, parent=cr)
        ball(M['gem'], 0.07, parent=cr, loc=(math.cos(a) * 0.74, math.sin(a) * 0.74, 0.02))
    anchor('crown', cr, (0, 0, 0.25))

    # sword and arms
    rot = _orient(P['d'], P['b'])
    _sword(g, P['grip'], rot, M)
    Ra = Euler(rot).to_matrix()
    G = lambda z: _v(P['grip']) + Ra @ Vector((0, 0, z))

    def arm(side, hand, pole):
        sh = W((side * 0.95, 0.0, 1.35))
        el = _ik(sh, hand, 0.62, 0.58, pole)
        hand = _v(hand)
        tube(AD, [sh, el, hand], [0.24, 0.21, 0.2], parent=g, segs=12)
        ball(AL, 0.2, parent=g, loc=el)
        fd = (hand - el).normalized()
        limb(A, hand - fd * 0.32, hand - fd * 0.04, 0.24, 0.22, parent=g)
        ball(A, 0.22, parent=g, loc=hand)
        c = W((side * 0.95, 0.0, 1.5))                                    # round spiked pauldron
        ball(AL, (0.48, 0.45, 0.38), parent=g, loc=c)
        torus(gold, 0.44, 0.05, parent=g, loc=c - Vector((0, 0, 0.12)))
        spike(gold, tuple(c + Vector((side * 0.25, 0, 0.25))), tuple(c + Vector((side * 0.62, 0, 0.7))), 0.12, parent=g)

    arm(1, G(P['hr']), (1, 0.5, -0.5))
    if P['hl'] is not None:
        arm(-1, G(P['hl']), (-1, 0.5, -0.5))
    else:
        arm(-1, P['lfree'], (-1, 0.5, -0.3))
