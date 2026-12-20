"""Environment textures: seamless floor, wall and cliff images for every biome, rendered in Blender.

    python env.py                         every biome, final -> assets/env/*.webp + src/envdata.js
    python env.py vaults choir --preview  fast drafts -> $HF_TMP/env/ (nothing written to the repo)
    python env.py court --only floor      one kind of texture (floor, wall or cliff)

Needs: pip install bpy numpy pillow OpenEXR scipy

How it works. Each texture starts as numpy maps on a grid that wraps around (a torus for the floor, a cylinder for walls and
cliffs): a label map of stones, the distance to the nearest joint, and from those a height field (bevels, chips, cracks,
worn hollows, grit in the joints), a colour map, a roughness map and an emission map. Every noise is made by filtering
white noise in the Fourier domain, so it wraps exactly. The height field becomes a dense mesh one period wide plus a
margin on every side (the margin repeats the period, so ambient occlusion and shadows wrap too), the maps become the
material, and Cycles renders exactly one period with an orthographic camera: straight down for floors, straight at the
face for walls and cliffs. The result is scaled so the stone's middle value matches the biome palette in world.js.

Sizes (1 Blender unit = 10 game px):
  floor  480 x 480 px = 192 x 192 game px (4 x 4 tiles), seen from above; image right = east, image down = south.
  wall   240 x 300 px = 96 x 120 game px, front view; bottom row = foot of the wall; wraps left/right.
  cliff  240 x 260 px = 96 x 104 game px, front view; top row = floor edge; fades out over the bottom ~45%.
"""
import sys, os, math, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import bpy
from mathutils import Vector
import lib
from lib import hex2lin, R

OUT = os.path.join(lib.ROOT, 'assets', 'env')
TMPD = os.path.join(lib.TMP, 'env')
PPU = 80                     # map pixels per unit (render is 50 px per unit, output 25)

PAL = {
    'hub': dict(floor='#4a3a36', floor2='#3b2d2b', grout='#1c1314', trim='#8a6a4e', inlay='#e8a04a', wallFace='#3a2a2a',
                wallLow='#5a4038', wallTop='#7a5a48', wallDark='#150d10', vein='#ff7a2a'),
    'vaults': dict(floor='#46333a', floor2='#372830', grout='#170e12', trim='#7d5a4c', inlay='#ff7a2a', wallFace='#2f1f27',
                   wallLow='#4d3438', wallTop='#6d4a44', wallDark='#120a0e', vein='#ff4a12'),
    'choir': dict(floor='#2f4a50', floor2='#243a42', grout='#0b171b', trim='#6fa0a0', inlay='#5cf0d8', wallFace='#1c3038',
                  wallLow='#2f4c54', wallTop='#4f7a7e', wallDark='#061014', vein='#1fb8a8'),
    'court': dict(floor='#2c2438', floor2='#221b2d', grout='#0c0812', trim='#b08a48', inlay='#f0c860', wallFace='#1d1628',
                  wallLow='#32263f', wallTop='#5a4668', wallDark='#08050d', vein='#8a3cf0'),
    # Circles II and III (tools/blender/CIRCLES.md); grout, wallDark and vein are derived (not in the table)
    'warrens': dict(floor='#5e5040', floor2='#4c4032', grout='#1e160e', trim='#c8a468', inlay='#ffc860', wallFace='#3e3226',
                    wallLow='#5e4c38', wallTop='#8a7454', wallDark='#140e08', vein='#ffa830'),
    'gloam': dict(floor='#2e4030', floor2='#243426', grout='#0c140c', trim='#6a8a5a', inlay='#b8ff5a', wallFace='#1e2c22',
                  wallLow='#2e4232', wallTop='#4e6a4a', wallDark='#060c08', vein='#7ae03a'),
    'rime': dict(floor='#4a5a6c', floor2='#3c4a5a', grout='#141c26', trim='#c8a060', inlay='#bfeaff', wallFace='#2c3a4a',
                 wallLow='#465a6e', wallTop='#7a90a8', wallDark='#0a1018', vein='#6ac8ff'),
    'dunes': dict(floor='#7a6448', floor2='#6a5438', grout='#2a1e12', trim='#d8b070', inlay='#ffd060', wallFace='#4a3a28',
                  wallLow='#6a5438', wallTop='#9a8060', wallDark='#181008', vein='#3a6aff'),
    'maw': dict(floor='#5a2a34', floor2='#4a2028', grout='#1e080c', trim='#c87080', inlay='#ff6a8a', wallFace='#3a141c',
                wallLow='#5a2430', wallTop='#8a3a48', wallDark='#12040a', vein='#ff3a5a'),
    'lightless': dict(floor='#2a2a34', floor2='#22222a', grout='#0a0a10', trim='#8a8aa0', inlay='#f0f0ff', wallFace='#18181f',
                      wallLow='#26262f', wallTop='#44445a', wallDark='#060608', vein='#d8d8ff'),
}
SEEDS = dict(hub=7, vaults=11, choir=23, court=31, warrens=41, gloam=53, rime=61, dunes=71, maw=83, lightless=97)
SPECS = {
    'floor': dict(w=480, h=480, game=(192, 192)),
    'wall': dict(w=240, h=300, game=(96, 120)),
    'cliff': dict(w=240, h=260, game=(96, 104)),
}
# Dark, low-contrast stone smears badly at ordinary webp quality; at 100 (still lossy) a floor is about 40 KB.
WEBP = dict(quality=100, method=6, use_sharp_yuv=True, alpha_quality=90)


# --------------------------------------------------------------------------------------------
# Colour and noise helpers (all maps: row 0 = top of the image)
# --------------------------------------------------------------------------------------------
def srgb(h):
    h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def to_lin(c):
    c = np.asarray(c, float); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin(h): return to_lin(srgb(h))


def mixh(a, b, t): return to_lin(srgb(a) * (1 - t) + srgb(b) * t)


def lum(c): return c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)


def blur_wrap(a, sx, sy=None):
    """Gaussian blur on a grid that wraps both ways (sigma in px, sx across, sy down)."""
    sy = sx if sy is None else sy
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None, :]
    g = np.exp(-2 * np.pi ** 2 * ((fx * sx) ** 2 + (fy * sy) ** 2))
    return np.fft.irfft2(np.fft.rfft2(a) * g, s=a.shape)


def noise(rng, shape, sx, sy=None):
    n = blur_wrap(rng.standard_normal(shape), sx, sy)
    return n / (n.std() + 1e-12)


def fbm(rng, shape, sx, octaves=4, gain=0.5, sy=None):
    sy = sx if sy is None else sy
    out = np.zeros(shape); amp = 1.0
    for o in range(octaves):
        out += amp * noise(rng, shape, max(sx / 2 ** o, 0.6), max(sy / 2 ** o, 0.6)); amp *= gain
    return out / out.std()


def boundary(lab, wrap_y=True):
    b = (lab != np.roll(lab, 1, 1)) | (lab != np.roll(lab, -1, 1))
    up = lab != np.roll(lab, 1, 0); dn = lab != np.roll(lab, -1, 0)
    if not wrap_y: up[0] = False; dn[-1] = False
    return b | up | dn


def edt(free, pad, wrap_y=True):
    """Distance (px) to the nearest False pixel, on a grid that wraps across (and down, if wrap_y)."""
    p = np.pad(free, ((0, 0), (pad, pad)), mode='wrap')
    p = np.pad(p, ((pad, pad), (0, 0)), mode='wrap' if wrap_y else 'edge')
    return ndi.distance_transform_edt(p)[pad:-pad, pad:-pad]


def smooth(a, sigma, wrap_y=True):
    """Gaussian blur that wraps across (and down, if wrap_y). Used on distance fields: the distance to a pixel-staircase
    boundary ripples, and on a steep bevel those ripples show up as stripes."""
    a = ndi.gaussian_filter1d(a, sigma, axis=1, mode='wrap')
    return ndi.gaussian_filter1d(a, sigma, axis=0, mode='wrap' if wrap_y else 'nearest')


def sample(A, fx, fy, wrap_y=True):
    """Bilinear lookup in a map at fractional pixel coordinates (pixel centres at i + 0.5); wraps across."""
    h, w = A.shape[:2]
    x = fx - 0.5; y = fy - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); tx = x - x0; ty = y - y0
    xa, xb = x0 % w, (x0 + 1) % w
    if wrap_y: ya, yb = y0 % h, (y0 + 1) % h
    else: ya, yb = np.clip(y0, 0, h - 1), np.clip(y0 + 1, 0, h - 1)
    if A.ndim == 3: tx = tx[..., None]; ty = ty[..., None]
    return (A[ya, xa] * (1 - tx) + A[ya, xb] * tx) * (1 - ty) + (A[yb, xa] * (1 - tx) + A[yb, xb] * tx) * ty


def label_stats(lab, n, shape):
    """Per-label area and centre (circular mean, so stones that wrap around the edge get the right centre)."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    area = np.bincount(lab.ravel(), minlength=n).astype(float)
    def circ(v, size):
        a = v.ravel() / size * 2 * np.pi
        c = np.bincount(lab.ravel(), np.cos(a), n); s = np.bincount(lab.ravel(), np.sin(a), n)
        return (np.arctan2(s, c) / (2 * np.pi) * size) % size
    return area, circ(xx + 0.5, w), circ(yy + 0.5, h)


def rel(v, c, size):
    """Signed offset from c to v on a wrapping axis."""
    return (v - c + size / 2) % size - size / 2


def chips(shape, bpix, rng, count, rmin, rmax, wrap_y=True):
    """Field (px) that pushes stone edges inward at random spots on the joints: chipped edges."""
    h, w = shape
    out = np.zeros(shape)
    ys, xs = np.nonzero(bpix)
    if not len(ys): return out
    for i in rng.integers(0, len(ys), count):
        r = rng.uniform(rmin, rmax); R_ = int(r) + 2
        cy, cx = ys[i], xs[i]
        yy = np.arange(cy - R_, cy + R_ + 1); xx = np.arange(cx - R_, cx + R_ + 1)
        if wrap_y: yi = yy % h
        else:
            keep = (yy >= 0) & (yy < h); yy, yi = yy[keep], yy[keep]
        xi = xx % w
        dy = (yy - cy)[:, None]; dx = (xx - cx)[None, :]
        sq = np.clip(1 - (dx * dx + (dy * rng.uniform(0.6, 1.4)) ** 2) / (r * r), 0, 1)
        out[np.ix_(yi, xi)] = np.maximum(out[np.ix_(yi, xi)], r * np.sqrt(sq))
    return out


def crack_mask(shape, lab, rng, count, length, step, wrap_y=True, bias=None, pick=None):
    """Random-walk cracks inside stones, drawn wrapped. Returns a soft mask 0..1."""
    h, w = shape
    im = Image.new('L', (w, h)); d = ImageDraw.Draw(im)
    for _ in range(count):
        for _t in range(40):
            y, x = (pick() if pick else (rng.uniform(0, h), rng.uniform(0, w)))
            k = lab[int(y) % h, int(x) % w]
            if k >= 0: break
        a = rng.uniform(0, 2 * np.pi) if bias is None else bias + rng.normal(0, 0.5)
        pts = [(x, y)]; L = rng.uniform(*length)
        for s in range(int(L / step)):
            a += rng.normal(0, 0.45)
            if bias is not None: a += (bias - a) * 0.2
            x += math.cos(a) * step; y += math.sin(a) * step
            if lab[int(y) % h, int(x) % w] != k or (not wrap_y and not 0 <= y < h): break
            pts.append((x, y))
            if rng.random() < 0.08:     # a short branch
                b = a + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2); bx, by = x, y; br = [(bx, by)]
                for _b in range(rng.integers(2, 6)):
                    b += rng.normal(0, 0.4); bx += math.cos(b) * step * 0.8; by += math.sin(b) * step * 0.8
                    if lab[int(by) % h, int(bx) % w] != k: break
                    br.append((bx, by))
                if len(br) > 1:
                    for ox in (-w, 0, w):
                        for oy in ((-h, 0, h) if wrap_y else (0,)):
                            d.line([(p[0] + ox, p[1] + oy) for p in br], fill=150, width=2)
        if len(pts) > 1:
            for ox in (-w, 0, w):
                for oy in ((-h, 0, h) if wrap_y else (0,)):
                    d.line([(p[0] + ox, p[1] + oy) for p in pts], fill=255, width=3)
    m = np.asarray(im, float) / 255
    return np.clip(ndi.gaussian_filter(m, 0.8, mode='wrap') * 1.4, 0, 1)


def speckle(rng, shape, density, rmin, rmax, wrap_y=True):
    """Sparse round dots (pits, pebbles, grit) as a 0..1 height-like field."""
    h, w = shape
    n = int(h * w * density)
    out = np.zeros(shape)
    ys = rng.integers(0, h, n); xs = rng.integers(0, w, n)
    out[ys, xs] = rng.uniform(0.4, 1.0, n)
    return np.clip(ndi.gaussian_filter(out, rmin, mode='wrap') * (2 * np.pi * rmin * rmin), 0, 1) * 0.6 + \
        np.clip(ndi.gaussian_filter(np.where(rng.random(shape) < density * 0.3, 1.0, 0.0), rmax, mode='wrap') * (2 * np.pi * rmax * rmax), 0, 1) * 0.4


def walk(rng, x, y, a, n, step, turn=0.35, pull=None, pull_k=0.15):
    """Random walk of n steps from (x, y) heading a (radians, image axes); `pull` steers back towards an angle."""
    pts = [(x, y)]
    for _ in range(n):
        a += rng.normal(0, turn)
        if pull is not None: a += (pull - a) * pull_k
        x += math.cos(a) * step; y += math.sin(a) * step
        pts.append((x, y))
    return pts


def ridges(shape, paths, wrap_y=True):
    """Round ridges along polylines (roots, drips, veins, ribs, icicles). paths: [(points [(x, y) px], radius px: one number
    or one per point)]. Returns (h, r): the half-height of the round cross-section in px (0 off the ridges) and the radius
    of the nearest ridge. Drawn wrapped across (and down, if wrap_y)."""
    H_, W_ = shape
    im = Image.new('F', (W_, H_), 0.0); dr = ImageDraw.Draw(im)
    offs = [(ox, oy) for ox in (-W_, 0, W_) for oy in ((-H_, 0, H_) if wrap_y else (0,))]
    rmax = 1.0
    for pts, rad in paths:
        rad = np.broadcast_to(np.asarray(rad, float), (len(pts),))
        rmax = max(rmax, float(rad.max()))
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            n = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / 1.5)))      # short steps, so the radius tapers smoothly
            for j in range(n):
                a, b = j / n, (j + 1) / n
                r = float(rad[i] + (rad[i + 1] - rad[i]) * b)
                for ox, oy in offs:
                    dr.line([(x0 + (x1 - x0) * a + ox, y0 + (y1 - y0) * a + oy), (x0 + (x1 - x0) * b + ox, y0 + (y1 - y0) * b + oy)], fill=max(r, 0.5), width=1)
    Rm = np.asarray(im, float)
    pad = int(rmax) + 3
    P_ = np.pad(Rm, ((0, 0), (pad, pad)), mode='wrap')
    P_ = np.pad(P_, ((pad, pad), (0, 0)), mode='wrap' if wrap_y else 'constant')
    dist, (iy, ix) = ndi.distance_transform_edt(P_ <= 0, return_indices=True)
    rr = P_[iy, ix]
    hh = np.sqrt(np.clip(rr * rr - dist * dist, 0, None))
    return hh[pad:-pad, pad:-pad], rr[pad:-pad, pad:-pad]


def discs(shape, items, wrap_y=True, extra=8):
    """Signed disc field: max over discs of (radius - distance) in px, valid within `extra` px outside each disc
    (-1e3 further out). items: [(cy, cx, r[, aspect y/x])]. Also returns the index of the winning disc (-1 = none)."""
    h, w = shape
    out = np.full(shape, -1e3); idx = np.full(shape, -1, int)
    for n_, it in enumerate(items):
        cy, cx, r = it[:3]; asp = it[3] if len(it) > 3 else 1.0
        R_ = int(r * max(1.0, asp)) + extra + 2
        yy = np.arange(int(cy) - R_, int(cy) + R_ + 1); xx = np.arange(int(cx) - R_, int(cx) + R_ + 1)
        if wrap_y: yi = yy % h
        else:
            keep = (yy >= 0) & (yy < h); yy = yy[keep]; yi = yy
        xi = xx % w
        dy = (yy + 0.5 - cy)[:, None] / asp; dx = (xx + 0.5 - cx)[None, :]
        val = r - np.sqrt(dx * dx + dy * dy)
        sub = out[np.ix_(yi, xi)]; m = val > sub
        sub[m] = val[m]; out[np.ix_(yi, xi)] = sub
        si = idx[np.ix_(yi, xi)]; si[m] = n_; idx[np.ix_(yi, xi)] = si
    return out, idx


# --------------------------------------------------------------------------------------------
# Floor
# --------------------------------------------------------------------------------------------
FLOOR = {
    # layout: 'ashlar' = rectangles of mixed sizes packed without a grid; 'poly' = irregular polygons (weighted Voronoi)
    'hub':    dict(layout='ashlar', sizes=(2.3, 6.2), slabs=[(7.0, 5.6)], warp=0.11, gap=0.085, bevel=0.30, height=0.32, rough=0.78, split=0.12, cracks=7, hollow=0.07, jitter=0.10),
    'vaults': dict(layout='poly', rmin=1.15, rmax=3.0, warp=0.13, gap=0.085, bevel=0.28, height=0.34, rough=0.8, split=0.12, cracks=9, hollow=0.06, jitter=0.11),
    'choir':  dict(layout='ashlar', sizes=(2.8, 7.0), slabs=[(8.0, 6.4)], aspect=1.8, warp=0.10, gap=0.085, bevel=0.36, height=0.30, rough=0.7, split=0.2, cracks=8, hollow=0.07, jitter=0.09),
    'court':  dict(layout='ashlar', sizes=(2.4, 6.0), aspect=2.4, warp=0.04, gap=0.065, bevel=0.16, height=0.26, rough=0.6, split=0.06, cracks=5, hollow=0.03, jitter=0.07),
    # optional keys: chip (chips per stone), grain (fine relief), pits (pit density)
    'warrens': dict(layout='poly', rmin=1.3, rmax=3.2, warp=0.16, gap=0.1, bevel=0.4, height=0.34, rough=0.86, split=0.08, cracks=5, hollow=0.08, jitter=0.1),
    'gloam':  dict(layout='ashlar', sizes=(2.2, 5.2), aspect=1.8, warp=0.13, gap=0.13, bevel=0.34, height=0.3, rough=0.82, split=0.14, cracks=6, hollow=0.06, jitter=0.12),
    'rime':   dict(layout='octo', n=6, cut=0.4, warp=0.015, gap=0.06, bevel=0.12, height=0.26, rough=0.42, split=0.1, cracks=5, hollow=0.02, jitter=0.06, chip=0.5, grain=0.4, pits=0.0002),
    'dunes':  dict(layout='ashlar', sizes=(3.0, 7.2), slabs=[(8.0, 6.0)], aspect=2.2, warp=0.06, gap=0.08, bevel=0.22, height=0.3, rough=0.88, split=0.14, cracks=6, hollow=0.05, jitter=0.08),
    'maw':    dict(layout='poly', rmin=1.0, rmax=2.4, warp=0.3, gap=0.04, bevel=0.75, height=0.36, rough=0.42, split=0.0, cracks=0, hollow=0.0, jitter=0.06, chip=0.0, grain=0.5, pits=0.0),
    'lightless': dict(layout='poly', rmin=1.7, rmax=3.8, warp=0.04, gap=0.06, bevel=0.1, height=0.3, rough=0.18, split=0.22, cracks=4, hollow=0.015, jitter=0.07, chip=0.5, grain=0.25, pits=0.0001),
}
def floor_labels(rng, cfg, N, P):
    """Stone label map on the torus. Returns (labels, count, rectangles or None); rectangles are (cx, cy, half w, half h) in px."""
    ppu = N / P
    yy, xx = np.mgrid[0:N, 0:N].astype(float) + 0.5
    wa = cfg['warp'] * ppu
    wx = noise(rng, (N, N), 1.6 * ppu) * wa + noise(rng, (N, N), 0.32 * ppu) * wa * 0.3
    wy = noise(rng, (N, N), 1.6 * ppu) * wa + noise(rng, (N, N), 0.32 * ppu) * wa * 0.3
    X = (xx + wx) % N; Y = (yy + wy) % N
    if cfg['layout'] == 'ashlar':
        # rectangles of chosen sizes scattered on the torus; every pixel joins the rectangle it is "deepest" in
        # (a Voronoi diagram in a per-stone scaled Chebyshev metric): straight, square-ish joints, no long grid lines
        lo, hi = cfg['sizes']; asp = cfg.get('aspect', 2.0)
        rects = [(rng.uniform(0, P), rng.uniform(0, P), w / 2, h / 2) for w, h in cfg.get('slabs', [])]
        fails = 0
        while fails < 3000:
            w_, h_ = lo + (hi - lo) * rng.random(2) ** 1.4
            if max(w_, h_) / min(w_, h_) > asp: continue
            c = rng.uniform(0, P, 2)
            if all(abs(rel(c[0], q[0], P)) > (w_ / 2 + q[2]) * 0.9 or abs(rel(c[1], q[1], P)) > (h_ / 2 + q[3]) * 0.9 for q in rects):
                rects.append((c[0], c[1], w_ / 2, h_ / 2)); fails = 0
            else: fails += 1
        R_ = np.array(rects) * ppu
        k = len(R_)
        for it in range(3):
            best = np.full((N, N), np.inf); lab = np.zeros((N, N), int)
            for i in range(k):
                dd = np.maximum(np.abs(rel(X, R_[i, 0], N)) / R_[i, 2], np.abs(rel(Y, R_[i, 1], N)) / R_[i, 3])
                m = dd < best; best[m] = dd[m]; lab[m] = i
            if it < 2:
                _, cx, cy = label_stats(lab, k, (N, N))
                R_[:, 0], R_[:, 1] = cx, cy
        return lab, k, R_
    elif cfg['layout'] == 'octo':
        # octagonal tiles in a grid, n per period, with small diamonds at the corners (labels n*n and up)
        n = cfg['n']; c = cfg['cut']                              # c: how much of each corner is cut off (0..1)
        u = X / (N / n); v = Y / (N / n)
        ax_ = np.abs(u - np.floor(u) - 0.5); ay_ = np.abs(v - np.floor(v) - 0.5)
        co = (1 - c) * 0.5 * math.sqrt(2) + c * 0.5 / math.sqrt(2)  # distance from tile centre to the diagonal facet
        m_o = np.maximum(np.maximum(ax_, ay_) / 0.5, (ax_ + ay_) / math.sqrt(2) / co)
        bx = np.abs(u - np.round(u)); by = np.abs(v - np.round(v))
        m_d = (bx + by) / math.sqrt(2) / (0.5 * math.sqrt(2) - co)
        big = (np.floor(u).astype(int) % n) * n + np.floor(v).astype(int) % n
        dia = n * n + (np.round(u).astype(int) % n) * n + np.round(v).astype(int) % n
        lab = np.where(m_o <= m_d, big, dia)
        return lab, 2 * n * n, None
    else:
        seeds = []
        for _ in range(6000):
            p = rng.uniform(0, P, 2); r = cfg['rmin'] + (cfg['rmax'] - cfg['rmin']) * rng.random() ** 1.7
            if all(np.hypot(*rel(p, q, P)) > 0.92 * (r + rq) for q, rq in seeds): seeds.append((p, r))
        S = np.array([p for p, _ in seeds]) * ppu; W_ = (np.array([r for _, r in seeds]) * ppu) ** 2
        k = len(seeds)
        for it in range(3):                                         # a little Lloyd relaxation of the power diagram
            best = np.full((N, N), np.inf); lab = np.zeros((N, N), int)
            for i in range(k):
                dx = rel(X, S[i, 0], N); dy = rel(Y, S[i, 1], N)
                dd = dx * dx + dy * dy - W_[i] * 0.85
                m = dd < best; best[m] = dd[m]; lab[m] = i
            if it < 2:
                _, cx, cy = label_stats(lab, k, (N, N))
                S = S * 0.5 + np.stack([cx, cy], 1) * 0.5
    return lab, k, None


def floor_maps(bn, N=1536, P=19.2):
    pal = PAL[bn]; cfg = FLOOR[bn]
    rng = np.random.default_rng(SEEDS[bn])
    ppu = N / P; shape = (N, N)
    lab0, k0, rects = floor_labels(rng, cfg, N, P)
    area, cx, cy = label_stats(lab0, k0, shape)
    yy, xx = np.mgrid[0:N, 0:N].astype(float) + 0.5

    # broken slabs: split some big stones along a wobbly line (narrow joint, the pieces settle a little)
    lab = lab0.copy(); k = k0
    wob = noise(rng, shape, 0.5 * ppu) * 0.25 * ppu
    for s in range(k0):
        if area[s] < 6 * ppu * ppu or rng.random() > cfg['split']: continue
        a = rng.uniform(0, np.pi)
        m = lab0 == s
        side = rel(xx[m], cx[s], N) * math.cos(a) + rel(yy[m], cy[s], N) * math.sin(a) + rng.normal(0, 0.3) * ppu + wob[m]
        sub = lab[m]; sub[side > 0] = k; lab[m] = sub; k += 1
    pad = int(2.2 * ppu)
    bo = boundary(lab0); bs = boundary(lab) & ~bo
    d_o = smooth(edt(~bo, pad), 2.0) / ppu; d_s = smooth(edt(~bs, pad), 2.0) / ppu

    # chipped, irregular edges
    edge_n = noise(rng, shape, 0.05 * ppu) * 0.018 + noise(rng, shape, 0.16 * ppu) * 0.03
    ch = chips(shape, bo, rng, int(k0 * cfg.get('chip', 0.6 if bn == 'court' else 1.4)), 0.08 * ppu, 0.26 * ppu) / ppu * 0.8
    gap = cfg['gap'] * (1 + 0.25 * noise(rng, shape, 0.6 * ppu))
    de = d_o - gap - ch + edge_n
    ds = d_s - 0.03 + edge_n * 0.6 - ch * 0.3
    bw = cfg['bevel'] * (0.75 + 0.5 * rng.random(k0))[lab0]
    t1 = np.clip(de / bw, 0, 1); t2 = np.clip(ds / (bw * 0.45), 0, 1)
    shoulder = lambda t: 1 - (1 - t) ** 2.3
    prof = np.minimum(shoulder(t1), shoulder(t2))
    stone = np.minimum(de, ds) > 0

    # per stone height, tilt; worn hollows towards the middle of each stone
    hk = cfg['height'] + rng.normal(0, 0.025, k)
    tl = cfg.get('tilt', 0.006)
    tx_, ty_ = rng.normal(0, tl, k), rng.normal(0, tl, k)
    area1, cx1, cy1 = label_stats(lab, k, shape)
    top = hk[lab] + (tx_[lab] * rel(xx, cx1[lab], N) + ty_[lab] * rel(yy, cy1[lab], N)) / ppu
    hol = np.clip(fbm(rng, shape, 0.9 * ppu, 3) + 0.2, 0, None) * sstep(0.15, 1.0, d_o) * cfg['hollow']
    gk = cfg.get('grain', 0.35 if bn == 'court' else 1.0)
    grain = (fbm(rng, shape, 0.22 * ppu, 3) * 0.008 + noise(rng, shape, 0.04 * ppu) * 0.0018) * gk
    pits = speckle(rng, shape, cfg.get('pits', 0.0012 if bn == 'vaults' else 0.0005), 0.6, 1.8)
    cr = crack_mask(shape, lab, rng, cfg['cracks'], (0.7 * ppu, 2.6 * ppu), 0.12 * ppu)
    grit = speckle(rng, shape, 0.0025, 0.7, 1.3)
    micro = np.where(stone, prof * (grain - pits * 0.03 - cr * 0.07), 0.0) + (1 - stone) * grit * 0.035 * (1 - sstep(0.0, 0.08, np.minimum(de, ds)))
    height = np.where(stone, prof * (top - hol), 0.0) + micro
    height += np.where(stone, 0.0, -0.02)

    # colour
    f1, f2 = srgb(pal['floor']), srgb(pal['floor2'])
    tk = rng.random(k0) ** 0.9
    base = f1[None] * (1 - tk[:, None]) + f2[None] * tk[:, None]
    val = 1 + rng.normal(0, cfg['jitter'], k0)
    hue = rng.normal(0, 0.025, (k0, 3))
    col = to_lin(np.clip(base * val[:, None] * (1 + hue), 0, 1))
    alb = col[lab0] * (1 + 0.04 * rng.normal(0, 1, k)[lab][..., None])          # pieces of a broken slab differ a little
    mott = 1 + 0.10 * fbm(rng, shape, 0.5 * ppu, 3) + 0.025 * noise(rng, shape, 0.06 * ppu)
    alb = alb * mott[..., None]
    wear = (1 - prof) * stone                                                   # dusty, worn bevels
    dust = mixh(pal['floor'], '#8a8078', 0.35)
    alb = alb * (1 - 0.25 * wear[..., None]) + dust * 0.25 * wear[..., None]
    alb = alb * (1 - 0.16 * (hol / (cfg['hollow'] + 1e-6))[..., None] * 0.5)
    joint_dust = np.clip(0.35 + 0.3 * noise(rng, shape, 0.1 * ppu) + grit * 0.3, 0, 1)
    jcol = lin(pal['grout'])[None, None] * (1 - joint_dust[..., None]) + mixh(pal['grout'], pal['floor'], 0.75)[None, None] * joint_dust[..., None]
    jm = 1 - sstep(-0.02, 0.03, np.minimum(de, ds))
    alb = alb * (1 - jm[..., None]) + jcol * jm[..., None]
    alb = alb * (1 - 0.55 * cr[..., None]) * (1 - 0.35 * pits[..., None])
    rough = np.full(shape, cfg['rough']) - 0.1 * hol / (cfg['hollow'] + 1e-6) * 0.5
    rough = np.where(stone, rough, 0.95)
    rough = np.maximum(rough, cr * 0.9)
    emit = np.zeros(shape + (3,)); metal = np.zeros(shape)

    if bn == 'vaults':
        # a few faint ember seams deep in the cracks, and soot
        hot = crack_mask(shape, lab, rng, 3, (1.0 * ppu, 2.2 * ppu), 0.1 * ppu)
        core = np.clip(hot - 0.35, 0, 1) / 0.65
        emit += lin(pal['vein'])[None, None] * (core ** 2)[..., None] * 0.12
        alb = alb * (1 - 0.5 * hot[..., None]) + lin('#3a0e06')[None, None] * ndi.gaussian_filter(core, 4, mode='wrap')[..., None] * 0.5
        height -= hot * 0.06; micro -= hot * 0.06
        soot = np.clip(fbm(rng, shape, 1.4 * ppu, 3) - 0.6, 0, None)
        alb = alb * (1 - 0.28 * np.clip(soot, 0, 1)[..., None])
    if bn == 'choir':
        # standing water in the worn hollows (flat, dark and glossy), algae in the joints, pale water marks
        wl = np.where(stone, prof * top, 0) - (prof * (top - hol))
        pool = sstep(0.05, 0.065, hol) * stone * (cr < 0.05)
        alb = alb * (1 - pool[..., None] * 0.18)
        rough = rough * (1 - pool * 0.3) + 0.35 * pool * 0.3
        alg = np.clip(0.5 + 0.8 * noise(rng, shape, 0.12 * ppu), 0, 1) * np.clip(1.2 * fbm(rng, shape, 1.2 * ppu, 2), 0, 1)
        am = alg * np.clip(1 - sstep(0.0, 0.22, np.minimum(de, ds)), 0, 1)
        alb = alb * (1 - am[..., None] * 0.6) + lin('#2a5a4c')[None, None] * am[..., None] * 0.6
        stain = np.clip(np.abs(noise(rng, shape, 0.4 * ppu)) < 0.08, 0, 1) * stone * 0.5
        alb = alb * (1 + 0.25 * ndi.gaussian_filter(stain.astype(float), 2, mode='wrap')[..., None])
    if bn == 'hub':
        # soot from a century of hearth fires, and a few scorch marks
        sc = np.clip(fbm(rng, shape, 1.0 * ppu, 4) - 0.9, 0, None)
        alb = alb * (1 - 0.35 * np.clip(sc, 0, 1)[..., None])
    calib = stone & (cr < 0.1)                  # the pixels whose median value is matched to the palette
    if bn in FLOOR_EXTRA:                       # the Circle II and III realms (functions below, before the Walls section)
        L_ = dict(locals())
        out = FLOOR_EXTRA[bn](L_)
        height, micro, alb, rough, emit, metal, calib = (out.get(n_, L_[n_]) for n_ in ('height', 'micro', 'alb', 'rough', 'emit', 'metal', 'calib'))

    return dict(height=height, albedo=np.clip(alb, 0, 1), rough=np.clip(rough, 0.03, 1), emit=emit, metal=metal,
                bump=micro, stone=calib, size=(P, P), wrap_y=True)


# --------------------------------------------------------------------------------------------
# Floors of the Circle II and III realms: each function gets floor_maps()'s locals and returns the maps it changes
# (height, micro, alb, rough, emit, metal, calib). Everything drawn here wraps both ways.
# --------------------------------------------------------------------------------------------
TAU = 2 * np.pi


def _lerp(a, b, t):
    t = np.asarray(t, float)
    if t.ndim == 2 and (np.ndim(a) in (1, 3) or np.ndim(b) in (1, 3)): t = t[..., None]     # colours
    return a * (1 - t) + b * t


def _dome(sd, r):
    """Height (px) of a round dome over a disc field: sd = distance inside the edge, r = radius."""
    return np.sqrt(np.clip(r * r - np.square(np.clip(r - sd, 0, None)), 0, None))


def _scatter(rng, mask, n, sep=0.0):
    """n random points (y, x) inside mask; with sep > 0, at least sep pixels apart (wrapping), as far as it can."""
    ys, xs = np.nonzero(mask)
    if not sep:
        i = rng.integers(0, len(ys), n)
        return [(float(ys[j]) + 0.5, float(xs[j]) + 0.5) for j in i]
    H, W = mask.shape; out = []
    for j in rng.integers(0, len(ys), n * 40):
        y, x = float(ys[j]) + 0.5, float(xs[j]) + 0.5
        if all(math.hypot(min(abs(y - a), H - abs(y - a)), min(abs(x - b), W - abs(x - b))) >= sep for a, b in out):
            out.append((y, x))
            if len(out) == n: break
    return out


def _floor_warrens(m):
    """Sooty cave stone; puddles of cream, ivory and honey wax spilling into the joints, half-burnt candle stubs standing
    in them (some still glowing in their craters), and wax droplets."""
    rng, shape, N, ppu, pal = m['rng'], m['shape'], m['N'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    dj = np.minimum(m['de'], m['ds'])
    soot = np.clip(fbm(rng, shape, 1.2 * ppu, 4) - 0.35, 0, 1)
    alb = alb * (1 - 0.45 * soot)[..., None]
    pud = [(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(0.45, 1.2) * ppu, rng.uniform(0.7, 1.3)) for _ in range(11)]
    sd, si = discs(shape, pud, extra=int(0.9 * ppu))
    sd = sd / ppu + noise(rng, shape, 0.3 * ppu) * 0.14 + noise(rng, shape, 0.07 * ppu) * 0.03
    wax = (sd > 0) | ((dj < 0.02) & (sd > -0.8))                     # puddles, and the wax that ran along the joints
    din = smooth(edt(wax, int(0.6 * ppu)), 1.5) / ppu
    t = sstep(0.0, 0.1, din)
    base = ndi.gaussian_filter(height - micro, 0.3 * ppu, mode='wrap')
    hw = np.maximum(height, base + 0.035)
    height = height + (hw - height) * t * wax
    micro = micro * (1 - t * wax)
    tints = np.array([[1.0, 1.0, 1.0], [1.04, 1.0, 0.92], [1.08, 0.86, 0.6]])   # cream, ivory, honey
    pick = rng.integers(0, 3, len(pud))
    thick = sstep(0.0, 0.3, din)
    wc = _wax_tone(0.15 + 0.85 * thick) * tints[pick[np.clip(si, 0, None)]] * (1 + 0.06 * noise(rng, shape, 0.2 * ppu))[..., None]
    tw = (0.45 + 0.55 * t) * wax
    alb = _lerp(alb, wc, tw)
    rough = np.where(wax, 0.42 - 0.12 * t, rough)
    # candle stubs: most in the puddles, a few on their own
    stubs = []
    for (cy, cx, r, a) in pud:
        for _ in range(rng.integers(0, 3)):
            an = rng.uniform(0, TAU); dd = rng.uniform(0, 0.55) * r
            stubs.append((cy + dd * math.sin(an), cx + dd * math.cos(an), rng.uniform(0.2, 0.36) * ppu))
    for _ in range(5): stubs.append((rng.uniform(0, N), rng.uniform(0, N), rng.uniform(0.15, 0.25) * ppu))
    cd, ci = discs(shape, stubs, extra=6)
    inn = cd > 0
    cii = np.clip(ci, 0, None)
    rc = np.array([s[2] for s in stubs])[cii]
    rr = np.clip((rc - cd) / rc, 0, 1)                                      # 0 at the centre, 1 at the rim
    hs = rng.uniform(0.22, 0.5, len(stubs))[cii]
    rim = sstep(0.0, 0.05 * ppu, cd)
    base2 = ndi.gaussian_filter(height, 0.2 * ppu, mode='wrap')
    hstub = base2 + hs * rim - 0.09 * (1 - rr ** 2) * rim
    height = np.where(inn, np.maximum(height, hstub), height)
    micro = np.where(inn, 0.0, micro)
    lit_any = rng.random(len(stubs)) < 0.5
    lit = lit_any[cii]
    sc = (_wax_tone(1.0) * tints[rng.integers(0, 3, len(stubs))])[cii] * 1.1
    sc = _lerp(sc, lin('#6a4a28'), (rr < 0.62) * 0.55)                   # the molten crater
    sc = _lerp(sc, lin('#120c08'), (rr < 0.16))                           # the wick
    alb = np.where(inn[..., None], sc, alb)
    rough = np.where(inn, 0.38, rough)
    emit = emit + lin(pal['inlay'])[None, None] * ((np.clip(1 - rr / 0.6, 0, 1) ** 1.5) * inn * lit * (rr > 0.14) * 0.6)[..., None]
    halo = np.zeros(shape)
    for j, s_ in enumerate(stubs):
        if not lit_any[j]: continue
        dx = rel(m['xx'], s_[1], N); dy = rel(m['yy'], s_[0], N)
        halo += np.exp(-np.hypot(dx, dy) / (0.35 * ppu))
    emit = emit + lin(pal['inlay'])[None, None] * (np.clip(halo, 0, 1) * wax * ~inn * 0.07)[..., None]
    drops = [(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(0.03, 0.08) * ppu) for _ in range(40)]
    dd, di = discs(shape, drops, extra=2)
    dm = dd > 0
    rd = np.array([d[2] for d in drops])[np.clip(di, 0, None)]
    height = height + dm * _dome(dd, rd) / ppu * 0.5
    alb = _lerp(alb, _wax_tone(0.7), dm * 0.85); rough = np.where(dm, 0.4, rough)
    calib = calib & ~wax & ~inn & ~dm
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _floor_gloam(m):
    """Mossy flagstones: moss filling the joints and creeping over the stones, roots crawling across, little clusters of
    glowing lime mushrooms in the moss and a few violet bulb-flowers in rosettes of leaves."""
    rng, shape, N, ppu, pal = m['rng'], m['shape'], m['N'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    dj = np.minimum(m['de'], m['ds'])
    mn = fbm(rng, shape, 1.0 * ppu, 4)
    fz = noise(rng, shape, 0.025 * ppu) * 0.6 + noise(rng, shape, 0.07 * ppu) * 0.4
    reach = 0.06 + 0.3 * np.clip(mn + 0.3, 0, 1.5)
    moss = 1 - sstep(-0.02, reach, dj + fz * 0.035)
    moss = np.maximum(moss, sstep(0.8, 1.1, mn + 0.25 * fz))
    base = ndi.gaussian_filter(height - micro, 0.25 * ppu, mode='wrap')
    ms = base - 0.035 + 0.02 * fz
    height = height * (1 - moss) + np.maximum(height, ms) * moss
    micro = micro * (1 - moss) + moss * fz * 0.008
    mc = _lerp(lin('#26381e'), lin('#3a5028'), np.clip(0.5 + 0.5 * noise(rng, shape, 0.15 * ppu), 0, 1))
    alb = _lerp(alb, mc, moss * 0.9)
    rough = np.maximum(rough, moss * 0.95)
    calib = calib & (moss < 0.3)
    # roots
    paths = []
    for i in range(5):
        x, y = rng.uniform(0, N, 2); a = rng.uniform(0, TAU)
        pts = walk(rng, x, y, a, int(rng.integers(24, 40)), 0.22 * ppu, 0.14)
        rad = np.linspace(rng.uniform(0.22, 0.3), 0.05, len(pts)) * ppu
        paths.append((pts, rad))
        for b in range(int(rng.integers(2, 4))):
            j = int(rng.integers(3, len(pts) - 6))
            hx, hy = pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]
            p2 = walk(rng, pts[j][0], pts[j][1], math.atan2(hy, hx) + rng.choice([-1, 1]) * rng.uniform(0.7, 1.2), int(rng.integers(6, 14)), 0.18 * ppu, 0.25)
            paths.append((p2, np.linspace(rad[j] * 0.55, 0.025 * ppu, len(p2))))
    rh, rr = ridges(shape, paths)
    rt = rh > 0.3
    hroot = ndi.gaussian_filter(height, 0.3 * ppu, mode='wrap') + rh / ppu * 0.9 - 0.01
    height = np.where(rt, np.maximum(height, hroot), height)
    bark = noise(rng, shape, 0.03 * ppu)
    micro = np.where(rt, bark * 0.004, micro)
    up = np.clip(rh / np.maximum(rr, 1), 0, 1)
    rc = _lerp(lin('#1e1812'), lin('#4a3e30'), up) * (1 + 0.15 * bark)[..., None]
    alb = np.where(rt[..., None], rc, alb); rough = np.where(rt, 0.85, rough)
    calib = calib & ~rt
    # glowing mushrooms in the moss
    caps = []
    for (cy, cx) in _scatter(rng, (moss > 0.7) & ~rt, 6):
        for j in range(int(rng.integers(3, 7))):
            caps.append((cy + rng.normal(0, 0.25 * ppu), cx + rng.normal(0, 0.25 * ppu), rng.uniform(0.1, 0.22) * ppu))
    md, mi = discs(shape, caps, extra=3)
    cap = md > 0
    rcap = np.array([c[2] for c in caps])[np.clip(mi, 0, None)]
    t = np.clip(md / rcap, 0, 1)
    height = np.where(cap, np.maximum(height, base + 0.07 + _dome(md, rcap) / ppu * 0.6), height)
    micro = np.where(cap, 0.0, micro)
    alb = np.where(cap[..., None], _lerp(lin('#5a7a2a'), lin('#a8d860'), t), alb); rough = np.where(cap, 0.5, rough)
    emit = emit + lin(pal['inlay'])[None, None] * (cap * (0.08 + 0.22 * t))[..., None]
    # violet bulb-flowers in rosettes of leaves
    leaves = []; bulbs = []
    for (cy, cx) in _scatter(rng, (moss > 0.5) & ~rt & ~cap, 3):
        a0 = rng.uniform(0, TAU)
        for j in range(5):
            a = a0 + j * TAU / 5 + rng.normal(0, 0.2); L = rng.uniform(0.6, 0.9) * ppu
            leaves.append(([(cx, cy), (cx + math.cos(a) * L * 0.5, cy + math.sin(a) * L * 0.5), (cx + math.cos(a) * L, cy + math.sin(a) * L)],
                           [0.05 * ppu, 0.16 * ppu, 0.02 * ppu]))
        bulbs.append((cy, cx, rng.uniform(0.24, 0.32) * ppu))
    lh, lr = ridges(shape, leaves)
    lf = lh > 0.3
    height = np.where(lf, np.maximum(height, base + lh / ppu * 0.5 + 0.02), height)
    micro = np.where(lf, 0.0, micro)
    alb = np.where(lf[..., None], _lerp(lin('#1c3618'), lin('#3c6a2a'), np.clip(lh / np.maximum(lr, 1), 0, 1)), alb)
    bd, bi = discs(shape, bulbs, extra=3)
    bb = bd > 0
    rb = np.array([b[2] for b in bulbs])[np.clip(bi, 0, None)]
    t = np.clip(bd / rb, 0, 1)
    height = np.where(bb, np.maximum(height, base + 0.12 + _dome(bd, rb) / ppu * 0.8), height)
    micro = np.where(bb, 0.0, micro)
    alb = np.where(bb[..., None], _lerp(lin('#4a2a7a'), lin('#9a6ae0'), t), alb); rough = np.where(bb, 0.35, rough)
    emit = emit + lin('#a060ff')[None, None] * (bb * (0.1 + 0.35 * t ** 1.5))[..., None]
    calib = calib & ~lf & ~bb & ~cap
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _gear(dx, dy, R, teeth, spokes, phase=0.0, tooth=0.17, hub=0.3, rim=0.22):
    """A gear seen from above, in units, centred at dx = dy = 0: returns (body mask, hole mask, radial 0..1)."""
    r = np.hypot(dx, dy); th = np.arctan2(dy, dx) + phase
    tt = np.clip(np.cos(th * teeth) * 2.4, -1, 1) * 0.5 + 0.5
    outer = R - tooth + tooth * tt
    body = r < outer
    sa = (th * spokes / TAU) % 1.0
    spoke = np.abs(sa - 0.5) * TAU / spokes * r < 0.11 + 0.03 * R
    hole = (r > hub * R) & (r < R - tooth - rim * R * 0.5) & ~spoke
    axle = r < 0.12
    return body & ~hole & ~axle, axle, r / R


def _floor_rime(m):
    """Frosted blue octagon tiles with brass diamonds between them, hoarfrost feathering in from every joint, glazed
    tiles, and round wells cut through the floor with brass gears in them and a cold glow below their teeth."""
    rng, shape, N, ppu, pal, cfg = m['rng'], m['shape'], m['N'], m['ppu'], m['pal'], m['cfg']
    height, micro, alb, rough, emit, metal, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['metal'], m['calib']
    lab0, lab, stone, k0 = m['lab0'], m['lab'], m['stone'], m['k0']
    n = cfg['n']
    xx, yy = m['xx'], m['yy']
    isd = lab0 >= n * n
    dm = isd & stone
    brass = lin(pal['trim'])
    bn_ = noise(rng, shape, 0.12 * ppu)
    alb = np.where(dm[..., None], _lerp(brass, lin('#5a6470'), 0.3) * (1 + 0.12 * bn_)[..., None], alb)
    metal = np.where(dm, 1.0, metal); rough = np.where(dm, 0.34, rough); micro = np.where(dm, micro * 0.3, micro)
    gl = (rng.random(k0) < 0.35)[lab0] & ~isd                       # glazed tiles
    rough = np.where(gl & stone, 0.16, rough)
    alb = np.where((gl & stone)[..., None], alb * np.array([0.92, 1.0, 1.1]), alb)
    dj = np.minimum(m['de'], m['ds'])
    fz = noise(rng, shape, 0.018 * ppu) * 0.5 + noise(rng, shape, 0.05 * ppu) * 0.5
    reach = 0.1 + 0.2 * np.clip(fbm(rng, shape, 1.2 * ppu, 3) + 0.4, 0, 1.6)
    frost = 1 - sstep(-0.03, reach, dj - fz * 0.05)
    frost = np.maximum(frost, sstep(0.9, 1.6, fbm(rng, shape, 0.7 * ppu, 4) + 0.3 * fz) * np.clip(0.3 + 0.7 * fz, 0, 1) * 0.7)
    frost = frost * (1 - 0.6 * dm)
    alb = _lerp(alb, lin('#a8bcd2') * (1 + 0.15 * fz)[..., None], frost * 0.62)
    micro = micro + frost * np.clip(fz, 0, None) * 0.006
    rough = _lerp(rough, 0.8, frost)
    calib = calib & ~dm & (frost < 0.4)
    # gear wells
    wells = []
    for R in (1.75, 1.2, 0.85):
        for _ in range(200):
            c = rng.uniform(0, N, 2)
            if all(np.hypot(rel(c[0], q[0], N), rel(c[1], q[1], N)) > (R + q[2]) * ppu + 0.6 * ppu for q in wells): break
        wells.append((c[0], c[1], R))
    for (cx, cy, Rw) in wells:
        dx = rel(xx, cx, N) / ppu; dy = rel(yy, cy, N) / ppu
        r = np.hypot(dx, dy)
        if r.min() > Rw + 0.2: continue
        well = r < Rw
        lip = (r >= Rw - 0.02) & (r < Rw + 0.13)
        body, hole, rn = _gear(dx, dy, Rw - 0.1, int(round(TAU * Rw / 0.36)), 5 if Rw > 1 else 4, rng.uniform(0, TAU))
        floor_h = -0.22
        gh = 0.12 - 0.03 * np.clip(rn, 0, 1)
        h_ = np.where(body, gh, floor_h)
        h_ = np.where((r < 0.2) & ~hole, 0.16, h_)
        height = np.where(well, h_, height); micro = np.where(well, 0.0, micro)
        height = np.where(lip, np.maximum(height, 0.3 - 0.05 * np.abs(r - Rw - 0.05) / 0.08), height)
        alb = np.where((well & body)[..., None], brass * (0.85 + 0.25 * (1 - rn))[..., None], alb)
        alb = np.where((well & ~body)[..., None], lin('#0a1420'), alb)
        alb = np.where(lip[..., None], brass * 0.8, alb)
        metal = np.where((well & body) | lip, 1.0, metal); rough = np.where((well & body) | lip, 0.3, rough)
        gap = well & ~body
        emit = emit + lin(pal['inlay'])[None, None] * (gap * (0.16 + 0.2 * (r > Rw - 0.45)))[..., None]
        calib = calib & ~(well | lip)
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, metal=metal, calib=calib)


def _floor_dunes(m):
    """Ochre sandstone slabs with lapis lozenges framed in gold on a few of them, drifts of pale bone-sand (rippled) over
    the floor, ribs and skulls half sunk in the sand, and blue soulfire deep in a few cracks and in the skulls' eyes."""
    rng, shape, N, ppu, pal = m['rng'], m['shape'], m['N'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, metal, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['metal'], m['calib']
    lab0, stone, area, cx0, cy0, k0 = m['lab0'], m['stone'], m['area'], m['cx'], m['cy'], m['k0']
    xx, yy = m['xx'], m['yy']
    # keep every slab ochre: the per-stone hue jitter turns some of these light, warm stones olive
    ochre = lin(pal['floor']) / lum(lin(pal['floor']))
    alb = _lerp(alb, lum(alb)[..., None] * ochre, 0.65)
    # inlay on the biggest slabs
    big = np.argsort(-area)[:4]
    gold = lin('#c89a40'); lapis = lin('#1c3470')
    for s in big[rng.permutation(4)[:3]]:
        ms_ = (lab0 == s) & stone
        ys, xs = np.nonzero(lab0 == s)
        hw = (np.abs(rel(xs + 0.5, cx0[s], N)).max()); hh = (np.abs(rel(ys + 0.5, cy0[s], N)).max())
        q = np.abs(rel(xx, cx0[s], N)) / hw + np.abs(rel(yy, cy0[s], N)) / hh
        lz = ms_ & (q < 0.3); gb = ms_ & (q >= 0.3) & (q < 0.36); dot = ms_ & (q < 0.07)
        alb = np.where(lz[..., None], lapis * (1 + 0.15 * noise(rng, shape, 0.1 * ppu))[..., None], alb)
        alb = np.where((gb | dot)[..., None], gold, alb)
        metal = np.where(gb | dot, 1.0, metal); rough = np.where(gb | dot, 0.32, np.where(lz, 0.45, rough))
        micro = np.where(lz | gb | dot, micro * 0.2, micro); height = np.where(gb | dot, height + 0.01, height)
        calib = calib & ~(lz | gb | dot)
    # soulfire seams
    hot = crack_mask(shape, m['lab'], rng, 3, (1.0 * ppu, 2.2 * ppu), 0.1 * ppu)
    core = np.clip(hot - 0.35, 0, 1) / 0.65
    emit = emit + lin(pal['vein'])[None, None] * (core ** 2)[..., None] * 0.22
    alb = alb * (1 - 0.5 * hot[..., None]) + lin('#0a1440')[None, None] * ndi.gaussian_filter(core, 4, mode='wrap')[..., None] * 0.5
    height = height - hot * 0.05; micro = micro - hot * 0.05
    # sand: its surface is a smooth level that rises through the drift, so it fills joints first and buries stones in the middle
    sn = fbm(rng, shape, 2.0 * ppu, 3)
    base = ndi.gaussian_filter(height - micro, 0.45 * ppu, mode='wrap')
    a = rng.uniform(0, np.pi)
    ph = (xx * math.cos(a) + yy * math.sin(a)) / (0.3 * ppu) * TAU + noise(rng, shape, 1.0 * ppu) * 2.5
    rip = np.sin(ph) * 0.008
    S = base + (sn - 0.7) * 0.3 + rip
    sand = S > height
    th = np.clip((S - height) / 0.04, 0, 1)
    height = np.maximum(height, S)
    micro = np.where(sand, rip + noise(rng, shape, 0.02 * ppu) * 0.0015, micro)
    sc = _lerp(lin('#8c7858'), lin('#9c8664'), np.clip(0.5 + 0.4 * noise(rng, shape, 0.5 * ppu), 0, 1))
    alb = _lerp(alb, sc, th * 0.95)
    rough = np.where(sand, 0.95, rough); metal = metal * (1 - th)
    emit = emit * (1 - th)[..., None]
    calib = calib & ~sand
    # bones in the sand: ribcages (arcs) and skulls with glowing eyes
    bonec = lin('#b0a080')
    paths = []
    deep = sstep(0.04, 0.1, S - m['height'])
    for (cy, cx) in _scatter(rng, deep > 0.5, 2, sep=5.0 * ppu):
        a0 = rng.uniform(0, TAU); sp = rng.uniform(0.3, 0.38) * ppu
        for j in range(5):
            ox, oy = cx + math.cos(a0) * (j - 2) * sp, cy + math.sin(a0) * (j - 2) * sp
            Lr = (1.0 - 0.12 * abs(j - 2)) * ppu
            pts = [(ox + math.cos(a0 + np.pi / 2) * Lr * u + math.cos(a0) * 0.25 * Lr * (u * u), oy + math.sin(a0 + np.pi / 2) * Lr * u + math.sin(a0) * 0.25 * Lr * (u * u))
                   for u in np.linspace(-1, 1, 9)]
            paths.append((pts, 0.075 * ppu))
        spine = [(cx + math.cos(a0) * (u * 2.6) * sp, cy + math.sin(a0) * (u * 2.6) * sp) for u in np.linspace(-1, 1, 7)]
        paths.append((spine, 0.1 * ppu))
    rh, rr = ridges(shape, paths)
    bm = rh > 0.3
    height = np.where(bm, np.maximum(height, S + rh / ppu * 0.8 - 0.03), height)
    micro = np.where(bm, 0.0, micro)
    alb = np.where(bm[..., None], _lerp(alb, bonec * (0.75 + 0.3 * np.clip(rh / np.maximum(rr, 1), 0, 1))[..., None], 0.85), alb)
    rough = np.where(bm, 0.6, rough)
    sk = [(cy, cx, rng.uniform(0.55, 0.65) * ppu, 0.85) for (cy, cx) in _scatter(rng, (deep > 0.3) & (ndi.distance_transform_edt(~bm) > 1.2 * ppu), 3, sep=3.5 * ppu)]
    kd, ki = discs(shape, sk, extra=4)
    km = kd > 0
    rk = np.array([s_[2] for s_ in sk])[np.clip(ki, 0, None)]
    height = np.where(km, np.maximum(height, S + _dome(kd, rk) / ppu * 0.7 - 0.06), height)
    micro = np.where(km, 0.0, micro)
    alb = np.where(km[..., None], bonec * (0.8 + 0.25 * np.clip(kd / rk, 0, 1))[..., None], alb)
    eyes = []
    for (cy, cx, r, _) in sk:
        for sx in (-1, 1): eyes.append((cy + r * 0.35, cx + sx * r * 0.36, r * 0.22))
    ed, ei = discs(shape, eyes, extra=2)
    em_ = ed > 0
    height = np.where(em_, height - 0.05, height)
    alb = np.where(em_[..., None], lin('#0a0c20'), alb)
    emit = emit + lin(pal['vein'])[None, None] * (em_ * np.clip(ed / (0.08 * ppu), 0, 1) * 0.9)[..., None]
    calib = calib & ~bm & ~km
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, metal=metal, calib=calib)


def _floor_maw(m):
    """The inside of a beast: pillowy, glossy lobes of flesh (the 'stones') with deep red creases, dark veins branching
    over them, pores, and puddles of glowing acid-green bile with bubbles."""
    rng, shape, N, ppu, pal = m['rng'], m['shape'], m['N'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    prof, stone = m['prof'], m['stone']
    dj = np.minimum(m['de'], m['ds'])
    alb = alb * (0.72 + 0.45 * prof)[..., None] * np.array([1.12, 0.9, 0.94])   # lobes lighter on top, darker into the creases
    crease = 1 - sstep(-0.02, 0.22, dj)
    alb = _lerp(alb, lin('#2a0610'), crease * 0.7)
    # veins
    paths = []
    for i in range(9):
        x, y = rng.uniform(0, N, 2); a = rng.uniform(0, TAU)
        pts = walk(rng, x, y, a, int(rng.integers(14, 30)), 0.16 * ppu, 0.3)
        paths.append((pts, np.linspace(0.09, 0.03, len(pts)) * ppu))
        for b in range(int(rng.integers(1, 4))):
            j = int(rng.integers(2, len(pts) - 4))
            paths.append((walk(rng, pts[j][0], pts[j][1], rng.uniform(0, TAU), int(rng.integers(4, 10)), 0.13 * ppu, 0.4), 0.035 * ppu))
    vh, vr = ridges(shape, paths)
    vm = vh > 0.2
    height = height + vh / ppu * 0.5
    micro = micro + vh / ppu * 0.5
    alb = _lerp(alb, lin('#2a0828'), vm * 0.8)
    pores = speckle(rng, shape, 0.0006, 0.6, 1.2)
    micro = micro - pores * 0.012; height = height - pores * 0.012
    alb = alb * (1 - 0.3 * pores)[..., None]
    rough = np.where(stone, 0.3 + 0.1 * noise(rng, shape, 0.3 * ppu), 0.5)
    calib = calib & ~vm
    # bile
    pud = [(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(0.5, 1.0) * ppu, rng.uniform(0.6, 1.0)) for _ in range(3)]
    bd, bi = discs(shape, pud, extra=int(0.5 * ppu))
    bd = bd / ppu + noise(rng, shape, 0.25 * ppu) * 0.12
    bile = bd > 0
    din = smooth(edt(bile, int(0.5 * ppu)), 1.5) / ppu
    t = sstep(0.0, 0.12, din)
    lvl = ndi.gaussian_filter(height - micro, 0.5 * ppu, mode='wrap') - 0.02
    height = np.where(bile, lvl + 0.0 * t, height); micro = np.where(bile, 0.0, micro)
    alb = np.where(bile[..., None], _lerp(lin('#222c06'), lin('#46560c'), t), alb)
    rough = np.where(bile, 0.08, rough)
    emit = emit + lin('#c8e040')[None, None] * (bile * (0.02 + 0.07 * t ** 2))[..., None]
    bub = [(cy + rng.normal(0, 0.3) * r, cx + rng.normal(0, 0.3) * r, rng.uniform(0.04, 0.1) * ppu) for (cy, cx, r, _) in pud for _ in range(6)]
    ud, ui = discs(shape, bub, extra=2)
    um = (ud > 0) & bile
    ru = np.array([b[2] for b in bub])[np.clip(ui, 0, None)]
    height = np.where(um, height + _dome(ud, ru) / ppu * 0.8, height)
    alb = np.where(um[..., None], lin('#7a9020'), alb)
    calib = calib & ~bile
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _floor_lightless(m):
    """Black glass: big, slightly faceted slabs; silver-white veins of starlight running through them; star specks; a few
    gold glints; and pools of shadow (flat, black, mirror-smooth) rimmed with a thin white glow."""
    rng, shape, N, ppu, pal = m['rng'], m['shape'], m['N'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, metal, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['metal'], m['calib']
    stone = m['stone']
    # veins: forked lines of starlight
    vein = _silver_veins(rng, shape, 5, 0.14 * ppu, width=3, length=(24, 50))
    halo = ndi.gaussian_filter(vein, 0.08 * ppu, mode='wrap')
    alb = _lerp(alb, lin('#8a8aa4'), vein * 0.7)
    emit = emit + lin(pal['vein'])[None, None] * (vein ** 1.5 * 0.12 + halo * 0.04)[..., None]
    height = height - vein * 0.01; rough = _lerp(rough, 0.3, vein)
    # stars and gold glints
    st = np.zeros(shape); n_st = int(N * N * 0.00012)
    st[rng.integers(0, N, n_st), rng.integers(0, N, n_st)] = rng.uniform(0.3, 1.0, n_st) ** 2
    st = np.clip(ndi.gaussian_filter(st, 1.4, mode='wrap') * 12, 0, 1) * stone
    emit = emit + lin('#e8e8ff')[None, None] * (st * 0.9)[..., None]
    alb = _lerp(alb, lin('#d0d0e8'), st)
    gg = [(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(0.03, 0.06) * ppu) for _ in range(28)]
    gd, gi = discs(shape, gg, extra=1)
    gm = (gd > 0) & stone
    alb = np.where(gm[..., None], lin('#e0b050'), alb); metal = np.where(gm, 1.0, metal); rough = np.where(gm, 0.25, rough)
    # shadow pools
    pools = [(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(1.0, 1.6) * ppu, rng.uniform(0.6, 0.9)) for _ in range(2)]
    pd, pi = discs(shape, pools, extra=int(0.3 * ppu))
    pd = pd / ppu + noise(rng, shape, 0.3 * ppu) * 0.12 + noise(rng, shape, 0.08 * ppu) * 0.025
    pool = pd > 0
    lvl = ndi.gaussian_filter(height - micro, 0.6 * ppu, mode='wrap') - 0.03
    height = np.where(pool, lvl, height); micro = np.where(pool, 0.0, micro)
    alb = np.where(pool[..., None], lin('#020204'), alb); rough = np.where(pool, 0.04, rough); metal = np.where(pool, 0.0, metal)
    emit = emit * (1 - pool)[..., None]
    rim = np.clip(1 - np.abs(pd - 0.02) / 0.035, 0, 1)
    emit = emit + lin('#f0f0ff')[None, None] * (rim * 0.5)[..., None]
    alb = _lerp(alb, lin('#c8c8e0'), rim * 0.8)
    calib = calib & ~pool & (vein < 0.1) & (rim < 0.1)
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, metal=metal, calib=calib)


FLOOR_EXTRA = dict(warrens=_floor_warrens, gloam=_floor_gloam, rime=_floor_rime, dunes=_floor_dunes, maw=_floor_maw, lightless=_floor_lightless)


# --------------------------------------------------------------------------------------------
# Walls
# --------------------------------------------------------------------------------------------
WALL = {
    'hub':    dict(courses=5, var=0.22, bw=(2.2, 4.6), gap=0.09, bevel=0.26, pillow=1.5, warp=0.08, protrude=0.25, rough=0.82),
    'vaults': dict(courses=5, var=0.25, bw=(2.0, 4.8), gap=0.09, bevel=0.2, pillow=1.6, warp=0.09, protrude=0.3, rough=0.85),
    'choir':  dict(courses=5, var=0.2, bw=(2.4, 4.8), gap=0.09, bevel=0.3, pillow=1.4, warp=0.08, protrude=0.2, rough=0.64),
    'court':  dict(courses=5, var=0.04, bw=(2.8, 4.8), gap=0.06, bevel=0.14, pillow=1.0, warp=0.025, protrude=0.12, rough=0.5),
    # optional: crisp (sharp, regular masonry like the court's; default only for court), tilt (how far each block's face turns)
    'warrens': dict(courses=5, var=0.25, bw=(1.8, 4.2), gap=0.1, bevel=0.3, pillow=1.8, warp=0.1, protrude=0.28, rough=0.86),
    'gloam':  dict(courses=5, var=0.22, bw=(2.0, 4.4), gap=0.11, bevel=0.3, pillow=1.6, warp=0.1, protrude=0.25, rough=0.85),
    'rime':   dict(courses=6, var=0.05, bw=(2.4, 4.0), gap=0.07, bevel=0.14, pillow=1.2, warp=0.02, protrude=0.12, rough=0.45, crisp=True),
    'dunes':  dict(courses=4, var=0.12, bw=(2.8, 5.2), gap=0.07, bevel=0.16, pillow=1.3, warp=0.03, protrude=0.14, rough=0.88, crisp=True),
    'maw':    dict(courses=5, var=0.2, bw=(2.2, 4.6), gap=0.09, bevel=0.26, pillow=1.5, warp=0.08, protrude=0.25, rough=0.4),
    'lightless': dict(courses=4, var=0.1, bw=(2.6, 5.0), gap=0.06, bevel=0.1, pillow=1.0, warp=0.02, protrude=0.15, rough=0.2, crisp=True, tilt=0.045),
}
WALL_U = (9.6, 12.0)
PLINTH = 1.4
TOPBAND = 0.6


def course_layout(rng, widths_range, Wu, prev, minsep=0.55):
    """Block joints (x positions, wrapping) for one course, staggered against the course below."""
    for _ in range(200):
        ws = []
        while sum(ws) < Wu - widths_range[0] * 0.5:
            ws.append(rng.uniform(*widths_range))
        ws = np.array(ws) * Wu / sum(ws)
        if len(ws) < 2: continue
        j = (np.cumsum(ws) + rng.uniform(0, Wu)) % Wu
        if prev is None or all(np.min(np.abs(rel(x, prev, Wu))) > minsep for x in j): return np.sort(j)
    return np.sort(j)


def wall_maps(bn, ppu=PPU):
    pal = PAL[bn]; cfg = WALL[bn]
    crisp = cfg.get('crisp', bn == 'court')
    rng = np.random.default_rng(SEEDS[bn] + 100)
    Wu, Hu = WALL_U
    w, h = round(Wu * ppu), round(Hu * ppu); shape = (h, w)
    yy, xx = np.mgrid[0:h, 0:w].astype(float) + 0.5
    wa = cfg['warp'] * ppu
    X = (xx + noise(rng, shape, 1.2 * ppu) * wa + noise(rng, shape, 0.25 * ppu) * wa * 0.3) % w
    Z = Hu - (yy + noise(rng, shape, 1.2 * ppu) * wa + noise(rng, shape, 0.25 * ppu) * wa * 0.3) / ppu   # height above the floor
    xu = X / ppu
    # courses between the plinth and the plain top band
    n = cfg['courses']
    hs = 1 + rng.uniform(-cfg['var'], cfg['var'], n); hs = hs / hs.sum() * (Hu - PLINTH - TOPBAND)
    cz = PLINTH + np.concatenate([[0], np.cumsum(hs)])
    lab = np.full(shape, -1, int); k = 0
    kind = {}
    prev = None
    block_cz = []
    for c in range(n):
        joints = course_layout(rng, cfg['bw'], Wu, prev); prev = joints
        inrow = (Z >= cz[c]) & (Z < cz[c + 1])
        idx = np.searchsorted(joints, xu) % len(joints)         # block between joints[idx-1] and joints[idx]
        for b in range(len(joints)):
            m = inrow & (idx == b)
            a0, a1 = joints[b - 1], joints[b]
            width = (a1 - a0) % Wu
            r = rng.random()
            if not crisp and r < 0.16 and width > 2.6:            # two small blocks stacked
                zm = cz[c] + (cz[c + 1] - cz[c]) * rng.uniform(0.42, 0.58)
                lab[m & (Z < zm)] = k; lab[m & (Z >= zm)] = k + 1; kind[k] = kind[k + 1] = 'block'; k += 2
            elif r < 0.3 and width > 3.4:                            # two blocks side by side
                xm = (a0 + width * rng.uniform(0.38, 0.62)) % Wu
                left = rel(xu, xm, Wu) < 0
                lab[m & left] = k; lab[m & ~left] = k + 1; kind[k] = kind[k + 1] = 'block'; k += 2
            else:
                lab[m] = k; kind[k] = 'block'; k += 1
    pj = course_layout(rng, (3.2, 5.6), Wu, prev, 0.4)
    pidx = np.searchsorted(pj, xu) % len(pj)
    for b in range(len(pj)):
        lab[(Z < PLINTH) & (pidx == b)] = k; kind[k] = 'plinth'; k += 1
    lab[Z >= Hu - TOPBAND] = k; kind[k] = 'top'; k += 1
    lab[lab < 0] = k - 1
    is_pl = np.array([kind[i] == 'plinth' for i in range(k)]); is_top = np.array([kind[i] == 'top' for i in range(k)])

    pad = int(1.5 * ppu)
    bo = boundary(lab, wrap_y=False)
    d = smooth(edt(~bo, pad, wrap_y=False), 2.0, False) / ppu
    zt = Hu - yy / ppu                                           # unwarped height above floor
    edge_n = noise(rng, shape, 0.2 * ppu) * 0.03
    ch = chips(shape, bo, rng, int(k * 1.3), 0.08 * ppu, 0.26 * ppu, wrap_y=False) / ppu * 0.7
    if crisp: ch *= 0.4; edge_n *= 0.4
    de = d - cfg['gap'] - ch + edge_n
    bw = cfg['bevel'] * (0.8 + 0.4 * rng.random(k))[lab]
    t = np.clip(de / bw, 0, 1)
    prof = 1 - (1 - t) ** cfg['pillow'] if not crisp else np.clip(t, 0, 1) ** 0.8
    face = 0.42 + np.where(rng.random(k) < 0.3, rng.uniform(0.05, cfg['protrude'], k), rng.uniform(0, 0.06, k))
    face[is_top] = 0.40
    face[is_pl] = 0.42 + cfg['protrude'] + 0.22
    area, cxk, cyk = label_stats(lab, k, shape)
    tilt = rng.normal(0, cfg.get('tilt', 0.014), (k, 2))
    surf = face[lab] + (tilt[lab, 0] * rel(xx, cxk[lab], w) + tilt[lab, 1] * (yy - cyk[lab])) / ppu
    rough_face = fbm(rng, shape, 0.55 * ppu, 3) * (0.035 if not crisp else 0.01) + noise(rng, shape, 0.07 * ppu) * (0.005 if not crisp else 0.002)
    pits = speckle(rng, shape, 0.0016 if bn == 'vaults' else 0.0005, 0.7, 1.8, wrap_y=False)
    cr = crack_mask(shape, lab, rng, 6 if not crisp else 2, (0.6 * ppu, 2.2 * ppu), 0.1 * ppu, wrap_y=False)
    stone = de > 0
    # the plinth's top edge is a broad chamfer that catches the light
    pl = is_pl[lab]
    cham = np.where(pl, np.clip((zt - (PLINTH - 0.4)) / 0.4, 0, 1) * 0.3, 0)
    mortar = fbm(rng, shape, 0.15 * ppu, 2)
    micro = np.where(stone, prof * (rough_face - pits * 0.04 - cr * 0.08), 0.01 * mortar)
    height = np.where(stone, prof * (surf - cham), 0.03) + micro

    # colour
    fa, fb = srgb(pal['wallFace']), srgb(pal['wallLow'])
    tk = rng.random(k)
    base = fa[None] * (1 - tk[:, None]) + fb[None] * tk[:, None]
    base = base * (1 + rng.normal(0, 0.09, k))[:, None] * (1 + rng.normal(0, 0.025, (k, 3)))
    base[is_pl] = srgb(pal['wallLow']) * 0.62 + srgb(pal['trim']) * 0.18
    base[is_top] = srgb(pal['wallTop']) * 0.62
    alb = to_lin(np.clip(base, 0, 1))[lab]
    alb = alb * (1 + 0.12 * fbm(rng, shape, 0.4 * ppu, 4) + 0.05 * noise(rng, shape, 0.05 * ppu))[..., None]
    wear = (1 - prof) * stone
    alb = alb * (1 + 0.18 * wear[..., None])
    alb = alb * (1 - 0.3 * cr[..., None]) * (1 - 0.3 * pits[..., None])
    grime = np.clip(1 - zt / Hu, 0, 1)
    alb = alb * (1 - 0.22 * (zt / Hu) ** 1.6)[..., None]                    # soot and shadow gather under the coping
    jcol = mixh(pal['wallDark'], pal['wallFace'], 0.3)[None, None] * (1 + 0.1 * mortar[..., None])
    jm = 1 - sstep(-0.02, 0.04, de)
    alb = alb * (1 - jm[..., None]) + jcol * jm[..., None]
    rough = np.where(stone, cfg['rough'], 0.95)
    emit = np.zeros(shape + (3,)); metal = np.zeros(shape)

    if bn == 'vaults':
        soot = np.clip(0.4 + fbm(rng, shape, 0.18 * ppu, 3, sy=2.2 * ppu), 0, 2) * (0.35 + 0.65 * (zt / Hu) ** 1.2)
        alb = alb * (1 - 0.33 * np.clip(soot, 0, 1)[..., None])
        blocks = [i for i in range(k) if kind[i] == 'block' and area[i] > 2.0 * ppu * ppu]
        hot_k = rng.choice(blocks, 3, replace=False)
        def pick():
            i = rng.choice(hot_k); return (cyk[i] + rng.normal(0, 0.3 * ppu), cxk[i] + rng.normal(0, 0.4 * ppu))
        hot = crack_mask(shape, lab, rng, 3, (1.4 * ppu, 2.6 * ppu), 0.1 * ppu, wrap_y=False, bias=math.pi / 2, pick=pick) * 0.85
        core = np.clip(hot - 0.3, 0, 1) / 0.7
        emit += lin(pal['vein'])[None, None] * (core ** 2)[..., None] * 0.13
        glow_halo = ndi.gaussian_filter(core, 5, mode='wrap')
        alb = alb * (1 - 0.6 * hot[..., None]) + lin('#5a1a08')[None, None] * glow_halo[..., None] * 0.6
        height -= hot * 0.07; micro -= hot * 0.07
    if bn == 'choir':
        streak = np.clip(fbm(rng, shape, 0.08 * ppu, 3, sy=2.5 * ppu), -2, 2)
        wet = sstep(0.2, 1.2, streak) * (0.5 + 0.5 * (zt < 7))
        alb = alb * (1 - 0.3 * wet[..., None])
        rough = rough * (1 - 0.6 * wet) + 0.28 * 0.6 * wet
        alg_n = np.clip(fbm(rng, shape, 0.12 * ppu, 4, sy=0.5 * ppu) * 0.6 + 0.2, 0, 1)
        low = sstep(3.2, 0.6, zt + noise(rng, shape, 0.6 * ppu) * 0.6)
        drip = np.clip(fbm(rng, shape, 0.05 * ppu, 2, sy=1.2 * ppu) - 0.5, 0, 1)
        near_joint = 1 - sstep(0.0, 0.5, d)
        alg = np.clip(low * alg_n * 1.4 + drip * near_joint * 0.6 + jm * 0.25, 0, 1)
        alb = alb * (1 - 0.6 * alg[..., None]) + lin('#22504a')[None, None] * 0.6 * alg[..., None]
        height += alg * 0.015; micro += alg * 0.015
    if bn == 'court':
        gold = lin('#c8a050')
        bands = (np.abs(zt - (PLINTH + 0.02)) < 0.09) | (np.abs(zt - cz[-2]) < 0.07)
        bands = ndi.gaussian_filter(bands.astype(float), 0.8)
        alb = alb * (1 - bands[..., None]) + gold * bands[..., None]
        metal = np.maximum(metal, bands); rough = rough * (1 - bands) + 0.28 * bands
        height = height * (1 - bands) + (0.36 + 0.02 * noise(rng, shape, 0.05 * ppu)) * bands; micro = micro * (1 - bands)
        emit += lin(pal['inlay'])[None, None] * bands[..., None] * 0.035
    if bn == 'hub':
        soot = np.clip(fbm(rng, shape, 0.25 * ppu, 3, sy=1.5 * ppu) * 0.5 + 0.2, 0, 1) * (zt / Hu) ** 2
        alb = alb * (1 - 0.35 * soot[..., None])
    calib = stone & ~pl & (lab != k - 1) & (cr < 0.1)
    if bn in WALL_EXTRA:                        # the Circle II and III realms (functions above the Cliffs section)
        L_ = dict(locals())
        out = WALL_EXTRA[bn](L_)
        height, micro, alb, rough, emit, metal, calib = (out.get(n_, L_[n_]) for n_ in ('height', 'micro', 'alb', 'rough', 'emit', 'metal', 'calib'))

    return dict(height=height, albedo=np.clip(alb, 0, 1), rough=np.clip(rough, 0.03, 1), emit=emit, metal=metal,
                bump=micro, stone=calib,
                size=(Wu, Hu), wrap_y=False, floor=pal['floor'])


# --------------------------------------------------------------------------------------------
# Walls of the Circle II and III realms: each function gets wall_maps()'s locals and returns the maps it changes.
# Coordinates: x px = xx (wraps across), z (units above the floor) = zt; a point (x, z) in units is at px (x * ppu, (Hu - z) * ppu).
# --------------------------------------------------------------------------------------------
def _xz(ppu, Hu, x, z): return (x * ppu, (Hu - z) * ppu)


def _wax_tone(t):
    """Wax colour by thickness 0..1: thin wax over dark stone looks amber, thick wax cream."""
    return _lerp(lin('#4a3216'), lin('#a49474'), np.clip(t, 0, 1) ** 0.7)


def _wall_warrens(m):
    """Sooty stone; a curtain of cream wax along the coping with drips running down the blocks; half-burnt candles standing
    on the plinth's ledge (most still lit) in pools of wax that run over the plinth, and soot rising above them."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; Wu, Hu = WALL_U; zt, xx, xu = m['zt'], m['xx'], m['xx'] / ppu
    soot = np.clip(0.3 + fbm(rng, shape, 0.2 * ppu, 3, sy=1.8 * ppu), 0, 2) * (0.25 + 0.75 * (zt / Hu) ** 1.3)
    alb = alb * (1 - 0.32 * np.clip(soot, 0, 1))[..., None]
    paths = []
    xs = np.linspace(0, w, 97)
    k1 = int(rng.integers(2, 4)); ph = rng.uniform(0, TAU, 2)
    ycur = (TOPBAND + 0.06) * ppu + (0.1 * np.sin(xs / w * TAU * k1 + ph[0]) + 0.05 * np.sin(xs / w * TAU * (k1 + 3) + ph[1])) * ppu
    paths.append(([(x, y) for x, y in zip(xs, ycur)], 0.17 * ppu))
    for i in range(17):
        x0 = rng.uniform(0, w); L = (0.4 + 5.2 * rng.random() ** 2.2) * ppu; r = rng.uniform(0.07, 0.16) * ppu
        y0 = float(np.interp(x0, xs, ycur)); n = max(3, int(L / (0.12 * ppu)))
        wob = rng.normal(0, 0.012 * ppu, n + 1).cumsum()
        pts = [(x0 + wob[j], y0 + L * j / n) for j in range(n + 1)]
        rad = [r * (1 - 0.3 * j / n) for j in range(n + 1)]; rad[-1] = r * 1.35; rad[-2] = r * 1.1
        paths.append((pts, rad))
    # candles on the plinth's ledge
    cands = []
    for g in range(2):
        gx = g * Wu / 2 + rng.uniform(0.6, Wu / 2 - 2.0)
        x = gx
        for j in range(int(rng.integers(2, 4))):
            rc = rng.uniform(0.2, 0.3); hc = rng.uniform(0.6, 1.8)
            cands.append((x, rc, hc, rng.random() < 0.75)); x += rc + rng.uniform(0.25, 0.4) + 0.2
    zl = PLINTH
    cm = np.zeros(shape, bool); ch_ = np.zeros(shape)
    for (cx, rc, hc, lit) in cands:
        dx = rel(xu, cx, Wu)
        ztop = zl + hc - 0.06 * (dx / rc) ** 2 + 0.04 * np.sin(dx * 9)
        body = (np.abs(dx) < rc) & (zt > zl - 0.05) & (zt < ztop)
        cm |= body
        ch_ = np.where(body, 0.62 + np.sqrt(np.clip(rc * rc - dx * dx, 0, None)), ch_)
        for s in range(int(rng.integers(1, 3))):
            ox = rng.uniform(-0.7, 0.7) * rc; Ld = rng.uniform(0.2, 0.7) * hc
            paths.append(([_xz(ppu, Hu, cx + ox, zl + hc - 0.02), _xz(ppu, Hu, cx + ox * 1.05, zl + hc - Ld * 0.6), _xz(ppu, Hu, cx + ox * 1.1, zl + hc - Ld)],
                          [0.045 * ppu, 0.04 * ppu, 0.06 * ppu]))
        wick = (np.abs(dx) < 0.022) & (zt >= zl + hc - 0.04) & (zt < zl + hc + 0.12)
        alb = np.where(wick[..., None], lin('#140c08'), alb); height = np.where(wick, 0.62 + rc * 0.8, height)
        if lit:
            fz_ = zl + hc + 0.27
            q = (dx / 0.075) ** 2 + ((zt - fz_) / np.where(zt > fz_, 0.2, 0.13)) ** 2
            fl = np.clip(1 - q, 0, 1)
            emit = emit + (lin('#ffb040') * 0.8 + lin('#fff0c0') * 1.2 * fl[..., None] ** 2) * fl[..., None] * 1.2
            alb = _lerp(alb, lin('#ffe0a0'), fl > 0)
            up = zt - (zl + hc + 0.3)
            sig = 0.12 + 0.14 * np.clip(up, 0, None)
            plume = np.exp(-(dx / sig) ** 2) * np.clip(up / 0.4, 0, 1) * np.exp(-np.clip(up, 0, None) / 3.0)
            alb = alb * (1 - 0.55 * plume)[..., None]
        # wax pooled round its foot, running over the plinth's edge
        paths.append(([_xz(ppu, Hu, cx - rc - 0.2, zl - 0.02), _xz(ppu, Hu, cx, zl + 0.02), _xz(ppu, Hu, cx + rc + 0.2, zl - 0.02)], [0.04 * ppu, 0.08 * ppu, 0.04 * ppu]))
        for s in range(int(rng.integers(1, 3))):
            ox = rng.uniform(-1, 1) * (rc + 0.1); Ld = rng.uniform(0.25, 1.0)
            paths.append(([_xz(ppu, Hu, cx + ox, zl), _xz(ppu, Hu, cx + ox, zl - Ld * 0.6), _xz(ppu, Hu, cx + ox, zl - Ld)],
                          [0.08 * ppu, 0.06 * ppu, 0.085 * ppu]))
    rh, rr = ridges(shape, paths, wrap_y=False)
    wx = (rh > 0.3) & ~cm
    base = ndi.gaussian_filter(height - micro, (0.25 * ppu, 0.25 * ppu), mode=('nearest', 'wrap'))
    hw = base + rh / ppu * 0.9
    height = np.where(wx, np.maximum(height, hw), height); micro = np.where(wx, 0.0, micro)
    t = np.clip(rh / np.maximum(rr, 1), 0, 1)
    alb = np.where(wx[..., None], _wax_tone(0.25 + 0.75 * t), alb); rough = np.where(wx, 0.38, rough)
    height = np.where(cm, ch_, height); micro = np.where(cm, 0.0, micro)
    cc = _wax_tone(0.9) * (0.75 + 0.35 * np.clip((ch_ - 0.62) / 0.27, 0, 1))[..., None]
    alb = np.where(cm[..., None], cc, alb); rough = np.where(cm, 0.4, rough)
    calib = calib & ~wx & ~cm
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _wall_gloam(m):
    """Mossy blocks (moss rising from the foot and in the joints), vines hanging from the coping with leaves and a few glowing
    violet bulb-flowers, and shelves of glowing lime fungus growing out of the joints."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; Wu, Hu = WALL_U; zt, xx, xu, d, jm, cz = m['zt'], m['xx'], m['xx'] / ppu, m['d'], m['jm'], m['cz']
    fz = noise(rng, shape, 0.03 * ppu) * 0.6 + noise(rng, shape, 0.08 * ppu) * 0.4
    mn = np.clip(fbm(rng, shape, 0.35 * ppu, 4, sy=0.6 * ppu) * 0.6 + 0.3, 0, 1)
    low = sstep(3.4, 0.4, zt + noise(rng, shape, 0.7 * ppu) * 0.8)
    near = 1 - sstep(0.0, 0.12 + 0.2 * mn, d + fz * 0.03)
    moss = np.clip(low * mn * 1.6 + near * (0.4 + 0.6 * mn), 0, 1)
    top_moss = sstep(Hu - TOPBAND - 0.35, Hu - TOPBAND + 0.1, zt) * sstep(0.2, 0.7, mn + 0.3 * fz)
    moss = np.maximum(moss, top_moss)
    mc = _lerp(lin('#22381c'), lin('#3a5626'), np.clip(0.5 + 0.5 * noise(rng, shape, 0.2 * ppu), 0, 1))
    alb = _lerp(alb, mc, moss * 0.9)
    height = height + moss * (0.03 + 0.015 * fz); micro = micro + moss * fz * 0.01
    rough = np.maximum(rough, moss * 0.95)
    calib = calib & (moss < 0.35)
    # vines
    vines = []; leaves = []; bulbs = []
    for i in range(8):
        x0 = rng.uniform(0, Wu); L = 1.2 + 6.0 * rng.random() ** 1.6; n = max(4, int(L / 0.15))
        amp = rng.uniform(0.05, 0.2); fr = rng.uniform(1.2, 2.5); ph = rng.uniform(0, TAU)
        pts = [(x0 + amp * math.sin(ph + fr * L * j / n), Hu - TOPBAND + 0.15 - L * j / n) for j in range(n + 1)]
        vines.append(([_xz(ppu, Hu, *p) for p in pts], np.linspace(0.1, 0.05, n + 1) * ppu))
        for j in range(2, n, 2):
            sd_ = 1 if (j // 2) % 2 else -1
            p = pts[j]
            tip = (p[0] + sd_ * 0.32, p[1] - rng.uniform(0.02, 0.16))
            mid = ((p[0] + tip[0]) / 2, (p[1] + tip[1]) / 2 + 0.04)
            leaves.append(([_xz(ppu, Hu, *p), _xz(ppu, Hu, *mid), _xz(ppu, Hu, *tip)], [0.03 * ppu, 0.1 * ppu, 0.015 * ppu]))
        if L > 3.0 and len(bulbs) < 3:
            bulbs.append(((Hu - pts[-1][1]) * ppu + 0.18 * ppu, pts[-1][0] * ppu, rng.uniform(0.2, 0.26) * ppu, 1.15))
    vh, vr = ridges(shape, vines, wrap_y=False)
    vm = vh > 0.3
    base = ndi.gaussian_filter(height - micro, (0.2 * ppu, 0.2 * ppu), mode=('nearest', 'wrap'))
    height = np.where(vm, np.maximum(height, base + vh / ppu * 0.9 + 0.02), height); micro = np.where(vm, 0.0, micro)
    alb = np.where(vm[..., None], _lerp(lin('#1e2414'), lin('#3e4426'), np.clip(vh / np.maximum(vr, 1), 0, 1)), alb)
    lh, lr = ridges(shape, leaves, wrap_y=False)
    lm = (lh > 0.3) & ~vm
    height = np.where(lm, np.maximum(height, base + lh / ppu * 0.6 + 0.05), height); micro = np.where(lm, 0.0, micro)
    alb = np.where(lm[..., None], _lerp(lin('#1c3416'), lin('#466e2c'), np.clip(lh / np.maximum(lr, 1), 0, 1)), alb)
    rough = np.where(vm | lm, 0.7, rough)
    bd, bi = discs(shape, bulbs, wrap_y=False, extra=3)
    bb = bd > 0
    rb = np.array([b[2] for b in bulbs] + [1])[np.clip(bi, 0, None)]
    t = np.clip(bd / rb, 0, 1)
    height = np.where(bb, base + 0.12 + _dome(bd, rb) / ppu * 0.8, height); micro = np.where(bb, 0.0, micro)
    alb = np.where(bb[..., None], _lerp(lin('#4a2a7a'), lin('#a070e8'), t), alb); rough = np.where(bb, 0.35, rough)
    emit = emit + lin('#a060ff')[None, None] * (bb * (0.1 + 0.45 * t ** 1.5))[..., None]
    # shelf fungus on a few horizontal joints
    caps = []
    for c in range(3):
        zc = cz[int(rng.integers(1, len(cz) - 2))]; xc = rng.uniform(0, Wu)
        for j in range(int(rng.integers(2, 5))):
            caps.append(((Hu - zc) * ppu - rng.uniform(0.0, 0.1) * ppu, (xc + j * rng.uniform(0.3, 0.42)) * ppu, rng.uniform(0.16, 0.26) * ppu, 0.5))
    fd, fi = discs(shape, caps, wrap_y=False, extra=3)
    fm = fd > 0
    rf = np.array([c_[2] for c_ in caps])[np.clip(fi, 0, None)]
    t = np.clip(fd / rf, 0, 1)
    height = np.where(fm, np.maximum(height, base + 0.15 + _dome(fd, rf) / ppu * 0.5), height); micro = np.where(fm, 0.0, micro)
    alb = np.where(fm[..., None], _lerp(lin('#5a7a2a'), lin('#b0e070'), t), alb); rough = np.where(fm, 0.5, rough)
    emit = emit + lin(pal['inlay'])[None, None] * (fm * (0.08 + 0.3 * t))[..., None]
    calib = calib & ~vm & ~lm & ~bb & ~fm
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _wall_rime(m):
    """Frosted blue ashlar, some blocks glazed with ice, hoarfrost in the joints and creeping up from the floor, riveted
    brass bands, and icicles hanging from the coping."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, metal, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['metal'], m['calib']
    h, w = shape; Wu, Hu = WALL_U; zt, xx, xu, d, cz, lab, k = m['zt'], m['xx'], m['xx'] / ppu, m['d'], m['cz'], m['lab'], m['k']
    fz = noise(rng, shape, 0.018 * ppu) * 0.5 + noise(rng, shape, 0.05 * ppu) * 0.5
    gl = (rng.random(k) < 0.35)[lab]
    rough = np.where(gl & m['stone'], 0.18, rough)
    frost = 1 - sstep(-0.02, 0.12 + 0.18 * np.clip(fbm(rng, shape, 0.6 * ppu, 3) + 0.5, 0, 1.5), d - fz * 0.04)
    frost = np.maximum(frost, sstep(1.8, 0.2, zt + noise(rng, shape, 0.5 * ppu) * 0.5) * np.clip(0.6 + fz, 0, 1))
    frost = np.maximum(frost, sstep(Hu - TOPBAND - 1.0, Hu - TOPBAND, zt) * np.clip(0.3 + fz, 0, 1) * 0.8)
    alb = _lerp(alb, lin('#9ab0c8') * (1 + 0.15 * fz)[..., None], frost * 0.6)
    micro = micro + frost * np.clip(fz, 0, None) * 0.006; rough = _lerp(rough, 0.8, frost)
    calib = calib & (frost < 0.4)
    brass = lin(pal['trim'])
    bands = (np.abs(zt - (PLINTH + 0.02)) < 0.09) | (np.abs(zt - cz[-2]) < 0.08)
    bands = ndi.gaussian_filter(bands.astype(float), 0.8)
    alb = _lerp(alb, brass, bands); metal = np.maximum(metal, bands); rough = _lerp(rough, 0.32, bands)
    height = height * (1 - bands) + (0.72 + 0.02 * noise(rng, shape, 0.05 * ppu)) * bands; micro = micro * (1 - bands)
    calib = calib & (bands < 0.1)
    # rivets along the bands (a clock face here repeated every two tiles round the room; the wall columns carry the clocks)
    rv = []
    for zb in (PLINTH + 0.02, cz[-2]):
        x0 = rng.uniform(0, 1.2)
        rv += [((Hu - zb) * ppu, (x0 + 1.2 * i) * ppu, 0.06 * ppu) for i in range(int(Wu / 1.2))]
    vd, vi = discs(shape, rv, wrap_y=False, extra=2)
    vm = vd > 0
    height = np.where(vm, 0.74 + _dome(vd, 0.06 * ppu) / ppu * 0.5, height)
    alb = np.where(vm[..., None], brass * 1.1, alb); metal = np.where(vm, 1.0, metal); rough = np.where(vm, 0.3, rough)
    # icicles from the coping
    paths = []
    x0 = rng.uniform(0, Wu); x = x0
    while x < x0 + Wu - 0.1 and len(paths) < 24:
        L = 0.25 + 2.1 * rng.random() ** 2.4; r0 = rng.uniform(0.06, 0.13) + L * 0.03
        n = max(3, int(L / 0.08))
        z0 = Hu - TOPBAND + 0.05
        pts = [_xz(ppu, Hu, x + rng.normal(0, 0.006) * j, z0 - L * j / n) for j in range(n + 1)]
        rad = [max(r0 * (1 - j / n) ** 1.1, 0.008) * ppu for j in range(n + 1)]
        paths.append((pts, rad))
        x += rng.uniform(0.15, 0.75)
    ih, ir = ridges(shape, paths, wrap_y=False)
    im_ = ih > 0.3
    base = ndi.gaussian_filter(height - micro, (0.2 * ppu, 0.2 * ppu), mode=('nearest', 'wrap'))
    height = np.where(im_, np.maximum(height, base + ih / ppu * 1.0 + 0.04), height); micro = np.where(im_, 0.0, micro)
    t = np.clip(ih / np.maximum(ir, 1), 0, 1)
    alb = np.where(im_[..., None], _lerp(lin('#6a8aa8'), lin('#d4e8f6'), t ** 0.6), alb)
    rough = np.where(im_, 0.12, rough); metal = np.where(im_, 0.0, metal)
    emit = emit + lin(pal['inlay'])[None, None] * (im_ * t * 0.05)[..., None]
    calib = calib & ~im_
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, metal=metal, calib=calib)


GLYPHS = [
    [((-1, 0), (0, 0.6), (1, 0), (0, -0.6), (-1, 0)), ((0, 0.15), (0, -0.15)), ((-0.2, -0.5), (-0.5, -1))],               # eye
    [((0, -1), (0, 0.15)), ((-0.6, 0.15), (0.6, 0.15)), ((0, 0.15), (-0.35, 0.5), (0, 1), (0.35, 0.5), (0, 0.15))],         # ankh
    [((-0.8, 0.6), (-0.4, 0.8), (0, 0.6), (0.4, 0.8), (0.8, 0.6)), ((-0.8, 0), (-0.4, 0.2), (0, 0), (0.4, 0.2), (0.8, 0)),
     ((-0.8, -0.6), (-0.4, -0.4), (0, -0.6), (0.4, -0.4), (0.8, -0.6))],                                                     # water
    [((0, -1), (0, 1)), ((0, 0.6), (0.6, 0.9)), ((0, 0.1), (0.6, 0.4)), ((0, -0.4), (0.6, -0.1))],                             # feather
    [((0.7, 0), (0.5, 0.5), (0, 0.7), (-0.5, 0.5), (-0.7, 0), (-0.5, -0.5), (0, -0.7), (0.5, -0.5), (0.7, 0)), ((0, 0.1), (0, -0.1))],  # sun
    [((-0.4, -0.7), (-0.5, 0), (-0.4, 0.6), (0, 0.8), (0.4, 0.6), (0.5, 0), (0.4, -0.7), (0, -0.85), (-0.4, -0.7)),
     ((-0.5, 0.2), (-0.9, 0.5)), ((0.5, 0.2), (0.9, 0.5)), ((-0.5, -0.3), (-0.9, -0.6)), ((0.5, -0.3), (0.9, -0.6))],     # scarab
]


def _wall_dunes(m):
    """Ochre sandstone ashlar carved with columns of glyphs (a few glowing with blue soulfire), a lapis frieze with a gold
    zigzag under the coping, a gold band on the plinth, and bone-sand drifted against the foot of the wall."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, metal, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['metal'], m['calib']
    h, w = shape; Wu, Hu = WALL_U; zt, xx, xu = m['zt'], m['xx'], m['xx'] / ppu
    lab, kind, k, area, cxk, cyk = m['lab'], m['kind'], m['k'], m['area'], m['cxk'], m['cyk']
    gold = lin('#d0a048'); lapis = lin('#203a80')
    # glyph columns on a few blocks
    im = Image.new('L', (w, h)); dr = ImageDraw.Draw(im)
    imh = Image.new('L', (w, h)); drh = ImageDraw.Draw(imh)
    blocks = [i for i in range(k) if kind[i] == 'block' and area[i] > 2.4 * ppu * ppu and Hu - cyk[i] / ppu < Hu - TOPBAND - 1.6]
    for bi in rng.choice(blocks, min(4, len(blocks)), replace=False):
        ys = np.nonzero(lab == bi)[0]
        top, bot = ys.min() / ppu + 0.35, ys.max() / ppu - 0.35
        s = 0.2; n = int((bot - top) / (2.6 * s))
        glow_ = rng.random() < 0.5
        for j in range(n):
            g = GLYPHS[int(rng.integers(0, len(GLYPHS)))]
            cy = (top + (j + 0.5) * (bot - top) / n) * ppu; cx = cxk[bi]
            for stroke in g:
                for ox in (-w, 0, w):
                    pts = [(cx + ox + p[0] * s * ppu, cy - p[1] * s * ppu) for p in stroke]
                    (drh if glow_ else dr).line(pts, fill=255, width=max(2, int(0.07 * ppu)))
    gm = np.clip(ndi.gaussian_filter(np.asarray(im, float) / 255, 0.7) * 1.4, 0, 1)
    gh = np.clip(ndi.gaussian_filter(np.asarray(imh, float) / 255, 0.7) * 1.4, 0, 1)
    cut_ = np.maximum(gm, gh)
    height = height - cut_ * 0.05; micro = micro - cut_ * 0.05
    alb = alb * (1 - 0.55 * cut_)[..., None]
    emit = emit + lin(pal['vein'])[None, None] * (gh ** 2 * 0.5)[..., None]
    alb = alb + lin('#1a2a6a')[None, None] * ndi.gaussian_filter(gh, 3)[..., None] * 0.15
    # frieze
    z0, z1 = Hu - TOPBAND - 0.8, Hu - TOPBAND - 0.04
    fr = (zt >= z0) & (zt < z1)
    p = Wu / 12
    tri = np.abs(((xu / p) % 1.0) - 0.5) * 2
    zz = z0 + 0.14 + tri * (z1 - z0 - 0.28)
    zig = fr & (np.abs(zt - zz) < 0.07)
    edge = fr & ((zt - z0 < 0.08) | (z1 - zt < 0.08))
    gl_ = zig | edge
    height = np.where(fr, 0.52 + 0.01 * noise(rng, shape, 0.05 * ppu), height); micro = np.where(fr, 0.0, micro)
    height = np.where(gl_, 0.56, height)
    alb = np.where(fr[..., None], lapis * (1 + 0.15 * noise(rng, shape, 0.12 * ppu))[..., None], alb)
    alb = np.where(gl_[..., None], gold, alb)
    metal = np.where(gl_, 1.0, metal); rough = np.where(gl_, 0.3, np.where(fr, 0.5, rough))
    band = ndi.gaussian_filter((np.abs(zt - (PLINTH + 0.02)) < 0.08).astype(float), 0.8)
    alb = _lerp(alb, gold, band); metal = np.maximum(metal, band); rough = _lerp(rough, 0.3, band)
    height = height * (1 - band) + 0.72 * band; micro = micro * (1 - band)
    calib = calib & ~fr & (band < 0.1) & (cut_ < 0.1)
    # sand against the foot
    zs = 0.45 + 0.9 * np.clip(noise(rng, (1, w), 1.1 * ppu)[0] * 0.6 + 0.5, 0, 1.4)
    zs = zs[None, :] + noise(rng, shape, 0.15 * ppu) * 0.03
    sand = zt < zs
    sh_ = 0.95 + np.clip(zs - zt, 0, None) * 0.7
    rip = np.sin((zt * 9 + noise(rng, shape, 0.4 * ppu) * 1.5) * 2) * 0.006
    height = np.where(sand, np.maximum(height, sh_ + rip), height); micro = np.where(sand, rip, micro)
    t = np.clip((zs - zt) / 0.1, 0, 1)
    alb = _lerp(alb, _lerp(lin('#a08868'), lin('#b49c78'), np.clip(0.5 + 0.4 * noise(rng, shape, 0.4 * ppu), 0, 1)), t * sand)
    rough = np.where(sand, 0.95, rough); metal = np.where(sand, 0.0, metal)
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, metal=metal, calib=calib)


def _wall_maw(m):
    """Not masonry at all: glossy folds of flesh (like the roof of a mouth) ribbed with two great bones, dark veins, a
    gum along the floor with a row of teeth, and a little glowing bile running from a fold."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    h, w = shape; Wu, Hu = WALL_U; zt, xx, yy, xu = m['zt'], m['xx'], m['yy'], m['xx'] / ppu
    emit = np.zeros(shape + (3,)); metal = np.zeros(shape)
    # folds
    folds = []
    z = 1.65
    xs = np.linspace(0, w, 97)
    while z < Hu - TOPBAND - 0.2:
        k1 = int(rng.integers(1, 4)); ph = rng.uniform(0, TAU, 2)
        yv = (Hu - z) * ppu + (0.12 * np.sin(xs / w * TAU * k1 + ph[0]) + 0.05 * np.sin(xs / w * TAU * (k1 + 2) + ph[1])) * ppu
        r = rng.uniform(0.26, 0.34) * ppu
        folds.append(([(x, y) for x, y in zip(xs, yv)], r * (1 + 0.15 * np.sin(xs / w * TAU * 2 + ph[1]))))
        z += rng.uniform(0.6, 0.78)
    fh, fr = ridges(shape, folds, wrap_y=False)
    lump = fbm(rng, shape, 0.5 * ppu, 3)
    height = 0.45 + fh / ppu * 0.75 + lump * 0.03
    tf = np.clip(fh / np.maximum(fr, 1), 0, 1)
    fa, fb = srgb(pal['wallFace']), srgb(pal['wallLow'])
    tone = np.clip(0.5 + 0.5 * noise(rng, shape, 0.6 * ppu), 0, 1)
    alb = to_lin(np.clip(fa * (1 - tone[..., None]) + fb * tone[..., None], 0, 1)) * (0.6 + 0.7 * tf)[..., None] * np.array([1.12, 0.9, 0.95])
    crease = 1 - sstep(0.05, 0.4, tf)
    alb = _lerp(alb, lin('#1a0408'), crease * 0.5)
    calib = (tf > 0.4)
    # veins
    paths = []
    for i in range(7):
        x, y = rng.uniform(0, w), rng.uniform(1.8, Hu - 1.2) * ppu
        pts = walk(rng, x, y, rng.uniform(0, TAU), int(rng.integers(12, 26)), 0.14 * ppu, 0.35)
        paths.append((pts, np.linspace(0.06, 0.025, len(pts)) * ppu))
    vh, vr = ridges(shape, paths, wrap_y=False)
    vm = vh > 0.2
    height = height + vh / ppu * 0.5; micro = vh / ppu * 0.5 + lump * 0.0
    alb = _lerp(alb, lin('#30082a'), vm * 0.7)
    calib = calib & ~vm
    # ribs
    ribs = []
    for i in range(2):                          # two bowed ribs (three straight ones tiled round a room read as prison bars)
        x0 = (i + 0.5) * Wu / 2 + rng.uniform(-0.8, 0.8); bow = rng.choice([-1, 1]) * rng.uniform(0.45, 0.8)
        z1 = Hu - TOPBAND - rng.uniform(0.3, 2.4)
        n = 24
        pts = [_xz(ppu, Hu, x0 + bow * math.sin(j / n * math.pi), 1.1 + (z1 - 1.1) * j / n) for j in range(n + 1)]
        rad = [(0.28 - 0.08 * j / n + 0.04 * math.cos(j / n * TAU * 1.5)) * ppu for j in range(n + 1)]
        ribs.append((pts, rad))
    rh, rr = ridges(shape, ribs, wrap_y=False)
    rm = rh > 0.3
    t = np.clip(rh / np.maximum(rr, 1), 0, 1)
    height = np.where(rm, np.maximum(height, 0.8 + rh / ppu * 1.0), height)
    bone = _lerp(lin('#5a4436'), lin('#a89478'), t ** 0.7) * (1 + 0.08 * noise(rng, shape, 0.08 * ppu))[..., None]
    alb = np.where(rm[..., None], bone, alb)
    micro = np.where(rm, noise(rng, shape, 0.05 * ppu) * 0.004, micro)
    # gum and teeth
    gz = 1.25 + 0.12 * np.sin(xu / Wu * TAU * 3 + 1.0)
    gum = zt < gz + 0.05 * noise(rng, shape, 0.2 * ppu)
    gh = 0.95 + 0.08 * np.sqrt(np.clip(1 - ((zt - gz * 0.6) / (gz * 0.6)) ** 2, 0, 1)) + lump * 0.02
    height = np.where(gum, gh, height)
    alb = np.where(gum[..., None], lin('#8a2a3a') * (0.8 + 0.3 * np.clip(zt / gz, 0, 1))[..., None], alb)
    teeth = []
    x = rng.uniform(0, 0.5)
    while x < Wu - 0.3:
        wt = rng.uniform(0.2, 0.3); ht = rng.uniform(0.55, 1.0); zb = 1.25 + 0.12 * math.sin(x / Wu * TAU * 3 + 1.0) - 0.15
        teeth.append(([_xz(ppu, Hu, x, zb), _xz(ppu, Hu, x + rng.uniform(-0.04, 0.04), zb + ht * 0.55), _xz(ppu, Hu, x + rng.uniform(-0.06, 0.06), zb + ht)],
                      [wt * ppu, wt * 0.8 * ppu, 0.03 * ppu]))
        x += wt * 2 + rng.uniform(0.08, 0.3)
    th_, tr = ridges(shape, teeth, wrap_y=False)
    tm = th_ > 0.3
    t = np.clip(th_ / np.maximum(tr, 1), 0, 1)
    height = np.where(tm, np.maximum(height, 1.0 + th_ / ppu * 0.8), height)
    alb = np.where(tm[..., None], _lerp(lin('#8a7a60'), lin('#d8ccb0'), t ** 0.6), alb)
    micro = np.where(gum | tm, 0.0, micro)
    rough = np.where(rm | tm, 0.45, np.where(gum, 0.3, 0.26 + 0.08 * noise(rng, shape, 0.3 * ppu)))
    # bile
    dr_ = []
    for i in range(2):
        x0 = rng.uniform(0, Wu); z0 = rng.uniform(4, Hu - 2); L = rng.uniform(0.8, 2.2)
        dr_.append(([_xz(ppu, Hu, x0, z0), _xz(ppu, Hu, x0 + rng.normal(0, 0.03), z0 - L * 0.5), _xz(ppu, Hu, x0, z0 - L)], [0.05 * ppu, 0.045 * ppu, 0.08 * ppu]))
    bh, br = ridges(shape, dr_, wrap_y=False)
    bm = (bh > 0.3) & ~rm
    height = np.where(bm, height + bh / ppu * 0.5, height)
    alb = np.where(bm[..., None], lin('#6a8018'), alb); rough = np.where(bm, 0.08, rough)
    emit = emit + lin('#c8e040')[None, None] * (bm * 0.22)[..., None]
    # top band: a darker ridge of flesh
    tb = zt >= Hu - TOPBAND
    alb = np.where(tb[..., None], alb * 0.6, alb)
    calib = calib & ~rm & ~gum & ~tm & ~bm & ~tb
    return dict(height=height, micro=micro, alb=np.clip(alb, 0, 1), rough=rough, emit=emit, metal=metal, calib=calib)


def _silver_veins(rng, shape, n, step, wrap_y=True, length=(20, 45), width=2):
    """Forked lines of starlight running through black glass (a 0..1 mask)."""
    h, w = shape
    im = Image.new('L', (w, h)); dr = ImageDraw.Draw(im)
    for i in range(n):
        x, y = rng.uniform(0, w), rng.uniform(0, h); a = rng.uniform(0, TAU)
        segs = [walk(rng, x, y, a, int(rng.integers(*length)), step, 0.2, pull=a, pull_k=0.12)]
        for b in range(int(rng.integers(1, 4))):
            p = segs[0][int(rng.integers(2, len(segs[0]) - 3))]
            segs.append(walk(rng, p[0], p[1], a + rng.choice([-1, 1]) * rng.uniform(0.4, 0.9), int(rng.integers(5, 12)), step * 0.8, 0.22))
        for j, pts in enumerate(segs):
            for ox in (-w, 0, w):
                for oy in ((-h, 0, h) if wrap_y else (0,)):
                    dr.line([(p[0] + ox, p[1] + oy) for p in pts], fill=255 if j == 0 else 170, width=width if j == 0 else max(1, width - 1))
    return np.clip(ndi.gaussian_filter(np.asarray(im, float) / 255, 0.7, mode='wrap' if wrap_y else 'nearest') * 1.2, 0, 1)


def _wall_lightless(m):
    """Black glass ashlar, each block a little faceted; silver veins of starlight through it, star specks, gold glints."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, metal, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['metal'], m['calib']
    h, w = shape; stone = m['stone']
    vein = _silver_veins(rng, shape, 4, 0.12 * ppu, wrap_y=False)
    halo = ndi.gaussian_filter(vein, 0.08 * ppu)
    alb = _lerp(alb, lin('#8a8aa4'), vein * 0.7)
    emit = emit + lin(pal['vein'])[None, None] * (vein ** 1.5 * 0.13 + halo * 0.04)[..., None]
    height = height - vein * 0.01; rough = _lerp(rough, 0.3, vein)
    st = np.zeros(shape); n_st = int(h * w * 0.0001)
    st[rng.integers(0, h, n_st), rng.integers(0, w, n_st)] = rng.uniform(0.3, 1.0, n_st) ** 2
    st = np.clip(ndi.gaussian_filter(st, 1.2) * 10, 0, 1) * stone
    emit = emit + lin('#e8e8ff')[None, None] * (st * 0.8)[..., None]
    gg = [(rng.uniform(0, h), rng.uniform(0, w), rng.uniform(0.03, 0.05) * ppu) for _ in range(10)]
    gd, gi = discs(shape, gg, wrap_y=False, extra=1)
    gm = (gd > 0) & stone
    alb = np.where(gm[..., None], lin('#e0b050'), alb); metal = np.where(gm, 1.0, metal); rough = np.where(gm, 0.25, rough)
    calib = calib & (vein < 0.1)
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, metal=metal, calib=calib)


WALL_EXTRA = dict(warrens=_wall_warrens, gloam=_wall_gloam, rime=_wall_rime, dunes=_wall_dunes, maw=_wall_maw, lightless=_wall_lightless)


# --------------------------------------------------------------------------------------------
# Cliffs
# --------------------------------------------------------------------------------------------
CLIFF_U = (9.6, 10.4)
LIP = 0.75


def cliff_maps(bn, ppu=PPU):
    pal = PAL[bn]
    rng = np.random.default_rng(SEEDS[bn] + 200)
    Wu, Hu = CLIFF_U
    w, h = round(Wu * ppu), round(Hu * ppu); shape = (h, w)
    yy, xx = np.mgrid[0:h, 0:w].astype(float) + 0.5
    zt = Hu - yy / ppu                                       # height above the bottom of the image
    dep = Hu - zt                                            # depth below the floor's edge
    # rock: jagged strata. Layers 0.45-1.25 units thick with ragged bedding joints (deep), broken into blocks by
    # fewer, slanted fractures (shallow). Each layer juts out by its own amount and is tilted up a little, so its top
    # catches the key; the layers recede the deeper they are.
    xu = xx / ppu
    def n1(s, amp):                                          # periodic 1D noise along x (px scale s), as a row
        return noise(rng, (1, w), s)[0] * amp
    lipm = dep < LIP
    bounds = []; y0 = LIP + 0.22
    while y0 < Hu + 1.5:
        bounds.append(y0 + n1(1.2 * ppu, 0.16) + n1(0.25 * ppu, 0.05) + np.abs(n1(0.5 * ppu, 0.09)) * (len(bounds) > 0))
        y0 += rng.uniform(0.45, 1.25)
    bounds = np.array(bounds)                                 # (layers, w) in units below the floor's edge
    L = (dep[None] > bounds[:, None, :]).sum(0) - 1           # -1 = lip and undercut, 0.. = rock layers
    nL = len(bounds)
    blk = np.zeros(shape, int)
    for li in range(nL):
        m = L == li
        if not m.any(): continue
        xs = course_layout(rng, (1.4, 3.8), Wu, None)
        mid = bounds[li].mean() + 0.4
        sl = rng.uniform(-0.45, 0.45)
        xj = (xu + sl * (dep - mid) + noise(rng, shape, 0.15 * ppu, 0.08 * ppu) * 0.06) % Wu
        blk[m] = np.searchsorted(xs, xj[m]) % len(xs)
    lip_js = course_layout(rng, (2.6, 4.8), Wu, None)
    blk[lipm] = np.searchsorted(lip_js, xu[lipm]) % len(lip_js)
    L = np.where(lipm, -2, L)
    _, lab = np.unique((L + 2) * 64 + blk, return_inverse=True); lab = lab.reshape(shape); k = lab.max() + 1
    pad = int(1.2 * ppu)
    bo_h = boundary(L, wrap_y=False)
    bo = boundary(lab, wrap_y=False); bo_v = bo & ~bo_h
    dh = smooth(edt(~bo_h, pad, wrap_y=False), 2.0, False) / ppu
    dv = smooth(edt(~bo_v, pad, wrap_y=False), 2.0, False) / ppu
    ch = chips(shape, bo, rng, int(k * 2.0), 0.1 * ppu, 0.4 * ppu, wrap_y=False) / ppu
    de = dh - 0.035 - ch * 0.6 + noise(rng, shape, 0.15 * ppu) * 0.03
    area, cxk, cyk = label_stats(lab, k, shape)
    Lk = np.zeros(k, int); Lk[lab.ravel()] = L.ravel()
    lout = rng.uniform(0.2, 0.8, nL + 2) - 0.4 * np.clip(np.arange(-2, nL) / max(nL - 1, 1), 0, 1)
    out = lout[Lk + 2] + rng.normal(0, 0.07, k)
    gx = rng.normal(0, 0.1, k); gz = rng.uniform(-0.6, -0.05, k)
    isl = Lk == -2
    out[isl] = 1.25 + rng.uniform(-0.03, 0.03, isl.sum()); gx[isl] = 0; gz[isl] = 0
    plane = out[lab] + (gx[lab] * rel(xx, cxk[lab], w) - gz[lab] * (yy - cyk[lab])) / ppu
    bw = 0.1 + 0.12 * rng.random(k)
    t = np.clip(de / bw[lab], 0, 1)
    prof = (1 - (1 - t) ** 1.6) * (1 - 0.5 * (1 - np.clip((dv - 0.01) / 0.16, 0, 1)) ** 2)
    rough_n = fbm(rng, shape, 0.45 * ppu, 4)
    fine = noise(rng, shape, 0.12 * ppu) * 0.02 + noise(rng, shape, 0.04 * ppu) * 0.006
    surf = plane + rough_n * 0.06
    arris = np.clip(dep / 0.22, 0, 1)
    lip_surf = 1.25 - 0.18 * (1 - np.sqrt(1 - (1 - arris) ** 2)) + noise(rng, shape, 0.1 * ppu) * 0.012
    surf = np.where(lipm, lip_surf, surf)
    micro = np.where(de > 0, prof * fine * (1 - lipm * 0.7), 0.0)
    height = np.where(de > 0, prof * surf, 0.0) + micro
    under = (dep >= LIP) & (dep < LIP + 0.22)
    height = np.where(under, np.minimum(height, 0.05), height)
    stone = de > 0

    # colour: bands of slightly different stone, darker with depth; the lip in floor stone
    fa, fd = srgb(pal['wallFace']), srgb(pal['wallLow'])
    band = np.floor((zt + noise(rng, shape, 2.0 * ppu, 0.8 * ppu) * 0.3) / 0.9).astype(int) % 7
    tone = rng.uniform(0, 1, 7)
    bc = to_lin(np.clip((fa[None] * (1 - tone[:, None]) + fd[None] * tone[:, None]) * (1 + rng.normal(0, 0.1, 7))[:, None], 0, 1))
    alb = bc[band] * (1 + rng.normal(0, 0.08, k))[lab][..., None]
    alb = alb * (1 + 0.12 * fbm(rng, shape, 0.5 * ppu, 3))[..., None]
    lipc = to_lin(srgb(pal['floor']) * 0.55 + srgb(pal['trim']) * 0.45)
    alb = np.where(lipm[..., None], lipc[None, None] * (1 + 0.08 * noise(rng, shape, 0.3 * ppu))[..., None], alb)
    dark = lin(pal['wallDark'])
    fade = np.clip((dep - LIP) / (Hu * 0.62), 0, 1) ** 1.1
    alb = alb * (1 - fade[..., None] * 0.5) + dark * fade[..., None] * 0.3
    jm = 1 - sstep(-0.02, 0.05, de)
    jv = (1 - sstep(0.0, 0.06, dv)) * 0.4
    alb = alb * (1 - jm[..., None] * 0.6) + dark * jm[..., None] * 0.6
    alb = alb * (1 - jv[..., None])
    alb = np.where(under[..., None], dark * 1.2, alb)
    rough = np.where(lipm, 0.7, 0.88)
    emit = np.zeros(shape + (3,)); metal = np.zeros(shape)
    if bn == 'choir':
        drip = np.clip((fbm(rng, shape, 0.16 * ppu, 3, sy=2.6 * ppu) - 0.9) / 1.2, 0, 1) * (1 - fade)
        alb = alb * (1 - 0.35 * drip[..., None]) + lin('#22504a') * 0.25 * drip[..., None]
        rough = rough * (1 - 0.5 * drip) + 0.3 * 0.5 * drip
    if bn in ('vaults', 'hub', 'court'):
        vein = crack_mask(shape, lab, rng, {'vaults': 5, 'hub': 2, 'court': 3}[bn], (0.8 * ppu, 1.8 * ppu), 0.1 * ppu, wrap_y=False, bias=math.pi / 2,
                          pick=lambda: (rng.uniform(0.35, 0.62) * h, rng.uniform(0, w)))
        core = np.clip(vein - 0.35, 0, 1) / 0.65
        emit += lin(pal['vein'])[None, None] * (core ** 2)[..., None] * (0.1 if bn != 'court' else 0.16)
        alb = alb * (1 - 0.5 * vein[..., None]) + lin(pal['vein'])[None, None] * 0.12 * ndi.gaussian_filter(core, 5)[..., None]
    # alpha: solid at the top, fading over the bottom ~45%, a little ragged
    za = zt / Hu + noise(rng, (h, w), 0.5 * ppu, 0.3 * ppu) * 0.035
    alpha = sstep(0.0, 0.46, za)
    calib = stone & ~lipm & (dep < 4.5) & (dep > LIP + 0.3)
    if bn in CLIFF_EXTRA:                       # the Circle II and III realms (functions above the Blender section)
        L_ = dict(locals())
        out = CLIFF_EXTRA[bn](L_)
        height, micro, alb, rough, emit, metal, calib = (out.get(n_, L_[n_]) for n_ in ('height', 'micro', 'alb', 'rough', 'emit', 'metal', 'calib'))
    return dict(height=height, albedo=np.clip(alb, 0, 1), rough=rough, emit=emit, metal=metal,
                bump=micro, stone=calib,
                size=(Wu, Hu), wrap_y=False, alpha=alpha, open_top=True, lip=lipm & (dep > 0.25), vein=pal['vein'], floor=pal['floor'])


# --------------------------------------------------------------------------------------------
# Cliffs of the Circle II and III realms: each function gets cliff_maps()'s locals and returns the maps it changes.
# dep = depth below the floor's edge (units); the lip is dep < LIP; rock layer L starts at dep = bounds[L].
# --------------------------------------------------------------------------------------------
def _ledges(m, depth=0.3):
    """0..1: how close a pixel is to the top of its rock layer (ledges catch moss, frost and sand)."""
    L, bounds, dep = m['L'], m['bounds'], m['dep']
    w = dep.shape[1]
    Lc = np.clip(L, 0, len(bounds) - 1)
    top = bounds[Lc, np.arange(w)[None, :]]
    return np.where(L >= 0, 1 - sstep(0.0, depth, dep - top), 0.0)


def _hanging(rng, ppu, Hu, n, x_range, z0, lmin, lmax, r0, r1, wav=0.08, power=1.8):
    """Paths hanging straight down from z0 (drips, roots, icicles)."""
    paths = []
    for i in range(n):
        x = rng.uniform(*x_range); L = lmin + (lmax - lmin) * rng.random() ** power; k_ = max(3, int(L / 0.1))
        ph = rng.uniform(0, TAU); fr = rng.uniform(1.0, 2.5)
        pts = [_xz(ppu, Hu, x + wav * math.sin(ph + fr * L * j / k_) * (j / k_), z0 - L * j / k_) for j in range(k_ + 1)]
        rad = np.linspace(r0, r1, k_ + 1) * ppu * rng.uniform(0.8, 1.2)
        paths.append((pts, rad))
    return paths


def _cliff_warrens(m):
    """Wax spilling over the lip and dripping down the sooty strata."""
    rng, shape, ppu = m['rng'], m['shape'], m['ppu']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; Wu, Hu = CLIFF_U; dep = m['dep']
    soot = np.clip(fbm(rng, shape, 0.25 * ppu, 3, sy=1.5 * ppu) * 0.5 + 0.3, 0, 1) * np.exp(-np.clip(dep - LIP, 0, None) / 2.5)
    alb = alb * (1 - 0.35 * soot)[..., None]
    xs = np.linspace(0, w, 97); ph = rng.uniform(0, TAU, 2)
    ycur = (LIP + 0.05) * ppu + (0.08 * np.sin(xs / w * TAU * 2 + ph[0]) + 0.04 * np.sin(xs / w * TAU * 5 + ph[1])) * ppu
    paths = [([(x, y) for x, y in zip(xs, ycur)], 0.16 * ppu)]
    for p in _hanging(rng, ppu, Hu, 12, (0, Wu), Hu - LIP - 0.05, 0.3, 4.5, 0.15, 0.08, 0.03, 2.2):
        p[1][-1] *= 1.5; p[1][-2] *= 1.2; paths.append(p)
    rh, rr = ridges(shape, paths, wrap_y=False)
    wx = rh > 0.3
    base = ndi.gaussian_filter(height - micro, (0.25 * ppu, 0.25 * ppu), mode=('nearest', 'wrap'))
    height = np.where(wx, np.maximum(height, base + rh / ppu * 0.9), height); micro = np.where(wx, 0.0, micro)
    t = np.clip(rh / np.maximum(rr, 1), 0, 1)
    alb = np.where(wx[..., None], _wax_tone(0.25 + 0.75 * t) * (1 - 0.4 * m['fade'])[..., None], alb); rough = np.where(wx, 0.38, rough)
    calib = calib & ~wx
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _cliff_gloam(m):
    """Moss on the lip and on every ledge; roots hanging from under the lip, a few with glowing tips."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; Wu, Hu = CLIFF_U; dep, lipm = m['dep'], m['lipm']
    fz = noise(rng, shape, 0.03 * ppu) * 0.6 + noise(rng, shape, 0.08 * ppu) * 0.4
    led = _ledges(m, 0.35) * np.clip(0.6 + 0.6 * noise(rng, shape, 0.5 * ppu), 0, 1)
    lipmoss = lipm * sstep(0.2, 0.6, noise(rng, shape, 0.4 * ppu) * 0.5 + 0.5 + 0.3 * (dep / LIP))
    moss = np.clip(np.maximum(led, lipmoss) * (0.8 + 0.4 * fz), 0, 1) * (1 - m['fade'] * 0.7)
    alb = _lerp(alb, _lerp(lin('#22381c'), lin('#3a5626'), np.clip(0.5 + 0.5 * fz, 0, 1)), moss * 0.9)
    height = height + moss * 0.03; micro = micro + moss * fz * 0.01; rough = np.maximum(rough, moss * 0.95)
    paths = _hanging(rng, ppu, Hu, 11, (0, Wu), Hu - LIP - 0.1, 1.0, 6.0, 0.08, 0.025, 0.12, 1.4)
    rh, rr = ridges(shape, paths, wrap_y=False)
    rm = rh > 0.3
    base = ndi.gaussian_filter(height - micro, (0.25 * ppu, 0.25 * ppu), mode=('nearest', 'wrap'))
    height = np.where(rm, np.maximum(height, base + rh / ppu * 0.9 + 0.03), height); micro = np.where(rm, 0.0, micro)
    alb = np.where(rm[..., None], _lerp(lin('#1c140c'), lin('#3e2e20'), np.clip(rh / np.maximum(rr, 1), 0, 1)), alb)
    tips = []
    for pts, rad in paths[::3]:
        tips.append((pts[-1][1], pts[-1][0], 0.09 * ppu))
    td, ti = discs(shape, tips, wrap_y=False, extra=2)
    tm = td > 0
    alb = np.where(tm[..., None], lin('#a8d860'), alb)
    emit = emit + lin(pal['inlay'])[None, None] * (tm * 0.5)[..., None]
    calib = calib & (moss < 0.3) & ~rm & ~tm
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _cliff_rime(m):
    """Frost on the lip and the ledges, faint ice-blue veins, icicles hanging under the lip."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; Wu, Hu = CLIFF_U; dep, lipm, lab = m['dep'], m['lipm'], m['lab']
    fz = noise(rng, shape, 0.02 * ppu) * 0.5 + noise(rng, shape, 0.06 * ppu) * 0.5
    frost = np.clip(np.maximum(_ledges(m, 0.3), lipm * 0.7) * (0.7 + 0.5 * fz), 0, 1) * (1 - m['fade'] * 0.6)
    alb = _lerp(alb, lin('#9ab0c8'), frost * 0.65); micro = micro + frost * np.clip(fz, 0, None) * 0.006; rough = _lerp(rough, 0.8, frost)
    vein = crack_mask(shape, lab, rng, 3, (0.8 * ppu, 1.8 * ppu), 0.1 * ppu, wrap_y=False, bias=math.pi / 2,
                      pick=lambda: (rng.uniform(0.35, 0.62) * h, rng.uniform(0, w)))
    core = np.clip(vein - 0.35, 0, 1) / 0.65
    emit = emit + lin(pal['vein'])[None, None] * (core ** 2)[..., None] * 0.14
    alb = alb * (1 - 0.4 * vein[..., None]) + lin(pal['vein'])[None, None] * 0.1 * ndi.gaussian_filter(core, 5)[..., None]
    paths = []
    x0 = rng.uniform(0, Wu); x = x0
    while x < x0 + Wu - 0.1:
        L = 0.25 + 2.6 * rng.random() ** 2.2; r0 = rng.uniform(0.06, 0.12) + L * 0.03; k_ = max(3, int(L / 0.08))
        z0 = Hu - LIP + 0.02
        paths.append(([_xz(ppu, Hu, x, z0 - L * j / k_) for j in range(k_ + 1)], [max(r0 * (1 - j / k_) ** 1.1, 0.008) * ppu for j in range(k_ + 1)]))
        x += rng.uniform(0.12, 0.6)
    ih, ir = ridges(shape, paths, wrap_y=False)
    im_ = ih > 0.3
    base = ndi.gaussian_filter(height - micro, (0.2 * ppu, 0.2 * ppu), mode=('nearest', 'wrap'))
    height = np.where(im_, np.maximum(height, base + ih / ppu + 0.05), height); micro = np.where(im_, 0.0, micro)
    t = np.clip(ih / np.maximum(ir, 1), 0, 1)
    alb = np.where(im_[..., None], _lerp(lin('#6a8aa8'), lin('#d4e8f6'), t ** 0.6), alb); rough = np.where(im_, 0.12, rough)
    calib = calib & ~im_ & (frost < 0.3)
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _cliff_dunes(m):
    """Bone-sand lying on every ledge and pouring over the lip in two thin falls, bones in the strata, blue soulfire veins."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; Wu, Hu = CLIFF_U; dep, lipm, lab = m['dep'], m['lipm'], m['lab']
    sc = _lerp(lin('#a08868'), lin('#b49c78'), np.clip(0.5 + 0.4 * noise(rng, shape, 0.4 * ppu), 0, 1))
    sand = np.clip(_ledges(m, 0.28) * (0.6 + 0.6 * noise(rng, shape, 0.6 * ppu)), 0, 1) * (1 - m['fade'] * 0.6)
    alb = _lerp(alb, sc, sand * 0.9); height = height + sand * 0.02; micro = micro * (1 - sand); rough = np.maximum(rough, sand * 0.95)
    falls = _hanging(rng, ppu, Hu, 2, (0, Wu), Hu - LIP, 2.0, 4.5, 0.12, 0.2, 0.0, 1.0)
    fh, fr = ridges(shape, falls, wrap_y=False)
    fm = fh > 0.3
    base = ndi.gaussian_filter(height - micro, (0.25 * ppu, 0.25 * ppu), mode=('nearest', 'wrap'))
    tf = np.clip(fh / np.maximum(fr, 1), 0, 1) * np.clip(1.4 - m['fade'] * 1.6, 0, 1)
    height = np.where(fm, np.maximum(height, base + fh / ppu * 0.35 + 0.06), height); micro = np.where(fm, noise(rng, shape, 0.03 * ppu, 0.3 * ppu) * 0.004, micro)
    alb = _lerp(alb, sc * (1 - 0.5 * m['fade'])[..., None], fm * tf * 0.75); rough = np.where(fm, 0.95, rough)
    bones = []
    for i in range(4):
        x = rng.uniform(0, Wu); z = Hu - LIP - rng.uniform(0.6, 3.5); a = rng.normal(0, 0.3); L = rng.uniform(0.5, 0.9)
        bones.append(([_xz(ppu, Hu, x - math.cos(a) * L / 2, z - math.sin(a) * L / 2), _xz(ppu, Hu, x + math.cos(a) * L / 2, z + math.sin(a) * L / 2)], 0.06 * ppu))
    bh, br = ridges(shape, bones, wrap_y=False)
    bm = bh > 0.3
    height = np.where(bm, np.maximum(height, base + bh / ppu * 0.6), height)
    alb = np.where(bm[..., None], lin('#c8b898') * (0.7 + 0.3 * np.clip(bh / np.maximum(br, 1), 0, 1))[..., None] * (1 - 0.5 * m['fade'])[..., None], alb)
    vein = crack_mask(shape, lab, rng, 3, (0.8 * ppu, 1.8 * ppu), 0.1 * ppu, wrap_y=False, bias=math.pi / 2,
                      pick=lambda: (rng.uniform(0.35, 0.62) * h, rng.uniform(0, w)))
    core = np.clip(vein - 0.35, 0, 1) / 0.65
    emit = emit + lin(pal['vein'])[None, None] * (core ** 2)[..., None] * 0.18
    alb = alb * (1 - 0.5 * vein[..., None]) + lin(pal['vein'])[None, None] * 0.1 * ndi.gaussian_filter(core, 5)[..., None]
    calib = calib & (sand < 0.3) & ~fm & ~bm
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _cliff_maw(m):
    """The strata become glossy folds of flesh with dark veins; bile drools over the lip."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; Wu, Hu = CLIFF_U; dep, lipm = m['dep'], m['lipm']
    soft = ndi.gaussian_filter(height, (0.12 * ppu, 0.12 * ppu), mode=('nearest', 'wrap'))
    height = np.where(lipm, height, height * 0.35 + soft * 0.65); micro = micro * 0.3
    alb = alb * np.array([1.15, 0.85, 0.92])
    paths = []
    for i in range(5):
        x, y = rng.uniform(0, w), rng.uniform(LIP + 0.4, 5.5) * ppu
        pts = walk(rng, x, y, rng.uniform(0, TAU), int(rng.integers(10, 22)), 0.14 * ppu, 0.35)
        paths.append((pts, np.linspace(0.055, 0.02, len(pts)) * ppu))
    vh, vr = ridges(shape, paths, wrap_y=False)
    vm = (vh > 0.2) & ~lipm
    height = height + vh / ppu * 0.5 * ~lipm
    alb = _lerp(alb, lin('#30082a'), vm * 0.7 * (1 - m['fade']))
    rough = np.where(lipm, 0.4, 0.28 + 0.08 * noise(rng, shape, 0.3 * ppu))
    dr_ = _hanging(rng, ppu, Hu, 3, (0, Wu), Hu - LIP, 0.5, 2.5, 0.05, 0.08, 0.02, 1.5)
    bh, br = ridges(shape, dr_, wrap_y=False)
    bm = bh > 0.3
    height = np.where(bm, height + bh / ppu * 0.6 + 0.03, height)
    alb = np.where(bm[..., None], lin('#6a8018'), alb); rough = np.where(bm, 0.08, rough)
    emit = emit + lin('#c8e040')[None, None] * (bm * 0.22)[..., None]
    calib = calib & ~vm & ~bm
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


def _cliff_lightless(m):
    """Black glass strata with silver veins and stars."""
    rng, shape, ppu, pal = m['rng'], m['shape'], m['ppu'], m['pal']
    height, micro, alb, rough, emit, calib = m['height'], m['micro'], m['alb'], m['rough'], m['emit'], m['calib']
    h, w = shape; lipm = m['lipm']
    vein = _silver_veins(rng, shape, 4, 0.1 * ppu, wrap_y=False, length=(14, 30)) * (1 - m['fade'] * 0.5)
    alb = _lerp(alb, lin('#8a8aa4'), vein * 0.7)
    emit = emit + lin(pal['vein'])[None, None] * (vein ** 1.5 * 0.14)[..., None]
    st = np.zeros(shape); n_st = int(h * w * 0.0001)
    st[rng.integers(0, h, n_st), rng.integers(0, w, n_st)] = rng.uniform(0.3, 1.0, n_st) ** 2
    st = np.clip(ndi.gaussian_filter(st, 1.2) * 10, 0, 1) * (1 - lipm)
    emit = emit + lin('#e8e8ff')[None, None] * (st * 0.8)[..., None]
    rough = np.where(lipm, 0.35, 0.5)          # glossier than this and the strata's grit glitters with the key light
    micro = micro * 0.5
    calib = calib & (vein < 0.1)
    return dict(height=height, micro=micro, alb=alb, rough=rough, emit=emit, calib=calib)


CLIFF_EXTRA = dict(warrens=_cliff_warrens, gloam=_cliff_gloam, rime=_cliff_rime, dunes=_cliff_dunes, maw=_cliff_maw, lightless=_cliff_lightless)


# --------------------------------------------------------------------------------------------
# Blender: height field -> mesh + material, lights, render
# --------------------------------------------------------------------------------------------
def scene(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'; cy.samples = samples; cy.use_denoising = False
    cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.01
    cy.max_bounces = 4; cy.diffuse_bounces = 3; cy.glossy_bounces = 2
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.sample_clamp_indirect = 4.0
    cy.pixel_filter_type = 'BLACKMAN_HARRIS'; cy.filter_width = 1.5
    sc.render.film_transparent = False
    sc.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    sc.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    sc.render.image_settings.color_depth = '32'
    wd = bpy.data.worlds.new('w'); wd.use_nodes = True; sc.world = wd
    cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'
    co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
    return sc


def world(color, strength):
    bg = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = hex2lin(color); bg.inputs[1].default_value = strength


def sun(name, travel, color, strength, angle=20, shadow=True):
    d = bpy.data.lights.new(name, 'SUN'); d.energy = strength; d.color = hex2lin(color)[:3]; d.angle = R(angle)
    d.use_shadow = shadow
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = Vector(travel).normalized().to_track_quat('-Z', 'Y').to_euler()
    return o


def image(name, arr, color=True):
    """numpy map (row 0 = top) -> Blender float image."""
    a = np.asarray(arr, np.float32)
    if a.ndim == 2: a = np.repeat(a[..., None], 3, -1)
    h, w = a.shape[:2]
    rgba = np.concatenate([a, np.ones((h, w, 1), np.float32)], -1)[::-1]
    im = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Linear Rec.709' if color else 'Non-Color'
    im.pixels.foreach_set(np.ascontiguousarray(rgba).ravel())
    im.pack()
    return im


def heightfield(maps, step, margin):
    """Mesh in local XY (x across, y up the image, z = height) covering the map plus a margin; plus its material."""
    Wu, Hu = maps['size']; H = maps['height'] - maps['bump']
    hpx, wpx = H.shape; ppu = wpx / Wu
    xs = np.arange(-margin, Wu + margin + 1e-6, step)
    ys = np.arange(-margin if maps['wrap_y'] else -0.4, Hu + margin + 1e-6, step)
    X, Y = np.meshgrid(xs, ys)
    Zh = sample(H, X * ppu, (Hu - Y) * ppu, maps['wrap_y'])
    if maps.get('open_top'): Zh = np.where(Y > Hu, 0.0, Zh)
    nx, ny = len(xs), len(ys)
    co = np.stack([X, Y, Zh], -1).reshape(-1, 3).astype(np.float32)
    i = (np.arange(ny - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
    quads = np.stack([i, i + 1, i + 1 + nx, i + nx], -1).astype(np.int32)
    me = bpy.data.meshes.new('hf')
    me.vertices.add(len(co)); me.vertices.foreach_set('co', co.ravel())
    me.loops.add(quads.size); me.loops.foreach_set('vertex_index', quads.ravel())
    me.polygons.add(len(quads)); me.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(quads), bool))
    # shading normals straight from the height map's gradient: a triangulated grid on steep bevels would stripe
    gy, gx = np.gradient(H)
    hx = gx * ppu; hy = -gy * ppu                       # d height / d x, d height / d y (y up the image)
    nx_ = sample(-hx, X * ppu, (Hu - Y) * ppu, maps['wrap_y']); ny_ = sample(-hy, X * ppu, (Hu - Y) * ppu, maps['wrap_y'])
    if maps.get('open_top'): nx_ = np.where(Y > Hu, 0.0, nx_); ny_ = np.where(Y > Hu, 0.0, ny_)
    nrm = np.stack([nx_, ny_, np.ones_like(nx_)], -1).reshape(-1, 3)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    me.normals_split_custom_set_from_vertices(nrm.astype(np.float32))
    ob = bpy.data.objects.new('hf', me); bpy.context.scene.collection.objects.link(ob)

    m = bpy.data.materials.new('hf'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes.new; L = nt.links.new
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = N('ShaderNodeTexCoord'); mp = N('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / Wu, 1 / Hu, 1)
    L(tc.outputs['Object'], mp.inputs['Vector'])

    def tex(arr, color, name):
        t = N('ShaderNodeTexImage'); t.image = image(name, arr, color); t.extension = 'REPEAT'; t.interpolation = 'Linear'
        L(mp.outputs[0], t.inputs['Vector']); return t
    L(tex(maps['albedo'], True, 'alb').outputs['Color'], b.inputs['Base Color'])
    L(tex(maps['rough'], False, 'rough').outputs['Color'], b.inputs['Roughness'])
    L(tex(maps['metal'], False, 'metal').outputs['Color'], b.inputs['Metallic'])
    if maps['emit'].max() > 0:
        L(tex(maps['emit'], True, 'emit').outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = 1.0
    bt = tex(maps['bump'], False, 'bump')
    bump = N('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1.0; bump.inputs['Distance'].default_value = 1.0
    L(bt.outputs['Color'], bump.inputs['Height']); L(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Specular IOR Level'].default_value = 0.35
    me.materials.append(m)
    return ob


def plane(name, size, loc, color, camera=False):
    me = bpy.data.meshes.new(name)
    sx, sy = size
    me.from_pydata([(-sx / 2, -sy / 2, 0), (sx / 2, -sy / 2, 0), (sx / 2, sy / 2, 0), (-sx / 2, sy / 2, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); ob.location = loc
    ob.data.materials.append(lib.mat(color, 0.9, tex=0, ground=0))
    ob.visible_camera = camera
    return ob


def render_maps(kind, maps, out_w, out_h, samples, ss=2):
    sc = scene(samples)
    Wu, Hu = maps['size']
    pal_vein = maps.get('vein', '#ff7a2a')
    sc.render.resolution_x, sc.render.resolution_y = out_w * ss, out_h * ss
    sc.render.resolution_percentage = 100
    cam = sc.camera
    cam.data.clip_start = 0.1; cam.data.clip_end = 200
    if kind == 'floor':
        heightfield(maps, 0.028, 1.6)
        cam.data.ortho_scale = Wu
        cam.location = (Wu / 2, Hu / 2, 40); cam.rotation_euler = (0, 0, 0)
        world('#a89cb4', 0.55)
        # key from game north (image top), high and soft; a dim fill from the south-west without shadows
        sun('key', (0.0, -math.cos(R(58)), -math.sin(R(58))), '#fff0dc', 2.6, angle=28)
        f = sun('fill', (0.5, 0.7, -0.75), '#b8c0ff', 0.35, angle=40, shadow=False); f.visible_glossy = False
    else:
        ob = heightfield(maps, 0.025, 1.4)
        ob.rotation_euler = (R(90), 0, 0)                 # local y -> up, height -> towards the camera (-Y)
        cam.data.ortho_scale = max(Wu, Hu)
        cam.location = (Wu / 2, -40, Hu / 2); cam.rotation_euler = (R(90), 0, 0)
        world('#a89cb4', 0.65)
        sun('key', (0.0, math.sin(R(40)), -math.cos(R(40))), '#fff0dc', 2.6, angle=26)
        if kind == 'wall':
            plane('floor', (Wu + 6, 10), (Wu / 2, -5, 0.0), maps.get('floor', '#3a2a2a'))
        else:
            plane('top', (Wu + 6, 10), (Wu / 2, 5.0, Hu), maps.get('floor', '#3a2a2a'))
            u = sun('under', (0.0, 0.35, 1.0), pal_vein, 0.55, angle=40, shadow=False); u.visible_glossy = False
    os.makedirs(TMPD, exist_ok=True)
    rgba = lib._render(os.path.join(TMPD, f'_r_{kind}'))
    return lib._down(rgba, ss)[..., :3]


def finish(kind, bn, rgb, maps, out_w, out_h):
    """Linear render -> calibrated sRGB uint8 (RGBA for cliffs)."""
    pal = PAL[bn]
    hh, ww = maps['height'].shape
    def down(a):
        a = a.astype(float)
        return np.asarray(Image.fromarray(a.astype(np.float32), 'F').resize((out_w, out_h), Image.BOX))
    stone = down(maps['stone']) > 0.99
    L = lum(rgb)
    if kind == 'floor': target = lum(mixh(pal['floor'], pal['floor2'], 0.45)) * 1.12
    elif kind == 'wall': target = lum(mixh(pal['wallFace'], pal['wallLow'], 0.45)) * 1.05
    else: target = lum(mixh(pal['wallFace'], pal['wallLow'], 0.3)) * 0.95
    k = target / max(np.median(L[stone]), 1e-6)
    rgb = rgb * k
    # a soft bloom around the emissive bits
    em = np.stack([down(maps['emit'][..., c]) for c in range(3)], -1)
    if em.max() > 0:
        wrap = kind == 'floor'
        for s, a in ((1.5, 0.35), (5.0, 0.25)):
            rgb = rgb + np.stack([ndi.gaussian_filter(em[..., c], s, mode='wrap' if wrap else 'nearest') for c in range(3)], -1) * a
    rgb = np.where(rgb <= 0.8, rgb, 0.8 + 0.2 * np.tanh((rgb - 0.8) / 0.2))
    out = lib._srgb(rgb)
    if kind == 'cliff':
        a = down(maps['alpha'])[..., None]
        out = np.concatenate([out, a], -1)
    print(f'    {kind}_{bn}: exposure x{k:.2f}, stone median {np.median(L[stone]) * k:.3f} (target {target:.3f})')
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def build(bn, kind, preview=False):
    t0 = time.time()
    spec = SPECS[kind]
    if kind == 'floor': maps = floor_maps(bn, N=1024 if preview else 1536)
    elif kind == 'wall': maps = wall_maps(bn, ppu=60 if preview else PPU)
    else: maps = cliff_maps(bn, ppu=60 if preview else PPU)
    t1 = time.time()
    rgb = render_maps(kind, maps, spec['w'], spec['h'], 24 if preview else 160)
    img = finish(kind, bn, rgb, maps, spec['w'], spec['h'])
    im = Image.fromarray(img, 'RGBA' if img.shape[-1] == 4 else 'RGB')
    os.makedirs(TMPD, exist_ok=True)
    im.save(os.path.join(TMPD, f'{kind}_{bn}.png'))
    if not preview:
        os.makedirs(OUT, exist_ok=True)
        p = os.path.join(OUT, f'{kind}_{bn}.webp')
        im.save(p, 'WEBP', **WEBP)
        print(f'  {p}: {im.width}x{im.height}, {os.path.getsize(p) // 1024} KB (maps {t1 - t0:.0f}s, render {time.time() - t1:.0f}s)', flush=True)
    else:
        print(f'  preview {kind}_{bn} (maps {t1 - t0:.0f}s, render {time.time() - t1:.0f}s)', flush=True)
    return im


def write_envdata():
    ent = []
    for bn in PAL:
        f, w, c = SPECS['floor'], SPECS['wall'], SPECS['cliff']
        ent.append(f"  {bn}: {{ floor: {{ file: 'assets/env/floor_{bn}.webp', px: {f['w']}, game: {f['game'][0]} }}, "
                   f"wall: {{ file: 'assets/env/wall_{bn}.webp', w: {w['w']}, h: {w['h']}, gw: {w['game'][0]}, gh: {w['game'][1]} }}, "
                   f"cliff: {{ file: 'assets/env/cliff_{bn}.webp', w: {c['w']}, h: {c['h']}, gw: {c['game'][0]}, gh: {c['game'][1]} }} }},")
    js = ('// Generated by tools/blender/env.py. Do not edit by hand.\n'
          '// floor: seamless top-down tile, image right = east, image down = south; px covers game x game px.\n'
          '// wall / cliff: front views, seamless left-right; w x h px cover gw x gh game px.\n'
          'export const ENV = {\n' + '\n'.join(ent) + '\n};\n')
    open(os.path.join(lib.ROOT, 'src', 'envdata.js'), 'w').write(js)


def main():
    args = sys.argv[1:]
    preview = '--preview' in args
    only = None
    for a in args:
        if a.startswith('--only'): only = a.split('=')[1].split(',') if '=' in a else None
    if '--only' in args: only = args[args.index('--only') + 1].split(',')
    names = [a for a in args if a in PAL] or list(PAL)
    kinds = only or ['floor', 'wall', 'cliff']
    for bn in names:
        for kind in kinds:
            build(bn, kind, preview)
    if not preview: write_envdata()


if __name__ == '__main__':
    main()
