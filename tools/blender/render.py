"""Render character sprite sheets.

  python render.py wick imp          full quality -> assets/sprites/<id>.webp + tools/blender/meta/<id>.json
  python render.py imp --preview     fast draft of every frame -> $HF_TMP/<id>_preview.png (nothing written to the repo)
  python render.py imp --frames idle,attack --preview
  python render.py --all

Needs: pip install bpy numpy pillow OpenEXR
"""
import sys, os, importlib, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

args = [a for a in sys.argv[1:] if not a.startswith('--')]
opts = {a.split('=')[0]: (a.split('=') + [''])[1] for a in sys.argv[1:] if a.startswith('--')}
if '--all' in opts:
    args = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(lib.HERE, 'chars', '*.py')) if not p.endswith('__init__.py'))
frames = opts['--frames'].split(',') if opts.get('--frames') else None
for cid in args:
    mod = importlib.import_module('chars.' + cid)
    lib.render_character(mod, frames=frames, preview='--preview' in opts)
