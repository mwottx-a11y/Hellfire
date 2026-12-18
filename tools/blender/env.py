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
}
SEEDS = dict(hub=7, vaults=11, choir=23, court=31)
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


# --------------------------------------------------------------------------------------------
# Floor
# --------------------------------------------------------------------------------------------
FLOOR = {
    # layout: 'ashlar' = rectangles of mixed sizes packed without a grid; 'poly' = irregular polygons (weighted Voronoi)
    'hub':    dict(layout='ashlar', sizes=(2.3, 6.2), slabs=[(7.0, 5.6)], warp=0.11, gap=0.085, bevel=0.30, height=0.32, rough=0.78, split=0.12, cracks=7, hollow=0.07, jitter=0.10),
    'vaults': dict(layout='poly', rmin=1.15, rmax=3.0, warp=0.13, gap=0.085, bevel=0.28, height=0.34, rough=0.8, split=0.12, cracks=9, hollow=0.06, jitter=0.11),
    'choir':  dict(layout='ashlar', sizes=(2.8, 7.0), slabs=[(8.0, 6.4)], aspect=1.8, warp=0.10, gap=0.085, bevel=0.36, height=0.30, rough=0.7, split=0.2, cracks=8, hollow=0.07, jitter=0.09),
    'court':  dict(layout='ashlar', sizes=(2.4, 6.0), aspect=2.4, warp=0.04, gap=0.065, bevel=0.16, height=0.26, rough=0.6, split=0.06, cracks=5, hollow=0.03, jitter=0.07),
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
    ch = chips(shape, bo, rng, int(k0 * (0.6 if bn == 'court' else 1.4)), 0.08 * ppu, 0.26 * ppu) / ppu * 0.8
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
    tx_, ty_ = rng.normal(0, 0.006, k), rng.normal(0, 0.006, k)
    area1, cx1, cy1 = label_stats(lab, k, shape)
    top = hk[lab] + (tx_[lab] * rel(xx, cx1[lab], N) + ty_[lab] * rel(yy, cy1[lab], N)) / ppu
    hol = np.clip(fbm(rng, shape, 0.9 * ppu, 3) + 0.2, 0, None) * sstep(0.15, 1.0, d_o) * cfg['hollow']
    gk = 0.35 if bn == 'court' else 1.0
    grain = (fbm(rng, shape, 0.22 * ppu, 3) * 0.008 + noise(rng, shape, 0.04 * ppu) * 0.0018) * gk
    pits = speckle(rng, shape, 0.0012 if bn == 'vaults' else 0.0005, 0.6, 1.8)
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

    return dict(height=height, albedo=np.clip(alb, 0, 1), rough=np.clip(rough, 0.03, 1), emit=emit, metal=metal,
                bump=micro, stone=stone & (cr < 0.1), size=(P, P), wrap_y=True)


# --------------------------------------------------------------------------------------------
# Walls
# --------------------------------------------------------------------------------------------
WALL = {
    'hub':    dict(courses=5, var=0.22, bw=(2.2, 4.6), gap=0.09, bevel=0.26, pillow=1.5, warp=0.08, protrude=0.25, rough=0.82),
    'vaults': dict(courses=5, var=0.25, bw=(2.0, 4.8), gap=0.09, bevel=0.2, pillow=1.6, warp=0.09, protrude=0.3, rough=0.85),
    'choir':  dict(courses=5, var=0.2, bw=(2.4, 4.8), gap=0.09, bevel=0.3, pillow=1.4, warp=0.08, protrude=0.2, rough=0.64),
    'court':  dict(courses=5, var=0.04, bw=(2.8, 4.8), gap=0.06, bevel=0.14, pillow=1.0, warp=0.025, protrude=0.12, rough=0.5),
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
            if bn != 'court' and r < 0.16 and width > 2.6:            # two small blocks stacked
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
    if bn == 'court': ch *= 0.4; edge_n *= 0.4
    de = d - cfg['gap'] - ch + edge_n
    bw = cfg['bevel'] * (0.8 + 0.4 * rng.random(k))[lab]
    t = np.clip(de / bw, 0, 1)
    prof = 1 - (1 - t) ** cfg['pillow'] if bn != 'court' else np.clip(t, 0, 1) ** 0.8
    face = 0.42 + np.where(rng.random(k) < 0.3, rng.uniform(0.05, cfg['protrude'], k), rng.uniform(0, 0.06, k))
    face[is_top] = 0.40
    face[is_pl] = 0.42 + cfg['protrude'] + 0.22
    area, cxk, cyk = label_stats(lab, k, shape)
    tilt = rng.normal(0, 0.014, (k, 2))
    surf = face[lab] + (tilt[lab, 0] * rel(xx, cxk[lab], w) + tilt[lab, 1] * (yy - cyk[lab])) / ppu
    rough_face = fbm(rng, shape, 0.55 * ppu, 3) * (0.035 if bn != 'court' else 0.01) + noise(rng, shape, 0.07 * ppu) * (0.005 if bn != 'court' else 0.002)
    pits = speckle(rng, shape, 0.0016 if bn == 'vaults' else 0.0005, 0.7, 1.8, wrap_y=False)
    cr = crack_mask(shape, lab, rng, 6 if bn != 'court' else 2, (0.6 * ppu, 2.2 * ppu), 0.1 * ppu, wrap_y=False)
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

    return dict(height=height, albedo=np.clip(alb, 0, 1), rough=np.clip(rough, 0.03, 1), emit=emit, metal=metal,
                bump=micro, stone=stone & ~pl & (lab != k - 1) & (cr < 0.1),
                size=(Wu, Hu), wrap_y=False, floor=pal['floor'])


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
    return dict(height=height, albedo=np.clip(alb, 0, 1), rough=rough, emit=emit, metal=metal,
                bump=micro, stone=stone & ~lipm & (dep < 4.5) & (dep > LIP + 0.3),
                size=(Wu, Hu), wrap_y=False, alpha=alpha, open_top=True, lip=lipm & (dep > 0.25), vein=pal['vein'], floor=pal['floor'])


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
