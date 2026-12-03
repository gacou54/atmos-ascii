"""Turning a canvas into ANSI escape sequences (truecolor or 256 colours).

A full frame is only drawn once per scene.  After that each frame is sent as a
patch: the cells that differ from the previous loop frame, in runs.  Patches
depend only on the loop position, so they are computed during the first pass
through the loop and replayed from then on."""

from __future__ import annotations

from .canvas import Canvas

# Unchanged cells between two changed ones are rewritten rather than skipped
# when the gap is at most this wide: cheaper than a cursor move (~8 bytes).
GAP = 4


def _to256(c):
    r, g, b = c
    if abs(r - g) < 10 and abs(g - b) < 10:
        if r < 8:
            return 16
        if r > 238:
            return 231
        return 232 + round((r - 8) / 247 * 24)
    q = lambda v: 0 if v < 48 else 1 if v < 115 else (v - 35) // 40
    return 16 + 36 * q(r) + 6 * q(g) + q(b)


class Renderer:
    def __init__(self, truecolor: bool):
        self.truecolor = truecolor
        self._fg, self._bg = {}, {}

    def fg(self, c):
        s = self._fg.get(c)
        if s is None:
            s = f"\x1b[38;2;{c[0]};{c[1]};{c[2]}m" if self.truecolor else f"\x1b[38;5;{_to256(c)}m"
            self._fg[c] = s
        return s

    def bg(self, c):
        s = self._bg.get(c)
        if s is None:
            s = f"\x1b[48;2;{c[0]};{c[1]};{c[2]}m" if self.truecolor else f"\x1b[48;5;{_to256(c)}m"
            self._bg[c] = s
        return s

    def _span(self, out, y, x, chs, fgs, bgs, state):
        """Append the cells chs/fgs/bgs starting at (x, y).  `state` is the
        (fg, bg) escape codes the terminal is known to be in; returns the new one."""
        out.append(f"\x1b[{y + 1};{x + 1}H")
        lf, lb = state
        for c, f, b in zip(chs, fgs, bgs):
            b = self.bg(b)
            if b != lb:
                out.append(b)
                lb = b
            if c != " ":
                f = self.fg(f)
                if f != lf:
                    out.append(f)
                    lf = f
            out.append(c)
        return lf, lb

    def render(self, cv: Canvas) -> str:
        """The whole canvas."""
        out, state = [], (None, None)
        for y in range(cv.h):
            state = self._span(out, y, 0, cv.ch[y], cv.fg[y], cv.bg[y], state)
        out.append("\x1b[0m")
        return "".join(out)

    def diff(self, old: Canvas, new: Canvas):
        """What turns `old` into `new` on screen: (escape string, runs), where
        runs are (y, x, chars, fgs, bgs) slices of `new`, for `patch`."""
        out, runs, state = [], [], (None, None)
        bg, fg = self.bg, self.fg
        for y in range(new.h):
            oc, of, ob = old.ch[y], old.fg[y], old.bg[y]
            nc, nf, nb = new.ch[y], new.fg[y], new.bg[y]
            if oc == nc and ob == nb and of == nf:
                continue
            x0 = x1 = -1
            for x in range(new.w):
                c = nc[x]
                # colours are compared as sent (in 256-colour mode close shades
                # are the same); a space's foreground is invisible
                if c != oc[x] or (nb[x] != ob[x] and bg(nb[x]) != bg(ob[x])) or \
                        (c != " " and nf[x] != of[x] and fg(nf[x]) != fg(of[x])):
                    if x0 < 0:
                        x0 = x
                    elif x - x1 > GAP:
                        runs.append((y, x0, nc[x0:x1], nf[x0:x1], nb[x0:x1]))
                        x0 = x
                    x1 = x + 1
            if x0 >= 0:
                runs.append((y, x0, nc[x0:x1], nf[x0:x1], nb[x0:x1]))
        for run in runs:
            state = self._span(out, *run, state)
        return "".join(out), runs

    @staticmethod
    def patch(cv: Canvas, runs):
        """Apply the runs of a `diff` to `cv` in place."""
        for y, x, chs, fgs, bgs in runs:
            x1 = x + len(chs)
            cv.ch[y][x:x1] = chs
            cv.fg[y][x:x1] = fgs
            cv.bg[y][x:x1] = bgs

    def cells(self, cv: Canvas, cells) -> str:
        """Redraw single (x, y) cells of `cv`, to erase what was drawn over them."""
        out, state = [], (None, None)
        for x, y in sorted(cells, key=lambda p: (p[1], p[0])):
            state = self._span(out, y, x, cv.ch[y][x], (cv.fg[y][x],), (cv.bg[y][x],), state)
        return "".join(out)


class Player:
    """Draws a scene's frames, sending only what changed since the last one.

    The first frame is drawn whole.  Each later loop frame is a patch of the
    cells that differ from the frame before it; patches depend only on the
    loop position, so they are worked out during the first pass through the
    loop and replayed afterwards.  The overlay and the hint are drawn on top,
    and the cells they covered are put back once they move on."""

    def __init__(self, renderer: Renderer, scene):
        self.r, self.scene = renderer, scene
        self.screen = None    # the loop frame on screen, without overlay and hint
        self.patches = {}     # t -> diff from frame t-1 to frame t
        self.dirty = set()    # cells drawn over the loop frame

    def draw(self, t, n, hint=None) -> str:
        """Frame `t` of the loop (the previous call must have drawn t-1),
        with overlay `n` and a `hint` message at the bottom right."""
        r, scene = self.r, self.scene
        if self.screen is None:
            self.screen = scene.frame(t)
            buf = [r.render(self.screen)]
        elif t in self.patches:
            s, runs = self.patches[t]
            r.patch(self.screen, runs)
            buf = [s]
        else:
            cv = scene.frame(t)
            s, _ = self.patches[t] = r.diff(self.screen, cv)
            self.screen = cv
            buf = [s]
        screen, drawn = self.screen, set()
        for x, y, c, fg in scene.overlay(n):
            drawn.add((x, y))
            buf.append(f"\x1b[{y + 1};{x + 1}H{r.bg(screen.bg[y][x])}{r.fg(fg)}{c}")
        if hint:
            x = max(0, scene.w - 1 - len(hint))
            buf.append(f"\x1b[{scene.h};{x + 1}H\x1b[0m\x1b[38;5;245m{hint}")
            drawn.update((i, scene.h - 1) for i in range(x, min(scene.w, x + len(hint))))
        stale = self.dirty - drawn
        if stale:
            buf.insert(1, r.cells(screen, stale))
        self.dirty = drawn
        buf.append("\x1b[0m")
        return "".join(buf)
