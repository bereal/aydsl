"""Lay out notes and allocate the three AY channels on a shared tick grid."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations

from .model import Sample
from .notation import spans


@dataclass(frozen=True)
class Event:
    start: int
    end: int
    pitch: int
    volume: int
    sample: Sample
    channel: int | None


def _positive_fraction(name, value):
    try:
        fraction = Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"{name} must be a positive number") from None
    if fraction <= 0:
        raise ValueError(f"{name} must be a positive number")
    return fraction


def cycle_events(song, cycle, cycle_ticks):
    events = []
    for part in song._patterns:
        sounds = dict(part._sounds)
        sounds[None] = part._sample
        for span in spans(part._sequence, cycle):
            if span.atom.sound not in sounds:
                raise ValueError(f"bind !{span.atom.sound} with .sound(mapping)")
            for position in (span.start, span.end):
                tick = position * cycle_ticks
                if tick.denominator != 1:
                    raise ValueError(
                        f"cycle {cycle + 1}, position {position} lies off the tick grid "
                        f"(tick {tick}); adjust the tempo or subdivision"
                    )
            volume = part._volume if span.atom.volume is None else span.atom.volume
            if span.atom.pitch is not None and volume:
                events.append(Event(int(span.start * cycle_ticks), int(span.end * cycle_ticks),
                                    span.atom.pitch, volume, sounds[span.atom.sound], part._channel))
    return sorted(events, key=lambda event: event.start)


def _location(cycle, tick, cycle_ticks):
    return f"cycle {cycle + 1}, position {Fraction(tick, cycle_ticks)} (tick {tick})"


def assign_channels(events, cycle, cycle_ticks):
    # At any onset there are at most six ways of assigning the active notes.
    # Retain those alternatives so a future pinned note can use its channel
    # without cutting a sustained note that started earlier.
    empty = (None, None, None)
    states = {empty: empty}
    history = []
    first = 0
    while first < len(events):
        tick = events[first].start
        last = first + 1
        while last < len(events) and events[last].start == tick:
            last += 1
        incoming = range(first, last)
        next_states = {}
        for previous in states:
            active = [index if index is not None and events[index].end > tick else None
                      for index in previous]
            free = [channel for channel, index in enumerate(active) if index is None]
            if len(incoming) > len(free):
                location = _location(cycle, tick, cycle_ticks)
                raise ValueError(f"{location}: {3 - len(free) + len(incoming)} voices require "
                                 "more than the three AY channels")
            for channels in permutations(free, len(incoming)):
                if any(events[index].channel not in (None, channel)
                       for index, channel in zip(incoming, channels)):
                    continue
                assignment = active.copy()
                for index, channel in zip(incoming, channels):
                    assignment[channel] = index
                next_states.setdefault(tuple(assignment), previous)
        if not next_states:
            location = _location(cycle, tick, cycle_ticks)
            raise ValueError(f"{location}: channel assignments conflict")
        history.append((incoming, next_states))
        states = next_states
        first = last

    assignment = [0] * len(events)
    state = next(iter(states))
    for incoming, transitions in reversed(history):
        for index in incoming:
            assignment[index] = state.index(index)
        state = transitions[state]
    _check_noise(events, cycle, cycle_ticks)
    return assignment


def _check_noise(events, cycle, cycle_ticks):
    periods = {}
    for event in events:
        if all(frame.noise is None for frame in event.sample.steps):
            continue
        for tick in range(event.start, event.end):
            period = sample_step(event.sample, tick - event.start).noise
            if period is not None:
                previous = periods.setdefault(tick, period)
                if previous != period:
                    location = _location(cycle, tick, cycle_ticks)
                    raise ValueError(f"{location}: the shared AY noise generator cannot use "
                                     f"periods {previous} and {period} together")


def sample_step(instrument, elapsed):
    length = len(instrument.steps)
    if elapsed >= length:
        elapsed = instrument.loop + (elapsed - length) % (length - instrument.loop)
    return instrument.steps[elapsed]


def tick_grid(bpm, beats_per_cycle, tick_hz):
    tick_rate = _positive_fraction("tick rate", tick_hz)
    duration = (60 * tick_rate * _positive_fraction("beats per cycle", beats_per_cycle)
                / _positive_fraction("BPM", bpm))
    if duration.denominator != 1:
        raise ValueError(f"a cycle lasts {duration} ticks and must fit the tick grid exactly")
    return tick_rate, duration.numerator
