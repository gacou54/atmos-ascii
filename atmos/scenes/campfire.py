"""A campfire on a grassy ledge high on a hillside, looking out over a misty
valley with a moonlit lake and layered mountains: a traveler's resting spot."""

import math

from ..dsp import SR, bandpass, brown, crackle, lfo, lowpass, mix, pink, tone
from ..paint import Reflection, Stars, disc, forest, glow, layer, peaks, pine, ridge
from ..util import LOOP, TAU, gradient, lerp, noise, pick, vnoise
from .base import Scene


class Campfire(Scene):
    name = "campfire"
    sound_seconds, sound_rms = 20, 0.13   # ambience loop length, loudness
    loop = LOOP * 4           # 16 s, so the valley mist can drift slowly

    # blue hour: deep indigo above, the last dusky glow along the horizon
    SKY = [(0.0, (10, 12, 34)), (0.5, (34, 40, 84)), (0.82, (88, 76, 120)), (1.0, (140, 98, 112))]
    FAR = ((86, 82, 128), (70, 68, 112))
    MID = ((56, 56, 98), (46, 46, 84))
    RIDGE, RIDGE_EDGE = (30, 32, 62), (66, 68, 104)
    VALLEY, VALLEY_EDGE = (22, 24, 46), (48, 52, 84)
    GROUND = ((34, 30, 34), (14, 12, 16))
    SIL, SIL_EDGE = (8, 8, 16), (34, 34, 52)

    def build(self):
        w, h, rng, cv = self.w, self.h, self.rng, self.base
        self.vz = vz = int(h * 0.50)                    # the valley's horizon
        for y in range(h):
            c = gradient(self.SKY, y / max(1, vz))
            for x in range(w):
                cv.bg[y][x] = c

        # a rising moon
        mr = max(2.0, h / 14)
        self.mx = mx = int(w * 0.72)
        my = max(int(mr) + 1, int(h * 0.16))
        glow(cv, mx, my, mr * 10, mr * 5, (120, 118, 170), 0.4)
        disc(cv, mx, my, mr, (246, 240, 218), (220, 210, 190), craters=True)

        # mountains fading into the haze, then a wooded ridge across the valley
        far = peaks(w, rng, vz, h * 0.20, h * 0.32, max(20, w / 3.5), slope=0.5)
        layer(cv, far, h, *self.FAR, edge=(128, 124, 170), seed=81,
              snow=(int(h * 0.29), (168, 166, 206)))
        mid = ridge(w, vz, h * 0.10, w / 4.0, 82)
        layer(cv, mid, h, *self.MID, edge=(90, 90, 134), seed=82)
        rd = ridge(w, vz + 2, h * 0.05, w / 5.0, 83)
        layer(cv, rd, h, *[self.RIDGE] * 2, edge=self.RIDGE_EDGE, seed=83)
        x = rng.randrange(0, 3)
        while x < w:
            if noise(x // 8, 90) < 0.6:                 # clumps of trees, with clearings
                pine(cv, rng, x, rd[x] + 1, rng.randrange(2, max(3, h // 9)), self.RIDGE_EDGE,
                     self.RIDGE_EDGE, self.RIDGE_EDGE, bg=self.RIDGE, texture=0.03)
            x += rng.randrange(2, 5)

        # the ledge we sit on, and the valley floor down below it
        self.gtop = gtop = [int(h * 0.70) + int(round(1.5 * vnoise(x / 9.0, 0, 84) - 0.5 * math.sin(x / 17.0)))
                            for x in range(w)]
        lk0 = vz + 3
        lk1 = max(lk0 + 2, min(gtop) - 3)
        layer(cv, [lk0] * w, h, self.VALLEY, (16, 18, 34))

        # a long lake in the valley, mirroring the mountains and the moon
        region = {}
        for y in range(lk0, lk1):
            k = (y - lk0) / max(1, lk1 - lk0)
            x0 = int(w * (0.08 + 0.10 * k) + 3 * vnoise(y / 2.0, 0, 85))
            x1 = int(w * (0.96 - 0.12 * k) - 3 * vnoise(y / 2.0, 1, 85))
            region[y] = list(range(max(0, x0), min(w, x1)))
        self.lake = Reflection(cv, lk0 - 1, region, (40, 44, 86), 0.5)
        for y in range(lk0, lk1):
            if region[y]:
                cv.put(region[y][0] - 1, y, "(", self.VALLEY_EDGE)
                cv.put(region[y][-1] + 1, y, ")", self.VALLEY_EDGE)
        self.lake_rows = (lk0, lk1)
        # treetops of the forest below the ledge
        forest(cv, rng, -2, w + 2, lambda x: gtop[x] + 1, 2, max(3, h // 10),
               self.VALLEY_EDGE, self.VALLEY_EDGE, self.VALLEY_EDGE, gap=0, bg=self.VALLEY, texture=0.03)

        for x in range(w):
            g = gtop[x]
            for y in range(g, h):
                cv.put(x, y, " ", None, lerp(*self.GROUND, (y - g) / max(1, h - g)))
            prv = gtop[x - 1] if x > 0 else g
            nxt = gtop[x + 1] if x + 1 < w else g
            c = "/" if nxt < g else "\\" if prv < g else pick("_.,_'", noise(x, 86))
            cv.put(x, g, c, (84, 78, 70))
        for y in range(min(gtop) + 1, h):
            for x in range(w):
                if y > gtop[x] and noise(x, y, 13) < 0.04:
                    cv.text(x - 1, y, pick(["\\|/", ",", "'", "v", "."], noise(x, y, 14)), (62, 58, 58))
        # a few boulders along the edge
        for f in (0.12, 0.58, 0.88):
            x = int(w * f)
            if 2 <= x < w - 5:
                y = gtop[x]
                cv.text(x, y - 1, " __ ", (90, 84, 92))
                for i, c in enumerate("(__)"):
                    cv.put(x + i, y, c, (90, 84, 92), (36, 34, 44))

        # framing pines, an owl in the right one
        big = max(10, int(h * 0.55))
        fxs = (max(3, w // 24), w - max(5, w // 16))
        for x in fxs:
            pine(cv, rng, x, h - 1, big, self.SIL_EDGE, self.SIL_EDGE, self.SIL_EDGE,
                 bg=self.SIL, texture=0.03)
        self.owl = (fxs[1] - 2, h - 1 - big // 2)

        # the fire pit
        self.fcx = fcx = int(w * 0.44)
        self.fby = fby = int(h * 0.86)
        self.fw = fw = max(3, min(7, w // 18))
        self.fh = fh = max(5, int(h * 0.21))
        log, log_bg, ends = (150, 96, 58), (64, 38, 28), (206, 156, 104)
        cv.text(fcx - fw - 1, fby, "\\\\" + "_" * (2 * fw - 1) + "//", log)
        for i, c in enumerate("(@" + "=" * (2 * fw + 1) + "@)"):
            cv.put(fcx - fw - 2 + i, fby + 1, c, ends if c in "@()" else log, log_bg)
        ring = ""
        while len(ring) < 2 * fw + 9:
            ring += rng.choice(["o", "O", "()", "o", "0"])
        cv.text(fcx - fw - 4, fby + 2, ring[: 2 * fw + 9], (110, 104, 112))
        # a tripod over the fire, a kettle hanging from it
        self.apex = (fcx, fby - fh - 2)
        self.kettle_y = fby - max(4, int(fh * 0.75))

        # where the traveler rests: a bedroll, a backpack and a walking staff
        blen = max(8, w // 10)
        bx0, by0 = max(9, fcx - fw - 6 - blen), int(h * 0.92)
        wool, wool_dark, trim = (104, 60, 50), (82, 46, 42), (170, 120, 96)
        cv.text(bx0 + 2, by0 - 1, "_" * (blen - 2), trim)
        cv.put(bx0, by0, "(", trim, (126, 84, 62))
        cv.put(bx0 + 1, by0, "@", (200, 160, 120), (126, 84, 62))
        for i in range(2, blen):
            cv.put(bx0 + i, by0, "~" if i % 4 == 1 else " ", (140, 90, 74),
                   wool if (i // 2) % 2 else wool_dark)
        cv.put(bx0 + blen, by0, ")", trim)
        px, py = bx0 - 7, by0 - 4
        leather, stitch, buckle = (86, 56, 40), (160, 118, 80), (214, 176, 96)
        for r, line in enumerate([" ,--.", " |[]|", "(|  |", " |__|"]):
            a = len(line) - len(line.lstrip())
            for c in range(a, len(line)):
                cv.put(px + c, py + r, line[c], buckle if line[c] in "[]" else stitch, leather)
        for i in range(6):
            cv.put(px + 4 + i, by0 - 6 + i, "\\" if i else "o", (150, 112, 74))

        # a log to sit on, with a mug
        bx, by = fcx + fw + 6, int(h * 0.90)
        blen = max(8, w // 10)
        self.mug = None
        if bx + blen + 2 < fxs[1] - 3:
            for i in range(blen + 2):
                c = "(" if i == 0 else ")" if i == blen + 1 else "_"
                cv.put(bx + i, by, c, (150, 100, 66), (58, 36, 28))
            cv.text(bx + 1, by - 1, "_" * blen, (120, 80, 56))
            self.mug = (bx + blen - 4, by - 2)
            cv.text(bx + blen - 4, by - 2, "c[_]", (214, 128, 108))

        self.stars = Stars(rng, cv, 0, vz, lambda x, y: 0.03 * (1 - y / vz) ** 1.5)
        self.sparks = [(rng.uniform(-fw * 0.5, fw * 0.5), rng.randrange(LOOP),
                        rng.uniform(0.35, 0.7), rng.uniform(0, TAU)) for _ in range(8)]
        self.flies = [(rng.randrange(2, w - 2), rng.randrange(min(gtop) - 1, h - 1),
                       rng.randrange(LOOP), rng.uniform(0, TAU)) for _ in range(max(3, w // 30))]

    def animate(self, cv, t):
        tf = t % LOOP                       # the fire, sparks and steam repeat every 4 s
        self.stars.draw(cv, t)
        w, h = self.w, self.h
        fcx, fby, fw, fh = self.fcx, self.fby, self.fw, self.fh

        # the lake: reflections, faint ripples, moonlight glitter
        self.lake.draw(cv, t, wobble=0.6)
        lk0, lk1 = self.lake_rows
        for y in self.lake.rows:
            row = self.lake.region[y]
            for x in row:
                if noise((x + tf) // 6, y, 87) < 0.05:
                    cv.ch[y][x], cv.fg[y][x] = "-", lerp(cv.bg[y][x], (150, 150, 200), 0.5)
            spread = 2 + 3 * (y - lk0) / max(1, lk1 - lk0)
            for x in range(int(self.mx - spread), int(self.mx + spread) + 1):
                if row and row[0] <= x <= row[-1] and \
                        noise(x, y, tf // 2, 88) < 0.55 * (1 - abs(x - self.mx) / (spread + 1)):
                    cv.ch[y][x] = pick("=-~-_", noise(x, y, tf // 2, 89))
                    cv.fg[y][x] = (240, 232, 200)

        # mist drifting slowly through the valley (sine waves, so the loop is seamless)
        s = TAU * t / self.loop
        for y in range(lk0 - 2, min(self.gtop) + 2):
            band = math.exp(-((y - (lk1 + 0.5)) / 2.2) ** 2) * 0.55
            for x in range(w):
                if y >= self.gtop[x]:
                    continue
                m = band * (0.55 + 0.3 * math.sin(x / 7.0 - s + y * 0.7)
                            + 0.15 * math.sin(x / 3.1 + 2 * s))
                if m > 0.05:
                    cv.bg[y][x] = lerp(cv.bg[y][x], (122, 120, 168), m)
                    if cv.ch[y][x] != " ":
                        cv.fg[y][x] = lerp(cv.fg[y][x], (150, 148, 196), m)

        # warm flickering glow over the ledge
        flick = 0.82 + 0.18 * noise(tf, 21)
        rx, ry = fw * 7.0, fw * 2.6
        for y in range(max(0, int(fby - ry * 2.5)), h):
            dy = (y - fby) / ry
            for x in range(max(0, int(fcx - rx * 2.5)), min(w, int(fcx + rx * 2.5))):
                dx = (x - fcx) / rx
                k = flick * 0.7 / (1 + 3 * (dx * dx + dy * dy))
                if k > 0.03 and y >= self.gtop[x] - 1:
                    cv.bg[y][x] = lerp(cv.bg[y][x], (156, 72, 22), k)
                    if cv.ch[y][x] != " ":
                        cv.fg[y][x] = lerp(cv.fg[y][x], (255, 180, 100), k * 0.8)

        # flames: hot cells glow (background colour), cooler tips are glyphs
        for dx in range(-fw, fw + 1):
            e = max(0.0, 1 - (dx / (fw + 1)) ** 2)
            j = 0.6 * noise(dx, tf, 11) + 0.4 * noise(dx, (tf - 1) % LOOP, 11)
            colh = fh * e ** 1.2 * (0.3 + 0.7 * j)
            tongue = noise((dx + 21) // 2, tf, 12)
            if tongue > 0.7:
                colh *= 1.2 + (tongue - 0.7) * 2.5
            x = fcx + dx
            for dy in range(int(colh) + 1):
                y = fby - 1 - dy
                if y < 0:
                    break
                k = dy / max(colh, 1)
                heat = (1 - k) * (0.5 + 0.5 * e)
                r = noise(dx, dy, tf, 13)
                side = "(" if dx < 0 else ")" if dx > 0 else "^"
                if heat > 0.66:
                    cv.bg[y][x] = lerp((255, 160, 50), (255, 240, 170), (heat - 0.66) / 0.3)
                    cv.ch[y][x] = pick(side + "^'  ", r)
                    cv.fg[y][x] = (230, 110, 30)
                elif heat > 0.42:
                    cv.bg[y][x] = lerp((175, 55, 20), (255, 160, 50), (heat - 0.42) / 0.24)
                    cv.ch[y][x] = pick(side + side + "^' ", r)
                    cv.fg[y][x] = (255, 215, 110)
                elif r > 0.3:
                    cv.ch[y][x] = pick(side + "'`.,^", r) if heat > 0.15 else pick("'`.,", r)
                    cv.fg[y][x] = (245, 125, 35) if heat > 0.15 else (200, 65, 30)

        # the tripod and the kettle, dark against the flames
        ax, ay = self.apex
        wood = (70, 46, 34)
        for x0, c in ((fcx - fw - 2, "/"), (fcx + fw + 2, "\\")):
            for y in range(ay, fby + 2):
                x = int(round(ax + (x0 - ax) * (y - ay) / max(1, fby + 1 - ay)))
                if cv.inside(x, y):
                    cv.ch[y][x], cv.fg[y][x] = c, wood
        if cv.inside(ax, ay - 1):
            cv.ch[ay - 1][ax], cv.fg[ay - 1][ax] = "X", wood
        ky = self.kettle_y
        for y in range(ay, ky - 1):
            cv.ch[y][ax], cv.fg[y][ax] = ":", (110, 104, 110)
        iron, iron_lit = (34, 32, 40), (150, 120, 100)
        for i, c in enumerate(".-^-."):
            cv.ch[ky - 1][ax - 2 + i], cv.fg[ky - 1][ax - 2 + i] = c, iron_lit
        for i, c in enumerate("(___)"):
            x = ax - 2 + i
            cv.ch[ky][x], cv.fg[ky][x], cv.bg[ky][x] = c, iron_lit, iron
        # steam from the kettle and the mug
        sources = [(ax + 2, ky - 1, 2)]
        if self.mug:
            sources.append((self.mug[0] + 1, self.mug[1], 3))
        for sx, sy, n in sources:
            for i in range(n):
                age = (tf + i * (LOOP // n)) % LOOP
                y = sy - 1 - age // 9
                x = sx + int(round(math.sin(TAU * age / LOOP * 2 + i)))
                if 0 <= y < h and 0 <= x < w:
                    cv.ch[y][x] = "(" if (age // 4) % 2 else ")"
                    cv.fg[y][x] = lerp((210, 204, 210), cv.bg[y][x], age / LOOP)

        # sparks rising
        for x0, ph, speed, sw in self.sparks:
            age = (tf + ph) % LOOP
            y = int(fby - fh * 0.5 - age * speed)
            x = int(round(fcx + x0 + 2.2 * math.sin(sw + TAU * age / LOOP)))
            if 0 <= y < h and 0 <= x < w:
                if age < 10:
                    cv.ch[y][x], cv.fg[y][x] = "*", (255, 215, 110)
                elif age < 22:
                    cv.ch[y][x], cv.fg[y][x] = "'", (240, 140, 50)
                else:
                    cv.ch[y][x], cv.fg[y][x] = ".", lerp((180, 70, 30), cv.bg[y][x], (age - 22) / 10)

        # fireflies in the grass, blinking
        for x0, y0, ph, a in self.flies:
            age = (t + ph) % self.loop
            x = int(round(x0 + 2 * math.sin(TAU * age / self.loop * 2 + a)))
            y = int(round(y0 + math.sin(TAU * age / self.loop * 3 + a)))
            if 0 <= x < w and 0 <= y < h and (age // 4) % 4 != 0:
                cv.ch[y][x], cv.fg[y][x] = "*" if (age // 4) % 4 == 1 else ".", (220, 240, 130)

        # owl, blinking once in a while
        ox, oy = self.owl
        face = "(-,-)" if tf in (20, 21) and t < LOOP else "(o,o)"
        for i, c in enumerate(face):
            if cv.inside(ox + i, oy):
                cv.ch[oy][ox + i] = c
                cv.fg[oy][ox + i] = (230, 190, 110) if c in "o-" else (120, 100, 80)
        for i, c in enumerate(" )_)"):
            if c != " " and cv.inside(ox + i, oy + 1):
                cv.ch[oy + 1][ox + i] = c
                cv.fg[oy + 1][ox + i] = (110, 92, 74)

    @staticmethod
    def ambience(n, rng):
        body = lowpass(brown(n, rng), 260)
        whoosh = bandpass(pink(n, rng), 900, 0.5)
        breeze = lowpass(pink(n, rng), 500)
        out = mix((body, 0.5), (whoosh, lfo(n, 0.8, rng, 0.0, 0.25)),
                  (breeze, lfo(n, 0.15, rng, 0.05, 0.3)))
        # crackles come in little clusters, plus the odd loud pop
        t = 0
        while t < n:
            t += int(rng.expovariate(1.6) * SR)
            for _ in range(rng.randint(2, 10)):
                crackle(out, t + int(rng.uniform(0, 0.35) * SR), rng, rng.uniform(0.15, 0.6))
            if rng.random() < 0.25:
                crackle(out, t + int(rng.uniform(0, 0.4) * SR), rng, rng.uniform(1.0, 1.6))
        # an owl, far away: "hoo ... hoo-hoo"
        t = int(n * rng.uniform(0.3, 0.6))
        for dt, d in ((0.0, 0.45), (0.75, 0.22), (1.05, 0.5)):
            tone(out, t + int(dt * SR), d, 400, 360, 0.05, attack=0.06, harm=0.15)
        return out
