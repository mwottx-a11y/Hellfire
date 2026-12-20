"""Tallow Warrens urn. Breakable pottery in three shapes.
Frames: v0 = wax-slobbered amphora, v1 = lidded pot sealed with red wax, v2 = jar with a candle burning in its mouth. Built by urn() in props/_kit.py."""
from props._kit import *

SPEC = spec('urn_warrens', **CELL['urn'])
FRAMES = [('v0', dict(v=0)), ('v1', dict(v=1)), ('v2', dict(v=2))]
STATES = {}
WALK = []


def build(root, p):
    urn(root, 'warrens', p)
