"""Camera study: one mock Cinder Vaults room, dressed with the game's own models, rendered from several candidate cameras.

    python study.py [--preview] [--land] [--port] [camera ids...]

Images go to $HF_TMP/study/<id>_<L|P>.png (L = phone landscape, P = phone portrait). The scene is a mock: it shows what a
camera would look like, not how the game would build it.
"""
import sys, os, math, random, importlib, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import *
from PIL import ImageDraw, ImageFont

X1, Y1 = 36, 32          # half-extents of the room floor, in units (1 unit = 10 game px)
WALL_H = 10.0
OY = 9.0                 # the fight is staged this far up the room, towards the back wall
VIEW = 84.4              # units across the long side of the screen: the game's current zoom on a phone

CAMERAS = [
    dict(id='B', name='High three-quarter', note='orthographic, 60° above the floor', type='ortho', elev=60, yaw=0, target=(0, 13, 2), target_p=(0, 2, 2)),
    dict(id='C', name='Classic three-quarter', note='orthographic, 42° above the floor', type='ortho', elev=42, yaw=0, target=(0, 10, 2), target_p=(0, 2, 2)),
    dict(id='D', name='Isometric', note='orthographic, turned 45°, 30° above the floor', type='ortho', elev=30, yaw=45, hide=['wallL'],
         target=(2, 9, 2), target_p=(0, 5, 2)),
    dict(id='E', name='Tilted perspective', note='perspective lens, 48° above the floor', type='persp', elev=48, yaw=0, fov=30,
         target=(0, 11, 2), target_p=(0, 3, 2)),
    dict(id='F', name='Low chase camera', note='perspective lens, 28° above the floor, behind the hero', type='persp', elev=28, yaw=0,
         fov=40, span=64, target=(0, 13, 2), target_p=(0, 16, 2)),
]


def stone(color, rough=0.85, tex=0.9):
    return mat(color, rough, tex=tex, ground=0)


def emissive(name, build):
    """Material whose emission comes from a small node graph: build(nodes.new, links.new, emission_node)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission')
    last = build(nt.nodes.new, nt.links.new, em) or em
    nt.links.new(last.outputs[0], out.inputs['Surface'])
    return m


def ramp(N, stops):
    r = N('ShaderNodeValToRGB'); el = r.color_ramp.elements
    while len(el) < len(stops): el.new(0.5)
    for e, (pos, col) in zip(el, stops): e.position = pos; e.color = hex2lin(col)
    return r


def lava_mat():
    def build(N, L, em):
        tc = N('ShaderNodeTexCoord'); n = N('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = 0.42; n.inputs['Detail'].default_value = 4.0; n.inputs['Roughness'].default_value = 0.62
        L(tc.outputs['Object'], n.inputs['Vector'])
        r = ramp(N, [(0.36, '#8a1a04'), (0.5, '#ff5a0a'), (0.6, '#ff9a1a'), (0.72, '#ffe46a')])
        L(n.outputs[0], r.inputs[0]); L(r.outputs[0], em.inputs[0])
        em.inputs[1].default_value = 2.6
    return emissive('lava', build)


def flame_mat():
    def build(N, L, em):
        tc = N('ShaderNodeTexCoord'); sep = N('ShaderNodeSeparateXYZ'); L(tc.outputs['Generated'], sep.inputs[0])
        r = ramp(N, [(0.0, '#fff2b0'), (0.3, '#ffc23a'), (0.62, '#ff6a14'), (1.0, '#d02a08')])
        L(sep.outputs['Z'], r.inputs[0]); L(r.outputs[0], em.inputs[0])
        em.inputs[1].default_value = 5.0
    return emissive('flame', build)


def portal_mat():
    def build(N, L, em):
        tc = N('ShaderNodeTexCoord'); sep = N('ShaderNodeSeparateXYZ'); L(tc.outputs['Generated'], sep.inputs[0])
        r = ramp(N, [(0.0, '#fff0a8'), (0.45, '#ffb030'), (1.0, '#c0440c')])
        L(sep.outputs['Z'], r.inputs[0]); L(r.outputs[0], em.inputs[0])
        em.inputs[1].default_value = 3.2
    return emissive('portal', build)


def abyss_mat():
    """The void under the room: near-black rock with a web of glowing cracks that fades with distance."""
    def build(N, L, em):
        geo = N('ShaderNodeNewGeometry'); v = N('ShaderNodeTexVoronoi'); v.feature = 'DISTANCE_TO_EDGE'
        v.inputs['Scale'].default_value = 0.15
        L(geo.outputs['Position'], v.inputs['Vector'])
        r = ramp(N, [(0.0, '#ff7a1a'), (0.02, '#8a2a06'), (0.05, '#000000')])
        L(v.outputs['Distance'], r.inputs[0])
        ln = N('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; L(geo.outputs['Position'], ln.inputs[0])
        fade = N('ShaderNodeMapRange'); L(ln.outputs['Value'], fade.inputs[0])
        fade.inputs[1].default_value = 60; fade.inputs[2].default_value = 260; fade.inputs[3].default_value = 0.16; fade.inputs[4].default_value = 0.0
        L(r.outputs[0], em.inputs[0]); L(fade.outputs[0], em.inputs[1])
    return emissive('abyss', build)


def ghost_mat(color, strength, alpha):
    """Flat see-through glow for floor markers (attack warnings)."""
    def build(N, L, em):
        em.inputs[0].default_value = hex2lin(color); em.inputs[1].default_value = strength
        tr = N('ShaderNodeBsdfTransparent'); mix = N('ShaderNodeMixShader'); mix.inputs[0].default_value = alpha
        L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2])
        return mix
    return emissive(f'ghost{color}{alpha}', build)


def point(name, loc, color, power, size=0.8):
    d = bpy.data.lights.new(name, 'POINT'); d.energy = power; d.color = hex2lin(color)[:3]; d.shadow_soft_size = size
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o); o.location = loc
    return o


# --------------------------------------------------------------------------------------------
# Room
# --------------------------------------------------------------------------------------------
def build_floor(holes):
    tints = [stone(c) for c in ('#4e3c44', '#44343e', '#3f3039', '#534044', '#483940')]
    C = 2.0; nx, ny = int(2 * X1 / C), int(2 * Y1 / C)

    def hole(i, j):
        x, y = -X1 + (i + 0.5) * C, -Y1 + (j + 0.5) * C
        return any(a <= x <= b and c <= y <= d for a, b, c, d in holes)
    used = [[hole(i, j) for j in range(ny)] for i in range(nx)]
    for i in range(nx):
        for j in range(ny):
            if used[i][j]: continue
            w, h = random.choice([(1, 1), (2, 1), (1, 2), (2, 2), (2, 2), (3, 2), (2, 3), (3, 3)])
            while w > 1 and (i + w > nx or any(used[i + a][j] for a in range(w))): w -= 1
            while h > 1 and (j + h > ny or any(used[i + a][j + b] for a in range(w) for b in range(h))): h -= 1
            for a in range(w):
                for b in range(h): used[i + a][j + b] = True
            box(random.choice(tints), (w * C - 0.14, h * C - 0.14, 0.5), name='slab', bevel=0.07,
                loc=(-X1 + (i + w / 2) * C, -Y1 + (j + h / 2) * C, -0.25 + random.uniform(-0.05, 0.03)))
    # the platform the room stands on, with a dressed front face
    box(stone('#20151a'), (2 * X1 + 0.3, 2 * Y1 + 0.3, 14), name='base', loc=(0, 0, -7.5))
    face = [stone(c) for c in ('#3a272e', '#33222a', '#402b30')]
    for row in range(5):
        x = -X1 - 0.2 + (row % 2) * 2.5
        while x < X1:
            w = min(random.uniform(4.5, 7), X1 + 0.2 - x)
            box(random.choice(face), (w - 0.15, 0.6, 2.25), name='face', bevel=0.1, loc=(x + w / 2, -Y1 - 0.2, -1.75 - row * 2.4))
            x += w
    box(stone('#7d5a4c'), (2 * X1 + 1.0, 1.0, 0.7), name='lip', bevel=0.12, loc=(0, -Y1 - 0.25, -0.3))
    lava = lava_mat()
    for a, b, c, d in holes:
        box(lava, (b - a, d - c, 0.1), name='lava', loc=((a + b) / 2, (c + d) / 2, -0.42))
        point('lavaL', ((a + b) / 2, (c + d) / 2, 2.0), '#ff6a1a', 2600, 3.0)


def brick_wall(name, length, depth, height, loc, rot_z=0.0, door=None):
    """A wall of big stone blocks running along local X, centred on `loc`. `door` = (half width, height) leaves an opening."""
    root = node(name, loc=loc, rot=(0, 0, rot_z))
    tints = [stone(c) for c in ('#5a3e42', '#513840', '#62454a', '#4a333c')]
    rh = 1.7; rows = int(height / rh)
    for r in range(rows):
        x = -length / 2 - (r % 2) * 2.2
        while x < length / 2:
            w = random.uniform(3.6, 6.0)
            a, b = max(x, -length / 2), min(x + w, length / 2)
            x += w
            if b - a < 0.4: continue
            if door and a < door[0] + 0.8 and b > -door[0] - 0.8 and r * rh < door[1] + 0.6:
                continue
            box(random.choice(tints), (b - a - 0.12, depth, rh - 0.12), name='brick', bevel=0.12, parent=root, loc=((a + b) / 2, 0, r * rh + rh / 2))
    box(stone('#8a6654'), (length + 0.5, depth + 0.5, 0.7), name='cap', bevel=0.12, parent=root, loc=(0, 0, rows * rh + 0.3))
    box(stone('#261a20'), (length - 0.3, depth - 0.5, rows * rh), name='core', parent=root, loc=(0, 0, rows * rh / 2))
    return root


def build_walls():
    back = brick_wall('wallB', 2 * X1 + 6, 3.0, WALL_H, (0, Y1 + 1.5, 0), door=(4.0, 8.6))
    brick_wall('wallL', 2 * Y1, 3.0, WALL_H, (-X1 - 1.5, 0, 0), math.pi / 2)
    brick_wall('wallR', 2 * Y1, 3.0, WALL_H, (X1 + 1.5, 0, 0), math.pi / 2)
    # arched doorway with a burning exit
    trim = stone('#8a6654'); yf = Y1 + 1.5
    for i in range(11):
        a = i / 10 * math.pi
        box(trim, (1.5, 3.5, 1.52), name='arch', bevel=0.12, loc=(4.8 * math.cos(a), yf, 4.5 + 4.8 * math.sin(a)), rot=(0, -a, 0))
    for s in (-1, 1):
        for k in range(3):
            box(trim, (1.5, 3.5, 1.45), name='jamb', bevel=0.12, loc=(s * 4.8, yf, 0.75 + k * 1.5))
    arc = [(4.1 * math.cos(i / 16 * math.pi), 4.5 + 4.1 * math.sin(i / 16 * math.pi)) for i in range(17)]
    plate(portal_mat(), [(-4.1, 0), (4.1, 0)] + arc, 0.1, name='portal', loc=(0, Y1 + 1.0, 0))
    point('doorL', (0, Y1 - 3.5, 3.5), '#ffb040', 5200, 2.0)
    # pillars with a glowing glyph, banners, wall torches
    glyph = glow('#ff8a2a', 3.5)
    for x in (-30, -18, 18, 30):
        box(stone('#6a4c50'), (2.6, 1.3, WALL_H + 0.9), name='pillar', bevel=0.15, loc=(x, Y1 - 0.4, (WALL_H + 0.9) / 2))
        box(trim, (3.2, 1.8, 0.7), name='pcap', bevel=0.12, loc=(x, Y1 - 0.45, WALL_H + 1.0))
        box(trim, (3.2, 1.8, 0.8), name='pbase', bevel=0.12, loc=(x, Y1 - 0.45, 0.4))
        plate(glyph, [(0, -0.9), (0.6, 0), (0, 0.9), (-0.6, 0)], 0.1, name='glyph', loc=(x, Y1 - 1.08, 5.6))
    cloth = mat('#8a1c24', 0.9, tex=0.6, ground=0); gold = mat('#e8c27a', 0.35, metal=0.8, tex=0, ground=0)
    for x in (-10.5, 10.5):
        surface(cloth, lambda u, v, x=x: (x + (u - 0.5) * 3.0, Y1 - 0.25 - 0.12 * math.sin(v * 5 + u * 2), 9.4 - v * 5.2 - (0.5 - abs(u - 0.5)) * 1.2 * (v > 0.99)),
                nu=8, nv=12, thickness=0.06, name='banner')
        plate(gold, [(0, -0.8), (0.55, 0), (0, 0.8), (-0.55, 0)], 0.06, name='crest', loc=(x, Y1 - 0.42, 7.0))
        limb(gold, (x - 1.8, Y1 - 0.3, 9.5), (x + 1.8, Y1 - 0.3, 9.5), 0.12)
    for x in (-24, 24):
        limb(mat('#2a2026', 0.5, metal=0.7, ground=0), (x, Y1, 5.2), (x, Y1 - 0.9, 5.8), 0.14)
        flame((x, Y1 - 0.95, 5.9), 0.55)
        point('torch', (x, Y1 - 2.0, 6.4), '#ff9a3a', 1500, 0.6)


def flame(loc, s=1.0):
    prof = [(0.02, 0.0), (0.5, 0.25), (0.72, 0.8), (0.6, 1.5), (0.34, 2.3), (0.14, 2.9), (0.0, 3.3)]
    lathe(flame_mat(), [(r * s, z * s) for r, z in prof], name='flame', segs=18, loc=loc,
          deform=lambda x, y, z, a, i: (x + 0.16 * s * math.sin(z * 2.4 / s), y + 0.1 * s * math.cos(z * 1.9 / s), z))


def brazier(x, y):
    iron = mat('#3a2e34', 0.45, metal=0.75, tex=0.5, ground=0)
    lathe(stone('#6a5458'), [(1.15, 0), (1.15, 0.35), (0.6, 0.6), (0.5, 1.7), (0.75, 1.95)], name='stand', loc=(x, y, 0))
    lathe(iron, [(0.5, 1.9), (1.15, 2.1), (1.5, 2.7), (1.42, 2.78), (1.0, 2.5), (0.0, 2.4)], name='bowl', loc=(x, y, 0))
    ball(glow('#ff5a14', 3.0), (1.0, 1.0, 0.3), name='coals', loc=(x, y, 2.55))
    flame((x, y, 2.6), 1.0)
    point('brazier', (x, y, 4.6), '#ff8a30', 5200, 1.0)


def pot(x, y, s=1.0):
    clay = mat(random.choice(['#6a4438', '#5a3a36', '#74503e']), 0.75, tex=0.8, ground=0.2)
    lathe(clay, [(0.5 * s, 0), (0.95 * s, 0.6 * s), (1.0 * s, 1.2 * s), (0.6 * s, 1.9 * s), (0.5 * s, 2.1 * s), (0.66 * s, 2.3 * s), (0.5 * s, 2.3 * s)], name='pot', loc=(x, y, 0))
    torus(mat('#c06a2a', 0.6, ground=0), 0.92 * s, 0.07 * s, name='band', loc=(x, y, 1.45 * s))


def floor_marks():
    # the summoning circle in the middle of the room
    ink = glow('#ff7a2a', 0.9)
    for r in (8.6, 7.6):
        torus(ink, r, 0.07, name='rune', segs=72, msegs=6, loc=(0, OY, 0.06), scale=(1, 1, 0.3))
    pts = [(7.6 * math.sin(i * 0.8 * math.pi), OY + 7.6 * math.cos(i * 0.8 * math.pi)) for i in range(6)]
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        limb(ink, (ax, ay, 0.06), (bx, by, 0.06), 0.06, name='rune')
    # an attack warning on the floor: the thing the camera must keep readable
    tx, ty, tr = -4.5, OY - 1.5, 5.6
    lathe(ghost_mat('#ff3a1a', 1.4, 0.16), [(0.01, 0), (tr, 0)], name='warn', segs=48, loc=(tx, ty, 0.1))
    torus(glow('#ff4a22', 4.0), tr, 0.1, name='warnring', segs=64, msegs=6, loc=(tx, ty, 0.12), scale=(1, 1, 0.4))


def actor(modname, frame, x, y, look=None, deg=0.0, z=0.0):
    """Stand a character model in the room. `look` = (x, y) to face, or `deg` as in the sprite sheets (0 faces the camera)."""
    mod = importlib.import_module('chars.' + modname)
    pose = dict(next(p for n, p in mod.FRAMES if n == frame))
    if look: deg = math.degrees(math.atan2(look[0] - x, -(look[1] - y)))
    root = node('actor_' + modname, loc=(x, y, z), rot=(0, 0, R(deg)))
    mod.build(root, pose)
    return root


def cast():
    hero = (0.0, OY - 3.0)
    w = actor('wick', 'attack', *hero, look=(5, OY - 1.5))
    hand = next(o for o in w.children_recursive if o.name.startswith('A_hand'))
    grip = node('grip', hand, rot=(0, -0.55, R(-78)))
    importlib.import_module('chars.gear').build(grip, dict(kind='blade'))
    actor('imp', 'attack', 5.2, OY - 1.4, look=hero)
    actor('imp', 'walk1', -9.5, OY - 10.5, look=hero)
    actor('imp', 'windup', 9.5, OY - 10.0, look=hero)
    actor('brute', 'windup', -11.5, OY + 2.0, look=(-4.5, OY - 1.5))
    actor('wisp', 'attack', 15.0, OY + 9.0, look=hero)
    actor('wisp', 'idle', -19.0, OY + 11.0, look=hero)
    actor('hound', 'walk2', 17.5, OY - 13.0, look=hero)
    actor('hound', 'windup', -22.0, OY - 9.0, look=hero)
    actor('bloat', 'walk1', 3.0, OY + 11.5, look=hero)
    actor('imp', 'walk3', -4.0, -17.0, look=hero)
    actor('hound', 'walk0', -12.0, -25.0, look=hero)
    actor('brute', 'walk1', -24.0, -22.0, look=hero)
    # a volley of cinders on its way to the hero
    shot = glow('#ffb03a', 9.0)
    for k in range(5):
        t = 0.2 + k * 0.16
        ball(shot, 0.42, name='shot', loc=(15 + (hero[0] - 15) * t, OY + 9 + (hero[1] - OY - 9) * t + math.sin(k * 2.1) * 0.9, 1.7))


def build_room():
    random.seed(11)
    holes = [(20, 30, OY - 6, OY + 2), (-32, -24, OY + 8, OY + 16), (-24, -20, OY + 12, OY + 16), (4, 16, -28, -20), (4, 8, -20, -16)]
    build_floor(holes)
    build_walls()
    for x, y in ((-27, OY - 15), (27, OY - 15), (-13, Y1 - 4.5), (13, Y1 - 4.5), (-18, -27), (26, -26)): brazier(x, y)
    for x, y, s in ((-33.5, Y1 - 2.5, 1.0), (-31.2, Y1 - 1.8, 0.75), (33.2, OY + 6.5, 1.0), (32.5, -8.5, 0.85), (-33.8, OY - 3.0, 0.9), (22.5, Y1 - 2.2, 0.8),
                    (-33.0, -29.0, 1.0), (-30.6, -29.8, 0.7), (33.4, -29.5, 0.9), (-8.0, -29.6, 0.8)): pot(x, y, s)
    floor_marks()
    cast()
    box(abyss_mat(), (2400, 2400, 0.2), name='abyss', loc=(0, 0, -15))


# --------------------------------------------------------------------------------------------
# Cameras and output
# --------------------------------------------------------------------------------------------
def aim(cam, w, h):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    co = sc.camera; c = co.data
    yaw, elev = R(cam['yaw']), R(cam['elev'])
    d = Vector((math.sin(yaw) * math.cos(elev), math.cos(yaw) * math.cos(elev), -math.sin(elev)))
    tgt = Vector(cam.get('target_p' if h > w else 'target', cam.get('target', (0, 0, 2))))
    span = cam.get('span', VIEW)
    c.sensor_fit = 'AUTO'; c.clip_start = 1.0; c.clip_end = 4000
    if cam['type'] == 'ortho':
        c.type = 'ORTHO'; c.ortho_scale = span; dist = 400
    else:
        c.type = 'PERSP'; c.angle = R(cam['fov']); dist = span / 2 / math.tan(R(cam['fov']) / 2)
    co.location = tgt - d * dist
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    hide = set(cam.get('hide', []))
    for o in bpy.data.objects:
        top = o
        while top.parent: top = top.parent
        o.hide_render = top.name in hide or (o.name.startswith('torch') and False)


def finish(rgba, emit, label, sub):
    h, w = rgba.shape[:2]
    rgb = rgba[..., :3] * 1.0
    s = max(w, h)
    rgb = rgb + lib._blur(emit, s * 0.0035) * 0.32 + lib._blur(emit, s * 0.013) * 0.22
    rgb = np.where(rgb <= 0.8, rgb, 0.8 + 0.2 * np.tanh((rgb - 0.8) / 0.2))
    yy, xx = np.mgrid[0:h, 0:w]
    r2 = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2) * 2
    rgb = rgb * (1 - 0.42 * np.clip(r2, 0, 1))[..., None]
    im = Image.fromarray((lib._srgb(rgb) * 255 + 0.5).astype(np.uint8), 'RGB')
    d = ImageDraw.Draw(im, 'RGBA')
    try:
        f1 = ImageFont.truetype('DejaVuSans-Bold.ttf', int(s * 0.021)); f2 = ImageFont.truetype('DejaVuSans.ttf', int(s * 0.013))
    except OSError:
        f1 = f2 = ImageFont.load_default()
    pad = int(s * 0.012)
    tw = max(d.textlength(label, font=f1), d.textlength(sub, font=f2))
    d.rounded_rectangle((pad, pad, pad * 3 + tw, pad * 3 + int(s * 0.04)), radius=pad, fill=(10, 6, 10, 190))
    d.text((pad * 2, pad * 1.6), label, font=f1, fill=(255, 226, 170, 255))
    d.text((pad * 2, pad * 1.9 + int(s * 0.023)), sub, font=f2, fill=(220, 200, 210, 255))
    return im


def main():
    args = sys.argv[1:]
    preview = '--preview' in args
    ids = [a for a in args if not a.startswith('--')]
    shapes = [s for s, f in (('L', '--land'), ('P', '--port')) if f in args] or ['L', 'P']
    sc = new_scene(samples=24 if preview else 96, key='#fff0e0', key_strength=2.4, rim='#a8b8ff', rim_strength=2.2,
                   ambient='#6a5a98', ambient_strength=0.3)
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.05 if preview else 0.012
    sc.cycles.sample_clamp_indirect = 6.0
    bpy.data.objects['under'].hide_render = True; bpy.data.objects['under'].data.energy = 0
    for n in ('rimL', 'rimR'): bpy.data.objects[n].data.use_shadow = False      # rim light only; the walls must not shade the room
    build_room()
    out = os.path.join(lib.TMP, 'study'); os.makedirs(out, exist_ok=True)
    k = 0.5 if preview else 1.0
    for cam in CAMERAS:
        if ids and cam['id'] not in ids: continue
        for shape in shapes:
            w, h = (1688, 780) if shape == 'L' else (780, 1688)
            w, h = int(w * k) // 2 * 2, int(h * k) // 2 * 2
            t0 = time.time()
            aim(cam, w, h)
            rgba, emit = lib._render_pair(os.path.join(out, f'tmp_{cam["id"]}{shape}'))
            im = finish(rgba, emit, f'{cam["id"]} · {cam["name"]}', cam['note'])
            path = os.path.join(out, f'{cam["id"]}_{shape}.png'); im.save(path)
            print(f'{path}  {time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
