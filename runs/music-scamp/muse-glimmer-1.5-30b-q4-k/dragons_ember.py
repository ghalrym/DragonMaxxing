"""
Dragon's Ember — a 44-beat SCAMP miniature for violin, flute, cello and drums.

Structure (beats, at ~96 -> 124 BPM, ending in a ritardando to 84):
  0-8   Intro:  cello D drone + violin glissando shimmer
  8-20  Theme:  violin statement over flute harmony, tempo rises to 108
  20-34 Development: violin sequences + flute counter-melody, drums enter, tempo 120
  34-40 Climax: octave glissando, D-major fanfare, crash
  40-44 Coda:   falling glissando, decrescendo, ritardando to 84

Render headlessly (fast-forward) and write MP3 + MIDI via render_scamp.
Run with:
    /home/andrew/.t3/projects/the-dragon-test/.venv-scamp/bin/python \
        /home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/muse-glimmer-1.5-30b-q4-k/dragons_ember.py
"""

import math
import os

from scamp import Session, Envelope as _SCAMP_Envelope
from clockblocks import Moment
from render_scamp import render_performance


def Envelope(points):
    """Point-list form used below: Envelope([(time, level), ...]).

    scamp 0.13's Envelope takes (levels, durations); from_points(*points)
    is the equivalent constructor for (time, level) point lists.
    """
    return _SCAMP_Envelope.from_points(*points)


def _midi(pitch):
    """Note name ('D4', 'Bb4', 'C#5') or number -> MIDI pitch number."""
    if isinstance(pitch, (int, float)):
        return pitch
    name = pitch.strip()
    semis = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0].upper()]
    i = 1
    while i < len(name) and name[i] in "#b":
        semis += 1 if name[i] == "#" else -1
        i += 1
    return 12 * (int(name[i:]) + 1) + semis


def _play_note(part, pitch, duration, velocity=None,
               pitch_envelope=None, duration_envelope=None):
    """Old-style call -> scamp 0.13 play_note(pitch, volume, length).

    pitch_envelope offsets become absolute MIDI pitches;
    duration_envelope becomes the volume envelope.
    """
    if pitch_envelope is not None:
        base = _midi(pitch)
        pitch_arg = _SCAMP_Envelope(
            [base + off for off in pitch_envelope.levels],
            list(pitch_envelope.durations))
    else:
        pitch_arg = _midi(pitch)
    volume = duration_envelope if duration_envelope is not None else (
        velocity if velocity is not None else 0.7)
    kwargs = {"velocity": velocity} if velocity is not None else {}
    part.play_note(pitch_arg, volume, duration, **kwargs)

HERE = os.path.dirname(os.path.abspath(__file__))
MP3_PATH = os.path.join(HERE, "dragons_ember.mp3")
MIDI_PATH = os.path.join(HERE, "dragons_ember.mid")


def vibrato(depth=0.12, cycles=3):
    """Smooth sinusoidal pitch wobble (in semitones) over a note's duration."""
    steps = max(8, cycles * 8)
    return Envelope(
        [(i / steps, depth * math.sin(2 * math.pi * cycles * i / steps))
         for i in range(steps + 1)]
    )


def cresc(lo=0.4, hi=1.0):
    """Linear velocity crescendo across a note (duration_envelope)."""
    return Envelope([(0.0, lo), (1.0, hi)])


def decresc(hi=0.8, lo=0.08):
    """Linear velocity decrescendo across a note (duration_envelope)."""
    return Envelope([(0.0, hi), (1.0, lo)])


def swell(lo=0.35, peak=1.0, hi=0.5):
    """Swell up then back down across a note."""
    return Envelope([(0.0, lo), (0.55, peak), (1.0, hi)])


# ---------------------------------------------------------------------------
# Forked parts (each starts at the beat where it is forked from the main
# thread, which uses the cello as its clock)
# ---------------------------------------------------------------------------

def violin_intro(v):
    # Glissando shimmer over the cello drone: D3->D4, then D4->A4.
    _play_note(v, "D4", 4.0, velocity=0.35,
                pitch_envelope=Envelope([(0.0, -12.0), (1.0, 0.0)]),
                duration_envelope=cresc(0.2, 0.7))
    _play_note(v, "A4", 4.0, velocity=0.4,
                pitch_envelope=Envelope([(0.0, -5.0), (1.0, 0.0)]),
                duration_envelope=swell(0.4, 0.8, 0.45))


def violin_theme(v):
    # The theme, beats 8-20 (12 beats).
    _play_note(v, "D5", 1.5, velocity=0.55, duration_envelope=cresc(0.5, 0.9))
    _play_note(v, "F5", 0.5, velocity=0.70)
    _play_note(v, "A5", 1.0, velocity=0.80, pitch_envelope=vibrato(0.10, 2))
    _play_note(v, "G5", 1.0, velocity=0.75)
    _play_note(v, "F5", 2.0, velocity=0.80, duration_envelope=cresc(0.6, 1.0))
    _play_note(v, "E5", 1.0, velocity=0.70)
    _play_note(v, "D5", 1.5, velocity=0.70)
    _play_note(v, "C#5", 0.5, velocity=0.65)
    _play_note(v, "D5", 3.0, velocity=0.85,
                pitch_envelope=vibrato(0.12, 3),
                duration_envelope=Envelope([(0.0, 0.5), (0.4, 1.0), (1.0, 0.8)]))


def flute_theme(f):
    # Harmony a third below the theme, beats 8-20.
    _play_note(f, "Bb4", 1.5, velocity=0.40)
    _play_note(f, "D5", 0.5, velocity=0.45)
    _play_note(f, "F5", 1.0, velocity=0.50)
    _play_note(f, "E5", 1.0, velocity=0.45)
    _play_note(f, "D5", 2.0, velocity=0.50, duration_envelope=cresc(0.6, 0.9))
    _play_note(f, "C#5", 1.0, velocity=0.45)
    _play_note(f, "Bb4", 1.5, velocity=0.40)
    _play_note(f, "A4", 0.5, velocity=0.40)
    _play_note(f, "Bb4", 3.0, velocity=0.50, pitch_envelope=vibrato(0.08, 2))


def violin_development(v):
    # Ascending sequences, beats 20-34 (14 beats), velocities ramp upward.
    notes = [
        ("D5", 0.5, 0.60, Envelope([(0.0, -2.0), (1.0, 0.0)])),  # gliss up from C5
        ("E5", 0.5, 0.62, None),
        ("F5", 0.5, 0.64, None),
        ("G5", 0.5, 0.66, None),
        ("A5", 1.0, 0.72, vibrato(0.10, 2)),
        ("G5", 0.5, 0.70, None),
        ("F5", 0.5, 0.68, None),
        ("E5", 0.5, 0.66, None),
        ("D5", 0.5, 0.64, None),
        ("D5", 0.5, 0.68, None),
        ("E5", 0.5, 0.70, None),
        ("F#5", 0.5, 0.72, None),
        ("G5", 0.5, 0.74, None),
        ("A5", 0.5, 0.76, None),
        ("B5", 0.5, 0.78, None),
        ("A5", 1.0, 0.84, vibrato(0.12, 2)),
        ("G5", 0.5, 0.80, None),
        ("F#5", 0.5, 0.78, None),
        ("E5", 0.5, 0.76, None),
        ("D5", 0.5, 0.74, None),
        ("C#5", 0.5, 0.78, None),
        ("D5", 0.5, 0.80, None),
        ("E5", 0.5, 0.82, None),
        ("F#5", 0.5, 0.84, None),
        ("G5", 0.5, 0.86, None),
        ("A5", 0.5, 0.90, None),
    ]
    for pitch, dur, vel, penv in notes:
        if penv is not None:
            _play_note(v, pitch, dur, velocity=vel, pitch_envelope=penv)
        else:
            _play_note(v, pitch, dur, velocity=vel)


def flute_development(f):
    # Counter-melody in longer notes, beats 20-34.
    _play_note(f, "A4", 1.5, velocity=0.45)
    _play_note(f, "G4", 1.0, velocity=0.45)
    _play_note(f, "F4", 1.0, velocity=0.45)
    _play_note(f, "E4", 1.5, velocity=0.48)
    _play_note(f, "D4", 1.0, velocity=0.45)
    _play_note(f, "E4", 1.0, velocity=0.48)
    _play_note(f, "F4", 1.0, velocity=0.50)
    _play_note(f, "G4", 1.0, velocity=0.52)
    _play_note(f, "A4", 1.5, velocity=0.55, pitch_envelope=vibrato(0.08, 2))
    _play_note(f, "G4", 1.0, velocity=0.52)
    _play_note(f, "F#4", 1.0, velocity=0.52)
    _play_note(f, "E4", 1.0, velocity=0.50)
    _play_note(f, "D4", 0.5, velocity=0.48)


def drums(d):
    # Five 4-beat bars, beats 20-40. 16th-note grid (0.25 beat each).
    bar = [
        (36, 0.90), (42, 0.35), (38, 0.80), (42, 0.35),   # kick hat snare hat
        (36, 0.85), (42, 0.30), (38, 0.80), (42, 0.30),
        (36, 0.90), (42, 0.35), (38, 0.75), (42, 0.30),
        (36, 0.85), (46, 0.40), (38, 0.80), (42, 0.30),   # open hat on 4
    ]
    for _ in range(4):
        for pitch, vel in bar:
            _play_note(d, pitch, 0.25, velocity=vel)
    # Final bar: crash opens, slightly softer, handing off to the coda.
    _play_note(d, 49, 0.25, velocity=1.00)
    for pitch, vel in bar[1:]:
        _play_note(d, pitch, 0.25, velocity=vel * 0.75)


def violin_climax(v):
    # Octave glissando, then a ringing D6, beats 34-40.
    _play_note(v, "D5", 2.0, velocity=0.85,
                pitch_envelope=Envelope([(0.0, 0.0), (1.0, 12.0)]))
    _play_note(v, "D6", 1.0, velocity=0.95, pitch_envelope=vibrato(0.12, 2))
    _play_note(v, "D6", 1.0, velocity=0.90)
    _play_note(v, "D6", 2.0, velocity=1.00,
                pitch_envelope=vibrato(0.12, 3),
                duration_envelope=Envelope([(0.0, 0.7), (0.5, 1.0), (1.0, 0.85)]))


def flute_climax(f):
    # Fifth-above harmony for the climax, beats 34-40.
    _play_note(f, "A5", 2.0, velocity=0.60)
    _play_note(f, "F#5", 1.0, velocity=0.60)
    _play_note(f, "A5", 1.0, velocity=0.62)
    _play_note(f, "F#5", 2.0, velocity=0.65, pitch_envelope=vibrato(0.08, 3))


def violin_coda(v):
    # Falling octave glissando into silence, beats 40-44.
    _play_note(v, "D6", 3.0, velocity=0.60,
                pitch_envelope=Envelope([(0.0, 0.0), (1.0, -12.0)]),
                duration_envelope=decresc(0.8, 0.12))
    _play_note(v, "D5", 1.0, velocity=0.30, duration_envelope=decresc(0.4, 0.05))


def flute_coda(f):
    _play_note(f, "A5", 2.0, velocity=0.40, duration_envelope=decresc(0.7, 0.15))
    _play_note(f, "D5", 2.0, velocity=0.35, duration_envelope=decresc(0.6, 0.08))


# ---------------------------------------------------------------------------
# Main thread: the cello is the clock; forks are launched at section starts.
# ---------------------------------------------------------------------------

def main():
    s = Session(tempo=96.0)
    s.fast_forward_to_beat(1000)

    violin = s.new_silent_part("Violin")
    flute = s.new_silent_part("Flute")
    cello = s.new_silent_part("Cello")
    drums_part = s.new_silent_part("Drums")

    s.start_transcribing()

    # --- Beats 0-8: intro -----------------------------------------------
    s.fork(lambda: violin_intro(violin))
    _play_note(cello, "D2", 4.0, velocity=0.50, duration_envelope=cresc(0.3, 0.9))
    _play_note(cello, "D2", 4.0, velocity=0.60, duration_envelope=swell(0.7, 1.0, 0.55))

    # --- Beats 8-20: theme ----------------------------------------------
    s.fork(lambda: violin_theme(violin))
    s.fork(lambda: flute_theme(flute))
    s.set_tempo_target(108.0, Moment.after_beats(4.0))
    _play_note(cello, "A2", 2.0, velocity=0.55)
    _play_note(cello, "F2", 2.0, velocity=0.55)
    _play_note(cello, "G2", 2.0, velocity=0.55)
    _play_note(cello, "A2", 2.0, velocity=0.55)
    _play_note(cello, "Bb2", 2.0, velocity=0.55)
    _play_note(cello, "A2", 2.0, velocity=0.55)

    # --- Beats 20-34: development ---------------------------------------
    s.fork(lambda: violin_development(violin))
    s.fork(lambda: flute_development(flute))
    s.fork(lambda: drums(drums_part))
    s.set_tempo_target(120.0, Moment.after_beats(4.0))
    for pitch in ("D3", "A2", "F3", "G3", "A2", "D3", "A2", "F3",
                  "G2", "A2", "Bb2", "A2"):
        _play_note(cello, pitch, 1.0, velocity=0.60)
    _play_note(cello, "D3", 2.0, velocity=0.65)

    # --- Beats 34-40: climax --------------------------------------------
    s.fork(lambda: violin_climax(violin))
    s.fork(lambda: flute_climax(flute))
    s.set_tempo_target(124.0, Moment.after_beats(2.0))
    _play_note(cello, "D3", 2.0, velocity=0.90)
    _play_note(cello, "F#3", 2.0, velocity=0.90)
    _play_note(cello, "A3", 2.0, velocity=0.90)

    # --- Beats 40-44: coda ----------------------------------------------
    s.fork(lambda: violin_coda(violin))
    s.fork(lambda: flute_coda(flute))
    s.set_tempo_target(84.0, Moment.after_beats(4.0))
    _play_note(cello, "D2", 4.0, velocity=0.60, duration_envelope=decresc(0.8, 0.10))

    s.wait_for_children_to_finish()
    perf = s.stop_transcribing()

    info = render_performance(
        perf,
        MP3_PATH,
        midi_path=MIDI_PATH,
        presets={"Violin": "Violin", "Flute": "Flute",
                 "Cello": "Cello", "Drums": (128, 0)},
        pan={"Violin": 0.15, "Flute": -0.20, "Cello": -0.10, "Drums": 0.0},
        gain_db={"Violin": 0.0, "Flute": -2.0, "Cello": -1.0, "Drums": -3.0},
        pitch_bend_range=12,
    )
    print("Rendered:", MP3_PATH)
    print("MIDI:     ", MIDI_PATH)
    print("Info:     ", info)


if __name__ == "__main__":
    main()
