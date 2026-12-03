"""Painterly drawing helpers: colour fields, silhouettes, glows, trees, stars
and reflections."""

from __future__ import annotations

import math

from .canvas import Canvas
from .util import LOOP, TAU, lerp, noise, pick, vnoise

MIRROR = str.maketrans("/\\^v'`,.", "\\/v^.,'`")
STAR_TINTS = [(235, 240, 225), (205, 220, 255), (255, 236, 205), (255, 215, 215)]


def sky(cv: Canvas, y0, y1, top, bottom):
    for y in range(max(0, y0), min(cv.h, y1)):
        c = lerp(top, bottom, (y - y0) / max(1, y1 - y0 - 1))
        row = cv.bg[y]
        for x in range(cv.w):
            row[x] = c


class Stars:
    def __init__(self, rng, cv: Canvas, y0, y1, density, avoid=(), tinted=False):
        """`density` is a number or a function (x, y) -> probability."""
        self.stars = []
        for y in range(max(0, y0), min(cv.h, y1)):
            for x in range(cv.w):
                d = density(x, y) if callable(density) else density
                if rng.random() < d and not cv.solid[y][x] \
                        and not any(x0 <= x < x1 and ya <= y < yb for x0, ya, x1, yb in avoid):
                    tint = rng.choice(STAR_TINTS) if tinted else STAR_TINTS[0]
                    self.stars.append((x, y, rng.randrange(LOOP),
                                       rng.choice((8, 16, 32)), rng.random(), tint))

    def draw(self, cv: Canvas, t):
        for x, y, ph, per, b, tint in self.stars:
            bg = cv.bg[y][x]
            age = (t + ph) % per
            if b > 0.75 and age < 3:            # twinkler, flaring up
                c, k = ("+", "*", "+")[age], 0.95
            elif b > 0.93:
                c, k = "*", 0.8
            elif b > 0.6:
                c, k = "+" if b > 0.88 else ".", 0.6 + 0.15 * math.cos(TAU * age / per)
            else:
                c, k = ("." if b > 0.25 else "'"), 0.35 + 0.15 * math.sin(TAU * age / per)
            cv.ch[y][x] = c
            cv.fg[y][x] = lerp(bg, tint, k)


def pine(cv, rng, cx, base_y, height, edge, fill, trunk, ornament=None,
         ornament_p=0.0, bg=None, texture=0.18):
    """A tiered pine.  base_y is the row of the trunk's foot."""
    height = max(4, height)
    trunk_h = 1 if height < 11 else 2
    foliage = height - trunk_h
    top = base_y - height + 1
    tier_len = 3 if foliage > 8 else 2
    cv.put(cx, top, "^", edge, bg)
    y, tier, rows = top + 1, 0, 1
    while rows < foliage:
        for r in range(tier_len):
            if rows >= foliage:
                break
            hw = tier + r + 1
            last = r == tier_len - 1 or rows == foliage - 1
            cv.put(cx - hw, y, "/", edge, bg)
            cv.put(cx + hw, y, "\\", edge, bg)
            for dx in range(-hw + 1, hw):
                n = rng.random()
                if last and abs(dx) == hw - 1 and hw > 1:
                    c, col = "_", edge
                elif ornament and n < ornament_p:
                    c, col = "*", ornament
                elif n < texture:
                    c, col = pick("'`.,:", rng.random()), fill
                else:
                    c, col = " ", None
                cv.put(cx + dx, y, c, col, bg)
            y += 1
            rows += 1
        tier += 1
    while y <= base_y:
        cv.put(cx, y, "|", trunk, bg)
        if height > 16:
            cv.put(cx + 1, y, "|", trunk, bg)
        y += 1


def tree_width(height):
    foliage = max(4, height) - (1 if height < 11 else 2)
    tier_len = 3 if foliage > 8 else 2
    tiers = (foliage - 1 + tier_len - 1) // tier_len
    return 2 * (tiers - 1 + tier_len) + 1


def forest(cv, rng, x0, x1, base_y, hmin, hmax, edge, fill, trunk, gap=1,
           jitter=1, skip=None, **kw):
    """A row of pines between x0 and x1, spaced so they only just overlap."""
    trees = []
    x = x0 + rng.randrange(0, 3)
    while x < x1:
        ht = rng.randrange(hmin, max(hmin + 1, hmax + 1))
        hw = tree_width(ht) // 2
        by = base_y(min(max(x, 0), cv.w - 1)) if callable(base_y) else base_y
        if not (skip and skip[0] <= x < skip[1]):
            trees.append((by + rng.randrange(0, jitter + 1), x, ht))
        x += hw + gap + rng.randrange(0, hw + 1)
    trees.sort()
    for by, x, ht in trees:
        pine(cv, rng, x, by, ht, edge, fill, trunk, **kw)
    return trees


def glow(cv, cx, cy, rx, ry, col, k):
    """Soft elliptical glow blended into the background."""
    for y in range(max(0, int(cy - ry)), min(cv.h, int(cy + ry) + 1)):
        row = cv.bg[y]
        for x in range(max(0, int(cx - rx)), min(cv.w, int(cx + rx) + 1)):
            d = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
            if d < 1:
                row[x] = lerp(row[x], col, k * (1 - d) ** 2)


def disc(cv, cx, cy, r, top, bottom, cut=None, craters=False):
    """A filled disc of background colour (2 columns per row).  `cut` removes
    a second disc shifted right by that much, leaving a crescent."""
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - 2 * r) - 2, int(cx + 2 * r) + 3):
            dx, dy = (x + 0.5 - cx) / 2.0, y + 0.5 - cy
            if dx * dx + dy * dy > r * r:
                continue
            if cut is not None and (dx - cut) ** 2 + (dy + cut * 0.25) ** 2 < r * r:
                continue
            col = lerp(top, bottom, (dy + r) / (2 * r))
            c = pick(".o.", noise(x, y, 91)) if craters and noise(x, y, 90) < 0.14 else " "
            cv.put(x, y, c, lerp(col, (120, 110, 90), 0.3), col)


def ridge(w, base, amp, scale, seed, sharp=False):
    """Row of the skyline for each column; `sharp` gives mountain peaks."""
    tops = []
    for x in range(w):
        n = 0.65 * vnoise(x / scale, 0.5, seed) + 0.35 * vnoise(x / (scale * 0.4), 1.5, seed + 1)
        if sharp:
            n = 1 - abs(2 * n - 1)
        tops.append(int(round(base - amp * n)))
    return tops


def peaks(w, rng, base, hi, lo, spacing, slope=0.6):
    """Skyline of overlapping triangular mountains, apex rows between hi and lo."""
    apexes = []
    x = -rng.uniform(0, spacing)
    while x < w + spacing:
        apexes.append((x, rng.uniform(hi, lo), slope * rng.uniform(0.8, 1.25)))
        x += spacing * rng.uniform(0.6, 1.3)
    return [min(base, int(min(ay + abs(x + 0.5 - ax) * s for ax, ay, s in apexes)))
            for x in range(w)]


def layer(cv, tops, y1, top_col, bot_col, edge=None, seed=0, snow=None):
    """Fill from each column's top row down to y1 with a vertical gradient."""
    for x, t in enumerate(tops):
        t = max(0, t)
        for y in range(t, min(y1, cv.h)):
            cv.put(x, y, " ", None, lerp(top_col, bot_col, (y - t) / max(1, y1 - t)))
        if snow and t < snow[0]:
            for y in range(t, min(t + 1 + (snow[0] - t) // 2, y1, cv.h)):
                cv.bg[y][x] = lerp(snow[1], cv.bg[y][x], (y - t) / 3)
                if noise(x, y, seed + 7) < 0.25:
                    cv.put(x, y, pick("'`.", noise(x, y, seed + 8)), lerp(snow[1], (255, 255, 255), 0.4))
        if edge and t < min(y1, cv.h):
            prv = tops[x - 1] if x > 0 else t
            nxt = tops[x + 1] if x + 1 < len(tops) else t
            c = "/" if nxt < t else "\\" if prv < t else pick("_.-'", noise(x, seed))
            cv.put(x, t, c, edge)


def silhouette(cv, x, y, art, bg, edge, lit=None):
    """Draw art as a filled shape: '#' is a filled cell, ' ' is transparent,
    'o' is a lit window (if `lit` is given), anything else a glyph on the fill.
    Returns the lit cells."""
    cells = []
    for dy, line in enumerate(art):
        for dx, c in enumerate(line):
            if c == " ":
                continue
            if c == "#":
                cv.put(x + dx, y + dy, " ", None, bg)
            elif c == "o" and lit:
                cv.put(x + dx, y + dy, " ", None, lit)
                cells.append((x + dx, y + dy))
            else:
                cv.put(x + dx, y + dy, c, edge, bg)
    return cells


class Reflection:
    """Water that mirrors everything above row `axis`, live every frame, so
    stars, flames and falling water show up in it too."""

    def __init__(self, cv, axis, region, tint, k):
        self.axis, self.region = axis, region          # region: {y: [x, ...]}
        self.rows = sorted(y for y in region if region[y])
        self.span = max(1, len(self.rows))
        for y in self.rows:
            src = 2 * axis + 1 - y
            for x in region[y]:
                cv.put(x, y, " ", None, lerp(cv.bg[src][x], tint, k) if src >= 0 else tint)

    def draw(self, cv, t, wobble=1.0, dim=0.45):
        for y in self.rows:
            src = 2 * self.axis + 1 - y
            if src < 0:
                continue
            depth = (y - self.axis) / self.span
            wob = int(round((noise(y, t // 4, 69) - 0.5) * 2 * wobble * (0.5 + depth)))
            sc, sf, row_c, row_f, row_b = cv.ch[src], cv.fg[src], cv.ch[y], cv.fg[y], cv.bg[y]
            w = cv.w
            for x in self.region[y]:
                sx = x + wob
                if 0 <= sx < w and sc[sx] != " ":
                    row_c[x] = sc[sx].translate(MIRROR)
                    row_f[x] = lerp(sf[sx], row_b[x], dim)
