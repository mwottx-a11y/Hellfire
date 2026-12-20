"""Lightless Throne decor. Non-blocking floor clutter, six pieces.
Frames: d0 .. d5 (see _decor_lightless in _kit.py). Built by decor() in props/_kit.py."""
from props._kit import *

SPEC = spec('decor_lightless', **CELL['decor'])
FRAMES = [(f'd{k}', dict(k=k)) for k in range(6)]
STATES = {}
WALK = []


def build(root, p):
    decor(root, 'lightless', p)
