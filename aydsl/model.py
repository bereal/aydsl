"""Immutable instruments and patterns for the Python DSL."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from .notation import Sequence, parse, sound_names


def integer(name, value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer in {minimum}–{maximum}")
    return value


@dataclass(frozen=True)
class Step:
    volume: int
    tone: bool = True
    noise: int | None = None
    period_offset: int = 0

    def __post_init__(self):
        integer("step volume", self.volume, 0, 15)
        if type(self.tone) is not bool:
            raise ValueError("tone must be a bool")
        if self.noise is not None:
            integer("noise period", self.noise, 0, 31)
        integer("period offset", self.period_offset, -32768, 32767)


@dataclass(frozen=True)
class Sample:
    name: str
    loop: int
    steps: tuple[Step, ...]

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("a sample needs a name")
        # The Z80 player multiplies the step index by four in an 8-bit register.
        integer("sample length", len(self.steps), 1, 64)
        integer("sample loop", self.loop, 0, len(self.steps) - 1)
        if not all(isinstance(frame, Step) for frame in self.steps):
            raise TypeError("sample steps must be created with step()")


def step(*, volume: int, tone: bool = True, noise: int | None = None,
         period_offset: int = 0) -> Step:
    return Step(volume, tone, noise, period_offset)


def sample(name: str, *, steps: Iterable[Step], loop: int = 0) -> Sample:
    return Sample(name, loop, tuple(steps))


_SQUARE = sample("square", steps=[step(volume=15)])


@dataclass(frozen=True)
class Pattern:
    _sequence: Sequence
    _sample: Sample = _SQUARE
    _volume: int = 15
    _channel: int | None = None
    _sounds: tuple[tuple[str, Sample], ...] = ()

    def sound(self, instrument: Sample | Mapping[str, Sample]) -> "Pattern":
        """Set the default sample or bind the !names in this pattern."""
        if isinstance(instrument, Sample):
            return replace(self, _sample=instrument)
        if not isinstance(instrument, Mapping):
            raise TypeError("sound() expects a sample() or a mapping of names to samples")
        sounds = []
        for name in dict.fromkeys(sound_names(self._sequence)):
            if name not in instrument:
                raise ValueError(f"unknown sound !{name}")
            value = instrument[name]
            if not isinstance(value, Sample):
                raise TypeError(f"sound !{name} must be a sample()")
            sounds.append((name, value))
        return replace(self, _sounds=tuple(sounds))

    def volume(self, value: int) -> "Pattern":
        return replace(self, _volume=integer("note volume", value, 0, 15))

    def channel(self, name: str) -> "Pattern":
        if not isinstance(name, str) or name.upper() not in ("A", "B", "C"):
            raise ValueError("channel must be A, B or C")
        return replace(self, _channel="ABC".index(name.upper()))


@dataclass(frozen=True)
class Song:
    _patterns: tuple[Pattern, ...]


def note(source: str) -> Pattern:
    """Parse mini-notation into a pattern."""
    return Pattern(parse(source))


def stack(*parts: Pattern | Song) -> Song:
    """Overlay patterns on the same cycle."""
    patterns = []
    for part in parts:
        if isinstance(part, Song):
            patterns.extend(part._patterns)
        elif isinstance(part, Pattern):
            patterns.append(part)
        else:
            raise TypeError("stack() expects note() or stack() values")
    if not patterns:
        raise ValueError("stack() needs at least one pattern")
    return Song(tuple(patterns))
