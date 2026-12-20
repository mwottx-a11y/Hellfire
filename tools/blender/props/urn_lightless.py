"""Lightless Throne urn. Breakable pottery in three shapes.
Frames: v0 = amphora, v1 = lidded pot with a silver star, v2 = slender jar; faceted black glass in silver bands. Built by urn() in props/_kit.py."""
from props._kit import *

SPEC = spec('urn_lightless', **CELL['urn'])
FRAMES = [('v0', dict(v=0)), ('v1', dict(v=1)), ('v2', dict(v=2))]
STATES = {}
WALK = []


def build(root, p):
    urn(root, 'lightless', p)
