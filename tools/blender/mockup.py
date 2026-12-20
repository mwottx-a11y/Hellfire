"""Look test for the environment kit: composites one room per biome in the game's projection, without the game.

    python mockup.py [biome ...] [--scale=2] [--raw]       -> $HF_TMP/review/mock_<biome>.png
    python mockup.py --sheet                               -> $HF_TMP/review/props_sheet.png (every prop frame)

Needs only numpy and pillow. It tiles assets/env/floor_<b>.webp on the floor, shears wall_<b> onto the north and east
walls and cliff_<b> under the south and west edges (screen_x = (x + y) * 0.7071, screen_y = (y - x) * 0.3536 - z * 0.866),
stands the prop sprites (and two characters for scale) on it, then darkens it the way the game's lighting pass does:
an ambient veil with holes around the lights, plus a little coloured bloom. A mock-up, not the game's renderer.
Reads the webp files if they exist, else the previews in $HF_TMP/env/.
"""
import sys, os, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TMP = os.environ.get('HF_TMP', '/tmp/hellfire-blender')
IX, IY, IZ = 0.7071, 0.3536, 0.866
T = 48

BIOME = {
    'hub': dict(ambient='#0a0510', ambientA=0.42, abyss0='#0c0608', abyss1='#2a120c', fireLight='#ff8a3a', wallTop='#7a5a48', fire='#ffb347'),
    'vaults': dict(ambient='#0b0410', ambientA=0.47, abyss0='#100306', abyss1='#3a0d05', fireLight='#ff7a2a', wallTop='#6d4a44', fire='#ffb347'),
    'choir': dict(ambient='#020a12', ambientA=0.47, abyss0='#020b10', abyss1='#06303a', fireLight='#5ce8e0', wallTop='#4f7a7e', fire='#7ff0e8'),
    'court': dict(ambient='#06030e', ambientA=0.47, abyss0='#05030c', abyss1='#1d0f38', fireLight='#b070ff', wallTop='#5a4668', fire='#d890ff'),
    # Circles II and III (CIRCLES.md)
    'warrens': dict(ambient='#0c0804', ambientA=0.47, abyss0='#0c0804', abyss1='#3a2410', fireLight='#ffb040', wallTop='#8a7454', fire='#ffd060'),
    'gloam': dict(ambient='#020a04', ambientA=0.47, abyss0='#020804', abyss1='#10301a', fireLight='#9aff4a', wallTop='#4e6a4a', fire='#c0ff6a'),
    'rime': dict(ambient='#040a14', ambientA=0.47, abyss0='#030810', abyss1='#0e2a44', fireLight='#8ad8ff', wallTop='#7a90a8', fire='#bfeaff'),
    'dunes': dict(ambient='#0a0604', ambientA=0.47, abyss0='#0a0604', abyss1='#2a1c0c', fireLight='#5a8aff', wallTop='#9a8060', fire='#8ab0ff'),
    'maw': dict(ambient='#0e0206', ambientA=0.47, abyss0='#0e0206', abyss1='#3a0814', fireLight='#ff5a78', wallTop='#8a3a48', fire='#ff8aa0'),
    'lightless': dict(ambient='#04040a', ambientA=0.5, abyss0='#020204', abyss1='#10101e', fireLight='#d8d8ff', wallTop='#44445a', fire='#ffffff'),
}


def rgb(h, a=None):
    h = h.lstrip('#'); c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255
    return c


def load_env(kind, b):
    p = os.path.join(ROOT, 'assets', 'env', f'{kind}_{b}.webp')
    if not os.path.exists(p): p = os.path.join(TMP, 'env', f'{kind}_{b}.png')
    return np.asarray(Image.open(p).convert('RGBA'), np.float32) / 255


def bilinear(img, u, v, wrap_x=True, wrap_y=True):
    h, w = img.shape[:2]
    u = u - 0.5; v = v - 0.5
    x0 = np.floor(u).astype(int); y0 = np.floor(v).astype(int); tx = (u - x0)[..., None]; ty = (v - y0)[..., None]
    fx = (lambda a: a % w) if wrap_x else (lambda a: np.clip(a, 0, w - 1))
    fy = (lambda a: a % h) if wrap_y else (lambda a: np.clip(a, 0, h - 1))
    a, b_ = img[fy(y0), fx(x0)], img[fy(y0), fx(x0 + 1)]
    c, d = img[fy(y0 + 1), fx(x0)], img[fy(y0 + 1), fx(x0 + 1)]
    return (a * (1 - tx) + b_ * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def over(dst, src, mask=None):
    a = src[..., 3:4] if mask is None else src[..., 3:4] * mask[..., None]
    dst[..., :3] = dst[..., :3] * (1 - a) + src[..., :3] * a


def sprite(pid):
    meta = json.load(open(os.path.join(HERE, 'meta', pid + '.json')))
    im = Image.open(os.path.join(ROOT, 'assets', 'sprites', pid + '.webp')).convert('RGBA')
    return meta, im


def frame(meta, im, name, col=0):
    i = meta['frames'].index(name); c = meta['cell']
    return im.crop((col * c, i * c, col * c + c, i * c + c))


def room(b, s=2.0, raw=False, nx=9, ny=7):
    B = BIOME[b]
    X1, Y1 = nx * T, ny * T
    WALL_H, CLIFF = 120, 104
    ox, oy = 50, X1 * IY + WALL_H * IZ + 40                   # screen offset of the world origin, in game px
    W = int(((X1 + Y1) * IX + 100) * s); H = int((oy + Y1 * IY + CLIFF * IZ + 30) * s)
    cy_, cx_ = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    sx = cx_ / s - ox; sy = cy_ / s - oy
    out = np.zeros((H, W, 3), np.float32)
    g = np.clip(cy_ / H, 0, 1)[..., None]
    out[:] = rgb(B['abyss0']) * (1 - g) + rgb(B['abyss1']) * g
    floor, wall, cliff = load_env('floor', b), load_env('wall', b), load_env('cliff', b)
    fk = floor.shape[1] / 192; wk = wall.shape[1] / 96; ck = cliff.shape[1] / 96
    # cliffs under the south and west edges
    x = sx / IX - Y1; d = (sy - (Y1 - x) * IY) / IZ
    m = (x >= 0) & (x <= X1) & (d >= 0) & (d < CLIFF)
    src = bilinear(cliff, x * ck, d * ck, True, False); over(out, src, m.astype(np.float32))
    y = sx / IX; d = (sy - y * IY) / IZ
    m = (y >= 0) & (y <= Y1) & (d >= 0) & (d < CLIFF)
    src = bilinear(cliff, y * ck, d * ck, True, False); src[..., :3] *= 0.8; over(out, src, m.astype(np.float32))
    # floor
    fx = (sx / IX - sy / IY) / 2; fy = (sx / IX + sy / IY) / 2
    m = (fx >= 0) & (fx <= X1) & (fy >= 0) & (fy <= Y1)
    src = bilinear(floor, fx * fk, fy * fk)
    # the walls' contact shadow on the floor
    sh = 1 - 0.35 * np.exp(-np.minimum(fy, X1 - fx) / 14)
    src[..., :3] *= sh[..., None]
    over(out, src, m.astype(np.float32))
    # north wall (faces south) and east wall (faces west), with a plain coping band on top
    xw = sx / IX; zw = (-sy - xw * IY) / IZ
    m = (xw >= 0) & (xw <= X1) & (zw >= 0) & (zw < WALL_H)
    src = bilinear(wall, xw * wk, (WALL_H - zw) * wk, True, False); over(out, src, m.astype(np.float32))
    yw = sx / IX - X1; zw2 = ((yw - X1) * IY - sy) / IZ
    m2 = (yw >= 0) & (yw <= Y1) & (zw2 >= 0) & (zw2 < WALL_H)
    src = bilinear(wall, yw * wk, (WALL_H - zw2) * wk, True, False); src[..., :3] *= 0.78; over(out, src, m2.astype(np.float32))
    cap = ((xw >= -6) & (xw <= X1 + 6) & (zw >= WALL_H) & (zw < WALL_H + 7)) | ((yw >= -6) & (yw <= Y1) & (zw2 >= WALL_H) & (zw2 < WALL_H + 7))
    out[cap] = rgb(B['wallTop']) * 0.75
    img = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGB').convert('RGBA')

    def scr(x, y, z=0):
        return ((x + y) * IX + ox) * s, ((y - x) * IY - z * IZ + oy) * s

    def place(pid, name, x, y, mirror=False):
        meta, im = sprite(pid)
        f = frame(meta, im, name)
        k = s / meta['scale']
        f = f.resize((max(1, round(f.width * k)), max(1, round(f.height * k))), Image.LANCZOS)
        ax, ay = meta['ax'] * k, meta['ay'] * k
        if mirror:
            f = f.transpose(Image.FLIP_LEFT_RIGHT); ax = f.width - ax
        px, py = scr(x, y)
        items.append((py, f, (round(px - ax), round(py - ay)), meta, name, (x, y)))

    items = []
    lights = []
    for i, x in enumerate((1.5, 4.5, 7.5)):
        place(f'column_{b}', 'a', x * T, 0)
    for y in (2.5, 5.0):
        place(f'column_{b}', 'a', X1, y * T, mirror=True)
    place(f'pillar_{b}', 'a', 2.5 * T, 2.5 * T)
    place(f'pillar_{b}', 'b', 6.5 * T, 4.5 * T)
    for x, y in ((3.2, 1.0), (8.0, 6.0)):
        place(f'brazier_{b}', 'a', x * T, y * T); lights.append((x * T, y * T, 190, 0.95))
    for v, (x, y) in zip(('v0', 'v1', 'v2', 'v1'), ((0.55, 0.6), (1.25, 0.5), (8.45, 1.2), (0.6, 6.3))):
        place(f'urn_{b}', v, x * T, y * T)
    for k, (x, y) in enumerate(((3.6, 5.6), (1.2, 4.3), (5.6, 2.2), (7.6, 2.6), (4.6, 6.3), (2.2, 6.0))):
        place(f'decor_{b}', f'd{k}', x * T, y * T)
    if os.path.exists(os.path.join(HERE, 'meta', 'wick.json')):
        place('wick', 'idle', 4.6 * T, 3.9 * T); lights.append((4.6 * T, 3.9 * T, 130, 0.7))
        place('imp', 'idle', 6.0 * T, 6.0 * T)
        place('brute', 'idle', 5.2 * T, 1.6 * T)
    items.sort(key=lambda t: t[0])
    for _, f, pos, meta, name, (x, y) in items:
        img.alpha_composite(f, pos)
        if 'fire' in meta.get('anchors', {}):
            fx_, fy_ = meta['anchors']['fire'][name][0]
            px, py = scr(x, y)
            cx, cy = px + fx_ * s, py + fy_ * s
            dr = ImageDraw.Draw(img, 'RGBA')
            col = tuple(int(c * 255) for c in rgb(B['fire']))
            for r, a in ((11, 60), (7, 140), (4, 230)):
                dr.ellipse((cx - r * s / 2, cy - r * s * 1.4, cx + r * s / 2, cy + r * s * 0.3), fill=col + (a,))
    a = np.asarray(img, np.float32)[..., :3] / 255
    if not raw:
        # the game's lighting pass: an ambient veil with holes punched around lights, then coloured bloom
        veil = np.full(a.shape[:2], B['ambientA'], np.float32)
        add = np.zeros_like(a)
        for x, y, r, i in lights:
            px, py = scr(x, y, 12)
            dd = np.sqrt(((cx_ - px) / (r * s)) ** 2 + ((cy_ - py) / (r * s * 0.62)) ** 2)
            hole = np.clip(1 - dd, 0, 1) ** 1.2 * min(1, i)
            veil = veil * (1 - hole)
            add += rgb(B['fireLight']) * (np.clip(1 - dd / 0.9, 0, 1) ** 2 * i * 0.16)[..., None]
        a = a * (1 - veil[..., None]) + rgb(B['ambient']) * veil[..., None] + add
    # vignette
    r2 = ((cx_ / W - 0.5) ** 2 + (cy_ / H - 0.5) ** 2) * 2
    a = a * (1 - 0.3 * np.clip(r2, 0, 1))[..., None]
    out = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), 'RGB')
    d = ImageDraw.Draw(out)
    try: f = ImageFont.truetype('DejaVuSans-Bold.ttf', int(14 * s / 2))
    except OSError: f = ImageFont.load_default()
    d.text((12, 10), f'{b}  (mock-up at {s:g} px per game px{", raw" if raw else ", with the lighting veil"})', font=f, fill=(255, 226, 170))
    return out


def sheet():
    import glob
    ids = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(HERE, 'props', '[a-z]*.py')))
    tiles = []
    for pid in ids:
        if not os.path.exists(os.path.join(HERE, 'meta', pid + '.json')): continue
        meta, im = sprite(pid)
        for n in meta['frames']:
            tiles.append((pid + ':' + n, frame(meta, im, n), meta))
    th = 220
    cols = 10
    rows = (len(tiles) + cols - 1) // cols
    out = Image.new('RGBA', (cols * th, rows * (th + 18)), (52, 44, 52, 255))
    d = ImageDraw.Draw(out)
    try: f = ImageFont.truetype('DejaVuSans.ttf', 12)
    except OSError: f = ImageFont.load_default()
    for i, (label, fr, meta) in enumerate(tiles):
        k = min(th / fr.width, 1.0) if fr.width > th else 1.0
        fr2 = fr.resize((round(fr.width * k), round(fr.height * k)), Image.LANCZOS)
        x, y = (i % cols) * th, (i // cols) * (th + 18)
        out.alpha_composite(fr2, (x + (th - fr2.width) // 2, y + (th - fr2.height) // 2))
        ax, ay = meta['ax'] * k + x + (th - fr2.width) // 2, meta['ay'] * k + y + (th - fr2.height) // 2
        d.line((ax - 4, ay, ax + 4, ay), fill=(80, 255, 120, 200)); d.line((ax, ay - 4, ax, ay + 4), fill=(80, 255, 120, 200))
        d.text((x + 4, y + th + 1), label, font=f, fill=(230, 220, 200))
    p = os.path.join(TMP, 'review', 'props_sheet.png'); out.convert('RGB').save(p); print(p)


if __name__ == '__main__':
    args = sys.argv[1:]
    os.makedirs(os.path.join(TMP, 'review'), exist_ok=True)
    if '--sheet' in args:
        sheet(); sys.exit()
    s = float(next((a.split('=')[1] for a in args if a.startswith('--scale=')), 2))
    for b in [a for a in args if a in BIOME] or list(BIOME):
        im = room(b, s, raw='--raw' in args)
        p = os.path.join(TMP, 'review', f'mock_{b}{"_raw" if "--raw" in args else ""}.png'); im.save(p); print(p)
