#!/usr/bin/env python3
"""Ashes of the Dragon -- an original 84-bar song in D minor.

Composed and rendered with musicpy (Rainbow-Dreamer/musicpy).

    Intro        bars  1- 8   Dm Dm Bb Bb | F F C C        bare piano arps
    Verse 1      bars  9-24   Dm Bb F C ...                violin enters
    Pre-chorus   bars 25-28   Gm Gm A A                    drums enter
    Chorus 1     bars 29-36   Dm F Bb C | Dm F Gm A        strings/brass
    Verse 2      bars 37-52   (verse 1, lead octave up)
    Pre-chorus 2 bars 53-56   Gm A F A
    Chorus 2     bars 57-64   (chorus 1)
    Bridge       bars 65-72   F Em Dm Cm | Bb A Dm A       half-time
    Final chorus bars 73-80   (chorus 1, lead octave up)
    Outro        bars 81-84   Dm Bb F Dm                   fade to ash

4/4, 96 BPM -> 336 beats -> 210.0 s (3:30).

Run headlessly:  SDL_AUDIODRIVER=dummy python ashes_of_the_dragon.py
Then render:     .../render_midi.py ashes_of_the_dragon.mid ashes_of_the_dragon.mp3
"""

import os
import random

from musicpy import P, chord, note, scale, write

# ----------------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------------
BPM = 96
BEATS_PER_BAR = 4
MU = 0.25  # musicpy duration unit: 0.25 == one quarter note (1 beat)

QUALITIES = {
    "maj": [0, 4, 7],
    "min": [0, 3, 7],
    "maj7": [0, 4, 7, 11],
    "min7": [0, 3, 7, 10],
    "dom7": [0, 4, 10],
    "minmaj7": [0, 3, 7, 11],
    "sus4": [0, 5, 7],
    "dim": [0, 3, 6],
}

CHORDS = {
    "Dm": ("D", 4, "min"),
    "Dm7": ("D", 4, "min7"),
    "Bb": ("Bb", 4, "maj"),
    "Bb7": ("Bb", 4, "dom7"),
    "F": ("F", 4, "maj"),
    "Fmaj7": ("F", 4, "maj7"),
    "C": ("C", 4, "maj"),
    "Gm": ("G", 4, "min"),
    "A": ("A", 4, "maj"),   # A major -> C# leading tone
    "Am": ("A", 4, "min"),
    "Em": ("E", 4, "min"),
    "Cm": ("C", 4, "min"),  # borrowed flat-VI colour for the bridge
}

PROGRESSION = (
    ["Dm", "Dm", "Bb", "Bb", "F", "F", "C", "C"]                          # 1-8
    + ["Dm", "Dm", "Bb", "Bb", "F", "F", "C", "C",
       "Dm", "Dm", "Bb", "Bb", "F", "Em", "Dm", "A"]                     # 9-24
    + ["Gm", "Gm", "A", "A"]                                             # 25-28
    + ["Dm", "F", "Bb", "C", "Dm", "F", "Gm", "A"]                       # 29-36
    + ["Dm", "Dm", "Bb", "Bb", "F", "F", "C", "C",
       "Dm", "Dm", "Bb", "Bb", "F", "Em", "Dm", "A"]                     # 37-52
    + ["Gm", "A", "F", "A"]                                              # 53-56
    + ["Dm", "F", "Bb", "C", "Dm", "F", "Gm", "A"]                       # 57-64
    + ["F", "Em", "Dm", "Cm", "Bb", "A", "Dm", "A"]                      # 65-72
    + ["Dm", "F", "Bb", "C", "Dm", "F", "Gm", "A"]                       # 73-80
    + ["Dm", "Bb", "F", "Dm"]                                            # 81-84
)
assert len(PROGRESSION) == 84, len(PROGRESSION)

CHROMATIC = ["C", "C#", "D", "Eb", "E", "F",
             "F#", "G", "Ab", "A", "Bb", "B"]

_rng = random.Random(20240713)  # deterministic velocity humanisation


def chord_midis(key):
    """MIDI numbers of the chord tones, root in octave 4, ascending."""
    root_name, root_oct, quality = CHORDS[key]
    root_midi = note(root_name, root_oct).degree  # parsed via musicpy
    return [root_midi + step for step in QUALITIES[quality]]


def midi_to_name(midi):
    return CHROMATIC[midi % 12], midi // 12 - 1


def ev(midi, start_beat, dur_beats, vel):
    """Event tuple (name, octave, start_beat, dur_beats, velocity)."""
    name, octv = midi_to_name(midi)
    return (name, octv, float(start_beat), float(dur_beats), int(vel))


def bar_start(bar):  # 1-indexed bar -> absolute beat offset
    return (bar - 1) * BEATS_PER_BAR


def mk_track(events, channel=None):
    """Build a musicpy chord() from (name, oct, start, dur, vel) events.

    musicpy stores *gaps after* each note, so events are rebased to the
    first event (start 0) and the absolute first start is returned for the
    piece's start_times.
    """
    if not events:
        return chord([note("D", 4, duration=MU, volume=1, channel=channel)],
                     interval=[MU]), 0.0
    events = sorted(events, key=lambda e: (e[2], -e[3]))
    first = events[0][2]
    notes, intervals = [], []
    for i, (name, octv, start, dur, vel) in enumerate(events):
        if channel != 9:  # keep drum hits exact; humanise the rest
            vel = max(25, min(110, vel + _rng.randint(-3, 3)))
        # Master velocity trim: keeps the mix under 0 dBFS (no clipping).
        vel = max(15, int(round(vel * 0.78)))
        notes.append(note(name, octv, duration=dur * MU,
                          volume=vel, channel=channel))
        if i + 1 < len(events):
            intervals.append(max(0.0, events[i + 1][2] - start) * MU)
        else:
            intervals.append(MU)  # unused: no following note
    return chord(notes, interval=intervals), first


def place_phrase(bars, first_bar, oct_shift=0, vel_delta=0):
    """Place a phrase: list of bars, each a list of (name, oct, offset, dur, vel)."""
    evs = []
    for j, bar_notes in enumerate(bars):
        base = bar_start(first_bar + j)
        for name, octv, off, dur, vel in bar_notes:
            evs.append((name, octv + oct_shift, base + off,
                        dur, vel + vel_delta))
    return evs


# ----------------------------------------------------------------------------
# Lead melodies: list of bars, each a list of (name, octave, offset, dur, vel)
# ----------------------------------------------------------------------------
VERSE_A = [  # Dm Dm Bb Bb
    [("D", 5, 0.0, 1.5, 78), ("F", 5, 1.5, 1.0, 76), ("A", 4, 2.5, 1.5, 74)],
    [("F", 5, 0.0, 2.0, 78), ("E", 5, 2.0, 1.0, 74), ("D", 5, 3.0, 1.0, 76)],
    [("Bb", 4, 0.0, 1.5, 76), ("D", 5, 1.5, 1.0, 78), ("F", 5, 2.5, 1.5, 74)],
    [("D", 5, 0.0, 1.0, 78), ("C", 5, 1.0, 1.0, 74), ("Bb", 4, 2.0, 2.0, 76)],
]
VERSE_B = [  # F F C C
    [("F", 5, 0.0, 1.5, 78), ("A", 5, 1.5, 1.5, 80), ("G", 5, 3.0, 1.0, 76)],
    [("F", 5, 0.0, 2.0, 78), ("E", 5, 2.0, 1.0, 74), ("D", 5, 3.0, 1.0, 76)],
    [("E", 5, 0.0, 1.5, 78), ("G", 5, 1.5, 1.5, 76), ("A", 5, 3.0, 1.0, 74)],
    [("G", 5, 0.0, 1.0, 76), ("F", 5, 1.0, 1.0, 74), ("E", 5, 2.0, 2.0, 76)],
]
VERSE_C = [  # Dm Dm Bb Bb (variation)
    [("A", 5, 0.0, 1.0, 78), ("F", 5, 1.0, 1.0, 76),
     ("D", 5, 2.0, 1.0, 76), ("F", 5, 3.0, 1.0, 74)],
    [("E", 5, 0.0, 2.0, 78), ("C", 5, 2.0, 2.0, 74)],
    [("D", 5, 0.0, 1.5, 78), ("Bb", 4, 1.5, 1.5, 76), ("G", 4, 3.0, 1.0, 74)],
    [("A", 4, 0.0, 1.0, 74), ("Bb", 4, 1.0, 1.0, 74), ("C", 5, 2.0, 2.0, 76)],
]
VERSE_D = [  # F Em Dm A (turnaround)
    [("F", 5, 0.0, 2.0, 78), ("E", 5, 2.0, 1.0, 74), ("D", 5, 3.0, 1.0, 76)],
    [("E", 5, 0.0, 1.5, 78), ("B", 4, 1.5, 1.5, 74), ("D", 5, 3.0, 1.0, 76)],
    [("D", 5, 0.0, 1.0, 78), ("C", 5, 1.0, 1.0, 74),
     ("Bb", 4, 2.0, 1.0, 74), ("A", 4, 3.0, 1.0, 76)],
    [("C#", 5, 0.0, 1.0, 80), ("E", 5, 1.0, 1.0, 78), ("A", 5, 2.0, 2.0, 82)],
]
PRE = [  # Gm Gm A A -- rising
    [("D", 5, 0.0, 1.0, 84), ("F", 5, 1.0, 1.0, 84),
     ("G", 5, 2.0, 1.0, 84), ("A", 5, 3.0, 1.0, 86)],
    [("Bb", 5, 0.0, 1.0, 86), ("A", 5, 1.0, 1.0, 84),
     ("G", 5, 2.0, 1.0, 84), ("F", 5, 3.0, 1.0, 84)],
    [("E", 5, 0.0, 1.0, 80), ("C#", 5, 1.0, 1.0, 78),
     ("E", 5, 2.0, 1.0, 78), ("A", 5, 3.0, 1.0, 82)],
    [("C#", 5, 0.0, 0.5, 88), ("E", 5, 0.5, 0.5, 88),
     ("A", 5, 1.0, 1.5, 90), ("G", 5, 2.5, 1.5, 86)],
]
PRE2_TAIL = [  # bars 55-56 over F, A
    [("F", 5, 0.0, 1.0, 84), ("A", 5, 1.0, 1.0, 86), ("C", 6, 2.0, 2.0, 88)],
    [("C#", 5, 0.0, 1.0, 86), ("E", 5, 1.0, 1.0, 84), ("A", 5, 2.0, 2.0, 90)],
]
CHORUS = [  # Dm F Bb C | Dm F Gm A -- anthemic long notes
    [("D", 5, 0.0, 2.0, 88), ("A", 5, 2.0, 2.0, 90)],
    [("F", 5, 0.0, 2.0, 88), ("C", 6, 2.0, 2.0, 92)],
    [("Bb", 5, 0.0, 1.5, 88), ("F", 5, 1.5, 1.5, 84), ("D", 5, 3.0, 1.0, 86)],
    [("E", 5, 0.0, 1.0, 86), ("G", 5, 1.0, 1.0, 88), ("C", 6, 2.0, 2.0, 92)],
    [("D", 5, 0.0, 2.0, 88), ("F", 5, 2.0, 2.0, 90)],
    [("A", 5, 0.0, 1.5, 86), ("G", 5, 1.5, 1.5, 84), ("F", 5, 3.0, 1.0, 84)],
    [("G", 5, 0.0, 2.0, 88), ("D", 6, 2.0, 2.0, 92)],
    [("E", 5, 0.0, 1.0, 86), ("C#", 5, 1.0, 1.0, 84), ("A", 5, 2.0, 2.0, 92)],
]
BRIDGE = [  # F Em Dm Cm | Bb A Dm A -- half-time, contemplative
    [("F", 5, 0.0, 3.0, 74), ("E", 5, 3.0, 1.0, 70)],
    [("G", 5, 0.0, 3.0, 74), ("B", 4, 3.0, 1.0, 70)],
    [("D", 5, 0.0, 3.0, 74), ("A", 4, 3.0, 1.0, 70)],
    [("Eb", 5, 0.0, 3.0, 74), ("C", 5, 3.0, 1.0, 70)],
    [("Bb", 4, 0.0, 3.0, 72), ("F", 4, 3.0, 1.0, 70)],
    [("C#", 5, 0.0, 3.0, 74), ("E", 5, 3.0, 1.0, 70)],
    [("D", 5, 0.0, 2.0, 74), ("A", 4, 2.0, 2.0, 72)],
    [("E", 5, 0.0, 2.0, 74), ("A", 5, 2.0, 2.0, 76)],
]
INTRO_LEAD = [  # bars 5-8, violin joins softly
    [("F", 5, 0.0, 2.0, 62), ("A", 5, 2.0, 2.0, 62)],
    [("G", 5, 0.0, 2.0, 62), ("F", 5, 2.0, 2.0, 62)],
    [("C", 6, 0.0, 2.0, 62), ("A", 5, 2.0, 2.0, 62)],
    [("G", 5, 0.0, 2.0, 62), ("F", 5, 2.0, 2.0, 62)],
]
OUTRO_LEAD = [  # bars 81-84, whole notes
    [("D", 5, 0.0, 3.7, 72)],
    [("Bb", 4, 0.0, 3.7, 70)],
    [("F", 5, 0.0, 3.7, 72)],
    [("D", 5, 0.0, 3.7, 74)],
]

VERSE_PHRASES = [VERSE_A, VERSE_B, VERSE_C, VERSE_D]


# ----------------------------------------------------------------------------
# Piano
# ----------------------------------------------------------------------------
def piano_arpeggio(key, bar, vel, slow=False):
    tones = chord_midis(key)
    root3, t1, t2, root4 = tones[0] - 12, tones[1], tones[2], tones[0]
    base = bar_start(bar)
    if slow:  # outro: quarter-note arpeggio
        return [ev(m, base + i * 1.0, 0.9, vel)
                for i, m in enumerate([root3, t1, t2, root4])]
    seq = [root3, t1, t2, root4, t1, t2, root4, t2]  # 8th-note figure
    return [ev(m, base + i * 0.5, 0.45, vel) for i, m in enumerate(seq)]


def piano_block(key, bar, vel, quarters=False):
    tones = chord_midis(key)
    base = bar_start(bar)
    if quarters:  # pre-chorus: driving quarter-note stabs
        return [ev(m, base + b, 0.7, vel)
                for b in range(BEATS_PER_BAR) for m in tones]
    return ([ev(m, base, 1.3, vel) for m in tones]
            + [ev(m, base + 2.0, 1.3, vel) for m in tones]
            + [ev(tones[-1], base + 3.5, 0.35, vel - 12)])


def piano_bridge(key, bar, vel):
    tones = chord_midis(key)
    base = bar_start(bar)
    return ([ev(m, base, 3.2, vel) for m in tones]
            + [ev(tones[-1], base + 3.0, 0.7, vel - 8)])


def build_piano():
    evs = []
    for bar, key in enumerate(PROGRESSION, start=1):
        if bar <= 8:
            evs += piano_arpeggio(key, bar, vel=62)
        elif 9 <= bar <= 24 or 37 <= bar <= 52:
            evs += piano_block(key, bar, vel=72)
        elif 25 <= bar <= 28 or 53 <= bar <= 56:
            evs += piano_block(key, bar, vel=78, quarters=True)
        elif 29 <= bar <= 36 or 57 <= bar <= 64 or 73 <= bar <= 80:
            evs += piano_arpeggio(key, bar, vel=82)
        elif 65 <= bar <= 72:
            evs += piano_bridge(key, bar, vel=66)
        else:  # outro
            evs += piano_arpeggio(key, bar, vel=55, slow=True)
    return mk_track(evs, channel=0)


# ----------------------------------------------------------------------------
# Pad + Strings
# ----------------------------------------------------------------------------
def build_pad():
    evs = []
    for bar, key in enumerate(PROGRESSION, start=1):
        if bar <= 2:  # bare piano for the first two bars
            continue
        tones = chord_midis(key)
        voicing = [tones[0] - 12] + tones[1:]          # root below, tones above
        if bar <= 8:
            vel = 48
        elif 25 <= bar <= 28 or 53 <= bar <= 56:
            vel = 58
        elif 29 <= bar <= 36 or 57 <= bar <= 64 or 73 <= bar <= 80:
            vel = 62
        elif 65 <= bar <= 72:
            vel = 50
        elif bar >= 81:
            vel = 46
        else:
            vel = 52
        evs += [ev(m, bar_start(bar), 3.7, vel) for m in voicing]
    return mk_track(evs, channel=1)


def build_strings():
    evs = []
    for bar, key in enumerate(PROGRESSION, start=1):
        if not (29 <= bar <= 36 or 57 <= bar <= 64
                or 65 <= bar <= 72 or 73 <= bar <= 80):
            continue
        tones = chord_midis(key)
        voicing = tones + [tones[0] + 12]              # full chord, root doubled
        vel = 74 if bar >= 73 else (70 if bar >= 57 else
                                    (62 if bar >= 65 else 70))
        evs += [ev(m, bar_start(bar), 3.7, vel) for m in voicing]
    return mk_track(evs, channel=2)


# ----------------------------------------------------------------------------
# Lead violin
# ----------------------------------------------------------------------------
def build_lead():
    evs = place_phrase(INTRO_LEAD, 5)
    for i, phrase in enumerate(VERSE_PHRASES):         # verse 1: bars 9-24
        evs += place_phrase(phrase, 9 + i * 4)
    evs += place_phrase(PRE, 25)                        # pre-chorus 1
    evs += place_phrase(CHORUS, 29)                     # chorus 1
    for i, phrase in enumerate(VERSE_PHRASES):         # verse 2: bars 37-52
        evs += place_phrase(phrase, 37 + i * 4,
                            oct_shift=1 if i < 3 else 0, vel_delta=2)
    evs += place_phrase(PRE[:2], 53)                    # pre-chorus 2: Gm, A
    evs += place_phrase(PRE2_TAIL, 55)                  # pre-chorus 2: F, A
    evs += place_phrase(CHORUS, 57)                     # chorus 2
    evs += place_phrase(BRIDGE, 65)                     # bridge
    evs += place_phrase(CHORUS[:4], 73, oct_shift=1, vel_delta=2)  # final, up
    evs += place_phrase(CHORUS[4:], 77)                  # final, home octave
    evs += place_phrase(OUTRO_LEAD, 81)                  # outro
    return mk_track(evs, channel=3)


# ----------------------------------------------------------------------------
# Bass
# ----------------------------------------------------------------------------
def build_bass():
    evs = []
    for bar, key in enumerate(PROGRESSION, start=1):
        if bar <= 2:
            continue
        root = chord_midis(key)[0] - 24   # two octaves below the pad root
        base = bar_start(bar)
        if bar <= 8:
            evs += [ev(root, base, 1.8, 62), ev(root, base + 2.0, 1.8, 60)]
        elif 25 <= bar <= 28 or 53 <= bar <= 56:      # driving quarters
            evs += [ev(root, base + b, 0.7, 84) for b in range(BEATS_PER_BAR)]
        elif 29 <= bar <= 36 or 57 <= bar <= 64 or 73 <= bar <= 80:
            evs += [ev(root, base, 1.4, 86),
                    ev(root, base + 1.5, 0.6, 80),
                    ev(root + 7, base + 2.0, 1.4, 84),   # fifth
                    ev(root + 12, base + 3.0, 0.7, 82)]
        elif 65 <= bar <= 72:
            evs += [ev(root, base, 3.4, 70)]
        elif bar >= 81:
            evs += [ev(root, base, 3.5, 66)]
        else:                                          # verses
            evs += [ev(root, base, 1.4, 78),
                    ev(root, base + 1.5, 0.6, 72),
                    ev(root + 7, base + 2.0, 1.4, 76),   # fifth
                    ev(root + 12, base + 3.0, 0.7, 74)]
    return mk_track(evs, channel=4)


# ----------------------------------------------------------------------------
# Drums (channel 9). GM pitches: kick 36, snare 40, clap 38,
# closed hat 42, open hat 46, crash 57. Patterns are lists of
# (16th-step, midi, velocity, duration_beats); step = 0.25 beat.
# ----------------------------------------------------------------------------
KICK, SNARE, CLAP, HAT, OHAT, CRASH = 36, 40, 38, 42, 46, 57


def drum_bar(bar, pattern, crash=False):
    base = bar_start(bar)
    evs = [ev(midi, base + step * 0.25, dur, vel)
           for step, midi, vel, dur in pattern]
    if crash:
        evs.append(ev(CRASH, base, 1.6, 88))
    return evs


def hats_8ths(vel=50):
    return [(s, HAT, vel if s % 4 == 0 else vel - 8, 0.12)
            for s in range(0, 16, 2)]


def hats_16ths():
    return [(s, HAT, 56 if s % 4 == 0 else 44, 0.1) for s in range(16)]


def build_drums():
    evs = []
    for bar in range(25, 29):                           # pre-chorus
        pat = [(0, KICK, 95, 0.22), (4, SNARE, 88, 0.22),
               (8, KICK, 92, 0.22), (12, SNARE, 88, 0.22),
               (4, CLAP, 68, 0.15), (12, CLAP, 68, 0.15),
               (14, OHAT, 55, 0.4)] + hats_8ths(60)
        evs += drum_bar(bar, pat, crash=(bar == 25))
    for bar in range(37, 53):                           # verse 2
        pat = [(0, KICK, 95, 0.22), (8, KICK, 90, 0.22),
               (4, SNARE, 88, 0.22), (12, SNARE, 88, 0.22),
               (4, CLAP, 66, 0.15), (12, CLAP, 66, 0.15),
               (14, OHAT, 55, 0.4)] + hats_8ths(50)
        evs += drum_bar(bar, pat)
    for bar in range(53, 57):                           # pre-chorus 2
        pat = [(0, KICK, 95, 0.22), (4, SNARE, 88, 0.22),
               (8, KICK, 92, 0.22), (12, SNARE, 88, 0.22),
               (4, CLAP, 68, 0.15), (12, CLAP, 68, 0.15),
               (14, OHAT, 55, 0.4)] + hats_8ths(60)
        evs += drum_bar(bar, pat, crash=(bar == 53))
    for bar in range(57, 65):                           # chorus 2
        pat = [(0, KICK, 97, 0.22), (6, KICK, 90, 0.2),
               (8, KICK, 93, 0.22), (14, KICK, 88, 0.2),
               (4, SNARE, 90, 0.22), (12, SNARE, 90, 0.22),
               (4, CLAP, 70, 0.15), (12, CLAP, 70, 0.15),
               (14, OHAT, 56, 0.4)] + hats_16ths()
        evs += drum_bar(bar, pat, crash=(bar % 2 == 1))
    for bar in range(65, 73):                           # bridge, half-time
        pat = [(0, KICK, 92, 0.22), (8, KICK, 88, 0.22),
               (8, SNARE, 84, 0.22),
               (0, HAT, 44, 0.12), (4, HAT, 42, 0.12),
               (8, HAT, 44, 0.12), (12, HAT, 42, 0.12)]
        evs += drum_bar(bar, pat)
    for bar in range(73, 81):                           # final chorus
        pat = [(0, KICK, 98, 0.22), (3, KICK, 88, 0.18),
               (6, KICK, 90, 0.2), (8, KICK, 94, 0.22),
               (14, KICK, 88, 0.2), (4, SNARE, 92, 0.22),
               (12, SNARE, 92, 0.22), (4, CLAP, 72, 0.15),
               (12, CLAP, 72, 0.15), (14, OHAT, 58, 0.4)] + hats_16ths()
        evs += drum_bar(bar, pat, crash=True)
    return mk_track(evs, channel=9)


# ----------------------------------------------------------------------------
# Brass stabs + glockenspiel sparkle
# ----------------------------------------------------------------------------
def build_brass():
    evs = []
    for bar, key in enumerate(PROGRESSION, start=1):
        if not (29 <= bar <= 36 or 57 <= bar <= 64 or 73 <= bar <= 80):
            continue
        tones = chord_midis(key)
        base = bar_start(bar)
        evs += [ev(m, base, 0.85, 82) for m in tones]          # beat 1
        evs += [ev(m, base + 2.0, 0.85, 80) for m in tones]    # beat 3
        evs += [ev(tones[-1], base + 3.5, 0.3, 68)]
    # lift stab on the last pre-chorus bar
    tones = chord_midis("A")
    base = bar_start(28)
    evs += [ev(m, base + 2.0, 0.7, 80) for m in tones]
    evs += [ev(m, base + 3.0, 0.7, 84) for m in tones]
    return mk_track(evs, channel=5)


def build_glock():
    evs = []
    for bar, key in enumerate(PROGRESSION, start=1):
        if not (29 <= bar <= 36 or 57 <= bar <= 64 or 73 <= bar <= 80):
            continue
        tones = [m + 24 for m in chord_midis(key)]  # two octaves up: sparkle
        base = bar_start(bar)
        seq = [tones[1], tones[2], tones[0] + 12, tones[2],
               tones[1], tones[2], tones[0] + 12, tones[2]]
        evs += [ev(m, base + i * 0.5, 0.2, 42) for i, m in enumerate(seq)]
    return mk_track(evs, channel=6)


# ----------------------------------------------------------------------------
# Assemble the piece
# ----------------------------------------------------------------------------
def main():
    # Sanity: confirm the home scale with musicpy and print the plan.
    home = scale("D", "minor")
    print("Home scale:", [str(n) for n in home])
    print("Tonic chord:", home.tonic_chord())
    print(f"Bars: {len(PROGRESSION)}  BPM: {BPM}  "
          f"Beats: {len(PROGRESSION) * BEATS_PER_BAR}  "
          f"Duration: {len(PROGRESSION) * BEATS_PER_BAR * 60 / BPM:.1f} s")

    built = [build_piano(), build_pad(), build_strings(), build_lead(),
             build_bass(), build_drums(), build_brass(), build_glock()]
    piece = P(
        tracks=[trk for trk, _first in built],
        instruments=["Acoustic Grand Piano", "Pad 2 (warm)", "String Ensemble 1",
                     "Violin", "Electric Bass (finger)", "Acoustic Grand Piano",
                     "Trumpet", "Glockenspiel"],
        bpm=BPM,
        channels=[0, 1, 2, 3, 4, 9, 5, 6],
        start_times=[first * MU for _trk, first in built],
        track_names=["Piano", "Pad", "Strings", "Lead Violin", "Bass",
                     "Drums", "Brass", "Glockenspiel"],
    )
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "ashes_of_the_dragon.mid")
    write(piece, bpm=BPM, name=out)
    print("Wrote", out)


if __name__ == "__main__":
    main()
