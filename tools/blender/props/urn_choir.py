"""Drowned Choir urn. Breakable pottery in three shapes.
Frames: v0 = amphora, v1 = lidded pot, v2 = slender jar. Built by urn() in props/_kit.py."""
from props._kit import *

SPEC = spec('urn_choir', **CELL['urn'])
FRAMES = [('v0', dict(v=0)), ('v1', dict(v=1)), ('v2', dict(v=2))]
STATES = {}
WALK = []


def build(root, p):
    urn(root, 'choir', p)
