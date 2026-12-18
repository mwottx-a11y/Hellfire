"""Ilsa the Chainsmith (ilsa), chibi style (see STYLE.md): hub NPC, the smith. A stout, broad-shouldered little smith
who was once made to forge the Ashen King's chains: a soot-black apron over a rust-red tunic, bare freckled forearms
with pale scars, broken iron shackles still on both wrists with chain stubs hanging, short spiky dark hair with one
glowing ember streak, a confident grin and a big smithing hammer.

Frames
  idle    weight on one leg, hammer resting on her shoulder, free fist on her hip.
  idle1   a small gesture: hammer lowered to her side (head on the floor), free hand raised open in greeting.
          Show it now and then (say for 0.6 s every few seconds, or when the player comes into range).

STATES is empty (no AI states) and WALK is empty (she never walks).

Anchors
  hammer  centre of the hammer head: where the game may throw sparks.
  head    top of her head (speech bubble / emote marker).

Keep drawing live on top: sparks off the hammer, her gentle bob, the forge light.
"""
import math
from lib import *

SPEC = dict(id='ilsa', span=84, density=2.2, look='toon', samples=48)

FRAMES = [('idle', dict()), ('idle1', dict(gesture=1.0))]
STATES = {}
WALK = []

TUNIC = '#d0503a'; APRON = '#3c3440'; SKIN = '#f0b088'; SCAR = '#ffe0cc'; HAIR = '#4a2a3e'; EMBER = '#ff8a3a'
TROUSER = '#5a4660'; BOOT = '#40303a'; IRON = '#8a86a0'; IRON_D = '#5a566e'; WOOD = '#9a6a44'; BRASS = '#ffc860'
S = 1.55
HEAD_C, HEAD_R = (0, -0.15, 2.85), (0.98, 0.9, 0.94)


def _shackle(parent, loc, d, iron, iron_d, sway=0.0):
    rot = Vector(d).normalized().to_track_quat('Z', 'Y').to_euler()
    torus(iron, 0.27, 0.08, parent=parent, loc=loc, rot=rot, segs=20, msegs=8)
    p = Vector(loc) + Vector((0, 0, -0.25))
    for k in range(2):                                                # a short broken chain stub
        torus(iron_d, 0.08, 0.035, parent=parent, loc=tuple(p + Vector((sway * k * 0.05, 0, -k * 0.13))), rot=(0, k * 1.57, 0), segs=10, msegs=6)


def build(root, p):
    gs = p.get('gesture', 0.0)
    tunic = mat(TUNIC, 0.65, sheen=0.4, tex=0.15, ground=0.2); apron = mat(APRON, 0.6, sheen=0.2, tex=0.2, ground=0.1)
    skin = mat(SKIN, 0.5, spec=0.25, tex=0, ground=0); hair = mat(HAIR, 0.6, sheen=0.4, tex=0.1, ground=0)
    iron = mat(IRON, 0.35, metal=0.55, tex=0.1, ground=0); iron_d = mat(IRON_D, 0.4, metal=0.5, tex=0.1, ground=0)
    wood = mat(WOOD, 0.6, tex=0.3, ground=0); brass = mat(BRASS, 0.3, metal=0.7, tex=0, ground=0)
    boot = mat(BOOT, 0.5, tex=0.1, ground=0.2); trouser = mat(TROUSER, 0.65, tex=0.15, ground=0.2)

    g = node('g', root, (0, 0, 0), (0, 0, 0), S)
    hipx = 0.08 * (1 - gs)                                            # weight on one leg
    for side in (-1, 1):
        fx = side * 0.42 + (0.1 if side > 0 and not gs else 0)
        limb(trouser, (side * 0.34 + hipx, 0, 0.75), (fx, -0.05, 0.3), 0.3, 0.27, parent=g)
        ball(boot, (0.32, 0.45, 0.25), parent=g, loc=(fx, -0.12, 0.22))
    body = node('body', g, (hipx, 0, 0), (0, 0.06 * (1 - gs), 0))
    lathe(tunic, [(0.62, 0.55), (0.88, 0.7), (0.95, 1.05), (1.02, 1.5), (0.98, 1.85), (0.72, 2.1), (0.35, 2.22)], parent=body, squash=(1, 0.84), subsurf=1)
    lathe(tunic, [(0.95, 0.42), (1.0, 0.55), (0.9, 0.95), (0.86, 1.05)], parent=body, squash=(1, 0.86), subsurf=1)          # tunic skirt
    def apron_fn(u, v):
        x = (u - 0.5) * (1.1 + 0.15 * v)
        return (x, -0.86 - 0.06 * v + 0.2 * (abs(u - 0.5) * 2) ** 2, 1.9 - v * 1.55)
    surface(apron, apron_fn, 5, 7, thickness=0.05, parent=body)
    ball(mat('#5a4a50', 0.6, tex=0.2, ground=0), (0.22, 0.05, 0.15), parent=body, loc=(-0.2, -0.98, 0.85))                # pocket
    limb(iron_d, (-0.22, -1.0, 0.95), (-0.15, -1.02, 1.25), 0.03, parent=body)                                                # tongs in the pocket
    torus(mat('#7a4a32', 0.6, tex=0.2, ground=0), 0.92, 0.07, parent=body, loc=(0, 0, 1.1), scale=(1, 0.86, 1))
    box(brass, (0.24, 0.08, 0.18), parent=body, loc=(0, -0.83, 1.1), bevel=0.03)

    # arms: right hand (-X) holds the hammer, the free (+X) fist on her hip or raised in greeting
    shR = Vector((-0.92, 0, 1.8)); shL = Vector((0.92, 0, 1.8))
    if gs:
        handR = Vector((-1.12, -0.05, 1.08)); hpos = Vector((-1.02, 0.12, 0.26))
        dirv = (hpos - handR).normalized(); hammer_loc = hpos - dirv * 1.55
        handL = Vector((1.15, -0.45, 2.55))
    else:
        handR = Vector((-0.75, -0.5, 1.95)); dirv = Vector((-0.2, 0.7, 0.68)).normalized(); hammer_loc = handR - dirv * 0.2
        handL = Vector((0.98, -0.3, 1.15))
    hammer_rot = dirv.to_track_quat('Z', 'Y').to_euler()
    for sh, hand, side in ((shR, handR, -1), (shL, handL, 1)):
        el = (sh + hand) / 2 + Vector((side * 0.35, 0.2, -0.1 if hand.z < sh.z else 0.0))
        ball(tunic, 0.32, parent=body, loc=tuple(sh))
        limb(tunic, tuple(sh), tuple(el), 0.27, 0.24, parent=body)
        limb(skin, tuple(el), tuple(hand), 0.24, 0.22, parent=body)
        d = hand - el
        _shackle(body, tuple(el + d * 0.75), tuple(d), iron, iron_d, sway=side)
        for k in range(2):                                            # pale scars on the forearm
            q = el + d * (0.3 + k * 0.2)
            limb(mat(SCAR, 0.5, tex=0, ground=0), tuple(q + Vector((-0.1, -0.22, 0.03))), tuple(q + Vector((0.08, -0.22, -0.05))), 0.022, parent=body)
        ball(skin, 0.27 if side > 0 and not gs else 0.25, parent=body, loc=tuple(hand))
        if side > 0 and gs:                                           # open hand, fingers up
            for k in range(4):
                spike(skin, tuple(hand + Vector(((k - 1.5) * 0.09, -0.05, 0.1))), tuple(hand + Vector(((k - 1.5) * 0.13, -0.08, 0.42 - abs(k - 1.5) * 0.05))), 0.06, parent=body)

    # the hammer
    hm = node('hammer', body, tuple(hammer_loc), hammer_rot)
    limb(wood, (0, 0, -0.35), (0, 0, 1.45), 0.08, 0.07, parent=hm)
    box(iron, (0.78, 0.42, 0.42), parent=hm, loc=(0, 0, 1.55), bevel=0.1)
    for x in (-0.3, 0.3):
        torus(brass, 0.24, 0.04, parent=hm, loc=(x, 0, 1.55), rot=(0, math.pi / 2, 0), scale=(1, 1.05, 1))
    anchor('hammer', hm, (0, 0, 1.55))

    # the big head
    head = node('head', body, HEAD_C, (0.0 - gs * 0.05, gs * 0.18, gs * 0.06))
    ball(skin, HEAD_R, parent=head, segs=36)
    for side in (-1, 1):
        ball(skin, (0.12, 0.14, 0.2), parent=head, loc=(side * 0.95, 0.0, 0.0))                      # ears
    hc = lathe(hair, [(0.6, -0.55), (1.0, -0.2), (1.04, 0.25), (0.88, 0.7), (0.5, 0.98), (0.05, 1.04)], parent=head, segs=36, loc=(0, 0.05, 0))
    cut(hc, ball(None, (1.1, 0.9, 0.7), parent=head, loc=(0, -0.85, -0.25), segs=28))
    for k, (x, y, z) in enumerate(((-0.55, -0.55, 0.62), (-0.2, -0.7, 0.66), (0.18, -0.72, 0.64), (0.52, -0.55, 0.6), (-0.3, 0.0, 1.0), (0.3, 0.1, 0.98), (0.0, 0.5, 0.92))):
        spike(glow(EMBER, 1.6, base='#e06a2a') if k == 2 else hair, (x * 0.8, y * 0.8, z - 0.1), (x * 1.05, y * 1.05 - 0.12 * (y < -0.4), z + 0.22), 0.17, parent=head)
    # brass smithing goggles pushed up on the forehead, on a leather strap with a buckle at the back
    leather = mat('#7a4a32', 0.6, tex=0.2, ground=0)
    torus(leather, 0.99, 0.075, parent=head, loc=(0, 0.04, 0.48), rot=(-0.12, 0, 0), scale=(1, 0.93, 1), segs=36, msegs=8)
    for side in (-1, 1):
        c = Vector((side * 0.3, -0.86, 0.56)); n = Vector((side * 0.32, -1.0, 0.25)).normalized()
        rot = n.to_track_quat('Z', 'Y').to_euler()
        torus(brass, 0.19, 0.06, parent=head, loc=tuple(c), rot=rot, segs=20, msegs=8)
        ball(glow('#9ee6ff', 0.35, base='#6ac8e0'), (0.16, 0.16, 0.05), parent=head, loc=tuple(c - n * 0.01), rot=rot)
        ball(flat('#ffffff', 0.4, emit=0.8), (0.045, 0.045, 0.02), parent=head, loc=tuple(c + n * 0.045 + Vector((-0.05, 0, 0.06))), rot=rot)
    box(brass, (0.16, 0.08, 0.1), parent=head, loc=(0, -0.95, 0.55), bevel=0.03)       # bridge
    box(brass, (0.2, 0.08, 0.16), parent=head, loc=(0, 0.95, 0.46), bevel=0.03)        # buckle at the back
    # a stubby tufted ponytail tied with an iron ring, so the back of her head is not a blank dome
    ball(hair, (0.3, 0.28, 0.3), parent=head, loc=(0, 0.92, 0.12))
    spike(hair, (0, 0.98, 0.05), (0.06, 1.32, -0.38), 0.24, parent=head)
    spike(hair, (0, 0.98, 0.05), (-0.18, 1.22, -0.34), 0.16, parent=head)
    torus(iron, 0.17, 0.05, parent=head, loc=(0, 1.05, -0.02), rot=(1.1, 0, 0), segs=16, msegs=6)
    anchor('head', head, (0, 0.06, 1.15))
    f = Face(head, (0, 0, 0), HEAD_R)
    for side in (-1, 1):
        x = side * 0.36
        f.eye(x, 0.02, 0.22, 0.26, iris='#c8682a', iris2='#ffc060', pupil='#2a1008', lid=0.12 if not gs else 0.0, tilt=0.15 if not gs else -0.1,
              iris_size=0.84, pupil_size=0.5, lash=0.5)
        f.brow(x, 0.36, 0.13, 0.2 if not gs else -0.15, 0.08, HAIR, arch=0.1)
        for k in range(3):                                            # freckles
            f.shape(ellipse(side * (0.48 + (k % 2) * 0.1), -0.27 - k * 0.04, 0.025, 0.025, n=8), flat('#c86a4a', 0.6), 'freckle')
    f.blush(-0.6, -0.26, 0.14, 0.07, color='#ff8a7a'); f.blush(0.6, -0.26, 0.14, 0.07, color='#ff8a7a')
    f.stroke([(0.2, 0.2), (0.32, 0.05)], 0.035, flat(SCAR, 0.5, emit=0.1), 'scar', res=1)
    if gs:
        f.mouth(0, -0.38, 0.17, 0.13, 'open', curve=0.5)
    else:
        f.mouth(0.04, -0.4, 0.18, 0.08, 'open', curve=0.8, tongue=False, teeth=True)
