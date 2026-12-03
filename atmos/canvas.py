"""A grid of character, foreground and background cells."""



class Canvas:
    def __init__(self, w: int, h: int, bg=(0, 0, 0)):
        self.w, self.h = w, h
        self.ch = [[" "] * w for _ in range(h)]
        self.fg = [[(200, 200, 200)] * w for _ in range(h)]
        self.bg = [[bg] * w for _ in range(h)]
        self.solid = [[False] * w for _ in range(h)]

    def copy(self) -> "Canvas":
        c = Canvas.__new__(Canvas)
        c.w, c.h = self.w, self.h
        c.ch = [r[:] for r in self.ch]
        c.fg = [r[:] for r in self.fg]
        c.bg = [r[:] for r in self.bg]
        c.solid = self.solid  # shared, read-only after build
        return c

    def inside(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h

    def put(self, x, y, c=None, fg=None, bg=None, solid=True):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            if c is not None:
                self.ch[y][x] = c
            if fg is not None:
                self.fg[y][x] = fg
            if bg is not None:
                self.bg[y][x] = bg
            if solid:
                self.solid[y][x] = True

    def text(self, x, y, s, fg, bg=None):
        for i, c in enumerate(s):
            if c != " ":
                self.put(x + i, y, c, fg, bg)

    def stamp(self, x, y, art, colors, mask=None, default=None, bgs=None):
        """Draw multi-line art.  `mask` is parallel art whose chars index
        `colors`; a mask char under an art space makes that cell opaque.
        `bgs` maps mask chars to background colours."""
        for dy, line in enumerate(art):
            mline = mask[dy] if mask else ""
            for dx, c in enumerate(line):
                m = mline[dx] if dx < len(mline) else " "
                if c == " " and m == " ":
                    continue
                fg = colors.get(m, default)
                bg = bgs.get(m) if bgs else None
                self.put(x + dx, y + dy, c, fg, bg)
