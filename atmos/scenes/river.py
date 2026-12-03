"""A moonlit river with an inn on the far bank, a lantern and drifting wisps."""

import math

from ..dsp import stream
from ..paint import Reflection, Stars, disc, glow, layer, pine, ridge
from ..util import LOOP, TAU, gradient, lerp, noise, pick
from .base import Scene


class River(Scene):
    name = "river"
    sound_seconds, sound_rms = 16, 0.12   # ambience loop length, loudness

    SKY = [(0.0, (14, 16, 44)), (0.45, (42, 44, 96)), (0.8, (122, 90, 140)),
           (1.0, (212, 150, 146))]
    FAR = ((84, 70, 124), (70, 58, 108))
    NEAR = ((50, 42, 86), (40, 34, 70))
    BANK, BANK_EDGE = (22, 20, 42), (62, 58, 94)
    SIL, SIL_EDGE = (10, 10, 24), (44, 46, 72)

    def build(self):
        w, h, rng, cv = self.w, self.h, self.rng, self.base
        self.hz = hz = int(h * 0.54)
        r1 = int(h * 0.86)
        for y in range(h):
            c = gradient(self.SKY, y / max(1, hz))
            for x in range(w):
                cv.bg[y][x] = c

        # a big low moon
        mr = max(3.0, h / 8)
        self.mx = mx = int(w * 0.30)
        my = max(int(mr) + 1, int(hz - h * 0.22))
        glow(cv, mx, my, mr * 7, mr * 3.5, (232, 180, 172), 0.35)
        disc(cv, mx, my, mr, (252, 242, 206), (246, 214, 168), craters=True)

        # hills and the far bank
        far = ridge(w, hz - 1, h * 0.17, w / 4.0, 21)
        layer(cv, far, hz + 1, *self.FAR, edge=(112, 98, 150), seed=21)
        near = ridge(w, hz, h * 0.07, w / 6.0, 23)
        layer(cv, near, hz + 1, *self.NEAR, edge=(74, 66, 112), seed=23)
        # a timber-framed inn on the far bank
        iw = 20
        self.inn_x = ix = max(4, min(int(w * 0.50), w - iw - 2))
        x = rng.randrange(0, 3)
        while x < w:
            if not (ix - 5 < x < ix + iw + 4):
                ht = rng.randrange(3, max(5, int(h * 0.15)))
                pine(cv, rng, x, hz, ht, self.BANK_EDGE, self.BANK_EDGE, self.BANK_EDGE,
                     bg=self.BANK, texture=0.04)
            x += rng.randrange(3, 8)
        for x in range(w):
            cv.put(x, hz, pick("_.,-~'", noise(x, 30)), self.BANK_EDGE, self.BANK)

        roof, roof_edge = (46, 28, 42), (130, 90, 110)
        plaster, timber = (64, 54, 78), (34, 24, 34)
        lit = (255, 200, 110)
        wall_top, wall_rows = hz - 4, 4
        roof_rows = 3
        for i in range(roof_rows):
            y = wall_top - roof_rows + i
            x0, x1 = ix + (roof_rows - 1 - i), ix + iw - 1 - (roof_rows - 1 - i)
            for x in range(x0, x1 + 1):
                c = "/" if x == x0 else "\\" if x == x1 else ("_" if i == roof_rows - 1 else " ")
                cv.put(x, y, c, roof_edge, roof)
        chim = ix + iw - 6
        cv.put(chim, wall_top - roof_rows - 1, "[", (110, 96, 110), (40, 32, 44))
        cv.put(chim + 1, wall_top - roof_rows - 1, "]", (110, 96, 110), (40, 32, 44))
        self.chimney = (chim, wall_top - roof_rows - 2)
        self.windows = []
        posts = {1, 6, 11, 14, iw - 2}
        for r in range(wall_rows):
            y = wall_top + r
            for o in range(1, iw - 1):
                x = ix + o
                if o in posts:
                    cv.put(x, y, "|", timber, plaster)
                elif r == 1:
                    cv.put(x, y, "_", timber, plaster)
                elif r == 0 and o in (3, 8, 16):
                    cv.put(x, y, " ", None, lit)
                    cv.put(x + 1, y, " ", None, lit) if o + 1 not in posts else None
                    if o in (3, 16):
                        self.windows.append((x, y))
                elif r == 2 and o in (3, 16):
                    cv.put(x, y, " ", None, lit)
                    cv.put(x + 1, y, " ", None, lit)
                elif r >= 2 and o in (12, 13):
                    cv.put(x, y, "|" if o == 12 else " ", (90, 60, 50), (30, 20, 22))
                elif r == 0 and o in (12, 13):
                    cv.put(x, y, "\\" if o == 12 else "/", timber, plaster)
                else:
                    cv.put(x, y, " ", None, plaster)
        for wx, wy in [(ix + 3, wall_top), (ix + 16, wall_top), (ix + 3, wall_top + 2),
                       (ix + 16, wall_top + 2), (ix + 8, wall_top)]:
            glow(cv, wx + 1, wy + 0.5, 4, 1.6, (255, 180, 100), 0.18)
        # hanging inn sign
        cv.put(ix, wall_top + 1, "-", (120, 90, 70))
        cv.put(ix - 1, wall_top + 1, "-", (120, 90, 70))
        cv.text(ix - 3, wall_top + 2, "[=]", (190, 150, 90), (60, 38, 30))

        self.stars = Stars(rng, cv, 0, int(hz * 0.75), 0.018)

        # the river mirrors the sky; the near bank is a dark silhouette
        self.bank = [r1 + int(round(math.sin(x / 15.0) + 0.5 * math.sin(x / 6.1 + 1)))
                     for x in range(w)]
        region = {y: [x for x in range(w) if y < self.bank[x]] for y in range(hz + 1, h)}
        self.water = Reflection(cv, hz, region, (14, 20, 50), 0.4)
        for x in range(w):
            b = self.bank[x]
            for y in range(b, h):
                cv.put(x, y, " ", None, lerp(self.SIL, (6, 6, 16), (y - b) / max(1, h - b)))
            if b < h:
                prv = self.bank[x - 1] if x > 0 else b
                nxt = self.bank[x + 1] if x + 1 < w else b
                c = "/" if nxt < b else "\\" if prv < b else pick("_.,_", noise(x, 33))
                cv.put(x, b, c, self.SIL_EDGE)
        for y in range(r1 + 2, h):
            for x in range(w):
                if noise(x, y, 34) < 0.05:
                    cv.text(x - 1, y, pick(["\\|/", ",", "'", "v"], noise(x, y, 35)), self.SIL_EDGE)

        # rocks in the stream
        self.rocks = []
        for _ in range(max(2, w // 40) if r1 - hz >= 8 else 0):
            x, y = rng.randrange(4, w - 10), rng.randrange(hz + 4, r1 - 2)
            if abs(x - mx) < 10:
                continue
            cv.stamp(x, y - 1, [" .--.", "(____)"], {"r": (60, 60, 92)},
                     mask=[" rrrr", "rrrrrr"], bgs={"r": (20, 20, 40)})
            self.rocks.append((x, y))
            for yy in (y - 1, y):
                for xx in range(x, x + 6):
                    if cv.inside(xx, yy) and xx in region.get(yy, ()):
                        region[yy].remove(xx)

        self.reeds = []
        for _ in range(max(3, w // 30)):
            x0 = rng.randrange(0, w - 6)
            for i in range(rng.randrange(3, 6)):
                x = min(w - 1, x0 + i * 2 + rng.randrange(0, 2))
                self.reeds.append((x, self.bank[x] + 1, rng.randrange(3, 6), rng.uniform(0, 1.2)))
        self.flies = [(rng.uniform(0, w), rng.uniform(r1 - 5, h - 1), rng.uniform(2, 6),
                       rng.uniform(1, 2.5), rng.uniform(0, TAU), rng.choice((1, 2)),
                       rng.randrange(LOOP)) for _ in range(max(3, w // 28))]
        self.wisps = [(rng.uniform(w * 0.05, w * 0.95), rng.uniform(hz + 3, h - 3),
                       rng.uniform(4, 9), rng.uniform(1, 2), rng.uniform(0, TAU))
                      for _ in range(max(3, w // 35))]

        # a lantern on a post at the water's edge
        lx = int(w * 0.13)
        ly = self.bank[lx] - 3
        cv.put(lx, ly - 1, "^", (120, 100, 90))
        cv.put(lx, ly, " ", None, (255, 196, 110))
        for y in range(ly + 1, self.bank[lx] + 2):
            cv.put(lx, y, "|", (90, 76, 80))
        glow(cv, lx + 0.5, ly + 0.5, 8, 3, (255, 170, 90), 0.3)
        self.lantern = (lx, ly)

    def animate(self, cv, t):
        self.stars.draw(cv, t)
        w, h, hz = self.w, self.h, self.hz
        self.water.draw(cv, t)

        # flowing ripples, faster nearer the viewer
        span = max(1, max(self.bank) - hz)
        for y in self.water.rows:
            k = (y - hz) / span
            if k < 0.33:
                shift, period, seg = t // 2, 16, 3
            elif k < 0.7:
                shift, period, seg = t, 32, 4
            else:
                shift, period, seg = 2 * t, 64, 5
            for x in self.water.region[y]:
                if noise(x // 7, y, 40) < 0.3:
                    continue
                u = (x - shift) % period
                if noise(u // seg, y, 41) < 0.2:
                    cv.ch[y][x] = pick("~-~_=", noise(u, y, 42))
                    cv.fg[y][x] = lerp(cv.bg[y][x], (180, 190, 235), 0.35)

        # moon glitter path
        mx = self.mx
        for y in self.water.rows:
            spread = 3 + (y - hz) * 0.5
            for x in range(int(mx - spread - 2), int(mx + spread + 2)):
                if not (0 <= x < w) or y >= self.bank[x]:
                    continue
                d = abs(x - mx + 0.5) / spread
                if noise(x, y, t // 2, 43) < 0.6 * (1 - d):
                    cv.ch[y][x] = pick("=-~-_", noise(x, y, t // 2, 44))
                    cv.fg[y][x] = lerp((255, 236, 180), (190, 160, 170), d)

        # warm window light, flicker and reflection
        glow_col = lerp((255, 200, 110), (255, 224, 150), noise(t // 4, 47))
        for wx, wy in self.windows:
            cv.bg[wy][wx] = cv.bg[wy][wx + 1] = glow_col
            for y in range(hz + 1, hz + 6):
                for x in range(wx - 1, wx + 3):
                    if 0 <= x < w and noise(x, y, t // 2, 45) < 0.55 - (y - hz) * 0.09:
                        cv.ch[y][x] = pick("-=~", noise(x, y, t, 46))
                        cv.fg[y][x] = (236, 172, 96)

        # foam around the rocks
        for rx, ry in self.rocks:
            for dx, dy in ((-1, 0), (-2, 0), (6, 0), (7, 0), (8, 0), (-1, -1), (5, -1), (6, -1)):
                x, y = rx + dx, ry + dy
                if cv.inside(x, y) and noise(x, y, t, 48) < 0.7:
                    cv.ch[y][x] = pick("~=-'.", noise(x, y, t, 49))
                    cv.fg[y][x] = (210, 220, 245)

        # chimney smoke
        cx, cy = self.chimney
        for i in range(4):
            age = (t + i * 8) % LOOP
            y = cy - age // 4
            x = cx + int(round(age / 6 + 0.8 * math.sin(TAU * age / 16 + i)))
            if 0 <= y < h and 0 <= x < w:
                cv.ch[y][x] = pick("oO()~", (age / LOOP + i * 0.2) % 1)
                cv.fg[y][x] = lerp((176, 168, 196), cv.bg[y][x], age / LOOP)

        # swaying cattails, as silhouettes
        for x, by, ht, ph in self.reeds:
            sway = math.sin(TAU * t / LOOP + ph + x * 0.15)
            lean = 1 if sway > 0.45 else -1 if sway < -0.45 else 0
            for j in range(ht):
                y = by - j
                top = j >= ht - 2
                xx = x + (lean if top else 0)
                if not cv.inside(xx, y):
                    continue
                if j == ht - 1:
                    cv.ch[y][xx] = " "
                    cv.bg[y][xx] = (62, 44, 48)
                else:
                    c = "|" if not top or lean == 0 else ("/" if lean > 0 else "\\")
                    cv.ch[y][xx], cv.fg[y][xx] = c, (54, 60, 86)

        # lantern flicker
        lx, ly = self.lantern
        cv.bg[ly][lx] = lerp((255, 180, 90), (255, 220, 140), noise(t // 2, 59))

        # will-o'-wisps drifting over the water
        for fx, fy, ax, ay, ph in self.wisps:
            a = TAU * t / LOOP + ph
            x = int(round(fx + ax * math.sin(a)))
            y = int(round(fy + ay * math.sin(2 * a + ph)))
            if not (1 <= x < w - 1 and 0 <= y < h):
                continue
            pulse = 0.6 + 0.4 * math.sin(2 * a)
            for gx in range(x - 2, x + 3):
                if 0 <= gx < w:
                    k = (0.45 if gx == x else 0.2 if abs(gx - x) == 1 else 0.08) * pulse
                    cv.bg[y][gx] = lerp(cv.bg[y][gx], (90, 190, 230), k)
            for gy in (y - 1, y + 1):
                if 0 <= gy < h:
                    cv.bg[gy][x] = lerp(cv.bg[gy][x], (90, 190, 230), 0.15 * pulse)
            cv.ch[y][x] = "*" if pulse > 0.7 else "o"
            cv.fg[y][x] = lerp((150, 220, 250), (235, 252, 255), pulse)

        # fireflies, each with a little halo
        for fx, fy, ax, ay, ph, m, on in self.flies:
            a = TAU * t / LOOP
            x = int(round(fx + ax * math.sin(a * m + ph)))
            y = int(round(fy + ay * math.sin(a * 2 + ph * 1.7)))
            lit = (t + on) % 16
            if not (0 <= x < w and 0 <= y < h) or lit > 9:
                continue
            bright = 2 <= lit <= 6
            if bright:
                for gx in (x - 1, x, x + 1):
                    if 0 <= gx < w:
                        cv.bg[y][gx] = lerp(cv.bg[y][gx], (150, 160, 50), 0.35 if gx == x else 0.15)
            cv.ch[y][x] = "*" if bright else "."
            cv.fg[y][x] = (240, 250, 130) if bright else (160, 180, 80)

    @staticmethod
    def ambience(n, rng):
        return stream(n, rng)
