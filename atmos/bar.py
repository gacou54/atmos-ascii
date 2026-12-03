"""A tqdm-like progress bar with an atmos scene playing above it.

    from atmos import progress

    for batch in progress(batches, desc="train"):
        ...

While a bar is open the terminal shows a scene, a strip with the last lines
your program printed, and the bar at the bottom.  Everything written to the
terminal's stdout / stderr (print, logging, subprocesses) is captured at the
file-descriptor level, shown in the strip, and printed for real when the
last bar closes, followed by the bar's final line.

Bars opened while another is open (an inner loop) are stacked above it on the
same screen.  When neither stdout nor stderr is a terminal, nothing is drawn:
only the final line is printed, to stderr."""

from __future__ import annotations

import atexit
import codecs
import collections
import os
import random
import re
import sys
import tempfile
import threading
import time

from .render import Player, Renderer
from .scenes import SCENES, scene_named
from .util import DEFAULT_FPS

MIN_W, MIN_H = 40, 14        # smallest scene worth drawing (as in the CLI)
LOG_LINES = 4                # default height of the strip of captured output
RATE_WINDOW = 5.0            # seconds of history behind the displayed rate
BLOCKS = " ▏▎▍▌▋▊▉█"
BAR_FG = (150, 200, 235)
BAR_BG = (40, 44, 52)

_ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])")
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _fmt_time(s):
    s = int(s)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def _fmt_num(v):
    if isinstance(v, int) or v == int(v):
        return str(int(v))
    return f"{v:.2f}"


def _fmt_rate(rate, unit):
    if not rate:
        return f"?{unit}/s"
    return f"{rate:.2f}{unit}/s" if rate >= 1 else f"{1 / rate:.2f}s/{unit}"


def _clean(line, width):
    line = _CTRL.sub("", _ANSI.sub("", line).expandtabs(4))
    return line[:width]


class progress:
    """Wrap an iterable (or update by hand) and show a scene while it runs.

    iterable   what to iterate over; leave out and call update() instead
    total      number of steps (default: len(iterable) when it has one)
    desc       a label in front of the bar
    unit       what a step is called in the rate ("it/s")
    leave      print the bar's final line when it closes
    scene      scene name (waterfall, campfire, river, sunset, milkyway,
               meadow); default: a random one
    fps        animation speed
    log_lines  height of the strip of captured output (0 for none)
    truecolor  force 24-bit (True) or 256 colours (False); default: from $COLORTERM

    scene, fps, log_lines and truecolor are taken from the first bar opened;
    bars opened inside it share its screen."""

    def __init__(self, iterable=None, total=None, desc=None, unit="it", leave=True,
                 scene=None, fps=DEFAULT_FPS, log_lines=LOG_LINES, truecolor=None):
        if total is None and iterable is not None:
            try:
                total = len(iterable)
            except (TypeError, AttributeError):
                total = None
        if scene is not None and scene not in [s.name for s in SCENES]:
            raise ValueError(f"unknown scene {scene!r}, pick one of: "
                             + ", ".join(s.name for s in SCENES))
        self.iterable, self.total = iterable, total
        self.desc, self.unit, self.leave = desc or "", unit, leave
        self.postfix = ""
        self.n = 0
        self.start = time.monotonic()
        self.closed = False
        self._samples = collections.deque()
        self._screen = _Screen.attach(self, scene, fps, log_lines, truecolor)

    # -- the tqdm-like interface

    def __iter__(self):
        if self.iterable is None:
            raise TypeError("progress() needs an iterable to be iterated over")
        try:
            for x in self.iterable:
                yield x
                self.n += 1
        finally:
            self.close()

    def __len__(self):
        return self.total if self.total is not None else len(self.iterable)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def update(self, n=1):
        self.n += n

    def set_description(self, desc=None):
        self.desc = desc or ""

    def set_postfix(self, *args, **kwargs):
        """set_postfix(loss=0.31, acc=0.92) or set_postfix("a string")."""
        items = [str(a) for a in args]
        for k, v in kwargs.items():
            items.append(f"{k}={v:.4g}" if isinstance(v, float) else f"{k}={v}")
        self.postfix = ", ".join(items)

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self._screen is not None:
            self._screen.detach(self)
        elif self.leave:
            try:
                print(self.line(_term_width()), file=sys.stderr, flush=True)
            except (OSError, ValueError):
                pass

    # -- display

    def rate(self, now, final=False):
        """Steps per second: over the last few seconds while running, overall at the end."""
        elapsed = now - self.start
        if final or not self._samples:
            return self.n / elapsed if elapsed > 0 and self.n else None
        t0, n0 = self._samples[0]
        return (self.n - n0) / (now - t0) if now > t0 and self.n > n0 else None

    def sample(self, now):
        s = self._samples
        s.append((now, self.n))
        while len(s) > 2 and now - s[1][0] > RATE_WINDOW:
            s.popleft()

    def parts(self, final=False):
        """(left, fraction or None, right) of the bar's line."""
        now = time.monotonic()
        rate = self.rate(now, final)
        elapsed = _fmt_time(now - self.start)
        desc = f"{self.desc}: " if self.desc else ""
        post = f", {self.postfix}" if self.postfix else ""
        rate_s = _fmt_rate(rate, self.unit)
        if self.total:
            frac = max(0.0, min(1.0, self.n / self.total))
            left = rate and (self.total - self.n) / rate
            eta = _fmt_time(max(0, left)) if rate else "?"
            return (f"{desc}{frac * 100:3.0f}%", frac,
                    f"{_fmt_num(self.n)}/{_fmt_num(self.total)} [{elapsed}<{eta}, {rate_s}{post}]")
        return f"{desc}{_fmt_num(self.n)}{self.unit} [{elapsed}, {rate_s}{post}]", None, ""

    def line(self, width=80):
        """The plain one-line form, as left behind on close."""
        left, frac, right = self.parts(final=True)
        if frac is None:
            return left
        w = max(1, width - 1 - len(left) - len(right) - 3)
        full = int(frac * w)
        return f"{left}|{BLOCKS[-1] * full}{' ' * (w - full)}| {right}"


def prange(*args, **kwargs):
    """progress(range(*args), **kwargs)"""
    return progress(range(*args), **kwargs)


class _Screen:
    """The terminal while bars are open: the scene, the captured output and the bars."""

    active = None
    _lock = threading.Lock()

    @classmethod
    def attach(cls, bar, scene, fps, log_lines, truecolor):
        with cls._lock:
            if cls.active is None:
                fds = [fd for fd in (1, 2) if _isatty(fd)]
                if not fds or os.name != "posix" or os.environ.get("TERM") == "dumb":
                    return None
                cls.active = cls(fds, scene, fps, log_lines, truecolor)
            cls.active.bars.append(bar)
            return cls.active

    def __init__(self, fds, scene, fps, log_lines, truecolor):
        scene_cls = random.choice(SCENES) if scene is None else scene_named(scene)
        if truecolor is None:
            truecolor = os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit")
        self.scene_cls, self.period = scene_cls, 1.0 / fps
        self.log_lines, self.renderer = max(0, log_lines), Renderer(truecolor)
        self.bars = []
        self.size = None
        self.scene_h = 0
        self.failed = False
        self.player = self.scene = None
        self.t = self.n = 0
        self.last_bottom = None
        self.lines = collections.deque(maxlen=256)
        self.partial = ""
        self.out_lock = threading.Lock()
        self.stop = threading.Event()

        # draw on a copy of the terminal; point the terminal fds at a pipe
        for f in (sys.stdout, sys.stderr):
            _flush(f)
        self.term = os.dup(fds[0])
        self.saved = {fd: os.dup(fd) for fd in fds}
        r, w = os.pipe()
        for fd in fds:
            os.dup2(w, fd)
        os.close(w)
        self.pipe = r
        self.log = tempfile.TemporaryFile()

        self.tty_attrs = None
        if _isatty(0):                        # don't echo keystrokes over the scene
            try:
                import termios
                self.tty_attrs = termios.tcgetattr(0)
                attrs = termios.tcgetattr(0)
                attrs[3] &= ~termios.ECHO
                termios.tcsetattr(0, termios.TCSANOW, attrs)
            except (ImportError, OSError):
                self.tty_attrs = None

        self._write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")
        atexit.register(self._at_exit)
        self.reader = threading.Thread(target=self._read, name="atmos-capture", daemon=True)
        self.painter = threading.Thread(target=self._paint, name="atmos-paint", daemon=True)
        self.reader.start()
        self.painter.start()

    def detach(self, bar):
        with _Screen._lock:
            if bar in self.bars:
                self.bars.remove(bar)
            last = not self.bars
            if last:
                _Screen.active = None
        if last:
            self.close([bar.line(self._width())] if bar.leave else [])
        elif bar.leave:                       # an inner bar: its line joins the output
            out = sys.stderr if 2 in self.saved else sys.stdout
            try:
                print(bar.line(self._width()), file=out, flush=True)
            except (OSError, ValueError):
                pass

    def _at_exit(self):
        """The program ends with bars still open: close them all."""
        with _Screen._lock:
            bars, self.bars = self.bars, []
            if _Screen.active is self:
                _Screen.active = None
        for b in bars:
            b.closed = True
        self.close([b.line(self._width()) for b in bars if b.leave])

    def close(self, final_lines=()):
        if self.stop.is_set():
            return
        self.stop.set()
        atexit.unregister(self._at_exit)
        if threading.current_thread() is not self.painter:
            self.painter.join()
        for f in (sys.stdout, sys.stderr):
            _flush(f)
        for fd, saved in self.saved.items():
            os.dup2(saved, fd)
            os.close(saved)
        self.reader.join(timeout=1.0)       # EOF, unless a child process still holds the pipe
        if self.tty_attrs is not None:
            import termios
            try:
                termios.tcsetattr(0, termios.TCSANOW, self.tty_attrs)
            except OSError:
                pass
        self._write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        with self.out_lock:
            self.log.seek(0)
            while True:
                chunk = self.log.read(1 << 16)
                if not chunk:
                    break
                self._write(chunk)
            if self.partial:
                self._write("\n")
            self.log.close()
        for line in final_lines:
            self._write(line + "\n")
        if not self.reader.is_alive():
            os.close(self.pipe)
        os.close(self.term)

    # -- output capture

    def _read(self):
        decode = codecs.getincrementaldecoder("utf-8")("replace").decode
        while True:
            try:
                data = os.read(self.pipe, 1 << 16)
            except OSError:
                return
            if not data:
                return
            with self.out_lock:
                if self.log.closed:
                    return
                self.log.write(data)
                self.log.flush()
                text = self.partial + decode(data)
                *done, self.partial = text.split("\n")
                for line in done:
                    self.lines.append(_last_overwrite(line))

    # -- drawing

    def _write(self, data):
        if isinstance(data, str):
            data = data.encode()
        while data:
            try:
                n = os.write(self.term, data)
            except InterruptedError:
                continue
            data = data[n:]

    def _width(self):
        try:
            return os.get_terminal_size(self.term).columns or 80
        except OSError:
            return 80

    def _paint(self):
        next_tick = time.monotonic()
        while not self.stop.is_set():
            try:
                self._frame()
            except Exception as e:   # never take the user's program down over a frame
                if not self.failed:
                    self.failed = True
                    self.lines.append(f"[atmos: drawing stopped: {e!r}]")
                self.player = None
            next_tick += self.period
            now = time.monotonic()
            if next_tick < now - 1:
                next_tick = now
            self.stop.wait(max(0.0, next_tick - now))

    def _layout(self, cols, rows):
        self.size = (cols, rows)
        scene_h = max(MIN_H, rows - 1 - self.log_lines)
        if cols < MIN_W or scene_h > rows - 1:
            scene_h = 0
        self.scene_h = scene_h
        self._write("\x1b[0m\x1b[2J")
        self.last_bottom = None
        if scene_h:
            self.scene = self.scene_cls(cols, scene_h)
            self.player, self.t = Player(self.renderer, self.scene), 0
        else:
            self.scene = self.player = None

    def _frame(self):
        cols, rows = os.get_terminal_size(self.term)
        if (cols, rows) != self.size:
            self._layout(cols, rows)
        buf = []
        if self.player is not None:
            buf.append(self.player.draw(self.t, self.n))
            self.t = (self.t + 1) % self.scene.loop
            self.n += 1

        now = time.monotonic()
        bars = list(self.bars)
        for b in bars:
            b.sample(now)
        area = rows - self.scene_h
        bars = bars[-area:]
        n_log = area - len(bars)
        with self.out_lock:
            lines = list(self.lines)
            if self.partial:
                lines.append(_last_overwrite(self.partial))
        lines = lines[-n_log:] if n_log else []
        lines = [""] * (n_log - len(lines)) + lines
        rows_out = [f"\x1b[38;5;245m{_clean(s, cols)}" for s in lines]
        rows_out += [self._bar_row(b, cols) for b in bars]
        bottom = "".join(f"\x1b[{self.scene_h + i + 1};1H\x1b[0m{row}\x1b[0m\x1b[K"
                         for i, row in enumerate(rows_out))
        if bottom != self.last_bottom:
            buf.append(bottom)
            self.last_bottom = bottom
        if buf:
            self._write("".join(buf))

    def _bar_row(self, bar, cols):
        left, frac, right = bar.parts()
        if frac is None:
            return left[:cols]
        w = cols - len(left) - len(right) - 3
        if w < 4:                                    # no room for the bar itself
            return f"{left} {right}"[:cols]
        cells = frac * w
        full = int(cells)
        part = BLOCKS[int((cells - full) * 8)] if full < w else ""
        body = BLOCKS[-1] * full + part
        body += " " * (w - len(body))
        r = self.renderer
        return f"{left} {r.bg(BAR_BG)}{r.fg(BAR_FG)}{body}\x1b[0m {right}"


def _last_overwrite(line):
    """What is left of a line after carriage returns overwrote its start."""
    parts = [p for p in line.split("\r") if p]
    return parts[-1] if parts else ""


def _term_width():
    import shutil
    return shutil.get_terminal_size().columns or 80


def _isatty(fd):
    try:
        return os.isatty(fd)
    except OSError:
        return False


def _flush(f):
    try:
        if f is not None:
            f.flush()
    except (OSError, ValueError):
        pass
