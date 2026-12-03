"""The scenes, in the order the keys 1-5 and the arrows cycle through them.

To add one: create a module here with a Scene subclass (build, animate, and
an `ambience` sound recipe), then list it in SCENES."""

from .base import Scene
from .campfire import Campfire
from .milkyway import NightSky
from .river import River
from .sunset import Sunset
from .waterfall import Waterfall

SCENES = [Waterfall, Campfire, River, Sunset, NightSky]

__all__ = ["SCENES", "Scene", "scene_named"]


def scene_named(name):
    return next(s for s in SCENES if s.name == name)
