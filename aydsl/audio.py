"""Render scheduled AY notes to mono PCM and optionally encode MP3."""

from array import array
from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction
from math import expm1, pi
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

from ._score import assign_channels, cycle_events, sample_step, tick_grid
from .model import Pattern, Song, integer, stack


# PT3 3.6 tuning table 2, starting at C1.
_PERIODS = (
    0xD10, 0xC55, 0xBA4, 0xAFC, 0xA5F, 0x9CA, 0x93D, 0x8B8, 0x83B, 0x7C5, 0x755, 0x6EC,
    0x688, 0x62A, 0x5D2, 0x57E, 0x530, 0x4E5, 0x49E, 0x45C, 0x41D, 0x3E2, 0x3AB, 0x376,
    0x344, 0x315, 0x2E9, 0x2BF, 0x298, 0x272, 0x24F, 0x22E, 0x20F, 0x1F1, 0x1D5, 0x1BB,
    0x1A2, 0x18A, 0x174, 0x15F, 0x14C, 0x139, 0x127, 0x117, 0x107, 0x0F9, 0x0EB, 0x0DD,
    0x0D1, 0x0C5, 0x0BA, 0x0B0, 0x0A6, 0x09C, 0x094, 0x08B, 0x084, 0x07C, 0x075, 0x06E,
    0x068, 0x062, 0x05D, 0x058, 0x053, 0x04E, 0x04A, 0x046, 0x042, 0x03E, 0x03A, 0x037,
    0x034, 0x031, 0x02E, 0x02C, 0x029, 0x027, 0x025, 0x023, 0x021, 0x01F, 0x01D, 0x01B,
    0x01A, 0x018, 0x017, 0x016, 0x015, 0x013, 0x012, 0x011, 0x010, 0x00F, 0x00E, 0x00D,
)
# Relative AY-3-8910 DAC levels, rounded from the measurements used by Ayumi.
_AY_LEVELS = (
    0.0000, 0.0100, 0.0145, 0.0211, 0.0307, 0.0455, 0.0645, 0.1074,
    0.1266, 0.2050, 0.2922, 0.3728, 0.4925, 0.6353, 0.8056, 1.0000,
)
_CHIP_STEPS_PER_SECOND = 1_773_400 // 8
_MP3_SAMPLE_RATES = {8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000}


@dataclass(frozen=True)
class _Frame:
    periods: tuple[int, ...]
    noise: int
    mixer: int
    volumes: tuple[int, ...]


def _ay_frames(song: Song, cycles: int, cycle_ticks: int) -> Iterator[_Frame]:
    periods = [0, 0, 0]
    noise = 0
    for cycle in range(cycles):
        notes = cycle_events(song, cycle, cycle_ticks)
        channels = assign_channels(notes, cycle, cycle_ticks)
        incoming = iter(zip(notes, channels))
        next_note = next(incoming, None)
        active = [None] * 3

        for tick in range(cycle_ticks):
            while next_note is not None and next_note[0].start == tick:
                event, channel = next_note
                active[channel] = event
                next_note = next(incoming, None)

            mixer = 0
            volumes = [0, 0, 0]
            for channel, event in enumerate(active):
                if event is None or tick >= event.end:
                    continue
                step = sample_step(event.sample, tick - event.start)

                periods[channel] = (_PERIODS[event.pitch] + step.period_offset) & 0xFFF
                # PT3 3.5+ uses a rounded fixed-point product for the two volumes.
                gain = event.volume * 17 + (event.volume >= 8)
                volumes[channel] = (gain * step.volume + 128) >> 8
                if not step.tone:
                    mixer |= 1 << channel
                if step.noise is None:
                    mixer |= 8 << channel
                else:
                    noise = step.noise
            yield _Frame(tuple(periods), noise, mixer, tuple(volumes))


def _pcm_chunks(frames: Iterator[_Frame], sample_rate: int,
                tick_rate: Fraction) -> Iterator[bytes]:
    # The counters and noise LFSR keep running across notes and tracker rows.
    tone_counts = [0, 0, 0]
    tone_bits = 0
    noise_count = 0
    noise_lfsr = 1
    clock_left = sample_rate
    dc = 0.0
    dc_weight = -expm1(-2 * pi * 20 / sample_rate)
    scale = 0.9 * 32767 / 3
    samples_per_tick = sample_rate / tick_rate
    boundary = Fraction(0)
    cursor = 0

    for frame in frames:
        boundary += samples_per_tick
        end = round(boundary)
        samples = array("h")
        periods = tuple(max(period, 1) for period in frame.periods)
        noise_period = max(frame.noise, 1) * 2
        tone_off = frame.mixer & 7
        noise_off = frame.mixer >> 3
        a, b, c = (_AY_LEVELS[volume] for volume in frame.volumes)
        levels = (0, a, b, a + b, c, a + c, b + c, a + b + c)
        level = levels[(tone_bits | tone_off) & (7 if noise_lfsr & 1 else noise_off)]

        # Average the chip output over each PCM sample, including partial chip steps.
        for _ in range(end - cursor):
            remaining = _CHIP_STEPS_PER_SECOND
            total = 0.0
            while remaining >= clock_left:
                total += level * clock_left
                remaining -= clock_left
                clock_left = sample_rate
                for channel, period in enumerate(periods):
                    tone_counts[channel] += 1
                    if tone_counts[channel] >= period:
                        tone_counts[channel] = 0
                        tone_bits ^= 1 << channel
                noise_count += 1
                if noise_count >= noise_period:
                    noise_count = 0
                    feedback = (noise_lfsr ^ (noise_lfsr >> 3)) & 1
                    noise_lfsr = (noise_lfsr >> 1) | (feedback << 16)
                level = levels[(tone_bits | tone_off) & (7 if noise_lfsr & 1 else noise_off)]
            total += level * remaining
            clock_left -= remaining
            signal = total / _CHIP_STEPS_PER_SECOND
            dc += (signal - dc) * dc_weight
            samples.append(round((signal - dc) * scale))

        cursor = end
        if sys.byteorder == "big":
            samples.byteswap()
        yield samples.tobytes()


def _write_wav(song, path, *, bpm, cycles, beats_per_cycle, tick_hz, sample_rate):
    if type(cycles) is not int or cycles < 1:
        raise ValueError("cycles must be a positive integer")
    integer("sample rate", sample_rate, 8000, 192000)
    song = stack(song)
    tick_rate, cycle_ticks = tick_grid(bpm, beats_per_cycle, tick_hz)
    frames = round(cycles * cycle_ticks * sample_rate / tick_rate)
    if frames < 1:
        raise ValueError("audio is shorter than one PCM sample")
    if 36 + frames * 2 > 0xFFFFFFFF:
        raise ValueError("audio exceeds the 4 GiB WAV size limit")

    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, sample_rate, frames, "NONE", "not compressed"))
        for chunk in _pcm_chunks(_ay_frames(song, cycles, cycle_ticks), sample_rate, tick_rate):
            wav.writeframesraw(chunk)


def export_wav(song: Pattern | Song, path: str | Path, *, bpm=125, cycles: int = 1,
               beats_per_cycle=4, tick_hz=50, sample_rate: int = 44100) -> Path:
    """Render a finite number of cycles as 16-bit mono PCM."""
    path = Path(path)
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / "render.wav"
        _write_wav(song, temporary, bpm=bpm, cycles=cycles, beats_per_cycle=beats_per_cycle,
                   tick_hz=tick_hz, sample_rate=sample_rate)
        temporary.replace(path)
    return path


def export_mp3(song: Pattern | Song, path: str | Path, *, bpm=125, cycles: int = 1,
               beats_per_cycle=4, tick_hz=50, sample_rate: int = 44100) -> Path:
    """Render a finite number of cycles and encode them with FFmpeg's libmp3lame."""
    if type(sample_rate) is not int or sample_rate not in _MP3_SAMPLE_RATES:
        raise ValueError("MP3 sample rate must be one of "
                         + ", ".join(map(str, sorted(_MP3_SAMPLE_RATES))))
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("MP3 export requires ffmpeg with libmp3lame on PATH")

    path = Path(path)
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary_wav = Path(directory) / "render.wav"
        temporary_mp3 = Path(directory) / "render.mp3"
        _write_wav(song, temporary_wav, bpm=bpm, cycles=cycles, beats_per_cycle=beats_per_cycle,
                   tick_hz=tick_hz, sample_rate=sample_rate)
        result = subprocess.run(
            [ffmpeg, "-v", "error", "-nostdin", "-i", str(temporary_wav),
             "-c:a", "libmp3lame", "-q:a", "2", str(temporary_mp3)],
            capture_output=True, text=True, errors="replace",
        )
        if result.returncode:
            raise RuntimeError(f"FFmpeg MP3 encoding failed: {result.stderr.strip()}")
        temporary_mp3.replace(path)
    return path


def _playback_command():
    if sys.platform == "darwin" and (afplay := shutil.which("afplay")):
        return [afplay]
    if sys.platform.startswith("linux") and (aplay := shutil.which("aplay")):
        return [aplay, "-q"]
    if ffplay := shutil.which("ffplay"):
        return [ffplay, "-nodisp", "-autoexit", "-loglevel", "error"]
    raise RuntimeError("no audio player found. Make your system player or ffplay available on PATH")


def play(song: Pattern | Song, *, bpm=125, cycles: int = 1, beats_per_cycle=4,
         tick_hz=50, sample_rate: int = 44100) -> None:
    """Render the requested cycles and wait for playback to finish."""
    command = None if sys.platform == "win32" else _playback_command()
    with TemporaryDirectory() as directory:
        wav_path = Path(directory) / "playback.wav"
        _write_wav(song, wav_path, bpm=bpm, cycles=cycles, beats_per_cycle=beats_per_cycle,
                   tick_hz=tick_hz, sample_rate=sample_rate)
        if command is None:
            import winsound

            winsound.PlaySound(str(wav_path), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        else:
            result = subprocess.run(
                [*command, str(wav_path)], stdin=subprocess.DEVNULL, capture_output=True,
                text=True, errors="replace",
            )
            # ffplay can report device initialization errors with a zero exit status.
            if result.returncode or ("-loglevel" in command and result.stderr.strip()):
                message = result.stderr.strip() or f"exit status {result.returncode}"
                raise RuntimeError(f"audio playback failed: {message}")
