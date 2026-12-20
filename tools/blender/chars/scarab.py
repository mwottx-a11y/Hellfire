"""Bone Scarab, chibi style (see STYLE.md): a bone-ivory beetle under a gold-and-lapis scarab shell. A big round bone
head with glowing soulfire-blue eyes, little gold-clubbed antennae and a pair of huge curved mandibles; a lapis
thorax shield trimmed in gold, a striped gold-and-lapis domed shell and six bone legs with gold knee bands.
Back: a winged sun disc painted on the back of the shell.

Frames
  idle       standing, mandibles half open, smug.
  walk0-3    scuttle (tripod gait).
  windup     crouched low and coiled, head down, mandibles drawn wide, scheming squint.
  attack     reared up on its hind legs, front legs raised, mandibles flung open, shouting.
  burrow     sunk in the floor: only the shell top shows in a ring of sand, the eyes peeking over the rim.
  hit        wince: >_< eyes, squashed, hopping back.

Anchors
  eye        between the eyes.
  mandible   between the mandible tips.

SPEC sets target_z so the feet point sits about 75% down the cell (not the usual 85%): read ax/ay from the meta.
"""
import math
from mathutils import Matrix
from lib import *
from lib import _clip

SPAN = 60
SPEC = dict(id='scarab', span=SPAN, density=2.2, target_z=0.25 * SPAN / 10 / math.cos(math.radians(30)), look='toon', samples=48)

FRAMES = [('idle', dict())]
FRAMES += [(f'walk{i}', dict(walk=i / 4)) for i in range(4)]
FRAMES += [('windup', dict(pitch=0.16, drop=0.3, head=0.2, jaw=0.75, face='scheme')),
           ('attack', dict(pitch=-0.72, drop=-0.2, head=0.35, jaw=1.0, rear=1.0, face='shout')),
           ('burrow', dict(burrow=1.0, jaw=0.2, face='peek')),
           ('hit', dict(hit=1.0, pitch=-0.15, jaw=0.5, face='hit'))]

STATES = {'idle': 'idle', 'windup': 'windup', 'attack': 'attack', 'burrow': 'burrow'}
WALK = [f'walk{i}' for i in range(4)]

BONE = '#ecd6aa'; BONE_D = '#cdb08a'; TIP = '#5a3448'; GOLD = '#ecaa30'; GOLD_D = '#b0701e'; LAPIS = '#2c52b8'
SAND = '#b89868'; SAND_D = '#8e7048'; BROW = '#2a1c40'; SUN = '#ff6a3a'
BZ = 0.82
SHELL_C, SHELL_R = (0, 0.35, 0.08), (0.92, 0.98, 0.64)
PRO_C, PRO_R = (0, -0.5, 0.0), (0.78, 0.42, 0.5)
HEAD_P = (0, -0.92, 0.04)
HEAD_R = (0.84, 0.7, 0.74)


def _xf(loc, rot):
    return Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()


class _Top(Face):
    """Decals painted onto the top of the shell, seen from above: face x = right, face z = towards the back (+Y)."""
    def at(self, x, z, d=0.0):
        rx, ry, rz = self.r
        q = (x / rx) ** 2 + (z / ry) ** 2
        if q > 0.985:
            k = math.sqrt(0.985 / q); x, z = x * k, z * k; q = 0.985
        h = rz * math.sqrt(1 - q)
        n = np.array([x / rx ** 2, z / ry ** 2, h / rz ** 2]); n /= np.linalg.norm(n)
        return self.c + np.array([x, z, h]) + n * d


class _Back(Face):
    """Decals on the back (+Y side) of the shell, seen from behind: face x = the viewer's right (-X), face z = up."""
    def at(self, x, z, d=0.0):
        p = Face.at(self, -x, z, d) - self.c
        return self.c + np.array([p[0], -p[1], p[2]])


def _shell(body, gold, gold_d, lapis, back=True):
    ball(gold, SHELL_R, parent=body, loc=SHELL_C, segs=40, subsurf=1)
    top = _Top(body, SHELL_C, SHELL_R)
    rim = ellipse(0, 0, SHELL_R[0] * 0.97, SHELL_R[1] * 0.97, n=48)
    for x0, x1 in ((0.16, 0.3), (0.46, 0.6)):                       # lapis stripes down both wing cases
        for s in (-1, 1):
            band = np.array([(s * x0, -1.2), (s * x1, -1.2), (s * x1, 1.2), (s * x0, 1.2)])
            top.shape(_clip(band, rim), flat(LAPIS, 0.4, spec=0.4), 'stripe')
    tube(gold_d, [tuple(top.at(0, z, 0.02)) for z in np.linspace(-0.72, 0.9, 9)], 0.05, parent=body, res=3)   # the seam
    torus(gold_d, 1.0, 0.06, parent=body, loc=(0, SHELL_C[1], SHELL_C[2] - 0.12), scale=(SHELL_R[0] * 0.99, SHELL_R[1] * 0.99, 1), segs=44)
    if not back: return
    # back detail: a winged sun disc on the back of the shell
    bk = _Back(body, SHELL_C, (SHELL_R[0], SHELL_R[1], SHELL_R[2]))
    bk.shape(ellipse(0, 0.12, 0.2, 0.2), bk.ink, 'disc_ink')
    bk.shape(ellipse(0, 0.12, 0.155, 0.155), glow(SUN, 0.5, base=SUN), 'disc')
    for s in (-1, 1):
        for k, (dz, l) in enumerate(((0.06, 0.5), (-0.04, 0.42), (-0.13, 0.32))):
            bk.stroke([(s * 0.2, 0.14 + dz), (s * (0.2 + l * 0.5), 0.2 + dz), (s * (0.2 + l), 0.16 + dz - k * 0.03)], 0.08 - k * 0.01, flat(LAPIS, 0.4, spec=0.4), 'wing', taper=(1.0, 0.9, 0.3))


def build(root, p):
    walk = p.get('walk'); pitch = p.get('pitch', 0.0); drop = p.get('drop', 0.0); hd = p.get('head', 0.0)
    jaw = p.get('jaw', 0.45); rear = p.get('rear', 0.0); burrow = p.get('burrow', 0.0); hit = p.get('hit', 0.0)
    mood = p.get('face', 'idle')
    ph = (walk or 0) * math.tau; amp = 1.0 if walk is not None else 0.0
    bob = abs(math.cos(ph)) * 0.06 * amp

    bone = mat(BONE, 0.5, spec=0.35, tex=0.12, ground=0.1); bone_d = mat(BONE_D, 0.5, tex=0.1, ground=0.1)
    tip = mat(TIP, 0.5, tex=0.1, ground=0)
    gold = mat(GOLD, 0.3, metal=0.7, tex=0.05, ground=0); gold_d = mat(GOLD_D, 0.35, metal=0.65, tex=0, ground=0)
    lapis = mat(LAPIS, 0.35, spec=0.6, coat=0.3, tex=0.1, ground=0)

    g = node('g', root, (0, hit * 0.1, hit * 0.14), (0, 0, 0), (1 + 0.1 * hit, 1 + 0.1 * hit, 1 - 0.14 * hit))
    if burrow:
        _burrowed(g, bone, gold, gold_d, lapis, mood)
        return
    # rearing up pivots about the back legs
    bl = (0, rear * 0.25, BZ - drop * 0.5 + bob + rear * 0.55); br = (pitch, 0, 0)
    body = node('body', g, bl, br)
    M = _xf(bl, br)

    # six bone legs (tripod gait); rearing lifts the front pair into the air
    for i, by in enumerate((-0.42, 0.15, 0.68)):
        for side in (-1, 1):
            grp = (i % 2 == 0) == (side < 0)
            o = ph + (0 if grp else math.pi)
            s = math.sin(o) * amp
            hip = M @ Vector((side * 0.5, by, -0.32))
            if rear and i == 0:
                foot = M @ Vector((side * 0.95, by - 0.35, -0.2))
            elif rear and i == 1:
                foot = M @ Vector((side * 1.05, by - 0.1, -0.5))
            else:
                fy = by * 1.2 - s * 0.24 + drop * (-0.2, 0.0, 0.15)[i] + rear * 0.55
                fz = 0.09 + max(0.0, math.cos(o)) * 0.16 * amp + hit * 0.1
                foot = Vector((side * (0.98 + 0.08 * (i == 1) + drop * 0.1), fy, fz))
            knee = (hip + foot) / 2 + Vector((side * 0.16, 0, 0.2))
            tube(bone, [tuple(hip), tuple(knee), tuple(foot + Vector((0, 0, 0.06)))], [0.11, 0.095, 0.075], parent=g, res=4, segs=10)
            torus(gold, 0.1, 0.04, parent=g, loc=tuple(knee), rot=tuple((knee - hip).normalized().to_track_quat('Z', 'Y').to_euler()), segs=12, msegs=6)
            ball(tip, (0.12, 0.16, 0.09), parent=g, loc=tuple(foot), subsurf=1)

    ball(bone_d, (0.74, 0.9, 0.34), parent=body, loc=(0, 0.25, -0.25), subsurf=1)          # underside
    _shell(body, gold, gold_d, lapis)
    ball(lapis, PRO_R, parent=body, loc=PRO_C, segs=32, subsurf=1)                         # thorax shield
    torus(gold, 1.0, 0.055, parent=body, loc=(PRO_C[0], PRO_C[1] - 0.02, PRO_C[2] - 0.02), rot=(1.2, 0, 0), scale=(PRO_R[0] * 0.99, PRO_R[2] * 0.99, 1), segs=36)
    _head(body, HEAD_P, hd - pitch * 0.5 + hit * 0.15, jaw, mood, bone, gold, gold_d)


def _head(parent, at, tilt, jaw, mood, bone, gold, gold_d, mandibles=True):
    head = node('head', parent, at, (tilt, 0, 0))
    ball(bone, HEAD_R, parent=head, segs=32, subsurf=1)
    # gold-clubbed antennae
    for side in (-1, 1):
        a = [(side * 0.36, -0.2, 0.6), (side * 0.6, -0.3, 0.92), (side * 0.78, -0.18, 1.08)]
        tube(bone, a, [0.05, 0.04, 0.035], parent=head, segs=8)
        ball(gold, (0.13, 0.11, 0.16), parent=head, loc=a[-1], rot=(0, side * 0.5, 0))
    # huge curved mandibles
    mtips = []
    for side in (-1, 1) if mandibles else ():
        mn = node('mandible', head, (side * 0.38, -0.52, -0.38), (0, 0, side * (0.55 * jaw - 0.12)))
        tube(bone, [(0, 0, 0), (side * 0.12, -0.36, 0.0), (side * 0.0, -0.66, 0.06), (-side * 0.2, -0.8, 0.1)], [0.13, 0.11, 0.075, 0.02], parent=mn, segs=12)
        spike(bone, (side * 0.06, -0.38, 0.0), (-side * 0.12, -0.44, 0.0), 0.05, parent=mn)        # an inner tooth
        mtips.append(Vector((side * 0.38, -0.52, -0.38)) + Matrix.Rotation(side * (0.55 * jaw - 0.12), 3, 'Z') @ Vector((-side * 0.2, -0.8, 0.1)))
    anchor('mandible', head, tuple((mtips[0] + mtips[1]) / 2) if mtips else (0, -0.9, -0.3))

    f = Face(head, (0, 0, 0), HEAD_R)
    if mood != 'peek':
        f.blush(-0.6, -0.2, 0.14, 0.07, color='#ff9a8a'); f.blush(0.6, -0.2, 0.14, 0.07, color='#ff9a8a')
    eye = dict(iris='#2446f0', iris2='#6aa0ff', glowing=0.4, pupil='#0a0c2a', iris_size=0.84)
    for side in (-1, 1):
        x = side * 0.36
        if mood == 'hit':
            f.closed(x, 0.12, 0.19, 0.21, '>' if side < 0 else '<', width=0.075)
            f.brow(x, 0.5, 0.12, -0.3, 0.08, BROW, arch=0.0)
        else:
            lid, tilt, lower, brow, look = dict(idle=(0.16, 0.32, 0.1, 0.4, (0, 0)), scheme=(0.34, 0.5, 0.18, 0.6, (0, -0.3)),
                                                shout=(0.04, 0.45, 0.0, 0.65, (0, 0)), peek=(0.2, 0.3, 0.0, 0.45, (0, -0.2)))[mood]
            f.eye(x, 0.12, 0.23, 0.28, lid=lid, tilt=tilt, lower=lower, look=look, **eye)
            f.brow(x, 0.52 - lid * 0.2, 0.12, brow, 0.08, BROW, arch=0.0)
    anchor('eye', head, tuple(f.at(0, 0.12, 0.05)))
    if mood == 'idle': f.mouth(0, -0.32, 0.22, 0.12, 'open', fangs=2, curve=0.7)
    elif mood == 'scheme': f.mouth(0, -0.32, 0.26, 0.1, 'open', fangs=2, teeth=True, tongue=False, curve=0.85)
    elif mood == 'shout': f.mouth(0, -0.3, 0.22, 0.24, 'open', fangs=2, curve=0.35)
    elif mood == 'peek': pass
    else: f.mouth(0, -0.33, 0.18, 0.1, 'wavy', width=0.055)
    return head


def _burrowed(g, bone, gold, gold_d, lapis, mood):
    """Sunk in the floor: everything below z = 0 is cut away; a ring of sand round the shell top."""
    body = node('body', g, (0, 0.1, -0.24), (-0.06, 0, 0))
    _shell(body, gold, gold_d, lapis, back=False)
    ball(lapis, PRO_R, parent=body, loc=PRO_C, segs=32, subsurf=1)
    torus(gold, 1.0, 0.055, parent=body, loc=(PRO_C[0], PRO_C[1] - 0.02, PRO_C[2] - 0.02), rot=(1.2, 0, 0), scale=(PRO_R[0] * 0.99, PRO_R[2] * 0.99, 1), segs=36)
    head = _head(body, (0, -0.82, 0.02), -0.5, 0.2, mood, bone, gold, gold_d, mandibles=False)   # the mandibles stay buried
    floor = box(None, (8, 8, 4), parent=g, loc=(0, 0, -2.0))
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o is not floor and len(o.data.polygons) > 40 and not o.name.startswith(('stripe', 'wing', 'disc', 'eye', 'sclera', 'iris', 'pupil', 'shine', 'lid', 'brow', 'blush', 'lash', 'mouth', 'fang', 'teeth', 'tongue')):
            cut(o, floor)
    # the sand mound round it
    sand = mat(SAND, 0.8, tex=0.3, ground=0); sand_d = mat(SAND_D, 0.8, tex=0.3, ground=0)
    lathe(sand, [(1.6, 0.0), (1.45, 0.1), (1.22, 0.22), (0.98, 0.3), (0.8, 0.28), (0.7, 0.0)], parent=g, loc=(0, 0.12, 0), squash=(1, 1.1), segs=40, subsurf=1)
    for a, r in ((0.4, 0.1), (1.9, 0.08), (2.7, 0.12), (3.6, 0.09), (4.6, 0.11), (5.5, 0.08)):
        ball(sand_d, (r, r, r * 0.7), parent=g, loc=(math.sin(a) * 1.66, 0.12 - math.cos(a) * 1.8, r * 0.4))
