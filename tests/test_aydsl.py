from fractions import Fraction
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from aydsl import compile_pt3, export_mp3, export_pt3, export_wav, note, play, sample, samples, stack, step
from aydsl.audio import _ay_frames
from aydsl._score import cycle_events


class CompilerTests(unittest.TestCase):
    def test_inline_sounds_match_separate_parts(self):
        phrase = note("!piano c3 !organ c4").sound(samples.PRESETS)
        parts = stack(note("c3 ~").sound(samples.piano), note("~ c4").sound(samples.organ))
        self.assertEqual(compile_pt3(phrase), compile_pt3(parts))
        self.assertEqual(list(_ay_frames(stack(phrase), 1, 96)), list(_ay_frames(parts, 1, 96)))

    def test_inline_sound_scope_and_aliases(self):
        bank = {"p": samples.piano, "o": samples.organ}
        phrase = note("c3 !p [!o d3,e3] <f3 !o g3> a3:9").sound(bank).sound(samples.harp)
        bank.clear()
        for cycle, alternate in enumerate((samples.piano, samples.organ)):
            events = cycle_events(stack(phrase), cycle, 96)
            self.assertEqual([event.sample for event in events],
                             [samples.harp, samples.organ, samples.piano, alternate, samples.piano])
            self.assertEqual(events[-1].volume, 9)

    def test_parentheses_restore_sound_without_subdividing(self):
        phrase = note("(!piano c3 (!organ c4 d4) d3)").sound(samples.PRESETS)
        flat = note("!piano c3 !organ c4 d4 !piano d3").sound(samples.PRESETS)
        self.assertEqual(compile_pt3(phrase), compile_pt3(flat))
        events = cycle_events(stack(phrase), 0, 96)
        self.assertEqual([event.end - event.start for event in events], [24] * 4)

    def test_parentheses_preserve_surrounding_rhythm(self):
        grouped = note("!piano [c3 (!organ d3 e3)] <(f3 !organ g3) a3>")
        flat = note("!piano [c3 !organ d3 e3] <f3 !organ g3 !piano a3>")
        self.assertEqual(grouped, flat)

    def test_inline_sound_errors(self):
        for source in ("! c4", "c4 !p", "[!p,c4]", "!p !o c4"):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "character"):
                note(source)
        with self.assertRaisesRegex(ValueError, "!typo"):
            note("<c3 !typo c4>").sound(samples.PRESETS)
        with self.assertRaisesRegex(TypeError, "!p"):
            note("!p c4").sound({"p": "piano"})
        with self.assertRaisesRegex(ValueError, "!p"):
            compile_pt3(note("!p c4"))

    def test_bad_notation(self):
        for source in ("", "[]", "[c4,]", "<c4", "c4,e4", "cb1", "c4:16",
                       "()", "(c4", "c4)", "(c4]", "(!piano)"):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "character"):
                note(source)

    def test_exact_grid_and_voice_diagnostics(self):
        with self.assertRaisesRegex(ValueError, r"cycle 1, position 1/5.*off the tick grid"):
            compile_pt3(note("c4 ~ ~ ~ ~"))
        with self.assertRaisesRegex(ValueError, r"cycle 2, position 1/2.*4 voices"):
            compile_pt3(stack(note("c4"), note("<~ [~ [d4,e4,g4]]>")), cycles=2)

    def test_channel_pins(self):
        compile_pt3(stack(note("c4"), note("~ d4").channel("A"), note("~ g4").channel("B")))
        with self.assertRaisesRegex(ValueError, r"position 1/2.*assignments conflict"):
            compile_pt3(stack(note("c4").channel("A"), note("~ e4").channel("A")))

    def test_noise_conflict(self):
        hat = sample("hat", steps=[step(volume=8, tone=False, noise=3)])
        snare = sample("snare", loop=1, steps=[
            step(volume=8, noise=3), step(volume=6, noise=5),
        ])
        compile_pt3(note("[c4,e4]").sound(hat))
        with self.assertRaisesRegex(ValueError, r"position 1/96.*periods 3 and 5"):
            compile_pt3(stack(note("c4").sound(hat), note("e4").sound(snare)))

    def test_instrument_limits(self):
        with self.assertRaisesRegex(ValueError, "sample length"):
            sample("long", steps=[step(volume=1)] * 65)
        with self.assertRaisesRegex(ValueError, "sample loop"):
            sample("loop", loop=1, steps=[step(volume=1)])
        with self.assertRaisesRegex(ValueError, "period offset"):
            step(volume=1, period_offset=32768)

    def test_export_and_order_reuse(self):
        song = note("<c#4 db4>")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "track.pt3"
            self.assertEqual(export_pt3(song, path, cycles=4, loop_cycle=1), path)
            module = path.read_bytes()
            self.assertTrue(module.startswith(b"ProTracker 3.6"))
            self.assertEqual(module[30:62].rstrip(), b"track")
            self.assertEqual(module[100:103], bytes([96, 4, 1]))
            self.assertEqual(module[201:206], bytes([0, 0, 0, 0, 255]))
            with self.assertRaises(ValueError):
                export_pt3(note("c4 ~ ~ ~ ~"), path)
            self.assertEqual(path.read_bytes(), module)


class SampleCatalogTests(unittest.TestCase):
    def test_categories_cover_the_preset_catalog_once(self):
        categorized = [preset for group in samples.CATEGORIES.values() for preset in group]
        self.assertCountEqual([preset.name for preset in categorized], samples.PRESETS)
        for preset in categorized:
            self.assertIs(preset, samples.PRESETS[preset.name])
            self.assertIs(preset, getattr(samples, preset.name))

    def test_drums_include_the_original_kit_and_its_expansion(self):
        drums = list(samples.CATEGORIES["drums"])
        self.assertIn(samples.kick, drums)
        self.assertIn(samples.ride, drums)
        self.assertIn(samples.conga, drums)
        self.assertNotIn(samples.marimba, drums)
        song = stack(*(note("c3").sound(preset) for preset in drums[:3]))
        self.assertTrue(compile_pt3(song).startswith(b"ProTracker 3.6"))

    def test_noise_sweeps_release_the_generator_on_silent_steps(self):
        hat = note("~ c4").sound(samples.closed_hat)
        for preset in (samples.dark_snare, samples.air_vent):
            with self.subTest(preset=preset.name):
                self.assertTrue(all(frame.noise is None for frame in preset.steps if not frame.volume))
                # The hat starts after the hit while its note is still held.
                compile_pt3(stack(note("c3").sound(preset), hat))


class AudioTests(unittest.TestCase):
    def test_wav_duration_pitch_and_rest(self):
        song = note("a4 ~ ~")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "track.wav"
            self.assertEqual(export_wav(song, path, bpm=120, tick_hz=Fraction(99, 2),
                                        cycles=2, sample_rate=8000), path)
            with wave.open(str(path), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 8000))
                self.assertEqual(wav.getnframes(), 32000)
                data = wav.readframes(wav.getnframes())
            audio = struct.unpack("<32000h", data)
            excerpt = audio[800:2400]
            crossings = sum(before <= 0 < after for before, after in zip(excerpt, excerpt[1:]))
            self.assertIn(crossings, (88, 89, 90))
            self.assertEqual(audio[8000:16000], (0,) * 8000)
            self.assertNotEqual(audio[16000:16800], (0,) * 800)

            with self.assertRaisesRegex(ValueError, "off the tick grid"):
                export_wav(note("c4 ~ ~ ~ ~"), path)
            with wave.open(str(path), "rb") as wav:
                self.assertEqual(wav.readframes(wav.getnframes()), data)

    def test_mp3_requires_ffmpeg(self):
        with patch("aydsl.audio.shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "ffmpeg.*libmp3lame"):
                export_mp3(note("c4"), "track.mp3")

    def test_play_uses_temporary_wav(self):
        rendered_paths = []

        def listen(command, **kwargs):
            self.assertEqual(command[0], "/usr/bin/afplay")
            wav_path = Path(command[1])
            rendered_paths.append(wav_path)
            with wave.open(str(wav_path), "rb") as wav:
                self.assertEqual(wav.getframerate(), 8000)
                self.assertEqual(wav.getnframes(), 2 * 8000)
                self.assertTrue(any(wav.readframes(8000)))
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

        with (patch("aydsl.audio.sys.platform", "darwin"),
              patch("aydsl.audio.shutil.which", return_value="/usr/bin/afplay"),
              patch("aydsl.audio.subprocess.run", side_effect=listen)):
            self.assertIsNone(play(note("a4 ~"), bpm=120, sample_rate=8000))
        self.assertEqual(len(rendered_paths), 1)
        self.assertFalse(rendered_paths[0].exists())


@unittest.skipUnless(os.environ.get("PT3PLAYER_LIBRARY"), "set PT3PLAYER_LIBRARY to run playback tests")
class PlaybackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ctypes

        cls.ctypes = ctypes
        cls.player = ctypes.CDLL(os.environ["PT3PLAYER_LIBRARY"])
        byte_pointer = ctypes.POINTER(ctypes.c_uint8)
        cls.player.func_setup_music.argtypes = [byte_pointer, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        cls.player.func_setup_music.restype = ctypes.c_int
        cls.player.func_play_tick.argtypes = [ctypes.c_int]
        cls.player.func_play_tick.restype = None
        cls.player.func_getregs.argtypes = [byte_pointer, ctypes.c_int]
        cls.player.func_getregs.restype = None

    def play(self, module, ticks):
        data = (self.ctypes.c_uint8 * len(module)).from_buffer_copy(module)
        registers = (self.ctypes.c_uint8 * 14)()
        self.assertTrue(self.player.func_setup_music(data, len(data), 0, 0))
        result = []
        for _ in range(ticks):
            self.player.func_play_tick(0)
            self.player.func_getregs(registers, 0)
            mixer = registers[7]
            # Ignore values in registers whose outputs cannot be heard.
            result.append(tuple(
                (registers[8 + channel],
                 (registers[2 * channel] | registers[2 * channel + 1] << 8)
                 if not (mixer & (1 << channel)) else None,
                 registers[6] if not (mixer & (8 << channel)) else None)
                if registers[8 + channel] else (0, None, None)
                for channel in range(3)
            ))
        return result

    def test_chord_instrument_change_and_nonzero_loop(self):
        kick = sample("kick", loop=2, steps=[
            step(volume=15, tone=False, noise=3),
            step(volume=8, period_offset=500),
            step(volume=0),
        ])
        organ = sample("organ", loop=1, steps=[
            step(volume=15, period_offset=-8), step(volume=8),
        ])
        song = stack(
            note("<[c4:12 ~] ~>").sound(kick).channel("A"),
            note("<~ [c4:10 ~]>").sound(organ).channel("A"),
            note("<~ [[e4,g4] ~]>"),
        )
        ticks = self.play(compile_pt3(song, cycles=2, loop_cycle=1), 384)
        silent = (0, None, None)
        rest = (silent,) * 3
        self.assertEqual(ticks[0], ((12, None, 3), silent, silent))
        self.assertEqual(ticks[1], ((6, 418 + 500, None), silent, silent))
        self.assertEqual(ticks[2:96], [rest] * 94)

        first_chord = ((10, 418 - 8, None), (15, 332, None), (15, 279, None))
        sustain = ((5, 418, None), *first_chord[1:])
        self.assertEqual(ticks[96:192], [first_chord] + [sustain] * 47 + [rest] * 48)
        self.assertEqual(ticks[192:], ticks[96:192] * 2)

    def test_sample_position_survives_pattern_split(self):
        frames = [step(volume=1)] + [step(volume=4)] * 62 + [step(volume=9)]
        held = sample("held", steps=frames, loop=1)
        song = stack(note("g3").sound(held).channel("A"),
                     note("[c4 db4 e4] " + " ".join(["~"] * 31)).channel("B"))
        module = compile_pt3(song)
        ticks = self.play(module, 192)
        self.assertEqual(module[100:103], bytes([1, 2, 0]))
        self.assertEqual([frame[0][0] for frame in ticks[:96]],
                         [1] + [4] * 62 + [9] + [4] * 32)
        self.assertEqual([frame[1][0] for frame in ticks[:96]], [15] * 3 + [0] * 93)
        self.assertEqual(ticks[:96], ticks[96:])

    def test_audio_frames_match_independent_pt3_player(self):
        drum = sample("drum", loop=1, steps=[
            step(volume=14, tone=False, noise=4),
            step(volume=11, noise=8, period_offset=-500),
            step(volume=8, period_offset=200),
        ])
        song = stack(note("<[c4 ~] [d4 ~]>").sound(drum).volume(8),
                     note("<[e4,g4] [f4,b4]>"))
        frames = [
            tuple((volume,
                   frame.periods[channel] if not (frame.mixer & (1 << channel)) else None,
                   frame.noise if not (frame.mixer & (8 << channel)) else None)
                  if volume else (0, None, None)
                  for channel, volume in enumerate(frame.volumes))
            for frame in _ay_frames(song, cycles=2, cycle_ticks=96)
        ]
        self.assertEqual(frames, self.play(compile_pt3(song, cycles=2), 192))


if __name__ == "__main__":
    unittest.main()
