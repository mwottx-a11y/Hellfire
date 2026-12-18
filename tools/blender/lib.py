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
OUTLINE = (0.012, 0.006, 0.014)  # linear RGB of the ink outline (classic look)
INK = '#2a1430'                  # ink of the chibi look (outline, inner lines, eye rims, brows): dark plum, not black

R = math.radians


# --------------------------------------------------------------------------------------------
# Scene
# --------------------------------------------------------------------------------------------
# Light rigs. 'classic' is the original moody rig; 'cute' is the chibi look (see STYLE.md): a warm key from the front,
# strong warm-gold rims from behind on both sides, and a deep-blue sky so shadows turn cool instead of muddy.
RIGS = {
    'classic': dict(rim='#bcd8ff', rim_strength=3.6, key='#fff0dc', key_strength=3.6, ambient='#8a7ab0', ambient_strength=0.5,
                    under='#ff9060', under_strength=0.35, key_angle=12),
    'cute': dict(rim='#ffc47e', rim_strength=5.0, key='#fff3e2', key_strength=3.4, ambient='#5464c8', ambient_strength=0.8,
                 under='#ff9a6a', under_strength=0.4, key_angle=24),
}
PASSES = ('use_pass_diffuse_color', 'use_pass_diffuse_direct', 'use_pass_diffuse_indirect', 'use_pass_glossy_color',
          'use_pass_glossy_direct', 'use_pass_glossy_indirect', 'use_pass_transmission_color', 'use_pass_transmission_direct',
          'use_pass_transmission_indirect', 'use_pass_emit', 'use_pass_z', 'use_pass_normal')


def new_scene(samples=40, rig='classic', passes=False, **kw):
    """Empty scene with the fixed, left/right symmetric lights of a rig (RIGS), overridable by keyword.
    passes=True also writes the light passes that the soft and toon looks post-process."""
    L = dict(RIGS[rig]); L.update(kw)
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
    if passes:
        vl = sc.view_layers[0]
        for a in PASSES: setattr(vl, a, True)
    w = bpy.data.worlds.new('w'); w.use_nodes = True; sc.world = w
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = hex2lin(L['ambient']); bg.inputs[1].default_value = L['ambient_strength']

    def sun(name, travel, color, strength, angle=12):
        d = bpy.data.lights.new(name, 'SUN'); d.energy = strength; d.color = hex2lin(color)[:3]; d.angle = R(angle)
        o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
        o.rotation_euler = Vector(travel).normalized().to_track_quat('-Z', 'Y').to_euler()
        return o
    sun('key', (0, 0.5, -1), L['key'], L['key_strength'], L['key_angle'])
    sun('rimL', (0.75, -0.8, -0.55), L['rim'], L['rim_strength'])
    sun('rimR', (-0.75, -0.8, -0.55), L['rim'], L['rim_strength'])
    sun('under', (0, 0.7, 0.5), L['under'], L['under_strength'], 40)   # faint warm bounce from the floor
    if passes:   # the rim lights also get their own pass ('Combined_rim') so the toon look can draw them as a crisp band
        sc.view_layers[0].lightgroups.add(name='rim')
        for n in ('rimL', 'rimR'): bpy.data.objects[n].lightgroup = 'rim'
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


def _finish(name, bm, material, parent, loc, rot, scale, smooth, subsurf, bevel, solidify, weld=True, recalc=True):
    if weld: bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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
# Faces (chibi look). A Face draws flat "decals" and ink strokes onto the front of an ellipsoid, like painting on it.
# Everything is laid out in 2D face coordinates (x, z) as seen from the front (-Y): x to the screen right, z up,
# measured from the ellipsoid centre, in Blender units. Each shape sits a hair above the previous one, so draw back to front.
# --------------------------------------------------------------------------------------------
def flat(color, rough=0.55, spec=0.15, emit=0.0):
    """Clean, unmottled material for face parts; emit > 0 adds a little self-light (keeps eye whites bright)."""
    return mat(color, rough, spec=spec, emit=color if emit else None, estr=emit, tex=0, ground=0)


def ellipse(cx, cz, a, b, n=40, rot=0.0):
    """Polygon of an ellipse in face coordinates (for Face.shape)."""
    t = np.linspace(0, math.tau, n, endpoint=False)
    x, z = a * np.cos(t), b * np.sin(t)
    c, s = math.cos(rot), math.sin(rot)
    return np.stack([cx + x * c - z * s, cz + x * s + z * c], -1)


def _area(p):
    x, z = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(z, -1)) - np.dot(z, np.roll(x, -1)))


def _ccw(p):
    p = np.asarray(p, float)
    return p[::-1].copy() if _area(p) < 0 else p


def _clip_half(poly, p0, p1):
    """Part of a polygon on the left of the directed line p0 -> p1 (one Sutherland-Hodgman step)."""
    p0 = np.asarray(p0, float); d = np.asarray(p1, float) - p0
    side = lambda q: d[0] * (q[1] - p0[1]) - d[1] * (q[0] - p0[0])
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        sa, sb = side(a), side(b)
        if sa >= 0: out.append(a)
        if (sa >= 0) != (sb >= 0): out.append(a + (b - a) * (sa / (sa - sb)))
    return np.array(out).reshape(-1, 2)


def _clip(poly, clipper):
    """Intersection of a polygon with a convex polygon."""
    poly = _ccw(poly); clipper = _ccw(clipper)
    for i in range(len(clipper)):
        if len(poly) < 3: break
        poly = _clip_half(poly, clipper[i], clipper[(i + 1) % len(clipper)])
    return poly


def _below(poly, p, slope, keep_below=True):
    """Clip a polygon by the line through p with the given slope (dz/dx), keeping the part below (or above) it."""
    a = np.array(p, float); b = a + (1.0, slope)
    return _clip_half(_ccw(poly), b, a) if keep_below else _clip_half(_ccw(poly), a, b)


def _densify(poly, step):
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        out += [a + (b - a) * j / k for j in range(k)]
    return np.array(out)


class Face:
    """Draw a face on the front of an ellipsoid (centre, radii) in `parent`'s local space. See the section comment."""
    STEP = 0.0045                      # height of one layer above the previous one

    def __init__(self, parent, centre=(0, 0, 0), radii=1.0, ink=INK):
        self.parent = parent
        self.c = np.array(centre, float)
        self.r = np.array((radii,) * 3 if np.isscalar(radii) else radii, float)
        self.d = 0.003
        self.ink = flat(ink, 0.7, spec=0.05)

    def at(self, x, z, d=0.0):
        """3D point on the front of the ellipsoid under face point (x, z), lifted d along the normal."""
        rx, ry, rz = self.r
        q = (x / rx) ** 2 + (z / rz) ** 2
        if q > 0.985:                                   # off the edge: pull back onto the rim
            k = math.sqrt(0.985 / q); x, z = x * k, z * k; q = 0.985
        y = -ry * math.sqrt(1 - q)
        n = np.array([x / rx ** 2, y / ry ** 2, z / rz ** 2]); n /= np.linalg.norm(n)
        return self.c + np.array([x, y, z]) + n * d

    def _lift(self):
        self.d += self.STEP
        return self.d

    def shape(self, poly, material, name='decal', rings=4, step=0.025):
        """Filled polygon [(x, z), ...] (convex or star-shaped around its centre) painted onto the surface."""
        poly = np.asarray(poly, float)
        if len(poly) < 3 or abs(_area(poly)) < 1e-6: return None
        poly = _densify(_ccw(poly), step)
        c = poly.mean(0); d = self._lift(); n = len(poly)
        bm = bmesh.new()
        mid = bm.verts.new(tuple(self.at(*c, d)))
        ring = [[bm.verts.new(tuple(self.at(*(c + (p - c) * k / rings), d))) for p in poly] for k in range(1, rings + 1)]
        for i in range(n):
            bm.faces.new((mid, ring[0][i], ring[0][(i + 1) % n]))
        for a, b in zip(ring[:-1], ring[1:]):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], b[i], b[j], a[j]))
        return _finish(name, bm, material, **_kw({}, parent=self.parent), weld=False, recalc=False)

    def stroke(self, pts, width, material=None, name='stroke', taper=(0.45, 1.0, 0.45), res=5):
        """Brush stroke through face points, `width` thick, tapered along its length (ink by default)."""
        P = spline(np.asarray(pts, float), res) if len(pts) > 2 else np.asarray(pts, float)
        t = np.linspace(0, 1, len(P))
        r = np.interp(t, np.linspace(0, 1, len(taper)), taper) * width / 2
        d = self._lift()
        P3 = [self.at(x, z, d + width * 0.08) for x, z in P]
        return tube(material or self.ink, P3, r, name=name, res=1, segs=10, parent=self.parent)

    # ---- features -----------------------------------------------------------------------------------------------
    def eye(self, x, z, w, h, iris='#ffb43a', iris2=None, glowing=0.0, pupil='#1e0c1a', look=(0.0, 0.0), lid=0.0, tilt=0.0,
            lower=0.0, slit=False, iris_size=0.8, pupil_size=0.5, shine=6.0, lash=1.0, sclera='#fffaf4', shade='#cfc6ec'):
        """A complete cute eye centred on (x, z), half-width w and half-height h.
        iris / iris2: upper and lower iris colours (iris2 defaults to a lighter iris); glowing > 0 makes the iris emissive.
        look: where the iris looks, -1..1 in x and z. lid: how far the upper lid closes (0 open .. 0.7 nearly shut);
        tilt: slant of the upper lid, > 0 drops the inner corner (angry, mean), < 0 drops the outer one (sad, sleepy).
        lower: how far the lower lid rises (smug, squinting). slit: a cat-like slit pupil. shine: highlight strength."""
        inward = 1.0 if x < 0 else -1.0                          # towards the nose
        top = (x, z + h * (1 - 2 * lid)); slope = -tilt * inward
        bot = (x, z - h * (1 - 2 * lower))
        clipped = lambda p, up=0.0, dn=0.0: _below(_below(p, (top[0], top[1] + up), slope), (bot[0], bot[1] - dn), 0, False)
        et, es, eb = 0.2 * w * lash + 0.02, 0.1 * w * lash + 0.012, 0.05 * w * lash + 0.008
        ink = clipped(ellipse(x, z + (et - eb) / 2, w + es, h + (et + eb) / 2), et, eb)
        # a little lash flick at the outer corner
        ztop = lambda px: min(top[1] + slope * (px - x), z + h * math.sqrt(max(0.0, 1 - ((px - x) / w) ** 2)))
        o = -inward
        if lash:
            self.shape(np.array([(x + o * w * 0.5, ztop(x + o * w * 0.5) + et * 0.7), (x + o * w * (1.08 + 0.22 * lash), ztop(x + o * w * 0.95) + et + h * 0.16 * lash),
                                 (x + o * w * 0.92, ztop(x + o * w * 0.92) - h * 0.28)]), self.ink, 'lash')
        self.shape(ink, self.ink, 'eye_ink')
        white = clipped(ellipse(x, z, w, h))
        if len(white) < 3: return
        self.shape(white, flat(sclera, 0.5, emit=0.3), 'sclera')
        if shade:
            self.shape(_below(white, (top[0], top[1] - h * 0.28), slope, False), flat(shade, 0.5, emit=0.2), 'lidshade')
        ix, iz = x + look[0] * w * 0.28, z - h * 0.06 + look[1] * h * 0.2
        iw, ih = w * iris_size, h * iris_size * 0.98
        ir = _clip(ellipse(ix, iz, iw, ih), white)
        light = iris2 or mix_hex(iris, '#fff6c0', 0.55)
        self.shape(ir, glow(iris, glowing) if glowing else flat(iris, 0.45, emit=0.25), 'iris')
        lower_iris = _clip(_below(ellipse(ix, iz, iw, ih), (ix, iz - ih * 0.12), 0.0), white)
        self.shape(lower_iris, glow(light, glowing * 1.3) if glowing else flat(light, 0.45, emit=0.35), 'iris2')
        pw, ph = (iw * 0.24, ih * 0.82) if slit else (iw * pupil_size, ih * pupil_size)
        self.shape(_clip(ellipse(ix, iz + ih * 0.04, pw, ph), white), flat(pupil, 0.4, spec=0.3), 'pupil')
        if shine:
            hl = glow('#ffffff', shine)
            self.shape(_clip(ellipse(ix - iw * 0.32, iz + ih * 0.36, w * 0.27, w * 0.27 * 1.1), white), hl, 'shine')
            self.shape(_clip(ellipse(ix + iw * 0.36, iz - ih * 0.42, w * 0.12, w * 0.12), white), hl, 'shine2')

    def closed(self, x, z, w, h, kind='>', width=None):
        """A shut eye drawn as one ink stroke: '>' or '<' (a squeezed wince; use '>' on the left eye and '<' on the right
        for >_<), '^' (happy), 'u' (peaceful, curved down) or '-' (flat)."""
        width = width or max(0.05, w * 0.34)
        if kind in '><':
            s = 1 if kind == '>' else -1
            pts = [(x - s * w * 0.8, z + h * 0.62), (x + s * w * 0.75, z + h * 0.02), (x - s * w * 0.8, z - h * 0.58)]
            self.stroke(pts, width, taper=(0.55, 1.0, 1.0, 0.55), res=1)
        elif kind == '^':
            self.stroke([(x - w, z - h * 0.3), (x - w * 0.45, z + h * 0.35), (x + w * 0.45, z + h * 0.35), (x + w, z - h * 0.3)], width)
        elif kind == 'u':
            self.stroke([(x - w, z + h * 0.2), (x - w * 0.45, z - h * 0.35), (x + w * 0.45, z - h * 0.35), (x + w, z + h * 0.2)], width)
        else:
            self.stroke([(x - w, z), (x + w, z)], width, res=1)

    def dizzy(self, x, z, w, h, turns=2.2, width=None, sclera='#fffaf4'):
        """A dazed swirl eye: a white eye with an ink spiral on it (a stunned or knocked-silly look)."""
        self.shape(ellipse(x, z, w * 1.06, h * 1.06), self.ink, 'eye_ink')
        self.shape(ellipse(x, z, w, h), flat(sclera, 0.5, emit=0.3), 'sclera')
        t = np.linspace(0, turns * math.tau, 48)
        k = 0.12 + 0.8 * t / t[-1]
        self.stroke(list(zip(x + w * k * np.cos(t), z + h * k * np.sin(t))), width or max(0.035, w * 0.17), taper=(0.6, 1.0, 1.0), res=1)

    def brow(self, x, z, w, angle=0.0, width=0.05, color=None, arch=0.12):
        """Eyebrow over the eye at x: angle > 0 drops the inner end (determined, angry), < 0 raises it (worried, sad)."""
        inward = 1.0 if x < 0 else -1.0
        a = (x + inward * w, z - angle * w); b = (x - inward * w, z + angle * w)
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + arch * w)
        self.stroke([a, m, b], width, flat(color, 0.7, spec=0.05) if color else None, 'brow', taper=(0.8, 1.0, 0.4))

    def mouth(self, x, z, w, h, kind='smile', fangs=0, tongue=True, teeth=False, curve=0.35, inside='#5c1830',
              tongue_color='#ff6f8e', width=None):
        """Mouth centred on (x, z), half-width w, depth h below the top lip.
        kind: 'smile' (ink line), 'cat' (an ω), 'frown', 'wavy' (flustered), 'open' (a D-shaped open smile; curve lifts
        its corners), 'o' (a round shout or gasp). fangs: 0, 1 or 2 little fangs hanging from the top lip;
        teeth: a row of teeth along the top lip."""
        width = width or max(0.04, w * 0.22)
        if kind == 'smile':
            return self.stroke([(x - w, z + h * curve), (x - w * 0.5, z - h * 0.3), (x + w * 0.5, z - h * 0.3), (x + w, z + h * curve)], width)
        if kind == 'frown':
            return self.stroke([(x - w, z - h * 0.4), (x - w * 0.5, z + h * 0.2), (x + w * 0.5, z + h * 0.2), (x + w, z - h * 0.4)], width)
        if kind == 'cat':
            return self.stroke([(x - w, z + h * 0.25), (x - w * 0.5, z - h * 0.35), (x, z + h * 0.05), (x + w * 0.5, z - h * 0.35), (x + w, z + h * 0.25)], width)
        if kind == 'wavy':
            n = 6
            return self.stroke([(x - w + 2 * w * i / n, z + (h * 0.22 if i % 2 else -h * 0.22)) for i in range(n + 1)], width, taper=(0.7, 1.0, 0.7), res=3)
        if kind == 'o':
            outline = ellipse(x, z - h * 0.5, w, h * 0.5)
            topz = lambda px: z
        else:   # 'open'
            t = np.linspace(math.pi, math.tau, 24, endpoint=False)
            bottom = np.stack([x + w * np.cos(t), z + h * np.sin(t)], -1)
            xs = np.linspace(w, -w, 16)
            topz = lambda px: z + curve * h * ((px - x) / w) ** 2 - curve * h * 0.35
            top = np.stack([x + xs, [topz(x + v) for v in xs]], -1)
            outline = np.vstack([bottom, top])
        c = outline.mean(0)
        e = 0.05 + w * 0.12
        self.shape(c + (outline - c) * np.array([1 + e / w, 1 + e / max(h, 1e-3)]), self.ink, 'mouth_ink')
        self.shape(outline, flat(inside, 0.6), 'mouth')
        if tongue:
            room = ellipse(x, z - h * 0.5, w * 0.94, h * 0.47) if kind == 'o' else ellipse(x, z, w * 0.95, h * 0.95)
            tg = _clip(ellipse(x + w * 0.12, z - h * 0.95, w * 0.62, h * 0.55), room)
            self.shape(tg, flat(tongue_color, 0.45, spec=0.35), 'tongue')
        white = flat('#fffaf2', 0.4, spec=0.3, emit=0.15)
        if teeth:
            xs = np.linspace(-w * 0.86, w * 0.86, 14)
            row = [(x + v, topz(x + v) + 0.005) for v in xs] + [(x + v, topz(x + v) - h * 0.26) for v in xs[::-1]]
            self.shape(np.array(row), white, 'teeth')
        for k in range(fangs):
            fx = x + (-w * 0.5 if fangs == 2 and k == 0 else w * 0.5 if fangs == 2 else -w * 0.4)
            fw = max(w * 0.17, 0.05); tz = topz(fx)
            self.shape(np.array([(fx - fw, tz + 0.01), (fx + fw, tz + 0.01), (fx + fw * 0.1, tz - fw * 2.1)]), white, 'fang')

    def blush(self, x, z, w, h, color='#ff8a9c', lines=0):
        """Cheek blush, optionally with a few hatched ink lines on it (lines=3 for the classic ///)."""
        self.shape(ellipse(x, z, w, h), flat(color, 0.6, emit=0.12), 'blush')
        for i in range(lines):
            px = x + (i - (lines - 1) / 2) * w * 0.55
            self.stroke([(px - w * 0.12, z - h * 0.45), (px + w * 0.12, z + h * 0.45)], max(0.022, w * 0.12), taper=(0.6, 1.0, 0.6), res=1)


def mix_hex(a, b, t):
    """Blend two hex colours (t = 0 gives a, 1 gives b)."""
    a, b = a.lstrip('#'), b.lstrip('#')
    return '#' + ''.join(f'{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}' for i in (0, 2, 4))


# --------------------------------------------------------------------------------------------
# Rendering and post-processing
# --------------------------------------------------------------------------------------------
def _read_exr(path):
    with OpenEXR.File(path, separate_channels=True) as f:
        ch = f.channels()
        return np.stack([np.asarray(ch[f'ViewLayer.Combined.{c}'].pixels, np.float32) for c in 'RGBA'], -1)


def _run(path, quiet=True):
    sc = bpy.context.scene
    sc.render.filepath = path
    if quiet:
        fd = os.dup(1); null = os.open(os.devnull, os.O_WRONLY); os.dup2(null, 1)
        try: bpy.ops.render.render(write_still=True)
        finally: os.dup2(fd, 1); os.close(null); os.close(fd)
    else:
        bpy.ops.render.render(write_still=True)


def _render(path, quiet=True):
    _run(path, quiet)
    out = _read_exr(path + '.exr')
    os.remove(path + '.exr')
    return out


def _render_passes(path, quiet=True):
    """One render of a scene made with passes=True. Returns {pass name: H x W x C float32}, e.g. 'Combined' (RGBA),
    'Diffuse Color', 'Diffuse Direct', ..., 'Emission', 'Depth'. Blender 5 writes each pass as its own EXR part."""
    _run(path, quiet)
    P = {}
    with OpenEXR.File(path + '.exr', separate_channels=True) as f:
        for part in f.parts:
            ch = part.channels
            keys = sorted(ch, key=lambda k: 'RGBAXYZV'.find(k[-1]))
            P[part.name().split('.', 1)[-1]] = np.stack([np.asarray(ch[k].pixels, np.float32) for k in keys], -1)
    os.remove(path + '.exr')
    return P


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


# Post-process of the chibi looks ('soft' and 'toon'); a character's SPEC['toon'] dict overrides any of these.
LOOK = dict(
    bands=((0.0, 0.52), (0.32, 0.84), (0.9, 1.08), (1.26, 1.3)),  # toon: (threshold, level) steps of the diffuse light, in key-light units
    soft=0.07,          # toon: half-width of each step (0 = hard cel edge)
    keep=0.15,          # toon: how much of the original light gradient survives under the bands (painterly)
    sat=1.12,           # saturation boost
    line=1.5,           # outline width in sheet pixels (the classic look is about 1)
    crease=0.32,        # depth jump (Blender units) that draws an inner ink line where one part overlaps another; 0 = none
    crease_alpha=0.75,  # opacity of the inner lines
    knee=(0.3, 0.9),    # emission brightness (luma) where bloom fades in: self-lit eye whites stay crisp, glows bloom
    rim=(0.42, 0.08, 0.75),  # toon: the rim lights become a crisp band: (threshold, half-width, brightness), in rim-light units
    rim_edge=(0.5, 0.18),    # toon: ... but only on surfaces turned away from the camera: (1 - facing ratio) threshold, half-width
)


def _luma(c):
    return c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722


def _disc_dilate(a, r):
    """Grey dilation of a 2D map by a disc of radius r pixels with an anti-aliased rim."""
    R = int(math.ceil(r + 0.5)); h, w = a.shape
    p = np.pad(a, R); out = a.copy()
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            k = min(1.0, r + 0.5 - math.hypot(dx, dy))
            if k > 0 and (dx or dy):
                out = np.maximum(out, p[R + dy:R + dy + h, R + dx:R + dx + w] * k)
    return out


def toon_curve(l, o):
    """Soft posterisation of light level l (in key-light units) into the bands of o (a LOOK dict)."""
    b = o['bands']; f = np.full_like(l, b[0][1])
    for (t, v), (_, v0) in zip(b[1:], b[:-1]):
        s = np.clip((l - t) / max(o['soft'], 1e-4) * 0.5 + 0.5, 0, 1)
        f = f + (v - v0) * s * s * (3 - 2 * s)
    return f * (1 - o['keep']) + l * o['keep']


def process_look(P, cell, look='toon', opts=None, bloom=1.0, outline=1.0, exposure=1.0, lkey=1.0, rim=None):
    """Light passes -> final straight-alpha sRGB uint8 cell for the 'soft' and 'toon' looks.
    Toon: the diffuse light (direct + indirect) minus the rim lights is posterised in luminance but keeps its hue, so the cool
    sky stays in the shadows; the rim lights (their own light group) come back as a crisp warm band (rim = (linear RGB,
    brightness of a surface facing them)); then albedo, gloss and emission are put back. Soft: the plain render. Inner ink lines come from depth jumps,
    the outline is a disc dilation of the alpha, and only bright emission blooms."""
    o = dict(LOOK); o.update(opts or {})
    A = np.clip(P['Combined'][..., 3], 0, 1)
    ia = (1 / np.maximum(A, 1e-4))[..., None]
    un = lambda k: P[k][..., :3] * ia if k in P else 0.0
    D = un('Diffuse Direct') + un('Diffuse Indirect')
    if look == 'toon':
        alb = un('Diffuse Color')
        Rd = np.minimum(un('Combined_rim') / np.maximum(alb, 0.04), D) if rim is not None and 'Combined_rim' in P else 0 * D
        D = D - Rd
        l = _luma(D) / lkey
        D = D * (toon_curve(l, o) / np.maximum(l, 0.03))[..., None]
        if rim is not None:
            t, w, b = o['rim']
            s = np.clip((_luma(Rd) / rim[1] - t) / max(w, 1e-4) * 0.5 + 0.5, 0, 1)
            if 'Normal' in P:     # fresnel: keep the band near the silhouette, not across faces lit by both rims
                N = P['Normal'][..., :3] * ia; N = N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-4)
                g = 1 + (N[..., 1] * math.cos(ELEV) - N[..., 2] * math.sin(ELEV))
                t2, w2 = o['rim_edge']
                s = s * np.clip((g - t2) / max(w2, 1e-4) * 0.5 + 0.5, 0, 1)
            D = D + (s * s * (3 - 2 * s))[..., None] * np.array(rim[0], np.float32) / max(_luma(np.array(rim[0])), 1e-4) * b * lkey
    rgb = (un('Diffuse Color') * D + un('Glossy Color') * (un('Glossy Direct') + un('Glossy Indirect'))
           + un('Transmission Color') * (un('Transmission Direct') + un('Transmission Indirect')) + un('Emission')) * exposure
    y = _luma(rgb)[..., None]
    rgb = np.maximum(y + (rgb - y) * o['sat'], 0) * A[..., None]
    lines = np.zeros_like(A)
    if o['crease'] > 0 and 'Depth' in P:
        Z = P['Depth'][..., 0]; op = A > 0.98
        for sh in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            lines = np.maximum(lines, (np.abs(Z - np.roll(Z, sh, (0, 1))) > o['crease']) & op & np.roll(op, sh, (0, 1)))
    ring = np.clip(_disc_dilate(A, o['line'] * SS), 0, 1) * outline
    rgb, A, lines, ring = _down(rgb, SS), _down(A[..., None], SS)[..., 0], _down(lines[..., None], SS)[..., 0], _down(ring[..., None], SS)[..., 0]
    emit = _down(P['Emission'][..., :3], SS) * exposure
    ink = np.array(hex2lin(INK)[:3], np.float32)
    k = (lines * o['crease_alpha'])[..., None]
    rgb = rgb * (1 - k) + ink * k * A[..., None]
    rgb = rgb + ((1 - A) * ring)[..., None] * ink
    a = A + (1 - A) * ring
    if bloom > 0:
        kn = o['knee']
        src = emit * np.clip((_luma(emit / np.maximum(A, 1e-3)[..., None]) - kn[0]) / (kn[1] - kn[0]), 0, 1)[..., None]
        g = (_blur(src, cell * 0.014) * 0.4 + _blur(src, cell * 0.045) * 0.3) * bloom
        rgb = rgb + g
        a = a + (1 - a) * np.clip(g.max(-1) * 0.9, 0, 1)
    rgb = np.where(rgb <= 0.8, rgb, 0.8 + 0.2 * np.tanh((rgb - 0.8) / 0.2))
    straight = np.where(a[..., None] > 1e-4, rgb / np.maximum(a[..., None], 1e-4), 0)
    out = np.dstack([_srgb(straight), a])
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def render_character(mod, frames=None, preview=False, quiet=True, look=None, capture=None):
    """Render every frame of a character module in five directions and write the atlas and its metadata."""
    spec = dict(samples=40, density=2.2, target_z=None, bloom=1.0, outline=1.0, exposure=1.0, scene={}, dirs=DIR_DEG, look='classic', toon={})
    spec.update(mod.SPEC)
    look = look or spec['look']                       # 'classic' (the original look), or the chibi 'toon' / 'soft'
    rig = 'classic' if look == 'classic' else 'cute'
    cid = spec['id']
    span = spec['span']                               # game pixels across one cell
    cell = int(round(span * spec['density'] / 2)) * 2
    if preview: spec['samples'] = max(8, spec['samples'] // 4)
    sc = new_scene(samples=spec['samples'], rig=rig, passes=look != 'classic', **spec['scene'])
    L = dict(RIGS[rig]); L.update(spec['scene'])
    lkey = float(_luma(np.array(hex2lin(L['key'])[:3]))) * L['key_strength'] / math.pi
    rim = (hex2lin(L['rim'])[:3], float(_luma(np.array(hex2lin(L['rim'])[:3]))) * L['rim_strength'] / math.pi)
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
            if look == 'classic':
                rgba, emit = _render_pair(os.path.join(TMP, f'{cid}_{fi}_{di}'), quiet)
                img = process(rgba, emit, cell, spec['bloom'], spec['outline'], spec['exposure'])
            else:
                P = _render_passes(os.path.join(TMP, f'{cid}_{fi}_{di}'), quiet)
                if capture: capture(fname, di, P, dict(cell=cell, lkey=lkey, rim=rim, spec=spec))
                img = process_look(P, cell, look, spec['toon'], spec['bloom'], spec['outline'], spec['exposure'], lkey, rim)
            atlas[fi * cell:(fi + 1) * cell, di * cell:(di + 1) * cell] = img
            edge = np.concatenate([img[:3, :, 3].ravel(), img[-3:, :, 3].ravel(), img[:, :3, 3].ravel(), img[:, -3:, 3].ravel()])
            if edge.max() > 8: print(f'  warning: {cid} {fname} direction {di} reaches the edge of its cell', flush=True)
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
