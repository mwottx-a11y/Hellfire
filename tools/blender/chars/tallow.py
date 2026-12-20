"""Old Tallow, the Glutton of Wicks (Circle II Guardian, the Tallow Warrens), chibi style (see STYLE.md): a huge, lumpy,
melted-candle ogre who has eaten a thousand little lights. A squat pillar of cream wax sagging into a skirt of honey and
ivory drips at the floor; a big round wax head with a melted crater on top, in which five stolen candle stubs of
different colours and heights stand as a crown, each with a short black wick and a glowing tip. Beady glowing honey eyes
under heavy soot brows, a huge sooty grin of stubby wax teeth with embers glowing down his throat, fat jowls, stubby arms
with soot-black fingertips, a red gingham napkin tied round his neck as a bib, and a giant brass fork in his right hand.

From behind (the camera sees his back whenever the player is north of him) he has a back of his own: the napkin's knot
and its two flapping ears at the nape, a leather cord slung across his shoulders with a brass ladle hanging on his left
and a brass candle-snuffer on his right, and a run of honey wax dripping down his spine from the crater to the skirt.

Frames
  idle      planted, fork upright at his right side, left fist on his belly; scowling over a huge stubby-toothed grin.
  walk0-3   a heavy waddle: rocking side to side, little wax feet stepping out from under the skirt of drips.
  windup    reared back, fork cocked high over his shoulder, left fist raised, bellowing.
  spit      the lob: head tipped up, mouth open, a glob of burning wax leaving his lips (the 'mouth' anchor).
  inhale    leaning far back, mouth gaping in a round O, cheeks sucked in, arms flung back: the big suck.
  chomp     lunging forward, jaws snapped shut in a clenched grin of teeth, arms reaching.
  leap      airborne belly-flop: balled up and tipped forward, arms flung up, feet tucked (the model is lifted a
            little; the game adds the arc).
  recover   spent: slumped, droopy-eyed, tongue lolling, leaning on the fork; candles dimmed.
  roar      the enrage: head thrown back, arms wide, mouth wide open on the embers, candles blazing.
  hit       wince: >_< eyes, squashed, a small hop backwards.

Anchors
  mouth     centre of the mouth (spit globs, the inhale vortex, chomp).
  belly     front of the belly, under the bib.
  handL     his left fist (+X).
  handR     his right fist (-X), the one that holds the fork.
  fork      between the fork's tines (extra).
  wick0-4   the tips of the five crown candles' wicks: the game burns live flames there. wick0 is the tallest (centre
            back), wick1 / wick2 the front pair, wick3 / wick4 the back pair.
"""
import math
from lib import *
import lib

SPEC = dict(id='tallow', span=186, density=1.7, target_z=5.6, look='toon', samples=40, toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [('idle', dict(pose='idle'))]
FRAMES += [(f'walk{i}', dict(pose='walk', walk=i / 4)) for i in range(4)]
FRAMES += [(n, dict(pose=n)) for n in ('windup', 'spit', 'inhale', 'chomp', 'leap', 'recover', 'roar', 'hit')]
STATES = {'idle': 'idle', 'windup': 'windup', 'spit': 'spit', 'inhale': 'inhale', 'chomp': 'chomp', 'leap': 'leap', 'recover': 'recover', 'roar': 'roar'}
WALK = ['walk0', 'walk1', 'walk2', 'walk3']

WAX = '#f3e2c0'; IVORY = '#fff2da'; HONEY = '#e8a840'; SOOT = '#3a2a2a'; BRASS = '#ecb452'; NAPKIN = '#fff8ee'
CHECK = '#f0707a'; CHECK_D = '#d8303e'; EMBER = '#ffa030'; HOT = '#ffe08a'; INSIDE = '#6a1622'; CORD = '#8a4a2e'
CANDLES = ['#fff2da', '#e8404e', '#f0b848', '#58c0c8', '#b06ad8']      # the stolen crown: ivory, cherry, honey, teal, violet
S = 2.2
SQ = 0.94                                                            # body cross-section squash in y
BODY_P = [(1.92, 0.0), (2.06, 0.22), (2.08, 0.55), (2.0, 1.0), (1.86, 1.4), (1.62, 1.8), (1.3, 2.15), (0.95, 2.45), (0.5, 2.75)]
HEAD_Z = 3.32
HR = (1.78, 1.5, 1.5)                                                # the head ellipsoid
V = Vector


def _R(z):
    return float(np.interp(z, [b[1] for b in BODY_P], [b[0] for b in BODY_P]))


def _surf(th, z, off=0.0):
    """Point on the body at angle th (0 = straight back, +Y; positive towards +X) and height z, lifted off."""
    r = _R(z) + off
    return (r * math.sin(th), r * math.cos(th) * SQ, z)


def _head_pt(th, phi, off=0.0):
    """Point on the head ellipsoid: th round from the back (+Y) towards +X, phi up from the equator."""
    rx, ry, rz = HR
    return ((rx + off) * math.cos(phi) * math.sin(th), (ry + off) * math.cos(phi) * math.cos(th), (rz + off) * math.sin(phi))


POSES = {
    #          lean   roll  lift  head   hroll  handL                 handR                 fork dir             mood      flames cheeks
    'idle':    (0.0,  0.0,  0.0,  0.0,   0.0,  (1.5, -1.75, 1.55),   (-2.45, -0.55, 1.45), (0.04, -0.06, 1.0),  'grin',   1.0, 1.0),
    'windup':  (-0.2, 0.0,  0.0, -0.28,  0.0,  (2.25, -0.7, 3.5),    (-2.05, 0.35, 2.9),   (0.3, 0.55, 0.78),    'shout',  1.2, 1.05),
    'spit':    (0.12, 0.0,  0.0, -0.32,  0.0,  (2.45, 0.2, 1.75),    (-2.5, 0.0, 1.6),     (0.05, 0.15, 1.0),   'spit',   1.0, 1.1),
    'inhale':  (-0.24, 0.0, 0.0, -0.3,   0.0,  (2.4, 0.85, 2.25),    (-2.3, 0.5, 2.0),     (0.1, -0.2, 1.0),   'inhale', 0.6, 0.55),
    'chomp':   (0.3,  0.0,  0.0, -0.3,   0.0,  (1.85, -1.7, 2.2),    (-2.25, -1.0, 2.0),   (0.05, 0.15, 1.0),  'chomp',  1.1, 1.1),
    'leap':    (0.36, 0.0,  0.55, -0.3,  0.0,  (2.05, -0.2, 3.35),   (-2.1, -0.1, 3.3),    (0.2, 0.45, 0.87),   'leap',   1.1, 1.15),
    'recover': (0.2,  0.12, 0.0,  0.3,   0.15, (1.9, -1.3, 0.95),    (-1.95, -1.6, 1.85),  (-0.05, -0.32, 1.0), 'tired',  0.35, 0.95),
    'roar':    (-0.18, 0.0, 0.0, -0.42,  0.0,  (2.5, -0.4, 2.85),    (-2.45, -0.3, 2.6),   (-0.12, 0.1, 1.0),   'roar',   1.6, 1.1),
    'hit':     (-0.22, 0.0, 0.18, -0.15, 0.1,  (2.2, 0.1, 2.75),     (-2.1, 0.1, 2.6),     (0.05, -0.15, 1.0),  'hit',    0.8, 1.0),
}


def build(root, p):
    pose = p['pose']
    walk = p.get('walk')
    key = 'idle' if pose == 'walk' else pose
    lean, roll, lift, hpitch, hroll, hl, hr, fd, mood, flames, cheeks = POSES[key]
    hl, hr, fd = V(hl), V(hr), V(fd).normalized()
    hit = 1.0 if pose == 'hit' else 0.0
    ph = (walk or 0) * math.tau
    feet = [V((-0.9, -1.55, 0.0)), V((0.9, -1.55, 0.0))]
    bob = 0.0
    if walk is not None:                                               # the waddle: rock onto each foot in turn
        s, c = math.sin(ph), math.cos(ph)
        roll = s * 0.09; bob = abs(c) * 0.08
        for i, side in enumerate((-1, 1)):
            o = math.sin(ph + (0 if side < 0 else math.pi))
            feet[i] = V((side * 0.9, -1.55 - o * 0.45, max(0.0, math.cos(ph + (0 if side < 0 else math.pi))) * 0.28))
        hl = V((1.55 + 0.1 * s, -1.6 - 0.25 * s, 1.6 + 0.08 * abs(s)))
        hr = V((-2.45, -0.55 + 0.25 * s, 1.45 + 0.08 * abs(s)))
    if key == 'leap':
        feet = [V((-0.85, -1.15, 0.65)), V((0.85, -1.15, 0.65))]
    if key == 'hit':
        feet = [V((-0.95, -1.4, 0.12)), V((0.95, -1.35, 0.2))]
    if key == 'chomp':
        feet = [V((-0.95, -1.9, 0.0)), V((0.95, -1.3, 0.0))]

    wax = mat(WAX, 0.45, spec=0.35, emit=WAX, estr=0.06)
    ivory = mat(IVORY, 0.45, spec=0.35, emit=IVORY, estr=0.06)
    honey = mat(HONEY, 0.25, spec=0.6, coat=0.4, tex=0, ground=0)
    soot = mat(SOOT, 0.8, tex=0.2, ground=0)
    brass = mat(BRASS, 0.3, metal=0.75, tex=0, ground=0)

    sq = (1 + 0.07 * hit, 1 + 0.07 * hit, 1 - 0.1 * hit)
    if key == 'leap': sq = (1.08, 1.08, 0.88)
    g = node('g', root, (0, hit * 0.25, lift * S), (0, 0, 0), (S * sq[0], S * sq[1], S * sq[2]))
    body = node('body', g, (0, hit * 0.1, bob + hit * 0.15), (lean, roll, 0))

    # stubby wax feet stepping out under the skirt
    for i, side in enumerate((-1, 1)):
        f = feet[i]
        fo = node('foot', g, tuple(f + V((0, 0, 0.3))), (-0.35 if f.z > 0.1 else 0.0, 0, side * 0.15))
        ball(honey, (0.55, 0.72, 0.36), parent=fo, loc=(0, 0, 0))
        for k in (-1, 0, 1):
            ball(honey, (0.15, 0.15, 0.13), parent=fo, loc=(k * 0.27, -0.6, -0.12))

    # the body: a squat lumpy pillar sagging into a skirt of drips
    def lumpy(x, y, z, a, i):
        k = 1 + 0.025 * math.sin(3 * a + 2.1 * z) + 0.02 * math.sin(5 * a - 1.3 * z)
        if i == 0:
            k += 0.05 * math.cos(a * 9)
        return (x * k, y * k, z)
    lathe(wax, BODY_P, parent=body, segs=56, squash=(1, SQ), deform=lumpy, subsurf=1)
    # skirt of drips: honey and ivory runs pooling on the floor
    for i in range(13):
        th = i / 13 * math.tau + 0.1
        top = 0.85 + 0.55 * ((i * 7) % 5) / 4
        mt = ivory if i % 3 else honey
        pts = [_surf(th, z, 0.03) for z in np.linspace(top, 0.14, 5)]
        tube(mt, pts, [0.12, 0.13, 0.12, 0.15, 0.19], parent=body, segs=10, res=3)
        x, y, _ = _surf(th, 0.1, 0.1)
        ball(mt, (0.22, 0.22, 0.1), parent=body, loc=(x, y, 0.07))
    anchor('belly', body, _surf(math.pi, 0.95, 0.2))

    # the napkin bib, the brass and leather on the back
    _bib(body, key)
    _back(body, brass, honey)

    # stubby arms and mitten fists with soot-black fingertips
    for side, h, name in ((1, hl, 'handL'), (-1, hr, 'handR')):
        sh = V((side * 1.42, -0.1, 2.2))
        el = (sh + h) / 2 + V((side * 0.25, 0.2, -0.15))
        tube(wax, [tuple(sh), tuple(el), tuple(h)], [0.46, 0.4, 0.38], parent=body, segs=16)
        d = (h - el).normalized()
        fist = node('fist', body, tuple(h), d.to_track_quat('-Z', 'Y').to_euler())
        ball(wax, (0.5, 0.48, 0.5), parent=fist)
        for k in (-1.5, -0.5, 0.5, 1.5):
            ball(soot, (0.13, 0.14, 0.13), parent=fist, loc=(k * 0.2, -0.36, -0.36))
        ball(wax, (0.2, 0.18, 0.24), parent=fist, loc=(side * -0.38, -0.25, 0.05))   # thumb
        anchor(name, body, tuple(h))
    _fork(body, hr, fd, brass)

    # the head: a big wax ball with a melted crater crown
    head = node('head', body, (0, -0.12, HEAD_Z), (hpitch - lean * 0.3 + hit * 0.1, 0, hroll + hit * 0.1))
    ball(wax, HR, parent=head, segs=48)
    _crown(head, flames, wax, ivory, honey)
    _face(head, mood, cheeks, wax, honey)


# ---- the face --------------------------------------------------------------------------------------------------------
def _poly_teeth(cx, top, w, h, n, up=False, jitter=0.0):
    """Stubby rounded teeth along a lip: top(x) gives the lip height; returns polygons."""
    out = []
    xs = np.linspace(cx - w, cx + w, n + 1)
    for i in range(n):
        a, b = xs[i] + 0.018, xs[i + 1] - 0.018
        m, r = (a + b) / 2, (b - a) / 2
        hh = h * (1 + jitter * math.sin(i * 2.7)) - r * 0.6
        if not up:
            base = top(m) + 0.03
            arc = [(m + r * math.cos(q), base - hh + 0.6 * r * math.sin(q)) for q in np.linspace(math.pi, math.tau, 8)]
            out.append(np.array([(a, base)] + arc + [(b, base)]))
        else:
            base = top(m) - 0.03
            arc = [(m + r * math.cos(q), base + hh + 0.6 * r * math.sin(q)) for q in np.linspace(0, math.pi, 8)]
            out.append(np.array([(b, base)] + arc + [(a, base)]))
    return out


def _face(head, mood, cheeks, wax, honey):
    rx, ry, rz = HR
    # fat jowls either side of the grin
    for side in (-1, 1):
        ball(wax, (0.4 * cheeks, 0.34 * cheeks, 0.36 * cheeks), parent=head, loc=(side * (1.45 - 0.15 * (1 - cheeks)), -0.72, -0.72))
    f = Face(head, (0, 0, 0), HR)
    soot = flat(SOOT, 0.8, spec=0.05)
    sootl = flat('#7e6662', 0.8, spec=0.05)
    white = flat('#fff4dc', 0.4, spec=0.3, emit=0.15)
    inside = flat(INSIDE, 0.6)
    ember = glow(EMBER, 2.6, base='#ff7a1a')
    if mood not in ('hit', 'tired'):
        f.blush(-1.08, -0.12, 0.2, 0.1, color='#ff9a7a'); f.blush(1.08, -0.12, 0.2, 0.1, color='#ff9a7a')
    else:
        f.blush(-1.08, -0.12, 0.2, 0.1, color='#ff8a9a', lines=3); f.blush(1.08, -0.12, 0.2, 0.1, color='#ff8a9a', lines=3)

    # the eyes: small, glowing honey, in sooty sockets, under heavy soot brows
    eye = dict(iris='#ffa018', iris2='#ffe27a', glowing=0.9, pupil='#3a1206', sclera='#4a2e2a', shade=None, lash=0.0,
               iris_size=0.82, pupil_size=0.36, shine=3.0)
    for side in (-1, 1):
        x = side * 0.56
        if mood == 'hit':
            f.closed(x, 0.3, 0.22, 0.22, '>' if side < 0 else '<', width=0.11)
            f.brow(x, 0.66, 0.26, -0.3, 0.13, SOOT, arch=0.0)
            continue
        lid, tilt, lower, look = dict(grin=(0.34, 0.8, 0.14, (0, 0)), shout=(0.18, 0.75, 0.0, (0, 0.3)), spit=(0.3, 0.7, 0.1, (0, 0.4)),
                                      inhale=(0.5, 0.6, 0.2, (0, 0)), chomp=(0.22, 0.85, 0.12, (0, -0.2)), leap=(0.26, 0.75, 0.1, (0, -0.4)),
                                      tired=(0.52, -0.45, 0.0, (0, -0.6)), roar=(0.06, 0.55, 0.0, (0, 0.3)))[mood]
        f.shape(ellipse(x, 0.3, 0.33, 0.35), sootl, 'socket')
        f.eye(x, 0.3, 0.22, 0.26, lid=lid, tilt=tilt, lower=lower, look=look, **eye)
        if mood == 'tired':
            f.brow(x, 0.66, 0.26, -0.35, 0.12, SOOT, arch=0.15)
        else:
            f.brow(x, 0.66, 0.3, 0.85 if mood != 'roar' else 0.7, 0.16, SOOT, arch=0.0)

    # the mouth: a soot smudge, then the mouth itself with stubby wax teeth and embers in the throat
    def smudge(cx, cz, a, b, n=30):
        t = np.linspace(0, math.tau, n, endpoint=False)
        k = 1 + 0.08 * np.sin(t * 7) + 0.05 * np.sin(t * 11 + 1)
        return np.stack([cx + a * k * np.cos(t), cz + b * k * np.sin(t)], -1)
    if mood in ('grin', 'leap', 'shout', 'roar', 'spit'):
        x, z = 0.0, -0.34
        w, h, cv = dict(grin=(1.02, 0.56, 0.95), leap=(0.95, 0.68, 0.7), shout=(0.72, 0.85, 0.2), roar=(0.82, 0.92, 0.15), spit=(0.6, 0.66, 0.3))[mood]
        f.shape(smudge(x, z - h * 0.45, w + 0.09, h * 0.5 + 0.1), sootl, 'soot')
        f.mouth(x, z, w, h, 'open', tongue=mood in ('shout', 'roar'), teeth=False, curve=cv, inside=INSIDE, tongue_color='#ff7a6a')
        top = lambda px: z + cv * h * ((px - x) / w) ** 2 - cv * h * 0.35
        f.shape(ellipse(x, z - h * 0.66, w * 0.36, h * 0.17), ember, 'throat')
        f.shape(ellipse(x, z - h * 0.68, w * 0.16, h * 0.07), glow(HOT, 3.0), 'throat_hot')
        for t in _poly_teeth(x, top, w * 0.66, 0.27, 5 if w > 0.8 else 4, jitter=0.2):
            f.shape(t, white, 'tooth')
        bot = lambda px: z - h * math.sqrt(max(0.0, 1 - ((px - x) / w) ** 2))
        for t in _poly_teeth(x, bot, w * 0.36, 0.2, 2, up=True, jitter=0.3):
            f.shape(t, white, 'tooth')
        if mood == 'spit':
            anchor('mouth', head, tuple(f.at(x, z - h * 0.4, 0.3)))
            ball(glow(EMBER, 2.4, base='#ff9a2a'), (0.32, 0.3, 0.3), parent=head, loc=tuple(f.at(x, z - h * 0.45, 0.32)))
            ball(glow(HOT, 3.0), 0.14, parent=head, loc=tuple(f.at(x - 0.08, z - h * 0.3, 0.55)))
        else:
            anchor('mouth', head, tuple(f.at(x, z - h * 0.45, 0.1)))
    elif mood == 'inhale':                                              # a gaping round O
        x, z, w, h = 0.0, -0.18, 0.52, 1.0
        f.shape(smudge(x, z - 0.5, 0.64, 0.62), sootl, 'soot')
        f.mouth(x, z, w, h, 'o', tongue=False, inside=INSIDE)
        f.shape(ellipse(x, z - 0.62, 0.26, 0.24), ember, 'throat')
        f.shape(ellipse(x, z - 0.64, 0.12, 0.11), glow(HOT, 3.0), 'throat_hot')
        anchor('mouth', head, tuple(f.at(x, z - 0.5, 0.1)))
    elif mood == 'chomp':                                               # jaws snapped shut: a clenched wall of teeth
        x, z, w, h = 0.0, -0.4, 1.0, 0.42
        f.shape(smudge(x, z - h * 0.45, w + 0.12, h * 0.5 + 0.14), sootl, 'soot')
        f.mouth(x, z, w, h, 'open', tongue=False, teeth=False, curve=0.55, inside=INSIDE)
        top = lambda px: z + 0.55 * h * ((px - x) / w) ** 2 - 0.55 * h * 0.35
        bot = lambda px: z - h * math.sqrt(max(0.0, 1 - ((px - x) / w) ** 2))
        for t in _poly_teeth(x, top, w * 0.8, h * 0.5, 7, jitter=0.12):
            f.shape(t, white, 'tooth')
        for t in _poly_teeth(x, bot, w * 0.66, h * 0.46, 6, up=True, jitter=0.12):
            f.shape(t, white, 'tooth')
        anchor('mouth', head, tuple(f.at(x, z - h * 0.4, 0.1)))
    elif mood == 'tired':                                               # panting, tongue lolling
        x, z, w, h = 0.05, -0.42, 0.5, 0.45
        f.shape(smudge(x, z - h * 0.45, w + 0.12, h * 0.5 + 0.12), sootl, 'soot')
        f.mouth(x, z, w, h, 'open', tongue=True, teeth=False, curve=-0.1, inside=INSIDE, tongue_color='#ff7a6a')
        top = lambda px: z - 0.1 * h * ((px - x) / w) ** 2 + 0.1 * h * 0.35
        for t in _poly_teeth(x, top, w * 0.6, 0.13, 3, jitter=0.3):
            f.shape(t, white, 'tooth')
        anchor('mouth', head, tuple(f.at(x, z - h * 0.4, 0.1)))
    else:                                                               # hit: a wobbly wince
        f.shape(smudge(0, -0.5, 0.55, 0.3), sootl, 'soot')
        f.mouth(0, -0.48, 0.38, 0.14, 'wavy', width=0.08)
        anchor('mouth', head, tuple(f.at(0, -0.48, 0.1)))


def _blob(cx, cz, a, b, seed):
    t = np.linspace(0, math.tau, 28, endpoint=False)
    k = 1 + 0.22 * np.maximum(0, np.sin(t * 6 + seed)) ** 2 - 0.08 * np.sin(t * 6 + seed) ** 2
    return np.stack([cx + a * k * np.cos(t), cz + b * k * np.sin(t)], -1)


def _mouth_outline(x, z, w, h, curve):
    """The 'open' mouth's outline (as Face.mouth draws it), a hair larger, for clipping teeth."""
    t = np.linspace(math.pi, math.tau, 24, endpoint=False)
    bottom = np.stack([x + w * np.cos(t), z + h * np.sin(t)], -1)
    xs = np.linspace(w, -w, 16)
    topz = lambda px: z + curve * h * ((px - x) / w) ** 2 - curve * h * 0.35
    top = np.stack([x + xs, [topz(x + v) + 0.01 for v in xs]], -1)
    return np.vstack([bottom, top])


# ---- the crown of stolen candles ------------------------------------------------------------------------------------
CROWN = [  # (x, y, height, radius, colour index, outward tilt)
    (0.0, 0.3, 1.05, 0.27, 0, 0.0),
    (-0.6, -0.32, 0.58, 0.23, 1, 0.22),
    (0.62, -0.28, 0.74, 0.24, 2, 0.2),
    (-0.68, 0.48, 0.82, 0.22, 3, 0.25),
    (0.7, 0.45, 0.55, 0.25, 4, 0.25),
]


def _crown(head, flames, wax, ivory, honey):
    rx, ry, rz = HR
    ztop = lambda x, y: rz * math.sqrt(max(0.0, 1 - (x / rx) ** 2 - (y / ry) ** 2))
    # the melted crater: a lumpy rim round a glossy honey pool
    rim = []
    for a in np.linspace(0, math.tau, 25):
        r = 1.0 + 0.06 * math.sin(a * 5)
        x, y = r * math.cos(a) * 1.0, r * math.sin(a) * 0.92
        rim.append((x, y, ztop(x, y) + 0.06))
    tube(ivory, rim, [0.17 + 0.04 * math.sin(i * 1.9) for i in range(len(rim))], parent=head, segs=10, res=2, caps=False)
    ball(honey, (1.0, 0.92, 0.2), parent=head, loc=(0, 0, rz - 0.12), segs=32)
    # drips running down from the rim (none across the eyes)
    for i, (th, L) in enumerate(((0.35, 0.75), (-0.55, 0.5), (1.15, 0.95), (-1.3, 0.62), (1.9, 0.45), (-2.05, 0.8))):
        phi0 = math.asin(min(1.0, (rz - 0.2) / rz)) - 0.36
        pts = [_head_pt(th, phi, 0.05) for phi in np.linspace(phi0, phi0 - L, 4)]
        mt = honey if i % 2 == 0 else ivory
        tube(mt, pts, [0.13, 0.12, 0.13, 0.15], parent=head, segs=10, res=3)
        ball(mt, 0.19, parent=head, loc=_head_pt(th, phi0 - L - 0.04, 0.06))
    # five stolen candles stuck in the crater, splayed like a crown
    for i, (x, y, h, r, ci, tilt) in enumerate(CROWN):
        base = V((x, y, ztop(x, y) - 0.15))
        out = V((x, y, 0)).normalized() if (x or y) else V((0, 1, 0))
        rot = (-out.y * tilt, out.x * tilt, 0)
        n = node('candle', head, tuple(base), rot)
        cm = mat(CANDLES[ci], 0.45, spec=0.35, emit=CANDLES[ci], estr=0.1)
        lathe(cm, [(r, 0.0), (r * 1.02, h * 0.5), (r, h), (r * 0.8, h + 0.05), (r * 0.25, h - 0.02), (0.02, h - 0.03)], parent=n, segs=20)
        dx = r * 0.98
        tube(cm, [(dx * 0.7, -dx * 0.7, h), (dx * 0.72, -dx * 0.72, h - 0.18), (dx * 0.72, -dx * 0.72, h - 0.3)], [0.07, 0.06, 0.08], parent=n, segs=8, res=2)
        limb(mat('#2a1e20', 0.8, tex=0, ground=0), (0, 0, h - 0.04), (0.02, 0, h + 0.2), 0.045, 0.035, parent=n)
        ball(glow(EMBER, 2.2 * flames + 0.4, base='#ff8a2a'), (0.075, 0.075, 0.07), parent=n, loc=(0.02, 0, h + 0.22))
        anchor(f'wick{i}', n, (0.02, 0, h + 0.26))


# ---- the bib ---------------------------------------------------------------------------------------------------------
BIB_TOP, BIB_W = 2.38, 1.12


def _bib_pt(x, z, off=0.0):
    r = _R(z) + 0.07 + off
    return np.array([x, -math.sqrt(max(r * r - x * x, 1e-6)) * SQ, z])


def _bib_outline(n=24):
    """The napkin's outline in (x, z): a wide top under the chin, tapering to a rounded point on the belly."""
    pts = []
    for s in np.linspace(-1, 1, n):                                     # the bottom edge, left to right
        hw = BIB_W + 0.45
        pts.append((s * hw * (1 - 0.15 * s * s), 0.72 + 0.5 * s * s))
    pts += [(BIB_W + 0.42, 1.4), (BIB_W + 0.1, 1.95), (BIB_W - 0.05, BIB_TOP)]
    pts += [(-(BIB_W - 0.05), BIB_TOP), (-(BIB_W + 0.1), 1.95), (-(BIB_W + 0.42), 1.4)]
    return np.array(pts)


class _BibFace(Face):
    def __init__(self, parent):
        super().__init__(parent, (0, 0, 0), 1.0)
        self.d = 0.035

    def at(self, x, z, d=0.0):
        e = 1e-3
        n = np.cross(_bib_pt(x, z + e) - _bib_pt(x, z - e), _bib_pt(x + e, z) - _bib_pt(x - e, z))
        n /= np.linalg.norm(n)
        if n[1] > 0: n = -n
        return _bib_pt(x, z) + n * d


def _bib(body, key):
    ol = _bib_outline()
    cloth = mat(NAPKIN, 0.6, sheen=0.4, tex=0.08, ground=0.1)

    def fn(u, v):
        s = 2 * u - 1
        zb = 0.72 + 0.5 * s * s
        z = BIB_TOP - (BIB_TOP - zb) * v
        hw = np.interp(z, [0.72, 1.4, 1.95, BIB_TOP], [BIB_W + 0.45, BIB_W + 0.42, BIB_W + 0.1, BIB_W - 0.05])
        x = s * hw * (1 - 0.15 * s * s if v > 0.98 else 1)
        return tuple(_bib_pt(x, z))
    surface(cloth, fn, 15, 12, thickness=0.05, parent=body, subsurf=1)
    f = _BibFace(body)
    stripe = flat(CHECK, 0.6, spec=0.05); cross = flat(CHECK_D, 0.6, spec=0.05)
    clip = ol * np.array([0.97, 1.0]) + np.array([0, 0.03])
    pitch, half = 0.36, 0.085
    xs = np.arange(-1.8, 1.81, pitch); zs = np.arange(0.6, 2.4, pitch)
    for x in xs:
        f.shape(lib._clip(np.array([(x - half, 0.5), (x + half, 0.5), (x + half, 2.5), (x - half, 2.5)]), clip), stripe, 'check')
    f.d -= f.STEP
    for z in zs:
        f.shape(lib._clip(np.array([(-2, z - half), (2, z - half), (2, z + half), (-2, z + half)]), clip), stripe, 'check')
    for x in xs:
        for z in zs:
            f.shape(lib._clip(np.array([(x - half, z - half), (x + half, z - half), (x + half, z + half), (x - half, z + half)]), clip), cross, 'check')
    # stains: a honey dribble and a sooty thumbprint
    st = flat('#f0b04a', 0.35, spec=0.3)
    f.shape(_blob(-0.5, 1.72, 0.2, 0.17, 3), st, 'stain')
    f.stroke([(-0.5, 1.68), (-0.53, 1.45), (-0.5, 1.3)], 0.09, st, 'stain', taper=(1.2, 1.0, 1.3), res=3)
    for dx, dz, r in ((-0.22, 1.9, 0.045), (-0.78, 1.82, 0.05), (-0.3, 1.5, 0.035), (0.42, 1.2, 0.05)):
        f.shape(ellipse(dx, dz, r, r, n=12), st, 'stain')
    # the neckband, hidden in the chin, and the knot at the nape with its two flapping ears
    torus(cloth, 1.12, 0.12, parent=body, loc=(0, 0.0, 2.32), scale=(1, 1.0, 1), segs=36)
    kn = node('knot', body, (0, 1.22, 2.3), (-0.25, 0, 0))
    ball(cloth, (0.3, 0.22, 0.24), parent=kn)
    ball(stripe, (0.31, 0.12, 0.06), parent=kn, loc=(0, 0.06, 0))
    for side in (-1, 1):                                                # the two ears of the knot, flapping out
        ear = node('ear', kn, (side * 0.18, 0.04, 0.02), (0.0, 0.0, 0.0))
        e = [(0, -0.12), (0.5, -0.3), (0.95, -0.22), (1.02, 0.08), (0.8, 0.36), (0, 0.13)]
        e = [(side * x, z + 0.25 * x) for x, z in e]
        plate(cloth, e, 0.06, parent=ear, bevel=0.02)
        for k in (0.33, 0.66):
            plate(stripe, [(side * (k + 0.06), -0.3 + 0.25 * k), (side * (k + 0.15), -0.3 + 0.25 * k), (side * (k + 0.15), 0.3 + 0.25 * k), (side * (k + 0.06), 0.3 + 0.25 * k)], 0.08, parent=ear)
        plate(stripe, [(side * 0.15, 0.0 + 0.04), (side * 0.95, 0.24 + 0.04), (side * 0.95, 0.33 + 0.04), (side * 0.15, 0.09 + 0.04)], 0.08, parent=ear)


# ---- the back: a cord with a ladle and a snuffer, honey down the spine -----------------------------------------------
def _back(body, brass, honey):
    leather = mat(CORD, 0.6, tex=0.15, ground=0)
    cord = [_surf(th, 2.08 - 0.12 * math.cos(th * 1.3), 0.06) for th in np.linspace(-1.45, 1.45, 15)]
    tube(leather, cord, 0.07, parent=body, segs=8, res=2)
    # the ladle on his left (+X), the snuffer on his right (-X): each hangs from a ring on the cord
    for side in (1, -1):
        th0 = side * 0.55
        zc = 2.08 - 0.12 * math.cos(th0 * 1.3)
        top = V(_surf(th0, zc, 0.14))
        torus(brass, 0.15, 0.045, parent=body, loc=tuple(top + V((0, 0, 0.05))), rot=(0, math.pi / 2, -th0))   # hook over the cord
        th1 = side * 0.72
        zs = np.linspace(zc - 0.05, 0.95, 6)
        ths = np.linspace(th0, th1, 6)
        pts = [_surf(t, z, 0.16 + 0.05 * (1 - z)) for t, z in zip(ths, zs)]
        tube(brass, pts, 0.085, parent=body, segs=8, res=2)
        end = V(pts[-1]); nrm = V((math.sin(th1), math.cos(th1) * SQ, 0.25)).normalized()
        if side > 0:                                                    # the ladle: a deep round bowl, open to the world
            nb = (nrm + V((0, 0, 0.9))).normalized()                   # the bowl tips forward: its rim and a lick of honey show
            b = node('ladle', body, tuple(end + nrm * 0.3 - V((0, 0, 0.36))), nb.to_track_quat('Z', 'Y').to_euler())
            bowl = ball(brass, (0.5, 0.5, 0.36), parent=b, segs=28)
            cut(bowl, ball(None, (0.42, 0.42, 0.36), parent=b, loc=(0, 0, 0.14), segs=28))
            torus(brass, 0.47, 0.055, parent=b, loc=(0, 0, 0.08), segs=28)
            ball(mat(HONEY, 0.25, spec=0.6, coat=0.4, tex=0, ground=0), (0.4, 0.4, 0.1), parent=b, loc=(0, 0, -0.06))   # a puddle of honey wax in it
        else:                                                           # the snuffer: a brass bell on a long crook
            b = node('snuffer', body, tuple(end + nrm * 0.22 - V((0, 0, 0.3))), (0, 0, 0))
            lathe(brass, [(0.46, -0.36), (0.44, -0.24), (0.33, 0.06), (0.2, 0.28), (0.07, 0.42), (0.02, 0.44)], parent=b, segs=24)
            torus(brass, 0.45, 0.05, parent=b, loc=(0, 0, -0.35), segs=28)
            ball(brass, 0.09, parent=b, loc=(0, 0, 0.46))
    # honey dripping down his spine, from the nape to the skirt
    zs = np.linspace(2.35, 0.35, 9)
    spine = [_surf(0.03 * math.sin(i * 1.7), z, 0.03) for i, z in enumerate(zs)]
    tube(honey, spine, [0.12, 0.15, 0.11, 0.16, 0.12, 0.17, 0.13, 0.15, 0.2], parent=body, segs=10, res=3)
    for z, s in ((1.75, 0.16), (1.1, 0.17), (0.4, 0.22)):
        ball(honey, s, parent=body, loc=_surf(0.0, z, 0.05))


# ---- the fork --------------------------------------------------------------------------------------------------------
def _fork(body, hand, d, brass):
    side = V((1, 0, 0)) if abs(d.x) < 0.8 else V((0, 1, 0))
    b = (side - d * side.dot(d)).normalized()
    butt = hand - d * 1.1; neck = hand + d * 1.7
    tube(brass, [tuple(butt), tuple(hand), tuple(neck)], [0.1, 0.11, 0.1], parent=body, segs=10)
    ball(brass, 0.17, parent=body, loc=tuple(butt))
    for t in (-0.38, 0.38):
        torus(brass, 0.13, 0.05, parent=body, loc=tuple(hand + d * t), rot=tuple(d.to_track_quat('Z', 'Y').to_euler()))
    from mathutils import Matrix
    y = d.cross(b)
    rot = Matrix((b, y, d)).transposed().to_euler()
    n = node('forkhead', body, tuple(neck), rot)
    plate(brass, [(-0.14, -0.05), (0.14, -0.05), (0.42, 0.2), (0.6, 0.42), (0.6, 0.55), (-0.6, 0.55), (-0.6, 0.42), (-0.42, 0.2)], 0.16, parent=n, bevel=0.05)
    for x in (-0.5, -0.17, 0.17, 0.5):
        spike(brass, (x, 0, 0.5), (x * 1.08, 0, 1.38), 0.085, parent=n)
    anchor('fork', n, (0, 0, 1.0))
