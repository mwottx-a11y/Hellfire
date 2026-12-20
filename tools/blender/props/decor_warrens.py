"""Tallow Warrens decor. Non-blocking floor clutter, six pieces.
Frames: d0 .. d5 (see _decor_warrens in _kit.py). Built by decor() in props/_kit.py."""
from props._kit import *

SPEC = spec('decor_warrens', **CELL['decor'])
FRAMES = [(f'd{k}', dict(k=k)) for k in range(6)]
STATES = {}
WALK = []


def build(root, p):
    decor(root, 'warrens', p)
