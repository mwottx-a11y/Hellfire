"""Drowned Choir pillar. A free-standing pillar filling one floor tile (4.8 x 4.8 units, game-aligned).
Frames: a = intact, b = weathered and cracked. Built by pillar() in props/_kit.py."""
from props._kit import *

SPEC = spec('pillar_choir', **CELL['pillar'])
FRAMES = [('a', dict(v=0)), ('b', dict(v=1))]
STATES = {}
WALK = []


def build(root, p):
    pillar(root, 'choir', p)
