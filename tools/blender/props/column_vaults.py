"""Cinder Vaults column. An engaged wall column standing against a wall that faces game south. Origin: centre of its back edge on the floor.
The game mirrors it horizontally for east walls (it then faces west).
Frames: a. Built by column() in props/_kit.py."""
from props._kit import *

SPEC = spec('column_vaults', **CELL['column'])
FRAMES = [('a', dict())]
STATES = {}
WALK = []


def build(root, p):
    column(root, 'vaults', p)
