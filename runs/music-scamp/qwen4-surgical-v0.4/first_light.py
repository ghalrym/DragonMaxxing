#!/usr/bin/env python3
"""
First Light
===========
An original, expressive song composed with SCAMP (Python) and rendered through
the GeneralUser GS soundfont.

A short cinematic miniature in D minor that blooms from sparse intimacy into a
luminous climax, then settles into peaceful resolution. Six voices:

  piano_melody : the singing main theme            (Stereo Grand)
  piano_arp    : rolling eighth-note accompaniment (Stereo Grand)
  strings       : sustained string-ensemble pad     (Stereo Strings Slow)
  cello         : warm bass foundation             (Cello)
  celesta       : sparse bell-like sparkle         (Celeste)
  timpani       : dramatic swells at build/climax  (Timpani)

Harmonic plan (8 bars of 4/4 @ 76 BPM ~= 25.3 s of music):
    Dm | Bb | Gm | A7 | Dm | F | Gm-A7 | Dm
i - VI - iv - V - i - III - iv-V - i   (Aeolian w/ harmonic-minor leading tone)
"""
import os
import scamp
from scamp import Session
from render_scamp import render_performance

# --------------------------------------------------------------------------- #
#  Configuration
# --------------------------------------------------------------------------- #
TEMPO = 76.0  # BPM -> 32 beats ~= 25.3 s of music (+ reverb tail)
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
MP3_PATH = os.path.join(OUT_DIR, "first_light.mp3")
MIDI_PATH = os.path.join(OUT_DIR, "first_light.mid")

# --------------------------------------------------------------------------- #
#  Musical material  (key: D minor -- D E F G A Bb C, + C# leading tone over V)
# --------------------------------------------------------------------------- #

# --- Main melody: (midi_pitch, length_in_beats), 8 bars of 4/4 = 32 beats ---
MELODY = [
    (69, 1.0), (65, 0.5), (67, 0.5), (69, 2.0),               # bar 1  Dm
    (70, 1.0), (69, 0.5), (67, 0.5), (65, 2.0),               # bar 2  Bb
    (67, 1.0), (70, 0.5), (72, 0.5), (74, 1.0), (72, 1.0),     # bar 3  Gm
    (73, 1.0), (76, 1.0), (74, 2.0),                           # bar 4  A7
    (74, 1.0), (77, 0.5), (76, 0.5), (74, 1.0), (72, 1.0),     # bar 5  Dm
    (72, 1.0), (74, 0.5), (76, 0.5), (77, 2.0),                 # bar 6  F
    (79, 1.0), (77, 0.5), (76, 0.5), (74, 1.0), (73, 1.0),     # bar 7  Gm->A7
    (74, 2.0), (69, 1.0), (62, 1.0),                            # bar 8  Dm
]
# Dynamic arc per bar: intimate -> building -> climax -> resolve
MELODY_VOL = [0.52, 0.52, 0.62, 0.62, 0.76, 0.82, 0.96, 0.56]

# --- Piano arpeggio: one list per bar; each entry (pitch, length) ---
ARP = [
    [(50, .5), (57, .5), (62, .5), (65, .5), (69, .5), (65, .5), (62, .5), (57, .5)],  # Dm
    [(46, .5), (53, .5), (58, .5), (62, .5), (65, .5), (62, .5), (58, .5), (53, .5)],  # Bb
    [(43, .5), (50, .5), (55, .5), (58, .5), (62, .5), (58, .5), (55, .5), (50, .5)],  # Gm
    [(45, .5), (52, .5), (57, .5), (61, .5), (64, .5), (61, .5), (57, .5), (52, .5)],  # A7
    [(50, .5), (57, .5), (62, .5), (65, .5), (69, .5), (74, .5), (69, .5), (65, .5)],  # Dm rise
    [(41, .5), (48, .5), (53, .5), (57, .5), (60, .5), (57, .5), (53, .5), (48, .5)],  # F
    [(43, .5), (50, .5), (55, .5), (58, .5), (45, .5), (52, .5), (57, .5), (61, .5)],  # Gm->A7
    [(50, 1.0), (57, 1.0), (62, 1.0), (74, 1.0)],                                      # Dm final
]
ARP_VOL = [0.40, 0.40, 0.50, 0.50, 0.62, 0.66, 0.78, 0.44]

# --- String pad: one list per bar; each entry (list_of_pitches, length) ---
# Strings enter at bar 3 (after an 8-beat rest) for the "blooming" effect.
PAD = [
    [([43, 50, 55, 58], 4.0)],                          # bar 3  Gm
    [([45, 52, 57, 61], 4.0)],                          # bar 4  A7
    [([50, 57, 62, 65], 4.0)],                          # bar 5  Dm
    [([41, 48, 53, 57], 4.0)],                          # bar 6  F
    [([43, 50, 55, 58], 2.0), ([45, 52, 57, 61], 2.0)],  # bar 7  Gm->A7
    [([50, 57, 62, 65], 4.0)],                          # bar 8  Dm
]
PAD_VOL = [0.46, 0.52, 0.60, 0.64, 0.78, 0.44]

# --- Cello bass: one list per bar; each entry (pitch, length) ---
BASS = [
    [(38, 4.0)],                      # bar 1  D2
    [(34, 4.0)],                      # bar 2  Bb1
    [(43, 4.0)],                      # bar 3  G2
    [(45, 4.0)],                      # bar 4  A2
    [(38, 4.0)],                      # bar 5  D2
    [(41, 4.0)],                      # bar 6  F2
    [(43, 2.0), (45, 2.0)],           # bar 7  G2 -> A2
    [(38, 4.0)],                      # bar 8  D2
]
BASS_VOL = [0.48, 0.48, 0.52, 0.52, 0.60, 0.64, 0.74, 0.48]

# --- Celesta sparkle accents: (start_beat, pitch, length, volume) ---
CELESTA = [
    (8,  86, 1.0, 0.50),   # bar 3  D6
    (16, 81, 1.0, 0.55),   # bar 5  A5
    (20, 86, 1.0, 0.60),   # bar 6  D6
    (24, 89, 1.0, 0.72),   # bar 7  F6  (climax sparkle)
    (28, 86, 2.0, 0.50),   # bar 8  D6
]

# --- Timpani swells: (start_beat, pitch, length, volume_envelope) ---
SWELL_A = [0.06, 0.22, 0.42, 0.62, 0.80, 0.62, 0.42, 0.22, 0.06]
SWELL_B = [0.12, 0.38, 0.62, 0.84, 1.00, 0.84, 0.58, 0.32, 0.08]
TIMPANI = [
    (16, 38, 4.0, SWELL_A),   # bar 5 swell on D
    (24, 38, 4.0, SWELL_B),   # bar 7 climax swell on D
]

# --------------------------------------------------------------------------- #
#  Helpers
# --------------------------------------------------------------------------- #
def play_chord(part, pitches, vol, length):
    """Play a list of pitches simultaneously (non-blocking), then advance clock."""
    for p in pitches:
        part.play_note(p, vol, length, blocking=False)
    scamp.wait(length)


# --------------------------------------------------------------------------- #
#  Voice functions (each runs in its own forked clock)
# --------------------------------------------------------------------------- #
def melody_voice(part):
    beat = 0.0
    for (pitch, length) in MELODY:
        bar = int(beat // 4.0)
        vol = MELODY_VOL[min(bar, len(MELODY_VOL) - 1)]
        part.play_note(pitch, vol, length)
        beat += length


def arp_voice(part):
    for bar_idx, notes in enumerate(ARP):
        vol = ARP_VOL[bar_idx]
        for (pitch, length) in notes:
            part.play_note(pitch, vol, length)


def pad_voice(part):
    scamp.wait(8.0)  # strings bloom in at bar 3
    for bar_idx, events in enumerate(PAD):
        vol = PAD_VOL[bar_idx]
        for (pitches, length) in events:
            play_chord(part, pitches, vol, length)


def bass_voice(part):
    for bar_idx, events in enumerate(BASS):
        vol = BASS_VOL[bar_idx]
        for (pitch, length) in events:
            part.play_note(pitch, vol, length)


def celesta_voice(part):
    cursor = 0.0
    for (start, pitch, length, vol) in CELESTA:
        gap = start - cursor
        if gap > 0:
            scamp.wait(gap)
        part.play_note(pitch, vol, length)
        cursor = start + length


def timpani_voice(part):
    cursor = 0.0
    for (start, pitch, length, env) in TIMPANI:
        gap = start - cursor
        if gap > 0:
            scamp.wait(gap)
        part.play_note(pitch, env, length)
        cursor = start + length


# --------------------------------------------------------------------------- #
#  Build & render
# --------------------------------------------------------------------------- #
def main():
    s = Session(tempo=TEMPO)
    s.fast_forward_to_beat(1000)

    melody_part  = s.new_silent_part("piano_melody")
    arp_part     = s.new_silent_part("piano_arp")
    pad_part     = s.new_silent_part("strings")
    bass_part    = s.new_silent_part("cello")
    celesta_part = s.new_silent_part("celesta")
    timpani_part = s.new_silent_part("timpani")

    s.start_transcribing()
    s.fork(melody_voice,   args=(melody_part,))
    s.fork(arp_voice,      args=(arp_part,))
    s.fork(pad_voice,      args=(pad_part,))
    s.fork(bass_voice,     args=(bass_part,))
    s.fork(celesta_voice,  args=(celesta_part,))
    s.fork(timpani_voice,  args=(timpani_part,))
    s.wait_for_children_to_finish()
    perf = s.stop_transcribing()

    presets = {
        "piano_melody": (0, 0),   # Stereo Grand
        "piano_arp":    (0, 0),   # Stereo Grand
        "strings":       (0, 49),  # Stereo Strings Slow
        "cello":         (0, 42),  # Cello
        "celesta":       (0, 8),   # Celeste
        "timpani":       (0, 47),  # Timpani
    }
    pan = {
        "piano_melody": 0.0,
        "piano_arp":   -0.28,
        "strings":       0.28,
        "cello":         0.0,
        "celesta":       0.45,
        "timpani":       0.0,
    }
    gain_db = {
        "piano_melody": 3.0,
        "piano_arp":   -0.5,
        "strings":       1.0,
        "cello":         0.5,
        "celesta":      -2.0,
        "timpani":       0.0,
    }

    result = render_performance(
        perf, MP3_PATH, midi_path=MIDI_PATH,
        presets=presets, pan=pan, gain_db=gain_db,
    )

    print("=" * 60)
    print("TITLE:    First Light")
    print("DURATION: %.3f s" % result["duration"])
    print("PEAK:     %.3f  (%.2f dBFS)" % (result["peak"], result["peak_dbfs"]))
    print("RMS:      %.2f dBFS" % result["rms_dbfs"])
    print("MP3:      %s" % MP3_PATH)
    print("MIDI:     %s" % MIDI_PATH)
    print("=" * 60)


if __name__ == "__main__":
    main()