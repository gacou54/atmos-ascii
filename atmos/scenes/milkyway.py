"""The milky way over a still lake ringed by mountains."""

import math

from ..dsp import SR, bandpass, brown, lfo, lowpass, mix, pink, tone
from ..paint import Reflection, Stars, glow, layer, peaks, pine, ridge, sky
from ..util import LOOP, TAU, lerp, noise, pick, vnoise
from .base import Scene


class NightSky(Scene):
    name = "milkyway"
    sound_seconds, sound_rms = 20, 0.09   # ambience loop length, loudness

    SKY_TOP, SKY_BOT = (3, 5, 14), (16, 22, 44)
    SIL, EDGE = (6, 8, 14), (38, 48, 68)

    def build(self):
        w, h, rng, cv = self.w, self.h, self.rng, self.base
        self.hz = hz = int(h * 0.70)          # far shore line
        self.shore = shore = h - max(2, h // 10)   # near shore starts here
        sky(cv, 0, hz, self.SKY_TOP, self.SKY_BOT)

        # the band of the milky way: a diagonal glow with a dark dust rift
        y_a, y_b = hz * 1.25, -hz * 0.25
        bw = max(3.0, h * 0.15)
        band = [[0.0] * w for _ in range(hz)]
        for y in range(hz):
            for x in range(w):
                yc = y_a + (y_b - y_a) * x / w
                d = (y - yc) / bw
                cloud = 0.55 * vnoise(x / 9.0, y / 4.0, 60) + 0.45 * vnoise(x / 4.0, y / 2.0, 61)
                inten = math.exp(-d * d * 1.4) * (0.4 + 0.9 * cloud)
                rift_c = yc + bw * 0.2 * math.sin(x / 11.0)
                rift = math.exp(-((y - rift_c) / (bw * 0.22)) ** 2) * vnoise(x / 6.0, y / 3.0, 62)
                inten = min(1.0, inten * (1 - 0.85 * rift))
                band[y][x] = inten
                core = math.exp(-((x - w * 0.45) / (w * 0.2)) ** 2)
                c = lerp(cv.bg[y][x], (60, 54, 100), inten * 0.8)
                cv.bg[y][x] = lerp(c, (118, 88, 98), inten * core * 0.5)
                n = noise(x, y, 63)
                if n < inten * 0.4:   # unresolved star dust
                    cv.put(x, y, pick(".`,'.:", noise(x, y, 64)),
                           lerp(cv.bg[y][x], (205, 200, 230), 0.3 + 0.3 * inten), solid=False)

        # far shore: a misty mountain range, faint snow in the starlight,
        # then darker wooded hills down to the water
        far = peaks(w, rng, hz, hz - h * 0.17, hz - h * 0.07, max(12, w / 6), slope=0.6)
        layer(cv, far, hz + 1, (38, 40, 70), (22, 24, 44), edge=(78, 84, 120), seed=72,
              snow=(int(hz - h * 0.12), (92, 98, 136)))
        hills = ridge(w, hz - 1, h * 0.06, w / 5.0, 73)
        layer(cv, hills, hz + 1, (16, 18, 32), self.SIL, edge=self.EDGE, seed=73)
        x = rng.randrange(0, 3)
        while x < w:
            if noise(x // 10, 74) < 0.5:               # clumps of trees, with clearings
                size = rng.randrange(2, max(3, int(h * 0.07)))
                pine(cv, rng, x, hills[min(w - 1, x)] + 1, size, self.EDGE, (24, 30, 44), self.EDGE,
                     bg=self.SIL, texture=0.05)
            x += rng.randrange(2, 6)

        dens = lambda x, y: 0.014 + 0.32 * band[y][x] ** 1.4
        self.stars = Stars(rng, cv, 0, hz, dens, tinted=True)

        # the lake mirrors the sky; near shore silhouette at the bottom
        self.water = Reflection(cv, hz, {y: list(range(w)) for y in range(hz + 1, shore)},
                                (6, 10, 22), 0.4)
        for y in range(shore, h):
            for x in range(w):
                cv.put(x, y, " ", None, self.SIL)
        for x in range(w):
            cv.put(x, shore, pick("_.,_-", noise(x, 66)), self.EDGE, self.SIL)
            if noise(x, 67) < 0.12:
                for j in range(1, rng.randrange(2, 4)):
                    cv.put(x, shore - j, "|" if j > 1 or noise(x, 68) < 0.6 else "/", (30, 40, 56))
        # glowing mushrooms on the near shore
        self.shrooms = []
        for _ in range(max(4, w // 14)):
            x, y = rng.randrange(1, w - 3), rng.randrange(shore + 1, h - 1) if h - 1 > shore + 1 else h - 2
            col = rng.choice([(80, 220, 200), (170, 120, 250), (90, 200, 250)])
            cv.put(x, y + 1, "|", (60, 70, 90))
            self.shrooms.append((x, y, col, rng.uniform(0, TAU)))

    def animate(self, cv, t):
        self.stars.draw(cv, t)
        _hz, w, _h = self.hz, self.w, self.h
        self.water.draw(cv, t)
        for y in self.water.rows:
            row_c, row_f, bgs = cv.ch[y], cv.fg[y], cv.bg[y]
            for x in range(w):   # faint ripple lines
                if noise((x + t) // 5, y, 70 + t // 8) < 0.04:
                    row_c[x], row_f[x] = "-", lerp(bgs[x], (90, 100, 140), 0.5)
        # mushrooms glow softly, each at its own pace
        for x, y, col, ph in self.shrooms:
            q = 0.5 + 0.5 * math.sin(TAU * t / LOOP + ph)
            glow(cv, x + 1, y + 0.5, 4, 1.6, col, 0.12 + 0.12 * q)
            for dx in (0, 1):
                cv.bg[y][x + dx] = lerp((20, 24, 40), col, 0.55 + 0.35 * q)
                cv.ch[y][x + dx], cv.fg[y][x + dx] = ".", lerp(col, (255, 255, 255), 0.5)

    def overlay(self, n):
        """Shooting stars, at random moments."""
        window = 44
        e, p = n // window, n % window
        if noise(e, 70) > 0.45 or p >= 10:
            return []
        w, hz = self.w, self.hz
        x0 = int(w * (0.1 + 0.8 * noise(e, 71)))
        y0 = int(hz * (0.05 + 0.35 * noise(e, 72)))
        dx = 1 if noise(e, 73) < 0.5 else -1
        trail = "\\" if dx > 0 else "/"
        cells = []
        for i in range(6):
            q = p - i
            if q < 0:
                break
            x, y = x0 + dx * q * 3, y0 + q
            fade = i / 6 + max(0, p - 6) * 0.2
            if 0 <= x < w and 0 <= y < hz - 3 and fade < 1 and not self.base.solid[y][x]:
                c = "*" if i == 0 and p < 7 else (trail if i < 3 else ".")
                cells.append((x, y, c, lerp((255, 250, 230), (60, 70, 110), fade)))
        return cells

    @staticmethod
    def ambience(n, rng):
        wind = lowpass(brown(n, rng), 380)
        lap = bandpass(pink(n, rng), 550, 1.2)
        lap_env = [v ** 3 for v in lfo(n, 0.6, rng)]
        out = mix((wind, lfo(n, 0.12, rng, 0.25, 0.7)), (lap, [0.35 * v for v in lap_env]))
        for f, amp, period, pulses in ((4300, 0.05, 0.9, 3), (4700, 0.035, 0.65, 4),
                                       (3900, 0.025, 1.3, 2)):
            t = rng.uniform(0, period)
            while t * SR < n:
                for k in range(pulses):
                    tone(out, int((t + k * 0.035) * SR), 0.018, f, f * 0.98, amp, attack=0.004)
                t += period * rng.uniform(0.85, 1.15)
        return out
