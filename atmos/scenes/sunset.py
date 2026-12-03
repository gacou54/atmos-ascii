"""A sunset over the sea: a castle on a cliff, passing flocks of birds."""

import math

from ..dsp import SR, brown, highpass, lowpass, lowpass_mod, mix, pink, white
from ..paint import Stars, glow, layer, pine, silhouette
from ..util import gradient, lerp, noise, pick, vnoise
from .base import Scene


class Sunset(Scene):
    name = "sunset"
    sound_seconds, sound_rms = 24, 0.17   # ambience loop length, loudness

    SKY = [(0.0, (38, 30, 74)), (0.40, (112, 58, 112)), (0.72, (214, 104, 92)),
           (1.0, (252, 178, 96))]
    SEA = [(0.0, (196, 104, 92)), (0.35, (120, 66, 96)), (1.0, (38, 28, 64))]
    SIL = (30, 18, 40)

    def build(self):
        w, h, rng, cv = self.w, self.h, self.rng, self.base
        self.hz = hz = int(h * 0.60)
        for y in range(h):
            if y < hz:
                c = gradient(self.SKY, y / max(1, hz - 1))
            else:
                c = gradient(self.SEA, (y - hz) / max(1, h - hz - 1))
            for x in range(w):
                cv.bg[y][x] = c

        # the sun, half sunk, with a soft halo
        self.sx = sx = int(w * 0.60)
        self.sr = sr = max(4, min(10, h // 5))
        for y in range(max(0, hz - sr * 3), hz):
            for x in range(max(0, sx - sr * 6), min(w, sx + sr * 6)):
                d = math.hypot((x - sx + 0.5) / 2.0, y - hz + 0.5)
                if d <= sr:
                    k = (y - (hz - sr)) / sr
                    cv.bg[y][x] = lerp((255, 236, 160), (255, 160, 80), k)
                    # a few retro gaps in the lower half
                    if k > 0.45 and (hz - y) % 3 == 0:
                        cv.bg[y][x] = lerp(cv.bg[y][x], gradient(self.SKY, y / hz), 0.55)
                elif d < sr * 3:
                    halo = (1 - (d - sr) / (sr * 2)) ** 2 * 0.45
                    cv.bg[y][x] = lerp(cv.bg[y][x], (255, 200, 120), halo)

        # soft, elongated clouds lit from below
        for _ in range(max(3, h // 6)):
            cy = rng.uniform(2, max(3, hz - sr - 3))
            cxx = rng.uniform(0, w)
            a = rng.uniform(8, max(10, w / 5))
            bh = rng.uniform(0.8, 1.8)
            k = cy / hz
            body = lerp((120, 70, 130), (255, 170, 140), k)
            rim = lerp((200, 130, 170), (255, 215, 170), k)
            for y in range(int(cy - bh - 1), int(cy + bh + 2)):
                for x in range(int(cxx - a - 1), int(cxx + a + 2)):
                    if not cv.inside(x, y):
                        continue
                    d = ((x - cxx) / a) ** 2 + ((y - cy) / bh) ** 2
                    d += 0.5 * (vnoise(x / 4.0, y, 34) - 0.5)
                    if d < 1:
                        lit = y >= cy + bh * 0.3
                        col = rim if lit else body
                        cv.bg[y][x] = lerp(cv.bg[y][x], col, min(0.6, (1 - d) * 1.2))
                        if noise(x, y, 35) < 0.25:
                            cv.put(x, y, "_" if lit else pick("~-", noise(x, y, 36)),
                                   lerp(col, (255, 230, 200), 0.3), solid=False)

        # a castle on a sea cliff, far away on the left
        far_sil, far_edge = (88, 48, 82), (138, 80, 108)
        ct = hz - max(3, int(h * 0.10))
        c0, _c1 = int(w * 0.18), int(w * 0.26)
        tops = [ct + int(round(0.6 * vnoise(x / 3.0, 0, 37))) if x < c0
                else ct + int((x - c0) * 1.3) for x in range(w)]
        layer(cv, [t if t < hz else h for t in tops], hz, far_sil, (80, 44, 76),
              edge=far_edge, seed=37)
        castle = [
            "      /\\",
            "      ||     /\\",
            "  /\\  ||     ||",
            "  ||__||__/\\_||___",
            " |###o####|##o####|",
            " |########|#######|",
        ]
        cx0 = max(0, int(w * 0.03))
        for wx, wy in silhouette(cv, cx0, ct - len(castle), castle, far_sil, far_edge,
                                 lit=(255, 190, 110)):
            glow(cv, wx + 0.5, wy + 0.5, 3, 1.2, (255, 180, 100), 0.2)

        # hill with pines in the bottom-right corner, as a silhouette
        hill_top = int(h * 0.74)
        for x in range(w):
            u = (x - w * 0.70) / (w * 0.32)
            if u < 0:
                continue
            top = int(h - (h - hill_top) * min(1.0, math.sqrt(u)))
            for y in range(top, h):
                cv.put(x, y, " ", None, self.SIL)
            cv.put(x, top, pick("_.-'", noise(x, 32)), (110, 60, 70), self.SIL)
        for x in (int(w * 0.80), int(w * 0.86), int(w * 0.93)):
            u = (x - w * 0.70) / (w * 0.32)
            top = int(h - (h - hill_top) * min(1.0, math.sqrt(max(0, u))))
            pine(cv, rng, x, top, rng.randrange(max(6, h // 5), max(8, h // 3)),
                 (110, 58, 72), (60, 34, 54), (90, 50, 60), bg=self.SIL)

        self.stars = Stars(rng, cv, 0, int(hz * 0.30), 0.012)

    def animate(self, cv, t):
        self.stars.draw(cv, t)
        w, h, hz, sx, sr = self.w, self.h, self.hz, self.sx, self.sr

        # waves drifting left, glitter path of the sun
        for y in range(hz, h):
            k = (y - hz) / max(1, h - hz)
            shift, period, seg = (t // 2, 16, 3) if k < 0.4 else (t, 32, 4)
            spread = sr * 2.2 * (0.5 + k)
            for x in range(w):
                if self.base.solid[y][x] and self.base.bg[y][x] == self.SIL:
                    continue
                d = abs(x - sx + 0.5) / spread
                if d < 1 and noise(x, y, t // 2, 50) < 0.75 * (1 - d):
                    cv.ch[y][x] = pick("=-~-_", noise(x, y, t // 2, 51))
                    cv.fg[y][x] = lerp((255, 235, 160), (240, 140, 90), d)
                    continue
                u = (x + shift) % period
                if noise(x // 6, y, 52) > 0.3 and noise(u // seg, y, 53) < 0.18:
                    cv.ch[y][x] = pick("~-_", noise(u, y, 54))
                    cv.fg[y][x] = lerp(cv.bg[y][x], (255, 190, 150), 0.35)

    def overlay(self, n):
        """A V-formation of birds crossing the sky now and then."""
        w = self.w
        span = w + 70
        speed = 0.6
        pass_no = int(n * speed) // span
        x_lead = w + 10 - (n * speed) % span
        y_lead = int(self.hz * (0.18 + 0.4 * noise(pass_no, 55)))
        cells = []
        for i in range(7):
            row = (i + 1) // 2
            side = 1 if i % 2 else -1
            x = int(x_lead + row * 3)
            y = y_lead + row * side
            glyph = "v" if ((n // 2 + i) % 4) < 2 else "-"
            if 0 <= x < w and 0 <= y < self.h:
                cells.append((x, y, glyph, (52, 28, 52)))
        return cells

    @staticmethod
    def ambience(n, rng):
        # waves: swell over ~3 s, break, then fizz out for ~5 s
        env = [0.0] * n
        t = rng.uniform(0, 2)
        while t * SR < n:
            rise, fall = rng.uniform(2.2, 3.2), rng.uniform(4.0, 5.5)
            peak = rng.uniform(0.7, 1.0)
            s = int(t * SR)
            for i in range(int((rise + fall) * SR)):
                j = s + i
                if j >= n:
                    break
                u = i / SR
                v = (u / rise) ** 2 if u < rise else math.exp(-(u - rise) / (fall / 3))
                env[j] = max(env[j], peak * v)
            t += rng.uniform(6.5, 8.5)
        surf = lowpass_mod(pink(n, rng), [250 + 2600 * e for e in env])
        foam = highpass(white(n, rng), 3000)
        deep = lowpass(brown(n, rng), 120)
        return mix((surf, [0.15 + 0.85 * e for e in env]),
                    (foam, [0.08 * e * e for e in env]), (deep, 0.5))
