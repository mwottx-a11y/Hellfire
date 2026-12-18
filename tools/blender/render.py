"""Render character and prop sprite sheets.

  python render.py wick imp          full quality -> assets/sprites/<id>.webp + tools/blender/meta/<id>.json
  python render.py imp --preview     fast draft of every frame -> $HF_TMP/<id>_preview.png (nothing written to the repo)
  python render.py imp --frames idle,attack --preview
  python render.py imp --preview --look=soft      try another look than the SPEC's ('classic', 'soft' or 'toon')
  python render.py --all             every character in chars/
  python render.py --props pillar_vaults urn_choir     props (modules in props/)
  python render.py --props --all     every prop

An id is looked up in chars/ first, then in props/; --props only changes what --all means.
Needs: pip install bpy numpy pillow OpenEXR
"""
import sys, os, importlib, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

args = [a for a in sys.argv[1:] if not a.startswith('--')]
opts = {a.split('=')[0]: (a.split('=') + [''])[1] for a in sys.argv[1:] if a.startswith('--')}
folder = 'props' if '--props' in opts else 'chars'
if '--all' in opts:
    args = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(lib.HERE, folder, '*.py')) if not os.path.basename(p).startswith('_'))
frames = opts['--frames'].split(',') if opts.get('--frames') else None
for cid in args:
    pkg = 'chars' if os.path.exists(os.path.join(lib.HERE, 'chars', cid + '.py')) else 'props'
    mod = importlib.import_module(pkg + '.' + cid)
    lib.render_character(mod, frames=frames, preview='--preview' in opts, look=opts.get('--look') or None)
