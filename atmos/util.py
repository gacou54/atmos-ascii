"""Small numeric helpers shared by the scenes: deterministic noise, colour blending."""

import math

LOOP = 32          # frames per loop
DEFAULT_FPS = 8    # 32 frames / 8 fps = 4 second loop
TAU = math.tau


def noise(*args: int) -> float:
    """Deterministic hash of integers -> [0, 1)."""
    h = 0x811C9DC5
    for a in args:
        h ^= a & 0xFFFFFFFF
        h = (h * 0x01000193) & 0xFFFFFFFF
        h ^= h >> 13
        h = (h * 0x5BD1E995) & 0xFFFFFFFF
        h ^= h >> 15
    return h / 4294967296.0


def lerp(a, b, k):
    k = 0.0 if k < 0 else 1.0 if k > 1 else k
    return (int(a[0] + (b[0] - a[0]) * k),
            int(a[1] + (b[1] - a[1]) * k),
            int(a[2] + (b[2] - a[2]) * k))


def pick(seq, v):
    return seq[int(v * len(seq)) % len(seq)]


def gradient(stops, k):
    """Multi-stop colour gradient; stops = [(pos, colour), ...] sorted by pos."""
    if k <= stops[0][0]:
        return stops[0][1]
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if k <= p1:
            return lerp(c0, c1, (k - p0) / max(1e-9, p1 - p0))
    return stops[-1][1]


def vnoise(x, y, seed):
    """Smooth 2D value noise in [0, 1)."""
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = noise(ix, iy, seed), noise(ix + 1, iy, seed)
    c, d = noise(ix, iy + 1, seed), noise(ix + 1, iy + 1, seed)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy
