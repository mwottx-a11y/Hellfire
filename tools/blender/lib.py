"""Shared helpers for building Hellfire characters in Blender and rendering them to sprite sheets.

Conventions
  * 1 Blender unit = 10 game pixels. Feet stand on z = 0 at the origin.
  * A character faces -Y (towards the camera) when unrotated; +X is screen right.
  * Parts are plain meshes parented to empties ("nodes"), posed by code: no armatures.
  * The camera is orthographic, looking down at 30 degrees. Lighting is left/right symmetric so the
    game can mirror three of the eight directions.

Each character module defines SPEC, FRAMES and build(pose); see chars/wick.py.
"""
import bpy, bmesh, math, os, json, sys, time, warnings
import numpy as np
from mathutils import Vector, Euler
import OpenEXR
from PIL import Image

warnings.filterwarnings('ignore', category=DeprecationWarning)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT_IMG = os.path.join(ROOT, 'assets', 'sprites')
OUT_META = os.path.join(HERE, 'meta')
TMP = os.environ.get('HF_TMP', '/tmp/hellfire-blender')

ELEV = math.radians(30)          # camera elevation above the horizon
DIR_DEG = [0, 45, 90, 135, 180]  # atlas columns: facing S (front), SE, E, NE, N (back)
SS = 2                           # supersampling factor
OUTLINE = (0.012, 0.006, 0.014)  # linear RGB of the ink outline

R = math.radians


# --------------------------------------------------------------------------------------------
# Scene
# --------------------------------------------------------------------------------------------
def new_scene(samples=40, rim='#bcd8ff', rim_strength=3.6, key='#fff0dc', key_strength=3.6, ambient='#8a7ab0', ambient_strength=0.5):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'; cy.samples = samples; cy.use_denoising = False; cy.use_adaptive_sampling = False
    cy.max_bounces = 3; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transparent_max_bounces = 6
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.pixel_filter_type = 'BLACKMAN_HARRIS'; cy.filter_width = 1.5
    sc.render.film_transparent = True
    sc.render.use_persistent_data = False
    sc.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    sc.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    sc.render.image_settings.color_depth = '16'
    w = bpy.data.worlds.new('w'); w.use_nodes = True; sc.world = w
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = hex2lin(ambient); bg.inputs[1].default_value = ambient_strength

    def sun(name, travel, color, strength, angle=12):
        d = bpy.data.lights.new(name, 'SUN'); d.energy = strength; d.color = hex2lin(color)[:3]; d.angle = R(angle)
        o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
        o.rotation_euler = Vector(travel).normalized().to_track_quat('-Z', 'Y').to_euler()
        return o
    sun('key', (0, 0.5, -1), key, key_strength)
    sun('rimL', (0.75, -0.8, -0.55), rim, rim_strength)
    sun('rimR', (-0.75, -0.8, -0.55), rim, rim_strength)
    sun('under', (0, 0.7, 0.5), '#ff9060', 0.35, 40)   # faint warm bounce from the floor
    cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'
    co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
    return sc


def aim_camera(span, target_z, cell):
    """Orthographic camera showing `span` units across, centred on (0, 0, target_z). Returns the projector."""
    sc = bpy.context.scene
    d = Vector((0, math.cos(ELEV), -math.sin(ELEV)))
    co = sc.camera
    co.data.ortho_scale = span
    co.data.clip_start = 0.1; co.data.clip_end = 400
    tgt = Vector((0, 0, target_z))
    co.location = tgt - d * 120
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x = sc.render.resolution_y = cell * SS
    sc.render.resolution_percentage = 100
    up = Vector((0, math.sin(ELEV), math.cos(ELEV)))
    ppu = cell / span

    def project(p):
        v = Vector(p) - tgt
        return (cell / 2 + v.x * ppu, cell / 2 - v.dot(up) * ppu)
    return project, ppu


def clear_models():
    keep = {'cam', 'key', 'rimL', 'rimR', 'under'}
    bpy.data.batch_remove([o for o in bpy.data.objects if o.name not in keep])
    bpy.data.batch_remove(list(bpy.data.meshes))


# --------------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------------
def hex2lin(h, a=1.0):
    h = h.lstrip('#')
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (a,)


def mat(color, rough=0.6, metal=0.0, emit=None, estr=0.0, spec=0.4, sheen=0.0, coat=0.0, tex=0.5, ground=0.4):
    """Principled material from a hex colour.
    emit (hex) with estr > 0 makes it glow (and bloom). tex adds soft mottling so surfaces do not look like plastic;
    ground darkens the material towards the floor so figures feel planted. Both are skipped for glowing materials."""
    key = f'{color}|{rough}|{metal}|{emit}|{estr}|{spec}|{sheen}|{coat}|{tex}|{ground}'
    m = bpy.data.materials.get(key)
    if m: return m
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = hex2lin(color)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = spec
    b.inputs['Sheen Weight'].default_value = sheen
    b.inputs['Coat Weight'].default_value = coat
    if emit and estr > 0:
        b.inputs['Emission Color'].default_value = hex2lin(emit)
        b.inputs['Emission Strength'].default_value = estr
    elif tex > 0 or ground > 0:
        N = nt.nodes.new; L = nt.links.new
        rgb = N('ShaderNodeRGB'); rgb.outputs[0].default_value = hex2lin(color)
        tc = N('ShaderNodeTexCoord'); noise = N('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 2.6; noise.inputs['Detail'].default_value = 3.0
        L(tc.outputs['Object'], noise.inputs['Vector'])
        mr = N('ShaderNodeMapRange'); L(noise.outputs[0], mr.inputs[0])
        mr.inputs[1].default_value = 0.25; mr.inputs[2].default_value = 0.75
        mr.inputs[3].default_value = 1 - 0.3 * tex; mr.inputs[4].default_value = 1 + 0.18 * tex
        geo = N('ShaderNodeNewGeometry'); sep = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], sep.inputs[0])
        gr = N('ShaderNodeMapRange'); L(sep.outputs['Z'], gr.inputs[0])
        gr.inputs[1].default_value = 0.0; gr.inputs[2].default_value = 2.4
        gr.inputs[3].default_value = 1 - ground; gr.inputs[4].default_value = 1.0
        mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L(mr.outputs[0], mul.inputs[0]); L(gr.outputs[0], mul.inputs[1])
        sc = N('ShaderNodeVectorMath'); sc.operation = 'SCALE'; L(rgb.outputs[0], sc.inputs[0]); L(mul.outputs[0], sc.inputs['Scale'])
        L(sc.outputs[0], b.inputs['Base Color'])
    return m


def glow(color, strength=4.0, base=None):
    """Shorthand for an emissive material (eyes, embers, molten cracks, runes)."""
    return mat(base or color, rough=0.4, emit=color, estr=strength)


# --------------------------------------------------------------------------------------------
# Scene graph
# --------------------------------------------------------------------------------------------
def node(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """An empty used as a joint. `rot` is XYZ Euler in radians."""
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent; o.location = loc; o.rotation_euler = rot
    o.scale = (scale,) * 3 if np.isscalar(scale) else scale
    return o


def anchor(name, parent=None, loc=(0, 0, 0)):
    """A named point exported with every frame (screen offset from the feet) for in-game effects."""
    return node('A_' + name, parent, loc)


def _finish(name, bm, material, parent, loc, rot, scale, smooth, subsurf, bevel, solidify, weld=True):
    if weld: bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if material: me.materials.append(material)
    ob.parent = parent; ob.location = loc; ob.rotation_euler = rot
    ob.scale = (scale,) * 3 if np.isscalar(scale) else scale
    if solidify:
        m = ob.modifiers.new('sol', 'SOLIDIFY'); m.thickness = solidify; m.offset = 0
    if bevel:
        m = ob.modifiers.new('bev', 'BEVEL'); m.width = bevel; m.segments = 3; m.limit_method = 'ANGLE'; m.angle_limit = R(35)
        if smooth:
            ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
    if subsurf:
        m = ob.modifiers.new('sub', 'SUBSURF'); m.levels = m.render_levels = subsurf
    return ob


def _rings(bm, rings, cap_start=True, cap_end=True):
    vr = [[bm.verts.new(tuple(p)) for p in ring] for ring in rings]
    n = len(vr[0])
    for a, b in zip(vr[:-1], vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_start: bm.faces.new(vr[0][::-1])
    if cap_end: bm.faces.new(vr[-1])


# --------------------------------------------------------------------------------------------
# Primitives. Common keyword arguments: parent, loc, rot, scale, smooth, subsurf, bevel, solidify.
# --------------------------------------------------------------------------------------------
_KW = dict(parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, smooth=True, subsurf=0, bevel=0, solidify=0)


def _kw(kw, **defaults):
    o = dict(_KW); o.update(defaults); o.update(kw); return o


def ball(material, r=1.0, name='ball', segs=24, **kw):
    """Sphere or ellipsoid: r is a radius or (rx, ry, rz)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(8, segs // 2 + 2), radius=1.0)
    rx, ry, rz = (r, r, r) if np.isscalar(r) else r
    for v in bm.verts: v.co.x *= rx; v.co.y *= ry; v.co.z *= rz
    return _finish(name, bm, material, **_kw(kw))


def box(material, size=(1, 1, 1), name='box', **kw):
    """Box centred on its origin. Give bevel=0.05 or so for soft edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    return _finish(name, bm, material, **_kw(kw, smooth=False))


def lathe(material, profile, name='lathe', segs=28, squash=(1, 1), deform=None, **kw):
    """Surface of revolution around Z from a profile [(radius, z), ...] listed bottom to top.
    `squash` scales the cross-section in x and y. `deform(x, y, z, angle, i)` may return a new (x, y, z)."""
    bm = bmesh.new()
    rings = []
    for i, (r, z) in enumerate(profile):
        ring = []
        for s in range(segs):
            a = s / segs * math.tau
            p = (math.cos(a) * max(r, 1e-4) * squash[0], math.sin(a) * max(r, 1e-4) * squash[1], z)
            if deform: p = deform(p[0], p[1], p[2], a, i)
            ring.append(p)
        rings.append(ring)
    _rings(bm, rings)
    return _finish(name, bm, material, **_kw(kw), weld=False)


def spline(points, res=6):
    """Catmull-Rom interpolation of rows of numbers (positions, optionally with extra columns such as a radius)."""
    P = np.array(points, float); n = len(P)
    if n < 3 or res <= 1:
        return P
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(n - 1):
        p0, p1, p2, p3 = Q[i:i + 4]
        for t in np.linspace(0, 1, res, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return np.array(out)


def tube(material, points, radii, name='tube', segs=12, res=6, caps=True, flat=1.0, **kw):
    """Round tube through 3D `points` with a radius per point (or one number). Smoothly interpolated; rounded ends.
    Good for limbs, tails, horns, tentacles, staffs. `flat` < 1 squashes the cross-section into a ribbon."""
    pts = np.array(points, float)
    rad = np.full(len(pts), radii, float) if np.isscalar(radii) else np.array(radii, float)
    S = spline(np.hstack([pts, rad[:, None]]), res)
    C, Rr = S[:, :3], np.maximum(S[:, 3], 1e-4)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    ref = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N = np.cross(T[0], ref); N /= np.linalg.norm(N)
    rings = []

    def ring(c, t, n, r):
        b = np.cross(t, n)
        return [c + r * (math.cos(a) * n + math.sin(a) * b * flat) for a in np.linspace(0, math.tau, segs, endpoint=False)]
    frames = []
    for i in range(len(C)):
        if i:
            N = N - T[i] * np.dot(N, T[i]); N /= np.linalg.norm(N) + 1e-9
        frames.append(N.copy())
    if caps:
        for k in (0.96, 0.78, 0.45):
            rings.append(ring(C[0] - T[0] * Rr[0] * k, T[0], frames[0], Rr[0] * math.sqrt(1 - k * k)))
    for i in range(len(C)):
        rings.append(ring(C[i], T[i], frames[i], Rr[i]))
    if caps:
        for k in (0.45, 0.78, 0.96):
            rings.append(ring(C[-1] + T[-1] * Rr[-1] * k, T[-1], frames[-1], Rr[-1] * math.sqrt(1 - k * k)))
    bm = bmesh.new()
    _rings(bm, rings)
    return _finish(name, bm, material, **_kw(kw), weld=False)


def limb(material, p0, p1, r0, r1=None, name='limb', **kw):
    """Straight tapered capsule from p0 to p1."""
    return tube(material, [p0, p1], [r0, r0 if r1 is None else r1], name=name, res=1, **kw)


def plate(material, outline, thickness=0.1, name='plate', **kw):
    """Flat shape cut from an outline [(x, z), ...] in the XZ plane, `thickness` deep along Y, centred on y = 0.
    Good for blades, axe heads, shields, plates, fins. Give bevel for a sharpened or softened edge."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, 0, z)) for x, z in outline]
    f = bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=[f])
    return _finish(name, bm, material, **_kw(kw, smooth=False, solidify=thickness))


def surface(material, fn, nu=10, nv=10, thickness=0.06, name='surface', **kw):
    """Sheet from fn(u, v) -> (x, y, z) for u, v in 0..1, given thickness. Good for capes, wings, banners, tabards."""
    bm = bmesh.new()
    g = [[bm.verts.new(tuple(fn(i / (nu - 1), j / (nv - 1)))) for i in range(nu)] for j in range(nv)]
    for j in range(nv - 1):
        for i in range(nu - 1):
            bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    return _finish(name, bm, material, **_kw(kw, solidify=thickness))


def torus(material, major=1.0, minor=0.15, name='torus', segs=28, msegs=10, **kw):
    """Ring lying in the XY plane (belts, collars, halos, bands)."""
    bm = bmesh.new()
    rings = []
    for i in range(segs):
        a = i / segs * math.tau
        rings.append([((major + minor * math.cos(b)) * math.cos(a), (major + minor * math.cos(b)) * math.sin(a), minor * math.sin(b))
                      for b in np.linspace(0, math.tau, msegs, endpoint=False)])
    rings.append(rings[0])
    _rings(bm, rings, False, False)
    return _finish(name, bm, material, **_kw(kw))


def cut(target, cutter):
    """Boolean-subtract `cutter` from `target` (the cutter itself is not rendered)."""
    m = target.modifiers.new('cut', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = cutter; m.solver = 'EXACT'
    cutter.hide_render = True; cutter.display_type = 'WIRE'
    return target


def spike(material, base, tip, r, name='spike', bend=(0, 0, 0), **kw):
    """Curved cone from `base` to `tip` (horns, claws, teeth, thorns). `bend` offsets the midpoint."""
    b, t = np.array(base, float), np.array(tip, float)
    mid = (b + t) / 2 + np.array(bend, float)
    return tube(material, [b, mid, t], [r, r * 0.62, r * 0.06], name=name, **kw)


# --------------------------------------------------------------------------------------------
# Rendering and post-processing
# --------------------------------------------------------------------------------------------
def _read_exr(path):
    with OpenEXR.File(path, separate_channels=True) as f:
        ch = f.channels()
        return np.stack([np.asarray(ch[f'ViewLayer.Combined.{c}'].pixels, np.float32) for c in 'RGBA'], -1)


def _render(path, quiet=True):
    sc = bpy.context.scene
    sc.render.filepath = path
    if quiet:
        fd = os.dup(1); null = os.open(os.devnull, os.O_WRONLY); os.dup2(null, 1)
        try: bpy.ops.render.render(write_still=True)
        finally: os.dup2(fd, 1); os.close(null); os.close(fd)
    else:
        bpy.ops.render.render(write_still=True)
    out = _read_exr(path + '.exr')
    os.remove(path + '.exr')
    return out


def _render_pair(path, quiet=True):
    """Beauty render, then an emission-only render (lights and sky off) that drives the bloom."""
    sc = bpy.context.scene
    beauty = _render(path, quiet)
    suns = [o for o in bpy.data.objects if o.type == 'LIGHT']
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    keep = (sc.cycles.samples, sc.cycles.max_bounces, bg.inputs[1].default_value)
    for o in suns: o.hide_render = True
    sc.cycles.samples = 4; sc.cycles.max_bounces = 0; bg.inputs[1].default_value = 0.0
    try:
        emit = _render(path + '_e', quiet)[..., :3]
    finally:
        for o in suns: o.hide_render = False
        sc.cycles.samples, sc.cycles.max_bounces, bg.inputs[1].default_value = keep
    return beauty, emit


def _blur(a, sigma):
    if sigma <= 0.3: return a
    r = int(sigma * 3 + 0.5)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    for ax in (0, 1):
        a = np.apply_along_axis(lambda m: np.convolve(m, k, mode='same'), ax, a)
    return a


def _down(a, f):
    h, w = a.shape[:2]
    return a.reshape(h // f, f, w // f, f, -1).mean((1, 3))


def _dilate(a):
    p = np.pad(a, 1)
    n4 = np.maximum.reduce([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
    n8 = np.maximum.reduce([p[:-2, :-2], p[:-2, 2:], p[2:, :-2], p[2:, 2:]])
    return np.maximum.reduce([a, n4, n8 * 0.6])


def _srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def process(rgba, emit, cell, bloom=1.0, outline=1.0, exposure=1.0):
    """Linear renders -> final straight-alpha sRGB uint8 cell: supersample down, ink outline, emission bloom, tone curve."""
    rgba = _down(rgba, SS); emit = _down(emit, SS)
    rgb, a = rgba[..., :3] * exposure, np.clip(rgba[..., 3], 0, 1)
    if outline > 0:
        oa = np.clip(_dilate(a) * 1.15, 0, 1) * outline
        rgb = rgb + (1 - a)[..., None] * oa[..., None] * np.array(OUTLINE, np.float32)
        a = a + (1 - a) * oa
    if bloom > 0:
        g = (_blur(emit, cell * 0.014) * 0.4 + _blur(emit, cell * 0.045) * 0.3) * bloom
        ga = np.clip(g.max(-1) * 0.9, 0, 1)
        rgb = rgb + g
        a = a + (1 - a) * ga
    # soft shoulder so glows roll off instead of clipping flat
    rgb = np.where(rgb <= 0.8, rgb, 0.8 + 0.2 * np.tanh((rgb - 0.8) / 0.2))
    straight = np.where(a[..., None] > 1e-4, rgb / np.maximum(a[..., None], 1e-4), 0)
    out = np.dstack([_srgb(straight), a])
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def render_character(mod, frames=None, preview=False, quiet=True):
    """Render every frame of a character module in five directions and write the atlas and its metadata."""
    spec = dict(samples=40, density=2.2, target_z=None, bloom=1.0, outline=1.0, exposure=1.0, scene={}, dirs=DIR_DEG)
    spec.update(mod.SPEC)
    cid = spec['id']
    span = spec['span']                               # game pixels across one cell
    cell = int(round(span * spec['density'] / 2)) * 2
    if preview: spec['samples'] = max(8, spec['samples'] // 4)
    sc = new_scene(samples=spec['samples'], **spec['scene'])
    tz = spec['target_z'] if spec['target_z'] is not None else 0.35 * span / 10 / math.cos(ELEV)   # feet sit 85% down the cell
    project, ppu = aim_camera(span / 10, tz, cell)
    ax, ay = project((0, 0, 0))
    names = [f[0] for f in mod.FRAMES]
    todo = [f for f in mod.FRAMES if not frames or f[0] in frames]
    os.makedirs(TMP, exist_ok=True); os.makedirs(OUT_IMG, exist_ok=True); os.makedirs(OUT_META, exist_ok=True)
    dirs = spec['dirs']
    atlas = np.zeros((len(todo) * cell, len(dirs) * cell, 4), np.uint8)
    anchors = {}
    t0 = time.time()
    for fi, (fname, pose) in enumerate(todo):
        clear_models()
        root = node('root')
        mod.build(root, dict(pose))
        for di, deg in enumerate(dirs):
            root.rotation_euler = (0, 0, R(deg))
            bpy.context.view_layer.update()
            for o in bpy.data.objects:
                if o.name.startswith('A_'):
                    px, py = project(o.matrix_world.translation)
                    anchors.setdefault(o.name[2:].split('.')[0], {}).setdefault(fname, [None] * len(dirs))[di] = [round((px - ax) / ppu * 10, 1), round((py - ay) / ppu * 10, 1)]
            rgba, emit = _render_pair(os.path.join(TMP, f'{cid}_{fi}_{di}'), quiet)
            img = process(rgba, emit, cell, spec['bloom'], spec['outline'], spec['exposure'])
            atlas[fi * cell:(fi + 1) * cell, di * cell:(di + 1) * cell] = img
        print(f'  {cid}: {fname} done ({time.time() - t0:.0f}s)', flush=True)
    im = Image.fromarray(atlas, 'RGBA')
    if preview or frames:
        out = os.path.join(TMP, f'{cid}_preview.png')
        bgc = Image.new('RGBA', im.size, (46, 36, 44, 255)); bgc.alpha_composite(im)
        bgc = bgc.resize((bgc.width * 2, bgc.height * 2), Image.LANCZOS) if cell < 200 else bgc
        bgc.convert('RGB').save(out)
        print('preview:', out)
        return out
    im.save(os.path.join(OUT_IMG, f'{cid}.webp'), 'WEBP', quality=90, method=6, alpha_quality=95)
    meta = dict(id=cid, cell=cell, ax=round(ax, 2), ay=round(ay, 2), scale=round(ppu / 10, 4), frames=names, anchors=anchors)
    with open(os.path.join(OUT_META, f'{cid}.json'), 'w') as f: json.dump(meta, f)
    print(f'{cid}: {len(names)} frames, cell {cell}px, atlas {im.width}x{im.height}, {os.path.getsize(os.path.join(OUT_IMG, cid + ".webp")) // 1024} KB, {time.time() - t0:.0f}s')
    return meta
