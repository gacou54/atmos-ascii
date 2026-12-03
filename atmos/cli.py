"""The terminal loop: keys, resizing, frame timing and command-line options."""

from __future__ import annotations

import argparse
import os
import select
import shutil
import signal
import sys
import time

from .render import Renderer
from .scenes import SCENES, Scene
from .sound import Sound, find_player, sound_cache_path, synth_to_file
from .util import DEFAULT_FPS, LOOP


def read_keys(fd) -> list[str]:
    try:
        data = os.read(fd, 64).decode(errors="ignore")
    except OSError:
        return []
    keys, i = [], 0
    while i < len(data):
        if data.startswith("\x1b[C", i) or data.startswith("\x1bOC", i):
            keys.append("next"); i += 3
        elif data.startswith("\x1b[D", i) or data.startswith("\x1bOD", i):
            keys.append("prev"); i += 3
        elif data.startswith("\x1b[", i) or data.startswith("\x1bO", i):
            i += 3
        else:
            c = data[i]
            i += 1
            if c in "qQ\x1b\x03":
                keys.append("quit")
            elif c in "nN l":
                keys.append("next")
            elif c in "pPh":
                keys.append("prev")
            elif c in "sSm":
                keys.append("sound")
            elif c.isdigit() and 1 <= int(c) <= len(SCENES):
                keys.append(int(c) - 1)
    return keys


def run(args) -> int:
    import termios
    import tty

    fd = sys.stdin.fileno()
    out = sys.stdout
    truecolor = not args.colors256 and (
        args.truecolor or os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit"))
    renderer = Renderer(truecolor)
    names = [s.name for s in SCENES]
    idx = names.index(args.scene) if args.scene else 0

    old = termios.tcgetattr(fd)
    resized = [True]
    signal.signal(signal.SIGWINCH, lambda *_: resized.__setitem__(0, True))
    out.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")
    out.flush()
    tty.setcbreak(fd)

    scene, cache, t, n = None, {}, 0, 0
    rebuild = True
    hint_until = time.monotonic() + 3.5
    note = None               # transient message replacing the key hint
    switched_at = time.monotonic()
    period = 1.0 / args.fps
    next_tick = time.monotonic()
    sound = None

    def switch(new):
        nonlocal idx, rebuild, hint_until, switched_at, note
        idx, rebuild = new % len(SCENES), True
        hint_until, note = time.monotonic() + 2.5, None
        switched_at = time.monotonic()
        if sound:
            sound.play(SCENES[idx].name)

    def toggle_sound():
        nonlocal sound, hint_until, note
        if sound is None:
            cmd = find_player()
            if cmd is None:
                note = "no audio player found (pw-play, paplay, aplay, play or ffplay)"
            else:
                sound = Sound(cmd, args.volume / 100)
                sound.play(SCENES[idx].name)
                note = "sound on"
                if not os.path.exists(sound_cache_path(SCENES[idx].name)):
                    note = "sound on (composing this scene's sound, a few seconds...)"
        elif sound.dead:
            note = "the audio player stopped"
        else:
            sound.on = not sound.on
            note = "sound on" if sound.on else "sound off"
        hint_until = time.monotonic() + 3

    if args.sound:
        toggle_sound()

    try:
        while True:
            if rebuild or resized[0]:
                rebuild = resized[0] = False
                cols, rows = shutil.get_terminal_size((80, 24))
                out.write("\x1b[0m\x1b[2J")
                if cols < 40 or rows < 14:
                    out.write("\x1b[1;1Hterminal too small for atmos (need 40x14)")
                    out.flush()
                    scene = None
                else:
                    scene = SCENES[idx](cols, rows)
                    cache, t = {}, 0
            if scene is not None:
                if t not in cache:
                    cv = scene.frame(t)
                    has_overlay = type(scene).overlay is not Scene.overlay
                    cache[t] = (renderer.render(cv), cv.bg if has_overlay else None)
                frame, bgs = cache[t]
                buf = [frame]
                for x, y, c, fg in scene.overlay(n):
                    buf.append(f"\x1b[{y + 1};{x + 1}H{renderer.bg(bgs[y][x])}{renderer.fg(fg)}{c}")
                if time.monotonic() < hint_until:
                    msg = f" {note} " if note else \
                        f" {scene.name}  \u2190/\u2192 switch \u00b7 s sound \u00b7 q quit "
                    x = max(1, scene.w - len(msg))
                    buf.append(f"\x1b[{scene.h};{x}H\x1b[0m\x1b[38;5;245m{msg}")
                buf.append("\x1b[0m")
                out.write("".join(buf))
                out.flush()
                t = (t + 1) % scene.loop
                n += 1

            next_tick += period
            if next_tick < time.monotonic() - 1:
                next_tick = time.monotonic()
            while not (rebuild or resized[0]):
                timeout = next_tick - time.monotonic()
                if timeout <= 0:
                    break
                r, _, _ = select.select([fd], [], [], timeout)
                if not r:
                    continue
                for k in read_keys(fd):
                    if k == "quit":
                        return 0
                    if k == "next":
                        switch(idx + 1)
                    elif k == "prev":
                        switch(idx - 1)
                    elif k == "sound":
                        toggle_sound()
                    elif isinstance(k, int) and k != idx:
                        switch(k)
            if args.cycle and time.monotonic() - switched_at > args.cycle:
                switch(idx + 1)
    except KeyboardInterrupt:
        return 0
    finally:
        if sound:
            sound.close()
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        out.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        out.flush()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--_synth"]:          # internal: render a sound loop to a file
        synth_to_file(argv[1], argv[2])
        return 0
    p = argparse.ArgumentParser(
        prog="atmos",
        description="Cozy looping ASCII ambiences for your terminal.",
        epilog="keys: \u2190/\u2192 or n/p switch scene, 1-6 jump, s sound on/off, q quit",
    )
    p.add_argument("scene", nargs="?", choices=[s.name for s in SCENES],
                   help="scene to start with (default: waterfall)")
    p.add_argument("--fps", type=float, default=DEFAULT_FPS,
                   help=f"frames per second (default {DEFAULT_FPS}: a {LOOP // DEFAULT_FPS}s loop)")
    p.add_argument("--cycle", type=float, metavar="SECONDS",
                   help="automatically move to the next scene every SECONDS")
    p.add_argument("--sound", action="store_true",
                   help="start with ambient sound on (or press s at any time)")
    p.add_argument("--volume", type=int, default=70, metavar="0-100",
                   help="sound volume (default 70)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--truecolor", action="store_true", help="force 24-bit colour")
    g.add_argument("--256", dest="colors256", action="store_true", help="force 256-colour mode")
    args = p.parse_args(argv)
    if args.fps <= 0:
        p.error("--fps must be positive")
    if not 0 <= args.volume <= 100:
        p.error("--volume must be between 0 and 100")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        p.error("atmos needs an interactive terminal")
    return run(args)
