"""Drowned Cantor, chibi style (see STYLE.md): a little floating ghost choir-singer. A soggy teal hood frames a big
glowing pale face with round eyes and a round singing mouth; a frilly choir ruff, a crooked halo over its head, wide
bell sleeves with small pale hands, a ghostly scalloped hem and a strand of kelp draped over the hood.

The model floats (its hem hangs above the floor at z = 0); the game adds the bob.

Frames
  idle      drifting and humming, sleeves hanging open at its sides.
  windup    the intake of breath: arms flung up with a light kindling in each palm, leaning back, mouth a small 'o'.
  attack    the note: pitched forward, both arms thrust out towards the target, mouth wide and glowing.
  hit       (new) wince: >_< eyes, squashed and knocked back, sleeves flapping.

Anchors
  halo    centre of the halo ring (pulse / flare it while casting).
  eye     between the eyes (eye glow).
  mouth   the singing mouth; bullets leave from here.
  handL / handR   the palms (charge glow on windup, muzzle flash on attack).

Keep live in the game: the bob, the soft body glow that grows while casting, a pulse on `halo`, charge glows on the
hands, teleport rings and smoke.
"""
import math
from lib import *

SPEC = dict(id='cantor', span=80, density=2.2, target_z=3.93, look='toon', samples=48)

FRAMES = [('idle', dict()), ('windup', dict(act='windup')), ('attack', dict(act='attack')), ('hit', dict(act='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack'}
WALK = []

ROBE = '#2a9aae'; ROBE_D = '#1a6a88'; HOOD = '#2482a0'; RUFF = '#e8fffa'; FACE = '#d8fff6'; KELP = '#3ea050'
ECTO = '#62f0e2'; GOLD = '#ffd66a'
S = 1.18
BODY = [(0.95, 0.55), (1.18, 0.68), (1.12, 1.15), (0.98, 1.75), (0.78, 2.3), (0.45, 2.62), (0.1, 2.7)]
HEAD_C = (0, -0.05, 3.55)
HOOD_R = (1.32, 1.22, 1.28)
FACE_C, FACE_R = (0, -0.38, -0.08), (1.02, 0.86, 0.98)


def build(root, p):
    act = p.get('act'); hit = 1.0 if act == 'hit' else 0.0
    robe = mat(ROBE, 0.5, sheen=0.4, tex=0.2, ground=0); robe_d = mat(ROBE_D, 0.55, sheen=0.3, tex=0.2, ground=0)
    hood = mat(HOOD, 0.55, sheen=0.4, tex=0.2, ground=0); ruff = mat(RUFF, 0.5, sheen=0.3, emit=RUFF, estr=0.15, tex=0, ground=0)
    face = mat(FACE, 0.5, spec=0.3, emit=FACE, estr=0.35, tex=0, ground=0)
    ecto = glow(ECTO, 2.4, base='#3ad8cc'); kelp = mat(KELP, 0.5, coat=0.4, tex=0.3, ground=0)

    lean = {'windup': -0.22, 'attack': 0.26, 'hit': -0.25}.get(act, 0.0)
    g = node('g', root, (0, hit * 0.25, 0), (0, 0, 0), (S * (1 + 0.07 * hit), S * (1 + 0.07 * hit), S * (1 - 0.1 * hit)))
    body = node('body', g, (0, 0, 0.6), (lean, 0, hit * 0.1))

    # the robe: a ghostly bell with a scalloped hem that trails back when it surges forwards
    sweep = {'attack': 0.45, 'windup': -0.15, 'hit': -0.25}.get(act, 0.1)

    def hem(x, y, z, a, i):                                       # z is body-local (the body node sits 0.6 up)
        k = max(0.0, 1 - (z + 0.6 - 0.55) / 0.9)
        return (x, y + sweep * k * 0.9, z - k * (0.16 + 0.14 * math.cos(a * 7)))
    lathe(robe, [(r, z - 0.6) for r, z in BODY], parent=body, segs=42, squash=(1, 0.92), deform=hem, subsurf=1)
    torus(ecto, 0.98, 0.05, parent=body, loc=(0, sweep * 0.3, 0.12), scale=(1, 0.92, 1))
    # a little gold tassel cord at the front
    tube(mat(GOLD, 0.3, metal=0.7, tex=0, ground=0), [(0.0, -0.98, 1.0), (0.05, -1.05, 0.6), (0.0, -1.0 + sweep * 0.2, 0.2)], 0.045, parent=body)
    ball(mat(GOLD, 0.3, metal=0.7, tex=0, ground=0), (0.09, 0.09, 0.14), parent=body, loc=(0.0, -1.0 + sweep * 0.2, 0.12))
    # frilly choir ruff
    for i in range(16):
        a = i / 16 * math.tau
        ball(ruff, (0.3, 0.3, 0.17), parent=body, loc=(math.cos(a) * 0.7, math.sin(a) * 0.66, 2.0), rot=(0, 0, a))

    # bell sleeves and small pale hands
    for side in (-1, 1):
        sh = Vector((side * 0.72, 0.0, 1.75))
        if act == 'windup':   hand = Vector((side * 1.35, -0.3, 3.75))
        elif act == 'attack': hand = Vector((side * 1.18, -1.55, 2.3))
        elif act == 'hit':    hand = Vector((side * 1.7, 0.1, 2.5))
        else:                 hand = Vector((side * 1.42, -0.35, 1.0))
        el = (sh + hand) / 2 + Vector((side * 0.2, 0.1, 0.0))
        d = (hand - el).normalized()
        tube(robe_d, [tuple(sh), tuple(el), tuple(hand - d * 0.1)], [0.26, 0.32, 0.45], parent=body, segs=16, caps=False)
        torus(ecto, 0.45, 0.04, parent=body, loc=tuple(hand - d * 0.1), rot=tuple(d.to_track_quat('Z', 'Y').to_euler()))
        ball(face, (0.22, 0.2, 0.24), parent=body, loc=tuple(hand + d * 0.1))
        if act in ('windup', 'attack'):                               # light kindling in the palms
            c = hand + (Vector((0, -0.05, 0.4)) if act == 'windup' else d * 0.45)
            ball(glow(ECTO, 2.6 if act == 'windup' else 3.4), 0.2 if act == 'windup' else 0.25, parent=body, loc=tuple(c), segs=12)
        anchor('handL' if side > 0 else 'handR', body, tuple(hand + d * 0.3))

    # the head: a soggy hood round a big glowing face
    hr = {'windup': -0.3, 'attack': 0.12, 'hit': -0.2}.get(act, 0.0)
    head = node('head', body, (HEAD_C[0], HEAD_C[1], HEAD_C[2] - 0.6), (hr - lean * 0.4, 0, hit * 0.15))

    def droop(x, y, z, a, i):
        k = max(0.0, z - 0.6)
        return (x, y + 0.35 * k * k, z - 0.05 * k * k)
    h = lathe(hood, [(0.5, -1.2), (1.08, -1.0), (1.32, -0.45), (1.34, 0.15), (1.18, 0.7), (0.85, 1.05), (0.5, 1.3), (0.2, 1.48), (0.06, 1.55)],
              parent=head, segs=40, squash=(1, 0.93), deform=droop)
    cut(h, ball(None, (1.08, 0.95, 1.04), parent=head, loc=(0, -0.95, -0.12), segs=32))
    ball(face, FACE_R, parent=head, loc=FACE_C, segs=32)
    # a strand of kelp draped over the hood, and a drip
    tube(kelp, [(-0.95, -0.55, 0.7), (-0.6, -0.15, 1.15), (0.0, 0.25, 1.3), (0.5, 0.5, 1.0), (0.9, 0.55, 0.5), (1.15, 0.4, 0.0)], [0.07, 0.11, 0.12, 0.11, 0.1, 0.06], parent=head, flat=0.4, segs=10)
    tube(kelp, [(-0.95, -0.55, 0.7), (-1.2, -0.55, 0.3), (-1.18, -0.65, -0.1)], [0.07, 0.08, 0.04], parent=head, flat=0.4, segs=8)
    ball(ecto, (0.07, 0.07, 0.11), parent=head, loc=(-1.18, -0.68, -0.28))

    f = Face(head, FACE_C, FACE_R)
    iris = dict(iris='#20b8c0', iris2='#b8fff4', glowing=0.35, pupil='#0c2a3a', iris_size=0.82, pupil_size=0.5)
    for side in (-1, 1):
        x = side * 0.36
        if hit:
            f.closed(x, 0.1, 0.19, 0.21, '>' if side < 0 else '<', width=0.08)
            f.brow(x, 0.46, 0.12, -0.3, 0.07, '#1c4a5a', arch=0.0)
            continue
        lid, tilt, look, brow = dict(windup=(0.0, -0.15, (0, 0.5), -0.25), attack=(0.2, 0.35, (0, -0.2), 0.35)).get(act, (0.22, -0.3, (0, 0), -0.2))
        f.eye(x, 0.08, 0.24, 0.3, lid=lid, tilt=tilt, look=look, **iris)
        f.brow(x, 0.45, 0.12, brow, 0.07, '#1c4a5a', arch=0.1)
    f.blush(-0.6, -0.26, 0.15, 0.08, color='#ff9ab8'); f.blush(0.6, -0.26, 0.15, 0.08, color='#ff9ab8')
    if hit:
        f.mouth(0, -0.38, 0.14, 0.1, 'wavy', width=0.05)
    else:
        mw, mh = {'windup': (0.1, 0.16), 'attack': (0.2, 0.36)}.get(act, (0.12, 0.2))
        f.mouth(0, -0.3, mw, mh, 'o', tongue=False, inside='#103a4a')
        if act == 'attack':
            f.shape(ellipse(0, -0.3 - mh * 0.5, mw * 0.7, mh * 0.35), glow(ECTO, 3.5), 'note_glow')
    anchor('eye', head, tuple(f.at(0, 0.08, 0.05)))
    anchor('mouth', head, tuple(f.at(0, -0.4, 0.08)))

    # a crooked halo floating over the hood
    hy, hz = 0.35, 2.05
    torus(glow(GOLD, 2.6), 0.62, 0.075, parent=head, loc=(0.08, hy, hz), rot=(0.25, -0.18, 0), segs=32)
    anchor('halo', head, (0.08, hy, hz))
