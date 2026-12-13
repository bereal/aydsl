"""Ready-to-play AY instruments for Pattern.sound()."""

from itertools import chain, repeat
from types import MappingProxyType

from .model import sample, step


def _one_shot(name, *frames):
    return sample(name, steps=(*frames, step(volume=0)), loop=len(frames))


def _envelope(name, volumes, *, offsets=(), sustain=0):
    frames = tuple(
        step(volume=volume, period_offset=offset)
        for volume, offset in zip(volumes, chain(offsets, repeat(0)))
    )
    if sustain:
        return sample(name, steps=frames, loop=len(frames) - sustain)
    return _one_shot(name, *frames)


def _noise(volume, *, tone=False, period_offset=0):
    # Most kit presets use this period so they can share the AY's noise generator.
    return step(volume=volume, tone=tone, noise=4, period_offset=period_offset)


# Basses
sub_bass = _envelope("sub_bass", (12, 14, 14, 13), sustain=1)
picked_bass = _envelope(
    "picked_bass", (15, 13, 11, 10, 9, 8, 8, 7), offsets=(-8, -3), sustain=1,
)
fretless_bass = _envelope(
    "fretless_bass", (8, 11, 13, 13, 12, 11, 11, 10, 10, 10),
    offsets=(45, 28, 12, 4, 0, -2, -3, -1, 1, 2), sustain=6,
)
acid_bass = _envelope(
    "acid_bass", (15, 14, 12, 10, 13, 10, 8, 7, 7, 6),
    offsets=(-10, 24, -6, 14, -3, 5), sustain=2,
)
pulse_bass = _envelope("pulse_bass", (15, 13, 12, 11, 10, 9, 8, 9, 10, 11), sustain=8)
muted_bass = _envelope("muted_bass", (15, 12, 9, 6, 4, 2, 1), offsets=(-8, 6, 3))

# Keys
piano = _envelope(
    "piano", (15, 14, 13, 12, 11, 11, 10, 10, 9, 9, 8, 8, 7, 7, 6, 6, 5, 5, 4, 4, 3, 2, 1),
    offsets=(-3, -1),
)
electric_piano = _envelope(
    "electric_piano", (12, 14, 13, 12, 11, 10, 10, 9, 8, 9, 9, 8, 7, 8, 8, 7, 6, 5, 4, 3, 2, 1),
    offsets=(0, 0, 1, 2, 1, 0, -1, -2, -1, 0, 1, 2, 1, 0, -1, -2),
)
organ = _envelope("organ", (7, 11, 13, 13, 12), sustain=1)
reed_organ = _envelope(
    "reed_organ", (5, 8, 10, 12, 13, 12, 12, 11, 12, 12),
    offsets=(5, 3, 1, 0, 1, 2, 1, 0, -1, 0), sustain=6,
)
harpsichord = _envelope(
    "harpsichord", (15, 11, 13, 10, 10, 9, 8, 8, 7, 6, 5, 4, 3, 2, 1), offsets=(-8, 4, -2),
)

# Strings and plucks
acoustic_guitar = _envelope(
    "acoustic_guitar", (15, 12, 13, 11, 10, 9, 9, 8, 8, 7, 6, 5, 4, 3, 2, 1),
    offsets=(-6, 4, -2, 1),
)
electric_guitar = _envelope(
    "electric_guitar", (15, 14, 13, 13, 12, 12, 11, 11, 10, 10, 11, 11),
    offsets=(-7, -3, 0, 0, 1, 2, 1, 0, -1, -2, -1, 0), sustain=8,
)
harp = _envelope(
    "harp", (13, 15, 12, 11, 11, 10, 10, 9, 9, 8, 8, 7, 7, 6, 6, 5, 5, 4, 3, 2, 1),
    offsets=(4, 0, -1),
)
pizzicato = _envelope("pizzicato", (14, 12, 10, 8, 7, 5, 3, 1), offsets=(10, 3))
strings = _envelope(
    "strings", (3, 6, 8, 9, 10, 11, 12, 12, 11, 11, 11, 12),
    offsets=(3, 2, 1, 0, 0, 1, 2, 2, 1, 0, -1, -1), sustain=8,
)

# Winds and synths
flute = _envelope(
    "flute", (5, 8, 11, 12, 11, 11, 11, 10, 10, 11, 11),
    offsets=(9, 5, 2, 0, -1, -2, -1, 0, 1, 2, 1), sustain=8,
)
clarinet = _envelope(
    "clarinet", (7, 10, 12, 12, 11, 11, 12), offsets=(3, 1, 0, 1, 0, -1, 0), sustain=4,
)
trumpet = _envelope(
    "trumpet", (9, 14, 15, 14, 13, 13, 12, 13, 14, 13),
    offsets=(26, 10, 1, 0, -2, -3, -1, 1, 2, 1), sustain=7,
)
scoop_brass = _envelope(
    "scoop_brass", (8, 11, 13, 15, 14, 14, 13, 13, 12, 13, 13),
    offsets=(105, 61, 29, 9, 0, -1, -2, -1, 0, 1, 0), sustain=7,
)
synth_lead = _envelope(
    "synth_lead", (15, 14, 14, 13, 13, 12, 12, 13, 13),
    offsets=(-10, -5, 0, 2, 4, 2, 0, -3, -2), sustain=7,
)
synth_pad = _envelope(
    "synth_pad", (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 11, 10, 10, 9, 9, 10),
    offsets=(0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 2, 1, 0, -1, -2, -1), sustain=8,
)
gated_lead = _envelope(
    "gated_lead", (15, 14, 13, 12, 10, 7, 3, 0, 0, 0, 6, 11), offsets=(-4, -2), sustain=12,
)
glass_pad = _envelope(
    "glass_pad",
    (2, 4, 6, 8, 10, 12, 13, 14, 15, 15, 15, 14, 14, 13, 13, 12)
    + (12,) * 8 + (11,) * 8 + (9,) * 8 + (8,) * 8 + (9,) * 8 + (10,) * 8,
    offsets=(3, 3, 2, 2, 1, 1, 0, 0, -1, -1, -2, -2, -1, -1, 0, 0) * 4,
    sustain=32,
)

# Tuned percussion
marimba = _envelope("marimba", (15, 13, 10, 8, 7, 6, 4, 3, 2, 1), offsets=(8, 2))
celesta = _envelope(
    "celesta", (14, 12, 12, 10, 9, 8, 8, 7, 7, 6, 6, 5, 4, 3, 2, 1), offsets=(-4, 0, 1),
)
bell = _envelope(
    "bell", (15, 13, 11, 12, 11, 10, 9, 9, 8, 8, 7, 7, 6, 6, 6, 5, 5, 4, 4, 3, 3, 2, 2, 1),
    offsets=(-9, 8, -4, 2, 0, -1),
)
woodblock = _envelope("woodblock", (15, 9, 5, 2), offsets=(0, 18, 24, 24))

# Drum kit. C3 is a starting point for the pitched hits.
kick = _envelope("kick", (15, 14, 12, 10, 8, 5, 3, 1), offsets=(0, 380, 520, 600, 640, 680, 700, 720))
snare = _one_shot(
    "snare", _noise(15), _noise(14, tone=True, period_offset=250),
    step(volume=10, period_offset=380), *map(_noise, (11, 8, 6, 4, 2)),
)
closed_hat = _one_shot("closed_hat", *map(_noise, (13, 8, 3)))
open_hat = _one_shot("open_hat", *map(_noise, (14, 13, 12, 11, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1)))
clap = _one_shot("clap", *map(_noise, (14, 5, 15, 7, 13, 11, 8, 6, 4, 2, 1)))
tom = _envelope("tom", (15, 13, 12, 11, 10, 9, 8, 6, 4, 3, 2, 1), offsets=(0, 85, 140, 180, 200))
shaker = _one_shot("shaker", *map(_noise, (6, 10, 13, 11, 9, 7, 5, 3, 2, 1)))
rimshot = _one_shot(
    "rimshot", _noise(15), step(volume=12, period_offset=22), step(volume=5, period_offset=38),
)
crash = _one_shot("crash", *map(_noise, (
    15, 15, 14, 14, 13, 13, 13, 12, 12, 12, 11, 11, 11, 10, 10, 10, 9, 9, 9, 8, 8,
    8, 7, 7, 7, 6, 6, 6, 5, 5, 5, 4, 4, 4, 3, 3, 3, 2, 2, 1, 1,
)))
deep_kick = _envelope(
    "deep_kick", (14, 15, 15, 14, 14, 13, 13, 12, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1),
    offsets=(80, 350, 551, 630, 686, 713, 738) + (744,) * 13,
)
click_kick = _one_shot(
    "click_kick", _noise(12), step(volume=15, period_offset=260), step(volume=13, period_offset=515),
    step(volume=9, period_offset=630), step(volume=5, period_offset=660), step(volume=2, period_offset=660),
)
tight_snare = _one_shot(
    "tight_snare", _noise(14, tone=True, period_offset=160), _noise(15),
    _noise(10, tone=True, period_offset=250), _noise(6), _noise(3),
)
brush_snare = _one_shot("brush_snare", *map(_noise, (
    7, 9, 10, 9, 11, 10, 9, 10, 8, 9, 7, 7, 6, 5, 4, 3, 2, 1,
)))
dark_snare = _one_shot(
    "dark_snare", step(volume=15, noise=9), step(volume=14, tone=False, noise=11),
    step(volume=10, tone=False, noise=14), step(volume=7, tone=False, noise=14),
    step(volume=4, tone=False, noise=12), step(volume=2, tone=False, noise=10),
)
low_tom = _envelope(
    "low_tom", (15, 14, 13, 12, 12, 11, 10, 9, 8, 7, 5, 4, 3, 2, 1),
    offsets=(150, 265, 380, 425, 446) + (455,) * 10,
)
high_tom = _envelope(
    "high_tom", (15, 13, 12, 10, 8, 6, 4, 2, 1), offsets=(-10, 6, 24, 43, 52, 52, 52, 52, 52),
)
pedal_hat = _one_shot("pedal_hat", *map(_noise, (10, 3)))
ride = _one_shot(
    "ride", step(volume=13, period_offset=-8), _noise(13, tone=True, period_offset=23),
    _noise(12), _noise(11, tone=True, period_offset=23),
    *map(_noise, (11, 10, 10, 9, 9, 8, 8, 7, 7, 6, 6, 5, 4, 4, 3, 3, 2, 2, 1, 1)),
)
tambourine = _one_shot("tambourine", *map(_noise, (8, 14, 11, 9, 12, 8, 6, 8, 5, 4, 2, 1)))
cowbell = _envelope(
    "cowbell", (15, 13, 12, 11, 11, 10, 9, 8, 7, 5, 3, 1),
    offsets=(0, 114, 0, 114, 0, 114, 0, 114, 60, 114, 114, 114),
)
conga = _one_shot(
    "conga", _noise(13, tone=True, period_offset=-6), step(volume=15, period_offset=30),
    step(volume=12, period_offset=50), step(volume=10, period_offset=61),
    step(volume=7, period_offset=67), step(volume=5, period_offset=67),
    step(volume=3, period_offset=67), step(volume=1, period_offset=67),
)
clave = _envelope("clave", (15, 6), offsets=(-8, 12))

# Sound effects
_SIREN_SWEEP = (160, 155, 141, 121, 95, 70, 45, 25, 10, 3, 0, 3, 10, 25, 45, 70, 95, 121, 141, 155)
dub_siren = _envelope(
    "dub_siren", (13,) * len(_SIREN_SWEEP), offsets=_SIREN_SWEEP, sustain=len(_SIREN_SWEEP),
)
arcade_jump = _envelope(
    "arcade_jump", (10, 12, 13, 14, 14, 14, 13, 13, 12, 11),
    offsets=(310, 260, 215, 173, 136, 104, 75, 49, 25, 0),
)
laser_drop = _one_shot(
    "laser_drop", step(volume=15, period_offset=-9), step(volume=14, period_offset=14),
    step(volume=13, period_offset=38), step(volume=12, period_offset=78),
    step(volume=10, period_offset=139), step(volume=8, period_offset=220),
    step(volume=6, period_offset=324), _noise(5), _noise(2),
)
echo_ping = _envelope(
    "echo_ping",
    (9, 15, 14, 13, 12, 11, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0, 0, 0)
    + (5, 11, 10, 9, 8, 7, 6, 6, 5, 4, 4, 3, 2, 2, 1, 0),
    offsets=(0,) * 20 + (1,) * 16, sustain=1,
)
air_vent = sample("air_vent", loop=39, steps=[
    step(volume=15, tone=False, noise=8),
    step(volume=9, tone=False, noise=12),
    *(
        step(volume=volume, tone=False, noise=31 - abs(9 - index) if volume else None)
        for index, volume in enumerate((0, 0, 2, 4, 6, 8, 11, 13, 14, 13, 12, 11, 10, 9, 8, 6, 4, 2, 0))
        for _ in range(2)
    ),
])

_CATALOG = (
    ("bass", (sub_bass, picked_bass, fretless_bass, acid_bass, pulse_bass, muted_bass)),
    ("keys", (piano, electric_piano, organ, reed_organ, harpsichord)),
    ("strings", (acoustic_guitar, electric_guitar, harp, pizzicato, strings)),
    ("winds", (flute, clarinet, trumpet, scoop_brass)),
    ("synths", (synth_lead, synth_pad, gated_lead)),
    ("tuned_percussion", (marimba, celesta, bell, woodblock)),
    ("drums", (kick, snare, closed_hat, open_hat, clap, tom, shaker, rimshot, crash)),
    ("effects", (dub_siren, arcade_jump, laser_drop)),
    # Append later releases here to keep the original PRESETS order.
    ("drums", (
        deep_kick, click_kick, tight_snare, brush_snare, low_tom, high_tom,
        pedal_hat, ride, tambourine, cowbell, conga, clave,
    )),
    ("synths", (glass_pad,)),
    ("drums", (dark_snare,)),
    ("effects", (echo_ping, air_vent)),
)

PRESETS = MappingProxyType({
    instrument.name: instrument for _, instruments in _CATALOG for instrument in instruments
})

_categories = {}
for _category, _instruments in _CATALOG:
    _categories[_category] = _categories.get(_category, ()) + _instruments
CATEGORIES = MappingProxyType(_categories)

__all__ = ["CATEGORIES", "PRESETS", *PRESETS]
