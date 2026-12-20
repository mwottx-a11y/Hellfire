"""Tallow Warrens column. An engaged wall column standing against a wall that faces game south. Origin: centre of its back edge on the floor.
The game mirrors it horizontally for east walls (it then faces west).
Frames: a. Built by column() in props/_kit.py (_column_warrens)."""
from props._kit import *

SPEC = spec('column_warrens', **CELL['column'])
FRAMES = [('a', dict())]
STATES = {}
WALK = []


def build(root, p):
    column(root, 'warrens', p)
