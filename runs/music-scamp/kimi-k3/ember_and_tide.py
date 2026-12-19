#!/usr/bin/env python3
"""
"Ember and Tide" — a ~24-second miniature for six players.

A lone cello wakes in the dark; a violin answers with a slow glissando up a
tenth; flute birdsong flickers above vibraphone ripples; marimba and pizzicato
bass inject a pulse; everything surges through an accelerando into one tutti
swell that exhales into a high fading harmonic.

SCAMP features showcased: continuous volume envelopes (crescendi within single
notes), pitch glissandi (envelope-shaped pitch bend), polyphonic forks, a
global tempo curve (set_tempo_target), articulations, and per-part timbres.
"""

from scamp import Session
from clockblocks import Moment, wait
from render_scamp import render_performance

OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/kimi-k3"

s = Session(tempo=60)
s.fast_forward_to_beat(1000)

cello   = s.new_silent_part("Cello")
violin  = s.new_silent_part("Violin")
flute   = s.new_silent_part("Flute")
vibes   = s.new_silent_part("Vibraphone")
marimba = s.new_silent_part("Marimba")
pizz    = s.new_silent_part("Pizzicato Bass")

s.start_transcribing()


def tempo_curve():
    # From beat 6, surge from 60 to 88 over the next 8 beats.
    wait(6.0)
    s.set_tempo_target(88, Moment.after_beats(8.0), curve_shape=2, truncate=False)


# ------------------------------------------------------------------ cello
def cello_part():
    # Breathing long tones with internal swells (volume envelope per note)
    for pitch, dur, env in [
        (50, 3.5, [0.22, 0.5, 0.35]),   # D3
        (45, 2.5, [0.3, 0.5, 0.32]),    # A2
        (47, 2.5, [0.3, 0.6, 0.4]),     # B2
        (50, 3.5, [0.4, 0.7, 0.5]),     # D3
    ]:
        cello.play_note(pitch, env, dur)
    # Ascent into the tutti swell
    cello.play_note(57, [0.5, 0.8, 0.9], 3.0)        # A3 crescendo
    cello.play_note(62, [0.9, 0.95, 0.6], 3.5)       # D4 bloom
    # Final deep breath
    cello.play_note(50, [0.6, 0.4, 0.0], 5.5)        # D3 fade to nothing


# ----------------------------------------------------------------- violin
def violin_part():
    wait(2.0)
    # Signature gesture: slow glissando from E4 up a minor tenth to G5,
    # swelling as it rises (pitch envelope + volume envelope).
    violin.play_note([64, 64, 79], [0.15, 0.55, 0.4], 4.0)
    wait(0.5)
    # Lyrical answer, gently detuned shimmer via tiny pitch oscillation
    for p, d in [(81, 1.2), (79, 0.8), (76, 1.0), (74, 1.5)]:
        violin.play_note(p, [0.4, 0.6, 0.45], d)
    # Second gliss: fall from A5 to D5 as the tempo surges
    violin.play_note([81, 81, 74], [0.6, 0.85, 0.5], 3.0)
    # Tutti swell note, then harmonic-like fade high above
    violin.play_note(86, [0.85, 0.95, 0.6], 2.5)     # D6
    violin.play_note(93, [0.5, 0.3, 0.15], 3.5)      # A6 whisper
    violin.play_note(98, [0.3, 0.15, 0.0], 4.0)      # D7 harmonic fade


# ------------------------------------------------------------------ flute
def flute_part():
    pass  # tempo curve scheduled from beat 6 by child clock
    # Birdsong flickers: quick staccato grace-note figures
    import random
    random.seed(7)
    figures = [
        [88, 91, 86, 88],
        [93, 91, 88, 86, 88],
        [91, 88, 84],
        [95, 93, 91, 88, 91, 86],
    ]
    for fig in figures:
        t = 0.0
        for i, p in enumerate(fig):
            d = 0.16 if i < len(fig) - 1 else 0.45
            flute.play_note(p, 0.45 + 0.1 * (i == len(fig) - 1), d,
                            properties="staccato" if d < 0.2 else "tenuto")
            t += d
        wait(1.1 - t if t < 1.1 else 0.2)
    # Ride the surge: soaring notes
    flute.play_note([88, 88, 91], [0.5, 0.8, 0.6], 2.5)   # small upward gliss
    flute.play_note(95, [0.7, 0.85, 0.4], 3.0)            # G6
    flute.play_note([91, 91, 88], [0.5, 0.35, 0.0], 4.0)  # fall and fade


# ----------------------------------------------------------------- vibes
def vibes_part():
    wait(4.0)
    # Gentle ripples: rolled-sounding arpeggios with decay envelope
    ripples = [
        [62, 69, 74, 78],
        [60, 67, 74, 79],
        [59, 66, 71, 76],
        [62, 69, 74, 81],
        [64, 71, 76, 83],
        [66, 74, 78, 85],
    ]
    for chord in ripples:
        for p in chord:
            vibes.play_note(p, 0.38, 0.5, blocking=False)
            wait(0.13)
        wait(0.6)
    # Final shimmer: a single rolled chord (long decay via the instrument)
    for p in [69, 74, 81, 86]:
        vibes.play_note(p, 0.32, 1.2, blocking=False)
        wait(0.16)
    wait(1.5)
    # Last ripple, softer
    for p in [62, 69, 74, 81]:
        vibes.play_note(p, 0.22, 2.0, blocking=False)
        wait(0.25)
    wait(2.0)  # let the last shimmer note fully release before part end


# ---------------------------------------------------------------- marimba
def marimba_part():
    wait(9.0)
    # Interlocking pulse that tightens as the accelerando bites
    pattern = [50, 57, 62, 57, 52, 59, 64, 59]
    for i in range(10):
        p = pattern[i % len(pattern)] + (12 if i >= 8 else 0)
        marimba.play_note(p, 0.55, 0.28, properties="staccato")
    # Driving figure into the downbeat of the swell
    for p in [50, 54, 57, 62, 66, 69]:
        marimba.play_note(p, 0.65, 0.2, properties="staccato")
    wait(2.0)
    # Echo the opening pulse, slower and lower
    for p in [50, 57, 50, 45]:
        marimba.play_note(p, 0.45, 0.5, properties="staccato")
        wait(0.5)


# ------------------------------------------------------------------- pizz
def pizz_part():
    wait(9.0)
    # Dry bass pizzicato heartbeat: D - A - B - D
    for p in [38, 33, 35, 38, 38, 33, 35, 40]:
        pizz.play_note(p, 0.6, 0.5, properties="pizzicato, staccato")
    # Final deep anchor
    pizz.play_note(26, [0.7, 0.5, 0.3], 2.0)   # D1
    wait(1.5)
    pizz.play_note(26, [0.4, 0.25, 0.0], 4.0)  # D1 last whisper


s.fork(tempo_curve)
s.fork(cello_part)
s.fork(violin_part)
s.fork(flute_part)
s.fork(vibes_part)
s.fork(marimba_part)
s.fork(pizz_part)

s.wait_for_children_to_finish()
perf = s.stop_transcribing()

print("Transcription complete.")
print(f"  total beats: {perf.length():.2f}  (~{perf.length() * 60 / 66:.1f}s at base tempo)")

info = render_performance(
    perf,
    f"{OUT_DIR}/ember_and_tide.mp3",
    midi_path=f"{OUT_DIR}/ember_and_tide.mid",
    presets={"Vibraphone": "Vibraphone", "Marimba": "Marimba"},
    pan={
        "Cello": -0.35,
        "Violin": 0.3,
        "Flute": 0.55,
        "Vibraphone": -0.15,
        "Marimba": 0.15,
        "Pizzicato Bass": 0.0,
    },
    gain_db={"Cello": 2.0, "Pizzicato Bass": 2.0, "Flute": -1.0},
    pitch_bend_range=12,   # wide enough for the minor-tenth glissandi
)
print(info)
