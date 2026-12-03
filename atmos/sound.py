"""Ambient sound: each scene's recipe is synthesised once into a seamless loop
(cached on disk, generated in a background process) and streamed to whichever
audio player the system has."""

import math
import os
import random
import shutil
import sys
import time

from .dsp import SR

SOUND_VERSION = 3          # bump when the synthesis changes, to refresh caches
XFADE = SR                 # 1 s crossfade that makes each sound loop seamless


def synth(name):
    """Render a scene's ambience as a seamless loop of int16 samples."""
    import array

    from .scenes import scene_named

    scene = scene_named(name)
    recipe, seconds, rms_target = scene.ambience, scene.sound_seconds, scene.sound_rms
    rng = random.Random("sound-" + name)
    n = int(seconds * SR)
    x = recipe(n + XFADE, rng)
    # crossfade the tail into the head so the loop has no seam
    for i in range(XFADE):
        a = math.sqrt(i / XFADE)
        x[i] = x[i] * a + x[n + i] * math.sqrt(1 - i / XFADE)
    x = x[:n]
    mean = sum(x) / n
    rms = math.sqrt(sum((v - mean) ** 2 for v in x) / n) or 1.0
    g = rms_target / rms
    return array.array("h", (int(32767 * math.tanh((v - mean) * g)) for v in x))


def sound_cache_path(name):
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "atmos", f"{name}-v{SOUND_VERSION}-{SR}.raw")


def synth_to_file(name, path):
    import array  # noqa: F401  (used by synth)

    data = synth(name)
    if sys.byteorder == "big":
        data.byteswap()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        data.tofile(f)
    os.replace(tmp, path)


PLAYERS = [
    ["pw-play", "--rate", str(SR), "--channels", "1", "--format", "s16", "--latency", "100ms", "-"],
    ["paplay", "--raw", f"--rate={SR}", "--channels=1", "--format=s16le", "--latency-msec=100"],
    ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(SR), "-c", "1", "--buffer-time=200000", "-"],
    ["play", "-q", "-t", "raw", "-r", str(SR), "-e", "signed", "-b", "16", "-c", "1", "-"],
    ["ffplay", "-nodisp", "-loglevel", "quiet", "-f", "s16le", "-ar", str(SR),
     "-ch_layout", "mono", "-i", "-"],
]


def find_player():
    for cmd in PLAYERS:
        if shutil.which(cmd[0]):
            return cmd
    return None


class Sound:
    """Streams the current scene's loop to an audio player, with crossfades."""

    CHUNK = SR // 20          # 50 ms
    AHEAD = 0.25              # seconds written ahead of real time
    FADE = 1.5                # seconds to crossfade between scenes

    def __init__(self, cmd, volume):
        import subprocess
        import threading

        self._sp = subprocess
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        self.volume = volume
        self.on = True
        self.target = None
        self.buffers = {}
        self.gen = None           # (name, Popen) of the synth running in the background
        self.dead = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def play(self, name):
        self.target = name

    def _generate_next(self):
        """Keep one background synth process going: the wanted scene first."""
        if self.gen:
            name, proc = self.gen
            if proc.poll() is None:
                return
            self.gen = None
        from .scenes import SCENES

        names = [self.target] + [s.name for s in SCENES]
        for name in names:
            if name and name not in self.buffers and not os.path.exists(sound_cache_path(name)):
                # `python -m atmos` must find this package even when it is not installed
                root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                env = dict(os.environ)
                env["PYTHONPATH"] = os.pathsep.join(filter(None, [root, env.get("PYTHONPATH")]))
                self.gen = (name, self._sp.Popen(
                    [sys.executable, "-m", "atmos", "--_synth", name, sound_cache_path(name)],
                    env=env, stdout=self._sp.DEVNULL, stderr=self._sp.DEVNULL,
                    preexec_fn=lambda: os.nice(10)))
                return

    def _buffer(self, name):
        import array

        if name in self.buffers:
            return self.buffers[name]
        path = sound_cache_path(name)
        if not os.path.exists(path):
            return None
        data = array.array("h")
        with open(path, "rb") as f:
            data.frombytes(f.read())
        if sys.byteorder == "big":
            data.byteswap()
        self.buffers[name] = data
        return data

    def _run(self):
        import array

        voices = []               # [name, buf, pos, gain, target_gain]
        master = 0.0
        t0, written = time.monotonic(), 0
        n = self.CHUNK
        while not self._stop.is_set():
            ahead = written / SR - (time.monotonic() - t0)
            if ahead > self.AHEAD:
                time.sleep(min(0.05, ahead - self.AHEAD))
                continue
            if ahead < -0.5:      # we fell behind (suspend, hiccup): don't burst
                t0 = time.monotonic() - written / SR

            self._generate_next()
            tgt = self.target
            if tgt and (not voices or voices[-1][0] != tgt):
                buf = self._buffer(tgt)
                if buf is not None:
                    for v in voices:
                        v[4] = 0.0
                    voices.append([tgt, buf, 0, 0.0, 1.0])

            acc = [0.0] * n
            step = n / (self.FADE * SR)
            for v in voices:
                name, buf, pos, g0, gt = v
                g1 = min(gt, g0 + step) if gt > g0 else max(gt, g0 - step)
                dg = (g1 - g0) / n
                g, L = g0, len(buf)
                for i in range(n):
                    acc[i] += buf[pos] * g
                    g += dg
                    pos += 1
                    if pos == L:
                        pos = 0
                v[2], v[3] = pos, g1
            voices = [v for v in voices if v[3] > 0 or v[4] > 0]

            m_target = self.volume if self.on else 0.0
            m1 = min(m_target, master + 0.15) if m_target > master else max(m_target, master - 0.15)
            dm = (m1 - master) / n
            m = master
            out = array.array("h", bytes(2 * n))
            for i in range(n):
                s = int(acc[i] * m)
                out[i] = 32767 if s > 32767 else -32767 if s < -32767 else s
                m += dm
            master = m1
            if sys.byteorder == "big":
                out.byteswap()
            try:
                self.proc.stdin.write(out.tobytes())
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError, ValueError):
                self.dead = True
                return
            written += n

    def close(self):
        self.on = False
        time.sleep(0.3)           # let the fade-out reach the player
        self._stop.set()
        self._thread.join(timeout=1)
        for p in (self.proc, self.gen[1] if self.gen else None):
            if p is None:
                continue
            try:
                if p is self.proc:
                    p.stdin.close()
                p.terminate()
                p.wait(timeout=1)
            except Exception:
                pass
