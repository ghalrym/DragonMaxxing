#!/usr/bin/env python3
"""The Clockwork Garden — an original cinematic electro-orchestral piece.

Composed with musicpy note/chord primitives and rendered through GeneralUser GS.
100 BPM, 4/4, 92 bars.  The only output of this script is clockwork_garden.mid.
"""
from pathlib import Path
import math
import random
import re

import mido_fix as mido
import musicpy as mp

OUT = Path(__file__).resolve().parent
BPM = 100
TPQ = 480
TOTAL_BARS = 92
TOTAL_BEATS = TOTAL_BARS * 4
random.seed(1701)

# Track construction ---------------------------------------------------------
tracks = {}

def T(name, instrument, channel, volume=80, pan=64, reverb=55, chorus=0):
    tracks[name] = {
        "instrument": instrument, "channel": channel, "volume": volume,
        "pan": pan, "reverb": reverb, "chorus": chorus,
        "notes": [], "cc": [],
    }

T("piano",       0,  0, 91, 58, 55, 5)
T("music_box",  10,  1, 70, 76, 82, 8)
T("warm_pad",  88,  2, 66, 64, 92, 18)
T("strings_l", 48,  3, 73, 35, 78, 8)
T("strings_r", 48,  4, 73, 93, 78, 8)
T("cello",     42,  5, 77, 55, 70, 0)
T("arp",       81,  6, 49, 80, 52, 34)
T("lead_a",    73,  7, 79, 68, 72, 12)
T("lead_b",    40,  8, 82, 69, 80, 18)
T("lead_final",40, 13, 84, 62, 80, 18)
T("saw_double",81, 10, 48, 72, 62, 30)
T("glock",      9, 11, 60, 85, 90, 0)
T("bass",      38, 12, 79, 64, 35, 0)
T("drums",      0,  9, 84, 64, 35, 0)

NOTE_RE = re.compile(r"^([A-G])([#b]?)(-?\d+)$")

def tone(pitch, duration, velocity):
    """Make a musicpy note, explicitly supplying accidental and octave."""
    m = NOTE_RE.match(pitch)
    if not m:
        raise ValueError(pitch)
    pc, accidental, octave = m.groups()
    return mp.note(pc, int(octave), accidental=accidental or None,
                   duration=float(duration), volume=int(velocity))

def phrase(events):
    """Turn (start_beat, pitch, duration, velocity) tuples into a musicpy chord."""
    events = sorted(events, key=lambda e: (e[0], e[1]))
    notes = [tone(p, d, v) for _, p, d, v in events]
    intervals = [float(s) for s, _, _, _ in events]
    return mp.chord(notes, interval=intervals)

def add_phrase(track_name, start, events, humanize=0.0, velocity_jitter=0):
    """Add a musicpy chord/phrase to the timeline, optionally humanized."""
    if not events:
        return
    c = phrase(events)
    tr = tracks[track_name]
    for note_obj, rel in zip(c.notes, c.interval):
        onset = float(start) + float(rel)
        dur = float(note_obj.duration)
        vel = int(note_obj.volume)
        if humanize:
            onset += random.uniform(-humanize, humanize)
            onset = max(0, onset)
        if velocity_jitter:
            vel += random.randint(-velocity_jitter, velocity_jitter)
        vel = max(1, min(127, vel))
        if onset < TOTAL_BEATS:
            tr["notes"].append((onset, min(dur, TOTAL_BEATS - onset),
                                int(note_obj.degree), vel))

def add_chord(track_name, start, pitches, duration, velocity, humanize=0.0):
    add_phrase(track_name, start,
               [(0, p, duration, velocity) for p in pitches],
               humanize=humanize)

def add_cc(track_name, beat, control, value):
    if 0 <= beat <= TOTAL_BEATS:
        tracks[track_name]["cc"].append((float(beat), int(control), int(value)))

def cc_ramp(track_name, control, start, end, v1, v2, steps=12):
    for i in range(steps + 1):
        f = i / steps
        add_cc(track_name, start + (end - start) * f,
               control, round(v1 + (v2 - v1) * f))

# Harmony -------------------------------------------------------------------
# Rich, mostly root-position voicings.  Register stays warm below the lead.
VOICINGS = {
    "Dm9":       ["D3", "A3", "C4", "E4", "F4"],
    "Dm":        ["D3", "A3", "D4", "F4", "A4"],
    "Dm/C":      ["C3", "A3", "D4", "E4", "F4"],
    "Bbmaj9":    ["Bb2", "F3", "A3", "C4", "D4"],
    "Bbmaj7":    ["Bb2", "F3", "A3", "D4", "F4"],
    "A7":        ["A2", "E3", "G3", "C#4", "E4"],
    "A7sus":     ["A2", "E3", "G3", "D4", "E4"],
    "Gm9":       ["G2", "D3", "F3", "A3", "Bb3"],
    "Cadd9":     ["C3", "G3", "D4", "E4", "G4"],
    "Fmaj7":     ["F3", "C4", "E4", "A4", "C5"],
    "F/A":       ["A2", "F3", "C4", "E4", "A4"],
    "Am7":       ["A2", "E3", "G3", "C4", "E4"],
    "Em7b5":     ["E3", "Bb3", "D4", "G4"],
    "Dmaj9":     ["D3", "A3", "C#4", "E4", "F#4"],
    "Dadd9":     ["D3", "A3", "E4", "F#4", "A4"],
    "Dmaj9/F#":  ["F#3", "A3", "D4", "E4", "F#4"],
    "Gmaj9":     ["G2", "D3", "F#3", "A3", "B3"],
}
ROOTS = {
    "Dm9": "D2", "Dm": "D2", "Dm/C": "C2", "Bbmaj9": "Bb1",
    "Bbmaj7": "Bb1", "A7": "A1", "A7sus": "A1", "Gm9": "G1",
    "Cadd9": "C2", "Fmaj7": "F1", "F/A": "A1", "Am7": "A1",
    "Em7b5": "E1", "Dmaj9": "D2", "Dadd9": "D2",
    "Dmaj9/F#": "F#1", "Gmaj9": "G1",
}

harmony = ["Dm9"] * TOTAL_BARS

def put(start_bar, chords):
    for i, c in enumerate(chords):
        harmony[start_bar - 1 + i] = c

put(1,  ["Dm9", "Dm/C", "Bbmaj9", "A7", "Gm9", "Bbmaj9", "Cadd9-A7", "Dm9"])
put(9,  ["Dm9", "Dm/C", "Bbmaj9", "A7", "Gm9", "Bbmaj9", "Cadd9-A7", "Dm9"] * 2)
put(25, ["Bbmaj9", "Cadd9", "F/A", "Am7", "Gm9", "Bbmaj9", "Cadd9-A7", "Dm9",
         "Bbmaj9", "Cadd9", "Dm9", "F/A", "Gm9", "Em7b5-A7", "Dm9", "A7"])
put(41, ["Dm9", "Dm/C", "Bbmaj9", "F/A", "Gm9", "Bbmaj9", "Cadd9-A7sus-A7", "Dm9"])
put(49, ["Dm9", "Dm/C", "Bbmaj9", "A7", "Gm9", "Bbmaj9", "Cadd9-A7", "Dm9",
         "Bbmaj9", "Cadd9", "Fmaj7", "Cadd9", "Gm9", "Em7b5-A7", "Bbmaj9-Cadd9", "A7"])
put(65, ["Bbmaj9", "Cadd9", "F/A", "Am7", "Gm9", "Bbmaj9", "Cadd9-A7", "Dm9",
         "Bbmaj9", "Cadd9", "Dm9", "F/A", "Gm9", "Em7b5-A7", "Dm9", "A7"])
put(81, ["Bbmaj9", "Cadd9", "Gm9", "A7",
         "Dmaj9", "Dmaj9/F#", "Gmaj9", "A7", "Dmaj9", "Gmaj9-A7", "Dmaj9", "Dadd9"])

def chord_segments(bar):
    names = harmony[bar].split("-")
    seg = 4.0 / len(names)
    return [(bar * 4 + i * seg, name, seg) for i, name in enumerate(names)]

def section_intensity(bar):
    """0-based bar -> approximate arrangement intensity."""
    if bar < 8: return 0.35
    if bar < 24: return 0.60 if bar >= 12 else 0.48
    if bar < 40: return 0.80
    if bar < 48: return 0.32
    if bar < 56: return 0.62
    if bar < 64: return 0.86
    if bar < 80: return 1.0
    if bar < 84: return 0.55
    return 0.34

# Pads and strings -----------------------------------------------------------
for bar in range(TOTAL_BARS):
    intensity = section_intensity(bar)
    for start, name, dur in chord_segments(bar):
        voicing = VOICINGS[name]
        pad_vel = int(33 + 17 * intensity)
        add_chord("warm_pad", start, voicing, dur + 0.16, pad_vel, humanize=0.008)
        # Strings enter gradually after the opening, then carry the larger sections.
        if bar >= 8 and bar < 89:
            if bar < 12:
                svel = 34
            elif 40 <= bar < 48:
                svel = 36
            elif bar >= 84:
                svel = 43
            else:
                svel = int(42 + 23 * intensity)
            add_chord("strings_l", start, voicing, dur + 0.10, svel, humanize=0.018)
            # Slightly different spacing on the right avoids a mono block.
            right = voicing[1:] + [voicing[0]]
            add_chord("strings_r", start + 0.025, right, dur + 0.08, svel - 3,
                      humanize=0.018)
        if bar in (40, 44, 47, 80, 84) and name in VOICINGS:
            root = ROOTS[name]
            add_phrase("cello", start, [(0, root, dur, 54 + int(10 * intensity))])

cc_ramp("warm_pad", 11, 0, 28, 24, 88, 24)
cc_ramp("warm_pad", 11, 164, 192, 80, 98, 16)
cc_ramp("warm_pad", 11, 328, 360, 90, 62, 20)
for nm in ("strings_l", "strings_r"):
    add_cc(nm, 0, 1, 20)
    cc_ramp(nm, 11, 28, 48, 35, 82, 12)
    cc_ramp(nm, 11, 160, 192, 55, 96, 16)
    cc_ramp(nm, 11, 324, 356, 90, 52, 18)
add_cc("lead_b", 0, 1, 38)
add_cc("lead_final", 0, 1, 45)
add_cc("saw_double", 0, 1, 12)

# Main theme ----------------------------------------------------------------
A_THEME = [
    [(0, "A4", 1.5, 76), (1.5, "D5", .5, 72), (2, "E5", 1, 78), (3, "F5", 1, 82)],
    [(0, "F5", 1.5, 84), (1.5, "E5", .5, 76), (2, "D5", 1, 78), (3, "C5", 1, 72)],
    [(0, "D5", 1, 76), (1, "C5", .5, 70), (1.5, "D5", .5, 74), (2, "F5", 2, 84)],
    [(0, "E5", 1.5, 84), (1.5, "C#5", .5, 74), (2, "E5", 1, 80), (3, "A4", 1, 68)],
    [(0, "Bb4", 1.5, 76), (1.5, "D5", .5, 74), (2, "F5", 1, 80), (3, "G5", 1, 84)],
    [(0, "A5", 1.5, 88), (1.5, "F5", .5, 78), (2, "D5", 1, 76), (3, "C5", 1, 72)],
    [(0, "E5", 1, 80), (1, "D5", 1, 76), (2, "C#5", 2, 82)],
    [(0, "D5", 4, 80)],
]
B_THEME = [
    [(0, "F5", 2, 82), (2, "G5", 1, 84), (3, "A5", 1, 88)],
    [(0, "G5", 3, 90), (3, "E5", 1, 80)],
    [(0, "F5", 1.5, 82), (1.5, "A5", .5, 84), (2, "G5", 1, 86), (3, "E5", 1, 80)],
    [(0, "E5", 3, 86), (3, "D5", 1, 76)],
    [(0, "D5", 1, 76), (1, "F5", 1, 80), (2, "G5", 2, 86)],
    [(0, "A5", 2, 88), (2, "F5", 1, 82), (3, "D5", 1, 76)],
    [(0, "G5", 1, 84), (1, "E5", 1, 80), (2, "C#6", 2, 92)],
    [(0, "D6", 4, 94)],
    [(0, "D6", 1.5, 94), (1.5, "C6", .5, 88), (2, "A5", 2, 88)],
    [(0, "G5", 2, 84), (2, "A5", 1, 86), (3, "G5", 1, 82)],
    [(0, "A5", 1.5, 88), (1.5, "F5", .5, 80), (2, "E5", 1, 82), (3, "D5", 1, 76)],
    [(0, "C6", 2, 88), (2, "A5", 2, 86)],
    [(0, "Bb5", 1.5, 90), (1.5, "A5", .5, 86), (2, "G5", 1, 84), (3, "F5", 1, 80)],
    [(0, "E5", 1, 80), (1, "G5", 1, 82), (2, "C#6", 2, 92)],
    [(0, "D6", 4, 96)],
    [(0, "C#6", 2, 92), (2, "A5", 1, 84), (3, "E5", 1, 78)],
]

def add_theme(track_name, start_bar, theme, velocity_scale=1.0, humanize=0.012):
    for i, events in enumerate(theme):
        ev = [(s, p, d, round(v * velocity_scale)) for s, p, d, v in events]
        add_phrase(track_name, (start_bar - 1 + i) * 4, ev, humanize=humanize,
                   velocity_jitter=3)

# Opening: the first theme as a half-remembered music-box melody.
INTRO_THEME = [
    [(0, "A4", 1.5, 62), (1.5, "D5", .5, 58), (2, "E5", 2, 63)],
    [(0, "F5", 2, 65), (2, "E5", 1, 60), (3, "D5", 1, 59)],
    [(0, "C5", 1, 57), (1, "D5", 1, 60), (2, "F5", 2, 64)],
    [(0, "E5", 1.5, 63), (1.5, "C#5", .5, 57), (2, "A4", 2, 58)],
    [(0, "Bb4", 1.5, 60), (1.5, "D5", .5, 58), (2, "F5", 2, 63)],
    [(0, "D5", 2, 62), (2, "C5", 1, 58), (3, "A4", 1, 55)],
    [(0, "E5", 1, 60), (1, "D5", 1, 59), (2, "C#5", 2, 62)],
    [(0, "D5", 4, 62), (2, "A5", 2, 44)],
]
add_theme("music_box", 1, INTRO_THEME, humanize=0.016)
add_theme("lead_a", 9, A_THEME, velocity_scale=0.93)
# Second statement opens out and leads directly into the B theme.
a2 = [list(x) for x in A_THEME]
a2[7] = [(0, "D5", 1.5, 82), (1.5, "E5", .5, 78), (2, "F5", 2, 86)]
add_theme("lead_a", 17, a2, velocity_scale=0.99)
add_theme("lead_b", 25, B_THEME, velocity_scale=0.94, humanize=0.018)

# Breakdown: the A theme returns on piano, fragile and unadorned.
add_theme("piano", 41, A_THEME, velocity_scale=0.65, humanize=0.025)
# Build: flute + piano, then a new climbing phrase.
add_theme("lead_a", 49, A_THEME, velocity_scale=1.02)
add_theme("piano", 49, A_THEME, velocity_scale=0.40, humanize=0.02)
RISE = [
    [(0, "F5", 1, 82), (1, "G5", 1, 84), (2, "A5", 2, 88)],
    [(0, "G5", 2, 88), (2, "E5", 1, 82), (3, "G5", 1, 84)],
    [(0, "A5", 1.5, 90), (1.5, "G5", .5, 84), (2, "F5", 1, 84), (3, "A5", 1, 88)],
    [(0, "G5", 2, 88), (2, "E5", 2, 82)],
    [(0, "Bb5", 1.5, 92), (1.5, "A5", .5, 86), (2, "G5", 1, 86), (3, "F5", 1, 82)],
    [(0, "E5", 1, 82), (1, "G5", 1, 84), (2, "C#6", 2, 94)],
    [(0, "D6", 2, 96), (2, "C6", 2, 92)],
    [(0, "C#6", 2, 94), (2, "A5", 1, 86), (3, "E5", 1, 80)],
]
add_theme("lead_a", 57, RISE, velocity_scale=1.02, humanize=0.014)

# Finale: both lead voices, with the violin carrying the familiar B theme.
add_theme("lead_final", 65, B_THEME, velocity_scale=1.06, humanize=0.014)
add_theme("saw_double", 65, B_THEME, velocity_scale=0.70, humanize=0.009)

# Coda: the opening motif, now in D major; one last high music-box ascent.
OUTRO_THEME = [
    [(0, "A4", 1.5, 62), (1.5, "D5", .5, 58), (2, "E5", 1, 62), (3, "F#5", 1, 65)],
    [(0, "F#5", 1.5, 65), (1.5, "E5", .5, 59), (2, "D5", 1, 61), (3, "C#5", 1, 57)],
    [(0, "D5", 1, 60), (1, "F#5", 1, 62), (2, "B5", 2, 67)],
    [(0, "A5", 1, 66), (1, "G5", .5, 60), (1.5, "E5", .5, 60), (2, "C#5", 2, 63)],
    [(0, "D5", 1.5, 62), (1.5, "E5", .5, 58), (2, "F#5", 2, 65)],
    [(0, "E5", 1, 59), (1, "F#5", 1, 61), (2, "E5", 2, 62)],
    [(0, "D5", 1, 61), (1, "F#5", 1, 63), (2, "A5", 1, 65), (3, "D6", 1, 68)],
    [(0, "D6", 4, 65), (0, "A5", 4, 43)],
]
add_theme("music_box", 81, OUTRO_THEME, humanize=0.017)
add_theme("piano", 85, OUTRO_THEME[4:], velocity_scale=0.48, humanize=0.024)

# Piano figuration -----------------------------------------------------------
# Broken voicings in the opening; subtle off-beat support under the themes.
for bar in range(TOTAL_BARS):
    if 40 <= bar < 48 or bar < 8 or bar >= 80:
        pattern = [0, 1, 2, 3, 4, 3, 2, 1]
        for start, name, dur in chord_segments(bar):
            pitches = VOICINGS[name]
            arp_pitches = [p[:-1] + str(int(p[-1]) + 1) for p in pitches]
            count = int(dur * 2)
            ev = []
            for k in range(count):
                idx = pattern[k % len(pattern)]
                beat = k * .5
                vel = 40 + (5 if k % 2 == 0 else 0)
                if bar < 8 or bar >= 80:
                    vel -= 3
                ev.append((beat, arp_pitches[idx], .43, vel))
            add_phrase("piano", start, ev, humanize=0.012, velocity_jitter=3)
            if bar < 8 or bar >= 80:
                root = ROOTS[name]
                add_phrase("piano", start, [(0, root, 1.7, 43)], humanize=0.008)
    elif bar < 64:
        # Two soft chord taps per bar, leaving room for bass and drums.
        for start, name, dur in chord_segments(bar):
            pitches = VOICINGS[name][1:4]
            add_chord("piano", start, pitches, min(1.4, dur), 28)
            if dur >= 4:
                add_chord("piano", start + 2, pitches, .8, 25)

# Synth arpeggio: eighths in A, sixteenths in B/finale, with register changes.
for bar in range(8, 80):
    if 40 <= bar < 44:
        continue
    intensity = section_intensity(bar)
    for start, name, dur in chord_segments(bar):
        base = VOICINGS[name]
        # Move the pattern high enough to read as a clockwork mechanism.
        pitches = [p[:-1] + str(int(p[-1]) + 1) for p in base]
        pitches = (pitches + [pitches[-1][:-1] + str(int(pitches[-1][-1]) + 1)])
        pattern = [0, 2, 1, 3, 2, 4, 3, 5, 4, 2, 3, 1]
        step = .25 if intensity >= .78 else .5
        count = max(1, int(dur / step))
        ev = []
        for k in range(count):
            beat = k * step
            idx = pattern[k % len(pattern)] % len(pitches)
            accent = 4 if (beat % 1 == 0) else 0
            vel = int(26 + 19 * intensity + accent)
            ev.append((beat, pitches[idx], step * .72, vel))
        add_phrase("arp", start, ev, humanize=0.004, velocity_jitter=2)

# Bass -----------------------------------------------------------------------
for bar in range(8, 85):
    if 40 <= bar < 48:
        continue
    intensity = section_intensity(bar)
    for start, name, dur in chord_segments(bar):
        root = ROOTS[name]
        octave = root[:-1] + str(int(root[-1]) + 1)
        fifth = VOICINGS[name][1]
        # Keep the fifth in the bass register.
        while int(fifth[-1]) > 2:
            fifth = fifth[:-1] + str(int(fifth[-1]) - 1)
        if intensity < .7:
            ev = [(0, root, .72, 66), (1, root, .38, 54),
                  (1.5, root, .40, 57), (2, root, .72, 64),
                  (3, fifth, .38, 52), (3.5, octave, .42, 58)]
        else:
            ev = [(0, root, .40, 70), (.5, root, .25, 48),
                  (1, root, .38, 59), (1.5, octave, .32, 54),
                  (2, root, .40, 67), (2.5, root, .25, 48),
                  (3, fifth, .38, 57), (3.5, octave, .38, 61)]
        ev = [e for e in ev if e[0] < dur]
        add_phrase("bass", start, ev, humanize=0.006, velocity_jitter=3)

# Glockenspiel answers and section markers.
for bar in (12, 20, 28, 36, 52, 60, 68, 76):
    start = bar * 4 + 3.5
    if bar < len(harmony):
        name = harmony[bar].split("-")[0]
        p = VOICINGS[name][-1]
        p = p[:-1] + str(int(p[-1]) + 2)
        add_phrase("glock", start, [(0, p, .8, 42)])
for bar in (24, 40, 64, 80):
    add_phrase("glock", bar * 4, [(0, "A6", .8, 44), (1, "D7", 1.4, 48)])

# Drums and percussion -------------------------------------------------------
def drum(bar, beat, pitch, velocity, duration=.10):
    add_phrase("drums", bar * 4 + beat, [(0, pitch, duration, velocity)],
               velocity_jitter=2)

def drum_bar(bar, full=False, fill=False):
    # bar is zero-based.  Kick 36, rim 37, snare 38, clap 39, hats 42/46,
    # crash 49, ride 51, toms 45/47/50.
    kick_vel = 78 if full else 66
    drum(bar, 0, "C2", kick_vel)  # musicpy degree 36 = C2 (GM kick)
    drum(bar, 2, "C2", kick_vel - 3)
    if full:
        drum(bar, 2.75, "C2", 54)
    drum(bar, 1, "D2", 66 if full else 53)  # D2 = 38, snare
    drum(bar, 3, "D2", 69 if full else 55)
    if full:
        drum(bar, 1, "Eb2", 45)  # layered clap
        drum(bar, 3, "Eb2", 47)
    for k in range(8):
        beat = k * .5
        vel = (37 if k % 2 == 0 else 29) + (5 if full else 0)
        drum(bar, beat, "F#2", vel, .07)  # F#2 = 42, closed hat
    if full and bar % 2:
        drum(bar, 3.5, "A#2", 42, .22)  # A#2 = 46, open hat
    if full and bar % 2 == 0:
        drum(bar, 0, "C#3", 34, .45)  # C#3 = 49, crash
    if fill:
        for k, (p, v) in enumerate([("A2", 53), ("A2", 56), ("B2", 60), ("C3", 65)]):
            drum(bar, 3 + k * .25, p, v)

# A sections.
for bar in range(8, 24):
    drum_bar(bar, full=(bar >= 16), fill=(bar in (15, 23)))
# B section: confident, uncluttered groove.
for bar in range(24, 40):
    drum_bar(bar, full=True, fill=(bar in (27, 31, 35, 39)))
# Breakdown: distant pulses only.
for bar in (40, 44):
    drum(bar, 0, "C2", 43, .35)
    drum(bar, 2.5, "A2", 36, .25)
# Build and finale.
for bar in range(48, 64):
    drum_bar(bar, full=(bar >= 56), fill=(bar in (51, 55, 59)))
for bar in range(64, 80):
    drum_bar(bar, full=True, fill=(bar in (67, 71, 75, 79)))
# A short outro groove, then silence for the music box.
for bar in range(80, 85):
    drum_bar(bar, full=False, fill=(bar == 83))

# Snare crescendo across bars 63-64.
for k in range(8):
    drum(62, k * .5, "D2", 38 + k * 3, .08)
for k in range(16):
    drum(63, k * .25, "D2", 45 + round(k * 2.5), .07)
# Crash into the final statement.
drum(64, 0, "C#3", 84, .8)
drum(64, 0, "C2", 94, .2)
# Final piano/music-box sonority begins after the drums have gone.

# Expression shaping for the melodies.
for nm, start, end in [("lead_a", 32, 60), ("lead_a", 48, 64),
                       ("lead_a", 192, 256), ("lead_b", 96, 160),
                       ("lead_final", 256, 320), ("saw_double", 256, 320)]:
    cc_ramp(nm, 11, start, end, 70, 100, 20)
add_cc("lead_a", 320, 11, 80)

# MIDI rendering -------------------------------------------------------------
def beat_to_tick(beat):
    return int(round(beat * TPQ))

mid = mido.MidiFile(type=1, ticks_per_beat=TPQ)
meta = mido.MidiTrack()
mid.tracks.append(meta)
meta.append(mido.MetaMessage("track_name", name="The Clockwork Garden", time=0))
meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4,
                             clocks_per_click=24, notated_32nd_notes_per_beat=8,
                             time=0))
meta.append(mido.MetaMessage("key_signature", key="Dm", time=0))
meta.append(mido.MetaMessage("end_of_track", time=beat_to_tick(TOTAL_BEATS)))

for name, tr in tracks.items():
    mt = mido.MidiTrack()
    mid.tracks.append(mt)
    ch = tr["channel"]
    mt.append(mido.MetaMessage("track_name", name=name, time=0))
    if ch != 9:
        mt.append(mido.Message("program_change", program=tr["instrument"],
                               channel=ch, time=0))
    for control, value in ((7, tr["volume"]), (10, tr["pan"]),
                           (91, tr["reverb"]), (93, tr["chorus"]),
                           (11, 100)):
        mt.append(mido.Message("control_change", control=control, value=value,
                               channel=ch, time=0))
    events = []
    # (tick, order, message), order makes note-offs precede note-ons at a boundary.
    for beat, control, value in tr["cc"]:
        events.append((beat_to_tick(beat), 1,
                       mido.Message("control_change", control=control,
                                    value=max(0, min(127, value)), channel=ch)))
    for start, duration, pitch, velocity in tr["notes"]:
        on_tick = beat_to_tick(start)
        off_tick = min(beat_to_tick(TOTAL_BEATS),
                       max(on_tick + 1, beat_to_tick(start + duration)))
        if on_tick >= beat_to_tick(TOTAL_BEATS):
            continue
        events.append((on_tick, 2,
                       mido.Message("note_on", note=int(pitch), velocity=velocity,
                                    channel=ch)))
        events.append((off_tick, 0,
                       mido.Message("note_off", note=int(pitch), velocity=0,
                                    channel=ch)))
    events.sort(key=lambda x: (x[0], x[1]))
    last_tick = 0
    end_tick = beat_to_tick(TOTAL_BEATS)
    for tick, _, msg in events:
        tick = min(tick, end_tick)
        msg.time = tick - last_tick
        mt.append(msg)
        last_tick = tick
    mt.append(mido.MetaMessage("end_of_track", time=end_tick - last_tick))

path = OUT / "clockwork_garden.mid"
mid.save(path)
print(f"Wrote {path}")
print(f"Bars: {TOTAL_BARS}; beats: {TOTAL_BEATS}; nominal duration: {TOTAL_BEATS * 60 / BPM:.3f}s")
print("Tracks:", ", ".join(tracks))
print("Notes:", sum(len(t['notes']) for t in tracks.values()))