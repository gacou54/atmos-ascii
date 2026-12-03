"""Sound building blocks: noise colours, filters, modulation and a few
reusable textures.  Signals are plain lists of floats at SR samples/second."""

import math

from .util import TAU

SR = 22050                 # sample rate (mono, signed 16 bit)


def white(n, rng):
    r = rng.random
    return [r() * 2 - 1 for _ in range(n)]


def pink(n, rng):
    """Paul Kellet's economy pink noise filter."""
    r = rng.random
    b0 = b1 = b2 = 0.0
    out = [0.0] * n
    for i in range(n):
        w = r() * 2 - 1
        b0 = 0.99765 * b0 + w * 0.0990460
        b1 = 0.96300 * b1 + w * 0.2965164
        b2 = 0.57000 * b2 + w * 1.0526913
        out[i] = (b0 + b1 + b2 + w * 0.1848) * 0.2
    return out


def brown(n, rng):
    r = rng.random
    y = 0.0
    out = [0.0] * n
    for i in range(n):
        y = (y + 0.02 * (r() * 2 - 1)) * 0.998
        out[i] = y * 3.0
    return out


def lowpass(x, fc):
    a = 1 - math.exp(-TAU * fc / SR)
    y = 0.0
    out = [0.0] * len(x)
    for i, v in enumerate(x):
        y += a * (v - y)
        out[i] = y
    return out


def lowpass_mod(x, fcs):
    """Low-pass with a per-sample cutoff."""
    y = 0.0
    out = [0.0] * len(x)
    k = -TAU / SR
    for i, v in enumerate(x):
        y += (1 - math.exp(k * fcs[i])) * (v - y)
        out[i] = y
    return out


def highpass(x, fc):
    return [v - l for v, l in zip(x, lowpass(x, fc))]


def bandpass(x, fc, q=1.0):
    """Chamberlin state-variable filter, band-pass output."""
    f = 2 * math.sin(math.pi * fc / SR)
    damp = 1 / q
    low = band = 0.0
    out = [0.0] * len(x)
    for i, v in enumerate(x):
        low += f * band
        band += f * (v - low - damp * band)
        out[i] = band
    return out


def lfo(n, rate, rng, lo=0.0, hi=1.0):
    """Smooth random modulation between lo and hi, changing about `rate` times a second."""
    step = max(1, int(SR / rate))
    pts = [rng.uniform(lo, hi) for _ in range(n // step + 2)]
    out = [0.0] * n
    for i in range(n):
        j, f = divmod(i, step)
        f /= step
        f = f * f * (3 - 2 * f)
        out[i] = pts[j] + (pts[j + 1] - pts[j]) * f
    return out


def mix(*parts):
    """Sum of (signal, gain) or (signal, modulation-list) pairs."""
    n = len(parts[0][0])
    out = [0.0] * n
    for sig, g in parts:
        if isinstance(g, list):
            for i in range(n):
                out[i] += sig[i] * g[i]
        else:
            for i in range(n):
                out[i] += sig[i] * g
    return out


def tone(out, start, dur, f0, f1, amp, attack=0.01, harm=0.0):
    """Add a sine (with optional 2nd harmonic) gliding f0 -> f1."""
    n = int(dur * SR)
    a_n = max(1, int(attack * SR))
    ph = 0.0
    for i in range(n):
        j = start + i
        if j >= len(out):
            break
        f = f0 + (f1 - f0) * i / n
        ph += TAU * f / SR
        env = min(1.0, i / a_n) * (1 - i / n) ** 1.5
        out[j] += amp * env * (math.sin(ph) + harm * math.sin(2 * ph))


def crackle(out, start, rng, amp):
    n = rng.randint(int(SR * 0.001), int(SR * 0.008))
    prev = 0.0
    for i in range(n):
        j = start + i
        if j >= len(out):
            break
        v = rng.random() * 2 - 1
        out[j] += amp * (v - prev) * math.exp(-5 * i / n)   # differenced = bright
        prev = v


def stream(n, rng, babble=30):
    """A gentle brook: a soft wash plus overlapping little resonant
    gurgles (short noise grains through a band-pass, faded in and out)."""
    out = mix((lowpass(pink(n, rng), 1100), 0.45),
               (lowpass(highpass(white(n, rng), 2500), 6000), 0.02))
    r = rng.random
    t = 0.0
    while True:
        t += rng.expovariate(babble)
        start = int(t * SR)
        if start >= n:
            break
        ln = int(rng.uniform(0.04, 0.14) * SR)
        fc = 280 * 2 ** rng.uniform(0, 2.4)
        f = 2 * math.sin(math.pi * fc / SR)
        damp = 1 / rng.uniform(3, 7)
        amp = rng.uniform(0.04, 0.16)
        low = band = 0.0
        for i in range(ln):
            low += f * band
            band += f * ((r() * 2 - 1) - low - damp * band)
            out[(start + i) % n] += band * amp * math.sin(math.pi * i / ln) ** 2
    swell = lfo(n, 0.25, rng, 0.85, 1.0)
    return [v * g for v, g in zip(out, swell)]
