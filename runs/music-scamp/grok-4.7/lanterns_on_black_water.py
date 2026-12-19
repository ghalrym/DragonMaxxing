#!/usr/bin/env python3
"""Lanterns on Black Water — a 25-second SCAMP miniature in D Dorian."""

from __future__ import annotations

import math
from pathlib import Path

from clockblocks import Moment
from scamp import Envelope, Session, current_clock

from render_scamp import render_performance

OUT_DIR = Path("/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/grok-4.7")
STEM = "lanterns_on_black_water"


def swell(start: float, peak: float, end: float) -> Envelope:
    return Envelope.from_levels([start, peak, end])


def fade_in(peak: float, floor: float = 0.04) -> Envelope:
    return Envelope.from_levels([floor, peak * 0.72, peak])


def fade_out(peak: float, floor: float = 0.02) -> Envelope:
    return Envelope.from_levels([peak, peak * 0.55, floor])


def vibrato(center: float, cycles: int = 10, depth: float = 0.16) -> list[float]:
    samples = cycles * 8
    return [
        center + depth * math.sin(2.0 * math.pi * cycles * i / samples)
        for i in range(samples + 1)
    ]


def rest(part, beats: float) -> None:
    if beats > 0:
        part.play_note(60, 0.0, beats, silent=True, transcribe=False)


def compose():
    session = Session(tempo=60)
    session.fast_forward_to_beat(1000)

    cello = session.new_silent_part("Cello")
    violin = session.new_silent_part("Violin")
    flute = session.new_silent_part("Flute")
    harp = session.new_silent_part("Harp")
    choir = session.new_silent_part("Choir")
    horn = session.new_silent_part("Horn")
    celesta = session.new_silent_part("Celesta")
    timpani = session.new_silent_part("Timpani")

    def cello_line() -> None:
        cello.play_note(38, fade_in(0.42, 0.12), 6.0)
        cello.play_note(38, swell(0.40, 0.52, 0.44), 2.0)
        cello.play_note(36, swell(0.44, 0.50, 0.42), 2.0)
        cello.play_note(45, swell(0.42, 0.50, 0.40), 2.0)
        cello.play_note(43, swell(0.40, 0.48, 0.42), 2.0)
        cello.play_note(38, swell(0.42, 0.55, 0.48), 2.0)
        cello.play_note(45, swell(0.46, 0.56, 0.48), 2.0)
        cello.play_note(43, swell(0.48, 0.60, 0.52), 2.0)
        cello.play_note(45, swell(0.50, 0.64, 0.55), 2.0)
        cello.play_note(38, swell(0.56, 0.60, 0.52), 3.5)
        cello.play_note(38, fade_out(0.50, 0.08), 2.5)

    def violin_line() -> None:
        rest(violin, 6.0)
        violin.play_note(69, swell(0.42, 0.62, 0.55), 1.0, "espressivo")
        violin.play_note(67, 0.52, 0.5)
        violin.play_note(65, 0.50, 0.5)
        violin.play_note(64, swell(0.50, 0.58, 0.48), 1.0)
        violin.play_note(62, swell(0.48, 0.54, 0.46), 1.0)
        violin.play_note(65, 0.54, 0.75)
        violin.play_note(67, 0.56, 0.25)
        violin.play_note(69, swell(0.56, 0.68, 0.60), 1.5)
        violin.play_note(72, 0.64, 0.5)
        violin.play_note(69, swell(0.62, 0.58, 0.52), 1.0)
        violin.play_note(74, swell(0.54, 0.66, 0.60), 1.0)
        violin.play_note(72, 0.60, 0.5)
        violin.play_note(71, 0.58, 0.5)
        violin.play_note(69, swell(0.58, 0.66, 0.60), 1.0)
        violin.play_note(67, 0.58, 0.5)
        violin.play_note(65, 0.56, 0.5)
        violin.play_note(69, 0.66, 0.5)
        violin.play_note(72, 0.72, 0.5)
        violin.play_note(74, 0.78, 0.5)
        violin.play_note(76, swell(0.80, 0.88, 0.84), 0.5)
        violin.play_note(77, swell(0.84, 0.92, 0.88), 1.0)
        violin.play_note(81, swell(0.88, 0.96, 0.90), 1.0, "espressivo")
        violin.play_note([81, 74], swell(0.90, 0.82, 0.76), 2.0, "espressivo")
        violin.play_note(vibrato(74.0, cycles=8, depth=0.16), swell(0.76, 0.72, 0.64), 2.5)
        violin.play_note(vibrato(74.0, cycles=4, depth=0.12), fade_out(0.60, 0.08), 1.5)

    def flute_line() -> None:
        rest(flute, 8.0)
        flute.play_note(76, swell(0.28, 0.40, 0.34), 1.0)
        flute.play_note(74, 0.34, 0.5)
        flute.play_note(72, 0.32, 0.5)
        flute.play_note(71, swell(0.32, 0.38, 0.30), 1.0)
        flute.play_note(69, swell(0.30, 0.36, 0.28), 1.0)
        flute.play_note(72, 0.36, 1.0)
        flute.play_note(71, 0.34, 0.5)
        flute.play_note(69, 0.32, 0.5)
        flute.play_note(77, swell(0.34, 0.46, 0.40), 2.0)
        flute.play_note(76, swell(0.40, 0.48, 0.42), 2.0)
        flute.play_note(74, 0.46, 1.0)
        flute.play_note(72, 0.48, 1.0)
        flute.play_note(81, swell(0.50, 0.62, 0.56), 2.0)
        flute.play_note([81, 78], swell(0.58, 0.52, 0.46), 2.0)
        flute.play_note(78, swell(0.48, 0.44, 0.38), 2.5)
        flute.play_note(74, fade_out(0.36, 0.05), 1.5)

    def harp_line() -> None:
        mist = [50, 57, 62, 65, 69, 74, 69, 65, 62, 57, 62, 65]
        for pitch in mist:
            harp.play_note(pitch, 0.28, 0.46)
            rest(harp, 0.04)

        call = [
            (50, 57, 62, 65),
            (48, 55, 60, 64),
            (45, 52, 57, 60),
            (43, 50, 55, 59),
        ]
        for chord in call:
            for pitch in chord:
                harp.play_note(pitch, 0.34, 0.46)
                rest(harp, 0.04)

        rise = [
            (50, 57, 62, 69),
            (45, 52, 57, 64),
            (43, 50, 55, 62),
            (45, 52, 57, 64),
        ]
        for chord in rise:
            pattern = chord + (chord[2], chord[1], chord[0], chord[3])
            for pitch in pattern:
                harp.play_note(pitch, 0.40, 0.22)
                rest(harp, 0.03)

        cadence = [50, 54, 57, 62, 66, 69, 74, 78, 74, 69, 66, 62]
        volumes = [0.46, 0.44, 0.42, 0.42, 0.40, 0.38, 0.36, 0.34, 0.30, 0.26, 0.20, 0.14]
        for pitch, volume in zip(cadence, volumes):
            harp.play_note(pitch, volume, 0.46)
            rest(harp, 0.04)

    def choir_line() -> None:
        # Constant volumes so each chord can share one MIDI channel.
        choir.play_chord([50, 57, 62], 0.22, 6.0)
        choir.play_chord([50, 57, 62], 0.28, 2.0)
        choir.play_chord([48, 55, 60], 0.30, 2.0)
        choir.play_chord([45, 52, 57], 0.32, 2.0)
        choir.play_chord([43, 50, 55], 0.34, 2.0)
        choir.play_chord([50, 57, 62, 65], 0.36, 2.0)
        choir.play_chord([45, 52, 57, 60], 0.38, 2.0)
        choir.play_chord([43, 50, 55, 62], 0.42, 2.0)
        choir.play_chord([45, 52, 57, 64], 0.46, 2.0)
        choir.play_chord([50, 54, 57, 62], 0.42, 4.0)
        choir.play_chord([50, 54, 57, 62], 0.24, 2.0)

    def horn_line() -> None:
        rest(horn, 14.0)
        horn.play_note(57, swell(0.28, 0.42, 0.36), 4.0)
        horn.play_note(62, swell(0.36, 0.50, 0.44), 2.0)
        horn.play_note(65, swell(0.44, 0.56, 0.50), 2.0)
        horn.play_note(57, swell(0.50, 0.54, 0.48), 2.0)
        horn.play_note(54, swell(0.48, 0.46, 0.40), 2.5)
        horn.play_note(50, fade_out(0.38, 0.05), 1.5)

    def celesta_line() -> None:
        motif = [(86, 0.34), (81, 0.32), (77, 0.30), (74, 0.28)]
        for pitch, volume in motif:
            celesta.play_note(pitch, volume, 0.45)
            rest(celesta, 1.05)
        rest(celesta, 8.0)

        sparkle = [86, 81, 77, 74, 77, 81, 84, 81, 86, 81, 77, 74, 77, 81, 84, 88]
        for pitch in sparkle:
            celesta.play_note(pitch, 0.30, 0.42)
            rest(celesta, 0.08)

        for pitch, volume in [(86, 0.36), (81, 0.32), (78, 0.28), (74, 0.24)]:
            celesta.play_note(pitch, volume, 0.55)
            rest(celesta, 0.70)
        rest(celesta, 1.0)

    def timpani_line() -> None:
        timpani.play_note(38, 0.38, 1.5)
        rest(timpani, 4.5)
        timpani.play_note(38, 0.30, 1.0)
        rest(timpani, 7.0)
        timpani.play_note(38, 0.34, 1.0)
        rest(timpani, 5.0)
        timpani.play_note(38, swell(0.28, 0.58, 0.44), 2.0, "tremolo")
        timpani.play_note(38, 0.52, 1.5)
        rest(timpani, 1.0)
        timpani.play_note(38, 0.40, 1.2)
        rest(timpani, 2.3)

    def tempo_curve() -> None:
        clock = current_clock()
        clock.wait(8.0)
        session.set_tempo_target(70, Moment.after_beats(4.0), curve_shape=2.0)
        clock.wait(8.0)
        session.set_tempo_target(76, Moment.after_beats(4.0), curve_shape=-1.5)
        clock.wait(6.0)
        session.set_tempo_target(54, Moment.after_beats(6.0), curve_shape=1.5)
        clock.wait(6.0)

    session.start_transcribing()
    session.fork(cello_line)
    session.fork(violin_line)
    session.fork(flute_line)
    session.fork(harp_line)
    session.fork(choir_line)
    session.fork(horn_line)
    session.fork(celesta_line)
    session.fork(timpani_line)
    session.fork(tempo_curve)
    session.wait_for_children_to_finish()
    return session.stop_transcribing()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    performance = compose()
    mp3_path = OUT_DIR / f"{STEM}.mp3"
    midi_path = OUT_DIR / f"{STEM}.mid"
    info = render_performance(
        performance,
        str(mp3_path),
        midi_path=str(midi_path),
        presets={
            "Cello": "Cello",
            "Violin": "Violin",
            "Flute": "Flute",
            "Harp": "Orchestral Harp",
            "Choir": "Choir Aahs",
            "Horn": "French Horn",
            "Celesta": "Celesta",
            "Timpani": "Timpani",
        },
        pan={
            "Cello": -0.18,
            "Violin": -0.34,
            "Flute": 0.40,
            "Harp": 0.48,
            "Choir": 0.0,
            "Horn": -0.42,
            "Celesta": 0.55,
            "Timpani": 0.06,
        },
        gain_db={
            "Cello": 1.0,
            "Violin": 2.2,
            "Flute": 0.4,
            "Harp": -0.6,
            "Choir": -5.5,
            "Horn": -0.8,
            "Celesta": -1.8,
            "Timpani": -2.4,
        },
        pitch_bend_range=12,
    )
    print(info)


if __name__ == "__main__":
    main()
