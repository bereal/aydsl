"""Encode a Pro Tracker 3 module from scheduled AY voices."""

from math import gcd
from pathlib import Path
import struct

from ._score import assign_channels, cycle_events, tick_grid
from .model import Pattern, Song, _SQUARE, integer, stack


_ROWS_PER_PATTERN = 64
_MAX_POSITIONS = 255
_REST = b"\xc0"
_HOLD = b"\xd0"


def _encode_sample(instrument):
    data = bytearray([instrument.loop, len(instrument.steps)])
    for frame in instrument.steps:
        noise = 0 if frame.noise is None else frame.noise << 1
        mixer = (0x80 if frame.noise is None else 0) | (0 if frame.tone else 0x10)
        data += struct.pack("<BBh", noise | 1, mixer | frame.volume, frame.period_offset)
    return data


def _cycle_patterns(events, channels, cycle_ticks, delay, instruments):
    # Cycle boundaries are replayable entry points, including a nonzero loop point.
    streams = [{0: _REST} for _ in range(3)]
    for event, channel in zip(events, channels):
        commands = streams[channel]
        if event.sample not in instruments:
            if len(instruments) == 31:
                raise ValueError("PT3 supports at most 31 instruments")
            instruments[event.sample] = len(instruments) + 1
        commands[event.start // delay] = bytes([
            0xF0, instruments[event.sample] * 2, 0xC0 + event.volume, 0x50 + event.pitch,
        ])
        if event.end < cycle_ticks:
            commands[event.end // delay] = _REST

    rows = cycle_ticks // delay
    for first in range(0, rows, _ROWS_PER_PATTERN):
        last = min(first + _ROWS_PER_PATTERN, rows)
        yield tuple(
            b"\xb1\x01" + b"".join(commands.get(row, _HOLD) for row in range(first, last)) + b"\0"
            for commands in streams
        )


def _module(patterns, order, instruments, delay, loop_position, title, author):
    pattern_table = 202 + len(order)
    body_offset = pattern_table + len(patterns) * 6
    body = bytearray()
    samples = [0]
    for instrument in instruments or (_SQUARE,):
        samples.append(body_offset + len(body))
        body.extend(_encode_sample(instrument))
    ornament = body_offset + len(body)
    body += b"\x00\x01\x00"

    pointers = []
    streams = {}
    for pattern in patterns:
        for stream in pattern:
            if stream not in streams:
                streams[stream] = body_offset + len(body)
                body += stream
            pointers.append(streams[stream])
    if body_offset + len(body) > 65536:
        raise ValueError("module exceeds the PT3 16-bit offset space")

    name = title.encode("ascii", "replace")[:32].ljust(32)
    byline = author.encode("ascii", "replace")[:32].ljust(32)
    header = (
        b"ProTracker 3.6 compilation of " + name + b" by " + byline + b" "
        + bytes([2, delay, len(order), loop_position])
        + struct.pack("<H", pattern_table)
        + struct.pack("<32H", *samples, *([0] * (32 - len(samples))))
        + struct.pack("<16H", ornament, *([0] * 15))
    )
    return (header + bytes(index * 3 for index in order) + b"\xff"
            + struct.pack(f"<{len(pointers)}H", *pointers) + body)


def compile_pt3(song: Pattern | Song, *, bpm=125, cycles: int = 1, loop_cycle: int = 0,
                beats_per_cycle=4, tick_hz=50, title: str = "Untitled", author: str = "") -> bytes:
    """Compile a song, with a zero-based loop cycle and exact interrupt timing."""
    integer("cycles", cycles, 1, _MAX_POSITIONS)
    integer("loop cycle", loop_cycle, 0, cycles - 1)
    song = stack(song)
    _, cycle_ticks = tick_grid(bpm, beats_per_cycle, tick_hz)
    if cycle_ticks * cycles > _MAX_POSITIONS * _ROWS_PER_PATTERN * 255:
        raise ValueError("song exceeds the PT3 order list capacity")

    events = [cycle_events(song, cycle, cycle_ticks) for cycle in range(cycles)]
    delay = cycle_ticks
    for notes in events:
        for event in notes:
            delay = gcd(delay, event.start, event.end)
    delay = next(divisor for divisor in range(min(delay, 255), 0, -1) if delay % divisor == 0)
    positions_per_cycle = (cycle_ticks // delay + _ROWS_PER_PATTERN - 1) // _ROWS_PER_PATTERN
    if cycles * positions_per_cycle > _MAX_POSITIONS:
        raise ValueError("song exceeds the 255-position PT3 order list")

    instruments = {}
    patterns = {}
    order = []
    for cycle, notes in enumerate(events):
        channels = assign_channels(notes, cycle, cycle_ticks)
        for pattern in _cycle_patterns(notes, channels, cycle_ticks, delay, instruments):
            index = patterns.setdefault(pattern, len(patterns))
            if index >= 85:
                raise ValueError("PT3 supports at most 85 distinct patterns")
            order.append(index)

    return _module(patterns, order, instruments, delay, loop_cycle * positions_per_cycle,
                   title, author)


def export_pt3(song: Pattern | Song, path: str | Path, *, bpm=125, cycles: int = 1,
               loop_cycle: int = 0, beats_per_cycle=4, tick_hz=50,
               title: str | None = None, author: str = "") -> Path:
    """Write the compiled PT3 module and return its path."""
    path = Path(path)
    module = compile_pt3(song, bpm=bpm, cycles=cycles, loop_cycle=loop_cycle,
                         beats_per_cycle=beats_per_cycle, tick_hz=tick_hz,
                         title=path.stem if title is None else title, author=author)
    path.write_bytes(module)
    return path
