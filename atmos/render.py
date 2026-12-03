"""Turning a canvas into ANSI escape sequences (truecolor or 256 colours)."""

from __future__ import annotations

from .canvas import Canvas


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

    def render(self, cv: Canvas) -> str:
        out = []
        for y in range(cv.h):
            out.append(f"\x1b[{y + 1};1H")
            lf = lb = None
            chs, fgs, bgs = cv.ch[y], cv.fg[y], cv.bg[y]
            for x in range(cv.w):
                b = bgs[x]
                if b != lb:
                    out.append(self.bg(b))
                    lb = b
                c = chs[x]
                if c != " ":
                    f = fgs[x]
                    if f != lf:
                        out.append(self.fg(f))
                        lf = f
                out.append(c)
        out.append("\x1b[0m")
        return "".join(out)
