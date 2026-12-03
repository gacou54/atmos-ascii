"""A goat shepherd in a high meadow on a breezy afternoon: gusts of wind roll
across the long grass, the goats graze, a kid hops about."""

import math

from ..dsp import SR, highpass, lfo, lowpass, lowpass_mod, mix, pink, tone, white
from ..paint import glow, layer, peaks, pine, ridge
from ..util import LOOP, TAU, gradient, lerp, noise, pick, vnoise
from .base import Scene

FLIP = str.maketrans("/\\()<>{}[]", "\\/)(><}{][")


def flip(art):
    """Mirror sprite art left to right."""
    n = max(len(r) for r in art)
    return [r.ljust(n)[::-1].translate(FLIP) for r in art]


def pvnoise(u, v, period, seed):
    """Smooth value noise that repeats every `period` along u."""
    iu, iv = math.floor(u), math.floor(v)
    fu, fv = u - iu, v - iv
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    i0, i1 = iu % period, (iu + 1) % period
    a, b = noise(i0, iv, seed), noise(i1, iv, seed)
    c, d = noise(i0, iv + 1, seed), noise(i1, iv + 1, seed)
    return (a + (b - a) * fu) * (1 - fv) + (c + (d - c) * fu) * fv


def sprite(cv, x0, y0, art, mask, pal):
    """Draw art; each cell's mask char picks (fg, bg) from pal (bg None keeps
    what is underneath).  A mask char under an art space paints just the bg."""
    for dy, line in enumerate(art):
        y = y0 + dy
        if not 0 <= y < cv.h:
            continue
        mline = mask[dy]
        for dx, c in enumerate(line):
            m = mline[dx] if dx < len(mline) else " "
            x = x0 + dx
            if (c == " " and m == " ") or not 0 <= x < cv.w:
                continue
            fg, bg = pal[m]
            cv.ch[y][x] = c
            if c != " ":
                cv.fg[y][x] = fg
            if bg is not None:
                cv.bg[y][x] = bg


# goats face right; mask: b = coat, o = outline on the coat, h = horn, e = eye,
# blank = outline drawn over whatever is behind
GOAT_UP = ([
    "         ,, ",
    "  ______/ o\\",
    "'(        _/",
    " (_______) V",
    "  ||   ||   ",
], [
    "         hh ",
    "        bbeb",
    " obbbbbbbbb ",
    " ooooooooo  ",
    "            ",
])
GOAT_GRAZE = ([
    "             ",
    "  ________   ",
    "'(        \\,,",
    " (_______)/o\\",
    "  ||   ||  V ",
], [
    "             ",
    "             ",
    " obbbbbbbb hh",
    " oooooooooobeb",
    "             ",
])
KID = ([
    "     ,  ",
    " ____/o\\",
    "(____)_/",
    " /\\ /\\  ",
], [
    "     h  ",
    "     beb",
    "oooooob ",
    "        ",
])
# the shepherd faces left, towards the flock; c = crook, H = hat, s = face,
# a = arm, C = cloak, l = legs
SHEPHERD = ([
    " ,-.             ",
    " ' \\     ___     ",
    "    |   _|___|_  ",
    "    |    (o  )   ",
    "    |___/`--'\\   ",
    "    |   /     \\  ",
    "    |  /       \\ ",
    "    | /_________\\",
    "    |     | |    ",
    "    |     | |    ",
    "    |    _| |_   ",
], [
    " ccc             ",
    " c c     HHH     ",
    "    c   HHHHHHH  ",
    "    c    ssssS   ",
    "    caaaCCCCCC   ",
    "    c   CCCCCCC  ",
    "    c  CCCCCCCCC ",
    "    c CCCCCCCCCCC",
    "    c     l l    ",
    "    c     l l    ",
    "    c    ll ll   ",
])


class Meadow(Scene):
    name = "meadow"
    sound_seconds, sound_rms = 24, 0.11   # ambience loop length, loudness
    loop = LOOP * 4           # 16 s, so the gusts can roll all the way across

    SKY = [(0.0, (58, 108, 178)), (0.55, (128, 168, 212)), (1.0, (226, 216, 186))]
    FAR = ((150, 166, 196), (132, 150, 180))
    HILL = ((96, 128, 104), (78, 110, 82))
    HILL_EDGE = (128, 156, 116)
    WOOD, WOOD_EDGE = (52, 80, 62), (82, 112, 80)
    GRASS_FAR, GRASS_NEAR = (150, 160, 88), (66, 104, 42)
    BLADE_DARK, BLADE_DRY = (48, 84, 34), (168, 160, 86)
    SHEEN = (226, 228, 170)       # the pale undersides that show where a gust passes

    def build(self):
        w, h, rng, cv = self.w, self.h, self.rng, self.base
        self.hz = hz = int(h * 0.50)           # where the meadow meets the hills
        for y in range(h):
            c = gradient(self.SKY, y / max(1, hz))
            for x in range(w):
                cv.bg[y][x] = c

        # afternoon sun, high on the left, and fair-weather clouds
        sx, sy = int(w * 0.16), max(2, int(h * 0.12))
        glow(cv, sx, sy, w * 0.35, h * 0.35, (255, 240, 200), 0.45)
        glow(cv, sx, sy, 7, 3, (255, 250, 228), 0.9)
        for i in range(max(3, w // 40)):
            cx = (i + rng.uniform(0.1, 0.9)) * w / max(3, w // 40)
            cy = rng.uniform(h * 0.08, h * 0.30)
            self.cloud(cx, cy, rng.uniform(6, max(8, w / 9)), rng.uniform(1.6, 2.8), 40 + i)

        # snowy mountains in the haze, then green hills with woods
        far = peaks(w, rng, hz - 2, h * 0.14, h * 0.30, max(18, w / 4), slope=0.55)
        layer(cv, far, h, *self.FAR, edge=(180, 192, 214), seed=91,
              snow=(int(h * 0.27), (236, 240, 248)))
        hill = ridge(w, hz - 1, h * 0.10, w / 3.5, 92)
        layer(cv, hill, h, *self.HILL, edge=self.HILL_EDGE, seed=92)
        x = rng.randrange(0, 3)
        while x < w:
            if noise(x // 9, 93) < 0.45:
                pine(cv, rng, x, hill[x] + 1, rng.randrange(2, max(3, h // 9)), self.WOOD_EDGE,
                     self.WOOD_EDGE, self.WOOD_EDGE, bg=self.WOOD, texture=0.04)
            x += rng.randrange(2, 5)
        # a stone hut on the hill, smoke from its chimney
        hx = int(w * 0.60)
        self.chimney = None
        if 4 < hx < w - 10:
            hy = max(hill[hx:hx + 8]) - 2
            stone, roof, roof_bg = (196, 186, 170), (120, 70, 56), (150, 88, 66)
            for r, line in enumerate(["  _n___ ", " /_____\\", " |[]  |"]):
                for i, c in enumerate(line):
                    if c != " ":
                        cv.put(hx + i, hy + r, c, roof if r < 2 else (90, 80, 72),
                               roof_bg if r == 1 and 1 < i < 7 else stone if r == 2 and 1 < i < 7 else None)
            self.chimney = (hx + 3, hy - 1)

        # the meadow floor: a gradient into the distance, gently rolling
        mh = h - hz
        self.depth = [(y - hz) / max(1, mh - 1) for y in range(h)]
        for y in range(hz, h):
            k = self.depth[y]
            for x in range(w):
                c = lerp(self.GRASS_FAR, self.GRASS_NEAR, k ** 0.7)
                c = lerp(c, (110, 130, 50), 0.35 * vnoise(x / 11.0, y / 3.0, 94))
                cv.put(x, y, " ", None, c)
        for x in range(w):
            cv.put(x, hz, pick("_.,_'", noise(x, 95)), lerp(self.HILL_EDGE, self.GRASS_FAR, 0.5))

        # the wind: two layers of gusts that wrap around the screen width, one
        # and two times per loop, so they roll across forever without a seam
        P = max(3, w // 22)
        self.gust_a = {y: [pvnoise(x * P / w + y * 0.15, y / 3.5, P, 96) for x in range(w)]
                       for y in range(hz + 1, h)}
        P2 = max(5, w // 9)
        self.gust_b = {y: [pvnoise(x * P2 / w - y * 0.25, y / 2.0, P2, 97) for x in range(w)]
                       for y in range(hz + 1, h)}

        # the grass: one blade (or a tuft) per cell, thicker towards us
        self.cells = []
        for y in range(hz + 1, h):
            k = self.depth[y]
            row = []
            for x in range(w):
                r = noise(x, y, 98)
                if r < 0.30 + 0.55 * k:
                    row.append((x, r / (0.30 + 0.55 * k), rng.uniform(0, TAU), rng.uniform(-0.12, 0.12)))
            self.cells.append((y, k, row))
        # tall stalks right in front, two to four rows high
        self.stalks = []
        for x in range(w):
            if noise(x, 99) < 0.55:
                self.stalks.append((x, h - 1 - rng.randrange(0, 2), rng.randrange(2, max(3, min(5, h // 9))),
                                    rng.uniform(0, TAU), rng.random()))
        # wildflowers
        self.flowers = []
        for _ in range(max(10, w * mh // 70)):
            y = rng.randrange(hz + 2, h)
            k = self.depth[y]
            if rng.random() > 0.3 + k:
                continue
            col = rng.choice([(250, 220, 70), (250, 220, 70), (250, 250, 240),
                              (200, 140, 230), (232, 70, 60)])
            self.flowers.append((rng.randrange(w), y, col, "*" if k > 0.5 else pick("*.o", rng.random())))

        # the flock: goats grazing at different depths, a kid hopping about
        coats = [((236, 230, 214), (120, 108, 96)), ((150, 104, 70), (70, 48, 36)),
                 ((60, 54, 52), (140, 128, 120)), ((220, 196, 160), (120, 96, 70)),
                 ((236, 230, 214), (120, 108, 96))]
        spots = [(0.10, 0.30, 1), (0.30, 0.18, -1), (0.50, 0.42, 1), (0.22, 0.62, -1), (0.62, 0.70, 1)]
        self.goats = []
        for i, ((fx, fy, d), coat) in enumerate(zip(spots, coats)):
            gx, gy = int(w * fx), hz + int(mh * fy)
            if gx + 13 < w * 0.72 and gy + 5 < h - 2:
                self.goats.append((gx, gy, d, coat, rng.randrange(self.loop), rng.choice((2, 4))))
        self.kid = (int(w * 0.42), hz + int(mh * 0.55)) if mh > 12 else None

        # the shepherd on a little rise to the right, leaning on a crook
        art = SHEPHERD[0]
        self.shep = None
        px, py = int(w * 0.74), hz + max(1, int(mh * 0.42)) - len(art) + 1
        if px + 18 <= w and py > 2:
            self.shep = (px, py)
            for x in range(px + 2, px + 18):
                cv.put(x, py + len(art), pick("_.-", noise(x, 100)), (100, 120, 60))

        self.birds = [(rng.uniform(0.2, 0.8) * w, rng.uniform(0.1, 0.3) * h, rng.uniform(0, TAU))
                      for _ in range(2)]
        self.flies = [(rng.randrange(w), rng.randrange(hz + 3, h - 2), rng.uniform(0, TAU),
                       rng.choice([(250, 240, 120), (250, 250, 250), (250, 170, 80)]))
                      for _ in range(max(2, w // 50))]

    def cloud(self, cx, cy, a, b, seed):
        cv = self.base
        for y in range(int(cy - 2 * b), int(cy + b) + 1):
            for x in range(int(cx - a - 2), int(cx + a + 3)):
                if not cv.inside(x, y):
                    continue
                u, v = (x - cx) / a, (y - cy) / b
                bump = 0.6 * vnoise(x / 4.0, 0, seed)            # a lumpy top
                d = u * u + (v * v if v > 0 else (v / (1 + bump)) ** 2)
                d += 0.3 * (vnoise(x / 3.0, y / 1.5, seed + 1) - 0.5)
                if d < 1 and y <= cy + b * 0.6:
                    lit = min(1.0, max(0.0, 0.6 - v * 0.5))
                    col = lerp((176, 186, 210), (252, 250, 244), lit)
                    cv.bg[y][x] = lerp(cv.bg[y][x], col, min(1.0, (1 - d) * 2.5))

    def wind(self, x, y, t):
        """Gust strength in [0, 1] at a cell."""
        w = self.w
        oa = int(round(t * w / self.loop))
        ob = int(round(2 * t * w / self.loop))
        g = 0.6 * self.gust_a[y][(x - oa) % w] + 0.4 * self.gust_b[y][(x - ob) % w]
        g = (g - 0.42) / 0.33
        return 0.0 if g < 0 else 1.0 if g > 1 else g * g * (3 - 2 * g)

    def animate(self, cv, t):
        w, h = self.w, self.h
        tl = TAU * t / LOOP
        breath = 0.8 + 0.2 * math.sin(TAU * t / self.loop)

        # the grass: each blade leans with the wind, gusts show as silvery waves
        oa = int(round(t * w / self.loop))
        ob = int(round(2 * t * w / self.loop))
        for y, k, row in self.cells:
            rc, rf, rb = cv.ch[y], cv.fg[y], cv.bg[y]
            ga, gb = self.gust_a[y], self.gust_b[y]
            for x in range(w):
                g = (0.6 * ga[(x - oa) % w] + 0.4 * gb[(x - ob) % w] - 0.42) / 0.33
                g = 0.0 if g < 0 else 1.0 if g > 1 else g * g * (3 - 2 * g)
                if g > 0.05:
                    rb[x] = lerp(rb[x], self.SHEEN, 0.32 * g * breath * (0.5 + 0.5 * k))
            for x, r, ph, bias in row:
                g = (0.6 * ga[(x - oa) % w] + 0.4 * gb[(x - ob) % w] - 0.42) / 0.33
                g = 0.0 if g < 0 else 1.0 if g > 1 else g * g * (3 - 2 * g)
                lean = 0.1 + bias + 1.1 * g * breath + 0.12 * math.sin(2 * tl + ph)
                if k < 0.2:                                   # far away: just texture
                    c = "'" if lean < 0.5 else "`" if lean < 0.9 else ","
                elif lean < -0.08:
                    c = "\\"
                elif lean < 0.35:
                    c = "|" if k > 0.3 else "'"
                elif lean < 0.95:
                    c = "/"
                else:
                    c = "~" if r < 0.4 else "/"
                col = lerp(self.BLADE_DARK, self.BLADE_DRY, r * 0.8 * (1 - k * 0.5))
                rc[x] = c
                rf[x] = lerp(col, self.SHEEN, 0.75 * g * breath)

        for x, y, col, c in self.flowers:
            sx = x + (1 if self.wind(x, y, t) > 0.7 and self.depth[y] > 0.4 else 0)
            if sx < w:
                cv.ch[y][sx], cv.fg[y][sx] = c, col

        # smoke from the hut, blown sideways
        if self.chimney:
            cx, cy = self.chimney
            for i in range(4):
                age = (t + i * (self.loop // 4)) % self.loop
                x = cx + age // 6
                y = cy - int(1.6 * math.sqrt(age / 4))
                if 0 <= x < w and 0 <= y < h:
                    cv.ch[y][x] = pick("~-~", (age // 5) / 3)
                    cv.fg[y][x] = lerp((236, 236, 236), cv.bg[y][x], age / self.loop)

        # goats, back to front, now and then raising their heads to look about
        for gx, gy, d, (coat, line), ph, per in sorted(self.goats, key=lambda g: g[1]):
            u = (t + ph) % self.loop
            art, mask = GOAT_UP if u < self.loop // per else GOAT_GRAZE
            if art is GOAT_GRAZE[0] and (u // 3) % 9 == 0:
                art = [r.replace("'(", "`(") for r in art]    # flick of the tail
            if d < 0:
                art, mask = flip(art), flip(mask)
            pal = {" ": (lerp(coat, line, 0.3), None), "o": (line, coat), "b": (line, coat),
                   "h": ((110, 96, 80), None), "e": ((30, 26, 24), coat)}
            sprite(cv, gx, gy, art, mask, pal)
        if self.kid:
            kx, ky = self.kid
            u = t % (LOOP * 2)
            hop = int(round(2 * math.sin(math.pi * u / 10))) if u < 10 else 0
            kx += int(4 * math.sin(TAU * t / self.loop))
            art, mask = KID if math.cos(TAU * t / self.loop) > 0 else (flip(KID[0]), flip(KID[1]))
            pal = {" ": ((210, 204, 194), None), "o": ((120, 108, 96), (240, 236, 226)),
                   "b": ((120, 108, 96), (240, 236, 226)), "h": ((150, 130, 110), None),
                   "e": ((30, 26, 24), (240, 236, 226))}
            sprite(cv, kx, ky - hop, art, mask, pal)

        # the shepherd, his cloak flapping in the gusts
        if self.shep:
            px, py = self.shep
            art, mask = SHEPHERD
            wool, wool_dark = (122, 84, 58), (96, 64, 44)
            pal = {" ": ((60, 40, 30), None), "c": ((84, 56, 34), None),
                   "H": ((70, 54, 40), (108, 84, 58)), "s": ((60, 40, 30), (226, 176, 140)),
                   "S": ((60, 40, 30), (180, 130, 104)), "a": ((60, 40, 30), wool_dark),
                   "C": ((70, 46, 32), wool), "l": ((80, 64, 50), None)}
            sprite(cv, px, py, art, mask, pal)
            g = self.wind(min(w - 1, px + 12), min(h - 1, py + len(art) - 1), t)
            flap = g + 0.25 * math.sin(3 * tl)
            for r in range(5, 8):
                n = 0 if flap < 0.25 else 1 if flap < 0.6 else 2
                n = max(0, n - (r == 7))
                for i in range(n):
                    x, y = px + r + 10 + i, py + r - (i if flap > 0.8 else 0)
                    if x < w:
                        cv.ch[y][x] = pick("~-\\~", noise(r, i, t // 2, 101))
                        cv.fg[y][x] = wool
            if g > 0.6:                                     # hat brim lifting
                cv.ch[py + 2][px + 15] = "'"

        # tall stalks in front of everything, swaying with the gusts
        for x, y0, ht, ph, r in self.stalks:
            g = self.wind(x, y0, t)
            lean = 0.2 + 1.4 * g + 0.25 * math.sin(2 * tl + ph)
            col = lerp(lerp((40, 72, 30), (150, 150, 74), r), self.SHEEN, 0.6 * g)
            for j in range(ht):
                y = y0 - j
                off = lean * (j / ht) ** 1.6 * ht * 0.6
                x1 = x + int(round(off))
                if not (0 <= x1 < w and 0 <= y < h):
                    continue
                slope = lean * 1.6 * (j / ht) ** 0.6
                c = "|" if slope < 0.35 else "/" if slope < 2.0 else "~"
                if j == ht - 1 and r > 0.7:
                    c, col = ("Y" if slope < 0.6 else "-"), lerp((200, 180, 110), self.SHEEN, 0.4 * g)
                cv.ch[y][x1], cv.fg[y][x1] = c, col

        # butterflies over the grass, a pair of birds wheeling up high
        for x0, y0, a, col in self.flies:
            x = int(round(x0 + 6 * math.sin(TAU * t / self.loop + a) + 2 * math.sin(3 * tl / 2)))
            y = int(round(y0 + 1.5 * math.sin(tl + a)))
            if 0 <= x < w - 1 and 0 <= y < h:
                cv.ch[y][x], cv.fg[y][x] = ("v" if t % 2 else "w"), col
        for bx, by, a in self.birds:
            s = TAU * t / self.loop
            x = int(round(bx + 8 * math.cos(s + a)))
            y = int(round(by + 2 * math.sin(s + a)))
            if cv.inside(x, y):
                cv.ch[y][x], cv.fg[y][x] = ("v" if (t // 3) % 3 else "-"), (60, 60, 80)

    @staticmethod
    def ambience(n, rng):
        # wind in the grass: a soft roar that swells with each gust, plus a
        # hiss of leaves rubbing together
        gust = lfo(n, 0.25, rng, 0.0, 1.0)
        gust = [g * g for g in gust]
        roar = lowpass_mod(pink(n, rng), [300 + 900 * g for g in gust])
        hiss = lowpass(highpass(white(n, rng), 2500), 6000)
        out = mix((roar, [0.35 + 0.8 * g for g in gust]), (hiss, [0.03 + 0.12 * g for g in gust]),
                  (lowpass(pink(n, rng), 150), 0.25))
        # goat bells, clonking now and then, in little runs as a goat moves
        t = rng.uniform(0, 1.5)
        while t * SR < n:
            f = rng.choice((620, 740, 880, 1040))
            for _ in range(rng.randint(1, 4)):
                s = int(t * SR)
                a = rng.uniform(0.03, 0.07)
                for ratio, amp, dur in ((1.0, 1.0, 0.9), (2.76, 0.5, 0.5), (5.4, 0.25, 0.25),
                                        (8.9, 0.12, 0.15)):
                    tone(out, s, dur, f * ratio, f * ratio, a * amp, attack=0.002)
                t += rng.uniform(0.25, 0.6)
            t += rng.expovariate(0.5)
        # a goat bleats, far off, once or twice
        for _ in range(2):
            s = int(rng.uniform(0.15, 0.85) * n)
            bleat(out, s, rng.uniform(340, 420), rng)
        # a skylark somewhere overhead
        t = rng.uniform(0, 3)
        while t * SR < n:
            for _ in range(rng.randint(4, 12)):
                f = rng.uniform(2800, 4200)
                tone(out, int(t * SR), rng.uniform(0.03, 0.08), f, f * rng.uniform(0.8, 1.25), 0.006)
                t += rng.uniform(0.06, 0.12)
            t += rng.uniform(2, 6)
        return out


def bleat(out, start, f0, rng):
    """A goat's wavering "meh-eh-eh": a buzzy tone with a fast tremolo."""
    dur = rng.uniform(0.7, 1.0)
    m = int(dur * SR)
    ph = 0.0
    trem = rng.uniform(7, 10)
    for i in range(m):
        j = start + i
        if j >= len(out):
            break
        u = i / m
        f = f0 * (1 + 0.08 * math.sin(math.pi * u) - 0.1 * u)
        ph += TAU * f / SR
        env = min(1.0, u * 12) * (1 - u) ** 1.2 * (0.6 + 0.4 * math.sin(TAU * trem * i / SR))
        s = sum(math.sin(k * ph) / k for k in range(1, 7))
        out[j] += 0.08 * env * s
