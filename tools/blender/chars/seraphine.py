"""Seraphine, the Hollow Cantor (boss), chibi style (see STYLE.md): a grand floating choir-mistress. A deep teal hood
frames a glowing pale face with long-lashed eyes and a singing mouth inside a ring of light; four arms (two in wide
bell sleeves), a frilled gold collar with a teal pendant, a scalloped bell of a robe banded with light, and a great
spiked halo standing behind her head.

From behind (the camera sees her back whenever the player is north of her) she has two things of her own: the halo is
a stained-glass rose window (a sun boss, twelve rose and teal lancets lined up with the spikes, blue roundels), lit from
within and set far enough back that the hood never pokes through it; and a pale veil, hung from the collar and draped
over the robe, with a staff and two beamed quavers sewn on it, a glowing scalloped hem with a pearl at each point and
gold edging. The glass shows from the front too, as a jewelled crescent above the hood.

The model floats (hem well above the floor); the game adds the bob.

Frames
  idle      hovering: lower arms open with palms up, upper arms raised in a blessing, scowling over a sharp-toothed
            smirk.
  windup    drawing breath: lower hands cup a kindling light at her chest, upper arms rise overhead, eyes narrowed,
            head tilted back, halo spikes lengthening. Reads as "about to cast".
  cast0     the song, beat A: upper arms flung wide and high, lower arms thrust forward, all four palms alight, singing
            a fanged howl under a scowl.
  cast1     the song, beat B: upper arms thrown forward over her head, lower arms swept wide. Alternate cast0/cast1
            at about 4 frames per second for the whole 'cast' state.
  recover   spent: head bowed, droopy-eyed, all four arms hanging, halo dimmed with its spikes drawn in.
  roar      phase-two enrage: arched back, arms flung out, furious, halo blazing with its longest spikes, robe flared.
  hit       (new) wince: >_< eyes, squashed and knocked back.
  ('gone' draws nothing.)

Anchors
  halo    centre of the spiked halo and its rose window (behind the head, edge-on from the side). From behind, the
          game burns the phase-2 white glow here instead of on the hidden face.
  face    the ring of light round her face. In phase 2 the game draws a white ring / glow here.
  core    the pendant on her chest.
  handUL, handUR, handLL, handLR   the four palms (upper/lower, her left = +X / right = -X).

Keep live in the game: the bob, the big soft body glow, hand glows while casting, the phase-2 white face ring, blink
rings / smoke, beams and bullets.
"""
import math
from lib import *

SPEC = dict(id='seraphine', span=186, density=1.7, target_z=9.18, look='toon', samples=40, toon=dict(bands=((0.0, 0.44), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3))))

FRAMES = [('idle', dict(pose='idle')), ('windup', dict(pose='windup')), ('cast0', dict(pose='cast0')),
          ('cast1', dict(pose='cast1')), ('recover', dict(pose='recover')), ('roar', dict(pose='roar')), ('hit', dict(pose='hit'))]
STATES = {'idle': 'idle', 'windup': 'windup', 'cast': 'cast0', 'recover': 'recover', 'roar': 'roar', 'gone': None}
WALK = []

ROBE = '#1f9ab4'; ROBE_D = '#16708e'; HOOD = '#1a6c90'; PALE = '#e4fff8'; GOLD = '#ffd66a'; ECTO = '#62f0e2'
BROW = '#164050'; INSIDE = '#0c3040'
VEIL = '#8fe2da'; STAFF = '#2f8ea4'; NOTE = '#173a52'; ROSE = '#ff6aa8'; BLUE = '#5a86ff'; LEAD = '#1a2236'
S = 2.46
V = Vector
# per pose: lean, head pitch, halo power, palms lit, face, upper hand, lower hand (for the +X side; mirrored)
POSES = {
    'idle':    (0.0, 0.0, 0.0, False, 'hum', V((1.55, -0.3, 3.55)), V((1.65, -0.7, 1.5))),
    'windup':  (-0.08, -0.25, 0.5, True, 'breath', V((1.0, -0.15, 4.55)), V((0.42, -1.05, 1.95))),
    'cast0':   (0.08, 0.05, 1.0, True, 'sing', V((1.95, -0.25, 4.15)), V((1.25, -1.4, 2.05))),
    'cast1':   (0.08, 0.05, 1.0, True, 'sing', V((0.95, -0.95, 4.35)), V((2.05, -0.5, 2.0))),
    'recover': (0.12, 0.35, -0.6, False, 'tired', V((1.35, -0.3, 1.95)), V((1.15, -0.4, 1.0))),
    'roar':    (-0.08, -0.4, 1.5, True, 'roar', V((2.05, 0.3, 4.25)), V((2.2, 0.0, 2.6))),
    'hit':     (-0.18, -0.2, 0.2, False, 'hit', V((1.75, 0.2, 3.3)), V((1.85, 0.15, 1.45))),
}
BODY = [(1.12, 0.25), (1.32, 0.38), (1.24, 0.95), (1.0, 1.6), (0.78, 2.2), (0.5, 2.55), (0.15, 2.7)]


def build(root, p):
    pose = p['pose']
    lean, pitch, power, lit, mood, up_h, lo_h = POSES[pose]
    hit = 1.0 if pose == 'hit' else 0.0
    robe = mat(ROBE, 0.5, sheen=0.5, tex=0.15, ground=0.35); robe_d = mat(ROBE_D, 0.55, sheen=0.4, tex=0.15, ground=0.35)
    hood = mat(HOOD, 0.5, sheen=0.5, tex=0.15, ground=0); pale = mat(PALE, 0.5, spec=0.3, emit=PALE, estr=0.3, tex=0, ground=0)
    gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0); ecto = glow(ECTO, 2.4, base='#3ad8cc')

    g = node('g', root, (0, hit * 0.2, 0), (0, 0, 0), (S * (1 + 0.06 * hit), S * (1 + 0.06 * hit), S * (1 - 0.09 * hit)))
    body = node('body', g, (0, 0, 0.6), (lean, 0, hit * 0.08))
    sweep = {'roar': -0.35, 'cast0': 0.25, 'cast1': 0.25, 'hit': -0.3}.get(pose, 0.05)

    def hem(x, y, z, a, i):
        k = max(0.0, 1 - (z - 0.25) / 0.9)
        flare = 1 + (0.15 if pose == 'roar' else 0) * k
        return (x * flare, y * flare + sweep * k * 0.7, z - k * (0.1 + 0.1 * math.cos(a * 9)))
    lathe(robe, BODY, parent=body, segs=48, squash=(1, 0.92), deform=hem, subsurf=1)
    for z, r in ((0.55, 1.29), (1.25, 1.12)):                              # glowing bands
        torus(ecto, r, 0.045, parent=body, loc=(0, sweep * (0.25 if z < 1 else 0.05), z), scale=(1, 0.92, 1))
    # frilled gold collar and the pendant
    for i in range(18):
        a = i / 18 * math.tau
        ball(gold if i % 2 else mat('#fff4d0', 0.5, tex=0, ground=0), (0.26, 0.26, 0.14), parent=body, loc=(math.cos(a) * 0.62, math.sin(a) * 0.58, 2.42), rot=(0, 0, a))
    ball(gold, (0.2, 0.09, 0.24), parent=body, loc=(0, -0.86, 1.95))
    ball(glow(ECTO, 3.0), (0.13, 0.07, 0.16), parent=body, loc=(0, -0.92, 1.95))
    anchor('core', body, (0, -0.95, 1.95))
    # a pale veil hung from her collar and draped over the back of the robe, with sheet music sewn on it
    _veil(body, pose, sweep, robe_d)

    # four arms: the upper pair in fitted sleeves, the lower pair in wide bell sleeves
    for side in (-1, 1):
        for name, sh, hand, bell in (('handU', V((side * 0.72, 0.05, 2.4)), up_h, False), ('handL', V((side * 0.82, -0.05, 1.85)), lo_h, True)):
            hand = V((hand.x * side, hand.y, hand.z))
            el = (sh + hand) / 2 + V((side * 0.25, 0.15, -0.1))
            d = (hand - el).normalized()
            if bell:
                tube(robe_d, [tuple(sh), tuple(el), tuple(hand - d * 0.12)], [0.22, 0.28, 0.42], parent=body, segs=16, caps=False)
                torus(ecto, 0.42, 0.035, parent=body, loc=tuple(hand - d * 0.12), rot=tuple(d.to_track_quat('Z', 'Y').to_euler()))
            else:
                tube(robe_d, [tuple(sh), tuple(el), tuple(hand - d * 0.1)], [0.2, 0.18, 0.16], parent=body, segs=12)
                torus(gold, 0.17, 0.05, parent=body, loc=tuple(hand - d * 0.12), rot=tuple(d.to_track_quat('Z', 'Y').to_euler()))
            ball(pale, (0.2, 0.18, 0.22), parent=body, loc=tuple(hand + d * 0.08))
            palm = hand + d * 0.3
            if lit:
                ball(glow(ECTO, 2.8), 0.16, parent=body, loc=tuple(palm), segs=12)
            anchor(name + ('L' if side > 0 else 'R'), body, tuple(palm))

    # the head: a deep hood round a glowing face in a ring of light
    head = node('head', body, (0, -0.05, 3.55), (pitch - lean * 0.4 + hit * 0.1, 0, hit * 0.12))

    def droop(x, y, z, a, i):
        k = max(0.0, z - 0.5)
        return (x, y + 0.3 * k * k, z - 0.04 * k * k)
    h = lathe(hood, [(0.6, -1.25), (1.18, -1.05), (1.42, -0.45), (1.45, 0.2), (1.28, 0.78), (0.95, 1.15), (0.55, 1.45), (0.2, 1.65), (0.05, 1.72)],
              parent=head, segs=44, squash=(1, 0.94), deform=droop)
    cut(h, ball(None, (1.12, 0.98, 1.1), parent=head, loc=(0, -1.02, -0.1), segs=32))
    FC, FR = (0, -0.42, -0.1), (1.06, 0.88, 1.02)
    ball(pale, FR, parent=head, loc=FC, segs=36)
    ring = 1.02 + 0.04 * max(0.0, power)
    torus(glow(ECTO, 2.4 + max(0.0, power) * 1.2), ring, 0.06, parent=head, loc=(0, -0.98, -0.1), rot=(math.pi / 2 - 0.12, 0, 0), scale=(1.0, 1.06, 1), segs=40)
    anchor('face', head, (0, -1.25, -0.1))
    f = Face(head, FC, FR)
    iris = dict(iris='#1ec0c8', iris2='#c8fff6', glowing=0.35 + max(0.0, power) * 0.25, pupil='#0a2a38', iris_size=0.8, pupil_size=0.48, lash=1.5)
    for side in (-1, 1):
        x = side * 0.38
        if mood == 'hit':
            f.closed(x, 0.06, 0.2, 0.22, '>' if side < 0 else '<', width=0.08)
            f.brow(x, 0.46, 0.13, -0.3, 0.07, BROW, arch=0.0)
        else:
            # the scowl: heavy slanted lids, a squint from below, V brows (recover stays droopy, roar wide with fury)
            lid, tilt, lower, look = dict(hum=(0.36, 0.7, 0.12, (0, 0)), breath=(0.3, 0.65, 0.1, (0, 0.25)), sing=(0.26, 0.7, 0.1, (0, 0.15)),
                                                tired=(0.5, -0.4, 0.0, (0, -0.5)), roar=(0.1, 0.65, 0.0, (0, 0)))[mood]
            f.eye(x, 0.04, 0.26, 0.31, lid=lid, tilt=tilt, lower=lower, look=look, **iris)
            if mood == 'tired':
                f.brow(x, 0.46 - lid * 0.2, 0.13, -0.35, 0.065, BROW, arch=0.15)
            else:
                f.brow(x, 0.4, 0.16, 0.75 if mood != 'roar' else 0.7, 0.085, BROW, arch=0.0)
    if mood in ('hit', 'tired'):
        f.blush(-0.6, -0.3, 0.15, 0.08, color='#ff9ab8'); f.blush(0.6, -0.3, 0.15, 0.08, color='#ff9ab8')
    f.shape(ellipse(0.5, -0.5, 0.025, 0.025, n=10), flat('#3a1a3a', 0.6), 'beauty_mark')
    if mood in ('hum', 'breath'):                                         # a thin, sharp-toothed smirk
        f.mouth(0.03, -0.36, 0.3, 0.17, 'open', fangs=2, teeth=True, tongue=False, curve=0.8, inside=INSIDE)
    elif mood == 'sing':                                                  # the song as a fanged howl
        f.mouth(0, -0.28, 0.27, 0.4, 'open', fangs=2, teeth=True, tongue=False, curve=0.15, inside=INSIDE)
        f.shape(ellipse(0, -0.5, 0.1, 0.08), glow(ECTO, 3.0), 'note')
    elif mood == 'tired':
        f.mouth(0, -0.4, 0.12, 0.08, 'wavy', width=0.045)
    elif mood == 'roar':
        f.mouth(0, -0.3, 0.24, 0.3, 'open', fangs=2, curve=0.1, inside=INSIDE)
    else:
        f.mouth(0, -0.4, 0.14, 0.09, 'wavy', width=0.05)

    # the great spiked halo standing behind the head
    halo = node('halo', body, (0, 1.55, 3.75), (-0.08, 0, 0))     # far enough back that the hood never pokes through the window
    hm = glow(GOLD, 2.2 if power >= 0 else 1.0, base='#e0b040'); hg = glow(ECTO, 2.6 if power >= 0 else 1.0)
    torus(hm, 1.55, 0.08, parent=halo, rot=(math.pi / 2, 0, 0), segs=56, msegs=8)
    torus(hg, 1.35, 0.035, parent=halo, rot=(math.pi / 2, 0, 0), segs=56, msegs=6)
    for i in range(12):
        a = i / 12 * math.tau
        L = max(0.18, 0.38 + (i % 2) * 0.32 + power * 0.18)
        ca, sa = math.sin(a), math.cos(a)
        tube(hm, [(ca * 1.55, 0, sa * 1.55), (ca * (1.55 + L * 0.5), 0, sa * (1.55 + L * 0.5)), (ca * (1.55 + L), 0, sa * (1.55 + L))], [0.1, 0.07, 0.012], parent=halo, segs=8)
        if i % 2 == 0:
            ball(hg, 0.07, parent=halo, loc=(ca * 1.55, -0.06, sa * 1.55))
    anchor('halo', halo, (0, 0, 0))
    _rose(halo, power)



# ---- the back: a veil of sheet music and a rose window in the halo -------------------------------------------------
Z0, Z1 = 2.55, 0.42                                   # the veil's top (hidden under the collar) and its hem


def _robe_r(z):
    return float(np.interp(z, [b[1] for b in BODY], [b[0] for b in BODY]))


def _veil_fn(pose, sweep):
    """veil(u, v) -> point in body space: u across (0..1, left to right seen from behind), v down (0 at the collar)."""
    def f(u, v):
        z = Z0 - (Z0 - Z1) * v
        z -= 0.11 * abs(math.cos(math.pi * 5 * (u - 0.5))) * v ** 6          # five scallops along the hem
        th = (u - 0.5) * (0.62 + 0.72 * v)
        R = _robe_r(z) + 0.09 + 0.12 * v * v + 0.025 * math.cos(th * 9) * v   # clear of the robe, a few soft folds
        x, y = R * math.sin(th), 0.92 * R * math.cos(th)
        k = max(0.0, 1 - (z - 0.25) / 0.9)                                     # follow the robe's hem as it sweeps
        flare = 1 + (0.15 if pose == 'roar' else 0) * k
        return (x * flare, y * flare + sweep * k * 0.7, z)
    return f


class _VeilBack(Face):
    """Decals on the back of the veil: face point (x, z) is x units across and z units up, as seen from behind
    (so +x is the model's -X)."""
    def __init__(self, parent, fn, ink=INK):
        super().__init__(parent, (0, 0, 0), 1.0, ink)
        self.fn = fn; self.d = 0.034                                            # half the veil's thickness and a hair

    def _p(self, x, z):
        v = min(1.0, max(0.0, (Z0 - z) / (Z0 - Z1)))
        R = _robe_r(z) + 0.09 + 0.12 * v * v
        th = math.asin(max(-0.95, min(0.95, -x / R)))
        return np.array(self.fn(0.5 + th / (0.62 + 0.72 * v), v))

    def at(self, x, z, d=0.0):
        e = 1e-3
        n = np.cross(self._p(x, z + e) - self._p(x, z - e), self._p(x + e, z) - self._p(x - e, z))
        n /= np.linalg.norm(n)
        p = self._p(x, z)
        if n[0] * p[0] + n[1] * p[1] < 0: n = -n
        return p + n * d


def _veil(body, pose, sweep, trim):
    fn = _veil_fn(pose, sweep)
    surface(mat(VEIL, 0.5, sheen=0.6, tex=0.1, ground=0.25), fn, 17, 14, thickness=0.05, parent=body, subsurf=1)
    gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0)
    lift = lambda u, v, d: tuple(np.array(fn(u, v)) + np.array([math.sin((u - 0.5) * 1.3), math.cos((u - 0.5) * 1.3), 0]) * d)
    us = np.linspace(0.0, 1.0, 41)
    tube(glow(ECTO, 2.2), [lift(u, 1.0, 0.03) for u in us], 0.045, parent=body, res=1, segs=8, caps=True)   # glowing hem
    for u in (0.0, 1.0):                                                        # gold edging down both sides
        tube(gold, [lift(u, v, 0.02) for v in np.linspace(0.12, 1.0, 12)], 0.04, parent=body, res=2, segs=8)
    for u in (0.1, 0.3, 0.5, 0.7, 0.9):                                         # a pearl at the point of each scallop
        ball(mat('#f4fff8', 0.3, spec=0.6, tex=0, ground=0), 0.075, parent=body, loc=lift(u, 1.0, 0.0), segs=12)
    f = _VeilBack(body, fn)
    zs = [1.0 + i * 0.105 for i in range(5)]                                   # a five-line staff
    for z in zs:
        v = (Z0 - z) / (Z0 - Z1); w = (_robe_r(z) + 0.1) * math.sin((0.62 + 0.72 * v) * 0.5) * 0.86
        f.stroke([(-w, z), (0, z), (w, z)], 0.032, flat(STAFF, 0.6), taper=(0.6, 1, 0.6))
    note = flat(NOTE, 0.5)
    for x, z in ((-0.24, zs[0] + 0.02), (0.2, zs[1] + 0.03)):                  # two beamed quavers
        f.shape(ellipse(x, z, 0.105, 0.075, rot=0.45), note, 'note')
    f.stroke([(-0.15, zs[0] + 0.05), (-0.15, zs[0] + 0.52)], 0.05, note, taper=(1, 1))
    f.stroke([(0.29, zs[1] + 0.06), (0.29, zs[1] + 0.58)], 0.05, note, taper=(1, 1))
    f.stroke([(-0.15, zs[0] + 0.5), (0.07, zs[0] + 0.535), (0.29, zs[1] + 0.56)], 0.1, note, taper=(1, 1))


def _rose(halo, power):
    """A stained-glass rose window filling the halo: a sun boss, twelve lancets lined up with the spikes, and blue
    roundels between their tips. The glass is lit from within, and shows from both sides."""
    s = (1 + 0.18 * max(0.0, power)) if power >= 0 else 0.5
    lead = mat(LEAD, 0.7, tex=0, ground=0)
    teal, rose, blue, sun = glow('#3fd8d0', 1.2 * s), glow(ROSE, 1.5 * s), glow(BLUE, 1.5 * s), glow('#ffe39a', 1.7 * s)
    gold = mat(GOLD, 0.3, metal=0.75, tex=0, ground=0)

    def circ(r, n=40, cx=0.0, cz=0.0):
        return [(cx + r * math.sin(a), cz + r * math.cos(a)) for a in np.linspace(0, math.tau, n, endpoint=False)]

    def polar(r, a):
        return (r * math.sin(a), r * math.cos(a))
    plate(lead, circ(1.34, 56), thickness=0.06, parent=halo)
    w = math.pi / 12 * 0.8
    for side in (-1, 1):
        y = side * 0.045
        plate(sun, circ(0.3, 32), 0.03, parent=halo, loc=(0, y, 0))
        torus(gold, 0.35, 0.04, parent=halo, loc=(0, y * 1.2, 0), rot=(math.pi / 2, 0, 0), segs=36, msegs=6)
        for i in range(12):
            a = i / 12 * math.tau
            petal = ([polar(0.44, a + t) for t in np.linspace(-w * 0.8, w * 0.8, 5)] +
                     [polar(0.78, a + w), polar(1.02, a + w * 0.82), polar(1.18, a + w * 0.45), polar(1.27, a),
                      polar(1.18, a - w * 0.45), polar(1.02, a - w * 0.82), polar(0.78, a - w)])
            plate(rose if i % 2 == 0 else teal, petal, 0.03, parent=halo, loc=(0, y, 0))
            plate(blue, circ(0.1, 16, *polar(1.13, a + math.pi / 12)), 0.03, parent=halo, loc=(0, y, 0))
