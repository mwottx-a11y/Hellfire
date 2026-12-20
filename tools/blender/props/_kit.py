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
    # Circles II and III (tools/blender/CIRCLES.md); builders in the section at the end of this file
    'warrens': dict(floor='#5e5040', trim='#c8a468', inlay='#ffc860', wallFace='#3e3226', wallLow='#5e4c38', wallTop='#8a7454',
                    vein='#ffa830', fire=('#ff9a2a', '#ffd060'), glaze='#8a5a28'),
    'gloam': dict(floor='#2e4030', trim='#6a8a5a', inlay='#b8ff5a', wallFace='#1e2c22', wallLow='#2e4232', wallTop='#4e6a4a',
                  vein='#7ae03a', fire=('#6ad02a', '#c0ff6a'), glaze='#2e5a3a'),
    'rime': dict(floor='#4a5a6c', trim='#c8a060', inlay='#bfeaff', wallFace='#2c3a4a', wallLow='#465a6e', wallTop='#7a90a8',
                 vein='#6ac8ff', fire=('#6ac8ff', '#bfeaff'), glaze='#8aa8c8'),
    'dunes': dict(floor='#7a6448', trim='#d8b070', inlay='#ffd060', wallFace='#4a3a28', wallLow='#6a5438', wallTop='#9a8060',
                  vein='#3a6aff', fire=('#3a6aff', '#8ab0ff'), glaze='#a0582a'),
    'maw': dict(floor='#5a2a34', trim='#c87080', inlay='#ff6a8a', wallFace='#3a141c', wallLow='#5a2430', wallTop='#8a3a48',
                vein='#ff3a5a', fire=('#ff3a5a', '#ff8aa0'), glaze='#a03a50'),
    'lightless': dict(floor='#2a2a34', trim='#8a8aa0', inlay='#f0f0ff', wallFace='#18181f', wallLow='#26262f', wallTop='#44445a',
                      vein='#d8d8ff', fire=('#e8e8ff', '#ffffff'), glaze='#1a1a24'),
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
    {'vaults': _pillar_vaults, 'hub': _pillar_hub, 'choir': _pillar_choir, 'court': _pillar_court, 'warrens': _pillar_warrens,
     'gloam': _pillar_gloam, 'rime': _pillar_rime, 'dunes': _pillar_dunes, 'maw': _pillar_maw, 'lightless': _pillar_lightless}[b](g, b, v, rng)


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
    if b in BRAZIER2:                              # Circles II and III
        rim = BRAZIER2[b](root, P, hot, hotter, rng)
    elif b == 'vaults':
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
    if b in URN2: return URN2[b](root, b, p)       # Circles II and III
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
    if b in COLUMN2: return COLUMN2[b](g, P, H)     # Circles II and III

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


# ============================================================================================
# Circles II and III: the Tallow Warrens, the Gloam Garden, the Rime Clockworks, the Ossuary Dunes, the Crimson Maw and
# the Lightless Throne (see tools/blender/CIRCLES.md for their palettes and flavour).
# ============================================================================================
def _wax(kind=0, soot=None, soot_z=4.0):
    """Candle wax: 0 cream, 1 ivory, 2 honey. Soot darkens it from soot_z upwards."""
    c = [('#ecdcb4', '#e2cfa2'), ('#f2e6cc', '#e8dabb'), ('#dca452', '#c88c3c')][kind]
    return stone(c[0], c[1], 0.42, scale=1.2, cavity=0.35, bump=0.08, coat=0.3, spec=0.45, soot=soot, soot_z=soot_z)


def _ink(c='#140c08'): return mat(c, 0.8, tex=0, ground=0)
def _moss(): return mat('#3e5c2c', 0.95, sheen=0.5, tex=0.7, ground=0.15)
def _bark(): return stone('#3e3024', '#2c2218', 0.9, scale=3.0, streak=True)
def _ice(): return mat('#a8cce8', 0.08, spec=0.7, coat=0.8, tex=0.3, ground=0)
def _ivory(): return mat('#e6d6b4', 0.5, coat=0.15, tex=0.45, ground=0.15)
def _flesh(c='#c85a6a'): return mat(c, 0.26, coat=0.55, sheen=0.3, tex=0.5, ground=0.3)
def _bglass(): return mat('#16161e', 0.06, spec=0.8, coat=0.9, tex=0.15, ground=0.05)
def _silver(): return metal('#c8c8d8', 0.22, tex=0.2)
def _gold(): return metal('#d8aa58', 0.28, tex=0.3)
def _brass(): return metal('#c8a060', 0.34, tex=0.35)
def _lapis(): return mat('#2a4aa0', 0.3, coat=0.35, tex=0.45, ground=0)
def _sand(): return stone('#a89070', '#94805e', 0.95, scale=2.2, cavity=0.3, bump=0.15)
def _sandstone(): return stone('#9a7c58', '#84684a', 0.9, scale=1.4, grime='#b09878', grime_h=1.0, grime_k=0.6, cavity=0.55)
def _frost_stone(top=5.6): return stone('#5a6c80', '#48586a', 0.5, scale=1.2, cavity=0.55, soot='#d4e4f2', soot_z=top, coat=0.2)
def _glowcap(): return glow('#b8ff5a', 1.6, base='#8ac040')
def _bulbm(): return glow('#a060ff', 2.2, base='#7a3ad0')


def _blk(g, m, w, d, z0, z1, lump=0.02, bevel=0.1):
    """Block against the wall (back face at y = 0, facing -Y), for wall columns."""
    return rock(m, (w, d, z1 - z0), lump=lump, bevel=bevel, parent=g, loc=(0, -d / 2, (z0 + z1) / 2))


def _drips_on(parent, mats, rng, n, radius_at, z_top, z_min, max_len, angles=(), r=(0.08, 0.13), out=0.04):
    """Wax drips running down a round body whose radius at height z is radius_at(z); fat drop at the end."""
    for j in range(n):
        a = angles[j] if j < len(angles) else rng.uniform(0, TAU)
        zend = max(z_min, z_top - rng.uniform(0.3, max_len))
        rr = rng.uniform(*r)
        pts = []
        for i in range(6):
            z = z_top - (z_top - zend) * i / 5
            R_ = radius_at(z) + out
            pts.append((R_ * math.cos(a + 0.02 * math.sin(i * 2.1)), R_ * math.sin(a + 0.02 * math.sin(i * 2.1)), z))
        tube(rng.choice(mats), pts, [rr * 1.1, rr, rr * 0.9, rr * 0.88, rr * 1.0, rr * 1.4], parent=parent, segs=10)


def _gearwheel(parent, material, R, teeth, thick, loc=(0, 0, 0), rot=(0, 0, 0), tooth=None, spokes=5):
    """A gear standing in the local XZ plane (facing -Y): toothed plate, raised rim, spokes and a hub."""
    n = node('gear', parent, loc, rot)
    tooth = tooth or min(0.14, R * 0.18)
    pts = []
    for i in range(teeth):
        a0 = i / teeth * TAU
        for f, rr in ((0.0, R - tooth), (0.15, R), (0.45, R), (0.6, R - tooth)):
            a = a0 + f * TAU / teeth
            pts.append((rr * math.cos(a), rr * math.sin(a)))
    plate(material, pts, thick, parent=n, bevel=min(0.02, thick * 0.3))
    torus(material, R - tooth - 0.06 * R, 0.07 * R, parent=n, loc=(0, -thick * 0.45, 0), rot=(math.pi / 2, 0, 0), segs=36, msegs=6)
    for k in range(spokes):
        a = k / spokes * TAU + 0.3
        limb(material, (0, -thick * 0.45, 0), ((R - tooth) * 0.85 * math.cos(a), -thick * 0.45, (R - tooth) * 0.85 * math.sin(a)), 0.05 * R + 0.015, parent=n, segs=6)
    ball(material, (0.2 * R, thick * 0.9, 0.2 * R), parent=n, loc=(0, -thick * 0.4, 0), segs=12)
    return n


def _star(parent, material, r_out, r_in, n=5, thick=0.08, loc=(0, 0, 0), rot=(0, 0, 0)):
    pts = [((r_out if i % 2 == 0 else r_in) * math.sin(i * math.pi / n), (r_out if i % 2 == 0 else r_in) * math.cos(i * math.pi / n)) for i in range(2 * n)]
    return plate(material, pts, thick, parent=parent, loc=loc, rot=rot, bevel=min(0.03, thick * 0.4))


def _mushroom(parent, loc, h, r, cap, stem, spot=None, gill=None, tilt=(0.0, 0.0)):
    n = node('mush', parent, loc, (tilt[0], tilt[1], 0))
    lathe(stem, [(r * 0.3, 0), (r * 0.24, h * 0.5), (r * 0.22, h)], segs=12, parent=n)
    lathe(cap, [(r * 0.22, h - 0.02), (r * 0.9, h + 0.03), (r, h + 0.1 * r), (r * 0.86, h + 0.42 * r), (r * 0.5, h + 0.64 * r), (0.0, h + 0.7 * r)], segs=24, parent=n)
    if gill: lathe(gill, [(r * 0.93, h + 0.05 * r), (r * 0.3, h - 0.0)], segs=24, parent=n)
    if spot:
        for k in range(5):
            a = k / 5 * TAU + 0.4
            ball(spot, (r * 0.13, r * 0.13, r * 0.06), parent=n, loc=(r * 0.62 * math.cos(a), r * 0.62 * math.sin(a), h + 0.5 * r), segs=8)
    return n


def _bulbflower(parent, loc, h, s, curl, bulb, stem, leaf):
    """A lantern bulb-flower: a curling stem from a little rosette of leaves, the glowing bulb hanging at its tip."""
    x, y, z = loc
    pts = [(x, y, z), (x + 0.12 * s * curl, y - 0.04 * s, z + h * 0.4), (x + 0.3 * s * curl, y - 0.08 * s, z + h * 0.78), (x + 0.2 * s * curl, y - 0.1 * s, z + h),
           (x + 0.02 * s * curl, y - 0.08 * s, z + h * 0.94)]
    tube(stem, pts, [0.05 * s, 0.045 * s, 0.04 * s, 0.035 * s, 0.03 * s], parent=parent, segs=8)
    bx, by, bz = pts[-1]
    lathe(leaf, [(0.02 * s, 0.0), (0.1 * s, -0.04 * s), (0.13 * s, -0.1 * s)], segs=10, parent=parent, loc=(bx, by, bz))
    ball(bulb, (0.17 * s, 0.17 * s, 0.21 * s), parent=parent, loc=(bx, by, bz - 0.24 * s), segs=16)
    for k in range(3):
        a = k / 3 * TAU + 0.6
        n = node('leaf', parent, (x, y, z), (0.0, 0.0, a))
        plate(leaf, [(0, 0), (0.1 * s, 0.06 * s), (0.28 * s, 0.08 * s), (0.42 * s, 0.0), (0.26 * s, -0.04 * s), (0.1 * s, -0.03 * s)], 0.03 * s, parent=n,
              rot=(math.pi / 2 - 0.25, 0, 0))


def _clock(parent, loc, rot, R, rimm, face, hands, dots):
    """A clock face standing in the local XZ plane, facing -Y, stopped at eleven fifty-five."""
    n = node('clock', parent, loc, rot)
    ball(face, (R, 0.06, R), parent=n, segs=40)
    torus(rimm, R, 0.09 * R + 0.02, parent=n, rot=(math.pi / 2, 0, 0), segs=48, msegs=8)
    for i in range(12):
        a = i / 12 * TAU
        ball(dots, (0.07 if i % 3 == 0 else 0.045) * R + 0.01, parent=n, loc=(0.76 * R * math.sin(a), -0.06, 0.76 * R * math.cos(a)), segs=8)
    for a, ln, w in (((11 + 55 / 60) / 12 * TAU, 0.5, 0.06), (55 / 60 * TAU, 0.78, 0.045)):
        limb(hands, (0, -0.08, 0), (ln * R * math.sin(a), -0.08, ln * R * math.cos(a)), w * R + 0.012, (w * 0.5) * R + 0.008, parent=n, segs=6)
    ball(rimm, 0.09 * R + 0.02, parent=n, loc=(0, -0.09, 0), segs=10)
    return n


def _shard(parent, material, base, tip, r, segs=5):
    return spike(material, base, tip, r, parent=parent, segs=segs, smooth=False)


def _lumpy(k=0.05, f=3.0):
    return lambda x, y, z, a, i: (x * (1 + k * math.sin(a * f + z * 2.3) + k * 0.6 * math.sin(a * 7 - z * 3.1)),
                                  y * (1 + k * math.sin(a * f + z * 2.3) + k * 0.6 * math.sin(a * 7 - z * 3.1)), z)


# --------------------------------------------------------------------------------------------
# Pillars
# --------------------------------------------------------------------------------------------
def _pillar_warrens(g, b, v, rng):
    """A giant melted candle on a sooty plinth, drips running down it and pooling over the plinth; small candles alight
    round its crater (b: burnt low, snuffed, a candle fallen off)."""
    st = stone('#4e4032', '#3c3026', 0.88, grime='#20160e', grime_h=0.9, grime_k=0.5, soot='#1a120c' if v else None, soot_z=0.4)
    st2 = stone('#5e4c3a', '#4a3c2e', 0.86, soot='#1a120c' if v else None, soot_z=0.5)
    top = 5.7 if not v else 4.2
    cream = _wax(0, soot='#3a2a1a' if v else '#7a6448', soot_z=top - (1.6 if v else 0.9))
    ivory, honey = _wax(1), _wax(2)
    rock(st, (4.75, 4.75, 0.55), lump=0.05, bevel=0.16, parent=g, loc=(0, 0, 0.275))
    rock(st2, (4.0, 4.0, 0.42), lump=0.04, bevel=0.14, parent=g, loc=(0, 0, 0.76))
    z0 = 0.95
    if not v: side = [(1.66, z0), (1.58, z0 + 0.3), (1.48, 1.8), (1.53, 2.8), (1.46, 3.7), (1.5, 4.6), (1.44, top - 0.3), (1.38, top)]
    else: side = [(1.82, z0), (1.68, z0 + 0.35), (1.53, 1.7), (1.47, 2.6), (1.44, 3.4), (1.36, top - 0.2), (1.3, top)]
    crater = [(1.0, top - 0.12), (0.55, top - 0.24), (0.0, top - 0.28)]
    lathe(cream, side + crater, segs=56, deform=_lumpy(0.03), parent=g)
    torus(ivory, side[-1][0] - 0.06, 0.15, parent=g, loc=(0, 0, top - 0.03), segs=40, msegs=10)
    zs = [z for _, z in side]; rs = [r for r, _ in side]
    ra = lambda z: float(np.interp(z, zs, rs))
    vis = [rng.uniform(math.pi * 0.95, math.pi * 1.55) for _ in range(9)]
    _drips_on(g, [cream, ivory, honey, ivory], rng, 16, ra, top - 0.02, z0 + 0.25, 3.6 if not v else 2.9, angles=vis, r=(0.09, 0.16))
    ball(ivory, (2.0, 2.0, 0.15), parent=g, loc=(0, 0, 0.98), segs=40)
    for k in range(6):
        a = rng.uniform(math.pi * 0.9, math.pi * 1.6); d = rng.uniform(1.6, 1.85)
        ball(rng.choice([cream, ivory, honey]), (rng.uniform(0.3, 0.5), rng.uniform(0.25, 0.4), 0.12), parent=g, loc=(d * math.cos(a), d * math.sin(a), 1.0), rot=(0, 0, a), segs=14)
    for (x, y, nx, ny) in ((-1.2, -1.95, 0, -1), (0.55, -1.95, 0, -1), (-1.95, -0.4, -1, 0), (-1.95, 0.95, -1, 0), (1.45, -1.95, 0, -1)):
        L = rng.uniform(0.18, 0.36)
        tube(rng.choice([cream, ivory, honey]), [(x, y, 1.0), (x + nx * 0.1, y + ny * 0.1, 0.95), (x + nx * 0.12, y + ny * 0.12, 0.95 - L), (x + nx * 0.2, y + ny * 0.2, 0.6)],
             [0.1, 0.09, 0.09, 0.13], parent=g, segs=10)
    wick = _ink('#1a120c')
    if not v:
        limb(wick, (0, 0, top - 0.3), (0.05, -0.03, top + 0.4), 0.08, 0.05, parent=g, segs=8)
        ball(glow('#ff9a2a', 3.0), 0.08, parent=g, loc=(0.05, -0.03, top + 0.43), segs=10)
        fl = glow('#ffd070', 4.0)
        for (a, h) in ((-2.3, 0.6), (-1.15, 0.85), (2.6, 0.45), (0.55, 0.7), (-0.2, 0.35)):
            candle(g, ivory, fl, (0.98 * math.cos(a), 0.98 * math.sin(a), top - 0.14), h, 0.12, rng)
    else:
        limb(wick, (0, 0, top - 0.4), (0.22, -0.1, top + 0.1), 0.08, 0.05, parent=g, segs=8)
        n = node('fallen', g, (-1.75, -2.85, 0.15), (0, math.pi / 2, 0.55))
        lathe(ivory, [(0.15, -0.5), (0.15, 0.42), (0.1, 0.48)], segs=14, parent=n)
        ball(ivory, (0.75, 0.55, 0.06), parent=g, loc=(-1.45, -2.65, 0.02), segs=20)
        rubble(g, st2, rng, 4, 0.6, 0.2, 0.4, center=(-2.5, -1.4))


def _pillar_gloam(g, b, v, rng):
    """A mossy block pillar strangled by roots, a cushion of moss on top growing glowing mushrooms and two lantern
    bulb-flowers, shelf fungus glowing on its faces (b: the top has fallen and the garden grows from the rubble)."""
    P = PAL[b]
    st = stone('#4a5a44', '#3a4a38', 0.86, grime='#2e4e24', grime_h=1.6, grime_k=0.85, cavity=0.6)
    st2 = stone('#56664e', '#44543e', 0.86, grime='#2e4e24', grime_h=2.6, grime_k=0.75, cavity=0.6)
    moss, bark = _moss(), _bark()
    cap = mat('#7a3ad0', 0.45, coat=0.2, tex=0.4, ground=0); stem = mat('#d8d8b8', 0.6, tex=0.3, ground=0)
    gl, bulb, leaf = _glowcap(), _bulbm(), mat('#2e5a26', 0.6, sheen=0.3, tex=0.4, ground=0)
    rock(st, (4.75, 4.75, 0.55), lump=0.06, bevel=0.16, parent=g, loc=(0, 0, 0.275))
    rock(st2, (4.05, 4.05, 0.4), lump=0.05, bevel=0.14, parent=g, loc=(0, 0, 0.75))
    zt = 5.5 if not v else 4.1
    z = 0.95; k = 0
    while z < zt - 0.25:
        hgt = min(rng.uniform(0.85, 1.05), zt - z)
        rock(st2 if k % 2 else st, (2.9 + rng.uniform(-0.08, 0.08), 2.9 + rng.uniform(-0.08, 0.08), hgt - 0.06), lump=0.06, bevel=0.16, parent=g,
             loc=(rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), z + hgt / 2), rot=(0, 0, rng.uniform(-0.04, 0.04)))
        z += hgt; k += 1
    if not v:
        rock(st2, (3.7, 3.7, 0.38), lump=0.05, bevel=0.14, parent=g, loc=(0, 0, zt + 0.15))
        rock(st, (4.3, 4.3, 0.42), lump=0.06, bevel=0.16, parent=g, loc=(0, 0, zt + 0.54))
        ztop = zt + 0.75
    else:
        ztop = zt
        rock(st, (2.6, 1.7, 0.42), lump=0.06, bevel=0.15, parent=g, loc=(-1.6, -2.4, 0.3), rot=(0.25, -0.18, 0.35))
        rubble(g, st2, rng, 5, 0.7, 0.25, 0.5, center=(0.9, -2.7))
        ball(moss, (0.9, 0.6, 0.14), parent=g, loc=(-1.6, -2.4, 0.55), rot=(0.25, -0.18, 0.35), segs=20)
        for (x, y, h, r) in ((-1.9, -2.6, 0.55, 0.32), (-1.2, -2.7, 0.4, 0.24), (0.6, -2.9, 0.35, 0.2)):
            _mushroom(g, (x, y, 0.45 if x < 0 else 0.1), h, r, cap, stem, spot=gl, gill=gl, tilt=(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)))
    ball(moss, (1.95 if not v else 1.6, 1.95 if not v else 1.6, 0.22), parent=g, loc=(0, 0, ztop - 0.02), segs=28)
    for (x, y) in ((-1.7, -1.2), (-0.5, -1.85), (-1.85, 0.6), (1.2, -1.8)):
        ball(moss, (rng.uniform(0.5, 0.8), rng.uniform(0.35, 0.5), 0.12), parent=g, loc=(x, y, 0.96), rot=(0, 0, rng.uniform(0, 3)), segs=16)
    hw = 1.5
    for k in range(4):
        a0 = k * TAU / 4 + rng.uniform(-0.3, 0.3) + 0.4
        pts = []
        for i in range(10):
            t = i / 9
            zz = ztop - 0.1 - t * (ztop - 0.9)
            a = a0 + t * 1.5
            r = hw / max(abs(math.cos(a)), abs(math.sin(a))) + 0.1
            pts.append((r * math.cos(a), r * math.sin(a), zz))
        a = a0 + 1.5
        pts.append((2.1 * math.cos(a) / max(abs(math.cos(a)), abs(math.sin(a))) ** 0.3, 2.1 * math.sin(a) / max(abs(math.cos(a)), abs(math.sin(a))) ** 0.3, 0.98))
        pts.append((2.55 * math.cos(a + 0.1), 2.55 * math.sin(a + 0.1), 0.35))
        tube(bark, pts, list(np.linspace(0.2, 0.1, len(pts))), parent=g, segs=10)
    if not v:
        for (x, y, h, r, t) in ((0.2, 0.1, 0.7, 0.52, (0, 0)), (-0.6, -0.5, 0.45, 0.34, (0.25, -0.2)), (0.55, -0.6, 0.35, 0.26, (-0.2, 0.25))):
            _mushroom(g, (x, y, ztop + 0.1), h, r, cap, stem, spot=gl, gill=gl, tilt=t)
        _bulbflower(g, (-0.9, 0.3, ztop + 0.1), 1.0, 1.0, -1.0, bulb, leaf, leaf)
        _bulbflower(g, (0.8, 0.7, ztop + 0.1), 0.8, 0.9, 1.0, bulb, leaf, leaf)
    for (loc, rot) in (((0.3, -1.6, 3.2), 0.0), ((-1.6, 0.4, 2.4), -math.pi / 2), ((-1.6, -0.6, 3.9), -math.pi / 2)):
        n = node('shelf', g, loc, (0, 0, rot))
        ball(mat('#5a7a3a', 0.6, tex=0.4, ground=0), (0.42, 0.28, 0.09), parent=n, loc=(0, -0.12, 0), segs=16)
        ball(gl, (0.36, 0.22, 0.04), parent=n, loc=(0, -0.14, -0.06), segs=16)


def _pillar_rime(g, b, v, rng):
    """A column of ice in brass bands on a frosted plinth, gears set into it, a little clock on its face, a brass dome on
    top with icicles hanging from the cornice (b: snapped off, the dome and a gear on the floor)."""
    P = PAL[b]
    fst = _frost_stone(0.3)
    fst2 = stone('#62748a', '#506276', 0.45, scale=1.2, cavity=0.55, soot='#d4e4f2', soot_z=0.6, coat=0.2)
    brass, ice = _brass(), _ice()
    ice2 = mat('#7aa4c8', 0.1, spec=0.7, coat=0.8, tex=0.4, ground=0.1)
    rock(fst, (4.75, 4.75, 0.5), lump=0.02, bevel=0.12, parent=g, loc=(0, 0, 0.25))
    box(brass, (4.42, 4.42, 0.12), bevel=0.03, parent=g, loc=(0, 0, 0.55))
    rock(fst2, (4.1, 4.1, 0.42), lump=0.015, bevel=0.12, parent=g, loc=(0, 0, 0.82))
    zt = 5.6 if not v else 4.2
    R = 1.62
    lathe(ice2, [(R, 1.02), (R, zt)], segs=8, parent=g, rot=(0, 0, math.pi / 8), smooth=False, bevel=0.06)
    for (zb, hb) in ((1.3, 0.3), (3.5, 0.2)) + (((5.3, 0.28),) if not v else ()):
        lathe(brass, [(R + 0.05, zb - hb / 2), (R + 0.08, zb - hb / 2 + 0.03), (R + 0.08, zb + hb / 2 - 0.03), (R + 0.05, zb + hb / 2)], segs=8, parent=g,
              rot=(0, 0, math.pi / 8), smooth=False, bevel=0.02)
    ri = R * math.cos(math.pi / 8)
    _gearwheel(g, brass, 0.62, 12, 0.14, loc=(-ri - 0.02, 0.2, 2.45), rot=(0, 0, -math.pi / 2))
    _gearwheel(g, brass, 0.38, 9, 0.12, loc=(-ri - 0.06, -0.55, 2.95), rot=(0, 0.4, -math.pi / 2))
    if not v:
        _clock(g, (0, -ri - 0.05, 4.45), (0, 0, 0), 0.62, brass, mat('#d8e6f0', 0.25, coat=0.4, tex=0.2, ground=0), _ink('#1a2432'), _gold())
        rock(fst2, (3.9, 3.9, 0.45), lump=0.015, bevel=0.12, parent=g, loc=(0, 0, zt + 0.22))
        box(brass, (4.05, 4.05, 0.1), bevel=0.03, parent=g, loc=(0, 0, zt + 0.48))
        lathe(brass, [(1.5, zt + 0.5), (1.45, zt + 0.75), (1.2, zt + 1.15), (0.7, zt + 1.4), (0.15, zt + 1.5), (0.0, zt + 1.5)], segs=36, parent=g)
        limb(brass, (0, 0, zt + 1.45), (0, 0, zt + 1.85), 0.06, 0.02, parent=g, segs=8)
        ball(brass, 0.1, parent=g, loc=(0, 0, zt + 1.6), segs=10)
        for i in range(14):
            t = (i + 0.5) / 14
            x, y = (-1.95 + t * 3.9, -1.97) if i < 7 else (-1.97, -1.95 + (t - 0.5) * 2 * 3.9)
            if i >= 7: x, y = -1.97, -1.95 + ((i - 7) + 0.5) / 7 * 3.9
            else: x, y = -1.95 + (i + 0.5) / 7 * 3.9, -1.97
            L = rng.uniform(0.25, 0.75)
            spike(ice, (x, y, zt + 0.02), (x + rng.uniform(-0.03, 0.03), y, zt - L), rng.uniform(0.06, 0.1), parent=g, segs=8)
    else:
        for k in range(6):
            a = k / 6 * TAU + 0.3
            spike(ice2, (0.9 * math.cos(a), 0.9 * math.sin(a), zt - 0.1), (1.0 * math.cos(a) + rng.uniform(-0.2, 0.2), 1.0 * math.sin(a) + rng.uniform(-0.2, 0.2), zt + rng.uniform(0.3, 0.8)),
                  rng.uniform(0.35, 0.55), parent=g, segs=5, smooth=False)
        d = node('dome', g, (1.2, -2.6, 0.55), (1.1, 0.3, 0.6))
        lathe(brass, [(1.5, 0.0), (1.45, 0.25), (1.2, 0.65), (0.7, 0.9), (0.0, 1.0)], segs=36, parent=d)
        _gearwheel(g, brass, 0.55, 11, 0.12, loc=(-1.7, -2.6, 0.12), rot=(math.pi / 2 - 0.15, 0, 0.6))
        rubble(g, ice2, rng, 5, 0.7, 0.15, 0.35, center=(-0.6, -2.8))
        rubble(g, fst2, rng, 3, 0.5, 0.2, 0.35, center=(-2.6, -1.4))


def _pillar_dunes(g, b, v, rng):
    """A sandstone obelisk banded in gold and lapis with a gilded pyramidion, glyphs glowing with blue soulfire, sand
    drifted round its foot (b: snapped, the pyramidion and a ribcage half buried in the sand)."""
    P = PAL[b]
    ss, sand, gold, lapis = _sandstone(), _sand(), _gold(), _lapis()
    ss2 = stone('#a88a64', '#927454', 0.88, scale=1.4, grime='#b09878', grime_h=0.6, grime_k=0.5, cavity=0.55)
    soul = glow(P['vein'], 4.5)
    rock(ss, (4.75, 4.75, 0.5), lump=0.03, bevel=0.12, parent=g, loc=(0, 0, 0.25))
    box(gold, (4.42, 4.42, 0.1), bevel=0.03, parent=g, loc=(0, 0, 0.55))
    rock(ss2, (4.1, 4.1, 0.48), lump=0.02, bevel=0.1, parent=g, loc=(0, 0, 0.84))
    z0, z1, w0, w1 = 1.08, 6.5, 1.15, 0.74
    zt = z1 if not v else 4.8
    wt = w0 + (w1 - w0) * (zt - z0) / (z1 - z0)
    sq = math.sqrt(2)
    lathe(ss2, [(w0 * sq, z0), (wt * sq, zt)], segs=4, parent=g, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.05)
    ring_lathe(lapis, w0 + 0.04, 1.38, 0.26, parent=g)
    for zz in (1.2, 1.56): ring_lathe(gold, w0 + 0.06, zz, 0.07, parent=g)
    lean = math.atan((w0 - w1) / (z1 - z0))
    for face in (0, 1):
        for j, zr in enumerate((2.3, 3.35, 4.4)):
            if zr > zt - 0.4: continue
            wr = w0 + (w1 - w0) * (zr - z0) / (z1 - z0)
            n = node('face', g, (0, -wr - 0.02, zr) if face == 0 else (-wr - 0.02, 0, zr), (0, 0, 0) if face == 0 else (0, 0, -math.pi / 2))
            nn = node('lean', n, rot=(lean, 0, 0))
            rune(nn, soul if (j + face) % 2 == 0 else glow(P['vein'], 2.2), (0, -0.02, 0), s=0.3, kind=j + face * 2, r=0.1)
    if not v:
        wl = w0 + (w1 - w0) * (6.05 - z0) / (z1 - z0)
        ring_lathe(lapis, wl + 0.03, 6.05, 0.24, parent=g)
        for zz in (5.89, 6.21): ring_lathe(gold, wl + 0.05, zz, 0.06, parent=g)
        lathe(gold, [(w1 * sq + 0.02, z1), (0.02, z1 + 0.95)], segs=4, parent=g, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.03)
    else:
        for k in range(5):
            spike(ss2, (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), zt - 0.1), (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), zt + rng.uniform(0.25, 0.6)),
                  rng.uniform(0.35, 0.5), parent=g, segs=5, smooth=False)
        n = node('tip', g, (1.0, -2.7, 0.35), (0.6, 1.2, 0.4))
        lathe(gold, [(0.95 * sq, 0.0), (0.02, 1.0)], segs=4, parent=n, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.03)
        bonem = _ivory()
        for j in range(4):
            x = -2.2 + j * 0.32
            tube(bonem, [(x, -2.3, 0.05), (x - 0.05, -2.7, 0.45), (x - 0.02, -3.0, 0.2)], 0.06, parent=g, segs=8)
        skull(g, bonem, (-2.6, -1.0, 0.05), rot=(0.3, 0.2, 0.9), s=0.85)
    for (x, y, sx, sy, sz) in ((-2.25, -1.2, 0.9, 1.4, 0.34), (-0.8, -2.25, 1.5, 0.8, 0.3), (1.5, -2.3, 0.9, 0.55, 0.2), (-2.3, 1.4, 0.6, 0.9, 0.25)):
        ball(sand, (sx, sy, sz), parent=g, loc=(x, y, 0.0), segs=28)


def _pillar_maw(g, b, v, rng):
    """A great tooth rising from a mound of gum, veins over the gum, smaller teeth breaking through beside it
    (b: the tooth cracked and snapped, splinters and a puddle of glowing bile at its foot)."""
    gum, gum2 = _flesh('#c25466'), _flesh('#a8404f')
    tooth = stone('#ece0c4', '#dccca8', 0.38, scale=1.0, grime='#b89a60', grime_h=2.2, grime_k=0.55, coat=0.35, cavity=0.5)
    vein = mat('#5a1a40', 0.35, coat=0.5, tex=0.3, ground=0)
    lathe(gum, [(2.45, 0.0), (2.42, 0.22), (2.25, 0.55), (1.95, 0.85), (1.7, 1.02), (1.55, 1.1)], segs=56, deform=_lumpy(0.05, 5), parent=g)
    torus(gum2, 1.55, 0.26, parent=g, loc=(0, 0, 1.02), segs=40, msegs=10)
    zt = 7.0 if not v else 4.3

    def bend(x, y, z, a, i):
        t = max(0.0, z - 1.0) / 6.0
        return (x + 0.35 * t * t, y - 0.1 * t * t, z)
    if not v:
        lathe(tooth, [(1.5, 0.8), (1.56, 1.5), (1.5, 2.6), (1.34, 3.8), (1.06, 4.9), (0.7, 5.8), (0.32, 6.5), (0.02, zt)], segs=40, deform=bend, parent=g)
    else:
        lathe(tooth, [(1.5, 0.8), (1.56, 1.5), (1.5, 2.6), (1.34, 3.8), (1.2, zt - 0.2), (1.1, zt)], segs=40, deform=bend, parent=g)
        for k in range(5):
            a = k / 5 * TAU + 0.4
            spike(tooth, (0.85 * math.cos(a), 0.85 * math.sin(a), zt - 0.15), (0.95 * math.cos(a) + rng.uniform(-0.2, 0.2), 0.95 * math.sin(a), zt + rng.uniform(0.25, 0.7)),
                  rng.uniform(0.4, 0.55), parent=g, segs=6)
        crack = _ink('#3a2418')
        pts = [(-1.48, -0.3, 4.1), (-1.52, -0.1, 3.5), (-1.5, -0.35, 2.9), (-1.54, -0.15, 2.3)]
        tube(crack, pts, 0.035, parent=g, segs=6)
        for k in range(4):
            a = rng.uniform(math.pi, math.pi * 1.5); d = rng.uniform(2.3, 2.9)
            spike(tooth, (d * math.cos(a), d * math.sin(a), 0.05), (d * math.cos(a) + rng.uniform(-0.5, 0.5), d * math.sin(a) + rng.uniform(-0.5, 0.5), 0.15), rng.uniform(0.12, 0.2), parent=g, segs=6)
        ball(glow('#c8e040', 1.2, base='#7a9020'), (0.9, 0.6, 0.04), parent=g, loc=(-1.2, -2.7, 0.0), segs=24)
        for k in range(4):
            ball(glow('#d8f060', 1.6), rng.uniform(0.05, 0.1), parent=g, loc=(-1.2 + rng.uniform(-0.5, 0.5), -2.7 + rng.uniform(-0.3, 0.3), 0.04), segs=8)
    for (x, y, h, r, lx, ly) in ((-1.55, -1.25, 1.5, 0.36, -0.35, -0.25), (1.35, -1.6, 1.1, 0.3, 0.2, -0.3), (-1.75, 0.9, 0.9, 0.26, -0.3, 0.1)):
        spike(tooth, (x, y, 0.5), (x + lx, y + ly, 0.5 + h), r, parent=g, segs=16, bend=(lx * 0.2, ly * 0.2, 0))
    for k in range(7):
        a = rng.uniform(math.pi * 0.8, math.pi * 1.7)
        pts = [(2.35 * math.cos(a), 2.35 * math.sin(a), 0.12), (2.1 * math.cos(a + 0.1), 2.1 * math.sin(a + 0.1), 0.55), (1.8 * math.cos(a + 0.05), 1.8 * math.sin(a + 0.05), 0.88),
               (1.6 * math.cos(a + 0.15), 1.6 * math.sin(a + 0.15), 1.05)]
        tube(vein, pts, [0.06, 0.05, 0.045, 0.03], parent=g, segs=6)


def _pillar_lightless(g, b, v, rng):
    """A faceted shard of black glass on a black slab banded in silver, silver veins of light up its faces, smaller
    shards round its foot, a star of white light above it (b: shattered, the star fallen dim)."""
    bg = _bglass(); bg2 = mat('#22222c', 0.1, spec=0.7, coat=0.8, tex=0.3, ground=0.1)
    silver, gold = _silver(), _gold()
    vein = glow('#d8d8ff', 2.4)
    rock(bg2, (4.75, 4.75, 0.5), lump=0.01, bevel=0.08, parent=g, loc=(0, 0, 0.25))
    box(silver, (4.45, 4.45, 0.08), bevel=0.02, parent=g, loc=(0, 0, 0.54))
    rock(bg, (4.1, 4.1, 0.4), lump=0.01, bevel=0.08, parent=g, loc=(0, 0, 0.78))
    zt = 7.0 if not v else 4.3
    prof = [(1.45, 0.95), (1.45, 3.4), (1.12, 5.4), (0.02, 7.0)] if not v else [(1.45, 0.95), (1.45, 3.4), (1.3, zt)]
    lathe(bg, prof, segs=5, parent=g, rot=(0, 0, 0.2), smooth=False, bevel=0.03)
    torus(gold, 1.42, 0.06, parent=g, loc=(0, 0, 1.15), segs=40, msegs=8)
    ra = lambda z: float(np.interp(z, [z_ for _, z_ in prof], [r_ for r_, _ in prof]))
    for f in range(5):
        phi = 0.2 + (f + 0.5) / 5 * TAU
        ri = math.cos(math.pi / 5) + 0.012
        if math.cos(phi + math.pi / 4) > 0.5: continue
        zz = np.linspace(1.3, min(zt - 0.4, 5.6), 7)
        pts = [(ra(z) * ri * math.cos(phi) + 0.12 * math.sin(j * 2.3 + f) * -math.sin(phi), ra(z) * ri * math.sin(phi) + 0.12 * math.sin(j * 2.3 + f) * math.cos(phi), z)
               for j, z in enumerate(zz)]
        tube(vein, pts, 0.03, parent=g, segs=6, res=2)
    for (x, y, tx, ty, h, r) in ((-1.6, -1.3, -2.1, -1.8, 2.4, 0.45), (0.9, -1.7, 1.3, -2.3, 1.7, 0.36), (-1.8, 0.7, -2.4, 1.0, 1.5, 0.34), (-0.6, -1.85, -0.8, -2.5, 1.1, 0.26)):
        _shard(g, bg if v or h < 2 else bg2, (x, y, 0.9), (tx, ty, 0.9 + h), r)
    if not v:
        _star(g, glow('#f4f4ff', 5.0), 0.42, 0.17, 5, 0.06, loc=(0, 0, 7.55), rot=(0, 0, -math.pi / 4))
        for k in range(6):
            a = rng.uniform(0, TAU)
            ball(glow('#f0f0ff', 3.0), rng.uniform(0.03, 0.05), parent=g, loc=(0.6 * math.cos(a), 0.6 * math.sin(a), rng.uniform(6.6, 7.6)), segs=6)
    else:
        for k in range(5):
            a = k / 5 * TAU + 0.5
            _shard(g, bg, (0.8 * math.cos(a), 0.8 * math.sin(a), zt - 0.15), (1.0 * math.cos(a) + rng.uniform(-0.3, 0.3), 1.0 * math.sin(a) + rng.uniform(-0.3, 0.3), zt + rng.uniform(0.3, 0.9)),
                   rng.uniform(0.35, 0.55))
        for k in range(5):
            a = rng.uniform(math.pi * 0.9, math.pi * 1.6); d = rng.uniform(2.4, 2.9)
            _shard(g, bg, (d * math.cos(a), d * math.sin(a), 0.02), (d * math.cos(a) + rng.uniform(-0.6, 0.6), d * math.sin(a) + rng.uniform(-0.6, 0.6), rng.uniform(0.15, 0.4)), rng.uniform(0.15, 0.28), segs=4)
        _star(g, glow('#c8c8e0', 1.2), 0.38, 0.15, 5, 0.06, loc=(-1.4, -2.75, 0.06), rot=(math.pi / 2 - 0.1, 0, 0.4))


# --------------------------------------------------------------------------------------------
# Braziers (return the height of the rim, where the game's flame goes)
# --------------------------------------------------------------------------------------------
def _brazier_warrens(root, P, hot, hotter, rng):
    """A brass tripod dish crusted with wax: drips hang from the rim and three candle stubs burn on it."""
    brass = _brass(); brass2 = metal('#8a6a3a', 0.45)
    cream, ivory, honey = _wax(0), _wax(1), _wax(2); fl = glow('#ffd070', 4.0)
    for k in range(3):
        a = k / 3 * TAU + 0.5; c, s = math.cos(a), math.sin(a)
        tube(brass, [(1.0 * c, 1.0 * s, 0.14), (0.95 * c, 0.95 * s, 0.55), (0.62 * c, 0.62 * s, 1.25), (0.42 * c, 0.42 * s, 1.85)], [0.11, 0.09, 0.08, 0.09], parent=root, segs=10)
        ball(brass2, 0.17, parent=root, loc=(1.02 * c, 1.02 * s, 0.15), segs=12)
    torus(brass2, 0.72, 0.05, parent=root, loc=(0, 0, 1.0), segs=32, msegs=8)
    lathe(brass, [(0.2, 1.7), (0.6, 1.9), (0.95, 2.15), (1.15, 2.42), (1.2, 2.5), (1.1, 2.48), (1.04, 2.4), (0.0, 2.34)], segs=40, parent=root, bevel=0.02)
    torus(brass2, 1.17, 0.05, parent=root, loc=(0, 0, 2.5), segs=40, msegs=8)
    for k in range(10):
        a = rng.uniform(-2.9, -0.25); L = rng.uniform(0.25, 0.85); c, s = math.cos(a), math.sin(a)
        tube(rng.choice([cream, ivory, honey]), [(1.2 * c, 1.2 * s, 2.52), (1.25 * c, 1.25 * s, 2.42), (1.14 * c, 1.14 * s, 2.5 - L * 0.6), (1.02 * c, 1.02 * s, 2.5 - L)],
             [0.08, 0.075, 0.065, 0.1], parent=root, segs=8)
    for a, h in ((-2.4, 0.45), (-0.55, 0.3), (1.7, 0.38)):
        candle(root, ivory, fl, (1.1 * math.cos(a), 1.1 * math.sin(a), 2.47), h, 0.09, rng)
    coals(root, 0.98, 2.38, hot, hotter, rng, dark='#2a1a10')
    return 2.5


def _brazier_gloam(root, P, hot, hotter, rng):
    """Three gnarled roots twisting up into a mossy stone bowl; glowing mushrooms on the roots."""
    bark, moss = _bark(), _moss()
    st = stone('#56664e', '#44543e', 0.86, grime='#2e4e24', grime_h=2.7, grime_k=0.6)
    cap = mat('#7a3ad0', 0.45, coat=0.2, tex=0.4, ground=0); stem = mat('#d8d8b8', 0.6, tex=0.3, ground=0); gl = _glowcap()
    for k in range(3):
        a = k / 3 * TAU + 0.3
        P_ = lambda r, da, z: (r * math.cos(a + da), r * math.sin(a + da), z)
        tube(bark, [P_(1.15, -0.3, 0.08), P_(0.95, -0.1, 0.5), P_(0.55, 0.2, 1.1), P_(0.4, 0.5, 1.6), P_(0.55, 0.7, 1.95)], [0.16, 0.13, 0.11, 0.1, 0.1], parent=root, segs=10)
        spike(bark, P_(1.12, -0.3, 0.08), P_(1.45, -0.45, 0.03), 0.09, parent=root, segs=8)
        spike(bark, P_(1.1, -0.25, 0.08), P_(1.3, -0.05, 0.02), 0.07, parent=root, segs=8)
    lathe(st, [(0.3, 1.65), (0.75, 1.85), (1.05, 2.1), (1.2, 2.38), (1.18, 2.48), (1.05, 2.44), (1.0, 2.36), (0.0, 2.3)], segs=36, parent=root, deform=_lumpy(0.02))
    for k in range(7):
        a = rng.uniform(-3.0, 0.2)
        ball(moss, (0.3, 0.2, 0.1), parent=root, loc=(1.12 * math.cos(a), 1.12 * math.sin(a), 2.42), rot=(0, 0, a + math.pi / 2), segs=12)
        if k < 3: ball(moss, (0.22, 0.16, 0.2), parent=root, loc=(1.12 * math.cos(a), 1.12 * math.sin(a), 2.22), rot=(0, 0, a + math.pi / 2), segs=12)
    for (a, z, h, r) in ((-1.9, 0.55, 0.3, 0.2), (-1.6, 0.45, 0.2, 0.14), (-0.3, 0.9, 0.22, 0.15)):
        _mushroom(root, (1.0 * math.cos(a), 1.0 * math.sin(a), z), h, r, cap, stem, spot=gl, gill=gl, tilt=(0.3 * math.sin(a), -0.3 * math.cos(a)))
    coals(root, 0.98, 2.4, hot, hotter, rng, dark='#16201a')
    return 2.48


def _brazier_rime(root, P, hot, hotter, rng):
    """Clockwork: a toothed brass base like a gear lying flat, a stem with a little gear on it, a brass bowl rimmed with
    frost and hung with icicles."""
    brass = _brass(); dk = metal('#6a5634', 0.42); ice = _ice()
    lathe(dk, [(1.02, 0.0), (1.02, 0.22), (0.95, 0.3), (0.0, 0.3)], segs=40, parent=root)
    for k in range(16):
        a = k / 16 * TAU
        box(brass, (0.2, 0.16, 0.22), bevel=0.02, parent=root, loc=(1.08 * math.cos(a), 1.08 * math.sin(a), 0.11), rot=(0, 0, a))
    torus(brass, 0.62, 0.05, parent=root, loc=(0, 0, 0.31), segs=32, msegs=8)
    lathe(brass, [(0.45, 0.3), (0.3, 0.5), (0.2, 0.9), (0.18, 1.4), (0.26, 1.55), (0.22, 1.65)], segs=24, parent=root)
    _gearwheel(root, brass, 0.36, 10, 0.08, loc=(0.0, -0.22, 1.05))
    _gearwheel(root, dk, 0.24, 8, 0.07, loc=(0.42, -0.18, 1.4), rot=(0, 0.3, 0.2))
    lathe(brass, [(0.2, 1.65), (0.65, 1.88), (1.0, 2.15), (1.18, 2.42), (1.2, 2.52), (1.08, 2.48), (1.04, 2.4), (0.0, 2.34)], segs=40, parent=root, bevel=0.02)
    torus(ice, 1.18, 0.07, parent=root, loc=(0, 0, 2.5), segs=40, msegs=8)
    for k in range(11):
        a = rng.uniform(-3.0, -0.15); L = rng.uniform(0.2, 0.55)
        spike(ice, (1.13 * math.cos(a), 1.13 * math.sin(a), 2.38), (1.12 * math.cos(a), 1.12 * math.sin(a), 2.38 - L), rng.uniform(0.045, 0.07), parent=root, segs=8)
    coals(root, 0.98, 2.4, hot, hotter, rng, dark='#1a2430')
    return 2.52


def _brazier_dunes(root, P, hot, hotter, rng):
    """A square sandstone pedestal banded in lapis and gold under a flared gold bowl of blue soulfire."""
    ss, gold, lapis = _sandstone(), _gold(), _lapis()
    lathe(ss, [(0.98, 0.0), (0.98, 0.28), (0.82, 0.36), (0.62, 0.48), (0.58, 1.45), (0.74, 1.55), (0.8, 1.66)], segs=4, parent=root, rot=(0, 0, math.pi / 4),
          smooth=False, bevel=0.03)
    ring_lathe(lapis, 0.45, 1.0, 0.3, parent=root)
    for z in (0.82, 1.18): ring_lathe(gold, 0.47, z, 0.06, parent=root)
    lathe(gold, [(0.4, 1.64), (0.8, 1.85), (1.1, 2.15), (1.25, 2.45), (1.28, 2.55), (1.18, 2.52), (1.12, 2.44), (0.0, 2.38)], segs=48, parent=root)
    torus(lapis, 1.2, 0.055, parent=root, loc=(0, 0, 2.32), segs=48, msegs=8)
    for k in range(4):
        a = k / 4 * TAU + math.pi / 4
        n = node('scarab', root, (1.17 * math.cos(a), 1.17 * math.sin(a), 2.12), (0, 0, a + math.pi / 2))
        ball(lapis, (0.12, 0.08, 0.15), parent=n, segs=12)
        ball(gold, (0.06, 0.06, 0.05), parent=n, loc=(0, -0.02, 0.14), segs=8)
    coals(root, 1.02, 2.45, hot, hotter, rng, dark='#141a2a')
    return 2.55


def _brazier_maw(root, P, hot, hotter, rng):
    """Three curved ribs holding up a fleshy pod, its rim ringed with teeth."""
    ivory = _ivory(); flesh = _flesh('#c25466'); tooth = mat('#f0e6cc', 0.35, coat=0.3, tex=0.3, ground=0)
    vein = mat('#5a1a40', 0.35, coat=0.5, tex=0.3, ground=0)
    for k in range(3):
        a = k / 3 * TAU + 0.5; c, s = math.cos(a), math.sin(a)
        tube(ivory, [(1.25 * c, 1.25 * s, 0.06), (1.22 * c, 1.22 * s, 0.6), (0.88 * c, 0.88 * s, 1.3), (0.5 * c, 0.5 * s, 1.75)], [0.1, 0.12, 0.11, 0.1], parent=root, segs=10)
        ball(ivory, 0.15, parent=root, loc=(1.25 * c, 1.25 * s, 0.1), segs=12)
    lathe(flesh, [(0.3, 1.55), (0.75, 1.7), (1.08, 1.98), (1.22, 2.3), (1.15, 2.48), (1.02, 2.52), (0.9, 2.44), (0.0, 2.36)], segs=40, deform=_lumpy(0.04, 4), parent=root)
    for k in range(5):
        a = rng.uniform(-2.9, -0.2)
        tube(vein, [(0.75 * math.cos(a), 0.75 * math.sin(a), 1.72), (1.12 * math.cos(a + 0.1), 1.12 * math.sin(a + 0.1), 2.0), (1.24 * math.cos(a + 0.05), 1.24 * math.sin(a + 0.05), 2.3)],
             [0.04, 0.035, 0.025], parent=root, segs=6)
    for k in range(11):
        a = k / 11 * TAU
        spike(tooth, (1.02 * math.cos(a), 1.02 * math.sin(a), 2.44), (1.06 * math.cos(a), 1.06 * math.sin(a), 2.8), 0.085, parent=root, segs=10,
              bend=(-0.05 * math.cos(a), -0.05 * math.sin(a), 0))
    coals(root, 0.9, 2.42, hot, hotter, rng, dark='#3a0a18')
    return 2.55


def _brazier_lightless(root, P, hot, hotter, rng):
    """A slender silver stand on three thin legs, a faceted bowl of black glass rimmed in silver, white embers."""
    silver, bg, gold = _silver(), _bglass(), _gold()
    for k in range(3):
        a = k / 3 * TAU + 0.5; c, s = math.cos(a), math.sin(a)
        tube(silver, [(0.95 * c, 0.95 * s, 0.05), (0.82 * c, 0.82 * s, 0.3), (0.35 * c, 0.35 * s, 0.8), (0.16 * c, 0.16 * s, 1.3)], [0.06, 0.06, 0.05, 0.05], parent=root, segs=8)
        ball(silver, 0.09, parent=root, loc=(0.95 * c, 0.95 * s, 0.07), segs=10)
    lathe(silver, [(0.15, 0.8), (0.1, 1.2), (0.12, 1.6), (0.22, 1.76)], segs=16, parent=root)
    ball(gold, 0.15, parent=root, loc=(0, 0, 1.25), segs=14)
    lathe(bg, [(0.2, 1.74), (0.6, 1.9), (1.0, 2.15), (1.22, 2.42), (1.25, 2.52), (1.12, 2.48), (1.08, 2.4), (0.0, 2.34)], segs=9, parent=root, smooth=False, bevel=0.015)
    torus(silver, 1.22, 0.04, parent=root, loc=(0, 0, 2.52), segs=40, msegs=8)
    for k in range(7):
        a = rng.uniform(-3.0, 0.0)
        ball(glow('#f0f0ff', 3.0), 0.035, parent=root, loc=(1.12 * math.cos(a), 1.12 * math.sin(a), rng.uniform(1.95, 2.35)), segs=6)
    coals(root, 1.0, 2.4, hot, hotter, rng, dark='#0c0c12')
    return 2.52


BRAZIER2 = dict(warrens=_brazier_warrens, gloam=_brazier_gloam, rime=_brazier_rime, dunes=_brazier_dunes, maw=_brazier_maw, lightless=_brazier_lightless)


# --------------------------------------------------------------------------------------------
# Urns
# --------------------------------------------------------------------------------------------
POD = [
    # egg pod with a puckered mouth
    dict(prof=[(0.0, 0.0), (0.4, 0.0), (0.75, 0.3), (0.95, 0.8), (0.92, 1.4), (0.7, 1.9), (0.35, 2.12), (0.22, 2.18), (0.27, 2.26), (0.0, 2.22)], band=0.8),
    # a squat sac under a lid of bone
    dict(prof=[(0.0, 0.0), (0.6, 0.0), (0.95, 0.32), (1.05, 0.72), (0.98, 1.08), (0.7, 1.35), (0.55, 1.42), (0.0, 1.44)], band=0.72),
    # a polyp with a toothy mouth
    dict(prof=[(0.0, 0.0), (0.42, 0.0), (0.66, 0.5), (0.72, 1.1), (0.58, 1.6), (0.42, 1.9), (0.5, 2.1), (0.52, 2.2), (0.36, 2.14), (0.0, 2.0)], band=1.0),
]


def _vessel(root, body, u, band=None, band2=None, dark=None, segs=40, smooth=True):
    """The body of an urn from a profile dict (see URNS); returns its radius as a function of z."""
    prof = u['prof']
    lathe(body, prof, segs=segs, parent=root, smooth=smooth, bevel=0.0 if smooth else 0.01)
    side = prof[1:8]
    ra = lambda z: float(np.interp(z, [zz for _, zz in side], [r for r, _ in side]))
    zb = u['band']
    if band: torus(band, ra(zb) + 0.005, 0.045, parent=root, loc=(0, 0, zb), segs=48, msegs=8)
    if band2: torus(band2, ra(zb + 0.16) * 0.98, 0.03, parent=root, loc=(0, 0, zb + 0.16), segs=48, msegs=6)
    if u.get('handles'):
        for sg in (-1, 1):
            tube(body, [(sg * 0.36, 0, 2.05), (sg * 0.72, 0, 2.08), (sg * 0.82, 0, 1.75), (sg * 0.7, 0, 1.45)], 0.07, parent=root, segs=8)
    if u.get('lid'):
        lathe(body, [(0.62, 1.5), (0.6, 1.62), (0.45, 1.78), (0.2, 1.86), (0.0, 1.87)], segs=36, parent=root)
    elif dark:
        ball(dark, (0.28, 0.28, 0.04), parent=root, loc=(0, 0, u['prof'][-2][1] - 0.04), segs=16)
    return ra


def _urn_new(root, b, p):
    v = p.get('v', 0)
    P = PAL[b]
    rng = random.Random(40 + v + _h(b) % 13)
    dark = mat('#0e0809', 0.9, tex=0, ground=0)
    if b == 'warrens':
        # honey-glazed pots slobbered with wax; one sealed with a blob of red wax, one with a candle burning in its mouth
        body = glaze(['#a87030', '#7a4a24', '#c8b080'][v], 0.4)
        u = URNS[v]
        ra = _vessel(root, body, u, metal('#c8a468', 0.35, tex=0.3), None, dark)
        top = u['prof'][-2][1] if not u.get('lid') else 1.82
        mats = [_wax(0), _wax(1), _wax(2)]
        for k in range(6):
            a = rng.uniform(-2.9, -0.3) if k < 4 else rng.uniform(0, TAU)
            z1 = top - rng.uniform(0.4, 1.1)
            rtop = (0.42 if v != 1 else 0.6)
            pts = [(rtop * math.cos(a), rtop * math.sin(a), top + 0.02)] + [((ra(z) + 0.03) * math.cos(a), (ra(z) + 0.03) * math.sin(a), z) for z in np.linspace(min(top - 0.15, 2.0), z1, 4)]
            tube(rng.choice(mats), pts, [0.08, 0.07, 0.06, 0.06, 0.09], parent=root, segs=8)
        if v == 0: torus(mats[1], 0.42, 0.09, parent=root, loc=(0, 0, 2.27), segs=24, msegs=8)
        if v == 1:
            ball(mat('#8a2a1a', 0.35, coat=0.4, tex=0.3, ground=0), (0.3, 0.3, 0.12), parent=root, loc=(0, 0, 1.88), segs=18)
            ball(mats[1], (0.52, 0.52, 0.1), parent=root, loc=(0, 0, 1.72), segs=24)
        if v == 2:
            torus(mats[0], 0.38, 0.08, parent=root, loc=(0, 0, 2.38), segs=24, msegs=8)
            candle(root, mats[1], glow('#ffd070', 4.0), (0, 0, 2.26), 0.26, 0.14, rng)
    elif b == 'gloam':
        # green-glazed garden pots gone to moss: ivy on one, mushrooms on a lid, a bulb-flower growing out of one
        body = glaze(['#3a5a3a', '#4a3a2a', '#2e4a40'][v], 0.4)
        u = URNS[v]
        ra = _vessel(root, body, u, glaze('#6a8a5a', 0.4), None, dark)
        moss, leaf = _moss(), mat('#3e6a2a', 0.6, sheen=0.3, tex=0.4, ground=0)
        for k in range(7):
            a = rng.uniform(-3.0, 0.0); z = rng.uniform(0.08, 0.7)
            ball(moss, (rng.uniform(0.18, 0.3), 0.1, rng.uniform(0.12, 0.22)), parent=root, loc=((ra(z) + 0.02) * math.cos(a), (ra(z) + 0.02) * math.sin(a), z),
                 rot=(0, 0, a + math.pi / 2), segs=12)
        for k in range(8):
            a = k / 8 * TAU
            ball(glow(P['inlay'], 2.0), 0.04, parent=root, loc=((ra(u['band']) + 0.04) * math.cos(a), (ra(u['band']) + 0.04) * math.sin(a), u['band']), segs=6)
        if v == 0:
            pts = [((ra(z) + 0.05) * math.cos(-2.4 + z * 1.4), (ra(z) + 0.05) * math.sin(-2.4 + z * 1.4), z) for z in np.linspace(0.1, 2.0, 10)]
            tube(_bark(), pts, 0.045, parent=root, segs=6)
            for j, p_ in enumerate(pts[1:]):
                a_ = -2.4 + p_[2] * 1.4
                ball(leaf, (0.2, 0.06, 0.12), parent=root, loc=(p_[0] + 0.06 * math.cos(a_), p_[1] + 0.06 * math.sin(a_), p_[2]),
                     rot=(0.3, 0.6 if j % 2 else -0.6, a_ + math.pi / 2), segs=10)
        if v == 1:
            cap = mat('#7a3ad0', 0.45, coat=0.2, tex=0.4, ground=0); stem = mat('#d8d8b8', 0.6, tex=0.3, ground=0); gl = _glowcap()
            for (x, y, h, r) in ((0.0, 0.0, 0.18, 0.2), (-0.25, -0.2, 0.12, 0.13), (0.22, -0.18, 0.1, 0.11)):
                _mushroom(root, (x, y, 1.8 if x == 0 else 1.74), h, r, cap, stem, spot=gl, gill=gl, tilt=(0.3 * y, -0.3 * x))
        if v == 2:
            _bulbflower(root, (0, 0, 2.2), 0.72, 0.8, 1.6, _bulbm(), leaf, leaf)
    elif b == 'rime':
        # frosted porcelain in brass bands, frost on the shoulders, icicles under the band; a gear for a lid knob
        body = mat(['#8aa4bc', '#7894b0', '#9ab0c4'][v], 0.25, spec=0.5, coat=0.5, tex=0.35, ground=0.25)
        u = URNS[v]
        ra = _vessel(root, body, u, _brass(), _brass(), dark)
        ice, frost = _ice(), mat('#b8cadc', 0.75, tex=0.7, ground=0)
        zs = 1.62 if v != 1 else 1.16
        zt = (1.92, 1.36, 1.95)[v]
        jag = [rng.uniform(0.0, 0.22) for _ in range(12)]

        def ragged(x, y, z, a, i):
            if i == 0:
                t = a / TAU * 12; j = int(t) % 12; f = t - int(t)
                z -= jag[j] * (1 - f) + jag[(j + 1) % 12] * f
            return (x, y, z)
        lathe(frost, [(ra(z) + 0.018, z) for z in np.linspace(zs, zt, 6)], segs=48, parent=root, deform=ragged)
        for k in range(6):
            a = rng.uniform(-2.9, -0.2); zb = u['band'] - 0.05; L = rng.uniform(0.12, 0.3)
            spike(ice, ((ra(zb) + 0.03) * math.cos(a), (ra(zb) + 0.03) * math.sin(a), zb), ((ra(zb - L) + 0.02) * math.cos(a), (ra(zb - L) + 0.02) * math.sin(a), zb - L),
                  0.04, parent=root, segs=6)
        if v == 1: _gearwheel(root, _brass(), 0.17, 8, 0.06, loc=(0, 0, 2.02))
    elif b == 'dunes':
        # canopic jars: terracotta in gold and lapis bands; one lidded with a cat's head, one with a gold ankh on its belly
        body = glaze(['#a0582a', '#8a6a3a', '#b07a3a'][v], 0.45)
        u = URNS[v]
        ra = _vessel(root, body, u, _gold(), _lapis(), dark)
        lap = _lapis()
        torus(lap, ra(u['band'] - 0.2) + 0.005, 0.05, parent=root, loc=(0, 0, u['band'] - 0.2), segs=48, msegs=8)
        if v == 1:
            hd = mat('#c8a870', 0.5, tex=0.4, ground=0)
            ball(hd, (0.34, 0.32, 0.3), parent=root, loc=(0, 0, 1.98), segs=20)
            for sx in (-1, 1):
                spike(hd, (sx * 0.2, 0.05, 2.15), (sx * 0.27, 0.05, 2.42), 0.1, parent=root, segs=6)
                ball(lap, (0.07, 0.04, 0.05), parent=root, loc=(sx * 0.12, -0.28, 2.02), segs=8)
            ball(_gold(), (0.36, 0.3, 0.06), parent=root, loc=(0, 0.02, 1.86), segs=20)
        if v == 2:
            n = node('ankh', root, (0, -ra(0.75) - 0.03, 0.75), (-0.1, 0, 0))
            limb(_gold(), (0, 0, -0.4), (0, 0, 0.08), 0.06, 0.05, parent=n, segs=6)
            limb(_gold(), (-0.22, 0, 0.08), (0.22, 0, 0.08), 0.05, parent=n, segs=6)
            torus(_gold(), 0.12, 0.05, parent=n, loc=(0, 0, 0.25), rot=(math.pi / 2, 0, 0), segs=16, msegs=6)
    elif b == 'maw':
        # fleshy pods ringed with bone, veined; one lidded with bone, one with a toothy mouth
        body = _flesh(['#c85a6a', '#a84058', '#d87080'][v])
        u = POD[v]
        ra = _vessel(root, body, u, _ivory(), None, mat('#2a0610', 0.6, tex=0, ground=0))
        vein = mat('#5a1a40', 0.35, coat=0.5, tex=0.3, ground=0)
        top = u['prof'][-3][1]
        for k in range(5):
            a = rng.uniform(-3.0, 0.0)
            pts = [((ra(z) + 0.02) * math.cos(a + 0.15 * math.sin(z * 4)), (ra(z) + 0.02) * math.sin(a + 0.15 * math.sin(z * 4)), z) for z in np.linspace(0.15, top - 0.2, 6)]
            tube(vein, pts, 0.03, parent=root, segs=6)
        if v == 1:
            lathe(_ivory(), [(0.6, 1.4), (0.62, 1.48), (0.5, 1.62), (0.25, 1.72), (0.0, 1.74)], segs=32, parent=root)
            ball(_ivory(), 0.1, parent=root, loc=(0, 0, 1.78), segs=10)
        if v == 2:
            for k in range(9):
                a = k / 9 * TAU
                spike(mat('#f0e6cc', 0.35, coat=0.3, tex=0.3, ground=0), (0.46 * math.cos(a), 0.46 * math.sin(a), 2.16), (0.36 * math.cos(a), 0.36 * math.sin(a), 2.36), 0.06, parent=root, segs=8)
    else:
        # vessels of faceted black glass in silver bands, flecked with starlight; a silver star for a lid knob
        body = mat('#18181f', 0.3, spec=0.35, coat=0.1, tex=0.15, ground=0.1)
        u = URNS[v]
        ra = _vessel(root, body, u, _silver(), _silver(), dark, segs=12)
        for k in range(10):
            a = rng.uniform(-3.0, 0.0); z = rng.uniform(0.2, 1.9 if v != 1 else 1.3)
            ball(glow('#f0f0ff', 2.5), 0.03, parent=root, loc=((ra(z) + 0.01) * math.cos(a), (ra(z) + 0.01) * math.sin(a), z), segs=6)
        for k in range(5):
            a = -math.pi / 2 + (k - 2) * 0.42
            ball(_gold(), 0.045, parent=root, loc=((ra(u['band'] - 0.2) + 0.02) * math.cos(a), (ra(u['band'] - 0.2) + 0.02) * math.sin(a), u['band'] - 0.2), segs=8)
        if v == 1: _star(root, _silver(), 0.2, 0.08, 5, 0.05, loc=(0, 0, 2.06))


URN2 = {b_: _urn_new for b_ in ('warrens', 'gloam', 'rime', 'dunes', 'maw', 'lightless')}


# --------------------------------------------------------------------------------------------
# Wall columns (origin = centre of the back edge on the floor, facing -Y)
# --------------------------------------------------------------------------------------------
def _stack(g, mats, rng, z0, z1, w=(1.56, 1.7), d=0.9, lump=0.04):
    z = z0; k = 0
    while z < z1 - 0.05:
        hgt = min(0.86 + 0.08 * math.sin(k * 2.3), z1 - z)
        rock(mats[k % len(mats)], (w[k % 2], d, hgt - 0.06), lump=lump, bevel=0.12, parent=g, loc=(0, -d / 2, z + hgt / 2))
        z += hgt; k += 1


def _column_warrens(g, P, H):
    """Sooty stone with a ledge of candles near the top; their wax has run down the column in thick drips."""
    rng = random.Random(301)
    st = stone('#4e4032', '#3c3026', 0.88, soot='#1a120c', soot_z=6.0); st2 = stone('#5e4c3a', '#4a3c2e', 0.86, soot='#1a120c', soot_z=7.0)
    cream, ivory, honey = _wax(0), _wax(1), _wax(2); fl = glow('#ffd070', 4.0)
    _blk(g, st, 2.2, 1.18, 0, 0.55, bevel=0.12); _blk(g, st2, 1.95, 1.04, 0.55, 1.05)
    _stack(g, [st2, st, st2], rng, 1.05, 7.7)
    _blk(g, st, 2.15, 1.3, 7.7, 8.05, bevel=0.1)
    _stack(g, [st, st2], rng, 8.05, 10.45)
    _blk(g, st, 1.95, 1.04, 10.45, 10.85); _blk(g, st, 2.25, 1.2, 10.85, H, bevel=0.14)
    ball(ivory, (0.95, 0.5, 0.12), parent=g, loc=(0, -0.72, 8.08), segs=24)
    for x, h in ((-0.6, 0.75), (-0.05, 1.05), (0.55, 0.55)):
        candle(g, ivory, fl, (x, -0.85, 8.08), h, 0.13, rng)
    for k in range(8):                       # wax hanging off the front of the ledge
        x = -0.9 + k * 0.26 + rng.uniform(-0.06, 0.06); L = rng.uniform(0.15, 0.55)
        tube(rng.choice([cream, ivory, honey]), [(x, -1.0, 8.08), (x, -1.33, 8.02), (x, -1.34, 7.8), (x, -1.33, 7.75 - L)], [0.09, 0.09, 0.08, 0.1], parent=g, segs=10)
    for k in range(5):                       # and running down the column below it
        x = rng.uniform(-0.65, 0.65); L = rng.uniform(1.0, 4.5)
        tube(rng.choice([cream, ivory, honey]), [(x, -0.9, 7.68), (x, -0.97, 7.6)] + [(x + 0.03 * math.sin(j * 1.7), -0.95, 7.6 - L * j / 4) for j in range(1, 5)],
             [0.09, 0.09, 0.08, 0.08, 0.075, 0.12], parent=g, segs=10)
    ball(honey, (0.5, 0.32, 0.06), parent=g, loc=(0.25, -1.1, 0.02), segs=20)


def _column_gloam(g, P, H):
    """A mossy pilaster with a little trellis on its face, a vine climbing it with leaves and two lantern bulbs."""
    rng = random.Random(302)
    st = stone('#4a5a44', '#3a4a38', 0.86, grime='#2e4e24', grime_h=2.2, grime_k=0.85, cavity=0.6)
    st2 = stone('#56664e', '#44543e', 0.86, grime='#2e4e24', grime_h=1.6, grime_k=0.8, cavity=0.6)
    moss, bark, leaf = _moss(), _bark(), mat('#3e6a2a', 0.6, sheen=0.3, tex=0.4, ground=0)
    wood = stone('#5a4a36', '#4a3c2a', 0.9, scale=4.0, streak=True, grime='#3a5a2a', grime_h=3.0, grime_k=0.5)
    _blk(g, st, 2.2, 1.18, 0, 0.6, bevel=0.14); _blk(g, st2, 1.95, 1.04, 0.6, 1.05)
    _stack(g, [st2, st], rng, 1.05, 10.45)
    _blk(g, st2, 1.95, 1.04, 10.45, 10.85); _blk(g, st, 2.25, 1.2, 10.85, H, bevel=0.14)
    y = -0.98; x0, x1, z0, z1 = -0.62, 0.62, 2.2, 8.6
    for (a, b_) in (((x0, z0), (x0, z1)), ((x1, z0), (x1, z1)), ((x0, z0), (x1, z0)), ((x0, z1), (x1, z1))):
        limb(wood, (a[0], y, a[1]), (b_[0], y, b_[1]), 0.06, parent=g, segs=6)
    sp = 0.62
    for k in range(-1, 12):
        for sg in (-1, 1):
            za = z0 + k * sp
            xa, xb = (x0, x1) if sg > 0 else (x1, x0)
            pa, pb = (xa, za), (xb, za + (x1 - x0))
            # clip the diagonal to the frame
            t0, t1 = max(0.0, (z0 - pa[1]) / (pb[1] - pa[1])), min(1.0, (z1 - pa[1]) / (pb[1] - pa[1]))
            if t1 <= t0: continue
            p0 = (pa[0] + (pb[0] - pa[0]) * t0, pa[1] + (pb[1] - pa[1]) * t0); p1 = (pa[0] + (pb[0] - pa[0]) * t1, pa[1] + (pb[1] - pa[1]) * t1)
            limb(wood, (p0[0], y + 0.03 * sg, p0[1]), (p1[0], y + 0.03 * sg, p1[1]), 0.04, parent=g, segs=6)
    pts = [(0.4 * math.sin(z * 1.3), -1.06, z) for z in np.linspace(0.6, 9.4, 16)]
    tube(bark, pts, list(np.linspace(0.07, 0.04, 16)), parent=g, segs=8)
    for j, p_ in enumerate(pts[1:]):
        sg = 1 if j % 2 else -1
        n = node('leaf', g, p_, (0, 0, 0))
        plate(leaf, [(0, 0), (sg * 0.12, 0.08), (sg * 0.3, 0.1), (sg * 0.42, 0.0), (sg * 0.26, -0.06), (sg * 0.1, -0.04)], 0.03, parent=n, rot=(-0.2, 0, 0))
    bulb = _bulbm()
    for zb in (5.4, 8.0):
        x_ = 0.4 * math.sin(zb * 1.3)
        tube(bark, [(x_, -1.06, zb), (x_ + 0.25, -1.2, zb - 0.1), (x_ + 0.3, -1.25, zb - 0.35)], 0.03, parent=g, segs=6)
        ball(bulb, (0.15, 0.15, 0.19), parent=g, loc=(x_ + 0.3, -1.25, zb - 0.55), segs=14)
    for (x, z) in ((-0.6, 1.08), (0.5, 1.08), (0.0, 10.9)):
        ball(moss, (0.6, 0.45, 0.12), parent=g, loc=(x, -0.75, z), segs=16)
    gl = _glowcap()
    for (x, z) in ((0.85, 4.2), (0.82, 4.5), (-0.84, 6.9)):
        n = node('shelf', g, (x, -0.55, z), (0, 0, -math.pi / 2 if x < 0 else math.pi / 2))
        ball(mat('#5a7a3a', 0.6, tex=0.4, ground=0), (0.26, 0.2, 0.07), parent=n, loc=(0, -0.08, 0), segs=14)
        ball(gl, (0.22, 0.16, 0.03), parent=n, loc=(0, -0.1, -0.05), segs=14)


def _column_rime(g, P, H):
    """Frosted blue ashlar in brass bands, a clock near the top, two gears turning lower down, icicles under the bands."""
    rng = random.Random(303)
    fst = _frost_stone(8.5); fst2 = stone('#62748a', '#506276', 0.45, scale=1.2, cavity=0.55, soot='#d4e4f2', soot_z=9.5, coat=0.2, grime='#c8d8e8', grime_h=1.5, grime_k=0.5)
    brass, ice = _brass(), _ice()
    _blk(g, fst, 2.2, 1.18, 0, 0.55, bevel=0.1); box(brass, (2.05, 1.1, 0.12), bevel=0.02, parent=g, loc=(0, -0.55, 0.6)); _blk(g, fst2, 1.95, 1.02, 0.66, 1.1, bevel=0.08)
    s = box(fst2, (1.6, 0.84, 9.2), bevel=0.06, smooth=True, parent=g, loc=(0, -0.42, 1.1 + 4.6))
    for z in (2.6, 4.3, 6.0, 7.7, 9.4):
        cut(s, box(None, (1.8, 0.1, 0.06), parent=g, loc=(0, -0.84, z)))
    for z in (1.25, 5.2, 10.15):
        box(brass, (1.74, 0.92, 0.14), bevel=0.02, parent=g, loc=(0, -0.46, z))
        for k in range(6):
            x = -0.75 + k * 0.3 + rng.uniform(-0.05, 0.05)
            spike(ice, (x, -0.93, z - 0.06), (x, -0.93, z - rng.uniform(0.2, 0.55)), 0.05, parent=g, segs=8)
    _clock(g, (0, -0.9, 8.0), (0, 0, 0), 0.62, brass, mat('#d8e6f0', 0.25, coat=0.4, tex=0.2, ground=0), _ink('#1a2432'), _gold())
    _gearwheel(g, brass, 0.48, 11, 0.12, loc=(-0.18, -0.9, 3.4))
    _gearwheel(g, metal('#8a7048', 0.4), 0.3, 8, 0.1, loc=(0.42, -0.92, 3.85), rot=(0, 0.2, 0))
    _blk(g, fst2, 1.95, 1.02, 10.3, 10.75, bevel=0.08); box(brass, (2.15, 1.12, 0.12), bevel=0.02, parent=g, loc=(0, -0.56, 10.8))
    _blk(g, fst, 2.3, 1.22, 10.86, H, bevel=0.1)
    for k in range(8):
        x = -1.05 + k * 0.3
        spike(ice, (x, -1.2, 10.84), (x, -1.2, 10.84 - rng.uniform(0.25, 0.7)), 0.06, parent=g, segs=8)


def _column_dunes(g, P, H):
    """A sandstone pilaster with a column of glyphs burning with blue soulfire, a lapis-and-gold capital, sand at its foot."""
    rng = random.Random(304)
    ss, ss2, sand, gold, lapis = _sandstone(), stone('#a88a64', '#927454', 0.88, scale=1.4, cavity=0.55), _sand(), _gold(), _lapis()
    _blk(g, ss, 2.2, 1.18, 0, 0.55, bevel=0.1); box(gold, (2.05, 1.08, 0.1), bevel=0.02, parent=g, loc=(0, -0.54, 0.6)); _blk(g, ss2, 1.95, 1.02, 0.65, 1.1, bevel=0.08)
    s = box(ss2, (1.6, 0.82, 8.6), bevel=0.06, smooth=True, parent=g, loc=(0, -0.41, 1.1 + 4.3))
    cut(s, box(None, (0.9, 0.12, 6.6), parent=g, loc=(0, -0.84, 5.2)))
    soul = glow(P['vein'], 4.0); soul2 = glow(P['vein'], 2.0)
    for j, z in enumerate((2.6, 3.8, 5.0, 6.2, 7.4)):
        rune(g, soul if j % 2 == 0 else soul2, (0, -0.8, z), s=0.36, kind=j, r=0.1)
    for z, m_, h in ((9.7, lapis, 0.22), (9.95, gold, 0.1), (10.15, lapis, 0.22), (10.38, gold, 0.12)):
        box(m_, (1.75 + (z - 9.7) * 0.4, 0.92 + (z - 9.7) * 0.2, h), bevel=0.02, parent=g, loc=(0, -(0.92 + (z - 9.7) * 0.2) / 2, z))
    _blk(g, ss, 2.1, 1.14, 10.45, 10.85, bevel=0.08); box(gold, (2.2, 1.16, 0.1), bevel=0.02, parent=g, loc=(0, -0.58, 10.9)); _blk(g, ss, 2.3, 1.22, 10.95, H, bevel=0.1)
    ball(sand, (0.9, 0.5, 0.3), parent=g, loc=(0.3, -1.1, 0.0), segs=24)
    ball(sand, (0.5, 0.35, 0.2), parent=g, loc=(-0.6, -1.15, 0.0), segs=20)


def _column_maw(g, P, H):
    """A column of flesh folded like a gullet, a great rib curving up its face, veins over it, a vertebra for a capital,
    teeth along its foot and a few glowing polyps."""
    rng = random.Random(305)
    flesh, flesh2 = _flesh('#b84a5c'), _flesh('#94344a')
    ivory = stone('#e6d6b4', '#d4c09a', 0.45, scale=1.2, coat=0.2, cavity=0.6, grime='#8a4a40', grime_h=1.2, grime_k=0.5)
    vein = mat('#5a1a40', 0.35, coat=0.5, tex=0.3, ground=0); tooth = mat('#f0e6cc', 0.35, coat=0.3, tex=0.3, ground=0)
    rz = lambda z: 0.86 + 0.09 * math.sin(z * 2.4 + 0.6) + 0.03 * math.sin(z * 5.3)
    zs = list(np.linspace(0.0, 10.6, 44))
    body = lathe(flesh2, [(rz(z), z) for z in zs], segs=36, parent=g, deform=_lumpy(0.035, 4))
    cut(body, box(None, (4, 2, 30), parent=g, loc=(0, 1.0, 5)))
    for k in range(9):                          # veins over the folds
        a = rng.uniform(-math.pi + 0.35, -0.35); z0 = rng.uniform(0.8, 8.8); ln = rng.uniform(1.2, 2.4)
        pts = [((rz(z) + 0.025) * math.cos(a + 0.18 * math.sin(z * 2.1 + k)), (rz(z) + 0.025) * math.sin(a + 0.18 * math.sin(z * 2.1 + k)), z) for z in np.linspace(z0, z0 + ln, 6)]
        tube(vein, pts, [0.05, 0.045, 0.04, 0.035, 0.03, 0.02], parent=g, segs=6)
    rib = [(0.3, -0.55, 0.3), (0.32, -1.05, 1.6), (0.22, -1.32, 3.6), (0.1, -1.36, 6.0), (0.05, -1.24, 8.2), (0.08, -0.95, 10.2)]
    tube(ivory, rib, [0.36, 0.33, 0.3, 0.29, 0.31, 0.36], parent=g, segs=16)
    rock(ivory, (2.0, 1.1, 0.5), lump=0.06, bevel=0.18, parent=g, loc=(0, -0.55, 10.6))
    rock(ivory, (1.5, 0.95, 0.4), lump=0.05, bevel=0.14, parent=g, loc=(0, -0.5, 11.0))
    rock(ivory, (2.3, 1.22, 0.45), lump=0.06, bevel=0.16, parent=g, loc=(0, -0.61, H - 0.23))
    for sx in (-1, 1):
        spike(ivory, (sx * 0.85, -0.7, 10.75), (sx * 1.25, -0.95, 10.25), 0.16, parent=g, segs=8)
    gum = lathe(flesh, [(1.15, 0.0), (1.1, 0.25), (0.9, 0.55), (0.7, 0.7)], segs=32, parent=g, loc=(0, -0.3, 0), squash=(1.0, 0.85), deform=_lumpy(0.06, 5))
    cut(gum, box(None, (4, 2, 4), parent=g, loc=(0, 1.0, 1)))
    for k in range(5):
        a = math.pi * (1.15 + k * 0.17)
        x, y = 0.95 * math.cos(a), -0.3 + 0.8 * math.sin(a)
        spike(tooth, (x, y, 0.4), (x * 1.1, y - 0.05, 0.95 + 0.2 * (k % 2)), 0.12, parent=g, segs=10)
    pol = glow(P['inlay'], 2.4, base='#ff8aa0')
    for (a, z) in ((-2.5, 4.6), (-0.6, 7.2), (-2.2, 8.4)):
        r_ = rz(z)
        limb(flesh, (r_ * 0.9 * math.cos(a), r_ * 0.9 * math.sin(a), z), ((r_ + 0.2) * math.cos(a), (r_ + 0.2) * math.sin(a), z + 0.08), 0.09, 0.07, parent=g, segs=10)
        ball(pol, 0.08, parent=g, loc=((r_ + 0.24) * math.cos(a), (r_ + 0.24) * math.sin(a), z + 0.1), segs=10)


def _column_lightless(g, P, H):
    """Black glass ashlar banded in silver, a vein of starlight running up its face, a white star near the top."""
    rng = random.Random(306)
    bg = _bglass(); bg2 = mat('#22222c', 0.1, spec=0.7, coat=0.8, tex=0.3, ground=0.1)
    silver, gold = _silver(), _gold(); vein = glow('#d8d8ff', 2.4)
    _blk(g, bg2, 2.25, 1.2, 0, 0.55, bevel=0.06); box(silver, (2.05, 1.08, 0.08), bevel=0.02, parent=g, loc=(0, -0.54, 0.59)); _blk(g, bg, 1.95, 1.02, 0.63, 1.1, bevel=0.05)
    z = 1.1; k = 0
    while z < 10.3:
        hgt = min(rng.uniform(1.3, 1.9), 10.35 - z)
        rock(bg if k % 2 else bg2, (1.62, 0.86, hgt - 0.05), lump=0.0, bevel=0.05, cuts=1, parent=g, loc=(0, -0.43, z + hgt / 2), rot=(rng.uniform(-0.02, 0.02), 0, 0))
        z += hgt; k += 1
    pts = [(0.25 * math.sin(i * 1.7) + 0.1 * math.sin(i * 4.1), -0.87, 1.4 + i * 0.6) for i in range(14)]
    tube(vein, pts, 0.03, parent=g, segs=6, res=2)
    for i in (3, 7, 10):
        p_ = pts[i]
        tube(vein, [p_, (p_[0] + 0.35 * (1 if i % 2 else -1), -0.87, p_[2] + 0.4), (p_[0] + 0.5 * (1 if i % 2 else -1), -0.87, p_[2] + 0.55)], 0.02, parent=g, segs=6, res=2)
    _star(g, glow('#f4f4ff', 5.0), 0.38, 0.15, 5, 0.06, loc=(0, -0.92, 9.35))
    torus(gold, 0.5, 0.035, parent=g, loc=(0, -0.9, 9.35), rot=(math.pi / 2, 0, 0), segs=36, msegs=6)
    box(silver, (2.0, 1.06, 0.08), bevel=0.02, parent=g, loc=(0, -0.53, 10.4))
    _blk(g, bg, 1.95, 1.02, 10.44, 10.85, bevel=0.05); _blk(g, bg2, 2.3, 1.22, 10.85, H, bevel=0.06)
    for k in range(6):
        ball(glow('#f0f0ff', 3.0), 0.03, parent=g, loc=(rng.uniform(-0.7, 0.7), -0.88, rng.uniform(1.5, 10.0)), segs=6)


COLUMN2 = dict(warrens=_column_warrens, gloam=_column_gloam, rime=_column_rime, dunes=_column_dunes, maw=_column_maw, lightless=_column_lightless)


# --------------------------------------------------------------------------------------------
# Floor clutter
# --------------------------------------------------------------------------------------------
def _puddle(root, material, rx, ry, loc=(0, 0, 0), h=0.05, yaw=0.0, segs=28, k=0.12):
    """A flat, lobed puddle (wax, bile, shadow, sand) lying on the floor."""
    return lathe(material, [(rx * 1.0, 0.0), (rx * 0.97, h * 0.6), (rx * 0.85, h), (0.0, h * 1.05)], segs=segs, parent=root, loc=loc, rot=(0, 0, yaw),
                 squash=(1.0, ry / rx), deform=lambda x, y, z, a, i: (x * (1 + k * math.sin(a * 3 + 1.0) + k * 0.6 * math.sin(a * 5)),
                                                                      y * (1 + k * math.sin(a * 3 + 1.0) + k * 0.6 * math.sin(a * 5)), z))


def _decor_warrens(root, k, rng, P):
    cream, ivory, honey = _wax(0), _wax(1), _wax(2); fl = glow('#ffd070', 4.0)
    st = stone('#5e4c3a', '#4a3c2e', 0.86, soot='#1a120c', soot_z=0.4); st2 = stone('#4e4032', '#3c3026', 0.88)
    if k == 0:                                   # a cluster of candle stubs in a puddle of their own wax
        _puddle(root, cream, 1.35, 1.0, h=0.08, yaw=0.3)
        for i in range(8):
            a = rng.uniform(0, TAU); d = 0.85 * math.sqrt(rng.uniform(0.0, 1))
            candle(root, rng.choice([cream, ivory, ivory]), fl, (d * math.cos(a) * 1.2, d * math.sin(a), 0.06), rng.uniform(0.25, 1.0), rng.uniform(0.1, 0.16), rng)
    elif k == 1:                                 # a great candle fallen and snapped in two, its stub still upright
        n = node('candle', root, (0.15, 0.1, 0.42), (0, math.pi / 2, 0.5))
        lathe(ivory, [(0.38, -1.35), (0.42, -1.2), (0.42, 0.25), (0.38, 0.32)], segs=24, parent=n, deform=_lumpy(0.03, 4))
        n2 = node('candle2', root, (-1.15, -0.55, 0.36), (0.25, math.pi / 2 - 0.12, 0.85))
        lathe(ivory, [(0.36, -0.25), (0.4, -0.18), (0.4, 0.4), (0.33, 0.48), (0.05, 0.5)], segs=24, parent=n2, deform=_lumpy(0.03, 4))
        limb(_ink(), (-1.12, -0.55, 0.38), (-1.38, -0.9, 0.42), 0.02, parent=root, segs=6)
        lathe(cream, [(0.45, 0.0), (0.42, 0.55), (0.36, 0.62), (0.08, 0.58)], segs=24, parent=root, loc=(1.15, 0.45, 0), deform=_lumpy(0.04, 3))
        _puddle(root, honey, 0.9, 0.7, loc=(0.9, 0.4, 0), h=0.06)
        for j in range(4):
            a = rng.uniform(0, TAU)
            tube(cream, [(1.15 + 0.4 * math.cos(a), 0.45 + 0.4 * math.sin(a), 0.56), (1.15 + 0.46 * math.cos(a), 0.45 + 0.46 * math.sin(a), 0.4),
                         (1.15 + 0.47 * math.cos(a), 0.45 + 0.47 * math.sin(a), rng.uniform(0.08, 0.25))], [0.07, 0.07, 0.1], parent=root, segs=8)
    elif k == 2:                                 # sooty rubble slobbered with wax
        rock(st, (1.4, 1.1, 0.6), lump=0.07, bevel=0.15, parent=root, loc=(-0.2, 0.15, 0.26), rot=(0.1, -0.15, 0.4))
        rock(st2, (1.0, 0.8, 0.55), lump=0.06, bevel=0.12, parent=root, loc=(0.75, -0.3, 0.27), rot=(0.3, 0.2, -0.3))
        rubble(root, st, rng, 6, 1.5, 0.18, 0.4)
        ball(cream, (0.6, 0.45, 0.1), parent=root, loc=(-0.25, 0.15, 0.6), rot=(0.1, -0.15, 0.4), segs=18)
        for j in range(5):
            x = rng.uniform(-0.7, 0.2); y = rng.uniform(-0.25, 0.5)
            tube(rng.choice([cream, honey]), [(x, y - 0.2, 0.58), (x - 0.05, y - 0.58, 0.45), (x - 0.05, y - 0.7, 0.05)], [0.07, 0.07, 0.11], parent=root, segs=8)
        candle(root, ivory, fl, (-0.3, 0.2, 0.62), 0.5, 0.12, rng)
        candle(root, ivory, fl, (0.8, -0.3, 0.55), 0.3, 0.1, rng)
    elif k == 3:                                 # a tall brass candlestick knocked over, and a snuffer
        brass = _brass()
        n = node('stick', root, (-0.2, 0.0, 0.0), (0, math.pi / 2 - 0.08, 0.35))
        lathe(brass, [(0.55, -1.2), (0.5, -1.1), (0.15, -0.95), (0.1, -0.3), (0.16, -0.25), (0.1, -0.2), (0.12, 0.7), (0.3, 0.8), (0.32, 0.88)], segs=28, parent=n,
              loc=(-0.48, 0, 0))
        lathe(ivory, [(0.14, 0.88), (0.13, 1.3), (0.1, 1.34)], segs=14, parent=n, loc=(-0.48, 0, 0))
        _puddle(root, cream, 0.5, 0.35, loc=(0.75, 0.38, 0), h=0.05)
        sn = node('snuffer', root, (0.6, -0.7, 0.06), (0, math.pi / 2, -0.6))
        limb(brass, (0, 0, -0.6), (0, 0, 0.6), 0.035, parent=sn, segs=6)
        lathe(brass, [(0.0, 0.55), (0.16, 0.62), (0.12, 0.9), (0.0, 0.95)], segs=16, parent=sn)
        candle(root, ivory, fl, (-1.1, 0.7, 0.0), 0.4, 0.1, rng)
    elif k == 4:                                 # a mound of melted wax with candles burning in it
        lathe(cream, [(1.3, 0.0), (1.2, 0.18), (0.95, 0.45), (0.6, 0.68), (0.25, 0.78), (0.0, 0.8)], segs=36, parent=root, deform=_lumpy(0.08, 3))
        lathe(honey, [(0.75, 0.6), (0.55, 0.85), (0.25, 1.05), (0.0, 1.1)], segs=28, parent=root, loc=(0.15, 0.1, 0), deform=_lumpy(0.07, 4))
        for (x, y, z, h) in ((0.15, 0.1, 1.05, 0.7), (-0.5, -0.3, 0.6, 0.45), (0.6, -0.45, 0.45, 0.35), (-0.3, 0.6, 0.6, 0.55), (0.75, 0.45, 0.5, 0.3)):
            candle(root, ivory, fl, (x, y, z), h, 0.12, rng)
        _drips_on(root, [cream, honey], rng, 6, lambda z: 1.2 - z * 0.9, 0.7, 0.05, 0.6, angles=[-2.4, -1.9, -1.4, -1.0, -0.5, -2.9])
    else:                                        # a skull used as a candle holder
        skull(root, mat('#d8c8a8', 0.55, tex=0.4, ground=0.15), (0, 0, 0.0), rot=(0, 0, 0.2), s=1.3)
        ball(cream, (0.32, 0.32, 0.08), parent=root, loc=(0.02, 0.03, 0.82), segs=18)
        candle(root, ivory, fl, (0.02, 0.03, 0.82), 0.6, 0.13, rng)
        for a in (-2.2, -1.5, -0.9, 0.4):
            tube(cream, [(0.3 * math.cos(a), 0.36 * math.sin(a), 0.82), (0.42 * math.cos(a), 0.48 * math.sin(a), 0.6), (0.44 * math.cos(a), 0.5 * math.sin(a), 0.3)],
                 [0.06, 0.06, 0.09], parent=root, segs=8)
        _puddle(root, cream, 0.9, 0.7, loc=(0.1, 0.05, 0), h=0.05)
        for (x, y, h) in ((-0.95, -0.4, 0.35), (0.9, -0.3, 0.5), (0.7, 0.6, 0.25)):
            candle(root, ivory, fl, (x, y, 0.0), h, 0.1, rng)


def _decor_gloam(root, k, rng, P):
    cap = mat('#7a3ad0', 0.45, coat=0.2, tex=0.4, ground=0); cap2 = mat('#3a6a2a', 0.5, coat=0.2, tex=0.4, ground=0)
    stem = mat('#d8d8b8', 0.6, tex=0.3, ground=0); gl = _glowcap()
    moss, bark = _moss(), _bark(); leaf = mat('#3e6a2a', 0.6, sheen=0.3, tex=0.4, ground=0)
    st = stone('#56664e', '#44543e', 0.86, grime='#2e4e24', grime_h=0.5, grime_k=0.8); st2 = stone('#4a5a44', '#3a4a38', 0.86, grime='#2e4e24', grime_h=0.4)
    if k == 0:                                   # a cluster of glowing mushrooms
        ball(moss, (1.1, 0.9, 0.12), parent=root, segs=24)
        for (x, y, h, r, c) in ((0.0, 0.1, 1.1, 0.55, cap), (-0.6, -0.3, 0.7, 0.38, cap), (0.55, -0.35, 0.55, 0.3, cap2), (0.3, 0.55, 0.45, 0.26, cap),
                                (-0.45, 0.5, 0.35, 0.2, cap2), (0.85, 0.2, 0.3, 0.18, cap)):
            _mushroom(root, (x, y, 0.05), h, r, c, stem, spot=gl, gill=gl, tilt=(0.25 * y, -0.25 * x))
    elif k == 1:                                 # lantern bulb-flowers in a bed of moss
        ball(moss, (1.2, 0.95, 0.14), parent=root, segs=24)
        for (x, y, h, s, c) in ((0.0, 0.0, 1.5, 1.2, 1.0), (-0.65, -0.25, 1.0, 0.9, -1.0), (0.6, -0.3, 0.8, 0.8, 1.0), (0.3, 0.55, 1.1, 0.85, -1.0)):
            _bulbflower(root, (x, y, 0.08), h, s, c, _bulbm(), leaf, leaf)
    elif k == 2:                                 # mossy rubble with roots through it
        rock(st, (1.4, 1.1, 0.6), lump=0.07, bevel=0.15, parent=root, loc=(-0.2, 0.15, 0.26), rot=(0.1, -0.15, 0.4))
        rock(st2, (1.0, 0.8, 0.55), lump=0.06, bevel=0.12, parent=root, loc=(0.75, -0.3, 0.27), rot=(0.3, 0.2, -0.3))
        rubble(root, st, rng, 6, 1.5, 0.18, 0.4)
        ball(moss, (0.7, 0.55, 0.12), parent=root, loc=(-0.2, 0.15, 0.58), rot=(0.1, -0.15, 0.4), segs=18)
        ball(moss, (0.45, 0.4, 0.1), parent=root, loc=(0.75, -0.3, 0.55), segs=16)
        for pts in (((-1.7, 0.6, 0.0), (-1.0, 0.3, 0.25), (-0.2, -0.2, 0.62), (0.6, -0.5, 0.58), (1.5, -0.9, 0.05)),
                    ((-1.5, -0.8, 0.0), (-0.8, -0.5, 0.3), (-0.3, 0.3, 0.6), (0.3, 0.9, 0.2), (0.6, 1.4, 0.0))):
            tube(bark, pts, [0.1, 0.12, 0.13, 0.11, 0.07], parent=root, segs=10)
        _mushroom(root, (0.95, -0.15, 0.5), 0.3, 0.2, cap, stem, spot=gl, gill=gl)
    elif k == 3:                                 # a fallen trellis panel overgrown with vine
        wood = stone('#5a4a36', '#4a3c2a', 0.9, scale=4.0, streak=True)
        n = node('trellis', root, (0, 0, 0.1), (0.12, 0.0, 0.4))
        for x in (-1.3, 1.3): limb(wood, (x, -1.0, 0), (x, 1.0, 0), 0.07, parent=n, segs=6)
        for y in (-1.0, 1.0): limb(wood, (-1.3, y, 0), (1.3, y, 0), 0.07, parent=n, segs=6)
        for i in range(-2, 3):
            x0 = i * 0.55
            limb(wood, (max(-1.3, x0 - 1.0), -1.0 + max(0, -1.3 - (x0 - 1.0)), 0.04), (min(1.3, x0 + 1.0), 1.0 - max(0, (x0 + 1.0) - 1.3), 0.04), 0.045, parent=n, segs=6)
            limb(wood, (max(-1.3, x0 - 1.0), 1.0 - max(0, -1.3 - (x0 - 1.0)), 0.07), (min(1.3, x0 + 1.0), -1.0 + max(0, (x0 + 1.0) - 1.3), 0.07), 0.045, parent=n, segs=6)
        pts = [(-1.6 + t * 3.2, 0.4 * math.sin(t * 6.0), 0.18 + 0.05 * math.sin(t * 9)) for t in np.linspace(0, 1, 12)]
        tube(bark, pts, 0.05, parent=n, segs=8)
        for j, p_ in enumerate(pts[1:-1]):
            sg = 1 if j % 2 else -1
            ln = node('leaf', n, p_, (math.pi / 2 - 0.2, 0, sg * 0.6 + j))
            plate(leaf, [(0, 0), (0.1, 0.06), (0.28, 0.08), (0.4, 0.0), (0.26, -0.05), (0.1, -0.04)], 0.03, parent=ln)
        ball(_bulbm(), (0.16, 0.16, 0.18), parent=n, loc=(0.6, -0.25, 0.3), segs=14)
    elif k == 4:                                 # a knot of great roots breaking the floor
        rock(st2, (2.2, 1.8, 0.25), lump=0.08, bevel=0.12, parent=root, loc=(0, 0, 0.06), rot=(0, 0, 0.3))
        for i in range(4):
            a = i / 4 * TAU + 0.3
            pts = [(1.8 * math.cos(a), 1.5 * math.sin(a), -0.1), (1.0 * math.cos(a + 0.4), 0.9 * math.sin(a + 0.4), 0.45), (0.2 * math.cos(a + 0.9), 0.2 * math.sin(a + 0.9), 0.8 - i * 0.1),
                   (-0.6 * math.cos(a + 1.3), -0.6 * math.sin(a + 1.3), 0.4), (-1.3 * math.cos(a + 1.5), -1.1 * math.sin(a + 1.5), -0.1)]
            tube(bark, pts, [0.16, 0.2, 0.22, 0.18, 0.12], parent=root, segs=12)
        ball(moss, (0.5, 0.4, 0.14), parent=root, loc=(0.1, 0.0, 0.86), segs=16)
        _mushroom(root, (-0.2, -0.45, 0.55), 0.35, 0.22, cap, stem, spot=gl, gill=gl, tilt=(-0.3, 0.2))
        _mushroom(root, (0.0, -0.6, 0.45), 0.22, 0.15, cap, stem, spot=gl, gill=gl, tilt=(-0.3, -0.1))
    else:                                        # a cracked garden pot spilling soil, sprouts and a little bulb-flower
        pot = glaze('#3a5a3a', 0.4)
        n = node('pot', root, (-0.25, 0.15, 0.62), (0, math.pi / 2 - 0.25, 0.6))
        o = lathe(pot, [(0.0, -0.75), (0.45, -0.75), (0.62, -0.3), (0.7, 0.3), (0.76, 0.7), (0.7, 0.72), (0.62, 0.3), (0.0, -0.65)], segs=32, parent=n)
        cut(o, box(None, (0.7, 0.9, 0.8), parent=n, loc=(0.55, -0.4, 0.45), rot=(0.4, 0.3, 0.6)))
        soil = stone('#2a2016', '#1e180e', 0.95, scale=3.0)
        ball(soil, (0.9, 0.7, 0.18), parent=root, loc=(0.55, -0.45, 0.0), segs=20)
        for j in range(4):
            rock(pot, (0.35, 0.25, 0.06), lump=0.0, bevel=0.02, cuts=1, parent=root, loc=(rng.uniform(-1.2, 1.2), rng.uniform(-1.0, -0.4), 0.04), rot=(0, 0, rng.uniform(0, 3)))
        for (x, y) in ((0.4, -0.5), (0.75, -0.25), (0.6, -0.75)):
            tube(leaf, [(x, y, 0.12), (x + 0.05, y - 0.02, 0.35), (x + 0.12, y - 0.05, 0.45)], [0.03, 0.025, 0.02], parent=root, segs=6)
            for sg in (-1, 1):
                ball(leaf, (0.1, 0.04, 0.06), parent=root, loc=(x + 0.12 + sg * 0.08, y - 0.05, 0.47), rot=(0, sg * 0.4, 0), segs=8)
        _bulbflower(root, (0.95, -0.6, 0.08), 0.8, 0.75, -1.0, _bulbm(), leaf, leaf)


def _decor_rime(root, k, rng, P):
    brass = _brass(); dk = metal('#6a5634', 0.42); ice = _ice(); frost = mat('#9fb4c6', 0.85, tex=0.5, ground=0)
    fst = _frost_stone(0.25)
    if k == 0:                                   # gears and a spring spilled across the floor
        for (x, y, R, t, ang) in ((-0.3, 0.1, 0.75, 14, 0.2), (0.65, -0.35, 0.45, 10, -0.4), (0.4, 0.65, 0.32, 8, 0.9), (-1.05, -0.5, 0.28, 8, 1.4)):
            _gearwheel(root, brass if R > 0.4 else dk, R, t, 0.1, loc=(x, y, 0.06 + 0.02 * R), rot=(math.pi / 2, 0, ang))
        pts = [(-1.4 + 0.12 * i, 0.6 + 0.16 * math.cos(i * 1.2), 0.18 + 0.16 * math.sin(i * 1.2)) for i in range(14)]
        tube(dk, pts, 0.03, parent=root, segs=6, res=8)
        for j in range(4):
            ball(frost, (rng.uniform(0.3, 0.5), rng.uniform(0.2, 0.35), 0.04), parent=root, loc=(rng.uniform(-1.2, 1.2), rng.uniform(-1.0, 1.0), 0.01), segs=12)
    elif k == 1:                                 # a fallen clock face, cracked and frosted
        n = node('fallen', root, (0, 0, 0.12), (-(math.pi / 2 - 0.12), 0, 0.3))
        _clock(n, (0, 0, 0), (0, 0, 0), 1.05, brass, mat('#d8e6f0', 0.25, coat=0.4, tex=0.2, ground=0), _ink('#1a2432'), _gold())
        for (a, b_) in (((-0.2, 0.3), (0.35, -0.4)), ((0.35, -0.4), (0.7, -0.5)), ((0.35, -0.4), (0.4, -0.85))):
            limb(_ink('#0c1420'), (a[0], -0.075, a[1]), (b_[0], -0.075, b_[1]), 0.015, parent=n, segs=4)
        ball(mat('#d8e6f0', 0.7, tex=0.5, ground=0), (0.45, 0.05, 0.3), parent=n, loc=(-0.45, -0.075, 0.5), segs=14)
        _gearwheel(root, dk, 0.3, 8, 0.08, loc=(1.15, -0.6, 0.05), rot=(math.pi / 2, 0, 0.5))
        for j in range(5):
            a = rng.uniform(0, TAU)
            _shard(root, ice, (1.15 * math.cos(a), 1.15 * math.sin(a), 0.0), (1.3 * math.cos(a), 1.3 * math.sin(a), rng.uniform(0.15, 0.4)), 0.08)
    elif k == 2:                                 # ice shards bursting up through the floor
        rock(fst, (2.2, 1.8, 0.25), lump=0.06, bevel=0.12, parent=root, loc=(0, 0, 0.06), rot=(0, 0, 0.3))
        for (x, y), tip, r in (((0, 0), (0.1, 0.15, 2.3), 0.4), ((0.5, -0.3), (1.15, -0.55, 1.5), 0.3), ((-0.5, 0.1), (-1.15, 0.3, 1.3), 0.3),
                               ((-0.2, -0.5), (-0.5, -1.05, 0.95), 0.24), ((0.4, 0.5), (0.7, 1.0, 1.1), 0.24)):
            _shard(root, ice, (x, y, 0.1), tip, r, segs=6)
        for j in range(6):
            a = rng.uniform(0, TAU); d = rng.uniform(0.4, 1.0)
            ball(glow(P['vein'], 1.6), (0.1, 0.07, 0.03), parent=root, loc=(d * math.cos(a), d * math.sin(a), 0.2), segs=8)
    elif k == 3:                                 # a broken pendulum: brass bob and snapped rod, frost round it
        n = node('rod', root, (0, 0, 0.1), (0, math.pi / 2, 0.5))
        limb(dk, (0, 0, -1.6), (0, 0, 0.6), 0.05, parent=n, segs=8)
        lathe(brass, [(0.0, -0.1), (0.6, -0.04), (0.62, 0.0), (0.6, 0.04), (0.0, 0.1)], segs=36, parent=root, loc=(0.75, 0.35, 0.12), rot=(0.25, 0.05, 0))
        ball(_gold(), 0.12, parent=root, loc=(0.75, 0.33, 0.24), segs=12)
        limb(dk, (-0.75, -0.6, 0.1), (-1.3, -0.95, 0.45), 0.05, parent=root, segs=8)
        rock(fst, (0.5, 0.4, 0.3), lump=0.03, bevel=0.06, parent=root, loc=(-1.25, -0.9, 0.15))
        for j in range(5):
            ball(frost, (rng.uniform(0.3, 0.5), rng.uniform(0.2, 0.35), 0.04), parent=root, loc=(rng.uniform(-1.2, 1.2), rng.uniform(-1.0, 1.0), 0.01), segs=12)
    elif k == 4:                                 # a frozen hourglass in its brass frame, on a frosted block
        rock(fst, (1.6, 1.3, 0.5), lump=0.03, bevel=0.08, parent=root, loc=(0, 0, 0.25), rot=(0, 0, 0.3))
        hg = node('hourglass', root, (0.05, 0, 0.5))
        glass = mat('#c8e0f0', 0.05, spec=0.8, coat=0.9, tex=0.1, ground=0)
        for z in (0.0, 1.5): lathe(brass, [(0.5, z), (0.5, z + 0.1), (0.0, z + 0.11)], segs=6, parent=hg, smooth=False)
        for a in (0.5, 0.5 + TAU / 3, 0.5 + 2 * TAU / 3): limb(brass, (0.42 * math.cos(a), 0.42 * math.sin(a), 0.05), (0.42 * math.cos(a), 0.42 * math.sin(a), 1.55), 0.04, parent=hg, segs=6)
        lathe(glass, [(0.06, 0.1), (0.3, 0.25), (0.33, 0.5), (0.12, 0.72), (0.06, 0.78), (0.12, 0.84), (0.33, 1.06), (0.3, 1.32), (0.06, 1.5)], segs=24, parent=hg)
        lathe(mat('#d8b878', 0.8, tex=0.4, ground=0), [(0.28, 0.12), (0.28, 0.32), (0.0, 0.42)], segs=20, parent=hg)
        lathe(mat('#d8b878', 0.8, tex=0.4, ground=0), [(0.28, 1.12), (0.26, 1.22), (0.0, 1.24)], segs=20, parent=hg)
        limb(mat('#d8b878', 0.8, tex=0.4, ground=0), (0, 0, 0.42), (0, 0, 0.8), 0.015, parent=hg, segs=4)
        for j in range(5):
            a = rng.uniform(-3.0, 0.0)
            spike(ice, (0.5 * math.cos(a), 0.5 * math.sin(a), 1.5), (0.5 * math.cos(a), 0.5 * math.sin(a), rng.uniform(1.15, 1.35)), 0.04, parent=hg, segs=6)
    else:                                        # a giant wind-up key lying in the frost
        n = node('key', root, (0.1, 0.0, 0.12), (math.pi / 2, 0, 0.55))
        limb(brass, (0, 0, -1.4), (0, 0, 0.55), 0.09, parent=n, segs=10)
        for (x, z) in ((-0.15, -1.4), (0.15, -1.3)): box(brass, (0.3, 0.1, 0.12), bevel=0.02, parent=n, loc=(x, 0, z))
        for sg in (-1, 1):
            torus(brass, 0.38, 0.09, parent=n, loc=(sg * 0.42, 0, 0.75), rot=(math.pi / 2, 0, 0), segs=28, msegs=8)
        ball(brass, (0.2, 0.12, 0.2), parent=n, loc=(0, 0, 0.62), segs=12)
        for j in range(6):
            ball(frost, (rng.uniform(0.3, 0.55), rng.uniform(0.2, 0.4), 0.04), parent=root, loc=(rng.uniform(-1.3, 1.3), rng.uniform(-1.0, 1.0), 0.01), segs=12)


def _decor_dunes(root, k, rng, P):
    sand, ss, gold, lapis = _sand(), _sandstone(), _gold(), _lapis()
    bonem = mat('#d8c8a0', 0.65, tex=0.5, ground=0.2); eye = glow(P['vein'], 4.0)
    if k == 0:                                   # a great skull half sunk in sand, soulfire in its eyes
        ball(sand, (1.5, 1.2, 0.3), parent=root, segs=28)
        s_ = skull(root, bonem, (0.0, 0.05, -0.1), rot=(0.15, 0.0, 0.15), s=2.6)
        for sx in (-1, 1):
            ball(eye, (0.07, 0.04, 0.06), parent=s_, loc=(sx * 0.13, -0.36, 0.3), segs=8)
        bone(root, bonem, (0.9, -0.6, 0.05), (1.5, 0.1, 0.05), 0.07)
    elif k == 1:                                 # a ribcage in the sand
        ball(sand, (1.6, 1.1, 0.25), parent=root, segs=28)
        n = node('ribs', root, (0, 0, 0.05), (0, 0, 0.5))
        limb(bonem, (-1.3, 0, 0.15), (1.3, 0, 0.15), 0.08, parent=n, segs=8)
        for i in range(6):
            x = -1.0 + i * 0.4; s_ = 1.0 - abs(i - 2.2) * 0.12
            for sg in (-1, 1):
                tube(bonem, [(x, 0, 0.18), (x + 0.05, sg * 0.45 * s_, 0.6 * s_), (x + 0.1, sg * 0.85 * s_, 0.35 * s_), (x + 0.14, sg * 0.9 * s_, 0.0)], [0.06, 0.055, 0.05, 0.04],
                     parent=n, segs=8)
        skull(root, bonem, (-1.25, -0.7, 0.0), rot=(0.4, -0.2, 0.9), s=0.8)
    elif k == 2:                                 # a small obelisk toppled into the sand
        n = node('obelisk', root, (0.0, 0.0, 0.35), (0, math.pi / 2 - 0.1, 0.5))
        lathe(ss, [(0.48, -1.6), (0.44, 0.9), (0.42, 0.9)], segs=4, parent=n, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.03)
        lathe(gold, [(0.42, 0.9), (0.0, 1.35)], segs=4, parent=n, rot=(0, 0, math.pi / 4), smooth=False)
        for j, z in enumerate((-1.0, -0.3, 0.4)):
            rune(n, eye, (0.0, -0.33, z), rot=(0, 0, 0), s=0.22, kind=j, r=0.12)
        ball(sand, (1.2, 0.8, 0.3), parent=root, loc=(-0.6, 0.2, 0.0), segs=24)
        ball(sand, (0.7, 0.6, 0.25), parent=root, loc=(0.9, -0.3, 0.0), segs=20)
    elif k == 3:                                 # bones, gold coins and a lapis scarab
        ball(sand, (1.3, 1.0, 0.15), parent=root, segs=24)
        for p0, p1 in (((-1.3, -0.4, 0.08), (0.2, -0.75, 0.08)), ((0.1, -0.2, 0.09), (1.3, -0.6, 0.08)), ((-0.9, 0.7, 0.08), (-0.2, 1.15, 0.12))):
            bone(root, bonem, p0, p1, 0.065)
        for j in range(14):
            a = rng.uniform(0, TAU); d = rng.uniform(0.1, 1.0)
            lathe(gold, [(0.1, 0.0), (0.1, 0.03), (0.0, 0.035)], segs=12, parent=root, loc=(d * math.cos(a) + 0.2, d * math.sin(a) * 0.7, 0.12 + rng.uniform(0, 0.05)),
                  rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0))
        sc = node('scarab', root, (-0.35, -0.1, 0.15), (0, 0, 0.6))
        ball(lapis, (0.3, 0.38, 0.16), parent=sc, segs=18)
        ball(gold, (0.16, 0.12, 0.1), parent=sc, loc=(0, -0.38, 0.02), segs=12)
        limb(gold, (0, -0.3, 0.16), (0, 0.38, 0.12), 0.025, parent=sc, segs=4)
        for sg in (-1, 1):
            for j in range(3):
                limb(gold, (sg * 0.22, -0.15 + j * 0.15, 0.02), (sg * 0.42, -0.25 + j * 0.2, -0.05), 0.025, parent=sc, segs=4)
    elif k == 4:                                 # sandstone rubble, one block carved with a scarab
        rock(ss, (1.4, 1.1, 0.6), lump=0.05, bevel=0.12, parent=root, loc=(-0.1, 0.15, 0.28), rot=(0.05, -0.05, 0.3))
        rock(ss, (0.9, 0.8, 0.5), lump=0.05, bevel=0.1, parent=root, loc=(0.85, -0.35, 0.24), rot=(0.25, 0.15, -0.4))
        rubble(root, ss, rng, 6, 1.5, 0.15, 0.35)
        n = node('carve', root, (-0.1, 0.15, 0.28), (0.05, -0.05, 0.3))
        plate(lapis, [(-0.35, -0.2), (0.35, -0.2), (0.35, 0.2), (-0.35, 0.2)], 0.04, parent=n, loc=(0, -0.55, 0), rot=(0, 0, 0))
        ball(gold, (0.12, 0.03, 0.14), parent=n, loc=(0, -0.58, 0), segs=10)
        for sg in (-1, 1): limb(gold, (sg * 0.08, -0.58, 0.0), (sg * 0.28, -0.58, 0.1), 0.025, parent=n, segs=4)
        ball(sand, (0.9, 0.7, 0.22), parent=root, loc=(0.3, -0.7, 0), segs=20)
    else:                                        # a small upright obelisk, its glyph burning blue
        ball(sand, (1.3, 1.1, 0.25), parent=root, segs=24)
        g = grid(root)
        lathe(ss, [(0.85, 0.0), (0.85, 0.22), (0.62, 0.3)], segs=4, parent=g, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.03)
        lathe(ss, [(0.48, 0.3), (0.38, 2.2), (0.37, 2.2)], segs=4, parent=g, rot=(0, 0, math.pi / 4), smooth=False, bevel=0.02)
        lathe(gold, [(0.37, 2.2), (0.0, 2.6)], segs=4, parent=g, rot=(0, 0, math.pi / 4), smooth=False)
        for (x, y, rz) in ((0, -0.31, 0), (-0.31, 0, -math.pi / 2)):
            rune(g, eye, (x, y, 1.3), rot=(0, 0, rz), s=0.24, kind=2 if x == 0 else 1, r=0.11)
        ring_lathe(lapis, 0.36, 0.55, 0.1, parent=g)


def _decor_maw(root, k, rng, P):
    flesh, flesh2 = _flesh('#b84a5c'), _flesh('#8a2a40')
    ivory = _ivory(); tooth = mat('#f0e6cc', 0.35, coat=0.3, tex=0.3, ground=0); vein = mat('#5a1a40', 0.35, coat=0.5, tex=0.3, ground=0)
    bile = mat('#5a7a24', 0.12, coat=0.8, spec=0.6, tex=0.3, ground=0, emit='#a8d020', estr=0.22)
    if k == 0:                                   # ribs arching out of a bank of flesh
        lathe(flesh2, [(1.4, 0.0), (1.3, 0.15), (0.9, 0.35), (0.0, 0.42)], segs=36, parent=root, squash=(1.0, 0.75), deform=_lumpy(0.1, 4))
        for i in range(4):
            x = -0.8 + i * 0.55; h = 1.5 - abs(i - 1.5) * 0.3
            tube(ivory, [(x, 0.45, 0.1), (x + 0.05, 0.2, h * 0.75), (x + 0.1, -0.25, h), (x + 0.15, -0.7, h * 0.7)], [0.12, 0.11, 0.1, 0.08], parent=root, segs=10)
        for j in range(4):
            a = rng.uniform(0, TAU)
            tube(vein, [(0.2 * math.cos(a), 0.2 * math.sin(a), 0.4), (0.8 * math.cos(a + 0.2), 0.6 * math.sin(a + 0.2), 0.25), (1.3 * math.cos(a + 0.1), 0.95 * math.sin(a + 0.1), 0.03)],
                 [0.04, 0.035, 0.03], parent=root, segs=6)
    elif k == 1:                                 # a cluster of teeth through the floor
        lathe(flesh, [(1.3, 0.0), (1.2, 0.12), (0.8, 0.25), (0.0, 0.3)], segs=32, parent=root, deform=_lumpy(0.1, 3))
        for (x, y), tip, r in (((0, 0), (0.05, -0.1, 1.9), 0.38), ((0.5, -0.3), (0.85, -0.55, 1.2), 0.28), ((-0.5, 0.1), (-0.95, 0.15, 1.1), 0.27),
                               ((-0.15, -0.55), (-0.3, -0.95, 0.8), 0.22), ((0.4, 0.45), (0.6, 0.8, 0.9), 0.22)):
            spike(tooth, (x, y, 0.15), tip, r, parent=root, segs=12, bend=(0.05, 0.05, 0))
    elif k == 2:                                 # polyps with glowing tips
        ball(flesh2, (1.2, 1.0, 0.14), parent=root, segs=24)
        for (x, y, h, r) in ((0.0, 0.0, 1.4, 0.25), (-0.6, -0.3, 0.9, 0.2), (0.55, -0.35, 1.0, 0.2), (0.3, 0.55, 0.7, 0.17), (-0.45, 0.5, 0.6, 0.15), (0.85, 0.25, 0.5, 0.14)):
            tube(flesh, [(x, y, 0.05), (x + 0.05 * x, y + 0.05 * y, h * 0.5), (x + 0.12 * x, y + 0.12 * y, h)], [r, r * 0.8, r * 0.9], parent=root, segs=12)
            ball(glow(P['inlay'], 2.6, base='#ff8aa0'), r * 0.75, parent=root, loc=(x + 0.12 * x, y + 0.12 * y, h + r * 0.3), segs=12)
    elif k == 3:                                 # a bile puddle with a bone in it, bubbles
        _puddle(root, bile, 1.4, 1.05, h=0.05, yaw=0.4)
        lathe(flesh2, [(1.55, 0.0), (1.45, 0.06), (1.38, 0.03)], segs=36, parent=root, squash=(1.0, 0.75), rot=(0, 0, 0.4))
        bone(root, ivory, (-0.6, -0.3, 0.06), (0.5, 0.25, 0.08), 0.08)
        for j in range(7):
            a = rng.uniform(0, TAU); d = rng.uniform(0.1, 0.9)
            ball(mat('#b8d860', 0.1, coat=0.9, spec=0.6, tex=0, ground=0), rng.uniform(0.05, 0.12), parent=root, loc=(d * math.cos(a), d * math.sin(a) * 0.75, 0.06), segs=10)
    elif k == 4:                                 # a swallowed sword and shield half sunk in flesh
        lathe(flesh2, [(1.3, 0.0), (1.2, 0.15), (0.85, 0.36), (0.0, 0.42)], segs=32, parent=root, deform=_lumpy(0.1, 3))
        iron = metal('#7a6a6a', 0.35); rust = mat('#6a3a2a', 0.8, tex=0.8, ground=0)
        n = node('sword', root, (0.1, 0.05, 0.3), (0.35, -0.2, 0.2))
        plate(iron, [(-0.13, 0), (0.13, 0), (0.1, 1.5), (0, 1.75), (-0.1, 1.5)], 0.05, parent=n, bevel=0.02)
        box(rust, (0.7, 0.14, 0.12), bevel=0.03, parent=n, loc=(0, 0, 1.78))
        limb(mat('#3a2422', 0.8, tex=0.4, ground=0), (0, 0, 1.82), (0, 0, 2.2), 0.07, parent=n, segs=8)
        sh = node('shield', root, (-0.75, -0.45, 0.45), (1.0, 0.0, 0.5))
        lathe(metal('#5a4a4a', 0.5), [(0.0, 0.0), (0.65, 0.02), (0.7, 0.1), (0.62, 0.14), (0.0, 0.2)], segs=32, parent=sh)
        for j in range(4):
            a = rng.uniform(0, TAU)
            tube(vein, [(0.25 * math.cos(a), 0.25 * math.sin(a), 0.42), (0.8 * math.cos(a), 0.8 * math.sin(a), 0.25), (1.25 * math.cos(a), 1.25 * math.sin(a), 0.03)],
                 [0.04, 0.035, 0.03], parent=root, segs=6)
    else:                                        # a cluster of sacs and cysts
        for (x, y, r, c) in ((0.0, 0.0, 0.7, flesh), (-0.75, -0.25, 0.45, flesh2), (0.65, -0.35, 0.5, flesh), (0.35, 0.6, 0.38, flesh2), (-0.4, 0.55, 0.3, flesh)):
            ball(c, (r, r * 0.95, r * 0.85), parent=root, loc=(x, y, r * 0.7), segs=20)
            for j in range(2):
                a = rng.uniform(0, TAU)
                tube(vein, [(x + r * 0.6 * math.cos(a), y + r * 0.6 * math.sin(a), r * 1.2), (x + r * 0.95 * math.cos(a + 0.4), y + r * 0.95 * math.sin(a + 0.4), r * 0.75),
                            (x + r * 1.0 * math.cos(a + 0.6), y + r * 1.0 * math.sin(a + 0.6), r * 0.2)], 0.03, parent=root, segs=6)
        ball(glow(P['inlay'], 1.4, base='#d85a78'), (0.35, 0.3, 0.32), parent=root, loc=(0.05, -0.2, 0.75), segs=16)


def _decor_lightless(root, k, rng, P):
    bg, silver, gold = _bglass(), _silver(), _gold(); st = glow('#f4f4ff', 3.0)
    bg2 = mat('#22222c', 0.1, spec=0.7, coat=0.8, tex=0.3, ground=0.1)
    if k == 0:                                   # a cluster of black glass shards
        rock(bg2, (2.2, 1.8, 0.2), lump=0.0, bevel=0.03, cuts=1, parent=root, loc=(0, 0, 0.05), rot=(0, 0, 0.3))
        for (x, y), tip, r in (((0, 0), (0.1, 0.2, 2.5), 0.4), ((0.5, -0.3), (1.25, -0.6, 1.6), 0.3), ((-0.5, 0.1), (-1.25, 0.3, 1.45), 0.3),
                               ((-0.2, -0.5), (-0.55, -1.1, 1.0), 0.24), ((0.4, 0.5), (0.75, 1.05, 1.15), 0.24)):
            _shard(root, bg, (x, y, 0.1), tip, r, segs=5)
            ball(st, 0.035, parent=root, loc=((x + tip[0]) * 0.5, (y + tip[1]) * 0.5 - 0.15, tip[2] * 0.5), segs=6)
        for j in range(5):
            a = rng.uniform(0, TAU); d = rng.uniform(0.3, 1.0)
            limb(glow('#d8d8ff', 2.0), (d * math.cos(a), d * math.sin(a), 0.16), (d * 1.3 * math.cos(a + 0.3), d * 1.3 * math.sin(a + 0.3), 0.16), 0.02, parent=root, segs=4)
    elif k == 1:                                 # a fallen silver star, one point snapped off
        n = node('star', root, (0.0, 0.0, 0.1), (math.pi / 2 - 0.15, 0.0, 0.4))
        _star(n, silver, 1.35, 0.55, 5, 0.16)
        _star(n, glow('#f4f4ff', 2.6), 0.6, 0.25, 5, 0.2)
        _shard(root, silver, (1.35, -0.75, 0.05), (1.75, -0.95, 0.2), 0.14, segs=4)
        for j in range(6):
            a = rng.uniform(0, TAU); d = rng.uniform(1.1, 1.6)
            ball(st, 0.04, parent=root, loc=(d * math.cos(a), d * math.sin(a) * 0.8, 0.04), segs=6)
    elif k == 2:                                 # a pool of shadow with a pale rim
        _puddle(root, mat('#020204', 0.9, tex=0, ground=0), 1.45, 1.1, h=0.03, yaw=0.3)
        _puddle(root, glow('#d8d8ff', 1.4), 1.55, 1.2, loc=(0, 0, -0.01), h=0.025, yaw=0.3)
        for j in range(5):
            a = rng.uniform(0, TAU); d = rng.uniform(0.1, 0.9)
            ball(st, 0.04, parent=root, loc=(d * math.cos(a), d * math.sin(a) * 0.75, 0.05), segs=6)
        _shard(root, bg, (0.5, 0.2, 0.0), (0.65, 0.35, 1.0), 0.18)
    elif k == 3:                                 # glass rubble with gold glints
        for (x, y, s, rz) in ((-0.2, 0.15, (1.3, 1.0, 0.55), 0.4), (0.8, -0.35, (0.9, 0.75, 0.5), -0.3), (-0.9, -0.6, (0.6, 0.5, 0.35), 1.0)):
            rock(bg, s, lump=0.0, bevel=0.03, cuts=1, parent=root, loc=(x, y, s[2] / 2), rot=(rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), rz))
        for j in range(7):
            s = rng.uniform(0.12, 0.3)
            rock(bg2, (s, s * 0.8, s * 0.6), lump=0.0, bevel=0.02, cuts=1, parent=root, loc=(rng.uniform(-1.5, 1.5), rng.uniform(-1.2, 1.2), s * 0.3), rot=(0, 0, rng.uniform(0, 3)))
        for j in range(9):
            ball(glow('#ffd070', 2.4), 0.04, parent=root, loc=(rng.uniform(-1.2, 1.2), rng.uniform(-1.0, 1.0), rng.uniform(0.05, 0.6)), segs=6)
    elif k == 4:                                 # a silver crescent moon lying on its back
        n = node('moon', root, (0.0, 0.0, 0.12), (math.pi / 2 - 0.1, 0.0, 0.3))
        pts = [(1.3 * math.cos(a), 1.3 * math.sin(a)) for a in np.linspace(-2.3, 2.3, 24)]
        pts += [(0.55 + 0.95 * math.cos(a), 0.95 * math.sin(a)) for a in np.linspace(1.85, -1.85, 24)]
        plate(silver, pts, 0.2, parent=n, bevel=0.04)
        ball(st, 0.07, parent=root, loc=(-0.6, -1.0, 0.07), segs=8)
        _star(root, gold, 0.25, 0.1, 5, 0.06, loc=(1.2, -0.6, 0.05), rot=(math.pi / 2, 0, 0.3))
    else:                                        # a broken chain and a tiny empty silver cage
        for i in range(7):
            lathe(silver, [(0.13, -0.04), (0.17, 0.0), (0.13, 0.04)], segs=14, parent=root, loc=(-1.5 + i * 0.27, -0.6 + 0.04 * i, 0.05 + 0.08 * (i % 2)),
                      rot=((math.pi / 2) * (i % 2), 0.0, 0.3), squash=(1.5, 1.0))
        cg = node('cage', root, (0.55, 0.35, 0.0), (0.15, 0.1, 0.3))
        lathe(silver, [(0.6, 0.0), (0.6, 0.08), (0.0, 0.1)], segs=24, parent=cg)
        for i in range(8):
            a = i / 8 * TAU
            tube(silver, [(0.56 * math.cos(a), 0.56 * math.sin(a), 0.05), (0.58 * math.cos(a), 0.58 * math.sin(a), 0.8), (0.3 * math.cos(a), 0.3 * math.sin(a), 1.25), (0, 0, 1.38)],
                 0.025, parent=cg, segs=6)
        torus(silver, 0.12, 0.03, parent=cg, loc=(0, 0, 1.45), rot=(math.pi / 2, 0, 0), segs=14, msegs=6)
        ball(st, 0.06, parent=cg, loc=(0, 0, 0.3), segs=8)
