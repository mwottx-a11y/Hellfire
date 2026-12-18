"""Shared builders for the environment props (pillars, braziers, urns, floor clutter, wall columns).

Every prop module in this folder is one sprite id with the usual SPEC / FRAMES / build / STATES / WALK interface
(see chars/), rendered in one direction only (SPEC dirs=[0]). The builders here take the biome name.

Game-aligned pieces (pillars, wall columns) are built inside `grid(root)`, a node turned 45 degrees about Z, so that
inside it +X is game east, +Y is game north and -Y is game south; the faces the camera sees are the south (-Y) and
west (-X) faces. Round pieces (braziers, urns, clutter) are built straight on the root.
"""
import math, random
import bpy, bmesh
import numpy as np
from lib import *
from lib import _finish, _kw

TAU = math.tau
_h = lambda s: sum(map(ord, s))      # a stable per-biome number (str hash() changes between runs)

PAL = {
    'hub': dict(floor='#4a3a36', trim='#8a6a4e', inlay='#e8a04a', wallFace='#3a2a2a', wallLow='#5a4038', wallTop='#7a5a48',
                vein='#ff7a2a', fire=('#ff5a1a', '#ffb347'), glaze='#7a3e2a'),
    'vaults': dict(floor='#46333a', trim='#7d5a4c', inlay='#ff7a2a', wallFace='#2f1f27', wallLow='#4d3438', wallTop='#6d4a44',
                   vein='#ff4a12', fire=('#ff5a1a', '#ffb347'), glaze='#5a2a26'),
    'choir': dict(floor='#2f4a50', trim='#6fa0a0', inlay='#5cf0d8', wallFace='#1c3038', wallLow='#2f4c54', wallTop='#4f7a7e',
                  vein='#1fb8a8', fire=('#19b8c9', '#7ff0e8'), glaze='#1f5a60'),
    'court': dict(floor='#2c2438', trim='#b08a48', inlay='#f0c860', wallFace='#1d1628', wallLow='#32263f', wallTop='#5a4668',
                  vein='#8a3cf0', fire=('#8a3cf0', '#d890ff'), glaze='#3e2560'),
}


def spec(pid, span, up, down=None, outline=0.82):
    """SPEC for a one-direction prop. `up` / `down`: game px the art reaches above / below the origin on screen;
    the camera is centred between them."""
    down = span * 0.15 if down is None else down
    tz = (up - down) / 2 / 10 / math.cos(math.radians(30))
    return dict(id=pid, span=span, density=2.4, dirs=[0], target_z=round(tz, 3), outline=outline,
                scene=dict(rim='#c8d4ff', rim_strength=3.0))


def grid(root):
    """Node whose local axes are the game's: +X east, +Y north, -Y south."""
    return node('grid', root, rot=(0, 0, math.radians(45)))


# --------------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------------
def _sock(node_, ident):
    return next(s for s in node_.inputs if s.identifier == ident)


def stone(c1, c2=None, rough=0.82, scale=1.4, grime=None, grime_h=1.6, grime_k=0.7, soot=None, soot_z=4.0, cavity=0.55,
          bump=0.25, coat=0.0, spec=0.35, streak=False, metal=0.0, soot_top=None):
    """Stone with two-tone mottling, dirt in the crevices (ambient occlusion), optional grime rising from the floor
    (moss, algae, ash) and soot gathering from soot_z upwards."""
    key = f'st|{c1}|{c2}|{rough}|{scale}|{grime}|{grime_h}|{grime_k}|{soot}|{soot_z}|{cavity}|{bump}|{coat}|{spec}|{streak}|{metal}'
    m = bpy.data.materials.get(key)
    if m: return m
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes.new; L = nt.links.new
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = rough; b.inputs['Specular IOR Level'].default_value = spec
    b.inputs['Coat Weight'].default_value = coat; b.inputs['Metallic'].default_value = metal
    tc = N('ShaderNodeTexCoord')
    vec = tc.outputs['Object']
    if streak:
        mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1, 1, 0.18); L(vec, mp.inputs['Vector']); vec = mp.outputs[0]
    n1 = N('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = scale; n1.inputs['Detail'].default_value = 4; n1.inputs['Roughness'].default_value = 0.55
    L(vec, n1.inputs['Vector'])
    ramp = N('ShaderNodeValToRGB'); el = ramp.color_ramp.elements
    el[0].position = 0.32; el[0].color = hex2lin(c1); el[1].position = 0.68; el[1].color = hex2lin(c2 or c1)
    L(n1.outputs[0], ramp.inputs[0])
    n2 = N('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale * 7; n2.inputs['Detail'].default_value = 2
    L(tc.outputs['Object'], n2.inputs['Vector'])
    fine = N('ShaderNodeMapRange'); L(n2.outputs[0], fine.inputs[0])
    fine.inputs[1].default_value = 0.3; fine.inputs[2].default_value = 0.7; fine.inputs[3].default_value = 0.84; fine.inputs[4].default_value = 1.1
    ao = N('ShaderNodeAmbientOcclusion'); ao.samples = 8; ao.inputs['Distance'].default_value = 0.35
    cav = N('ShaderNodeMapRange'); L(ao.outputs['AO'], cav.inputs[0]); cav.inputs[3].default_value = 1 - cavity; cav.inputs[4].default_value = 1.0
    mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L(fine.outputs[0], mul.inputs[0]); L(cav.outputs[0], mul.inputs[1])
    col = N('ShaderNodeVectorMath'); col.operation = 'SCALE'; L(ramp.outputs[0], col.inputs[0]); L(mul.outputs[0], col.inputs['Scale'])
    out = col.outputs[0]
    geo = N('ShaderNodeNewGeometry'); sep = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], sep.inputs[0])
    n3 = N('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = scale * 2.2; n3.inputs['Detail'].default_value = 3
    L(tc.outputs['Object'], n3.inputs['Vector'])

    def layer(out, color, z0, z1, k):
        f = N('ShaderNodeMapRange'); L(sep.outputs['Z'], f.inputs[0])
        f.inputs[1].default_value = z0; f.inputs[2].default_value = z1; f.inputs[3].default_value = 1.0; f.inputs[4].default_value = 0.0
        nn = N('ShaderNodeMapRange'); L(n3.outputs[0], nn.inputs[0])
        nn.inputs[1].default_value = 0.35; nn.inputs[2].default_value = 0.62; nn.inputs[3].default_value = 0.15; nn.inputs[4].default_value = 1.0
        ff = N('ShaderNodeMath'); ff.operation = 'MULTIPLY'; L(f.outputs[0], ff.inputs[0]); L(nn.outputs[0], ff.inputs[1])
        fk = N('ShaderNodeMath'); fk.operation = 'MULTIPLY'; L(ff.outputs[0], fk.inputs[0]); fk.inputs[1].default_value = k
        mx = N('ShaderNodeMix'); mx.data_type = 'RGBA'
        L(fk.outputs[0], _sock(mx, 'Factor_Float')); L(out, _sock(mx, 'A_Color'))
        _sock(mx, 'B_Color').default_value = hex2lin(color)
        return next(o for o in mx.outputs if o.identifier == 'Result_Color')
    if grime: out = layer(out, grime, 0.0, grime_h, grime_k)
    if soot: out = layer(out, soot, soot_top or soot_z + 2.0, soot_z, 0.8)
    L(out, b.inputs['Base Color'])
    if bump > 0:
        bp = N('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.04
        L(n2.outputs[0], bp.inputs['Height']); L(bp.outputs[0], b.inputs['Normal'])
    return m


def metal(color, rough=0.4, tex=0.5):
    return mat(color, rough, metal=0.85, tex=tex, ground=0)


def glaze(color, rough=0.32):
    return mat(color, rough + 0.12, spec=0.45, coat=0.3, tex=0.45, ground=0.3)


# --------------------------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------------------------
def _lumptex(scale):
    t = bpy.data.textures.get(f'lump{scale}')
    if t is None:
        t = bpy.data.textures.new(f'lump{scale}', 'CLOUDS'); t.noise_scale = scale; t.noise_depth = 2
    return t


def rock(material, size, lump=0.04, lump_scale=0.55, bevel=0.1, cuts=None, segs=3, name='rock', **kw):
    """Box with rounded edges and a lumpy, hand-cut surface. The workhorse for stone blocks."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    n = cuts if cuts is not None else max(1, min(10, int(max(size) / 0.3)))
    if n > 0:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=n, use_grid_fill=True)
    ob = _finish(name, bm, material, **_kw(kw, smooth=True, bevel=bevel))
    if 'bev' in ob.modifiers: ob.modifiers['bev'].segments = segs
    if 'wn' in ob.modifiers: ob.modifiers.remove(ob.modifiers['wn'])
    if lump > 0:
        d = ob.modifiers.new('disp', 'DISPLACE'); d.texture = _lumptex(lump_scale); d.strength = lump; d.mid_level = 0.5
        d.texture_coords = 'GLOBAL'
    return ob


def chip(target, loc, size, rot=(0.4, 0.5, 0.3)):
    """Knock a chunk off a block (boolean)."""
    c = box(None, size, loc=loc, rot=rot, parent=target.parent)
    return cut(target, c)


def rune(parent, glowmat, loc, rot=(0, 0, 0), s=1.0, kind=0, back=None, r=0.07):
    """Glowing rune strokes on a face lying in the local XZ plane (facing -Y), centred on loc."""
    n = node('rune', parent, loc, rot)
    shapes = [
        [((0, -1), (0, 1)), ((0, 0.45), (-0.55, -0.1)), ((0, 0.45), (0.55, -0.1)), ((-0.45, -0.75), (0.45, -0.75))],
        [((0, -1), (0, 1)), ((-0.5, 0.6), (0.5, 0.6)), ((-0.5, 0.6), (0, -0.2)), ((0.5, 0.6), (0, -0.2))],
        [((-0.5, -1), (0, 1)), ((0.5, -1), (0, 1)), ((-0.3, -0.2), (0.3, -0.2)), ((0, -1), (0, -0.55))],
        [((0, -1), (0, 1)), ((-0.55, 0.5), (0.55, 0.5)), ((-0.55, -0.3), (0.55, -0.3)), ((-0.55, 0.5), (-0.55, -0.3)), ((0.55, 0.5), (0.55, -0.3))],
    ][kind % 4]
    if back:
        plate(back, [(-0.8 * s, -1.25 * s), (0.8 * s, -1.25 * s), (0.8 * s, 1.25 * s), (-0.8 * s, 1.25 * s)], 0.04, parent=n, loc=(0, 0.03, 0))
    for (a, b) in shapes:
        limb(glowmat, (a[0] * s, -0.02, a[1] * s), (b[0] * s, -0.02, b[1] * s), r * s, parent=n, segs=8)
    return n


def ring_lathe(material, r, z, h, segs=4, rot45=True, bevel=0.03, parent=None, inner=0.0):
    """Square (segs=4) or round band around a shaft: r = half width."""
    rr = r * (math.sqrt(2) if segs == 4 else 1)
    o = lathe(material, [(rr * 0.98, z - h / 2), (rr, z - h / 2 + 0.02), (rr, z + h / 2 - 0.02), (rr * 0.98, z + h / 2)], segs=segs,
              parent=parent, rot=(0, 0, math.pi / 4 if (segs == 4 and rot45) else 0), smooth=segs > 4, bevel=bevel)
    return o


def coals(parent, r, z, hot, hotter, rng, n=24, dark='#1c1416'):
    """A heap of coals filling a bowl of radius r whose surface is at height z."""
    dk = mat(dark, 0.9, tex=0.6, ground=0)
    ash = mat('#4a3e3c', 0.95, tex=0.6, ground=0)
    ball(dk, (r * 0.92, r * 0.92, 0.16), parent=parent, loc=(0, 0, z - 0.04), segs=20)
    for i in range(n):
        a = rng.uniform(0, TAU); d = r * 0.82 * math.sqrt(rng.uniform(0, 1))
        s = rng.uniform(0.13, 0.24)
        k = rng.random()
        m = hotter if k < 0.15 else hot if k < 0.5 else dk if k < 0.88 else ash
        ball(m, (s, s * rng.uniform(0.75, 1.0), s * 0.7), parent=parent, segs=10,
             loc=(d * math.cos(a), d * math.sin(a), z + 0.06 + (r - d) * 0.12 + rng.uniform(0, 0.08)), rot=(0, 0, rng.uniform(0, 3)))


def rubble(parent, material, rng, n, spread, smin=0.25, smax=0.7, center=(0, 0), lump=0.05, flat=0.7):
    for i in range(n):
        a = rng.uniform(0, TAU); d = spread * math.sqrt(rng.uniform(0.05, 1))
        s = rng.uniform(smin, smax)
        rock(material, (s * rng.uniform(0.8, 1.3), s * rng.uniform(0.8, 1.2), s * flat * rng.uniform(0.7, 1.1)), lump=lump, bevel=s * 0.2,
             cuts=2, parent=parent, loc=(center[0] + d * math.cos(a), center[1] + d * math.sin(a), s * flat * 0.35),
             rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, TAU)))


def fluted(material, r0, r1, z0, z1, flutes=16, depth=0.07, segs=96, rings=10, jag=0.0, seed=0, **kw):
    """Fluted round shaft from z0 to z1 with entasis; `jag` > 0 breaks the top off raggedly."""
    rng = random.Random(seed)
    prof = [(r0 + (r1 - r0) * (i / (rings - 1)) ** 1.3, z0 + (z1 - z0) * i / (rings - 1)) for i in range(rings)]
    tops = [rng.uniform(-jag, 0) for _ in range(9)]

    def deform(x, y, z, a, i):
        k = 1 - depth * (0.5 + 0.5 * math.cos(a * flutes)) ** 2
        if jag and i == rings - 1:
            t = a / TAU * 8; j = int(t) % 8; f = t - int(t)
            z = z + tops[j] * (1 - f) + tops[(j + 1) % 8] * f
        return (x * k, y * k, z)
    return lathe(material, prof, segs=segs, deform=deform, **kw)


def skull(parent, bone, loc, rot=(0, 0, 0), s=1.0):
    n = node('skull', parent, loc, rot, s)
    head = ball(bone, (0.34, 0.4, 0.33), parent=n, loc=(0, 0.02, 0.3))
    dark = mat('#120a0c', 0.9, tex=0, ground=0)
    for sx in (-1, 1):
        ball(dark, (0.09, 0.06, 0.08), parent=n, loc=(sx * 0.13, -0.33, 0.3))
    ball(dark, (0.04, 0.04, 0.05), parent=n, loc=(0, -0.37, 0.2))
    ball(bone, (0.22, 0.2, 0.1), parent=n, loc=(0, -0.22, 0.08))
    return n


def bone(parent, mt, p0, p1, r=0.06):
    limb(mt, p0, p1, r, parent=parent, segs=8)
    d = np.array(p1, float) - np.array(p0, float); d /= np.linalg.norm(d) + 1e-9
    side = np.cross(d, [0, 0, 1.0]); side /= np.linalg.norm(side) + 1e-9
    for p in (p0, p1):
        for sgn in (-1, 1):
            ball(mt, r * 1.35, parent=parent, loc=tuple(np.array(p) + side * sgn * r * 0.9), segs=10)


def candle(parent, wax, flame, loc, h, r=0.11, rng=None):
    x, y, z = loc
    lathe(wax, [(r * 1.05, z), (r, z + 0.05), (r * 0.98, z + h - 0.04), (r * 0.8, z + h), (0.02, z + h + 0.01)], parent=parent, loc=(x, y, 0), segs=14)
    if rng and rng.random() < 0.7:
        tube(wax, [(x + r * 0.9, y - r * 0.4, z + h - 0.02), (x + r * 1.05, y - r * 0.5, z + h * 0.6), (x + r * 0.95, y - r * 0.45, z + h * 0.35)],
             [0.04, 0.035, 0.02], parent=parent, segs=6)
    limb(mat('#1a1010', 0.8, tex=0, ground=0), (x, y, z + h), (x, y, z + h + 0.07), 0.015, parent=parent, segs=6)
    ball(flame, (0.06, 0.06, 0.12), parent=parent, loc=(x, y, z + h + 0.15), segs=10)


# --------------------------------------------------------------------------------------------
# Pillars (one game tile: a 4.8 x 4.8 footprint)
# --------------------------------------------------------------------------------------------
def pillar(root, b, p):
    v = p.get('v', 0)
    g = grid(root)
    rng = random.Random(17 + v * 5 + _h(b) % 97)
    {'vaults': _pillar_vaults, 'hub': _pillar_hub, 'choir': _pillar_choir, 'court': _pillar_court}[b](g, b, v, rng)


def _pillar_vaults(g, b, v, rng):
    P = PAL[b]
    st = stone('#3c2b31', '#2c1f25', 0.86, soot='#120a0e' if v else None, soot_z=4.5, grime='#1a1014', grime_h=0.9, grime_k=0.5)
    st2 = stone('#4a3438', '#382830', 0.84, soot='#120a0e' if v else None, soot_z=5.0)
    obs = mat('#1e1620', 0.16, spec=0.7, coat=0.7, tex=0.4, ground=0.15)
    iron = metal('#4a4044', 0.42)
    runeg = glow(P['inlay'], 5.0 if not v else 2.6)
    rock(st, (4.75, 4.75, 0.5), lump=0.05, bevel=0.14, parent=g, loc=(0, 0, 0.25))
    rock(st2, (4.1, 4.1, 0.45), lump=0.04, bevel=0.14, parent=g, loc=(0, 0, 0.72))
    rock(st, (3.45, 3.45, 0.28), lump=0.02, bevel=0.1, parent=g, loc=(0, 0, 1.08))
    sh = box(obs, (2.9, 2.9, 4.4), bevel=0.26, smooth=True, parent=g, loc=(0, 0, 3.4))
    sh.modifiers['bev'].segments = 2
    for loc, size in (((0, -1.48, 3.4), (1.7, 0.5, 2.9)), ((-1.48, 0, 3.4), (0.5, 1.7, 2.9))):
        cut(sh, box(None, size, parent=g, loc=loc))
    dark = mat('#0c080a', 0.6, tex=0, ground=0)
    plate(dark, [(-0.8, -1.4), (0.8, -1.4), (0.8, 1.4), (-0.8, 1.4)], 0.02, parent=g, loc=(0, -1.24, 3.4))
    plate(dark, [(-0.8, -1.4), (0.8, -1.4), (0.8, 1.4), (-0.8, 1.4)], 0.02, parent=g, loc=(-1.24, 0, 3.4), rot=(0, 0, math.pi / 2))
    rune(g, runeg, (0, -1.27, 3.4), s=0.62, kind=0, r=0.08)
    rune(g, runeg, (-1.27, 0, 3.4), rot=(0, 0, -math.pi / 2), s=0.55, kind=1, r=0.08)
    for zb in (1.55, 5.25):
        if v and zb < 2:
            for x0, x1 in ((-1.55, -0.25), (0.45, 1.55)):
                box(iron, (x1 - x0, 0.14, 0.28), bevel=0.04, parent=g, loc=((x0 + x1) / 2, -1.52, zb))
            tube(iron, [(-0.25, -1.54, zb), (-0.05, -1.75, zb - 0.35), (0.1, -1.8, zb - 0.85)], 0.07, parent=g, flat=0.4)
            box(iron, (0.14, 3.1, 0.28), bevel=0.04, parent=g, loc=(-1.52, 0, zb))
        else:
            ring_lathe(iron, 1.55, zb, 0.3, parent=g)
        for k in range(3):
            x = -0.9 + k * 0.9
            if not (v and zb < 2 and -0.3 < x < 0.6):
                ball(iron, 0.075, parent=g, loc=(x, -1.6, zb), segs=8)
            ball(iron, 0.075, parent=g, loc=(-1.6, x, zb), segs=8)
    # corbelled capital with obsidian horns at the corners
    rock(st2, (3.5, 3.5, 0.38), lump=0.03, bevel=0.12, parent=g, loc=(0, 0, 5.78))
    top = rock(st, (4.5, 4.5, 0.5), lump=0.05, bevel=0.16, parent=g, loc=(0, 0, 6.2))
    if v:
        chip(top, (-2.05, -2.05, 6.4), (1.4, 1.4, 1.0), (0.5, 0.3, 0.8))
    for cx, cy in ((-1.9, -1.9), (1.9, -1.9), (-1.9, 1.9), (1.9, 1.9)):
        if v and cx < 0 and cy < 0: continue
        spike(obs, (cx * 0.92, cy * 0.92, 6.35), (cx * 1.12, cy * 1.12, 6.95 if not v else 6.75), 0.24, parent=g, segs=5, smooth=False)
    shards = [((0.25, 0.5), (0.4, 0.8, 7.35), 0.48), ((-0.55, 0.05), (-0.85, 0.0, 6.95), 0.38), ((0.55, -0.4), (0.9, -0.7, 6.9), 0.34),
              ((-0.1, -0.55), (-0.2, -0.95, 6.8), 0.28)]
    if v: shards = [((0.3, 0.5), (0.4, 0.7, 6.85), 0.46), ((0.6, -0.3), (0.9, -0.5, 6.75), 0.32), ((-0.4, 0.4), (-0.6, 0.6, 6.7), 0.3)]
    for (x, y), tip, r in shards:
        spike(obs, (x, y, 6.3), tip, r, parent=g, segs=6, smooth=False)
    if v:
        ember = glow(P['vein'], 4.0)
        pts = [(0.75, 4.9), (0.55, 4.4), (0.8, 3.9), (0.5, 3.3), (0.7, 2.7), (0.45, 2.1), (0.6, 1.7)]
        for (x0, z0), (x1, z1) in zip(pts[:-1], pts[1:]):
            limb(ember, (x0 + 0.35, -1.46, z0), (x1 + 0.35, -1.46, z1), 0.045, parent=g, segs=6)
        rubble(g, st2, rng, 6, 0.8, 0.25, 0.55, center=(-1.9, -2.6))
        rubble(g, st, rng, 3, 0.5, 0.2, 0.4, center=(-2.7, -1.2))
        rubble(g, obs, rng, 2, 0.4, 0.2, 0.3, center=(-2.3, -2.3))


def _pillar_hub(g, b, v, rng):
    P = PAL[b]
    soot = '#1a100c' if v else None
    tones = [stone(c, c2, 0.86, soot=soot, soot_z=4.6, grime='#2a1c16', grime_h=0.8, grime_k=0.5, cavity=0.4)
             for c, c2 in (('#7a5644', '#634636'), ('#86604a', '#6e4e3c'), ('#6c4a3a', '#583e32'), ('#8c6a52', '#745440'))]
    mortar = stone('#2a1c18', '#22161a', 0.95)
    top = stone('#8a6a52', '#6e5240', 0.8, soot=soot, soot_z=5.4)
    rock(tones[0], (4.75, 4.75, 0.55), lump=0.05, bevel=0.15, parent=g, loc=(0, 0, 0.275))
    rock(top, (4.15, 4.15, 0.35), lump=0.04, bevel=0.12, parent=g, loc=(0, 0, 0.72))
    hw = 1.62
    box(mortar, (2 * hw - 0.15, 2 * hw - 0.15, 4.7), parent=g, loc=(0, 0, 3.2))
    nb = (-0.72, 0.72, 1.95, 3.75)                     # the niche: x0, x1, z0, z1 on the south face
    z = 0.9; course = 0
    while z < 5.45:
        ch = min(rng.uniform(0.74, 0.92), 5.5 - z)
        if ch < 0.3: break
        zc = z + ch / 2
        along_x = course % 2 == 0
        cutx = rng.uniform(-0.5, 0.5)
        pieces = []
        for side in (0, 1):
            if along_x:
                x0, x1 = (-hw, cutx) if side == 0 else (cutx, hw)
                pieces.append(((x1 - x0 - 0.07, 2 * hw - 0.07 * rng.random(), ch - 0.08), ((x0 + x1) / 2, rng.uniform(-0.04, 0.04), zc)))
            else:
                y0, y1 = (-hw, cutx) if side == 0 else (cutx, hw)
                pieces.append(((2 * hw - 0.07 * rng.random(), y1 - y0 - 0.07, ch - 0.08), (rng.uniform(-0.04, 0.04), (y0 + y1) / 2, zc)))
        for i, (size, loc) in enumerate(pieces):
            if v and course == 3 and i == 0 and not along_x: continue          # a block has fallen out
            rock(rng.choice(tones), size, lump=0.06, bevel=0.15, parent=g, loc=loc, rot=(0, 0, rng.uniform(-0.03, 0.03)))
        z += ch; course += 1
    # the ember niche: an arched little hearth framed in dressed stone on the south face
    yf = -hw - 0.04
    inside = [(-0.62, nb[2]), (0.62, nb[2])] + [(0.62 * math.cos(a), nb[3] - 0.62 + 0.62 * math.sin(a)) for a in np.linspace(0, math.pi, 14)]
    plate(mat('#0e0706', 0.9, tex=0, ground=0), inside, 0.04, parent=g, loc=(0, yf, 0))
    glowback = [(x * 0.8, nb[2] + (z - nb[2]) * 0.75) for x, z in inside]
    plate(glow('#ff6a1a', 0.9, base='#2a0e06'), glowback, 0.02, parent=g, loc=(0, yf - 0.03, 0))
    frame_m = top
    for sx in (-1, 1):
        rock(frame_m, (0.34, 0.42, nb[3] - 0.62 - nb[2] + 0.05), lump=0.025, bevel=0.07, parent=g, loc=(sx * 0.8, yf - 0.12, (nb[2] + nb[3] - 0.62) / 2))
    for j in range(7):
        a = math.pi * (j + 0.5) / 7
        rock(frame_m, (0.36, 0.42, 0.3), lump=0.02, bevel=0.06, parent=g, loc=(0.8 * math.cos(a), yf - 0.12, nb[3] - 0.62 + 0.8 * math.sin(a)),
             rot=(0, -(a - math.pi / 2), 0))
    rock(frame_m, (2.0, 0.62, 0.2), lump=0.02, bevel=0.06, parent=g, loc=(0, yf - 0.2, nb[2] - 0.06))
    emb = glow(P['vein'], 3.0); hot = glow('#ffc070', 4.5); ash = mat('#2a201c', 0.9, tex=0.4, ground=0)
    for k in range(12):
        ball([emb, hot, ash][k % 3], rng.uniform(0.08, 0.13), parent=g, loc=(rng.uniform(-0.5, 0.5), yf - rng.uniform(0.05, 0.4), nb[2] + 0.1 + rng.uniform(0, 0.07)), segs=8)
    if not v:
        candle(g, mat('#e8d8b8', 0.6, tex=0.2, ground=0), glow('#ffd080', 4), (0.35, yf - 0.2, nb[2] + 0.04), 0.5, 0.09)
    rock(top, (3.85, 3.85, 0.3), lump=0.03, bevel=0.1, parent=g, loc=(0, 0, 5.62))
    rock(top, (4.6, 4.6, 0.45), lump=0.05, bevel=0.16, parent=g, loc=(0, 0, 6.0))
    t2 = rock(tones[1], (3.6, 3.6, 0.32), lump=0.04, bevel=0.12, parent=g, loc=(0, 0, 6.38), rot=(0, 0.03 if v else 0, 0))
    if v:
        chip(t2, (-1.7, -1.5, 6.5), (1.1, 1.0, 0.8))
        rubble(g, tones[1], rng, 4, 0.7, 0.35, 0.6, center=(-1.6, -2.7))
    else:
        for k, (x, y) in enumerate(((-0.9, -0.9), (0.9, 0.5), (-0.2, 1.0))):
            candle(g, mat('#e8d8b8', 0.6, tex=0.2, ground=0), glow('#ffd080', 4), (x, y, 6.54), 0.32 + 0.14 * k, 0.1, rng)


def _pillar_choir(g, b, v, rng):
    P = PAL[b]
    marble = stone('#8aa6a2', '#6f8e8c', 0.38, scale=1.1, grime='#28503f', grime_h=2.6, grime_k=0.85, coat=0.25, cavity=0.6, streak=True)
    marble2 = stone('#6e8a88', '#5a7674', 0.5, scale=1.2, grime='#28503f', grime_h=1.4, grime_k=0.9, coat=0.1)
    rock(marble2, (4.65, 4.65, 0.7), lump=0.04, bevel=0.18, parent=g, loc=(0, 0, 0.35))
    lathe(marble, [(1.98, 0.68), (2.0, 0.82), (1.95, 0.9), (1.78, 1.0), (1.85, 1.1), (1.7, 1.22), (1.55, 1.3)], segs=48, parent=g)
    top_z = 5.85
    fluted(marble, 1.45, 1.3, 1.25, top_z if not v else 5.55, flutes=18, jag=0.0 if not v else 0.7, seed=3, parent=g)
    if not v:
        lathe(marble, [(1.26, 5.8), (1.4, 5.88), (1.48, 5.96), (1.72, 6.1), (1.88, 6.25), (1.9, 6.3)], segs=48, parent=g)
        ab = rock(marble2, (4.0, 4.0, 0.42), lump=0.04, bevel=0.15, parent=g, loc=(0, 0, 6.5))
        chip(ab, (1.85, -1.95, 6.68), (0.7, 0.55, 0.5), (0.3, 0.5, 0.7))
    else:
        # the capital lies broken at the foot of the column
        ab = rock(marble2, (2.6, 1.7, 0.42), lump=0.05, bevel=0.15, parent=g, loc=(-1.55, -2.25, 0.32), rot=(0.25, -0.18, 0.35))
        rubble(g, marble, rng, 5, 0.6, 0.25, 0.5, center=(1.0, -2.6))
    # kelp draped over the top, a ring of drowned runes glowing faintly, anemones at the foot
    kelp = mat('#2e5a44', 0.55, sheen=0.4, tex=0.5, ground=0)
    zt = 6.65 if not v else 5.3
    for a0, ln in ((-2.0, 3.2), (-2.5, 2.4), (-1.35, 2.0), (-3.2, 1.7)):
        pts = []
        for i in range(7):
            t = i / 6; a = a0 + 0.12 * math.sin(t * 5 + a0)
            r = (1.95 if not v else 1.45) - 0.4 * t if i else 1.7
            pts.append((r * math.cos(a), r * math.sin(a), zt - t * ln - (0.0 if i else -0.05)))
        tube(kelp, pts, [0.13, 0.12, 0.1, 0.09, 0.07, 0.05, 0.02], parent=g, flat=0.35, segs=8)
    tg = glow(P['inlay'], 2.2)
    for k in range(7):
        a = -2.35 + k * 0.34
        x, y = 1.48 * math.cos(a), 1.48 * math.sin(a)
        rune(g, tg, (x, y, 3.3), rot=(0, 0, a + math.pi / 2), s=0.16, kind=k, r=0.12)
    an = glow('#7ff0e8', 2.5); anb = mat('#3a6e6a', 0.5, tex=0.3, ground=0)
    for k in range(9):
        a = rng.uniform(-2.9, -1.0); r = rng.uniform(1.9, 2.25)
        x, y = r * math.cos(a), r * math.sin(a)
        ball(anb, 0.11, parent=g, loc=(x, y, 0.72), segs=8)
        ball(an, 0.06, parent=g, loc=(x, y, 0.82), segs=8)


def _pillar_court(g, b, v, rng):
    P = PAL[b]
    vio = stone('#4e3e62', '#3e3050', 0.3, scale=1.0, coat=0.35, cavity=0.6, soot='#140e1c' if v else None, soot_z=5.0)
    viod = stone('#342842', '#2a2036', 0.4, coat=0.2, grime='#140e1a', grime_h=0.8, grime_k=0.5)
    gold = metal('#d8aa58', 0.28, tex=0.3)
    rg = glow('#b070ff', 5.0)
    rock(viod, (4.75, 4.75, 0.5), lump=0.015, bevel=0.1, parent=g, loc=(0, 0, 0.25))
    box(gold, (4.4, 4.4, 0.12), bevel=0.03, parent=g, loc=(0, 0, 0.56))
    p2 = rock(vio, (4.15, 4.15, 0.55), lump=0.012, bevel=0.1, parent=g, loc=(0, 0, 0.9))
    rock(viod, (3.55, 3.55, 0.3), lump=0.01, bevel=0.08, parent=g, loc=(0, 0, 1.3))
    if v: chip(p2, (-2.0, -2.0, 1.1), (0.8, 0.8, 0.7))
    z0, z1, w0, w1 = 1.45, 5.75, 1.42, 1.08
    zt = z1 if not v else 5.1
    wt = w0 + (w1 - w0) * (zt - z0) / (z1 - z0)
    sq = math.sqrt(2)
    lathe(vio, [(w0 * sq, z0), (wt * sq, zt)], segs=4, parent=g, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.06)
    ring_lathe(gold, w0 + 0.06, 1.62, 0.16, parent=g)
    if not v:
        ring_lathe(gold, w1 + 0.06, 5.55, 0.14, parent=g)
    # violet runes framed in gold on the two faces the camera sees
    lean = math.atan((w0 - w1) / (z1 - z0))
    for face in (0, 1):
        zr = 3.45; wr = w0 + (w1 - w0) * (zr - z0) / (z1 - z0)
        rot = (lean, 0, 0) if face == 0 else (lean, 0, -math.pi / 2)
        loc = (0, -wr - 0.02, zr) if face == 0 else (-wr - 0.02, 0, zr)
        n = node('face', g, loc, (0, 0, 0) if face == 0 else (0, 0, -math.pi / 2))
        nn = node('lean', n, rot=(lean, 0, 0))
        dk = mat('#120c1a', 0.5, tex=0, ground=0)
        plate(dk, [(0, -1.05), (0.62, 0), (0, 1.05), (-0.62, 0)], 0.04, parent=nn)
        for (a, c) in (((0, -1.05), (0.62, 0)), ((0.62, 0), (0, 1.05)), ((0, 1.05), (-0.62, 0)), ((-0.62, 0), (0, -1.05))):
            limb(gold, (a[0], -0.03, a[1]), (c[0], -0.03, c[1]), 0.06, parent=nn, segs=8)
        rune(nn, rg if not v or face else glow('#b070ff', 2.5), (0, -0.02, 0), s=0.42, kind=2 + face, r=0.09)
    if not v:
        rock(vio, (3.0, 3.0, 0.35), lump=0.01, bevel=0.08, parent=g, loc=(0, 0, 5.92))
        box(gold, (3.25, 3.25, 0.1), bevel=0.03, parent=g, loc=(0, 0, 6.12))
        lathe(gold, [(1.3 * sq, 6.17), (0.02, 7.0)], segs=4, parent=g, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.03)
        for x, y in ((-1.35, -1.35), (1.35, -1.35), (-1.35, 1.35), (1.35, 1.35)):
            ball(gold, 0.16, parent=g, loc=(x, y, 6.25), segs=10)
    else:
        # snapped off: ragged top, the gilded tip lies on the floor; a violet crack runs down the face
        for k in range(5):
            spike(vio, (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), zt - 0.1), (rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), zt + rng.uniform(0.25, 0.6)),
                  rng.uniform(0.35, 0.55), parent=g, segs=5, smooth=False)
        cg = glow(P['vein'], 4.0)
        pts = [(0.6, 5.0), (0.85, 4.5), (0.6, 4.1), (0.9, 3.6), (0.7, 3.0)]
        for (x0, z0_), (x1, z1_) in zip(pts[:-1], pts[1:]):
            w = w0 + (w1 - w0) * (z0_ - z0) / (z1 - z0)
            limb(cg, (-w - 0.01, x0 - 0.2, z0_), (-w - 0.01, x1 - 0.2, z1_), 0.04, parent=g, segs=6)
        rubble(g, vio, rng, 5, 0.7, 0.2, 0.45, center=(0.6, -2.8))
        for k in range(3):
            box(gold, (0.3, 0.12, 0.05), parent=g, loc=(rng.uniform(-0.5, 1.5), -2.6 + rng.uniform(-0.4, 0.4), 0.05), rot=(0, 0, rng.uniform(0, 3)))


# --------------------------------------------------------------------------------------------
# Braziers (the game draws the flame at the 'fire' anchor)
# --------------------------------------------------------------------------------------------
def brazier(root, b, p):
    rng = random.Random(5 + _h(b) % 31)
    P = PAL[b]
    hot = glow(P['fire'][0], 1.6); hotter = glow(P['fire'][1], 2.6)
    if b == 'vaults':
        iron = metal('#3e3438', 0.45); iron2 = metal('#2a2226', 0.5)
        for k in range(3):
            a = k / 3 * TAU + 0.5
            c, s = math.cos(a), math.sin(a)
            tube(iron, [(1.05 * c, 1.05 * s, 0.12), (0.95 * c, 0.95 * s, 0.6), (0.62 * c, 0.62 * s, 1.3), (0.5 * c, 0.5 * s, 1.95)], [0.12, 0.1, 0.09, 0.1], parent=root, segs=10)
            spike(iron2, (1.05 * c, 1.05 * s, 0.14), (1.38 * c, 1.38 * s, 0.05), 0.12, parent=root, segs=8)
            ball(iron2, 0.16, parent=root, loc=(1.05 * c, 1.05 * s, 0.16), segs=10)
        torus(iron2, 0.78, 0.06, parent=root, loc=(0, 0, 1.0), segs=32, msegs=8)
        lathe(iron, [(0.25, 1.75), (0.7, 1.95), (1.0, 2.2), (1.15, 2.5), (1.12, 2.6), (0.98, 2.56), (0.95, 2.45), (0.0, 2.38)], segs=40, parent=root, bevel=0.02)
        torus(iron2, 1.13, 0.06, parent=root, loc=(0, 0, 2.55), segs=40, msegs=8)
        torus(iron2, 1.0, 0.07, parent=root, loc=(0, 0, 2.18), segs=40, msegs=8)
        for k in range(10):
            a = k / 10 * TAU
            c, s = math.cos(a), math.sin(a)
            spike(iron2, (1.12 * c, 1.12 * s, 2.52), (1.36 * c, 1.36 * s, 2.92), 0.07, parent=root, segs=6)
        skull(root, mat('#b8a890', 0.6, tex=0.4, ground=0), (0, -1.0, 2.0), rot=(0.1, 0, 0), s=0.75)
        coals(root, 0.98, 2.42, hot, hotter, rng)
        rim = 2.6
    elif b == 'hub':
        hs = stone('#7a5a48', '#634636', 0.85, grime='#2a1c16', grime_h=0.6)
        bronze = metal('#b07a3e', 0.35)
        lathe(hs, [(1.12, 0.0), (1.12, 0.28), (1.0, 0.36), (0.62, 0.52), (0.5, 0.8), (0.44, 1.45), (0.5, 1.6), (0.68, 1.72), (0.66, 1.82)], segs=36, parent=root, bevel=0.02)
        for k in range(8):
            a = k / 8 * TAU
            limb(hs, (0.47 * math.cos(a), 0.47 * math.sin(a), 0.75), (0.45 * math.cos(a), 0.45 * math.sin(a), 1.45), 0.06, parent=root, segs=6)
        lathe(bronze, [(0.4, 1.78), (0.85, 1.9), (1.12, 2.15), (1.24, 2.42), (1.22, 2.52), (1.08, 2.48), (1.04, 2.38), (0.0, 2.3)], segs=40, parent=root)
        torus(metal('#8a5a2a', 0.4), 1.2, 0.05, parent=root, loc=(0, 0, 2.25), segs=40, msegs=8)
        for k in range(4):
            a = k / 4 * TAU + math.pi / 4
            tube(bronze, [(1.18 * math.cos(a), 1.18 * math.sin(a), 2.4), (1.38 * math.cos(a), 1.38 * math.sin(a), 2.35), (1.35 * math.cos(a), 1.35 * math.sin(a), 2.1)],
                 0.05, parent=root, segs=6)
        coals(root, 1.02, 2.36, hot, hotter, rng)
        rim = 2.5
    elif b == 'choir':
        pearl = stone('#a8c4c0', '#86a8a6', 0.3, scale=1.2, coat=0.5, grime='#2c5a48', grime_h=1.0)
        inner = mat('#3a6a70', 0.25, coat=0.6, tex=0.3, ground=0)
        lathe(pearl, [(1.05, 0), (1.05, 0.22), (0.8, 0.38), (0.4, 0.55), (0.3, 0.7)], segs=36, parent=root)
        for k in range(3):
            pts = [(0.32 * math.cos(k * TAU / 3 + t * 2.4), 0.32 * math.sin(k * TAU / 3 + t * 2.4), 0.55 + t * 1.3) for t in np.linspace(0, 1, 7)]
            tube(pearl, pts, [0.16, 0.15, 0.13, 0.12, 0.13, 0.15, 0.17], parent=root, segs=10)

        def scallop(x, y, z, a, i):
            k = 1 + 0.07 * abs(math.cos(a * 7)) * (i / 6)
            return (x * k, y * k, z + 0.05 * abs(math.cos(a * 7)) * (i / 6))
        lathe(pearl, [(0.3, 1.82), (0.6, 1.95), (0.95, 2.15), (1.15, 2.38), (1.24, 2.52), (1.2, 2.56), (1.1, 2.5)], segs=84, deform=scallop, parent=root)
        lathe(inner, [(1.08, 2.5), (0.9, 2.42), (0.0, 2.36)], segs=40, parent=root)
        for k in range(6):
            a = rng.uniform(0, TAU)
            ball(glow('#7ff0e8', 2.0), 0.05, parent=root, loc=(0.36 * math.cos(a), 0.36 * math.sin(a), rng.uniform(0.7, 1.7)), segs=6)
        coals(root, 0.98, 2.4, hot, hotter, rng, dark='#16262a')
        rim = 2.55
    else:
        gold = metal('#d0a050', 0.3, tex=0.3); vio = stone('#4a3a5e', '#3a2e4c', 0.3, coat=0.35)
        for k in range(3):
            a = k / 3 * TAU + 0.5
            c, s = math.cos(a), math.sin(a)
            tube(gold, [(0.95 * c, 0.95 * s, 0.1), (0.8 * c, 0.8 * s, 0.35), (0.42 * c, 0.42 * s, 0.55)], [0.1, 0.12, 0.1], parent=root, segs=10)
            ball(gold, 0.14, parent=root, loc=(0.98 * c, 0.98 * s, 0.12), segs=10)
        lathe(vio, [(0.6, 0.45), (0.55, 0.6), (0.3, 0.75), (0.24, 1.5), (0.3, 1.7)], segs=32, parent=root)
        for z in (0.62, 1.2, 1.68):
            torus(gold, 0.3 if z > 0.7 else 0.55, 0.05, parent=root, loc=(0, 0, z), segs=28, msegs=8)
        ball(vio, (0.42, 0.42, 0.22), parent=root, loc=(0, 0, 1.05), segs=24)

        def flute(x, y, z, a, i):
            k = 1 + 0.06 * math.cos(a * 12) * (i / 6)
            return (x * k, y * k, z)
        lathe(gold, [(0.3, 1.75), (0.6, 1.95), (0.95, 2.2), (1.22, 2.45), (1.32, 2.6), (1.28, 2.64), (1.15, 2.55), (0.0, 2.45)], segs=72, deform=flute, parent=root)
        torus(gold, 1.3, 0.05, parent=root, loc=(0, 0, 2.61), segs=48, msegs=8)
        for k in range(6):
            a = k / 6 * TAU
            ball(glow(PAL['court']['inlay'], 2.0), 0.07, parent=root, loc=(1.12 * math.cos(a), 1.12 * math.sin(a), 2.28), segs=8)
        coals(root, 1.05, 2.5, hot, hotter, rng, dark='#1a1222')
        rim = 2.62
    anchor('fire', root, (0, 0, rim))


# --------------------------------------------------------------------------------------------
# Urns (breakable pottery)
# --------------------------------------------------------------------------------------------
URNS = [
    # tall amphora with two handles
    dict(prof=[(0.0, 0.0), (0.42, 0.0), (0.5, 0.12), (0.88, 0.62), (0.98, 1.05), (0.86, 1.5), (0.5, 1.82), (0.36, 1.98), (0.38, 2.16), (0.48, 2.26),
               (0.46, 2.32), (0.34, 2.26), (0.3, 2.0), (0.0, 1.9)], band=1.05, handles=True),
    # squat round pot with a lid
    dict(prof=[(0.0, 0.0), (0.55, 0.0), (0.66, 0.08), (0.98, 0.42), (1.06, 0.78), (0.98, 1.12), (0.7, 1.38), (0.6, 1.46), (0.64, 1.54), (0.55, 1.56), (0.0, 1.5)],
         band=0.78, lid=True),
    # slender jar with a flared mouth
    dict(prof=[(0.0, 0.0), (0.38, 0.0), (0.46, 0.08), (0.7, 0.55), (0.78, 1.15), (0.62, 1.68), (0.36, 1.98), (0.3, 2.1), (0.42, 2.28), (0.52, 2.38),
               (0.48, 2.42), (0.3, 2.3), (0.0, 2.1)], band=1.3),
]


def urn(root, b, p):
    v = p.get('v', 0); u = URNS[v]
    P = PAL[b]
    rng = random.Random(40 + v + _h(b) % 13)
    body_c = {'hub': ['#8a4a30', '#a0603c', '#7a4a34'], 'vaults': ['#5a2a26', '#4a2228', '#6a3428'],
              'choir': ['#24606a', '#2e6e6a', '#1e5058'], 'court': ['#4a2a6e', '#3a2258', '#5a3478']}[b][v]
    body = glaze(body_c, 0.28 if b in ('choir', 'court') else 0.45)
    band = glaze(P['inlay'], 0.3) if b != 'court' else metal('#e0b860', 0.28, tex=0.2)
    dark = mat('#0e0809', 0.9, tex=0, ground=0)
    lathe(body, u['prof'], segs=40, parent=root)
    zb = u['band']
    r_at = np.interp(zb, [z for _, z in u['prof'][1:8]], [r for r, _ in u['prof'][1:8]])
    torus(band, r_at + 0.005, 0.045, parent=root, loc=(0, 0, zb), segs=48, msegs=8)
    torus(band, r_at * 0.97, 0.025, parent=root, loc=(0, 0, zb + 0.16), segs=48, msegs=6)
    # painted motif on the front: a row of little lozenges on the band
    for k in range(5):
        a = -math.pi / 2 + (k - 2) * 0.42
        r = r_at + 0.02
        plate(band, [(0, -0.09), (0.06, 0), (0, 0.09), (-0.06, 0)], 0.02, parent=root, loc=(r * math.cos(a), r * math.sin(a), zb - 0.2),
              rot=(0, 0, a + math.pi / 2))
    if u.get('handles'):
        for s in (-1, 1):
            tube(body, [(s * 0.36, 0, 2.05), (s * 0.72, 0, 2.08), (s * 0.82, 0, 1.75), (s * 0.7, 0, 1.45)], 0.07, parent=root, segs=8)
    if u.get('lid'):
        lathe(body, [(0.62, 1.5), (0.6, 1.62), (0.45, 1.78), (0.2, 1.86), (0.0, 1.87)], segs=36, parent=root)
        ball(band, (0.12, 0.12, 0.1), parent=root, loc=(0, 0, 1.9), segs=12)
    else:
        ball(dark, (0.28, 0.28, 0.04), parent=root, loc=(0, 0, u['prof'][-2][1] - 0.04), segs=16)
    if b == 'choir':
        barn = mat('#9ab8b0', 0.7, tex=0.6, ground=0)
        for k in range(10):
            a = rng.uniform(-2.6, -0.5); z = rng.uniform(0.15, 0.9)
            rr = np.interp(z, [zz for _, zz in u['prof'][1:8]], [r for r, _ in u['prof'][1:8]])
            lathe(barn, [(0.07, 0), (0.06, 0.05), (0.03, 0.07)], segs=8, parent=root, loc=(rr * math.cos(a), rr * math.sin(a), z),
                  rot=(math.pi / 2, 0, a + math.pi / 2))
    if b == 'vaults' and v == 0:
        for (z0, a0), (z1, a1) in (((1.6, -1.2), (1.3, -1.35)), ((1.3, -1.35), (1.0, -1.25))):
            r0 = np.interp(z0, [zz for _, zz in u['prof'][1:8]], [r for r, _ in u['prof'][1:8]]); r1 = np.interp(z1, [zz for _, zz in u['prof'][1:8]], [r for r, _ in u['prof'][1:8]])
            limb(dark, (r0 * math.cos(a0), r0 * math.sin(a0), z0), (r1 * math.cos(a1), r1 * math.sin(a1), z1), 0.025, parent=root, segs=6)


# --------------------------------------------------------------------------------------------
# Wall columns (engaged): stand against a wall facing game south; origin = centre of the back edge on the floor
# --------------------------------------------------------------------------------------------
def column(root, b, p):
    g = grid(root)
    P = PAL[b]
    H = 11.8

    def block(m, w, d, z0, z1, lump=0.02, bevel=0.1):
        return rock(m, (w, d, z1 - z0), lump=lump, bevel=bevel, parent=g, loc=(0, -d / 2, (z0 + z1) / 2))
    if b in ('vaults', 'hub'):
        if b == 'vaults':
            st = stone('#3c2b31', '#2c1f25', 0.86, soot='#120a0e', soot_z=9.5)
            sh = mat('#1e1620', 0.16, spec=0.7, coat=0.7, tex=0.4, ground=0.15)
        else:
            st = stone('#7a5644', '#634636', 0.85, soot='#1a100c', soot_z=9.0)
            sh = stone('#6e4c3c', '#5a3c30', 0.86, soot='#1a100c', soot_z=8.5)
        block(st, 2.2, 1.18, 0, 0.55, bevel=0.12)
        block(st, 1.95, 1.04, 0.55, 1.05, bevel=0.1)
        if b == 'vaults':
            s = box(sh, (1.62, 0.86, 9.2), bevel=0.16, smooth=True, parent=g, loc=(0, -0.43, 1.05 + 4.6))
            s.modifiers['bev'].segments = 2
            iron = metal('#4a4044', 0.42)
            for z in (1.6, 5.65, 9.7):
                box(iron, (1.74, 0.95, 0.24), bevel=0.04, parent=g, loc=(0, -0.47, z))
                for x in (-0.55, 0, 0.55): ball(iron, 0.06, parent=g, loc=(x, -0.96, z), segs=8)
            dk = mat('#0c080a', 0.6, tex=0, ground=0)
            plate(dk, [(-0.42, -1.2), (0.42, -1.2), (0.42, 1.2), (-0.42, 1.2)], 0.03, parent=g, loc=(0, -0.86, 7.65))
            rune(g, glow(P['inlay'], 4.5), (0, -0.89, 7.65), s=0.5, kind=0, r=0.08)
            rune(g, glow(P['inlay'], 3.5), (0, -0.89, 3.6), s=0.36, kind=3, r=0.08)
            plate(dk, [(-0.32, -0.85), (0.32, -0.85), (0.32, 0.85), (-0.32, 0.85)], 0.03, parent=g, loc=(0, -0.86, 3.6))
        else:
            z = 1.05; k = 0
            while z < 10.4:
                hgt = min(0.86 + 0.08 * math.sin(k * 2.3), 10.45 - z)
                w = 1.7 if k % 2 else 1.56
                rock(sh if k % 3 else st, (w, 0.9, hgt - 0.06), lump=0.04, bevel=0.12, parent=g, loc=(0, -0.45, z + hgt / 2))
                z += hgt; k += 1
            # a small hearth-flame carving near the top
            lathe(metal('#8a5a2a', 0.4), [(0.0, 0), (0.26, 0.05), (0.3, 0.16), (0.24, 0.24)], segs=24, parent=g, loc=(0, -1.0, 8.3), rot=(math.pi / 2, 0, 0))
            ball(glow(P['vein'], 3.5), (0.16, 0.08, 0.16), parent=g, loc=(0, -1.12, 8.3), segs=12)
            box(metal('#5a4a40', 0.45), (0.12, 0.3, 0.12), parent=g, loc=(0, -0.98, 8.0))
        block(st, 1.95, 1.04, 10.45, 10.85, bevel=0.1)
        block(st, 2.25, 1.2, 10.85, H, bevel=0.14)
    elif b == 'choir':
        marble = stone('#8aa6a2', '#6f8e8c', 0.38, scale=1.1, grime='#28503f', grime_h=2.4, grime_k=0.85, coat=0.25, streak=True)
        m2 = stone('#7a9894', '#62807e', 0.42, grime='#28503f', grime_h=1.4, grime_k=0.9)
        block(m2, 2.2, 1.18, 0, 0.6, bevel=0.14)
        half = []
        half.append(lathe(marble, [(0.98, 0.58), (1.0, 0.72), (0.88, 0.85), (0.95, 0.95), (0.82, 1.05)], segs=48, parent=g))
        half.append(fluted(marble, 0.8, 0.72, 1.0, 10.5, flutes=14, depth=0.09, segs=84, rings=14, parent=g))
        half.append(lathe(marble, [(0.7, 10.45), (0.8, 10.55), (0.98, 10.75), (1.05, 10.9)], segs=48, parent=g))
        wallcut = box(None, (4, 2, 30), parent=g, loc=(0, 1.0, 5))
        for o in half: cut(o, wallcut)
        block(m2, 2.2, 1.18, 10.9, H, bevel=0.14)
        kelp = mat('#2e5a44', 0.55, sheen=0.4, tex=0.5, ground=0)
        for x0, ln in ((-0.4, 3.4), (0.35, 2.4)):
            pts = [(x0 + 0.1 * math.sin(i), -1.05 - 0.05 * math.sin(i * 1.3), 10.85 - i / 6 * ln) for i in range(7)]
            tube(kelp, pts, [0.12, 0.11, 0.1, 0.09, 0.07, 0.05, 0.02], parent=g, flat=0.35, segs=8)
        for k, z in enumerate((4.2, 5.0, 5.8)):
            ball(glow(P['inlay'], 2.0), 0.07, parent=g, loc=(0.0, -0.82, z), segs=8)
    else:
        vio = stone('#4e3e62', '#3e3050', 0.3, scale=1.0, coat=0.35)
        viod = stone('#342842', '#2a2036', 0.4, coat=0.2, grime='#140e1a', grime_h=0.8, grime_k=0.5)
        gold = metal('#d8aa58', 0.28, tex=0.3)
        block(viod, 2.25, 1.2, 0, 0.55, bevel=0.1)
        box(gold, (2.05, 1.08, 0.1), bevel=0.02, parent=g, loc=(0, -0.54, 0.6))
        block(vio, 1.95, 1.02, 0.65, 1.1, bevel=0.08)
        s = box(vio, (1.6, 0.82, 9.2), bevel=0.08, smooth=True, parent=g, loc=(0, -0.41, 1.1 + 4.6))
        for x in (-0.42, 0, 0.42):
            cut(s, box(None, (0.16, 0.12, 8.4), parent=g, loc=(x, -0.84, 5.7)))
        for z in (1.25, 10.15):
            box(gold, (1.72, 0.9, 0.12), bevel=0.02, parent=g, loc=(0, -0.45, z))
        dk = mat('#120c1a', 0.5, tex=0, ground=0)
        n = node('emb', g, (0, -0.86, 8.2))
        plate(dk, [(0, -0.75), (0.5, 0), (0, 0.75), (-0.5, 0)], 0.04, parent=n)
        for (a, c) in (((0, -0.75), (0.5, 0)), ((0.5, 0), (0, 0.75)), ((0, 0.75), (-0.5, 0)), ((-0.5, 0), (0, -0.75))):
            limb(gold, (a[0], -0.03, a[1]), (c[0], -0.03, c[1]), 0.05, parent=n, segs=8)
        rune(n, glow('#b070ff', 4.5), (0, -0.02, 0), s=0.3, kind=2, r=0.09)
        block(vio, 1.95, 1.02, 10.3, 10.75, bevel=0.08)
        box(gold, (2.15, 1.12, 0.12), bevel=0.02, parent=g, loc=(0, -0.56, 10.8))
        block(viod, 2.3, 1.22, 10.86, H, bevel=0.1)
        for sx in (-1, 1):
            tube(gold, [(sx * 0.95, -1.25, 10.55), (sx * 1.1, -1.3, 10.4), (sx * 1.05, -1.3, 10.2), (sx * 0.9, -1.27, 10.3)], 0.06, parent=g, segs=8)


# --------------------------------------------------------------------------------------------
# Floor clutter (non-blocking): six pieces per biome, each at most ~4 units across and ~3 tall
# --------------------------------------------------------------------------------------------
def decor(root, b, p):
    k = p['k']
    rng = random.Random(100 + k * 7 + _h(b) % 29)
    P = PAL[b]
    globals()[f'_decor_{b}'](root, k, rng, P)


def _drum(root, material, r, ln, loc, yaw, rng, flutes=0, band=None, jag=0.35):
    """A column drum lying on its side, ends broken."""
    n = node('drum', root, loc, (0, math.pi / 2, yaw))
    tops = [rng.uniform(-jag, 0) for _ in range(9)]; bots = [rng.uniform(0, jag) for _ in range(9)]

    def deform(x, y, z, a, i):
        if flutes: k = 1 - 0.07 * (0.5 + 0.5 * math.cos(a * flutes)) ** 2; x, y = x * k, y * k
        t = a / TAU * 8; j = int(t) % 8; f = t - int(t)
        if i == 0: z += bots[j] * (1 - f) + bots[(j + 1) % 8] * f
        if i == 3: z += tops[j] * (1 - f) + tops[(j + 1) % 8] * f
        return (x, y, z)
    lathe(material, [(r, -ln / 2), (r * 1.01, -ln / 6), (r * 1.0, ln / 6), (r, ln / 2)], segs=72 if flutes else 36, deform=deform, parent=n)
    if band:
        torus(band, r * 1.02, 0.07, parent=n, loc=(0, 0, ln * 0.15), segs=40, msegs=8)
    return n


def _candles(root, rng, wax, flame, n, spread, base=None, z=0.0):
    if base: rock(base[0], base[1], lump=0.03, bevel=0.1, parent=root, loc=(0, 0, base[1][2] / 2))
    lathe(mat('#6a5a4a', 0.7, tex=0.4, ground=0), [(spread * 0.85 + 0.15, 0), (spread * 0.7, 0.04), (0.0, 0.05)], segs=24, parent=root, loc=(0, 0, z))
    for i in range(n):
        a = rng.uniform(0, TAU); d = spread * math.sqrt(rng.uniform(0.0, 1))
        candle(root, wax, flame, (d * math.cos(a), d * math.sin(a), z + 0.04), rng.uniform(0.3, 1.1), rng.uniform(0.08, 0.13), rng)


def _decor_vaults(root, k, rng, P):
    st = stone('#4a3438', '#382830', 0.86); st2 = stone('#3c2b31', '#2c1f25', 0.86)
    obs = mat('#1e1620', 0.16, spec=0.7, coat=0.7, tex=0.4, ground=0.15)
    bonem = mat('#c0b098', 0.65, tex=0.5, ground=0.2)
    if k == 0:                                   # rubble heap
        rock(st, (1.5, 1.1, 0.6), lump=0.07, bevel=0.15, parent=root, loc=(-0.2, 0.2, 0.25), rot=(0.1, -0.15, 0.4))
        rock(st2, (1.0, 0.8, 0.55), lump=0.06, bevel=0.12, parent=root, loc=(0.7, -0.3, 0.3), rot=(0.3, 0.2, -0.3))
        rock(st, (0.8, 0.6, 0.45), lump=0.05, bevel=0.1, parent=root, loc=(0.2, 0.1, 0.75), rot=(-0.3, 0.25, 1.1))
        rubble(root, st, rng, 7, 1.5, 0.2, 0.42)
        rubble(root, st2, rng, 5, 1.7, 0.12, 0.22)
    elif k == 1:                                 # a fallen, broken column drum
        _drum(root, st, 0.85, 2.4, (0, 0, 0.82), 0.35, rng, band=metal('#4a4044', 0.42))
        rock(st2, (0.7, 0.6, 0.4), lump=0.05, bevel=0.1, parent=root, loc=(1.4, -0.6, 0.2), rot=(0.2, 0.1, 0.6))
        rubble(root, st, rng, 5, 1.6, 0.15, 0.3)
    elif k == 2:                                 # skulls and bones
        skull(root, bonem, (-0.35, 0.1, 0.0), rot=(0.1, 0.25, 0.5), s=1.15)
        skull(root, bonem, (0.6, 0.45, 0.0), rot=(0.4, -0.3, -0.6), s=0.95)
        for p0, p1 in (((-1.3, -0.4, 0.08), (0.2, -0.75, 0.08)), ((0.1, -0.2, 0.09), (1.3, -0.6, 0.08)), ((-0.9, 0.7, 0.08), (-0.2, 1.15, 0.12)),
                       ((0.9, -0.1, 0.08), (1.4, 0.8, 0.08))):
            bone(root, bonem, p0, p1, 0.065)
        rubble(root, st, rng, 4, 1.4, 0.15, 0.3)
    elif k == 3:                                 # candles on a broken block
        _candles(root, rng, mat('#d8c4a4', 0.6, tex=0.3, ground=0), glow('#ffc060', 4), 6, 0.6, base=(st, (1.4, 1.1, 0.35)), z=0.35)
        _candles(root, rng, mat('#d8c4a4', 0.6, tex=0.3, ground=0), glow('#ffc060', 4), 3, 0.3, z=0.0) if False else None
        for i in range(3):
            candle(root, mat('#d8c4a4', 0.6, tex=0.3, ground=0), glow('#ffc060', 4), (0.95 + i * 0.2, -0.6 + i * 0.25, 0.0), 0.35 + i * 0.1, 0.1, rng)
    elif k == 4:                                 # obsidian shards bursting from cracked ground, embers between
        rock(st2, (2.4, 2.0, 0.3), lump=0.08, bevel=0.15, parent=root, loc=(0, 0, 0.1), rot=(0, 0, 0.3))
        for (x, y), tip, r in (((0, 0), (0.1, 0.2, 2.4), 0.42), ((0.5, -0.3), (1.2, -0.6, 1.6), 0.32), ((-0.5, 0.1), (-1.2, 0.3, 1.4), 0.3),
                               ((-0.2, -0.5), (-0.5, -1.1, 1.0), 0.24), ((0.4, 0.5), (0.7, 1.0, 1.2), 0.26)):
            spike(obs, (x, y, 0.1), tip, r, parent=root, segs=5, smooth=False)
        eg = glow(P['vein'], 3.5)
        for i in range(8):
            a = rng.uniform(0, TAU); d = rng.uniform(0.3, 1.0)
            ball(eg, (0.12, 0.08, 0.04), parent=root, loc=(d * math.cos(a), d * math.sin(a), 0.26), rot=(0, 0, a), segs=8)
    else:                                        # a sword in a cairn, a dented shield against it
        rubble(root, st, rng, 9, 0.75, 0.25, 0.5, flat=0.9)
        rock(st2, (0.9, 0.8, 0.6), lump=0.05, bevel=0.12, parent=root, loc=(0, 0, 0.35))
        iron = metal('#5a5258', 0.4); rust = mat('#6a3a2a', 0.8, tex=0.8, ground=0)
        n = node('sword', root, (0.05, 0.05, 0.45), (0.12, -0.1, 0.2))
        plate(iron, [(-0.13, 0), (0.13, 0), (0.1, 1.7), (0, 1.95), (-0.1, 1.7)], 0.05, parent=n, bevel=0.02)
        box(rust, (0.75, 0.14, 0.12), bevel=0.03, parent=n, loc=(0, 0, 1.98))
        limb(mat('#3a2422', 0.8, tex=0.4, ground=0), (0, 0, 2.02), (0, 0, 2.5), 0.07, parent=n, segs=8)
        ball(rust, 0.11, parent=n, loc=(0, 0, 2.56), segs=10)
        sh = node('shield', root, (-0.85, -0.5, 0.75), (1.2, 0.0, 0.5))
        lathe(metal('#4a4044', 0.5), [(0.0, 0.0), (0.7, 0.02), (0.75, 0.1), (0.68, 0.14), (0.0, 0.22)], segs=32, parent=sh)
        ball(rust, (0.18, 0.18, 0.1), parent=sh, loc=(0, 0, 0.2), segs=12)


def _decor_hub(root, k, rng, P):
    st = stone('#7a5a48', '#634636', 0.85); st2 = stone('#6e4c3c', '#5a3c30', 0.86)
    bark = stone('#4a3226', '#3a261c', 0.9, scale=3.0, streak=True); wood = stone('#a07a52', '#8a6640', 0.8, scale=4.0)
    if k == 0:                                   # stacked firewood
        for i, (x, z, yaw) in enumerate(((-0.45, 0.3, 0.05), (0.2, 0.3, -0.03), (0.85, 0.3, 0.04), (-0.12, 0.82, 0.02), (0.52, 0.82, -0.05), (0.2, 1.32, 0.0))):
            n = node('log', root, (x * 0.15, x * 0.9, z), (0, math.pi / 2, 0.45 + yaw))
            ln = rng.uniform(2.6, 3.1)
            lathe(bark, [(0.3, -ln / 2), (0.31, 0), (0.3, ln / 2)], segs=14, parent=n)
            for sgn in (-1, 1):
                lathe(wood, [(0.27, sgn * ln / 2 - 0.005), (0.0, sgn * ln / 2 + 0.005)], segs=14, parent=n)
        for sx in (-1.0, 1.2):
            limb(bark, (sx * 0.4 - 0.9, sx * 0.85 + 0.5, 0.1), (sx * 0.4 + 0.9, sx * 0.85 - 0.3, 0.1), 0.1, parent=root, segs=8)
    elif k == 1:                                 # a heap of cinders still glowing
        ash = stone('#5a4a46', '#463a38', 0.95, scale=3.0)
        ball(ash, (1.5, 1.2, 0.35), parent=root, loc=(0, 0, 0.0), segs=28)
        ball(ash, (0.9, 0.8, 0.4), parent=root, loc=(0.3, 0.1, 0.1), segs=24)
        hot = glow(P['vein'], 3.0); hotter = glow('#ffc070', 5.0); char = mat('#1a1210', 0.9, tex=0.5, ground=0)
        for i in range(26):
            a = rng.uniform(0, TAU); d = rng.uniform(0, 1.0)
            zz = 0.33 * math.sqrt(max(0, 1 - (d / 1.3) ** 2)) + 0.1
            ball(rng.choice([hot, hotter, char, char]), rng.uniform(0.07, 0.15), parent=root, loc=(d * math.cos(a) * 1.2, d * math.sin(a), zz), segs=8)
        for p0, p1 in (((-1.2, 0.3, 0.12), (0.1, -0.1, 0.42)), ((0.4, 0.8, 0.15), (1.3, -0.3, 0.2))):
            limb(char, p0, p1, 0.1, parent=root, segs=8)
            ball(hot, 0.09, parent=root, loc=p1, segs=8)
    elif k == 2:                                 # candles
        _candles(root, rng, mat('#d8c8a8', 0.6, tex=0.2, ground=0), glow('#ffd080', 4), 7, 0.75)
    elif k == 3:                                 # books and a scroll
        cols = ['#6a2a22', '#3a4a5a', '#5a4a2a', '#4a2a3a']
        page = mat('#d8c8a8', 0.8, tex=0.3, ground=0)
        z = 0
        for i, (w, d, h) in enumerate(((1.5, 1.1, 0.28), (1.3, 1.0, 0.24), (1.2, 0.9, 0.3), (1.0, 0.75, 0.22))):
            yaw = rng.uniform(-0.35, 0.35)
            nb = node('book', root, (rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), z + h / 2), (0, 0, yaw))
            box(mat(cols[i], 0.7, tex=0.5, ground=0), (w, d, h), bevel=0.05, smooth=True, parent=nb)
            box(page, (w - 0.12, d - 0.06, h - 0.08), parent=nb, loc=(0.04, 0, 0))
            z += h
        candle(root, mat('#e8d8b8', 0.6, tex=0.2, ground=0), glow('#ffd080', 6), (0.1, 0.0, z), 0.4, 0.1, rng)
        n = node('scroll', root, (0.6, -1.05, 0.14), (0, math.pi / 2, 0.3))
        lathe(page, [(0.14, -0.6), (0.15, 0), (0.14, 0.6)], segs=16, parent=n)
        for sgn in (-1, 1):
            torus(mat('#6a2a22', 0.6, tex=0, ground=0), 0.15, 0.03, parent=n, loc=(0, 0, sgn * 0.3))
    elif k == 4:                                 # rubble
        rock(st, (1.3, 1.0, 0.55), lump=0.07, bevel=0.15, parent=root, loc=(0.0, 0.1, 0.24), rot=(0.1, -0.12, 0.3))
        rock(st2, (0.9, 0.7, 0.5), lump=0.06, bevel=0.12, parent=root, loc=(-0.85, -0.25, 0.22), rot=(0.25, 0.15, -0.5))
        rubble(root, st, rng, 7, 1.5, 0.18, 0.4)
        rubble(root, st2, rng, 5, 1.6, 0.1, 0.2)
    else:                                        # a chopping stump with an axe, kindling bundle
        lathe(bark, [(0.75, 0), (0.7, 0.1), (0.66, 0.85), (0.0, 0.86)], segs=20, parent=root, loc=(0.4, 0.2, 0))
        lathe(wood, [(0.62, 0.85), (0.0, 0.87)], segs=20, parent=root, loc=(0.4, 0.2, 0))
        ax = node('axe', root, (0.45, 0.2, 0.95), (0.0, 0.45, 0.3))
        limb(stone('#7a5838', '#6a4a30', 0.7, scale=4), (0, 0, -0.1), (0, 0, 1.5), 0.06, parent=ax, segs=8)
        plate(metal('#6a6266', 0.35), [(-0.05, -0.15), (0.3, -0.3), (0.38, 0.0), (0.3, 0.25), (-0.05, 0.12)], 0.06, parent=ax, loc=(0, 0, -0.05), bevel=0.02)
        bn = node('bundle', root, (-0.8, -0.3, 0.25), (0, math.pi / 2, 0.5))
        for i in range(7):
            a = i / 7 * TAU
            limb(bark, (0.16 * math.cos(a), 0.16 * math.sin(a), -0.85), (0.16 * math.cos(a), 0.16 * math.sin(a), 0.85), 0.08, parent=bn, segs=6)
        for zz in (-0.4, 0.4):
            torus(mat('#a08860', 0.9, tex=0.3, ground=0), 0.26, 0.04, parent=bn, loc=(0, 0, zz))


def _decor_choir(root, k, rng, P):
    marble = stone('#8aa6a2', '#6f8e8c', 0.38, scale=1.1, grime='#28503f', grime_h=0.9, grime_k=0.85, coat=0.25)
    m2 = stone('#6a8a88', '#56767a', 0.45, grime='#28503f', grime_h=0.7, grime_k=0.9)
    kelp = mat('#2e5a44', 0.55, sheen=0.4, tex=0.5, ground=0)
    tg = glow(P['inlay'], 2.4)
    if k == 0:                                   # wet rubble with weed
        rock(marble, (1.4, 1.0, 0.55), lump=0.06, bevel=0.15, parent=root, loc=(0.0, 0.1, 0.24), rot=(0.1, -0.15, 0.4))
        rock(m2, (0.9, 0.8, 0.5), lump=0.05, bevel=0.12, parent=root, loc=(0.8, -0.35, 0.25), rot=(0.3, 0.2, -0.3))
        rubble(root, marble, rng, 7, 1.5, 0.18, 0.42)
        rubble(root, m2, rng, 4, 1.6, 0.12, 0.2)
        for x, y, ln in ((-0.4, -0.5, 0.9), (0.5, 0.2, 0.8), (-0.9, 0.4, 0.7)):
            tube(kelp, [(x, y, 0.0), (x + 0.1, y - 0.1, ln * 0.5), (x + 0.25, y - 0.05, ln)], [0.1, 0.07, 0.02], parent=root, flat=0.3, segs=8)
    elif k == 1:                                 # a fluted drum fallen from the colonnade
        _drum(root, marble, 0.85, 2.3, (0, 0, 0.82), -0.4, rng, flutes=16)
        for x, y in ((-0.6, -0.7), (0.3, -0.75), (0.9, -0.5)):
            tube(kelp, [(x, y, 0.0), (x, y - 0.05, 0.6), (x + 0.15, y + 0.1, 1.2)], [0.09, 0.07, 0.02], parent=root, flat=0.3, segs=8)
        rubble(root, m2, rng, 4, 1.5, 0.15, 0.3)
    elif k == 2:                                 # coral
        cor = mat('#6a9a98', 0.45, sheen=0.3, tex=0.5, ground=0.2); cor2 = mat('#a07a86', 0.5, sheen=0.3, tex=0.5, ground=0.2)
        rock(m2, (1.6, 1.3, 0.4), lump=0.07, bevel=0.15, parent=root, loc=(0, 0, 0.12))

        def branch(m, p, d, ln, r, depth):
            q = tuple(np.array(p) + np.array(d) * ln)
            limb(m, p, q, r, r * 0.8, parent=root, segs=8)
            if depth == 0:
                ball(tg if rng.random() < 0.35 else m, r * 1.1, parent=root, loc=q, segs=8); return
            for s in (-1, 1):
                nd = np.array(d) + np.array([s * rng.uniform(0.3, 0.6), rng.uniform(-0.3, 0.3), 0.1]); nd /= np.linalg.norm(nd)
                branch(m, q, tuple(nd), ln * 0.72, r * 0.75, depth - 1)
        branch(cor, (-0.2, 0.0, 0.25), (0.0, 0.0, 1.0), 0.8, 0.13, 3)
        branch(cor2, (0.55, -0.2, 0.2), (0.3, -0.2, 1.0), 0.55, 0.1, 2)
        branch(cor, (-0.7, -0.3, 0.15), (-0.4, -0.1, 1.0), 0.45, 0.09, 2)
    elif k == 3:                                 # shells and a starfish on a drift of sand
        sand = stone('#6a7c74', '#5a6c66', 0.9, scale=3)
        ball(sand, (1.6, 1.2, 0.18), parent=root, loc=(0, 0, 0), segs=28)
        shellm = mat('#c8c0b0', 0.45, coat=0.3, tex=0.4, ground=0)

        def scallop_shell(loc, yaw, s):
            n = node('shell', root, loc, (0.25, 0, yaw), s)
            lathe(shellm, [(0.0, 0.0), (0.45, 0.06), (0.55, 0.14), (0.0, 0.26)], segs=36, parent=n, squash=(1, 0.85),
                  deform=lambda x, y, z, a, i: (x, y, z + 0.025 * abs(math.cos(a * 6)) * (i > 0)))
        scallop_shell((-0.5, 0.2, 0.12), 0.3, 1.0)
        scallop_shell((0.7, 0.4, 0.1), -0.6, 0.8)
        pts = [(0.25 * math.cos(t * 5.5), 0.25 * math.sin(t * 5.5), t * 0.9) for t in np.linspace(0, 1, 9)]
        cn = node('conch', root, (0.3, -0.4, 0.35), (1.25, 0, 0.6))
        tube(mat('#d0b090', 0.45, coat=0.3, tex=0.4, ground=0), pts, np.linspace(0.32, 0.05, 9), parent=cn, segs=12)
        star = [(math.cos(a) * (0.55 if i % 2 == 0 else 0.2), math.sin(a) * (0.55 if i % 2 == 0 else 0.2)) for i, a in enumerate(np.linspace(0, TAU, 11)[:-1])]
        plate(mat('#a8604a', 0.6, tex=0.5, ground=0), star, 0.12, parent=root, loc=(-0.6, -0.6, 0.18), rot=(math.pi / 2, 0, 0.4), bevel=0.05)
        for i in range(5):
            a = rng.uniform(0, TAU); d = rng.uniform(0.4, 1.2)
            ball(tg, 0.05, parent=root, loc=(d * math.cos(a), d * math.sin(a), 0.14), segs=6)
    elif k == 4:                                 # glowing crystals
        rock(m2, (1.8, 1.4, 0.35), lump=0.08, bevel=0.15, parent=root, loc=(0, 0, 0.1), rot=(0, 0, 0.2))
        cry = mat('#3a8a88', 0.12, spec=0.7, coat=0.8, tex=0.3, ground=0)
        core = glow('#7ff0e8', 1.8)
        for (x, y), tip, r in (((0, 0), (0.15, 0.1, 2.3), 0.38), ((0.4, -0.2), (1.0, -0.5, 1.5), 0.28), ((-0.4, 0.1), (-1.0, 0.25, 1.3), 0.26),
                               ((-0.15, -0.45), (-0.4, -1.0, 0.9), 0.2), ((0.35, 0.4), (0.6, 0.8, 1.1), 0.22)):
            spike(cry, (x, y, 0.15), tip, r, parent=root, segs=6, smooth=False)
            m = (np.array([x, y, 0.15]) * 0.6 + np.array(tip) * 0.4)
            ball(core, r * 0.35, parent=root, loc=tuple(m), segs=8)
    else:                                        # candles on a drowned rock, pale flames
        _candles(root, rng, mat('#a8b8b0', 0.5, tex=0.3, ground=0), glow('#9ff0e8', 3.5), 6, 0.6, base=(m2, (1.5, 1.2, 0.4)), z=0.4)
        for x, y in ((-0.85, -0.5), (0.9, 0.3)):
            tube(kelp, [(x, y, 0.0), (x, y - 0.05, 0.45), (x + 0.12, y + 0.08, 0.85)], [0.08, 0.06, 0.02], parent=root, flat=0.3, segs=8)


def _decor_court(root, k, rng, P):
    vio = stone('#4e3e62', '#3e3050', 0.32, scale=1.0, coat=0.35); viod = stone('#342842', '#2a2036', 0.4, coat=0.2)
    gold = metal('#d8aa58', 0.28, tex=0.3)
    if k == 0:                                   # rubble and gilded debris
        rock(vio, (1.4, 1.0, 0.55), lump=0.04, bevel=0.12, parent=root, loc=(0.0, 0.1, 0.24), rot=(0.1, -0.15, 0.4))
        rock(viod, (1.0, 0.7, 0.45), lump=0.04, bevel=0.1, parent=root, loc=(0.85, -0.3, 0.2), rot=(0.3, 0.2, -0.3))
        rubble(root, vio, rng, 6, 1.5, 0.18, 0.4, lump=0.03)
        for i in range(5):
            a = rng.uniform(0, TAU); d = rng.uniform(0.5, 1.5)
            box(gold, (rng.uniform(0.25, 0.5), 0.12, 0.06), bevel=0.02, parent=root, loc=(d * math.cos(a), d * math.sin(a), 0.04), rot=(0, 0, rng.uniform(0, 3)))
        tube(gold, [(-1.0, -0.6, 0.06), (-0.6, -0.8, 0.08), (-0.2, -0.7, 0.06)], 0.05, parent=root, segs=8)
    elif k == 1:                                 # a toppled statue head, crown slipping off
        pale = stone('#8a7c98', '#6e6280', 0.55, scale=1.3, cavity=0.7)
        n = node('head', root, (-0.1, 0.1, 0.92), (0.15, -1.25, 0.55))
        ball(pale, (0.9, 0.92, 1.05), parent=n, segs=32)
        spike(pale, (0, -0.82, 0.12), (0, -1.2, -0.32), 0.24, parent=n, bend=(0, -0.06, 0.05))
        limb(pale, (-0.55, -0.82, 0.32), (0.55, -0.82, 0.32), 0.15, parent=n, segs=10)
        for sx in (-1, 1):
            ball(mat('#1a1222', 0.6, tex=0, ground=0), (0.18, 0.1, 0.12), parent=n, loc=(sx * 0.33, -0.82, 0.13), segs=10)
            ball(pale, (0.12, 0.25, 0.3), parent=n, loc=(sx * 0.9, 0.0, 0.0), segs=12)
        limb(mat('#2a2236', 0.6, tex=0, ground=0), (-0.26, -0.9, -0.5), (0.26, -0.9, -0.5), 0.05, parent=n, segs=8)
        ball(pale, (0.4, 0.3, 0.22), parent=n, loc=(0, -0.7, -0.85), segs=14)
        lathe(pale, [(0.5, -1.25), (0.55, -0.95), (0.45, -0.7)], segs=24, parent=n)
        cr = node('crown', root, (1.05, 0.75, 0.42), (0.95, 0.25, 0.6))
        lathe(gold, [(0.6, 0), (0.6, 0.25), (0.56, 0.3)], segs=36, parent=cr, solidify=0.05)
        for i in range(7):
            a = i / 7 * TAU
            spike(gold, (0.58 * math.cos(a), 0.58 * math.sin(a), 0.25), (0.6 * math.cos(a), 0.6 * math.sin(a), 0.58), 0.09, parent=cr, segs=6)
            ball(glow(P['vein'], 2.5), 0.06, parent=cr, loc=(0.61 * math.cos(a), 0.61 * math.sin(a), 0.13), segs=8)
    elif k == 2:                                 # a broken column drum with a gold band
        _drum(root, vio, 0.82, 2.4, (0, 0, 0.8), 0.5, rng, band=gold, jag=0.25)
        rubble(root, viod, rng, 5, 1.6, 0.15, 0.3, lump=0.03)
    elif k == 3:                                 # violet-flame candles on a gilded tray
        lathe(gold, [(1.0, 0.0), (1.05, 0.08), (1.0, 0.12), (0.0, 0.1)], segs=40, parent=root)
        _candles(root, rng, mat('#c8c0d0', 0.5, tex=0.2, ground=0), glow('#d890ff', 3.8), 6, 0.65, z=0.1)
    elif k == 4:                                 # spilled coins and a toppled goblet
        ball(gold, (1.0, 0.8, 0.22), parent=root, loc=(0.0, 0.1, 0.0), segs=24)
        for i in range(34):
            a = rng.uniform(0, TAU); d = 1.35 * math.sqrt(rng.uniform(0, 1))
            zz = 0.22 * max(0, 1 - (d / 1.05) ** 2) + 0.02
            lathe(gold, [(0.13, 0), (0.13, 0.03), (0.0, 0.035)], segs=12, parent=root, loc=(d * math.cos(a), d * math.sin(a) * 0.85, zz),
                  rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0))
        gb = node('goblet', root, (0.9, -0.55, 0.32), (0.3, math.pi / 2 - 0.15, -0.4))
        lathe(gold, [(0.3, -0.5), (0.28, -0.45), (0.06, -0.4), (0.05, -0.05), (0.2, 0.0), (0.32, 0.35), (0.3, 0.38), (0.0, 0.2)], segs=24, parent=gb)
        ball(glow(P['vein'], 3.0), 0.07, parent=gb, loc=(0, -0.28, 0.0), segs=8)
    else:                                        # a toppled gilded candelabrum, violet candles snuffed
        n = node('candelabrum', root, (0.1, 0.05, 0.16), (0, math.pi / 2 - 0.08, 0.55))
        lathe(gold, [(0.55, -1.6), (0.5, -1.5), (0.18, -1.35), (0.1, -1.0), (0.14, -0.9), (0.08, -0.5), (0.12, 0.6), (0.2, 0.75), (0.08, 0.85)], segs=24, parent=n)
        for sgn in (-1, 1):
            tube(gold, [(0, 0, 0.7), (sgn * 0.5, 0, 0.75), (sgn * 0.75, 0, 1.0), (sgn * 0.75, 0, 1.25)], 0.06, parent=n, segs=8)
            lathe(gold, [(0.12, 0), (0.16, 0.08), (0.14, 0.12)], segs=16, parent=n, loc=(sgn * 0.75, 0, 1.25))
        wax = mat('#5a3a78', 0.5, tex=0.3, ground=0)
        for (x, y, yaw) in ((-0.9, -0.7, 0.4), (0.8, -0.8, -0.8), (1.25, 0.2, 1.3)):
            m = node('stub', root, (x, y, 0.1), (0, math.pi / 2, yaw))
            lathe(wax, [(0.1, -0.35), (0.1, 0.35), (0.06, 0.38)], segs=12, parent=m)
        lathe(mat('#2a2236', 0.7, tex=0.3, ground=0), [(0.5, 0), (0.35, 0.03), (0, 0.04)], segs=16, parent=root, loc=(-0.6, 0.6, 0))
        for i in range(3):
            ball(glow(P['vein'], 2.0), 0.05, parent=root, loc=(rng.uniform(-1, 1), rng.uniform(-0.8, 0.8), 0.04), segs=6)


# cell size (game px across) and how far the art reaches above / below the origin on screen, per kind
CELL = {
    'pillar': dict(span=108, up=80, down=28),
    'brazier': dict(span=48, up=37, down=11),
    'urn': dict(span=34, up=27, down=7),
    'decor': dict(span=48, up=36, down=12),
    'column': dict(span=120, up=109, down=11),
}
