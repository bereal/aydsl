"""Play a small AY arrangement or export it to PT3, WAV or MP3."""

import argparse
from pathlib import Path

from aydsl import export_mp3, export_pt3, export_wav, note, play, sample, stack, step


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, help="output file (default: track.pt3)")
    parser.add_argument("--play", action="store_true", help="play the arrangement")
    args = parser.parse_args()
    if args.play and args.output is not None:
        parser.error("choose either --play or an output path")

    bass = sample("bass", loop=2, steps=[
        step(volume=15, period_offset=-8),
        step(volume=13, period_offset=-3),
        step(volume=11),
    ])
    organ = sample("organ", loop=2, steps=[
        step(volume=4),
        step(volume=8, period_offset=1),
        step(volume=12),
        step(volume=12, period_offset=-1),
    ])
    kick = sample("kick", loop=2, steps=[
        step(volume=15, tone=True, noise=3),
        step(volume=8, tone=True, period_offset=500),
        step(volume=0),
    ])

    song = stack(
        note("<[d2 d2 a2 d2] [g2 g2 d3 g2]>").sound(bass),
        note("~ f4 [a4 g4] e4").sound(organ).volume(11),
        note("c3 ~ c3 ~").sound(kick),
    )
    try:
        if args.play:
            play(song, bpm=125, cycles=4)
            return
        output = args.output or Path("track.pt3")
        exporters = {".wav": export_wav, ".mp3": export_mp3}
        export = exporters.get(output.suffix.lower(), export_pt3)
        path = export(song, output, bpm=125, cycles=4)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    print(path)


if __name__ == "__main__":
    main()
