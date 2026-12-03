"""atmos -- looping ASCII ambiences for your terminal.

Scenes: waterfall, campfire, river, sunset, milkyway, meadow. Every animation is periodic over LOOP
frames, so each scene is a seamless 4 second loop (at the default 8 fps).

Keys:  <- / -> (or p / n, space)  switch scene
       1-6                        jump to a scene
       s                          ambient sound on / off
       q / Esc / Ctrl-C           quit

As a progress bar (a scene above, your output and the bar below):

    from atmos import progress
    for x in progress(items, desc="work"):
        ...
"""

__version__ = "0.1.0"

from .bar import prange, progress  # noqa: E402

__all__ = ["progress", "prange"]
