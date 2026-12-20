"""Gloam Garden urn. Breakable pottery in three shapes.
Frames: v0 = amphora climbed by ivy, v1 = lidded pot with mushrooms, v2 = jar sprouting a bulb-flower. Built by urn() in props/_kit.py."""
from props._kit import *

SPEC = spec('urn_gloam', **CELL['urn'])
FRAMES = [('v0', dict(v=0)), ('v1', dict(v=1)), ('v2', dict(v=2))]
STATES = {}
WALK = []


def build(root, p):
    urn(root, 'gloam', p)
