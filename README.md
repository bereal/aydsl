# aydsl

A small Python DSL for composing music for the AY-3-8910. Export Pro Tracker 3
modules for the ZX Spectrum 128K, or render the same score to WAV or MP3.

The DSL is inspired by Strudel, especially its rhythmic mini-notation. Strudel
is a JavaScript implementation of TidalCycles (also called Tidal), a live-coding
pattern language originally implemented in Haskell.
[Strudel documentation](https://strudel.cc/workshop/getting-started/) ·
[TidalCycles](https://tidalcycles.org/)

## Quick start

Requires Python 3.14. PT3 and WAV export use the Python standard library.
MP3 export also requires an FFmpeg build with the `libmp3lame` encoder on your
`PATH`. [FFmpeg encoder documentation](https://ffmpeg.org/ffmpeg-codecs.html#libmp3lame)

```sh
python -m pip install .
python main.py --play
python main.py track.pt3
python main.py track.wav
python main.py track.mp3
```

[main.py](main.py) contains a complete arrangement for bass, organ, and kick.
You can run it directly from the repository root.

```python
from aydsl import export_mp3, export_pt3, export_wav, note, sample, stack, step

pluck = sample("pluck", loop=2, steps=[
    step(volume=15, period_offset=-4),
    step(volume=10),
    step(volume=6),
])
hat = sample("hat", loop=1, steps=[
    step(volume=12, tone=False, noise=3),
    step(volume=0, tone=False),
])

song = stack(
    note("<[[c4:12,e4,g4] ~] [[d4,f4,a4] ~]>").sound(pluck),
    note("~ ~ c4 c4").sound(hat),
)
export_pt3(song, "track.pt3", bpm=125, cycles=4, loop_cycle=1)
export_wav(song, "track.wav", bpm=125, cycles=4)
export_mp3(song, "track.mp3", bpm=125, cycles=4)
```

## Rhythm and channels

| Notation | Meaning |
| --- | --- |
| `d2`, `f#4`, `bb3` | Notes from C1 through B8. Unicode ♯ and ♭ also work. |
| `~` | A rest. |
| `c4 [d4 e4]` | C4 takes half a cycle. D4 and E4 take a quarter each. Groups can nest. |
| `c4 (!organ d4 e4) f4` | Parentheses keep sound changes local and preserve the rhythm. Each note takes a quarter cycle. |
| `<c4 [d4 e4]>` | Alternate across cycles. C4 fills the first cycle, then D4 and E4 split the next. A nested alternation advances each time its outer branch is selected. |
| `[c4,e4,g4]` | Three notes at once. Each comma-separated branch fills the group and can contain its own sequence, as in `[c4 d4,e4]`. |
| `c4:10` | The volume of this note. `.volume(10)` sets the default for a part. Values range from 0 to 15, with 0 treated as a rest. |

`stack()` layers parts over the same cycle. The exporter assigns up to three
simultaneous notes to AY channels and keeps each note on its assigned channel
until it ends. Use `.channel("B")` to pin a part to A, B, or C. Export errors
report the one-based cycle number and the fractional position within that
cycle.

## Instruments

`aydsl.samples` provides 55 AY instrument and sound-effect presets for
`.sound()`. Import them as attributes or use `samples.PRESETS[name]` for lookup
by name. They work with PT3, WAV, MP3, and `play()`.

```python
from aydsl import export_pt3, note, samples, stack

song = stack(
    note("c2 ~ g2 c2").sound(samples.picked_bass),
    note("[e4 g4] ~ [d4 c4] ~").sound(samples.marimba),
    note("c3 ~ c3 ~").sound(samples.kick),
)
export_pt3(song, "preset-demo.pt3")
```

Use `!name` to switch instruments without taking up a beat. Pass a mapping to
`.sound()` to resolve the names. Only instruments that play count toward the
PT3 limit of 31.

```python
phrase = note("!piano c3 d3 !organ c4 e4").sound(samples.PRESETS)
kit = {"k": samples.kick, "s": samples.snare}
beat = note("!k c3 c3 !s c3 ~").sound(kit)
```

The sound stays active until the next switch in the same sequence. Groups
inherit it, and each comma-separated branch starts with the inherited sound.
In `!piano c3 [!organ d3,e3] f3`, only D3 uses the organ. Notes before the
first switch use the default square wave. Chain `.sound(samples.harp)` to
change that default while keeping the named sounds.

Parentheses can nest. Each closing `)` restores the sound active at the
matching `(`. Both phrases below play piano, organ, organ, piano.

```python
# Four equal notes
note("(!piano c3 (!organ c4 d4) d3)").sound(samples.PRESETS)
# The two organ notes share the middle third of the cycle
note("!piano c3 [!organ c4 d4] d3").sound(samples.PRESETS)
```

`samples.CATEGORIES` maps each category name to a tuple of instruments that
you can pass to `.sound()`. Use `list(samples.CATEGORIES)` to see the category
names, or turn a category into a list of presets you can filter or reorder.

```python
from aydsl import samples

drums = list(samples.CATEGORIES["drums"])
drum_names = [preset.name for preset in drums]
```

| Category | Presets |
| --- | --- |
| `bass` | `sub_bass`, `picked_bass`, `fretless_bass`, `acid_bass`, `pulse_bass`, `muted_bass` |
| `keys` | `piano`, `electric_piano`, `organ`, `reed_organ`, `harpsichord` |
| `strings` | `acoustic_guitar`, `electric_guitar`, `harp`, `pizzicato`, `strings` |
| `winds` | `flute`, `clarinet`, `trumpet`, `scoop_brass` |
| `synths` | `synth_lead`, `synth_pad`, `gated_lead`, `glass_pad` |
| `tuned_percussion` | `marimba`, `celesta`, `bell`, `woodblock` |
| `drums` | `kick`, `deep_kick`, `click_kick`, `snare`, `tight_snare`, `brush_snare`, `dark_snare`, `tom`, `low_tom`, `high_tom` |
| `drums` | `closed_hat`, `open_hat`, `pedal_hat`, `crash`, `ride` |
| `drums` | `clap`, `shaker`, `rimshot`, `tambourine`, `cowbell`, `conga`, `clave` |
| `effects` | `dub_siren`, `arcade_jump`, `laser_drop`, `echo_ping`, `air_vent` |

Start with C3 for the kicks, snares, toms, and `rimshot`, C4 for `conga`,
C5 for `cowbell`, and C6 for `ride` and `clave`, then transpose to taste.
The noise-only hits can use any note. Most noisy presets share a noise period
so they can layer within the three-channel limit. `dark_snare` and `air_vent`
change the noise period during the hit, so place them in gaps between other
noisy parts. A single PT3 module supports up to 31 instruments, counting presets
and custom instruments.

`echo_ping` starts its repeat 20 ticks into a held note.

### Custom instruments

`sample(name, steps=[...], loop=0)` accepts 1 to 64 steps. Each step lasts
one player tick. Each note starts at the first step. After the last step, the
player goes back to the zero-based `loop` index. For a short drum hit, loop the
final step at volume 0.

Each `step()` has a `volume` of 0–15, a `tone` flag that defaults to
`True`, a `noise` period of 0–31 (or `None` to disable noise), and a signed
`period_offset` of −32768 to 32767. PT3 combines step and note volumes using
its volume table. A part without `.sound()` uses a square wave with a
constant instrument volume.

The AY shares one noise generator across all three channels. If two active
steps ask for different noise periods, export fails even if one of those steps
has zero volume. Use sample steps to shape an instrument's volume over time.
Hardware envelopes are outside the current DSL.

## Playback

```python
from aydsl import note, play

play(note("c4 [e4 g4] ~ c5"), bpm=125, cycles=2)
```

`play()` takes the same timing and sample-rate options as `export_wav()`.
It plays through the system's default audio output, waits for playback to
finish, and removes its temporary WAV. It uses `afplay` on macOS, `winsound`
on Windows, and `aplay` on Linux when available. `ffplay` on `PATH` serves
as a fallback on macOS and Linux.
[Python winsound documentation](https://docs.python.org/3/library/winsound.html) ·
[FFplay documentation](https://ffmpeg.org/ffplay.html)

## Export

All exporters take `bpm`, `cycles`, `beats_per_cycle`, and `tick_hz`.
The defaults are 125 BPM, one cycle, four beats per cycle, and 50 player ticks
per second. At these settings, a cycle lasts 96 ticks. Note and rest boundaries
must land on whole ticks. Tempo and tick rate also accept exact fractions,
such as `Fraction(250, 3)` for BPM.

- `export_pt3(song, path, ...)` writes a module and returns its path.
  `compile_pt3(song, ...)` returns the module bytes. Use `loop_cycle` to set the
  zero-based cycle at which playback resumes, with a default of 0. You can
  set `title` and `author`. The module uses PT3 tuning table 2 and supports up
  to 31 instruments, 85 distinct patterns, and 255 positions in the order list.
  [PT3 anatomy](https://hed0rah.github.io/audio_files_anatomy/pt3-anatomy.html) ·
  [PT3 format specification](https://github.com/Volutar/pt3player/blob/main/PTDOC3.7-en.txt)
- `export_wav(song, path, ...)` renders the requested cycles once as mono
  16-bit PCM and returns the output path. The default `sample_rate` is 44100
  Hz, with integer rates from 8000 to 192000 Hz supported. The software
  renderer simulates the AY tone generators, shared noise,
  and mixer at the ZX Spectrum 128K clock.
  [AY-3-8910 data manual](https://pub.intvprime.com/ba4ef/ie/Programming/AY-3-8910-8912-Programmable-Sound-Generator-Data-Manual.pdf) ·
  [Ayumi](https://github.com/true-grue/ayumi)
- `export_mp3(song, path, ...)` encodes that same mono render with FFmpeg
  and returns the output path. It defaults to 44100 Hz and accepts 8000,
  11025, 12000, 16000, 22050, 24000, 32000, 44100, or 48000 Hz.

## Tests

```sh
python -m unittest discover -s tests -v
```

For integration tests, build `pt3player.c` from the independent
[Volutar player](https://github.com/Volutar/pt3player) as a shared library and
set `PT3PLAYER_LIBRARY` to its path. On macOS, run
`cc -dynamiclib -o /tmp/libpt3.dylib pt3player.c` from the player's source
directory. Then run the tests from the aydsl directory.

```sh
PT3PLAYER_LIBRARY=/tmp/libpt3.dylib python -m unittest discover -s tests -v
```

The integration tests check the AY registers on each tick, including instrument
changes, pattern boundaries, and the return to the loop point.

## License

Released under the [MIT License](LICENSE).
