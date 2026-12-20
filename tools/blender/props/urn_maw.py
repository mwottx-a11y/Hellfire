"""Crimson Maw urn. Breakable pottery in three shapes.
Frames: v0 = egg pod, v1 = sac under a bone lid, v2 = polyp with a toothy mouth. Built by urn() in props/_kit.py."""
from props._kit import *

SPEC = spec('urn_maw', **CELL['urn'])
FRAMES = [('v0', dict(v=0)), ('v1', dict(v=1)), ('v2', dict(v=2))]
STATES = {}
WALK = []


def build(root, p):
    urn(root, 'maw', p)
