"""A waterfall spilling from a rocky knoll into a little river, under a slow aurora."""

import math

from ..dsp import bandpass, brown, lfo, lowpass, mix, pink, white
from ..paint import Reflection, Stars, disc, forest, glow, layer, peaks, pine, ridge
from ..util import LOOP, TAU, gradient, lerp, noise, pick, vnoise
from .base import Scene


class Waterfall(Scene):
    name = "waterfall"
    sound_seconds, sound_rms = 16, 0.20   # ambience loop length, loudness
    loop = LOOP * 8           # 32 s, so the aurora can drift slowly

    SKY = [(0.0, (8, 12, 30)), (0.55, (20, 42, 66)), (1.0, (46, 92, 106))]
    FAR = ((88, 116, 138), (50, 76, 96))
    MID = ((36, 60, 76), (26, 46, 60))
    WOOD_BACK, WOOD_BACK_EDGE = (18, 38, 48), (46, 78, 86)
    WOOD, WOOD_EDGE = (11, 26, 32), (36, 66, 70)
    SIL, SIL_EDGE = (6, 14, 18), (30, 56, 60)
    ROCK = (22, 34, 42)

    def off(self, y):
        """The fall leans to the right as it drops."""
        return int((y - self.ftop) * 0.45)

    def build(self):
        w, h, rng, cv = self.w, self.h, self.rng, self.base
        self.hz = hz = int(h * 0.50)
        for y in range(h):
            c = gradient(self.SKY, y / max(1, hz))
            for x in range(w):
                cv.bg[y][x] = c

        self.fw = fw = max(4, min(10, w // 14))
        self.cw = cw = max(2, fw // 3)
        self.fx0 = int(w * 0.36)
        self.fx1 = self.fx0 + fw
        self.ktop = ktop = max(5, int(h * 0.45))     # summit of the knoll the water comes from
        self.ftop = ftop = ktop + 2
        self.pool = pool = max(ftop + 5, int(h * 0.74))
        self.lc = lc = self.fx0 + self.off(pool) + fw // 2      # where it lands

        # crescent moon with a wide, soft halo
        mr = max(2.0, h / 12)
        self.mx = mx = int(w * 0.80)
        my = max(int(mr) + 1, int(h * 0.15))
        glow(cv, mx, my, mr * 11, mr * 5, (100, 142, 160), 0.4)
        disc(cv, mx, my, mr, (246, 242, 212), (218, 212, 182), cut=mr * 0.75)

        # a hazy snowy range, a darker nearer ridge, then rolling hills
        far = peaks(w, rng, hz, h * 0.19, h * 0.30, max(14, w / 6), slope=0.55)
        layer(cv, far, h, *self.FAR, edge=(140, 168, 186), seed=1,
              snow=(int(h * 0.27), (196, 214, 226)))
        mid = peaks(w, rng, hz + 2, h * 0.30, h * 0.40, max(10, w / 9), slope=0.5)
        layer(cv, mid, h, *self.MID, edge=(66, 96, 112), seed=3)

        # a ruined watchtower on the ridge, one window still lit
        tx = int(w * 0.22)
        tower = [" _   _ ", "| |_| |", "|     |", "|  o  |", "|     |", "| .   |", "|     |", "|     |"]
        tmask = [" s   s ", "sssssss", "sssssss", "sssllss", "sssssss", "sssssss", "sssssss", "sssssss"]
        tower, tmask = tower[: max(5, h // 6)], tmask[: max(5, h // 6)]
        ty = mid[tx + 3] + 2 - len(tower)
        cv.stamp(tx, ty, tower, {"s": (86, 106, 122), "l": (120, 70, 40)}, mask=tmask,
                 bgs={"s": (30, 46, 60), "l": (255, 196, 110)})
        cv.text(tx + 3, ty + 3, "  ", None)
        glow(cv, tx + 3.5, ty + 3.5, 7, 2.5, (255, 180, 100), 0.25)

        # rolling hills, sparsely wooded
        for i, (base, amp, cols, edge) in enumerate((
                (hz + 3, 0.09, ((30, 54, 66), (22, 42, 52)), (64, 94, 104)),
                (hz + 7, 0.08, ((20, 40, 48), (14, 30, 36)), (46, 76, 84)))):
            tops = ridge(w, base, h * amp, w / (4.0 + i), 7 + i)
            layer(cv, tops, h, *cols, edge=edge, seed=7 + i)
            x = rng.randrange(0, 4)
            while x < w:
                if noise(x // 9, i, 47) < 0.55:          # trees in clumps, with clearings
                    pine(cv, rng, x, tops[x] + 1, rng.randrange(3, max(4, h // (8 - 2 * i))),
                         edge, edge, edge, bg=cols[0], texture=0.04)
                x += rng.randrange(2, 5)

        # the knoll the water spills from: rock and moss, a few pines on its shoulders
        hc = self.fx0 + fw // 2 - 1
        half = max(10, w * 0.2)
        moss, moss_edge, rock = (46, 78, 70), (110, 148, 128), (56, 72, 84)
        ktops = {}
        for x in range(int(hc - half) - 1, int(hc + half + self.off(pool)) + 2):
            u = (x - hc) / half if x < hc else (x - hc) / (half + self.off(pool))
            if abs(u) > 1:
                continue
            top = int(round(ktop + u * u * (pool - ktop) * 1.1 + 0.8 * vnoise(x / 3.0, 0, 48)))
            if not 0 <= x < w or top >= pool:
                continue
            ktops[x] = top
            for y in range(top, pool):
                k = (y - top) / max(1, pool - top)
                n = noise(x, y, 49)
                rocky = vnoise(x / 4.0, y / 2.0, 50) > 0.5
                col = lerp(moss, rock, 0.25 + 0.6 * rocky)
                col = lerp(col, (120, 150, 160), 0.18 * max(0.0, u))      # moonlit from the right
                col = lerp(col, (12, 22, 28), k * 0.75)
                cv.put(x, y, pick(":;.'", n / 0.12) if n < 0.12 else " ", lerp(col, (150, 170, 170), 0.3), col)
            cv.put(x, top, pick("_.-'", noise(x, 51)), moss_edge)
        for f in (-0.75, -0.55, 0.7):
            x = int(hc + f * half)
            if x in ktops:
                pine(cv, rng, x, ktops[x] + 1, rng.randrange(4, max(5, h // 6)),
                     self.WOOD_EDGE, self.WOOD_EDGE, self.WOOD_EDGE, bg=self.WOOD, texture=0.04)

        # foreground woods on either side, kept clear of the knoll
        k0, k1 = min(ktops), max(ktops)
        for x0, x1 in ((-2, k0 + 2), (k1 - 2, w + 2)):
            forest(cv, rng, x0, x1, pool - 1, max(5, h // 7), max(7, int(h * 0.2)),
                   self.WOOD_EDGE, self.WOOD_EDGE, self.WOOD_EDGE, gap=3,
                   bg=self.WOOD, texture=0.05)

        # the cleft and the water spilling from it at a slant
        for y in range(ftop - 1, pool):
            o = self.off(max(ftop, y))
            for x in range(self.fx0 - cw + o, self.fx1 + cw + o):
                edge = min(x - (self.fx0 - cw + o), self.fx1 + cw + o - 1 - x)
                if y == ftop - 1 and edge == 0:
                    continue
                n = noise(x, y, 5)
                cv.put(x, y, pick(":;.'", n / 0.15) if n < 0.15 else " ", (54, 74, 86), self.ROCK)
                if y == ftop - 1:
                    cv.put(x, y, pick("_.-'", noise(x, 9)), (84, 104, 114))
        for y in range(ftop, pool):
            k = (y - ftop) / max(1, pool - ftop)
            o = self.off(y)
            for x in range(self.fx0 + o, self.fx1 + o):
                streak = 0.8 + 0.2 * noise(x - o, 10)
                if x - o in (self.fx0, self.fx1 - 1):
                    streak *= 0.75
                cv.put(x, y, " ", None, lerp(self.ROCK, lerp((150, 200, 214), (74, 134, 160), k), streak))

        # a plunge pool, and a little river winding away to the right
        def wet(x, y):
            if ((x - lc) / (fw * 0.9 + 1)) ** 2 + ((y - pool - 1) / 2.0) ** 2 < 1:
                return True
            if x < lc:
                return False
            f = (x - lc) / max(1, w - lc)
            yc = pool + 1 + f ** 1.5 * (h - pool - 2) * 0.8
            return abs(y - yc) <= 1.4 + 2.6 * f
        region = {}
        for y in range(pool, h):
            k = (y - pool) / max(1, h - pool)
            region[y] = []
            for x in range(w):
                if wet(x, y):
                    region[y].append(x)
                else:
                    cv.put(x, y, " ", None, lerp(self.SIL, (4, 10, 13), k))
        self.wet = {(x, y) for y in region for x in region[y]}
        for y in range(pool, h):
            for x in range(w):
                if (x, y) in self.wet:
                    continue
                if (x, y + 1) in self.wet:
                    cv.put(x, y, pick("_.,_", noise(x, y, 8)), self.SIL_EDGE)
                elif (x, y - 1) in self.wet:
                    cv.put(x, y, pick("'`-", noise(x, y, 8)), self.SIL_EDGE)
        self.water = Reflection(cv, pool - 1, region, (16, 50, 66), 0.6)
        glow(cv, lc, pool - 0.5, fw * 2.2, 5, (160, 206, 218), 0.4)
        # a few stones in the stream
        self.stones = []
        for f in (0.35, 0.6, 0.82):
            x = int(lc + f * (w - lc))
            y = int(pool + 1 + f ** 1.5 * (h - pool - 2) * 0.8)
            if (x, y) in self.wet and (x + 1, y) in self.wet:
                cv.put(x, y, "(", (90, 110, 120), (30, 44, 54))
                cv.put(x + 1, y, ")", (90, 110, 120), (30, 44, 54))
                self.stones.append((x, y))

        # a framing pine and grass on the banks, as silhouettes
        pine(cv, rng, max(3, w // 16), h - 1, max(8, int(h * 0.42)), self.SIL_EDGE, self.SIL_EDGE,
             self.SIL_EDGE, bg=self.SIL, texture=0.03)
        for y in range(pool + 1, h):
            for x in range(w):
                if cv.bg[y][x] != self.SIL and noise(x, y, 11) < 0.05 and \
                        all((xx, yy) not in self.wet for xx in range(x - 2, x + 3) for yy in (y - 1, y, y + 1)):
                    cv.text(x - 1, y, pick(["\\|/", ",", "'", "v"], noise(x, y, 12)), self.SIL_EDGE)

        # aurora: a few static parameters per column
        self.aurora = [(0.1 + 0.9 * vnoise(x / 5.0, 0, 52) ** 1.4, noise(x, 53) < 0.45) for x in range(w)]

        self.stars = Stars(rng, cv, 0, hz, 0.022)

    def animate(self, cv, t):
        h = self.h
        # aurora rippling across the sky, behind the mountains
        ph = TAU * t / self.loop
        ln = h * 0.19
        solid = self.base.solid
        for x, (strength, ray) in enumerate(self.aurora):
            yc = (h * 0.21 + h * 0.04 * math.sin(x / 13.0 + 2 * ph)
                  + h * 0.02 * math.sin(x / 5.1 - 3 * ph) + h * 0.015 * math.sin(x / 21.0 + ph))
            s = strength * (0.6 + 0.25 * math.sin(x / 7.0 - 2 * ph + 1.0)
                            + 0.15 * math.sin(x / 3.3 + 5 * ph))
            for y in range(max(0, int(yc - ln)), int(yc) + 1):
                if solid[y][x]:
                    continue
                k = min(1.0, (yc - y) / ln)
                inten = s * (1 - k) ** 1.3
                if inten < 0.04:
                    continue
                cv.bg[y][x] = lerp(cv.bg[y][x], lerp((80, 235, 160), (150, 90, 210), k), 0.75 * inten)
                if ray and inten > 0.2:
                    cv.ch[y][x] = "|" if k < 0.5 else ":" if k < 0.75 else "'"
                    cv.fg[y][x] = lerp(cv.bg[y][x], (210, 255, 225), 0.4 * inten)
        self.stars.draw(cv, t)
        fx0, fx1, ftop, pool, lc, fw = self.fx0, self.fx1, self.ftop, self.pool, self.lc, self.fw

        # lip of the fall
        for x in range(fx0, fx1):
            n = noise(x, t, 1)
            cv.ch[ftop - 1][x] = pick("~~=-~", n)
            cv.fg[ftop - 1][x] = lerp((170, 220, 232), (240, 250, 252), n)

        # falling water: moves down 2 rows per frame (pattern period 64 rows), leaning right
        for y in range(ftop, pool - 1):
            o = self.off(y)
            lean = o != self.off(y + 1)
            for j in range(fx1 - fx0):
                x = fx0 + j + o
                u = (y - 2 * t) % 64
                seg = noise(j, u // 8, 9)
                if noise(j, u, 2) > 0.45 + 0.35 * seg:
                    continue
                cv.ch[y][x] = pick("\\\\:'|" if lean else "|!:'|", noise(j, u, 3))
                cv.fg[y][x] = lerp(cv.bg[y][x], (242, 250, 252), 0.35 + 0.5 * seg)

        self.water.draw(cv, t)

        # ripples: rings in the pool, streaks drifting downstream in the river
        span = max(1, self.h - pool)
        for y in self.water.rows:
            k = (y - pool) / span
            for x in self.water.region[y]:
                d = abs(x - lc) / (fw * 0.9 + 1)
                if d < 1 and y <= pool + 3:
                    rd = abs(x - lc) * 0.4 + (y - pool)
                    ring = (int(rd) - t // 2) % 6
                    n = noise(x, y, 7)
                    if ring == 0 and n < 0.5:
                        cv.ch[y][x] = "~" if n < 0.3 else "-"
                        cv.fg[y][x] = lerp(cv.bg[y][x], (170, 215, 230), 0.55)
                    continue
                if noise(x // 6, y, 40) < 0.25:
                    continue
                u = (x - t // 2) % 16 if k < 0.5 else (x - t) % 32
                if noise(u // 3, y, 41) < 0.28:
                    cv.ch[y][x] = pick("~-~_=", noise(u, y, 42))
                    cv.fg[y][x] = lerp(cv.bg[y][x], (170, 215, 230), 0.5)
            mx = self.mx
            for x in range(mx - 3, mx + 4):
                if (x, y) in self.wet and noise(x, y, t // 2, 43) < 0.5 * (1 - abs(x - mx) / 4):
                    cv.ch[y][x] = pick("=-~-_", noise(x, y, t // 2, 44))
                    cv.fg[y][x] = (240, 238, 210)

        # foam around the stones
        for x, y in self.stones:
            for dx in (2, 3):
                if (x + dx, y) in self.wet and noise(x, y, t, 45) < 0.6:
                    cv.ch[y][x + dx] = pick("~=-", noise(x + dx, y, t, 46))
                    cv.fg[y][x + dx] = (220, 236, 240)

        # splash and mist where it lands
        lx0, lx1 = fx0 + self.off(pool - 1), fx1 + self.off(pool - 1)
        for y in range(pool - 3, pool + 2):
            for x in range(lx0 - 3, lx1 + 3):
                if not cv.inside(x, y):
                    continue
                n = noise(x, y, t, 4)
                if y >= pool - 1 and n < 0.7:
                    cv.ch[y][x] = pick("oO*~^o.", noise(x, y, t, 5))
                    cv.fg[y][x] = lerp(cv.bg[y][x], (245, 252, 255), 0.6 + 0.4 * n)
                elif y < pool - 1 and lx0 - 2 <= x <= lx1 + 1 and n < 0.22 * (y - pool + 4):
                    cv.ch[y][x] = pick(".'`,", noise(x, y, t, 6))
                    cv.fg[y][x] = lerp(cv.bg[y][x], (230, 245, 250), 0.6)

    @staticmethod
    def ambience(n, rng):
        roar = lowpass(pink(n, rng), 900)
        rumble = lowpass(brown(n, rng), 180)
        splash = bandpass(white(n, rng), 3200, 0.7)
        swell = lfo(n, 0.3, rng, 0.8, 1.0)
        fizz = lfo(n, 3, rng, 0.5, 1.0)
        return mix((roar, swell), (rumble, 0.7), (mix((splash, fizz)), 0.12))
