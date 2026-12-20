"""Ossuary Dunes urn. Breakable pottery in three shapes.
Frames: v0 = canopic amphora, v1 = canopic jar with a cat-head lid, v2 = slender jar with a gold ankh. Built by urn() in props/_kit.py."""
from props._kit import *

SPEC = spec('urn_dunes', **CELL['urn'])
FRAMES = [('v0', dict(v=0)), ('v1', dict(v=1)), ('v2', dict(v=2))]
STATES = {}
WALK = []


def build(root, p):
    urn(root, 'dunes', p)
