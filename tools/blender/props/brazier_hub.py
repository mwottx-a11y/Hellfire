"""Last Hearth brazier. A standing brazier with hot coals; the game draws the flame at the 'fire' anchor (centre of the bowl rim).
Frames: a. Built by brazier() in props/_kit.py."""
from props._kit import *

SPEC = spec('brazier_hub', **CELL['brazier'])
FRAMES = [('a', dict())]
STATES = {}
WALK = []


def build(root, p):
    brazier(root, 'hub', p)
