"""The Scene base class every scene builds on."""

import random

from ..canvas import Canvas
from ..util import LOOP


class Scene:
    name = "scene"
    loop = LOOP               # frames before the scene repeats (a multiple of LOOP)

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rng = random.Random(self.name)
        self.base = Canvas(w, h)
        self.build()

    def build(self):
        raise NotImplementedError

    def animate(self, cv, t):
        raise NotImplementedError

    def frame(self, t):
        cv = self.base.copy()
        self.animate(cv, t % self.loop)
        return cv

    def overlay(self, n):
        """Cells drawn on top of the cached loop frame, for events that do not
        repeat every loop.  `n` is the global frame counter."""
        return []
