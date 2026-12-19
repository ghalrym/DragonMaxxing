"""
Lanterns Over Glass Harbor
--------------------------
A 3.5-minute cinematic jazz-fusion / post-rock instrumental composed with musicpy.

Structure (100 bars + ringing coda tail, ~3m 35s):
  A. Harbor Mist       (Bars  0-8)   : D Dorian / D Minor atmospheric ostinato
  B. First Light       (Bars  8-24)  : Lyrical Theme I (Piano, Flute, Rhodes, light groove)
  C. The Departure     (Bars 24-40)  : Full groove build & Bb Lydian -> C7 pre-chorus
  D. Open Water        (Bars 40-56)  : Main soaring anthem in F Major (Tenor Sax, Strings, Horns)
  E. Tidal Shift       (Bars 56-76)  : Half-time harmonic pivot (56-64) + Guitar/Piano solo feature (64-76)
  F. Golden Horizon    (Bars 76-92)  : Modulated grand climax in A Major / F# Minor (+4 semitones)
  G. Still Waters      (Bars 92-101) : Reprise, ritardando (112 -> 62 BPM), Dmaj9(#11) resolution
"""

import os
import math
import random
from pathlib import Path
import musicpy as mp

# Reproducible subtle humanization
RNG = random.Random(42)

OUT_DIR = Path("/home/andrew/.t3/projects/the-dragon-test/runs/music/gemini-4-hydrogen")
MID_PATH = OUT_DIR / "lanterns_over_glass_harbor.mid"


# ---------------------------------------------------------------------------
# Track & Expression Builders
# ---------------------------------------------------------------------------

class TrackBuilder:
    """Accumulates exact bar-timed notes and CC messages for a musicpy track."""

    def __init__(self, name: str, instrument: int, channel: int, pan: int = 50, volume: int = 90):
        self.name = name
        self.instrument = instrument
        self.channel = channel
        self.pan = pan        # 0..100 (musicpy percentage mode)
        self.volume = volume  # 0..100 (musicpy percentage mode)
        self.events = []      # (start_bar, pitch_or_midi, dur_bar, vel)
        self.ccs = []         # (start_bar, control, value)

    def note(self, pitch, start_bar: float, dur_bar: float, vel: int = 85, humanize_time: float = 0.0):
        """Schedule a single note (pitch string like 'D4' or MIDI integer like 36)."""
        st = float(start_bar)
        if humanize_time > 0.0 and st > 0.0:
            st = max(0.0, st + RNG.uniform(-humanize_time, humanize_time))
        v = int(max(1, min(127, round(vel))))
        d = max(1 / 64, float(dur_bar))
        self.events.append((st, pitch, d, v))

    def chord(self, pitches, start_bar: float, dur_bar: float, vel: int = 80,
              strum: float = 0.0, vel_spread: int = 4):
        """Schedule a chord, optionally rolled/strummed upward."""
        for idx, p in enumerate(pitches):
            v = vel + RNG.randint(-vel_spread, vel_spread) if vel_spread > 0 else vel
            self.note(p, start_bar + idx * strum, max(1 / 32, dur_bar - idx * strum * 0.5), v)

    def phrase(self, items, start_bar: float, base_vel: int = 86, legato: float = 0.95,
               humanize_time: float = 0.002):
        """
        Schedule a melodic phrase from a list of (offset_bars, pitch_or_None, dur_bars[, vel_delta]).
        If pitch is None, treated as a rest marker (ignored).
        """
        for item in items:
            if len(item) == 3:
                off, p, dur = item
                dv = 0
            else:
                off, p, dur, dv = item
            if p is None:
                continue
            v = base_vel + dv + RNG.randint(-3, 3)
            self.note(p, start_bar + off, dur * legato, v, humanize_time=humanize_time)

    def cc(self, start_bar: float, control: int, value: int):
        """Schedule a MIDI CC event."""
        self.ccs.append((float(start_bar), int(control), int(max(0, min(127, round(value))))))

    def cc_ramp(self, start_bar: float, end_bar: float, control: int, v_start: int, v_end: int, steps: int = 8):
        """Schedule a smooth linear CC ramp."""
        for i in range(steps + 1):
            t = i / steps
            b = start_bar + t * (end_bar - start_bar)
            val = v_start + t * (v_end - v_start)
            self.cc(b, control, int(round(val)))

    def sustain_bar(self, bar: float, release_at: float = 0.95):
        """Depress sustain pedal at start of bar and lift cleanly before next bar."""
        self.cc(bar + 0.01, 64, 127)
        self.cc(bar + release_at, 64, 0)

    def to_musicpy_chord(self, tempos=None):
        """Compile all scheduled notes into a single musicpy.chord aligned at start_time."""
        if not self.events:
            raise ValueError(f"Track {self.name} has no note events")
        sorted_ev = sorted(self.events, key=lambda e: (e[0], str(e[1])))
        notes = []
        intervals = []
        start0 = sorted_ev[0][0]
        for idx, (st, pitch, dur, vel) in enumerate(sorted_ev):
            if isinstance(pitch, int):
                n = mp.degree_to_note(pitch)
            else:
                n = mp.to_note(pitch)
            n.duration = dur
            n.volume = vel
            notes.append(n)
            if idx < len(sorted_ev) - 1:
                intervals.append(sorted_ev[idx + 1][0] - st)
            else:
                intervals.append(dur)
        return mp.chord(notes, interval=intervals, start_time=0, tempos=tempos), start0


def transpose_note_name(note_str: str, semitones: int) -> str:
    """Transpose a note name like 'D5' or 'Bb3' by semitones."""
    if semitones == 0:
        return note_str
    n = mp.to_note(note_str)
    return str(mp.degree_to_note(n.degree + semitones))


def transpose_list(notes, semitones: int):
    return [transpose_note_name(p, semitones) for p in notes]


# ---------------------------------------------------------------------------
# Harmonic Progressions & Voicing Helpers
# ---------------------------------------------------------------------------

# Each bar maps to (bass_root, chord_tones_mid, upper_extensions)
HARMONY_A = [
    ("D2", ["A2", "E3", "F3", "A3", "C4"], ["E4", "F4", "A4", "C5", "E5"]),      # Dm9
    ("Bb1", ["F2", "C3", "D3", "E3", "A3"], ["D4", "E4", "A4", "C5", "D5"]),     # Bbmaj7(#11)
    ("G1", ["D2", "A2", "Bb2", "D3", "F3"], ["A3", "Bb3", "D4", "F4", "A4"]),    # Gm9
    ("A1", ["E2", "G2", "D3", "E3", "A3"], ["D4", "E4", "G4", "C#5", "E5"]),     # A7sus4 -> A7
]

HARMONY_B = [
    # Bars 8-15
    ("D2", ["A2", "E3", "F3", "C4"], ["F4", "A4", "C5", "E5"]),          # Dm9
    ("C2", ["G2", "D3", "E3", "A3"], ["E4", "G4", "A4", "D5"]),          # C6/9
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("A1", ["E2", "G2", "C3", "E3"], ["C4", "E4", "G4", "B4"]),          # Am7
    ("G1", ["D2", "A2", "Bb2", "F3"], ["Bb3", "D4", "F4", "A4"]),        # Gm9
    ("A1", ["F2", "C3", "E3", "A3"], ["E4", "F4", "A4", "C5"]),          # Fmaj7/A
    ("Eb2", ["Bb2", "F3", "G3", "D4"], ["G4", "A4", "D5", "F5"]),        # Ebmaj7(#11)
    ("A1", ["E2", "G2", "D3", "A3"], ["C#4", "E4", "G4", "Bb4"]),        # A7sus4 -> A7(b9)
    # Bars 16-23
    ("D2", ["A2", "E3", "F3", "C4"], ["F4", "A4", "C5", "E5"]),          # Dm9
    ("E2", ["G2", "C3", "D3", "G3"], ["E4", "G4", "C5", "D5"]),          # C(add9)/E
    ("F2", ["C3", "E3", "G3", "A3"], ["E4", "G4", "A4", "C5"]),          # Fmaj9
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("G1", ["D2", "A2", "Bb2", "F3"], ["Bb3", "D4", "F4", "A4"]),        # Gm9
    ("A1", ["E2", "G2", "C3", "E3"], ["C4", "E4", "G4", "B4"]),          # Am7
    ("Bb1", ["F2", "A2", "D3", "F3"], ["E4", "G4", "A4", "D5"]),         # Bbmaj7 -> C6
    ("A1", ["E2", "G2", "D3", "E3"], ["C#4", "G4", "B4", "E5"]),         # Asus4 -> A7
]

HARMONY_C = [
    # Bars 24-31
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("C2", ["G2", "D3", "E3", "A3"], ["E4", "G4", "A4", "D5"]),          # C6/9
    ("A1", ["E2", "G2", "C3", "D3"], ["C4", "E4", "G4", "B4"]),          # Am7
    ("D2", ["A2", "E3", "F3", "C4"], ["F4", "A4", "C5", "E5"]),          # Dm9
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("G1", ["D2", "A2", "Bb2", "F3"], ["Bb3", "D4", "F4", "A4"]),        # Gm9
    ("A1", ["E2", "G2", "D3", "E3"], ["D4", "E4", "G4", "A4"]),          # A7sus4
    ("A1", ["E2", "G2", "C#3", "Bb3"], ["C#4", "G4", "Bb4", "E5"]),      # A7(b9)
    # Bars 32-39
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("Bb1", ["G2", "C3", "D3", "E3"], ["E4", "G4", "C5", "D5"]),         # C9/Bb
    ("A1", ["E2", "G2", "C3", "D3"], ["C4", "E4", "G4", "B4"]),          # Am7
    ("D2", ["A2", "E3", "F3", "C4"], ["F4", "A4", "C5", "E5"]),          # Dm9
    ("G1", ["D2", "A2", "Bb2", "F3"], ["Bb3", "D4", "F4", "A4"]),        # Gm9
    ("A1", ["F2", "C3", "E3", "A3"], ["E4", "F4", "A4", "C5"]),          # Fmaj7/A
    ("Bb1", ["F2", "A2", "D3", "F3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("C2", ["G2", "Bb2", "D3", "F3"], ["E4", "G4", "Bb4", "D5"]),        # C9sus4 -> C9
]

# Section D (F Major, 16 bars: 40-55) — also transposed +4 semitones for Section F (A Major, 76-91)
HARMONY_D = [
    ("F1", ["C2", "G2", "A2", "E3"], ["A3", "C4", "E4", "G4"]),          # Fmaj9
    ("E2", ["G2", "C3", "D3", "G3"], ["E4", "G4", "C5", "D5"]),          # C(add9)/E
    ("D2", ["A2", "E3", "F3", "C4"], ["F4", "A4", "C5", "E5"]),          # Dm9
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("G1", ["D2", "A2", "Bb2", "F3"], ["Bb3", "D4", "F4", "A4"]),        # Gm9
    ("C2", ["G2", "Bb2", "D3", "F3"], ["E4", "G4", "Bb4", "D5"]),        # C9sus4 -> C9
    ("F1", ["C2", "G2", "A2", "E3"], ["A3", "C4", "E4", "G4"]),          # Fmaj9
    ("A1", ["E2", "G2", "C3", "F#3"], ["C4", "E4", "F#4", "C5"]),        # Am7 -> D7/A
    ("G1", ["D2", "A2", "Bb2", "F3"], ["Bb3", "D4", "F4", "A4"]),        # Gm9
    ("C2", ["G2", "Bb2", "D3", "E3"], ["E4", "G4", "Bb4", "D5"]),        # C9
    ("A1", ["E2", "G2", "C3", "D3"], ["C4", "E4", "G4", "B4"]),          # Am7
    ("D2", ["A2", "E3", "F3", "C4"], ["F4", "A4", "C5", "E5"]),          # Dm9
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # Bbmaj7
    ("Bb1", ["G2", "C3", "D3", "E3"], ["E4", "G4", "C5", "D5"]),         # C9/Bb
    ("A1", ["E2", "G2", "C3", "F3"], ["C4", "E4", "G4", "A4"]),          # Am7 -> Dm7
    ("G1", ["D2", "Bb2", "C3", "F3"], ["Bb3", "D4", "E4", "G4"]),        # Gm9 -> C7sus4
]

HARMONY_E1 = [
    # Bars 56-63: atmospheric pivot to F#m
    ("Eb2", ["Bb2", "F3", "G3", "D4"], ["G4", "A4", "D5", "F5"]),        # Ebmaj7(#11)
    ("C2", ["G2", "D3", "Eb3", "Bb3"], ["Eb4", "G4", "Bb4", "D5"]),      # Cm9
    ("Ab1", ["Eb2", "G2", "Bb2", "C3"], ["C4", "Eb4", "G4", "Bb4"]),     # Abmaj9
    ("G1", ["D2", "F2", "C3", "D3"], ["B3", "D4", "F4", "A4"]),          # G7sus4 -> G9
    ("E2", ["B2", "F#3", "G3", "D4"], ["G4", "B4", "D5", "F#5"]),        # Em9
    ("C2", ["G2", "D3", "E3", "B3"], ["E4", "F#4", "B4", "D5"]),         # Cmaj7(#11)
    ("B1", ["F#2", "C#3", "D3", "A3"], ["D4", "F#4", "A4", "C#5"]),      # Bm9
    ("C#2", ["G#2", "B2", "F#3", "G#3"], ["F4", "B4", "D5", "G#5"]),     # C#7sus4 -> C#7(b9)
]

HARMONY_E2 = [
    # Bars 64-75: 12-bar F#m fusion solo groove
    ("F#1", ["C#2", "G#2", "A2", "E3"], ["A3", "C#4", "E4", "G#4"]),     # F#m9
    ("D2", ["A2", "C#3", "E3", "F#3"], ["F#4", "A4", "C#5", "E5"]),      # Dmaj9
    ("E2", ["B2", "F#3", "G#3", "C#4"], ["G#4", "B4", "C#5", "F#5"]),    # E6/9
    ("C#2", ["G#2", "B2", "E3", "G#3"], ["E4", "G#4", "B4", "D#5"]),     # C#m9

    ("F#1", ["C#2", "G#2", "A2", "E3"], ["A3", "C#4", "E4", "G#4"]),     # F#m9
    ("D2", ["A2", "C#3", "E3", "F#3"], ["F#4", "A4", "C#5", "E5"]),      # Dmaj9
    ("E2", ["B2", "F#3", "G#3", "C#4"], ["G#4", "B4", "C#5", "F#5"]),    # E6/9
    ("C#2", ["G#2", "B2", "E3", "G#3"], ["E4", "G#4", "B4", "D#5"]),     # C#m9

    ("F#1", ["C#2", "G#2", "A2", "E3"], ["A3", "C#4", "E4", "G#4"]),     # F#m9
    ("D2", ["A2", "C#3", "E3", "F#3"], ["F#4", "A4", "C#5", "E5"]),      # Dmaj9
    ("B1", ["F#2", "C#3", "D3", "A3"], ["D4", "F#4", "A4", "C#5"]),      # Bm9
    ("E2", ["B2", "D3", "A3", "B3"], ["G#4", "B4", "D5", "F#5"]),        # E9sus4 -> E9 (into A Maj!)
]

# Section F (Bars 76-91): First 12 bars are HARMONY_D transposed +4 semitones (A Major / F#m),
# then bars 88-91 execute a majestic deceptive return back to D!
HARMONY_F = [
    (transpose_note_name(b, 4), transpose_list(m, 4), transpose_list(u, 4))
    for (b, m, u) in HARMONY_D[:12]
] + [
    ("D2", ["A2", "C#3", "E3", "F#3"], ["F#4", "A4", "C#5", "E5"]),      # 88: Dmaj9
    ("E2", ["B2", "D3", "A3", "B3"], ["G#4", "B4", "D5", "F#5"]),        # 89: E9sus4 -> E9
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # 90: Bbmaj7 (deceptive!)
    ("A1", ["E2", "G2", "D3", "E3"], ["C#4", "G4", "A4", "E5"]),         # 91: A7sus4 -> A7
]

HARMONY_G = [
    ("D2", ["A2", "E3", "F3", "C4"], ["E4", "F4", "A4", "C5"]),          # 92: Dm9
    ("Bb1", ["F2", "C3", "D3", "E3"], ["D4", "E4", "A4", "C5"]),         # 93: Bbmaj7(#11)
    ("G1", ["D2", "A2", "Bb2", "F3"], ["Bb3", "D4", "F4", "A4"]),        # 94: Gm9
    ("A1", ["E2", "G2", "D3", "E3"], ["C#4", "E4", "G4", "A4"]),         # 95: A7sus4
    ("D2", ["A2", "E3", "F3", "C4"], ["E4", "F4", "A4", "C5"]),          # 96: Dm9
    ("Bb1", ["F2", "A2", "C3", "D3"], ["D4", "F4", "A4", "C5"]),         # 97: Bbmaj7
    ("C2", ["G2", "D3", "E3", "A3"], ["E4", "G4", "A4", "D5"]),          # 98: C6/9
    ("D2", ["A2", "E3", "F#3", "C#4"], ["E4", "F#4", "A4", "C#5"]),      # 99: Dmaj9 (picardy resolution!)
]


# ---------------------------------------------------------------------------
# Arrangement & Composition Builders
# ---------------------------------------------------------------------------

def add_ostinato_bar(piano: TrackBuilder, vib: TrackBuilder, harp: TrackBuilder,
                     bar: int, harm_entry, soft: bool = True):
    """Add delicate glassy rolling arpeggio for Intro/Outro."""
    bass, mid, hi = harm_entry
    piano.sustain_bar(bar, 0.94)
    v_base = 56 if soft else 68
    piano.note(bass, bar + 0.0, 0.95, v_base + 8)
    # 8-step broken pattern across 4/4
    pattern = [mid[0], mid[1], mid[2], hi[0], hi[1], mid[3], hi[2], mid[2]]
    vels = [0, 4, 8, 12, 10, 4, 14, 2]
    for i, p in enumerate(pattern):
        piano.note(p, bar + i * 0.125, 0.36, v_base + vels[i], humanize_time=0.002)

    # Vibraphone bell shimmer on off-beats
    vib.note(hi[1], bar + 0.25, 0.45, 52 if soft else 64)
    vib.note(hi[3], bar + 0.625, 0.40, 56 if soft else 68)
    if bar % 2 == 1:
        vib.note(hi[2], bar + 0.875, 0.25, 48 if soft else 60)

    # Harp sparkling cascade every 2 bars
    if bar % 2 == 0:
        harp_notes = [mid[0], mid[2], hi[0], hi[1], hi[2], hi[3]]
        for idx, p in enumerate(harp_notes):
            harp.note(p, bar + idx * (1 / 32), 0.70, 52 + idx * 3)


def add_bass_groove(bass: TrackBuilder, bar: int, harm_entry, next_harm_entry, style: str):
    """Generate musical, pocket-locked basslines depending on section intensity."""
    root = harm_entry[0]
    next_root = next_harm_entry[0]
    fifth = transpose_note_name(root, 7)
    oct_up = transpose_note_name(root, 12)
    approach = transpose_note_name(next_root, -1 if bar % 2 == 0 else 2)

    if style == "gentle":
        # Section B: warm lyrical half-note / syncopated pulse
        bass.note(root, bar + 0.0, 0.36, 86, humanize_time=0.002)
        bass.note(fifth, bar + 0.375, 0.22, 74, humanize_time=0.002)
        bass.note(root, bar + 0.625, 0.22, 78, humanize_time=0.002)
        if bar % 2 == 1:
            bass.note(approach, bar + 0.875, 0.12, 76, humanize_time=0.002)
        else:
            bass.note(oct_up, bar + 0.875, 0.12, 72, humanize_time=0.002)

    elif style == "drive":
        # Section C: syncopated driving groove
        bass.note(root, bar + 0.0, 0.18, 96)
        bass.note(root, bar + 0.25, 0.10, 80)
        bass.note(fifth, bar + 0.375, 0.18, 86)
        bass.note(oct_up, bar + 0.5625, 0.10, 82)
        bass.note(root, bar + 0.6875, 0.16, 90)
        bass.note(approach if bar % 2 == 1 else fifth, bar + 0.875, 0.12, 84)

    elif style == "anthem":
        # Section D & F: expansive soaring root-fifth-octave propulsion
        bass.note(root, bar + 0.0, 0.22, 102)
        bass.note(fifth, bar + 0.25, 0.11, 84)
        bass.note(root, bar + 0.375, 0.18, 92)
        bass.note(oct_up, bar + 0.5625, 0.11, 88)
        bass.note(fifth, bar + 0.6875, 0.16, 90)
        bass.note(approach, bar + 0.875, 0.12, 92)

    elif style == "halftime":
        # Section E1: spacious deep sustain
        bass.note(root, bar + 0.0, 0.72, 84)
        bass.note(fifth, bar + 0.75, 0.22, 72)

    elif style == "fusion":
        # Section E2: funky 16th-note fusion pocket
        bass.note(root, bar + 0.0, 0.11, 100)
        bass.note(root, bar + 0.125, 0.10, 76)
        bass.note(oct_up, bar + 0.25, 0.09, 92)
        bass.note(fifth, bar + 0.375, 0.11, 88)
        bass.note(root, bar + 0.5, 0.11, 94)
        bass.note(transpose_note_name(root, 10), bar + 0.6875, 0.09, 86)
        bass.note(oct_up, bar + 0.8125, 0.08, 90)
        bass.note(approach, bar + 0.9375, 0.06, 84)


def add_drums_bar(drums: TrackBuilder, bar: int, style: str, fill: bool = False, crash: bool = False):
    """GM Drum Kit (channel 9) patterns with velocity shaping & fills."""
    KICK = 36
    SIDESTICK = 37
    SNARE = 38
    CLAP = 39
    TOM_LOW = 41
    TOM_MID = 45
    TOM_HI = 48
    HAT_C = 42
    HAT_P = 44
    HAT_O = 46
    CRASH1 = 49
    RIDE = 51
    RIDE_BELL = 53
    TAMB = 54
    CRASH2 = 57
    SHAKER = 70  # maracas/shaker in GM

    if crash:
        drums.note(CRASH1 if bar % 16 == 0 else CRASH2, bar + 0.0, 0.75, 98)

    if style == "intro_shimmer":
        # Subtle cymbal swell / gentle shaker touch
        if bar == 4:
            drums.note(RIDE, bar + 0.0, 0.95, 42)
        if bar >= 5:
            for step in range(8):
                drums.note(SHAKER, bar + step * 0.125, 0.08, 30 + (12 if step % 2 == 0 else 0))
        if bar == 7:
            # Soft reverse-feel ride taps leading to Section B
            for step in range(4):
                drums.note(RIDE, bar + 0.5 + step * 0.125, 0.2, 38 + step * 10)

    elif style == "light":
        # Section B: intimate sidestick & shaker/hat groove
        drums.note(KICK, bar + 0.0, 0.20, 82)
        drums.note(KICK, bar + 0.375, 0.18, 66)
        if bar % 2 == 1:
            drums.note(KICK, bar + 0.625, 0.18, 70)
        drums.note(SIDESTICK, bar + 0.25, 0.15, 78)
        drums.note(SIDESTICK, bar + 0.75, 0.15, 82)
        for step in range(8):
            v = 56 if step % 2 == 0 else 38
            drums.note(HAT_C, bar + step * 0.125, 0.08, v, humanize_time=0.0015)
        for step in [1, 3, 5, 7]:
            drums.note(TAMB, bar + step * 0.125, 0.08, 42)
        if fill:
            drums.note(SNARE, bar + 0.8125, 0.08, 56)
            drums.note(SNARE, bar + 0.875, 0.08, 68)
            drums.note(TOM_HI, bar + 0.9375, 0.08, 74)

    elif style == "drive":
        # Section C: crisp 16th-note hi-hat pocket + ghost snares
        kicks = [0.0, 0.375, 0.5625, 0.6875]
        for k in kicks:
            drums.note(KICK, bar + k, 0.16, 98 if k == 0.0 else 86)
        drums.note(SNARE, bar + 0.25, 0.14, 98)
        drums.note(SNARE, bar + 0.75, 0.14, 102)
        # Ghost notes
        for g in [0.1875, 0.4375, 0.625, 0.9375]:
            drums.note(SNARE, bar + g, 0.06, 42 + RNG.randint(-4, 5))
        # 16th hi-hats with open lift
        for step in range(16):
            t = bar + step * 0.0625
            if step == 14:
                drums.note(HAT_O, t, 0.12, 78)
            elif step == 15:
                continue
            else:
                v = 76 if step % 4 == 0 else (58 if step % 2 == 0 else 40)
                drums.note(HAT_C, t, 0.05, v, humanize_time=0.001)
        if fill:
            # Clean melodic tom fill in last beat
            drums.note(SNARE, bar + 0.75, 0.10, 104)
            drums.note(TOM_HI, bar + 0.8125, 0.08, 88)
            drums.note(TOM_MID, bar + 0.875, 0.08, 92)
            drums.note(TOM_LOW, bar + 0.9375, 0.08, 96)

    elif style in ("anthem", "climax"):
        # Section D & F: expansive ride + bell + driving backbeat
        vel_boost = 8 if style == "climax" else 0
        kicks = [0.0, 0.375, 0.5625, 0.6875] if bar % 2 == 0 else [0.0, 0.1875, 0.375, 0.6875]
        for k in kicks:
            drums.note(KICK, bar + k, 0.16, 102 + vel_boost if k == 0.0 else 90 + vel_boost)
        drums.note(SNARE, bar + 0.25, 0.16, 102 + vel_boost)
        drums.note(SNARE, bar + 0.75, 0.16, 106 + vel_boost)
        if style == "climax":
            drums.note(CLAP, bar + 0.25, 0.12, 68)
            drums.note(CLAP, bar + 0.75, 0.12, 72)
        for g in [0.1875, 0.4375, 0.9375]:
            drums.note(SNARE, bar + g, 0.06, 46)
        for step in range(8):
            t = bar + step * 0.125
            if step in (0, 4) and style == "climax":
                drums.note(RIDE_BELL, t, 0.18, 84 + vel_boost)
            else:
                drums.note(RIDE, t, 0.18, (82 if step % 2 == 0 else 64) + vel_boost)
            if step in (2, 6):
                drums.note(HAT_P, t, 0.08, 56)
        if fill:
            drums.note(SNARE, bar + 0.75, 0.09, 108)
            drums.note(SNARE, bar + 0.8125, 0.08, 92)
            drums.note(TOM_HI, bar + 0.875, 0.08, 98)
            drums.note(TOM_MID, bar + 0.9375, 0.08, 102)
            drums.note(KICK, bar + 0.9375, 0.08, 96)

    elif style == "halftime":
        # Section E1: spacious half-time feel (snare on beat 3 = 0.5)
        drums.note(KICK, bar + 0.0, 0.24, 86)
        drums.note(KICK, bar + 0.375, 0.20, 72)
        drums.note(SIDESTICK, bar + 0.5, 0.18, 84)
        for step in range(4):
            drums.note(RIDE, bar + step * 0.25, 0.35, 62 if step % 2 == 0 else 48)

    elif style == "fusion":
        # Section E2: crisp syncopated solo pocket
        for k in [0.0, 0.125, 0.375, 0.5, 0.8125]:
            drums.note(KICK, bar + k, 0.12, 96 if k == 0.0 else 84)
        drums.note(SNARE, bar + 0.25, 0.12, 96)
        drums.note(SNARE, bar + 0.75, 0.12, 100)
        for g in [0.1875, 0.4375, 0.625, 0.9375]:
            drums.note(SNARE, bar + g, 0.05, 45)
        for step in range(16):
            t = bar + step * 0.0625
            if step == 10:
                drums.note(HAT_O, t, 0.10, 76)
            elif step == 11:
                continue
            else:
                v = 78 if step % 4 == 0 else (60 if step % 2 == 0 else 42)
                drums.note(HAT_C, t, 0.05, v)
        if fill:
            # Big fusion build-up roll into modulated climax
            for step in range(8):
                t = bar + 0.5 + step * 0.0625
                drum_piece = SNARE if step < 4 else (TOM_HI if step < 6 else TOM_MID)
                drums.note(drum_piece, t, 0.08, 72 + step * 5)
            drums.note(TOM_LOW, bar + 0.9375, 0.08, 108)

    elif style == "outro":
        # Section G (bars 92-95): gentle fade
        fade = max(0.35, 1.0 - (bar - 92) * 0.22)
        drums.note(KICK, bar + 0.0, 0.24, int(76 * fade))
        drums.note(SIDESTICK, bar + 0.25, 0.16, int(68 * fade))
        drums.note(SIDESTICK, bar + 0.75, 0.16, int(64 * fade))
        for step in range(8):
            drums.note(RIDE, bar + step * 0.125, 0.22, int((58 if step % 2 == 0 else 42) * fade))


def build_song():
    # Initialize 12-track ensemble
    piano  = TrackBuilder("Acoustic Piano",     1,  channel=0,  pan=46, volume=92)
    rhodes = TrackBuilder("Electric Piano",     5,  channel=1,  pan=58, volume=76)
    bass   = TrackBuilder("Finger Bass",       34,  channel=2,  pan=50, volume=95)
    guitar = TrackBuilder("Clean Guitar",      28,  channel=3,  pan=68, volume=78)
    vib    = TrackBuilder("Vibraphone",        12,  channel=4,  pan=32, volume=76)
    harp   = TrackBuilder("Orchestral Harp",   47,  channel=5,  pan=38, volume=74)
    cello  = TrackBuilder("Cello",             43,  channel=6,  pan=42, volume=82)
    flute  = TrackBuilder("Flute",             74,  channel=7,  pan=60, volume=80)
    sax    = TrackBuilder("Tenor Sax",         67,  channel=8,  pan=52, volume=86)
    strings= TrackBuilder("String Ensemble",   49,  channel=10, pan=50, volume=78)
    horn   = TrackBuilder("French Horn",       61,  channel=11, pan=36, volume=78)
    drums  = TrackBuilder("Drums",              1,  channel=9,  pan=50, volume=92)

    all_tracks = [piano, rhodes, bass, guitar, vib, harp, cello, flute, sax, strings, horn, drums]

    # Spatial Reverb (CC 91) & Chorus (CC 93) initialization
    reverb_map = {
        "Acoustic Piano": 52, "Electric Piano": 46, "Finger Bass": 14,
        "Clean Guitar": 52, "Vibraphone": 64, "Orchestral Harp": 72,
        "Cello": 62, "Flute": 66, "Tenor Sax": 58,
        "String Ensemble": 76, "French Horn": 68, "Drums": 28,
    }
    chorus_map = {
        "Electric Piano": 42, "Clean Guitar": 36, "String Ensemble": 28, "Vibraphone": 18
    }
    for tr in all_tracks:
        tr.cc(0.0, 91, reverb_map[tr.name])
        tr.cc(0.0, 93, chorus_map.get(tr.name, 0))
        tr.cc(0.0, 11, 108)

    # =========================================================================
    # SECTION A: "Harbor Mist" (Intro, Bars 0-8)
    # =========================================================================
    for idx in range(8):
        bar = idx
        h = HARMONY_A[idx % 4]
        add_ostinato_bar(piano, vib, harp, bar, h, soft=(idx < 4))
        if idx >= 4:
            add_drums_bar(drums, bar, "intro_shimmer")
            # Warm bowed Strings swell
            strings.chord(h[1][1:4], bar + 0.0, 0.96, vel=54 + (idx - 4) * 5)

    # Expressive Cello entry on bars 4-7
    cello.cc_ramp(4.0, 7.8, 11, 78, 112, steps=10)
    cello.phrase([
        (0.0,   "A3", 0.72, -4), (0.75,  "C4", 0.24, 0),
        (1.0,   "D4", 0.68,  6), (1.75,  "C4", 0.24, 0),
        (2.0,   "Bb3", 0.50, -2), (2.5,  "A3", 0.48, -6),
        (3.0,   "G3", 0.48, -4), (3.5,   "A3", 0.48, 4),
    ], start_bar=4, base_vel=78)

    # Harp upward cascade at end of bar 7 leading into Section B
    for i, p in enumerate(["D3", "E3", "F3", "A3", "C4", "D4", "E4", "F4", "A4", "C5", "D5"]):
        harp.note(p, 7.5 + i * 0.045, 0.45, 58 + i * 4)

    # =========================================================================
    # SECTION B: "First Light" (Theme I, Bars 8-24)
    # =========================================================================
    for idx, h in enumerate(HARMONY_B):
        bar = 8 + idx
        next_h = HARMONY_B[idx + 1] if idx + 1 < len(HARMONY_B) else HARMONY_C[0]
        add_bass_groove(bass, bar, h, next_h, "gentle")
        add_drums_bar(drums, bar, "light", fill=(idx in (7, 15)), crash=(idx == 0))

        # Piano accompaniment (left-hand root+5th/7th + gentle syncopated inner pulse)
        piano.sustain_bar(bar, 0.94)
        piano.chord([h[0], h[1][0], h[1][1]], bar + 0.0, 0.45, vel=66)
        piano.chord(h[1][1:4], bar + 0.5, 0.42, vel=60)

        # Rhodes warm pad comps
        rhodes.chord(h[1][1:] + [h[2][0]], bar + 0.0, 0.88, vel=58, strum=0.015)

        if idx >= 8:
            # Second half of B: Clean Guitar delicate harmonics & Strings warm bed
            for step, p in enumerate([h[1][1], h[2][0], h[2][1], h[2][2]]):
                guitar.note(p, bar + step * 0.25 + 0.125, 0.30, 58 + step * 3)
            strings.chord(h[2][:3], bar + 0.0, 0.95, vel=60)

    # Theme I Melody on Piano (Bars 8-15)
    theme1_a = [
        (0.0,  "D5", 0.36, 4),  (0.375, "E5", 0.12, 0),  (0.5,  "F5", 0.25, 6),  (0.75, "A5", 0.25, 10),
        (1.0,  "G5", 0.48, 8),  (1.5,   "E5", 0.25, 2),  (1.75, "C5", 0.24, -2),
        (2.0,  "D5", 0.62, 6),  (2.625, "C5", 0.12, -2), (2.75, "A4", 0.24, -4),
        (3.0,  "C5", 0.48, 2),  (3.5,   "E5", 0.45, 4),
        (4.0,  "F5", 0.36, 8),  (4.375, "E5", 0.12, 2),  (4.5,  "D5", 0.25, 4),  (4.75, "C5", 0.25, 0),
        (5.0,  "A4", 0.50, 2),  (5.5,   "C5", 0.25, 4),  (5.75, "F5", 0.24, 8),
        (6.0,  "G5", 0.48, 10), (6.5,   "F5", 0.25, 6),  (6.75, "D5", 0.24, 2),
        (7.0,  "E5", 0.72, 6),  (7.75,  "A4", 0.22, -4),
    ]
    piano.phrase(theme1_a, start_bar=8, base_vel=86)

    # Theme I Variation (Bars 16-23): Piano + Flute doubling & playful ornamentation
    theme1_b = [
        (0.0,  "D5", 0.25, 6),  (0.25,  "E5", 0.25, 8),  (0.5,  "F5", 0.25, 10), (0.75, "A5", 0.25, 12),
        (1.0,  "G5", 0.375, 10),(1.375, "A5", 0.125, 8), (1.5,  "G5", 0.25, 6),  (1.75, "E5", 0.24, 2),
        (2.0,  "F5", 0.50, 8),  (2.5,   "E5", 0.25, 4),  (2.75, "C5", 0.24, 0),
        (3.0,  "D5", 0.50, 4),  (3.5,   "F5", 0.25, 6),  (3.75, "A5", 0.24, 10),
        (4.0,  "Bb5", 0.375, 12),(4.375,"A5", 0.125, 8), (4.5,  "G5", 0.25, 6),  (4.75, "F5", 0.25, 4),
        (5.0,  "E5", 0.48, 6),  (5.5,   "C5", 0.25, 2),  (5.75, "E5", 0.24, 6),
        (6.0,  "F5", 0.36, 10), (6.375, "G5", 0.125, 8), (6.5,  "A5", 0.48, 12),
        (7.0,  "E5", 0.72, 8),  (7.75,  "D5", 0.22, 4),
    ]
    piano.phrase(theme1_b, start_bar=16, base_vel=90)
    flute.cc_ramp(16.0, 23.8, 11, 88, 116, steps=12)
    flute.phrase(theme1_b, start_bar=16, base_vel=84)
    # Warm Cello tenor counter-line underneath Theme I variation
    cello.cc_ramp(16.0, 23.8, 11, 80, 110, steps=10)
    cello.phrase([
        (0.0, "F3", 0.92, 0),  (1.0, "E3", 0.92, 2),
        (2.0, "A3", 0.92, 4),  (3.0, "F3", 0.48, 0),  (3.5, "A3", 0.46, 2),
        (4.0, "Bb3",0.92, 6),  (5.0, "A3", 0.92, 4),
        (6.0, "D4", 0.92, 8),  (7.0, "C#4",0.92, 6),
    ], start_bar=16, base_vel=78)
    # Vibraphone counter-sparkles in bar 19 & 23
    vib.phrase([(0.0, "F5", 0.25), (0.25, "A5", 0.25), (0.5, "C6", 0.45)], start_bar=19, base_vel=72)
    vib.phrase([(0.0, "E5", 0.25), (0.25, "A5", 0.25), (0.5, "C#6", 0.45)], start_bar=23, base_vel=76)

    # =========================================================================
    # SECTION C: "The Departure" (Groove Build & Pre-Chorus, Bars 24-40)
    # =========================================================================
    strings.cc_ramp(24.0, 39.8, 11, 78, 124, steps=16)
    for idx, h in enumerate(HARMONY_C):
        bar = 24 + idx
        next_h = HARMONY_C[idx + 1] if idx + 1 < len(HARMONY_C) else HARMONY_D[0]
        add_bass_groove(bass, bar, h, next_h, "drive")
        add_drums_bar(drums, bar, "drive", fill=(idx in (7, 15)), crash=(idx in (0, 8)))

        # Piano rhythmic syncopated chord hits (Charleston + upbeat push)
        piano.sustain_bar(bar, 0.92)
        voicing = h[1][1:] + h[2][:2]
        piano.chord(voicing, bar + 0.0, 0.30, vel=82 + (idx // 4) * 3)
        piano.chord(voicing, bar + 0.375, 0.28, vel=76 + (idx // 4) * 3)
        piano.chord(voicing, bar + 0.75, 0.22, vel=84 + (idx // 4) * 3)

        # Rhodes sustains & warms mid-range
        rhodes.chord(h[1], bar + 0.0, 0.92, vel=68 + (idx // 4) * 2)

        # Clean Guitar driving 8th-note syncopated arpeggios
        g_pat = [h[1][2], h[2][0], h[2][1], h[2][2], h[2][0], h[2][3], h[2][1], h[2][2]]
        for step, p in enumerate(g_pat):
            v = 68 + (10 if step in (0, 3, 6) else 0) + idx
            guitar.note(p, bar + step * 0.125, 0.20, min(98, v), humanize_time=0.0015)

        # Strings swell upward through Section C
        strings.chord(h[2][:3], bar + 0.0, 0.96, vel=66 + idx * 2)

        # Vibraphone melodic motif on alternating bars
        if idx % 2 == 0:
            vib.phrase([
                (0.0, h[2][2], 0.22, 4), (0.25, h[2][3], 0.22, 8),
                (0.5, h[2][1], 0.22, 0), (0.75, h[2][2], 0.24, 4),
            ], start_bar=bar, base_vel=78)

    # French Horn & Cello build motif in Bars 32-39
    horn.cc_ramp(32.0, 39.8, 11, 84, 122, steps=10)
    cello.cc_ramp(32.0, 39.8, 11, 84, 118, steps=10)
    build_motif = [
        (0.0,  "D4", 0.75, 0),  (0.75, "F4", 0.24, 4),
        (1.0,  "G4", 0.75, 6),  (1.75, "E4", 0.24, 2),
        (2.0,  "C4", 0.50, 0),  (2.5,  "E4", 0.48, 4),
        (3.0,  "F4", 0.75, 8),  (3.75, "A4", 0.24, 10),
        (4.0,  "G4", 0.75, 10), (4.75, "Bb4", 0.24, 12),
        (5.0,  "A4", 0.75, 12), (5.75, "C5", 0.24, 14),
        (6.0,  "D5", 0.75, 16), (6.75, "C5", 0.24, 14),
        (7.0,  "G4", 0.48, 12), (7.5,  "C5", 0.48, 18),
    ]
    horn.phrase(build_motif, start_bar=32, base_vel=82)
    cello.phrase([(off, transpose_note_name(p, -12), dur, dv) for (off, p, dur, dv) in build_motif],
                 start_bar=32, base_vel=80)

    # Harp sweep at Bar 39 launching into the Chorus!
    for i, p in enumerate(["C3", "D3", "E3", "G3", "A3", "C4", "D4", "E4", "G4", "A4", "C5", "F5"]):
        harp.note(p, 39.5 + i * 0.04, 0.48, 70 + i * 4)

    # =========================================================================
    # SECTION D: "Open Water" (Main Chorus / Anthem, Bars 40-56)
    # =========================================================================
    def populate_anthem_section(start_bar: int, harmony_list, transpose_st: int,
                                drum_style: str, is_climax: bool = False):
        sax.cc_ramp(start_bar, start_bar + 15.5, 11, 96, 124 if is_climax else 118, steps=16)
        strings.cc_ramp(start_bar, start_bar + 15.5, 11, 96, 127 if is_climax else 118, steps=16)
        horn.cc_ramp(start_bar, start_bar + 15.5, 11, 92, 122, steps=16)

        for idx, h in enumerate(harmony_list):
            bar = start_bar + idx
            next_h = harmony_list[idx + 1] if idx + 1 < len(harmony_list) else harmony_list[0]
            add_bass_groove(bass, bar, h, next_h, "anthem")
            add_drums_bar(drums, bar, drum_style, fill=(idx in (3, 7, 11, 15)), crash=(idx in (0, 4, 8, 12)))

            # Piano lush 2-hand rhythmic accompaniment
            piano.sustain_bar(bar, 0.94)
            piano.chord([h[0], h[1][0], h[1][2]], bar + 0.0, 0.46, vel=88 + (6 if is_climax else 0))
            piano.chord(h[2], bar + 0.0, 0.42, vel=86 + (8 if is_climax else 0))
            piano.chord(h[1][1:] + [h[2][1]], bar + 0.5, 0.44, vel=82 + (6 if is_climax else 0))

            # Rhodes inner warmth
            rhodes.chord(h[1], bar + 0.0, 0.92, vel=70)

            # Clean Guitar soaring 16th/8th shimmer
            g_notes = [h[2][0], h[2][1], h[2][2], h[2][3], h[2][2], h[2][1], h[2][3], h[2][2]]
            for step, p in enumerate(g_notes):
                guitar.note(p, bar + step * 0.125, 0.24, 74 + (8 if is_climax else 0))

            # Strings lush 4-voice bed + high octave shimmer on climax
            strings.chord(h[1][1:3] + h[2][1:3], bar + 0.0, 0.96, vel=80 + (10 if is_climax else 0))
            if is_climax:
                strings.chord([transpose_note_name(p, 12) for p in h[2][:2]], bar + 0.0, 0.96, vel=72)

            # Vibraphone upper chord bell accents on beats 2 and 4
            vib.chord(h[2][1:], bar + 0.25, 0.35, vel=74 + (6 if is_climax else 0), strum=0.01)
            vib.chord(h[2][::2], bar + 0.75, 0.35, vel=78 + (6 if is_climax else 0), strum=0.01)

        # Soaring "Horizon Anthem" Motif Y (16 bars, transposed cleanly!)
        motif_y_base = [
            # First 8 bars
            (0.0,  "A4", 0.24, 2),   (0.25, "E5", 0.48, 10),  (0.75, "D5", 0.24, 6),
            (1.0,  "C5", 0.48, 4),   (1.5,  "A4", 0.24, 0),   (1.75, "G4", 0.24, -2),
            (2.0,  "A4", 0.36, 4),   (2.375,"C5", 0.125, 4),  (2.5,  "D5", 0.24, 8),  (2.75, "F5", 0.24, 12),
            (3.0,  "E5", 0.70, 12),  (3.75, "D5", 0.24, 6),
            (4.0,  "C5", 0.24, 4),   (4.25, "D5", 0.24, 6),   (4.5,  "F5", 0.24, 10), (4.75, "A5", 0.24, 14),
            (5.0,  "G5", 0.72, 14),  (5.75, "E5", 0.24, 8),
            (6.0,  "F5", 0.48, 10),  (6.5,  "E5", 0.24, 6),   (6.75, "C5", 0.24, 4),
            (7.0,  "D5", 0.72, 8),   (7.75, "C5", 0.24, 4),
            # Second 8 bars (soaring lift!)
            (8.0,  "Bb4", 0.24, 4),  (8.25, "F5", 0.48, 12),  (8.75, "E5", 0.24, 8),
            (9.0,  "D5", 0.48, 6),   (9.5,  "C5", 0.24, 4),   (9.75, "Bb4", 0.24, 2),
            (10.0, "C5", 0.36, 6),   (10.375,"E5",0.125, 8),  (10.5, "G5", 0.24, 12), (10.75, "A5", 0.24, 16),
            (11.0, "F5", 0.70, 14),  (11.75,"D5", 0.24, 8),
            (12.0, "G5", 0.36, 14),  (12.375,"F5",0.125, 10), (12.5, "D5", 0.24, 8),  (12.75, "Bb4", 0.24, 4),
            (13.0, "C5", 0.48, 8),   (13.5, "E5", 0.24, 10),  (13.75,"G5", 0.24, 14),
            (14.0, "A5", 0.70, 16),  (14.75,"G5", 0.24, 12),
            (15.0, "F5", 0.76, 12),  (15.75,"C5", 0.22, 6),
        ]
        # Note: in Section F (bars 76-91), last 4 bars modulate back toward D via Dmaj7-E7sus4-Bbmaj7-A7
        if is_climax:
            motif_y_transposed = []
            for off, p, dur, dv in motif_y_base:
                if off >= 12.0:
                    # Adapt last 4 bars to Dmaj9 -> E9sus4 -> Bbmaj7 -> A7sus4
                    break
                motif_y_transposed.append((off, transpose_note_name(p, transpose_st), dur, dv))
            motif_y_transposed.extend([
                (12.0, "A5", 0.48, 16), (12.5, "F#5", 0.24, 12), (12.75, "E5", 0.24, 10),
                (13.0, "F#5", 0.48, 14), (13.5, "G#5", 0.24, 16), (13.75, "B5", 0.24, 18),
                (14.0, "A5", 0.48, 16), (14.5, "F5", 0.24, 12), (14.75, "D5", 0.24, 10),
                (15.0, "E5", 0.85, 14),
            ])
        else:
            motif_y_transposed = [
                (off, transpose_note_name(p, transpose_st), dur, dv)
                for (off, p, dur, dv) in motif_y_base
            ]

        # Tenor Sax sings in its rich warm tenor register (-12 semitones: G3..C#5)
        sax_phrase = [
            (off, transpose_note_name(p, -12), dur, dv)
            for (off, p, dur, dv) in motif_y_transposed
        ]
        sax.phrase(sax_phrase, start_bar=start_bar, base_vel=94 if not is_climax else 100)

        # Flute doubles singing upper register (kept below D6/E6 for warm tone)
        flute_start = 0 if is_climax else 8
        flute_sub = []
        for off, p, dur, dv in motif_y_transposed:
            if off < flute_start:
                continue
            deg = mp.to_note(p).degree
            shift = 12 if deg <= 76 else 0  # keep <= E6 (88)
            flute_sub.append((off, transpose_note_name(p, shift), dur, dv - 6))
        flute.phrase(flute_sub, start_bar=start_bar, base_vel=82)

        # French Horn & Cello heroic counter-phrases in the breathing spaces
        horn_counter = [
            (1.25, "C4", 0.24, 0),  (1.5,  "E4", 0.45, 4),
            (3.0,  "A4", 0.48, 8),  (3.5,  "G4", 0.45, 4),
            (5.25, "C4", 0.24, 2),  (5.5,  "E4", 0.45, 6),
            (7.0,  "F4", 0.75, 8),
            (9.25, "D4", 0.24, 4),  (9.5,  "F4", 0.45, 8),
            (11.0, "A4", 0.75, 10),
            (13.0, "G4", 0.48, 8),  (13.5, "C5", 0.45, 12),
            (15.0, "G4", 0.75, 10),
        ]
        if is_climax:
            horn_counter = [
                (off, transpose_note_name(p, transpose_st), dur, dv)
                for (off, p, dur, dv) in horn_counter if off < 12.0
            ] + [
                (13.0, "F#4", 0.48, 10), (13.5, "B4", 0.45, 14),
                (15.0, "E4",  0.75, 12),
            ]
        horn.phrase(horn_counter, start_bar=start_bar, base_vel=84 if not is_climax else 90)
        cello.phrase([(off, transpose_note_name(p, -12), dur, dv - 4) for (off, p, dur, dv) in horn_counter],
                     start_bar=start_bar, base_vel=80 if not is_climax else 86)

    populate_anthem_section(40, HARMONY_D, transpose_st=0, drum_style="anthem", is_climax=False)

    # =========================================================================
    # SECTION E1: "Tidal Shift" — Atmospheric Breakdown (Bars 56-64)
    # =========================================================================
    cello.cc_ramp(56.0, 63.8, 11, 86, 116, steps=10)
    flute.cc_ramp(56.0, 63.8, 11, 84, 112, steps=10)
    for idx, h in enumerate(HARMONY_E1):
        bar = 56 + idx
        next_h = HARMONY_E1[idx + 1] if idx + 1 < len(HARMONY_E1) else HARMONY_E2[0]
        add_bass_groove(bass, bar, h, next_h, "halftime")
        add_drums_bar(drums, bar, "halftime", crash=(idx == 0))

        # Rhodes + Harp glass atmosphere
        rhodes.chord(h[1] + [h[2][0]], bar + 0.0, 0.94, vel=68, strum=0.025)
        for i, p in enumerate([h[1][0], h[1][2], h[2][0], h[2][1], h[2][2], h[2][3]]):
            harp.note(p, bar + 0.125 + i * 0.08, 0.55, 58 + i * 3)
        vib.note(h[2][3], bar + 0.5, 0.48, 62)
        strings.chord(h[1][1:3] + h[2][:2], bar + 0.0, 0.96, vel=62 + idx * 2)

    # Cello (56-59) & Flute (60-63) lyrical dialogue
    cello.phrase([
        (0.0, "G3", 0.50, 0),  (0.5, "A3", 0.25, 4), (0.75, "D4", 0.45, 8),
        (1.25,"C4", 0.25, 4),  (1.5, "Bb3", 0.45, 0),
        (2.0, "Eb4", 0.50, 6), (2.5, "D4", 0.25, 2), (2.75, "C4", 0.25, 0),
        (3.0, "D4", 0.85, 4),
    ], start_bar=56, base_vel=82)
    flute.phrase([
        (0.0, "B4", 0.375, 2), (0.375,"D5", 0.125, 4), (0.5, "F#5", 0.48, 8),
        (1.0, "E5", 0.50, 6),  (1.5,  "D5", 0.24, 2),  (1.75,"B4", 0.24, 0),
        (2.0, "C#5", 0.50, 6), (2.5,  "D5", 0.25, 8),  (2.75,"F#5", 0.24, 10),
        (3.0, "G#5", 0.72, 12),(3.75, "F#5", 0.22, 8),
    ], start_bar=60, base_vel=84)

    # =========================================================================
    # SECTION E2: "Tidal Shift" — Guitar & Piano Trading Solo Feature (Bars 64-76)
    # =========================================================================
    for idx, h in enumerate(HARMONY_E2):
        bar = 64 + idx
        next_h = HARMONY_E2[idx + 1] if idx + 1 < len(HARMONY_E2) else HARMONY_F[0]
        add_bass_groove(bass, bar, h, next_h, "fusion")
        add_drums_bar(drums, bar, "fusion", fill=(idx in (3, 7, 11)), crash=(idx in (0, 8)))

        rhodes.chord(h[1][1:] + [h[2][0]], bar + 0.0, 0.35, vel=72)
        rhodes.chord(h[1][1:] + [h[2][1]], bar + 0.5625, 0.32, vel=68)
        strings.chord(h[2][:3], bar + 0.0, 0.94, vel=64 + idx * 3)

        # Piano comps while Guitar solos (bars 64-67)
        if idx < 4:
            piano.sustain_bar(bar, 0.88)
            piano.chord(h[1][1:] + [h[2][0]], bar + 0.0, 0.24, vel=76)
            piano.chord(h[2], bar + 0.375, 0.22, vel=72)
            piano.chord(h[1][2:] + h[2][:2], bar + 0.6875, 0.22, vel=78)
        elif idx >= 8:
            # Guitar plays syncopated rhythm chords in unison lift (bars 72-75)
            guitar.chord(h[2], bar + 0.0, 0.24, vel=84)
            guitar.chord(h[2], bar + 0.375, 0.24, vel=80)
            guitar.chord(h[2], bar + 0.75, 0.20, vel=88)

    # Guitar Jazz-Fusion Solo (Bars 64-67)
    guitar_solo = [
        (0.0,  "C#5", 0.18, 4),  (0.1875,"E5", 0.12, 6),  (0.3125,"F#5", 0.18, 10), (0.5, "A5", 0.24, 14),
        (0.75, "G#5", 0.12, 10), (0.875, "E5", 0.12, 6),
        (1.0,  "F#5", 0.36, 12), (1.375, "E5", 0.12, 8),  (1.5,   "C#5", 0.18, 6),  (1.75,"A4", 0.22, 4),
        (2.0,  "B4",  0.12, 4),  (2.125, "C#5",0.12, 6),  (2.25,  "E5",  0.12, 8),  (2.375,"G#5",0.24, 12),
        (2.625,"F#5", 0.12, 10), (2.75,  "E5", 0.12, 8),  (2.875, "C#5", 0.12, 6),
        (3.0,  "D#5", 0.24, 10), (3.25,  "E5", 0.24, 12), (3.5,   "G#5", 0.45, 14),
    ]
    guitar.phrase(guitar_solo, start_bar=64, base_vel=92)

    # Piano Virtuosic Fusion Solo Answer (Bars 68-71)
    piano_solo = [
        (0.0,  "A4",  0.12, 4),  (0.125, "B4", 0.12, 6),  (0.25,  "C#5", 0.12, 8),  (0.375,"E5", 0.12, 10),
        (0.5,  "F#5", 0.12, 12), (0.625, "G#5",0.12, 14), (0.75,  "A5",  0.22, 16),
        (1.0,  "F#5", 0.24, 12), (1.25,  "E5", 0.12, 8),  (1.375, "C#5", 0.12, 6),  (1.5,  "D5", 0.24, 10),
        (1.75, "E5",  0.22, 12),
        (2.0,  "G#5", 0.18, 14), (2.1875,"F#5",0.12, 10), (2.3125,"E5",  0.18, 8),  (2.5,  "C#5",0.24, 10),
        (2.75, "B4",  0.12, 6),  (2.875, "C#5",0.12, 8),
        (3.0,  "E5",  0.24, 12), (3.25,  "G#5",0.24, 14), (3.5,   "B5",  0.46, 18),
    ]
    piano.phrase(piano_solo, start_bar=68, base_vel=96)

    # Bars 72-75: Piano & Sax harmonized climb straight into the modulated Climax!
    climb_lead = [
        (0.0,  "A5", 0.24, 10), (0.25, "G#5", 0.24, 8), (0.5,  "F#5", 0.24, 10), (0.75, "E5", 0.24, 8),
        (1.0,  "F#5",0.36, 12), (1.375,"A5",  0.12, 10),(1.5,  "G#5", 0.24, 12), (1.75, "F#5",0.24, 10),
        (2.0,  "F#5",0.24, 12), (2.25, "A5",  0.24, 14),(2.5,  "B5",  0.24, 16), (2.75, "C#6",0.24, 18),
        (3.0,  "B5", 0.48, 16), (3.5,  "G#5", 0.24, 14),(3.75, "E5",  0.24, 16),
    ]
    piano.phrase(climb_lead, start_bar=72, base_vel=98)
    sax.phrase([(off, transpose_note_name(p, -12), dur, dv) for (off, p, dur, dv) in climb_lead],
               start_bar=72, base_vel=94)

    # =========================================================================
    # SECTION F: "Golden Horizon" (Modulated Grand Climax in A Maj, Bars 76-92)
    # =========================================================================
    populate_anthem_section(76, HARMONY_F, transpose_st=4, drum_style="climax", is_climax=True)

    # =========================================================================
    # SECTION G: "Still Waters" (Outro & Ritardando Coda, Bars 92-101)
    # =========================================================================
    strings.cc_ramp(92.0, 100.5, 11, 96, 42, steps=12)
    cello.cc_ramp(92.0, 100.5, 11, 96, 48, steps=12)
    flute.cc_ramp(92.0, 100.5, 11, 92, 46, steps=12)

    for idx, h in enumerate(HARMONY_G):
        bar = 92 + idx
        add_ostinato_bar(piano, vib, harp, bar, h, soft=(idx >= 4))
        if idx < 4:
            add_drums_bar(drums, bar, "outro", crash=(idx == 0))
            bass.note(h[0], bar + 0.0, 0.85, 76 - idx * 8)
            strings.chord(h[1][1:4], bar + 0.0, 0.94, vel=68 - idx * 6)
        else:
            bass.note(h[0], bar + 0.0, 0.92 if idx < 7 else 1.85, 58 - (idx - 4) * 4)
            strings.chord(h[2][:3], bar + 0.0, 0.96 if idx < 7 else 1.90, vel=52 - (idx - 4) * 4)

    # Tender Flute & Cello reprise of Motif X in Bars 92-98
    flute.phrase([
        (0.0, "D5", 0.48, 0),  (0.5, "E5", 0.24, 2), (0.75, "F5", 0.24, 4),
        (1.0, "A5", 0.50, 6),  (1.5, "G5", 0.25, 2), (1.75, "E5", 0.24, -2),
        (2.0, "D5", 0.72, 0),  (2.75,"C5", 0.24, -4),
        (3.0, "E5", 0.88, -2),
    ], start_bar=92, base_vel=76)
    cello.phrase([
        (0.0, "A3", 0.75, 0),  (0.75,"C4", 0.24, 2),
        (1.0, "D4", 0.75, 4),  (1.75,"C4", 0.24, 0),
        (2.0, "E4", 0.88, 2),
        (3.0, "F#4", 1.85, 4),  # Warm major-third Picardy landing!
    ], start_bar=96, base_vel=68)

    # Final lingering luminous Dmaj9(#11) chord across Bars 99.0 - 101.2
    final_bar = 99.0
    piano.sustain_bar(99, 0.99)
    piano.sustain_bar(100, 0.98)
    piano.chord(["D2", "A2", "E3", "F#3", "A3", "C#4", "E4", "F#4", "A4"], final_bar, 2.0, vel=64, strum=0.03)
    harp.chord(["D3", "A3", "E4", "F#4", "A4", "C#5", "E5", "G#5", "A5"], final_bar + 0.125, 1.85, vel=58, strum=0.035)
    vib.chord(["E4", "F#4", "C#5", "E5"], final_bar + 0.5, 1.45, vel=52, strum=0.04)
    flute.note("A5", final_bar + 0.25, 1.65, vel=56)

    # =========================================================================
    # Tempo Map (112 BPM -> Smooth Ritardando in Outro)
    # =========================================================================
    tempos = [
        mp.tempo(112, start_time=0.0),
        mp.tempo(106, start_time=92.0),
        mp.tempo(100, start_time=94.0),
        mp.tempo(92,  start_time=96.0),
        mp.tempo(84,  start_time=97.0),
        mp.tempo(74,  start_time=98.0),
        mp.tempo(66,  start_time=99.0),
        mp.tempo(60,  start_time=100.0),
    ]

    # Compile into musicpy.piece
    compiled_chords = []
    start_times = []
    other_messages = []

    for tr_idx, tr in enumerate(all_tracks):
        t_list = tempos if tr_idx == 0 else None
        ch, st0 = tr.to_musicpy_chord(tempos=t_list)
        compiled_chords.append(ch)
        start_times.append(st0)
        for (cc_bar, ctrl, val) in sorted(tr.ccs, key=lambda x: x[0]):
            other_messages.append(
                mp.event("control_change", track=tr_idx, channel=tr.channel,
                         start_time=cc_bar, control=ctrl, value=val)
            )

    song = mp.piece(
        tracks=compiled_chords,
        instruments=[tr.instrument for tr in all_tracks],
        bpm=112,
        start_times=start_times,
        track_names=[tr.name for tr in all_tracks],
        channels=[tr.channel for tr in all_tracks],
        pan=[[mp.pan(tr.pan)] for tr in all_tracks],
        volume=[[mp.volume(tr.volume)] for tr in all_tracks],
        other_messages=other_messages,
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mp.write(song, name=str(MID_PATH))
    print(f"Wrote MIDI: {MID_PATH}")


if __name__ == "__main__":
    build_song()
