"""Review sheets for restyling characters (nothing is written to the repo).

  HF_TMP=/some/tmp python review.py wick imp              old vs new -> $HF_TMP/review/<id>_old_vs_new.png
  HF_TMP=/some/tmp python review.py --shading wick imp    soft vs toon -> $HF_TMP/review/shading.png

old vs new: "old" is the sheet and meta in git HEAD, "new" the ones in the working tree. Rows: every frame seen from the
front, old then new, then the five directions of the idle frame, old then new. A faint line marks the feet.
--shading renders the idle frame once in five directions and post-processes the same passes both ways (lib.LOOK).
"""
import sys, os, io, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TMP = os.environ.get('HF_TMP', '/tmp/hellfire-blender')
OUT = os.path.join(TMP, 'review')
BG = (30, 34, 58, 255)


def _git(path):
    return subprocess.run(['git', '-C', ROOT, 'show', f'HEAD:{path}'], capture_output=True, check=True).stdout


def _strip(img, meta, cells, label, zoom):
    """One labelled row of cells [(frame, col)] cut from a sheet."""
    c = meta['cell']; names = meta['frames']
    row = Image.new('RGBA', (len(cells) * c, c + 14), BG)
    d = ImageDraw.Draw(row)
    for i, (fr, col) in enumerate(cells):
        if fr in names:
            r = names.index(fr) if isinstance(names, list) else names[fr]
            row.alpha_composite(img.crop((col * c, r * c, (col + 1) * c, (r + 1) * c)), (i * c, 14))
            d.line([(i * c + 8, 14 + meta['ay']), ((i + 1) * c - 8, 14 + meta['ay'])], fill=(80, 90, 130, 255))
        d.text((i * c + 4, 1), f'{label} {fr}' + (f' d{col}' if col else ''), fill=(200, 205, 230, 255))
    return row.resize((row.width * zoom, row.height * zoom), Image.LANCZOS) if zoom > 1 else row


def old_vs_new(cid, zoom=1):
    old = Image.open(io.BytesIO(_git(f'assets/sprites/{cid}.webp'))).convert('RGBA')
    om = json.loads(_git(f'tools/blender/meta/{cid}.json'))
    new = Image.open(os.path.join(ROOT, 'assets', 'sprites', f'{cid}.webp')).convert('RGBA')
    nm = json.load(open(os.path.join(HERE, 'meta', f'{cid}.json')))
    frames = list(dict.fromkeys(om['frames'] + nm['frames']))
    rows = [_strip(old, om, [(f, 0) for f in frames], 'old', zoom), _strip(new, nm, [(f, 0) for f in frames], 'new', zoom),
            _strip(old, om, [('idle', k) for k in range(5)], 'old', zoom), _strip(new, nm, [('idle', k) for k in range(5)], 'new', zoom)]
    sheet = Image.new('RGBA', (max(r.width for r in rows), sum(r.height for r in rows)), BG)
    y = 0
    for r in rows:
        sheet.alpha_composite(r, (0, y)); y += r.height
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f'{cid}_old_vs_new.png'); sheet.convert('RGB').save(out); print(out)


def shading(ids, zoom=2):
    import importlib, lib
    rows = []
    for cid in ids:
        mod = importlib.import_module('chars.' + cid)
        caps = {}
        lib.render_character(mod, frames=['idle'], look='toon', capture=lambda fr, di, P, ctx: caps.__setitem__(di, (P, ctx)))
        for look in ('soft', 'toon'):
            ctx = caps[0][1]; c = ctx['cell']
            row = Image.new('RGBA', (5 * c, c + 12), BG)
            ImageDraw.Draw(row).text((4, 1), f'{cid}: {look}', fill=(200, 205, 230, 255))
            for di, (P, ctx) in sorted(caps.items()):
                s = ctx['spec']
                img = lib.process_look(P, c, look, s['toon'], s['bloom'], s['outline'], s['exposure'], ctx['lkey'], ctx['rim'])
                row.alpha_composite(Image.fromarray(img, 'RGBA'), (di * c, 12))
            rows.append(row.resize((row.width * zoom, row.height * zoom), Image.LANCZOS))
    sheet = Image.new('RGBA', (max(r.width for r in rows), sum(r.height for r in rows)), BG)
    y = 0
    for r in rows:
        sheet.alpha_composite(r, (0, y)); y += r.height
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, 'shading.png'); sheet.convert('RGB').save(out); print(out)


if __name__ == '__main__':
    ids = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--shading' in sys.argv: shading(ids)
    else:
        for cid in ids: old_vs_new(cid)
