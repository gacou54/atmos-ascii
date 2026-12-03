# atmos

Looping ASCII ambiences for your terminal. Start it, leave it in a corner, relax.

Scenes (each is a seamless loop: 4 seconds, or longer where something drifts slowly):

1. **waterfall**: a fall spilling from a mossy knoll into a little river, rolling hills and
   snowy mountains behind, a slowly drifting aurora, a ruined watchtower whose window is still lit
2. **campfire**: your fire on a grassy ledge high on a hillside, a kettle on a tripod, your
   bedroll and backpack; below, a misty valley with a moonlit lake and mountains at blue hour
3. **river**: a timber-framed inn on the far bank, a lantern by the water,
   will-o'-wisps drifting over the moonlit river
4. **sunset**: a castle on a sea cliff, the sun on the waves, flocks of birds passing in V
5. **milkyway**: the milky way over a still lake ringed by mountains, glowing mushrooms,
   the occasional shooting star
6. **meadow**: a goat shepherd leaning on his crook in a high alpine meadow, gusts of
   wind rolling across the long grass, the goats grazing, a kid hopping about

## Run

```sh
python3 -m atmos               # starts with the waterfall
python3 -m atmos campfire      # pick a scene
python3 -m atmos --cycle 120   # move to the next scene every 2 minutes
python3 -m atmos --sound       # with ambient sound
```

Or install it as an `atmos` command:

```sh
uv tool install .     # or: pipx install .
atmos milkyway
```

No dependencies, just Python 3.8+ and a terminal (Linux / macOS).

## As a progress bar

Wrap a loop like you would with tqdm: a scene plays on the terminal, the last lines your
program printed show below it, and the bar sits at the bottom.

```python
from atmos import progress, prange

for batch in progress(batches, desc="train", scene="campfire"):
    loss = step(batch)
    print(f"loss {loss:.3f}")          # shows in the strip under the scene

with progress(total=size, desc="download", unit="B") as bar:   # or update by hand
    for chunk in stream:
        bar.update(len(chunk))
        bar.set_postfix(file=name)

for epoch in prange(10, desc="epochs"):                         # nested bars stack
    for batch in progress(loader, desc="batches", leave=False):
        ...
```

- Options: `total`, `desc`, `unit`, `leave` (print the final line, default on),
  `scene` (default: a random one), `fps`, `log_lines` (height of the output strip, default 4,
  0 for none), `truecolor`. Methods: `update(n)`, `set_description()`, `set_postfix()`, `close()`.
- Everything written to the terminal (print, logging, warnings, subprocesses) is captured while
  the scene is up and printed for real when the bar closes, followed by the bar's final line:
  `train: 100%|██████████| 500/500 [02:13<00:00, 3.74it/s]`. Output redirected to a file
  is left alone.
- An exception or Ctrl-C restores the terminal before the traceback is shown.
- Without a terminal (piped, in a notebook, in CI) nothing is drawn; only the final line is
  printed to stderr.
- The scene is fixed while the bar runs; keys are not read, so your code keeps stdin.

## Keys

| key                    | action           |
|------------------------|------------------|
| `→` `n` `space`        | next scene       |
| `←` `p`                | previous scene   |
| `1` … `6`              | jump to a scene  |
| `s`                    | sound on / off   |
| `q` `Esc` `Ctrl-C`     | quit             |

## Options

- `--fps N`: animation speed (default 8, so a 32-frame loop lasts 4 s)
- `--cycle SECONDS`: auto-advance through the scenes
- `--sound`: start with ambient sound on (otherwise press `s` whenever you like)
- `--volume 0-100`: sound volume (default 70)
- `--truecolor` / `--256`: force the colour mode (by default, 24-bit colour is used
  when `$COLORTERM` says the terminal supports it, otherwise 256 colours)

The scenes are generated to fit your terminal, and they are rebuilt when you resize it.

## Sound

Sound is optional and off by default. The terminal can't play audio itself, so atmos
streams it to your system's audio through the first player it finds: `pw-play`
(PipeWire), `paplay` (PulseAudio), `aplay` (ALSA), `play` (SoX) or `ffplay`.

Each scene has its own ambience: rushing water, a crackling fire in a breeze with a distant owl,
a babbling river, waves on the shore, crickets and a night breeze, wind in the grass with
goat bells and a skylark. They are synthesised
in Python (no audio files, no dependencies) the first time sound is turned on, cached in
`~/.cache/atmos/`, and crossfade when you switch scenes.

Over SSH the sound plays on the remote machine, not yours.

## Project layout

```
atmos/
  cli.py          the terminal loop: keys, resizing, frame timing, options
  bar.py          the progress bar: a scene above, captured output and bars below
  render.py       canvas -> ANSI escape sequences, sending only the cells that change
  canvas.py       the character / colour grid scenes draw on
  paint.py        painterly helpers: glows, ridges, layers, trees, stars, reflections
  dsp.py          sound building blocks: noise colours, filters, textures
  sound.py        synthesis into seamless loops, disk cache, streaming to the player
  util.py         noise, colour blending, LOOP
  scenes/
    base.py       the Scene base class
    waterfall.py  campfire.py  river.py  sunset.py  milkyway.py
```

Each scene module holds one `Scene` subclass with everything about that scene:
`build()` paints the static picture once per terminal size, `animate(cv, t)` draws
frame `t` of the loop on a copy of it, the optional `overlay(n)` adds events that
don't repeat every loop (shooting stars, passing flocks), and `ambience(n, rng)` is
its sound recipe. To add a scene, create a module in `atmos/scenes/` and list its
class in `SCENES` in `atmos/scenes/__init__.py`.
