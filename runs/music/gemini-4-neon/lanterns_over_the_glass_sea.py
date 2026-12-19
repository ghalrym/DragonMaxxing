"""
Lanterns Over the Glass Sea
===========================
A 3.5-minute cinematic chamber-adventure & neo-classical jazz-fusion orchestral suite
composed with musicpy for General MIDI (GeneralUser GS).

Structure (101 bars, ~3:40):
  - Bars  0- 7 : Intro — "Starlight on Still Water" (D Dorian / F Major, 100 -> 112 BPM)
  - Bars  8-15 : Theme A1 — "Setting Sail" (F Major, 112 BPM)
  - Bars 16-23 : Theme A2 — "Wind in the Sails" (Reharmonized F Major, 112 BPM)
  - Bars 24-39 : Chorus B1 — "The Glass Sea Opens" (F Major / D Minor, 112 BPM)
  - Bars 40-55 : Jazz-Fusion Interlude — "Constellation Dance" (D Dorian / F Lydian, Vibraphone & Piano solos, 112 BPM)
  - Bars 56-71 : Emotional Bridge & Pivot Build — "Below the Horizon" (D Minor -> Eb -> D7 -> G Major, 106 -> 114 BPM)
  - Bars 72-91 : Grand Modulated Finale — "A Thousand Lanterns Rising" (G Major, Double-Theme Counterpoint, 114 BPM)
  - Bars 92-100: Twilight Coda — "Still Water Again" (G Major, ritardando 104 -> 72 BPM)
"""

import os
import random
import math
from dataclasses import dataclass, field
from typing import List, Tuple, Union

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import musicpy as mp
import mido_fix as mido

# Deterministic seed for organic, reproducible humanization
RNG = random.Random(42719)

# Output paths (strictly inside target directory)
OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/music/gemini-4-neon"
MIDI_PATH = os.path.join(OUT_DIR, "lanterns_over_the_glass_sea.mid")

# General MIDI Percussion Map (Channel 9)
DRUM = {
    "K": 36,    # Bass Drum 1
    "K2": 35,   # Acoustic Bass Drum
    "RIM": 37,  # Side Stick
    "S": 38,    # Acoustic Snare
    "S2": 40,   # Electric Snare (ghost / crisp layer)
    "CLAP": 39, # Hand Clap
    "CHH": 42,  # Closed Hi-Hat
    "PHH": 44,  # Pedal Hi-Hat
    "OHH": 46,  # Open Hi-Hat
    "LT": 45,   # Low Tom
    "MT": 47,   # Low-Mid Tom
    "HT": 50,   # High Tom
    "CR1": 49,  # Crash Cymbal 1
    "CR2": 57,  # Crash Cymbal 2
    "RIDE": 51, # Ride Cymbal 1
    "BELL": 53, # Ride Bell
    "TAMB": 54, # Tambourine
    "SPL": 55,  # Splash Cymbal
    "SHK": 70,  # Maracas / Shaker
    "CAB": 69,  # Cabasa
    "TRI": 81,  # Open Triangle
}


@dataclass
class TrackBuilder:
    """Collects note and CC events in bar units (1.0 = 1 bar of 4/4) and compiles to musicpy objects."""
    name: str
    instrument: int   # 1-based GM instrument number
    channel: int      # 0-based MIDI channel (9 for drums)
    pan: int = 64     # 0..127
    volume: int = 100 # 0..127
    reverb: int = 45  # CC 91 (0..127)
    chorus: int = 10  # CC 93 (0..127)
    events: List[Tuple[float, Union[str, int], float, int]] = field(default_factory=list)
    ccs: List[Tuple[float, int, int]] = field(default_factory=list)

    def add(self, start: float, pitch: Union[str, int], dur: float, vel: int, humanize_t: float = 0.0, humanize_v: int = 0):
        """Add a single note event with optional micro-timing and velocity humanization."""
        if humanize_t > 0:
            start = max(0.0, start + RNG.uniform(-humanize_t, humanize_t))
        if humanize_v > 0:
            vel = vel + RNG.randint(-humanize_v, humanize_v)
        vel = max(1, min(127, int(round(vel))))
        dur = max(0.015, float(dur))
        self.events.append((float(start), pitch, dur, vel))

    def add_chord(
        self,
        start: float,
        pitches: List[Union[str, int]],
        dur: float,
        vel: int,
        strum: float = 0.0,
        humanize_t: float = 0.0,
        humanize_v: int = 3,
        top_accent: int = 0,
    ):
        """Add a polyphonic chord with optional upward strum and top-voice emphasis."""
        n = len(pitches)
        for idx, p in enumerate(pitches):
            v = vel + (top_accent if idx == n - 1 else 0)
            self.add(start + idx * strum, p, max(0.02, dur - idx * strum), v, humanize_t=humanize_t, humanize_v=humanize_v)

    def add_phrase(
        self,
        start_bar: float,
        items: List[Tuple[Union[str, None], float, float]],
        base_vel: int = 92,
        legato: float = 0.96,
        humanize_t: float = 0.0025,
        humanize_v: int = 3,
    ):
        """
        Add a melodic phrase: items is list of (pitch_or_None, duration_bars, vel_scale).
        Automatically shapes dynamics slightly and respects rests (pitch is None).
        """
        t = start_bar
        for pitch, dur, vscale in items:
            if pitch is not None:
                self.add(t, pitch, dur * legato, int(base_vel * vscale), humanize_t=humanize_t, humanize_v=humanize_v)
            t += dur
        return t

    def cc(self, start: float, control: int, value: int):
        value = max(0, min(127, int(round(value))))
        self.ccs.append((max(0.0, float(start)), int(control), value))

    def cc_ramp(self, start: float, end: float, control: int, v_start: int, v_end: int, steps: int = 8):
        """Smoothly interpolate a MIDI CC (e.g. CC11 expression or CC1 vibrato) over a time span."""
        if steps <= 1 or end <= start:
            self.cc(start, control, v_end)
            return
        for i in range(steps + 1):
            frac = i / steps
            # Smooth cosine ease for musical swells
            eased = 0.5 - 0.5 * math.cos(math.pi * frac)
            val = int(round(v_start + (v_end - v_start) * eased))
            self.cc(start + (end - start) * frac, control, val)

    def to_musicpy_chord(self) -> Tuple[mp.chord, float]:
        """Compile collected events into a sorted musicpy chord with clean same-pitch overlap trimming."""
        if not self.events:
            return mp.chord([mp.N("C4", duration=0.05, volume=1)], interval=[0.05]), 0.0

        def pitch_key(p):
            return p if isinstance(p, int) else mp.N(p).degree

        # Sort by start time, then pitch
        sorted_ev = sorted(self.events, key=lambda e: (e[0], pitch_key(e[1])))

        # Trim any overlapping notes of the exact same pitch on the same channel
        # so MIDI note_off never cuts off a newly triggered re-articulation.
        last_idx_by_pitch = {}
        cleaned = []
        for st, pitch, dur, vel in sorted_ev:
            pk = pitch_key(pitch)
            if pk in last_idx_by_pitch:
                prev_i = last_idx_by_pitch[pk]
                p_st, p_pitch, p_dur, p_vel = cleaned[prev_i]
                if abs(st - p_st) < 0.004:
                    # Simultaneous duplicate trigger: keep louder velocity and longer duration
                    cleaned[prev_i] = (p_st, p_pitch, max(p_dur, dur), max(p_vel, vel))
                    continue
                if p_st + p_dur > st - 0.006:
                    cleaned[prev_i] = (p_st, p_pitch, max(0.015, st - p_st - 0.006), p_vel)
            last_idx_by_pitch[pk] = len(cleaned)
            cleaned.append((st, pitch, dur, vel))

        first_start = cleaned[0][0]
        notes = []
        intervals = []
        for i, (st, pitch, dur, vel) in enumerate(cleaned):
            if isinstance(pitch, int):
                n = mp.degree_to_note(pitch, duration=dur, volume=vel)
            else:
                n = mp.N(pitch, duration=dur, volume=vel)
            notes.append(n)
            if i + 1 < len(cleaned):
                intervals.append(max(0.0, cleaned[i + 1][0] - st))
            else:
                intervals.append(dur)
        return mp.chord(notes, interval=intervals), first_start


def transpose_note(note_name: Union[str, None], semitones: int) -> Union[str, None]:
    """Transpose a pitch name by semitones using musicpy's note arithmetic."""
    if note_name is None or semitones == 0:
        return note_name
    n = mp.N(note_name) + semitones
    return str(n)


def transpose_list(notes: List[str], semitones: int) -> List[str]:
    return [transpose_note(n, semitones) for n in notes]


def transpose_phrase(phrase: List[Tuple[Union[str, None], float, float]], semitones: int):
    return [(transpose_note(p, semitones), d, v) for p, d, v in phrase]


# =============================================================================
# HARMONIC ARCHITECTURE (101 BARS: 0..100)
# Each entry: (start_bar, duration_bars, bass_root, piano_voicing, string_voicing, arp_pool)
# =============================================================================
def build_harmony_timeline():
    """Returns a list of harmonic slices covering bars 0 through 100."""
    H = []

    def h(bar, dur, bass, pno, strg, arp=None):
        if arp is None:
            arp = pno
        H.append({
            "bar": bar,
            "dur": dur,
            "bass": bass,
            "pno": pno,
            "strg": strg,
            "arp": arp,
        })

    # -------------------------------------------------------------------------
    # SECTION 1: INTRO — "Starlight on Still Water" (Bars 0-7, D Dorian / F Major)
    # -------------------------------------------------------------------------
    h(0, 1.0, "D2", ["D3", "A3", "E4", "F4", "C5"], ["D4", "A4", "E5"], ["D3", "A3", "E4", "F4", "A4", "C5", "E5", "F5"])
    h(1, 1.0, "Bb1", ["Bb2", "F3", "A3", "C4", "E4"], ["D4", "A4", "E5"], ["Bb2", "F3", "A3", "C4", "D4", "E4", "A4", "C5"])
    h(2, 1.0, "C2", ["C3", "G3", "A3", "D4", "E4"], ["E4", "A4", "D5"], ["C3", "G3", "A3", "D4", "E4", "G4", "A4", "D5"])
    h(3, 0.5, "A1", ["A2", "E3", "G3", "C4", "E4"], ["E4", "G4", "C5"], ["A2", "E3", "G3", "C4", "E4", "G4"])
    h(3.5, 0.5, "C#2", ["C#3", "G3", "Bb3", "E4"], ["E4", "G4", "Bb4"], ["C#3", "E3", "G3", "Bb3", "E4", "G4"])
    h(4, 1.0, "D2", ["D3", "A3", "E4", "F4", "C5"], ["F4", "A4", "E5"], ["D3", "A3", "E4", "F4", "A4", "C5", "E5", "A5"])
    h(5, 1.0, "G1", ["G2", "D3", "F3", "A3", "Bb3"], ["F4", "A4", "D5"], ["G2", "D3", "F3", "A3", "Bb3", "D4", "F4", "A4"])
    h(6, 0.5, "Bb1", ["Bb2", "F3", "A3", "D4"], ["F4", "A4", "D5"], ["Bb2", "F3", "A3", "C4", "D4", "F4"])
    h(6.5, 0.5, "C2", ["C3", "F3", "G3", "Bb3", "D4"], ["F4", "Bb4", "D5"], ["C3", "F3", "G3", "Bb3", "D4", "G4"])
    h(7, 1.0, "E2", ["E3", "G3", "Bb3", "C4", "E4"], ["G4", "Bb4", "E5"], ["C3", "E3", "G3", "Bb3", "C4", "D4", "E4", "G4", "A4", "C5", "E5"])

    # -------------------------------------------------------------------------
    # SECTION 2: THEME A1 — "Setting Sail" (Bars 8-15, F Major)
    # -------------------------------------------------------------------------
    h(8, 1.0, "F2", ["F3", "A3", "C4", "E4", "G4"], ["A4", "C5", "E5", "G5"], ["F3", "A3", "C4", "E4", "G4", "A4", "C5"])
    h(9, 1.0, "E2", ["E3", "G3", "C4", "D4", "G4"], ["G4", "C5", "D5", "G5"], ["E3", "G3", "C4", "D4", "E4", "G4", "C5"])
    h(10, 1.0, "D2", ["D3", "A3", "C4", "E4", "F4"], ["F4", "A4", "C5", "E5"], ["D3", "F3", "A3", "C4", "E4", "F4", "A4"])
    h(11, 1.0, "C2", ["C3", "G3", "A3", "C4", "E4"], ["E4", "A4", "C5", "E5"], ["C3", "E3", "G3", "A3", "C4", "E4", "G4"])
    h(12, 1.0, "Bb1", ["Bb2", "F3", "A3", "C4", "D4"], ["F4", "A4", "C5", "D5"], ["Bb2", "D3", "F3", "A3", "C4", "D4", "F4"])
    h(13, 1.0, "A1", ["A2", "F3", "A3", "C4", "E4"], ["F4", "A4", "C5", "E5"], ["A2", "C3", "F3", "A3", "C4", "E4", "F4"])
    h(14, 1.0, "G1", ["G2", "D3", "F3", "A3", "Bb3"], ["F4", "A4", "Bb4", "D5"], ["G2", "Bb2", "D3", "F3", "A3", "Bb3", "D4"])
    h(15, 0.5, "C2", ["C3", "F3", "G3", "Bb3", "D4"], ["F4", "Bb4", "D5"], ["C3", "F3", "G3", "Bb3", "D4", "G4"])
    h(15.5, 0.5, "C2", ["C3", "E3", "G3", "Bb3", "D4"], ["E4", "Bb4", "D5"], ["C3", "E3", "G3", "Bb3", "D4", "E4"])

    # -------------------------------------------------------------------------
    # SECTION 3: THEME A2 — "Wind in the Sails" (Bars 16-23, Reharmonized F Major)
    # -------------------------------------------------------------------------
    h(16, 1.0, "F2", ["F3", "A3", "C4", "E4", "G4"], ["A4", "C5", "E5", "G5"], ["F3", "A3", "C4", "E4", "G4", "A4", "C5"])
    h(17, 1.0, "C#2", ["C#3", "G3", "A3", "C#4", "E4"], ["G4", "A4", "C#5", "E5"], ["C#3", "E3", "G3", "A3", "C#4", "E4", "G4"])
    h(18, 1.0, "D2", ["D3", "A3", "C4", "E4", "F4"], ["F4", "A4", "C5", "E5"], ["D3", "F3", "A3", "C4", "E4", "F4", "A4"])
    h(19, 1.0, "C2", ["C3", "Eb3", "G3", "A3", "C4"], ["Eb4", "A4", "C5", "F5"], ["C3", "Eb3", "F3", "A3", "C4", "Eb4", "F4"])
    h(20, 1.0, "Bb1", ["Bb2", "F3", "A3", "C4", "D4"], ["F4", "A4", "C5", "D5"], ["Bb2", "D3", "F3", "A3", "C4", "D4", "F4"])
    h(21, 1.0, "Bb1", ["Bb2", "F3", "G3", "Db4", "F4"], ["F4", "G4", "Db5", "F5"], ["Bb2", "Db3", "F3", "G3", "Bb3", "Db4", "F4"])
    h(22, 0.5, "C2", ["C3", "F3", "A3", "C4", "E4"], ["F4", "A4", "C5", "E5"], ["C3", "F3", "A3", "C4", "E4"])
    h(22.5, 0.5, "D2", ["D3", "F3", "A3", "C4"], ["F4", "A4", "C5", "D5"], ["D3", "F3", "A3", "C4", "F4"])
    h(23, 0.5, "G1", ["G2", "D3", "F3", "A3", "Bb3"], ["F4", "A4", "D5"], ["G2", "Bb2", "D3", "F3", "A3"])
    h(23.5, 0.5, "C2", ["C3", "E3", "Bb3", "D4", "A4"], ["E4", "Bb4", "D5", "A5"], ["C3", "E3", "G3", "Bb3", "D4", "A4"])

    # -------------------------------------------------------------------------
    # SECTION 4: CHORUS B1 — "The Glass Sea Opens" (Bars 24-39, F Major)
    # -------------------------------------------------------------------------
    def add_chorus(start_bar, semi=0, deceptive_end=False):
        def T(x):
            return transpose_note(x, semi)
        def TL(xs):
            return transpose_list(xs, semi)

        # Part a (8 bars)
        h(start_bar + 0, 1.0, T("Bb1"), TL(["Bb2", "F3", "A3", "C4", "D4"]), TL(["F4", "A4", "C5", "D5"]), TL(["Bb2", "D3", "F3", "A3", "C4", "D4", "F4", "A4"]))
        h(start_bar + 1, 1.0, T("C2"),  TL(["C3", "E3", "Bb3", "D4", "A4"]), TL(["E4", "G4", "Bb4", "D5"]), TL(["C3", "E3", "G3", "Bb3", "D4", "E4", "A4"]))
        h(start_bar + 2, 1.0, T("A1"),  TL(["A2", "E3", "G3", "B3", "C4"]),  TL(["E4", "G4", "B4", "C5"]),  TL(["A2", "C3", "E3", "G3", "B3", "C4", "E4"]))
        h(start_bar + 3, 1.0, T("D2"),  TL(["D3", "A3", "C4", "E4", "F4"]),  TL(["F4", "A4", "C5", "E5"]),  TL(["D3", "F3", "A3", "C4", "E4", "F4", "A4"]))
        h(start_bar + 4, 1.0, T("G1"),  TL(["G2", "D3", "F3", "A3", "Bb3"]), TL(["D4", "F4", "A4", "Bb4"]), TL(["G2", "Bb2", "D3", "F3", "A3", "Bb3", "D4"]))
        h(start_bar + 5, 0.5, T("C2"),  TL(["C3", "F3", "G3", "Bb3", "D4"]), TL(["F4", "G4", "Bb4", "D5"]), TL(["C3", "F3", "G3", "Bb3", "D4"]))
        h(start_bar + 5.5, 0.5, T("Bb1"), TL(["Bb2", "E3", "G3", "C4", "D4"]), TL(["E4", "G4", "C5", "D5"]), TL(["Bb2", "E3", "G3", "C4", "E4"]))
        h(start_bar + 6, 1.0, T("A1"),  TL(["A2", "F3", "A3", "C4", "E4"]),  TL(["F4", "A4", "C5", "E5"]),  TL(["A2", "C3", "F3", "A3", "C4", "E4", "G4"]))
        h(start_bar + 7, 0.5, T("Eb2"), TL(["Eb3", "G3", "A3", "C4", "F4"]), TL(["G4", "A4", "C5", "F5"]),  TL(["Eb3", "F3", "A3", "C4", "F4"]))
        h(start_bar + 7.5, 0.5, T("D2"), TL(["D3", "F#3", "C4", "Eb4", "A4"]), TL(["F#4", "A4", "C5", "Eb5"]), TL(["D3", "F#3", "A3", "C4", "Eb4", "F#4"]))

        # Part b (8 bars)
        h(start_bar + 8, 1.0, T("G1"),  TL(["G2", "D3", "F3", "A3", "Bb3"]), TL(["F4", "A4", "Bb4", "D5"]), TL(["G2", "Bb2", "D3", "F3", "A3", "Bb3", "D4"]))
        h(start_bar + 9, 1.0, T("C2"),  TL(["C3", "E3", "Bb3", "D4", "A4"]), TL(["E4", "G4", "Bb4", "D5"]), TL(["C3", "E3", "G3", "Bb3", "D4", "G4", "A4"]))
        h(start_bar + 10, 0.5, T("A1"), TL(["A2", "E3", "G3", "C4", "E4"]),  TL(["E4", "G4", "C5", "E5"]),  TL(["A2", "C3", "E3", "G3", "C4"]))
        h(start_bar + 10.5, 0.5, T("D2"), TL(["D3", "F#3", "C4", "F4", "A4"]), TL(["F#4", "A4", "C5", "F5"]), TL(["D3", "F#3", "A3", "C4", "F#4"]))
        h(start_bar + 11, 0.5, T("G1"), TL(["G2", "D3", "F3", "A3", "Bb3"]), TL(["F4", "A4", "Bb4", "D5"]), TL(["G2", "Bb2", "D3", "F3", "A3"]))
        h(start_bar + 11.5, 0.5, T("C#2"), TL(["C#3", "G3", "A3", "E4"]),    TL(["E4", "G4", "A4", "C#5"]), TL(["C#3", "E3", "G3", "A3", "E4"]))
        h(start_bar + 12, 0.5, T("D2"), TL(["D3", "A3", "C4", "E4", "F4"]),  TL(["F4", "A4", "C5", "E5"]),  TL(["D3", "F3", "A3", "C4", "E4"]))
        h(start_bar + 12.5, 0.5, T("C2"), TL(["C3", "A3", "C4", "E4", "F4"]), TL(["F4", "A4", "C5", "E5"]), TL(["C3", "F3", "A3", "C4", "F4"]))
        h(start_bar + 13, 0.5, T("Bb1"), TL(["Bb2", "F3", "A3", "C4", "D4"]), TL(["F4", "A4", "C5", "D5"]), TL(["Bb2", "D3", "F3", "A3", "D4"]))
        h(start_bar + 13.5, 0.5, T("B1"), TL(["B2", "F3", "A3", "D4", "G4"]), TL(["F4", "A4", "B4", "D5"]), TL(["B2", "D3", "F3", "G3", "A3", "B3", "D4"]))
        h(start_bar + 14, 0.5, T("C2"), TL(["C3", "F3", "A3", "C4", "F4"]),  TL(["F4", "A4", "C5", "F5"]),  TL(["C3", "F3", "A3", "C4", "F4"]))
        h(start_bar + 14.5, 0.5, T("C2"), TL(["C3", "F3", "G3", "Bb3", "D4"]), TL(["G4", "Bb4", "D5", "F5"]), TL(["C3", "F3", "G3", "Bb3", "D4", "G4"]))
        if not deceptive_end:
            h(start_bar + 15, 1.0, T("F2"), TL(["F3", "A3", "C4", "E4", "G4"]), TL(["F4", "A4", "C5", "E5", "G5"]), TL(["F3", "A3", "C4", "E4", "G4", "A4", "C5", "E5", "F5"]))
        else:
            # Deceptive resolution to vi9 (Em9 in G major!) to launch the 4-bar Apotheosis
            h(start_bar + 15, 1.0, T("D2"), TL(["D3", "A3", "C4", "E4", "F4"]), TL(["F4", "A4", "C5", "E5", "A5"]), TL(["D3", "F3", "A3", "C4", "E4", "F4", "A4", "C5", "E5"]))

    add_chorus(24, semi=0, deceptive_end=False)

    # -------------------------------------------------------------------------
    # SECTION 5: JAZZ-FUSION INTERLUDE — "Constellation Dance" (Bars 40-55)
    # -------------------------------------------------------------------------
    # Bars 40-47: Vibraphone Solo (D Dorian / G13 / Lydian / ii-V)
    h(40, 1.0, "D2", ["F3", "A3", "C4", "E4", "G4"], ["F4", "A4", "C5", "E5"], ["D3", "F3", "G3", "A3", "C4", "E4"])
    h(41, 1.0, "G1", ["F3", "A3", "B3", "E4"],       ["F4", "A4", "B4", "E5"], ["G2", "B2", "D3", "F3", "A3", "E4"])
    h(42, 1.0, "Bb1", ["A3", "C4", "D4", "E4", "G4"], ["A4", "C5", "D5", "E5"], ["Bb2", "D3", "F3", "A3", "C4", "E4"])
    h(43, 1.0, "A1", ["G3", "C4", "C#4", "F4"],      ["G4", "C#5", "F5"],       ["A2", "C#3", "F3", "G3", "C4", "E4"])
    h(44, 1.0, "D2", ["F3", "A3", "C4", "E4", "G4"], ["F4", "A4", "C5", "E5"], ["D3", "F3", "G3", "A3", "C4", "E4"])
    h(45, 0.5, "E2", ["G3", "Bb3", "D4", "G4"],      ["G4", "Bb4", "D5"],       ["E3", "G3", "Bb3", "D4"])
    h(45.5, 0.5, "A1", ["G3", "Bb3", "C#4", "F4"],   ["G4", "Bb4", "C#5"],      ["A2", "C#3", "G3", "Bb3", "E4"])
    h(46, 0.5, "D2", ["F3", "A3", "C4", "E4"],       ["F4", "A4", "C5", "E5"], ["D3", "F3", "A3", "C4", "E4"])
    h(46.5, 0.5, "G1", ["F3", "A3", "B3", "E4"],     ["F4", "B4", "E5"],        ["G2", "B2", "F3", "A3", "E4"])
    h(47, 0.5, "C2", ["Eb3", "G3", "Bb3", "D4"],     ["Eb4", "G4", "Bb4", "D5"], ["C3", "Eb3", "G3", "Bb3", "D4"])
    h(47.5, 0.5, "F1", ["Eb3", "G3", "A3", "D4"],    ["Eb4", "A4", "D5"],       ["F2", "A2", "Eb3", "G3", "D4"])

    # Bars 48-55: Piano Virtuoso Solo & Dramatic Break
    h(48, 1.0, "Bb1", ["D3", "F3", "A3", "C4", "G4"], ["F4", "A4", "C5", "D5"], ["Bb2", "D3", "F3", "A3", "C4", "G4"])
    h(49, 0.5, "A1",  ["G3", "C4", "E4"],             ["G4", "C5", "E5"],       ["A2", "C3", "E3", "G3", "B3"])
    h(49.5, 0.5, "D2", ["F#3", "C4", "Eb4", "A4"],    ["F#4", "C5", "Eb5"],     ["D3", "F#3", "A3", "C4", "Eb4"])
    h(50, 1.0, "G1",  ["F3", "A3", "Bb3", "D4"],      ["F4", "A4", "Bb4", "D5"], ["G2", "Bb2", "D3", "F3", "A3", "D4"])
    h(51, 0.5, "C2",  ["E3", "Bb3", "D4", "A4"],      ["E4", "Bb4", "D5"],      ["C3", "E3", "G3", "Bb3", "D4"])
    h(51.5, 0.5, "C#2", ["E3", "G3", "Bb3", "C#4"],   ["E4", "G4", "Bb4"],      ["C#3", "E3", "G3", "Bb3"])
    h(52, 1.0, "D2",  ["F3", "A3", "C4", "E4"],       ["F4", "A4", "C5", "E5"], ["D3", "F3", "A3", "C4", "E4", "A4"])
    h(53, 1.0, "G1",  ["F3", "A3", "B3", "C#4", "E4"], ["F4", "A4", "B4", "E5"], ["G2", "B2", "D3", "F3", "A3", "C#4", "E4"])
    h(54, 0.375, "G1", ["F3", "A3", "Bb3", "D4"],     ["F4", "A4", "Bb4", "D5"], ["G2", "Bb2", "D3", "F3"])
    h(54.375, 0.375, "A1", ["G3", "C4", "E4"],        ["G4", "C5", "E5"],        ["A2", "C3", "E3", "G3"])
    h(54.75, 0.25, "Bb1", ["A3", "D4", "F4"],         ["A4", "D5", "F5"],        ["Bb2", "D3", "F3", "A3"])
    h(55, 1.0, "C2",  ["C3", "F3", "G3", "Bb3", "D4", "A4"], ["F4", "G4", "Bb4", "D5"], ["C3", "F3", "G3", "Bb3", "D4", "G4", "A4"])

    # -------------------------------------------------------------------------
    # SECTION 6: EMOTIONAL BRIDGE & PIVOT MODULATION — "Below the Horizon" (Bars 56-71)
    # -------------------------------------------------------------------------
    # Bars 56-63: Intimate Cello & Flute Duet (Descending Lament Bass)
    h(56, 1.0, "D2",  ["D3", "A3", "E4", "F4"],       ["F4", "A4", "E5"],        ["D3", "A3", "E4", "F4", "A4", "C5", "E5"])
    h(57, 1.0, "C2",  ["C3", "A3", "E4", "F4"],       ["F4", "A4", "E5"],        ["C3", "A3", "C4", "E4", "F4", "A4", "E5"])
    h(58, 1.0, "Bb1", ["Bb2", "F3", "A3", "C4", "D4"], ["F4", "A4", "D5"],       ["Bb2", "F3", "A3", "C4", "D4", "F4", "A4"])
    h(59, 1.0, "A1",  ["A2", "F3", "A3", "C4", "E4"], ["F4", "A4", "C5", "E5"],  ["A2", "F3", "A3", "C4", "E4", "F4", "A4"])
    h(60, 1.0, "G1",  ["G2", "D3", "F3", "A3", "Bb3"], ["F4", "A4", "Bb4", "D5"], ["G2", "D3", "F3", "A3", "Bb3", "D4", "F4"])
    h(61, 1.0, "F1",  ["F2", "D3", "F3", "A3", "C4"], ["F4", "A4", "C5", "D5"],  ["F2", "C3", "D3", "F3", "A3", "C4", "D4"])
    h(62, 1.0, "E1",  ["E2", "Bb2", "D3", "G3", "Bb3"], ["G4", "Bb4", "D5"],     ["E2", "Bb2", "D3", "G3", "Bb3", "D4", "G4"])
    h(63, 0.5, "A1",  ["A2", "E3", "G3", "A3", "D4"], ["E4", "G4", "A4", "D5"],  ["A2", "D3", "E3", "G3", "A3", "D4"])
    h(63.5, 0.5, "A1", ["A2", "E3", "G3", "C#4", "E4"], ["E4", "G4", "C#5", "E5"], ["A2", "C#3", "E3", "G3", "A3", "C#4"])

    # Bars 64-71: The Great Swell & Chromatic Pivot into G Major!
    h(64, 1.0, "Bb1", ["Bb2", "F3", "A3", "C4", "D4"],  ["F4", "A4", "C5", "D5"],  ["Bb2", "D3", "F3", "A3", "C4", "D4", "F4"])
    h(65, 1.0, "Bb1", ["Bb2", "E3", "G3", "C4", "E4"],  ["G4", "C5", "E5", "G5"],  ["Bb2", "E3", "G3", "C4", "D4", "E4", "G4"])
    h(66, 0.5, "A1",  ["A2", "E3", "G3", "C4", "E4"],   ["E4", "G4", "C5", "E5"],  ["A2", "C3", "E3", "G3", "C4"])
    h(66.5, 0.5, "D2", ["D3", "A3", "C4", "E4", "F4"],  ["F4", "A4", "C5", "E5"],  ["D3", "F3", "A3", "C4", "E4"])
    # Jaw-dropping chromatic mediant pivot: Ebmaj9 -> Cm9 -> D13sus4 -> D7/F# -> D9 => G MAJOR!
    h(67, 1.0, "Eb2", ["Eb3", "Bb3", "D4", "F4", "G4"], ["G4", "Bb4", "D5", "F5"], ["Eb3", "G3", "Bb3", "D4", "F4", "G4", "Bb4"])
    h(68, 1.0, "C2",  ["C3", "G3", "Bb3", "D4", "Eb4"], ["G4", "Bb4", "D5", "Eb5"], ["C3", "Eb3", "G3", "Bb3", "D4", "Eb4", "G4"])
    h(69, 1.0, "D2",  ["D3", "G3", "A3", "C4", "E4"],   ["G4", "A4", "C5", "E5"],  ["D3", "G3", "A3", "C4", "E4", "G4", "B4"])
    h(70, 0.5, "D2",  ["D3", "G3", "A3", "C4", "E4"],   ["G4", "C5", "D5", "E5"],  ["D3", "G3", "A3", "C4", "E4", "G4"])
    h(70.5, 0.5, "F#2", ["F#3", "A3", "C4", "D4", "E4"], ["F#4", "A4", "C5", "E5"], ["F#3", "A3", "C4", "D4", "E4", "A4"])
    h(71, 1.0, "D2",  ["D3", "F#3", "A3", "C4", "E4"],  ["F#4", "A4", "C5", "D5", "E5"], ["D3", "F#3", "G3", "A3", "B3", "C4", "D4", "E4", "F#4", "G4", "A4", "B4", "D5"])

    # -------------------------------------------------------------------------
    # SECTION 7: GRAND MODULATED FINALE — "A Thousand Lanterns Rising" (Bars 72-91, G MAJOR!)
    # -------------------------------------------------------------------------
    # Bars 72-87: Chorus transposed +2 semitones to G Major, ending on Em9 (deceptive)
    add_chorus(72, semi=2, deceptive_end=True)

    # Bars 88-91: 4-Bar Triumphant Apotheosis (Cmaj9 -> Cm6 -> Gmaj9/D - D13sus4 -> Gmaj9)
    h(88, 1.0, "C2", ["C3", "G3", "B3", "D4", "E4"],  ["G4", "B4", "D5", "E5", "G5"], ["C3", "E3", "G3", "B3", "D4", "E4", "G4", "B4", "D5"])
    h(89, 1.0, "C2", ["C3", "G3", "A3", "Eb4", "G4"], ["G4", "A4", "Eb5", "G5"],      ["C3", "Eb3", "G3", "A3", "C4", "Eb4", "G4", "A4", "C5"])
    h(90, 0.5, "D2", ["D3", "G3", "B3", "D4", "F#4"], ["G4", "B4", "D5", "F#5"],      ["D3", "G3", "B3", "D4", "F#4", "A4"])
    h(90.5, 0.5, "D2", ["D3", "G3", "A3", "C4", "E4"], ["G4", "A4", "C5", "E5"],      ["D3", "G3", "A3", "C4", "E4", "A4"])
    h(91, 1.0, "G1", ["G2", "D3", "F#3", "A3", "B3"], ["G4", "B4", "D5", "F#5", "A5"], ["G2", "B2", "D3", "F#3", "A3", "B3", "D4", "F#4", "A4", "B4"])

    # -------------------------------------------------------------------------
    # SECTION 8: TWILIGHT CODA — "Still Water Again" (Bars 92-100, G Major)
    # -------------------------------------------------------------------------
    h(92, 1.0, "G1",  ["G2", "D3", "F#3", "A3", "B3"], ["B4", "D5", "F#5"],       ["G2", "D3", "F#3", "A3", "B3", "D4", "F#4", "A4"])
    h(93, 1.0, "F#1", ["F#2", "D3", "A3", "B3", "D4"], ["A4", "D5", "F#5"],       ["F#2", "D3", "F#3", "A3", "B3", "D4", "F#4"])
    h(94, 1.0, "E1",  ["E2", "B2", "F#3", "G3", "D4"], ["G4", "B4", "F#5"],       ["E2", "B2", "F#3", "G3", "B3", "D4", "F#4"])
    h(95, 1.0, "C2",  ["C3", "G3", "B3", "D4", "F#4"], ["G4", "B4", "D5", "F#5"], ["C3", "G3", "B3", "D4", "E4", "F#4", "B4"])
    h(96, 1.0, "A1",  ["A2", "E3", "G3", "B3", "C4"],  ["G4", "B4", "E5"],        ["A2", "E3", "G3", "B3", "C4", "E4", "G4"])
    h(97, 1.0, "C2",  ["C3", "G3", "A3", "Eb4"],       ["G4", "A4", "Eb5"],       ["C3", "Eb3", "G3", "A3", "C4", "Eb4", "G4"])
    h(98, 0.5, "D2",  ["D3", "G3", "B3", "D4", "F#4"], ["G4", "B4", "D5"],        ["D3", "G3", "B3", "D4", "F#4"])
    h(98.5, 0.5, "D2", ["D3", "G3", "A3", "C4", "E4"], ["G4", "A4", "C5", "E5"],  ["D3", "G3", "A3", "C4", "E4"])
    h(99, 2.0, "G1",  ["G2", "D3", "A3", "B3", "F#4"], ["G4", "B4", "D5", "F#5", "A5"], ["G2", "D3", "F#3", "A3", "B3", "D4", "F#4", "A4", "B4", "D5", "F#5", "A5"])

    return H


# =============================================================================
# MELODY DEFINITIONS
# =============================================================================
THEME_A1 = [
    # Bar 8 (Fmaj9)
    ("C5", 0.125, 0.90), ("F5", 0.375, 1.05), ("G5", 0.125, 0.96), ("A5", 0.25, 1.06), ("G5", 0.125, 0.92),
    # Bar 9 (C/E)
    ("E5", 0.25, 0.95), ("G5", 0.125, 0.98), ("E5", 0.125, 0.90), ("C5", 0.25, 0.88), ("D5", 0.25, 0.92),
    # Bar 10 (Dm9)
    ("A4", 0.125, 0.88), ("D5", 0.375, 1.02), ("E5", 0.125, 0.95), ("F5", 0.25, 1.04), ("E5", 0.125, 0.92),
    # Bar 11 (Am7/C)
    ("C5", 0.375, 0.96), ("E5", 0.125, 0.94), ("D5", 0.25, 0.90), ("C5", 0.125, 0.85), ("A4", 0.125, 0.82),
    # Bar 12 (Bbmaj9)
    ("Bb4", 0.125, 0.92), ("D5", 0.25, 0.98), ("F5", 0.125, 1.02), ("A5", 0.25, 1.08), ("G5", 0.125, 0.98), ("F5", 0.125, 0.94),
    # Bar 13 (F/A)
    ("C5", 0.25, 0.94), ("F5", 0.25, 1.00), ("E5", 0.25, 0.95), ("C5", 0.25, 0.88),
    # Bar 14 (Gm9)
    ("Bb4", 0.125, 0.90), ("A4", 0.125, 0.88), ("G4", 0.125, 0.86), ("A4", 0.125, 0.92), ("Bb4", 0.25, 0.96), ("D5", 0.25, 1.00),
    # Bar 15 (C13sus4 -> C7)
    ("C5", 0.50, 0.96), ("D5", 0.25, 0.98), ("E5", 0.125, 1.02), (None, 0.125, 0.0),
]

THEME_A2_FLUTE = [
    # Bar 16 (Fmaj9)
    ("C5", 0.125, 0.92), ("F5", 0.375, 1.06), ("G5", 0.125, 0.98), ("A5", 0.25, 1.08), ("C6", 0.125, 1.10),
    # Bar 17 (A7/C#) - expressive C#5/E5 spice!
    ("A5", 0.25, 1.04), ("G5", 0.125, 0.98), ("E5", 0.25, 0.95), ("C#5", 0.25, 0.98), ("E5", 0.125, 1.00),
    # Bar 18 (Dm9)
    ("F5", 0.375, 1.05), ("E5", 0.125, 0.96), ("D5", 0.25, 0.94), ("A5", 0.25, 1.06),
    # Bar 19 (F7/C) - Eb5 bluesy lift!
    ("G5", 0.25, 1.02), ("F5", 0.25, 0.98), ("Eb5", 0.25, 1.04), ("C5", 0.25, 0.92),
    # Bar 20 (Bbmaj9)
    ("D5", 0.25, 0.98), ("F5", 0.25, 1.04), ("A5", 0.25, 1.08), ("G5", 0.125, 1.00), ("F5", 0.125, 0.96),
    # Bar 21 (Bbm6) - heart-tugging Db5!
    ("G5", 0.375, 1.06), ("F5", 0.125, 0.98), ("Db5", 0.375, 1.04), ("Bb4", 0.125, 0.92),
    # Bar 22 (F/C -> Dm7)
    ("C5", 0.25, 0.96), ("F5", 0.25, 1.02), ("A5", 0.25, 1.08), ("F5", 0.25, 0.98),
    # Bar 23 (Gm9 -> C13)
    ("D5", 0.125, 0.95), ("F5", 0.125, 0.98), ("A5", 0.25, 1.06), ("G5", 0.25, 1.08), ("A5", 0.125, 1.10), (None, 0.125, 0.0),
]

THEME_A2_VIOLIN_HARM = [
    # Warm lyrical harmony & counter-line a 3rd/6th below Flute
    ("A4", 0.125, 0.85), ("C5", 0.375, 0.95), ("E5", 0.125, 0.92), ("F5", 0.25, 0.98), ("G5", 0.125, 0.96),
    ("E5", 0.25, 0.95), ("C#5", 0.125, 0.92), ("A4", 0.25, 0.90), ("G4", 0.25, 0.88), ("A4", 0.125, 0.92),
    ("D5", 0.375, 0.96), ("C5", 0.125, 0.90), ("A4", 0.25, 0.88), ("F5", 0.25, 0.98),
    ("Eb5", 0.25, 0.98), ("C5", 0.25, 0.94), ("A4", 0.25, 0.92), ("F4", 0.25, 0.88),
    ("Bb4", 0.25, 0.94), ("D5", 0.25, 0.98), ("F5", 0.25, 1.02), ("D5", 0.25, 0.94),
    ("Db5", 0.50, 1.02), ("Bb4", 0.375, 0.94), ("G4", 0.125, 0.88),
    ("A4", 0.25, 0.94), ("C5", 0.25, 0.98), ("F5", 0.25, 1.02), ("D5", 0.25, 0.96),
    ("Bb4", 0.25, 0.94), ("D5", 0.25, 0.98), ("E5", 0.375, 1.06), (None, 0.125, 0.0),
]

CHORUS_B_LEAD = [
    # Bar 0 (Bbmaj9)
    ("A5", 0.375, 1.08), ("G5", 0.125, 0.98), ("F5", 0.25, 1.02), ("D5", 0.125, 0.94), ("F5", 0.125, 0.98),
    # Bar 1 (C13)
    ("G5", 0.375, 1.06), ("A5", 0.125, 1.02), ("G5", 0.25, 0.98), ("E5", 0.25, 0.94),
    # Bar 2 (Am9)
    ("E5", 0.125, 0.94), ("G5", 0.125, 0.98), ("A5", 0.25, 1.06), ("C6", 0.25, 1.12), ("B5", 0.25, 1.06),
    # Bar 3 (Dm9)
    ("A5", 0.50, 1.08), ("F5", 0.25, 0.98), ("E5", 0.25, 0.94),
    # Bar 4 (Gm9)
    ("D5", 0.125, 0.94), ("F5", 0.125, 0.98), ("A5", 0.25, 1.06), ("G5", 0.25, 1.02), ("F5", 0.25, 0.96),
    # Bar 5 (C9sus4 -> C7/Bb)
    ("G5", 0.375, 1.04), ("F5", 0.125, 0.96), ("E5", 0.375, 1.00), ("D5", 0.125, 0.92),
    # Bar 6 (Fmaj9/A)
    ("C5", 0.25, 0.94), ("E5", 0.25, 0.98), ("G5", 0.25, 1.04), ("A5", 0.25, 1.08),
    # Bar 7 (F7/Eb -> D7b9)
    ("A5", 0.375, 1.08), ("G5", 0.125, 1.00), ("F#5", 0.25, 1.06), ("A5", 0.25, 1.08),
    # Bar 8 (Gm9)
    ("Bb5", 0.375, 1.10), ("A5", 0.125, 1.02), ("G5", 0.25, 1.00), ("F5", 0.125, 0.96), ("D5", 0.125, 0.94),
    # Bar 9 (C13)
    ("E5", 0.25, 0.98), ("G5", 0.25, 1.02), ("A5", 0.25, 1.06), ("Bb5", 0.25, 1.10),
    # Bar 10 (Am7 -> D7#9)
    ("C6", 0.50, 1.14), ("A5", 0.25, 1.06), ("F#5", 0.25, 1.04),
    # Bar 11 (Gm9 -> A7/C#)
    ("G5", 0.25, 1.02), ("A5", 0.25, 1.06), ("Bb5", 0.25, 1.08), ("G5", 0.125, 1.00), ("E5", 0.125, 0.98),
    # Bar 12 (Dm9 -> Dm9/C)
    ("F5", 0.375, 1.06), ("A5", 0.125, 1.04), ("C6", 0.25, 1.12), ("A5", 0.25, 1.06),
    # Bar 13 (Bbmaj9 -> G9/B)
    ("A5", 0.25, 1.06), ("G5", 0.25, 1.04), ("A5", 0.25, 1.08), ("B5", 0.25, 1.12),
    # Bar 14 (F/C -> C13sus4)
    ("C6", 0.50, 1.14), ("A5", 0.25, 1.06), ("G5", 0.25, 1.02),
    # Bar 15 (Fmaj9 or deceptive Dm9)
    ("F5", 0.75, 1.06), (None, 0.25, 0.0),
]

CHORUS_HORN_COUNTER = [
    # Heroic warm French Horn counter-melody answering the lead phrases
    # Bars 0-1
    (None, 0.50, 0.0), ("D4", 0.25, 0.90), ("F4", 0.25, 0.96),
    ("E4", 0.50, 1.00), ("G4", 0.25, 1.02), ("Bb4", 0.25, 1.04),
    # Bars 2-3
    ("A4", 0.50, 1.04), ("G4", 0.50, 0.96),
    ("F4", 0.25, 0.96), ("A4", 0.25, 1.02), ("D5", 0.375, 1.08), ("C5", 0.125, 0.98),
    # Bars 4-5
    ("Bb4", 0.50, 1.02), ("A4", 0.50, 0.96),
    ("G4", 0.25, 0.96), ("A4", 0.25, 1.00), ("Bb4", 0.25, 1.02), ("G4", 0.25, 0.96),
    # Bars 6-7
    ("A4", 0.50, 1.02), ("C5", 0.50, 1.06),
    ("Eb5", 0.50, 1.08), ("D5", 0.25, 1.06), ("C5", 0.25, 1.02),
    # Bars 8-9
    ("Bb4", 0.50, 1.04), ("A4", 0.25, 0.98), ("G4", 0.25, 0.94),
    ("A4", 0.50, 1.02), ("Bb4", 0.25, 1.04), ("G4", 0.25, 0.98),
    # Bars 10-11
    ("E4", 0.25, 0.96), ("A4", 0.25, 1.04), ("A4", 0.25, 1.04), ("C5", 0.25, 1.08),
    ("Bb4", 0.50, 1.04), ("A4", 0.25, 1.02), ("G4", 0.25, 0.98),
    # Bars 12-13
    ("A4", 0.50, 1.06), ("C5", 0.50, 1.08),
    ("D5", 0.50, 1.10), ("B4", 0.50, 1.08),
    # Bars 14-15
    ("C5", 0.50, 1.10), ("Bb4", 0.25, 1.04), ("G4", 0.25, 1.00),
    ("A4", 0.75, 1.06), (None, 0.25, 0.0),
]

VIBRAPHONE_SOLO = [
    # Bars 40-47: Nimble, joyful jazz-fusion Vibraphone solo in D Dorian -> F Lydian -> ii-V
    # Bar 40 (Dm11)
    ("A4", 0.125, 0.94), ("C5", 0.125, 0.98), ("D5", 0.1875, 1.05), ("E5", 0.0625, 0.92),
    ("G5", 0.125, 1.06), ("F5", 0.125, 0.98), ("E5", 0.125, 0.95), ("C5", 0.125, 0.92),
    # Bar 41 (G13)
    ("B4", 0.125, 0.96), ("D5", 0.125, 1.00), ("E5", 0.25, 1.06), ("G5", 0.125, 1.08),
    ("A5", 0.125, 1.10), ("F5", 0.125, 0.98), ("E5", 0.125, 0.94),
    # Bar 42 (Bbmaj7#11) - Lydian E5 shimmer!
    ("D5", 0.125, 0.96), ("E5", 0.25, 1.06), ("A5", 0.125, 1.10), ("G5", 0.125, 1.02),
    ("E5", 0.125, 0.96), ("D5", 0.125, 0.94), ("C5", 0.125, 0.92),
    # Bar 43 (A7#5#9) - spicy jazz altered tension!
    ("C5", 0.125, 1.02), ("C#5", 0.125, 1.06), ("F5", 0.1875, 1.08), ("G5", 0.0625, 1.00),
    ("F5", 0.125, 1.02), ("E5", 0.125, 0.96), ("C#5", 0.125, 0.94), (None, 0.125, 0.0),
    # Bar 44 (Dm11)
    ("D5", 0.0625, 0.94), ("F5", 0.0625, 0.98), ("A5", 0.125, 1.08), ("G5", 0.125, 1.02),
    ("E5", 0.125, 0.98), ("F5", 0.125, 1.02), ("D5", 0.125, 0.96), ("C5", 0.125, 0.92), ("A4", 0.125, 0.90),
    # Bar 45 (Em7b5 -> A7b9)
    ("Bb4", 0.125, 0.96), ("D5", 0.125, 1.00), ("G5", 0.25, 1.08),
    ("F5", 0.125, 1.04), ("E5", 0.125, 1.00), ("C#5", 0.125, 0.98), ("Bb4", 0.125, 0.94),
    # Bar 46 (Dm9 -> G13)
    ("A4", 0.125, 0.94), ("C5", 0.125, 0.98), ("E5", 0.125, 1.04), ("A5", 0.125, 1.10),
    ("B5", 0.25, 1.12), ("A5", 0.125, 1.04), ("G5", 0.125, 1.00),
    # Bar 47 (Cm9 -> F13) - silky modulation setup into Bbmaj9!
    ("G5", 0.125, 1.04), ("F5", 0.125, 1.00), ("Eb5", 0.125, 1.02), ("D5", 0.125, 0.98),
    ("G5", 0.1875, 1.06), ("F5", 0.0625, 0.96), ("Eb5", 0.125, 1.00), ("C5", 0.125, 0.95),
]

PIANO_SOLO_RH = [
    # Bars 48-55: Virtuosic yet singing Acoustic Piano solo!
    # Bar 48 (Bbmaj9)
    ("D5", 0.125, 1.00), ("F5", 0.0625, 0.96), ("A5", 0.0625, 1.02), ("C6", 0.125, 1.10),
    ("A5", 0.125, 1.04), ("G5", 0.125, 1.02), ("F5", 0.125, 0.98), ("D5", 0.125, 0.95), ("C5", 0.125, 0.94),
    # Bar 49 (Am7 -> D7b9)
    ("E5", 0.125, 1.00), ("G5", 0.125, 1.04), ("C6", 0.25, 1.10),
    ("A5", 0.125, 1.06), ("F#5", 0.125, 1.04), ("Eb5", 0.125, 1.02), ("C5", 0.125, 0.96),
    # Bar 50 (Gm9)
    ("D5", 0.0625, 0.96), ("F5", 0.0625, 0.98), ("A5", 0.125, 1.08), ("Bb5", 0.125, 1.10),
    ("A5", 0.125, 1.04), ("G5", 0.125, 1.00), ("F5", 0.125, 0.98), ("D5", 0.125, 0.96), ("Bb4", 0.125, 0.92),
    # Bar 51 (C13 -> C#dim7)
    ("E5", 0.125, 1.00), ("G5", 0.125, 1.04), ("A5", 0.125, 1.08), ("D6", 0.125, 1.12),
    ("C#6", 0.125, 1.10), ("Bb5", 0.125, 1.06), ("G5", 0.125, 1.02), ("E5", 0.125, 0.98),
    # Bar 52 (Dm9) - cascading 16th run!
    ("F5", 0.0625, 1.02), ("E5", 0.0625, 0.98), ("D5", 0.0625, 0.96), ("C5", 0.0625, 0.94),
    ("A4", 0.0625, 0.92), ("C5", 0.0625, 0.96), ("D5", 0.0625, 1.00), ("E5", 0.0625, 1.04),
    ("F5", 0.0625, 1.06), ("A5", 0.0625, 1.08), ("C6", 0.125, 1.12), ("E6", 0.25, 1.15),
    # Bar 53 (G9#11) - Lydian sparkle!
    ("D6", 0.125, 1.10), ("C#6", 0.125, 1.08), ("B5", 0.125, 1.06), ("A5", 0.125, 1.04),
    ("G5", 0.125, 1.02), ("F5", 0.125, 1.00), ("E5", 0.125, 0.98), ("D5", 0.125, 0.96),
    # Bar 54 (Gm9 -> Am7 -> Bbmaj7) - driving rhythmic climb!
    ("F5", 0.125, 1.04), ("G5", 0.125, 1.06), ("A5", 0.125, 1.08),
    ("G5", 0.125, 1.06), ("A5", 0.125, 1.10), ("C6", 0.125, 1.14),
    ("D6", 0.25, 1.16),
    # Bar 55 (C13sus4) - radiant peak & breath before the Bridge
    ("C6", 0.375, 1.12), ("Bb5", 0.125, 1.00), ("G5", 0.25, 0.90), (None, 0.25, 0.0),
]

BRIDGE_CELLO_SOLO = [
    # Bars 56-63: Expressive, aching Solo Cello over descending lament bass
    # Bar 56 (Dm9)
    ("A3", 0.50, 0.96), ("E4", 0.25, 1.04), ("F4", 0.25, 1.06),
    # Bar 57 (Dm9/C)
    ("E4", 0.50, 1.02), ("C4", 0.25, 0.96), ("A3", 0.25, 0.90),
    # Bar 58 (Bbmaj9)
    ("D4", 0.375, 1.00), ("F4", 0.125, 1.04), ("A4", 0.375, 1.10), ("G4", 0.125, 1.02),
    # Bar 59 (Fmaj7/A)
    ("F4", 0.50, 1.04), ("E4", 0.25, 0.98), ("C4", 0.25, 0.92),
    # Bar 60 (Gm9)
    ("Bb3", 0.25, 0.94), ("D4", 0.25, 1.00), ("F4", 0.25, 1.06), ("A4", 0.25, 1.08),
    # Bar 61 (Dm7/F)
    ("G4", 0.25, 1.04), ("F4", 0.50, 1.02), ("D4", 0.25, 0.96),
    # Bar 62 (Em7b5)
    ("E4", 0.375, 1.04), ("G4", 0.125, 1.08), ("Bb4", 0.375, 1.12), ("G4", 0.125, 1.02),
    # Bar 63 (A7sus4 -> A7)
    ("A4", 0.50, 1.08), ("G4", 0.25, 1.02), ("E4", 0.25, 0.98),
]

BRIDGE_FLUTE_DUET = [
    # Bars 60-63: Tender high Flute answering Cello
    # Bar 60 (Gm9)
    (None, 0.50, 0.0), ("A5", 0.25, 0.92), ("G5", 0.25, 0.90),
    # Bar 61 (Dm7/F)
    ("F5", 0.375, 0.94), ("E5", 0.125, 0.90), ("D5", 0.50, 0.88),
    # Bar 62 (Em7b5)
    (None, 0.25, 0.0), ("G5", 0.25, 0.94), ("Bb5", 0.25, 1.00), ("A5", 0.25, 0.98),
    # Bar 63 (A7sus4 -> A7)
    ("G5", 0.25, 0.96), ("A5", 0.25, 1.00), ("C#6", 0.375, 1.04), ("A5", 0.125, 0.96),
]

BRIDGE_SWELL_LEAD = [
    # Bars 64-71: Rising climactic melody through the chromatic Eb -> Cm -> D7 -> G Major pivot!
    # Bar 64 (Bbmaj9)
    ("D5", 0.25, 0.92), ("F5", 0.25, 0.96), ("A5", 0.375, 1.04), ("G5", 0.125, 0.98),
    # Bar 65 (C/Bb)
    ("G5", 0.50, 1.04), ("E5", 0.25, 0.98), ("G5", 0.25, 1.02),
    # Bar 66 (Am7 -> Dm9)
    ("A5", 0.50, 1.06), ("C6", 0.25, 1.10), ("A5", 0.25, 1.06),
    # Bar 67 (Ebmaj9) - breathtaking lift!
    ("Bb5", 0.50, 1.12), ("G5", 0.25, 1.06), ("F5", 0.25, 1.04),
    # Bar 68 (Cm9)
    ("G5", 0.25, 1.06), ("Bb5", 0.25, 1.10), ("D6", 0.375, 1.14), ("C6", 0.125, 1.08),
    # Bar 69 (D13sus4)
    ("B5", 0.50, 1.12), ("A5", 0.25, 1.08), ("G5", 0.25, 1.06),
    # Bar 70 (D7sus4 -> D7/F#)
    ("A5", 0.50, 1.12), ("C6", 0.25, 1.14), ("B5", 0.25, 1.12),
    # Bar 71 (D9) - triumphant pickup into G Major Finale!
    ("A5", 0.375, 1.14), ("B5", 0.125, 1.12), ("C6", 0.25, 1.16), ("D6", 0.25, 1.18),
]

APOTHEOSIS_LEAD_G = [
    # Bars 88-91: Final soaring 4-bar apotheosis in G Major!
    # Bar 88 (Cmaj9)
    ("B5", 0.375, 1.14), ("A5", 0.125, 1.06), ("G5", 0.25, 1.08), ("E5", 0.125, 1.02), ("G5", 0.125, 1.06),
    # Bar 89 (Cm6) - heart-melting Eb6/Eb5!
    ("A5", 0.375, 1.12), ("G5", 0.125, 1.04), ("Eb5", 0.375, 1.08), ("G5", 0.125, 1.02),
    # Bar 90 (Gmaj9/D -> D13sus4)
    ("F#5", 0.25, 1.06), ("G5", 0.25, 1.08), ("A5", 0.375, 1.10), ("B5", 0.125, 1.06),
    # Bar 91 (Gmaj9)
    ("G5", 0.75, 1.08), (None, 0.25, 0.0),
]

CODA_LEAD_G = [
    # Bars 92-100: Nostalgic whisper of Theme A in radiant G Major
    # Bar 92 (Gmaj9)
    ("D5", 0.125, 0.84), ("G5", 0.375, 0.94), ("A5", 0.125, 0.88), ("B5", 0.25, 0.94), ("A5", 0.125, 0.86),
    # Bar 93 (D/F#)
    ("F#5", 0.50, 0.90), ("D5", 0.25, 0.84), ("E5", 0.25, 0.86),
    # Bar 94 (Em9)
    ("B4", 0.125, 0.82), ("E5", 0.375, 0.92), ("F#5", 0.125, 0.88), ("G5", 0.25, 0.92), ("F#5", 0.125, 0.85),
    # Bar 95 (Cmaj7#11) - Lydian starlight!
    ("E5", 0.375, 0.90), ("F#5", 0.125, 0.88), ("D5", 0.50, 0.84),
    # Bar 96 (Am9) - ritardando begins
    ("C5", 0.25, 0.84), ("E5", 0.25, 0.88), ("G5", 0.25, 0.90), ("B5", 0.25, 0.92),
    # Bar 97 (Cm6) - final bittersweet sigh
    ("A5", 0.50, 0.88), ("G5", 0.25, 0.82), ("Eb5", 0.25, 0.84),
    # Bar 98 (Gmaj9/D -> D9sus4)
    ("D5", 0.50, 0.84), ("E5", 0.25, 0.80), ("F#5", 0.25, 0.82),
    # Bars 99-100 (Gmaj9) - serene final harmonic
    ("G5", 1.75, 0.82), (None, 0.25, 0.0),
]


# =============================================================================
# ARRANGEMENT GENERATORS
# =============================================================================
def write_piano(tr: TrackBuilder, H):
    """Acoustic Grand Piano: flowing arpeggios, comping, virtuoso solo, orchestral climaxes, sustain pedal."""
    for sl in H:
        b, d = sl["bar"], sl["dur"]
        bass, pno, arp = sl["bass"], sl["pno"], sl["arp"]

        # Clean sustain pedal management on every harmonic change (except dry jazz solo bars)
        if not (40 <= b < 48):
            if b > 0:
                tr.cc(max(0.0, b - 0.035), 64, 0)
            tr.cc(b + 0.015, 64, 127)
        else:
            tr.cc(b, 64, 0)

        # 1. INTRO (Bars 0-7): delicate flowing 8th-note broken arpeggio
        if b < 8:
            vel_base = 64 + int(b * 2.2)
            # Warm resonant bass fifth on beat 1
            tr.add(b, bass, d * 0.95, vel_base - 4, humanize_t=0.004, humanize_v=3)
            steps = int(round(d * 8))
            pat = [0, 1, 2, 4, 3, 5, 4, 2]
            for s in range(steps):
                note = arp[pat[s % len(pat)] % len(arp)]
                accent = 6 if s % 4 == 0 else (-4 if s % 2 == 1 else 0)
                tr.add(b + s * 0.125, note, 0.24, vel_base + accent, humanize_t=0.004, humanize_v=4)

        # 2. THEME A1 & A2 (Bars 8-23): warm buoyant rhythmic accompaniment
        elif 8 <= b < 24:
            vel = 74 if b < 16 else 80
            tr.add(b, bass, min(d, 0.5) * 0.9, vel - 4, humanize_t=0.003, humanize_v=3)
            tr.add_chord(b + 0.125, pno[1:4], 0.22, vel - 6, strum=0.008, humanize_t=0.003)
            if d >= 0.75:
                tr.add(b + 0.375, pno[-1], 0.18, vel, humanize_t=0.003, humanize_v=3)
                tr.add_chord(b + 0.50, pno[1:], 0.24, vel - 2, strum=0.008, humanize_t=0.003)
                tr.add(b + 0.75, pno[2], 0.12, vel - 8, humanize_t=0.003, humanize_v=3)
                tr.add(b + 0.875, pno[-1], 0.14, vel - 4, humanize_t=0.003, humanize_v=3)
            elif d >= 0.5:
                tr.add_chord(b + 0.25, pno[1:], 0.20, vel - 4, strum=0.006, humanize_t=0.003)

        # 3. CHORUS B1 (Bars 24-39): lush rolling orchestral piano
        elif 24 <= b < 40:
            vel = 84 if b < 32 else 88
            # Octaves in left hand (restrained so bass stays crisp)
            tr.add(b, bass, min(d, 0.5) * 0.85, vel - 6, humanize_t=0.003, humanize_v=3)
            steps = max(2, int(round(d * 8)))
            for s in range(steps):
                t = b + s * 0.125
                if s == 0:
                    tr.add_chord(t, pno[1:], 0.30, vel, strum=0.010, humanize_t=0.003, top_accent=4)
                elif s == 3 or s == 6:
                    tr.add_chord(t, pno[1:4], 0.18, vel - 8, strum=0.006, humanize_t=0.003)
                else:
                    n = arp[(s + 2) % len(arp)]
                    tr.add(t, n, 0.18, vel - 10, humanize_t=0.003, humanize_v=4)

        # 4. JAZZ-FUSION INTERLUDE: Bars 40-47 (Acoustic Piano sits out to let Rhodes & Vibes shine!)
        elif 40 <= b < 48:
            # Just sparse sparkling upper-register punctuation on bars 44-47
            if b in (44, 46):
                tr.add_chord(b + 0.375, [transpose_note(x, 12) for x in pno[-3:]], 0.12, 72, strum=0.006)

        # 5. PIANO VIRTUOSO SOLO: Bars 48-55 (Left hand crisp jazz comping shells here; RH added below)
        elif 48 <= b < 56:
            lh = [pno[0], pno[1], pno[2]] if len(pno) >= 3 else pno
            if b < 54:
                tr.add_chord(b, lh, min(d, 0.22), 78, strum=0.005, humanize_t=0.003)
                if d >= 0.75:
                    tr.add_chord(b + 0.375, lh, 0.16, 74, strum=0.005, humanize_t=0.003)
                    tr.add_chord(b + 0.75, lh, 0.18, 76, strum=0.005, humanize_t=0.003)
            elif b < 55:
                tr.add_chord(b, lh, d * 0.85, 84, strum=0.004)
            else:
                # Bar 55 dramatic resonant break chord
                tr.add(b, bass, 0.75, 88)
                tr.add_chord(b, pno, 0.75, 86, strum=0.015)

        # 6. EMOTIONAL BRIDGE: Bars 56-63 (Gentle crystalline broken waves)
        elif 56 <= b < 64:
            vel = 66
            tr.add(b, bass, d * 0.92, vel - 4, humanize_t=0.004)
            steps = max(2, int(round(d * 4)))
            for s in range(steps):
                t = b + s * 0.25
                note = arp[(s + 1) % len(arp)]
                tr.add(t, note, 0.35, vel + (4 if s == 0 else -4), humanize_t=0.004, humanize_v=3)

        # 7. BRIDGE SWELL: Bars 64-71 (Building rhythmic pulse into modulation!)
        elif 64 <= b < 72:
            prog = (b - 64) / 7.0
            vel = int(74 + prog * 24)
            steps = max(2, int(round(d * 8)))
            tr.add(b, bass, min(d, 0.5), vel - 2)
            for s in range(steps):
                t = b + s * 0.125
                if s % 2 == 0:
                    tr.add_chord(t, pno[1:4], 0.18, vel - 6 + int(s * 0.8), strum=0.005)
                else:
                    tr.add(t, arp[(s + 2) % len(arp)], 0.16, vel - 8)

        # 8. GRAND MODULATED FINALE: Bars 72-91 (Heroic sweeping piano!)
        elif 72 <= b < 92:
            vel = 90 if b < 88 else 94
            if b == 91:
                # Big warm resolving arpeggiated chord on Bar 91
                tr.add(b, bass, 0.95, 88)
                tr.add_chord(b, pno + [transpose_note(pno[-1], 12)], 0.95, 88, strum=0.018)
            else:
                tr.add(b, bass, min(d, 0.5) * 0.85, vel - 4)
                steps = max(2, int(round(d * 8)))
                for s in range(steps):
                    t = b + s * 0.125
                    if s == 0:
                        tr.add_chord(t, pno[1:], 0.28, vel, strum=0.009, top_accent=5)
                    elif s == 3:
                        tr.add_chord(t, pno[1:4], 0.18, vel - 6, strum=0.005)
                    elif s == 4:
                        tr.add(t, bass, 0.22, vel - 8)
                        tr.add(t, arp[-1], 0.20, vel - 4)
                    elif s == 6:
                        tr.add_chord(t, pno[2:], 0.18, vel - 5, strum=0.005)
                    else:
                        tr.add(t, arp[(s + 1) % len(arp)], 0.16, vel - 10)

        # 9. TWILIGHT CODA: Bars 92-100 (Delicate full-circle arpeggio fading softly)
        else:
            vel = max(48, int(68 - (b - 92) * 2.5))
            if b >= 99:
                # Final radiant Gmaj9 slow rolled chord
                tr.add(b, bass, 1.95, 62)
                tr.add_chord(b, pno + ["D5", "F#5", "A5"], 1.90, 62, strum=0.045, humanize_t=0.004)
                tr.cc(100.85, 64, 0)
            else:
                tr.add(b, bass, d * 0.92, vel - 4, humanize_t=0.005)
                steps = max(2, int(round(d * 8)))
                pat = [0, 1, 2, 4, 3, 5, 4, 2]
                for s in range(steps):
                    note = arp[pat[s % len(pat)] % len(arp)]
                    tr.add(b + s * 0.125, note, 0.28, vel - (3 if s % 2 else 0), humanize_t=0.005, humanize_v=3)

    # Add Virtuoso Right-Hand Piano Solo (Bars 48-55)
    tr.add_phrase(48.0, PIANO_SOLO_RH, base_vel=96, legato=0.92, humanize_t=0.0025, humanize_v=3)


def write_harp(tr: TrackBuilder, H):
    """Orchestral Harp: shimmering echoes, cascading glissandos at transitions, bridge waves, coda starlight."""
    def gliss(start: float, notes: List[str], total_dur: float, vel_start: int, vel_end: int):
        n = len(notes)
        for i, p in enumerate(notes):
            frac = i / max(1, n - 1)
            v = int(vel_start + (vel_end - vel_start) * frac)
            tr.add(start + frac * total_dur, p, 0.45, v, humanize_t=0.0015, humanize_v=2)

    # Intro shimmering echoes (Bars 0-6) & sweeping F-Lydian launch glissando on Bar 7!
    for sl in H:
        b, d, arp = sl["bar"], sl["dur"], sl["arp"]
        if b in (0, 2, 4, 5):
            # Delicate 4-note rising echo on beats 3-4
            sub = [transpose_note(x, 12) for x in arp[1:5]]
            for i, p in enumerate(sub):
                tr.add(b + 0.50 + i * 0.125, p, 0.40, 62 + i * 3, humanize_t=0.003)
        elif b == 7:
            # Grand ascending glissando into Theme A1!
            f_scale = ["C4", "D4", "E4", "F4", "G4", "A4", "Bb4", "C5", "D5", "E5", "F5", "G5", "A5", "C6"]
            gliss(7.25, f_scale, 0.72, 56, 94)

        # Chorus B1 & Finale B2 sweeping upward accents on key arrival bars
        elif b in (24, 28, 32, 36):
            sub = arp[:6] + [transpose_note(arp[1], 12), transpose_note(arp[3], 12)]
            gliss(b, sub, 0.35, 64, 86)
        elif b == 39:
            # Sparkling resolution cascade into Fusion Interlude
            f_maj9 = ["F4", "G4", "A4", "C5", "E5", "F5", "G5", "A5", "C6", "E6", "F6"]
            gliss(39.25, f_maj9, 0.65, 64, 88)

        # Bridge (Bars 56-63): lush rolling harp arpeggios underpinning Cello & Flute
        elif 56 <= b < 64:
            steps = max(2, int(round(d * 8)))
            for s in range(steps):
                idx = s % len(arp)
                vel = 60 + (6 if s % 4 == 0 else 0)
                tr.add(b + s * 0.125, arp[idx], 0.36, vel, humanize_t=0.003, humanize_v=3)

        # Bridge climax glissando on Bar 71 launching G Major Finale!
        elif b == 71:
            g_launch = ["D4", "E4", "F#4", "G4", "A4", "B4", "C5", "D5", "E5", "F#5", "G5", "A5", "B5", "D6", "F#6"]
            gliss(71.15, g_launch, 0.82, 62, 102)

        # Grand Finale (Bars 72-91) shimmering harp cascades
        elif b in (72, 76, 80, 84, 88):
            sub = arp[:7] + [transpose_note(arp[2], 12), transpose_note(arp[4], 12)]
            gliss(b, sub, 0.38, 70, 96)
        elif b == 91:
            g_res = ["G3", "B3", "D4", "F#4", "A4", "B4", "D5", "F#5", "A5", "B5", "D6", "G6"]
            gliss(91.10, g_res, 0.80, 68, 86)

        # Twilight Coda (Bars 92-100): tender echoes and final starlight ascent
        elif b in (92, 94, 96):
            sub = [transpose_note(x, 12) for x in arp[1:5]]
            for i, p in enumerate(sub):
                tr.add(b + 0.50 + i * 0.125, p, 0.45, 58 + i * 2, humanize_t=0.004)
        elif b == 99:
            final_gliss = ["G4", "A4", "B4", "D5", "F#5", "A5", "B5", "D6", "F#6", "A6"]
            gliss(99.10, final_gliss, 1.15, 52, 68)


def write_celesta(tr: TrackBuilder):
    """Celesta: crystalline signature 'Lantern Motif' (leaping 5th + falling 2nd) in Intro, Transitions, Finale, Coda."""
    # Intro Lantern Motif (D Dorian / F Major)
    intro_motifs = [
        (1.0, [("A5", 0.25, 0.88), ("E6", 0.25, 0.96), ("D6", 0.50, 0.84)]),
        (3.0, [("G5", 0.25, 0.86), ("C6", 0.25, 0.94), ("A5", 0.375, 0.82)]),
        (5.0, [("A5", 0.25, 0.90), ("F6", 0.25, 0.98), ("D6", 0.50, 0.86)]),
        (6.75, [("G5", 0.125, 0.86), ("A5", 0.125, 0.90), ("C6", 0.25, 0.96)]),
    ]
    for st, phr in intro_motifs:
        tr.add_phrase(st, phr, base_vel=78, legato=1.15)

    # Subtle crystalline chimes in Theme A1
    tr.add_phrase(11.5, [("A5", 0.125, 0.82), ("E6", 0.125, 0.90), ("C6", 0.25, 0.80)], base_vel=72, legato=1.1)
    tr.add_phrase(15.5, [("G5", 0.125, 0.82), ("C6", 0.125, 0.90), ("A5", 0.25, 0.84)], base_vel=74, legato=1.1)

    # Chorus B1 high bell sparkles
    tr.add_phrase(27.5, [("A5", 0.125, 0.88), ("E6", 0.125, 0.94), ("D6", 0.25, 0.86)], base_vel=78, legato=1.1)
    tr.add_phrase(39.0, [("F5", 0.125, 0.85), ("C6", 0.125, 0.92), ("A5", 0.25, 0.88), ("G5", 0.25, 0.82)], base_vel=76, legato=1.1)

    # Bridge ethereal lantern glint
    tr.add_phrase(57.5, [("A5", 0.25, 0.78), ("E6", 0.25, 0.86)], base_vel=72, legato=1.2)
    tr.add_phrase(59.5, [("C6", 0.25, 0.80), ("A5", 0.25, 0.76)], base_vel=70, legato=1.2)

    # Grand Finale (Bars 80-87): Celesta doubles the A-theme counter-melody shimmer an octave up!
    a_quote_g = [
        # Bars 80-83 (quoting Theme A motif in G Major over Chorus B2b!)
        ("D6", 0.125, 0.86), ("G6", 0.375, 0.96), ("A6", 0.125, 0.92), ("B6", 0.25, 0.96), ("A6", 0.125, 0.88),
        ("F#6", 0.25, 0.90), ("A6", 0.25, 0.94), ("G6", 0.25, 0.90), ("D6", 0.25, 0.86),
        ("B5", 0.125, 0.86), ("E6", 0.375, 0.94), ("F#6", 0.125, 0.90), ("G#6", 0.25, 0.96), ("F#6", 0.125, 0.88),
        ("E6", 0.50, 0.92), ("D6", 0.50, 0.88),
    ]
    tr.add_phrase(80.0, a_quote_g, base_vel=76, legato=1.05)

    # Apotheosis bell glow
    tr.add_phrase(88.0, [("B5", 0.25, 0.92), ("G6", 0.25, 0.98), ("E6", 0.50, 0.90)], base_vel=80, legato=1.15)
    tr.add_phrase(91.0, [("B5", 0.25, 0.88), ("F#6", 0.25, 0.94), ("G6", 0.50, 0.88)], base_vel=76, legato=1.20)

    # Twilight Coda (G Major Lantern Motif!)
    coda_motifs = [
        (93.0, [("B5", 0.25, 0.84), ("F#6", 0.25, 0.90), ("E6", 0.50, 0.80)]),
        (95.0, [("A5", 0.25, 0.82), ("D6", 0.25, 0.88), ("B5", 0.50, 0.78)]),
        (97.5, [("G5", 0.25, 0.78), ("C6", 0.25, 0.82)]),
        (99.5, [("B5", 0.25, 0.74), ("F#6", 0.25, 0.78), ("G6", 0.85, 0.72)]),
    ]
    for st, phr in coda_motifs:
        tr.add_phrase(st, phr, base_vel=72, legato=1.20)


def write_rhodes(tr: TrackBuilder, H):
    """Electric Piano 1 (Rhodes): glassy syncopated warmth in A2, Chorus B1, and funky jazz comping in Interlude."""
    for sl in H:
        b, d, pno = sl["bar"], sl["dur"], sl["pno"]

        # Theme A2 (Bars 16-23): warm glassy off-beat pads
        if 16 <= b < 24:
            voicing = pno[1:5] if len(pno) >= 4 else pno
            tr.add_chord(b, voicing, min(d, 0.65), 72, strum=0.012, humanize_t=0.003)
            if d >= 0.75:
                tr.add_chord(b + 0.625, voicing, 0.30, 66, strum=0.010, humanize_t=0.003)

        # Chorus B1 (Bars 24-39): subtle warm harmonic glue
        elif 24 <= b < 40:
            voicing = pno[1:5] if len(pno) >= 4 else pno
            tr.add_chord(b, voicing, d * 0.85, 68, strum=0.012, humanize_t=0.003)

        # Jazz-Fusion Interlude (Bars 40-53): crisp rootless syncopated neo-soul/fusion comping!
        elif 40 <= b < 54:
            voicing = pno[:4]
            if d >= 0.75:
                # Syncopated Charleston / fusion rhythm: beat 1, "and" of 2 (0.375), "a" of 3 (0.6875)
                tr.add_chord(b + 0.0, voicing, 0.22, 82, strum=0.006, humanize_t=0.003)
                tr.add_chord(b + 0.375, voicing, 0.20, 78, strum=0.006, humanize_t=0.003)
                tr.add_chord(b + 0.75, voicing, 0.14, 74, strum=0.005, humanize_t=0.003)
            else:
                tr.add_chord(b, voicing, d * 0.75, 80, strum=0.005, humanize_t=0.003)
        elif b == 54 or b == 55:
            tr.add_chord(b, pno[:4], min(d, 0.70), 82, strum=0.008)


def write_vibraphone(tr: TrackBuilder, H):
    """Vibraphone: stars in the Jazz-Fusion Interlude (Bars 40-47), plus sparkling accents in A2 and Piano solo."""
    # Main Jazz-Fusion Solo (Bars 40-47)
    tr.add_phrase(40.0, VIBRAPHONE_SOLO, base_vel=96, legato=0.90, humanize_t=0.0025, humanize_v=3)

    # Subtle bell-like chord washes supporting the Piano Solo (Bars 48-55)
    for sl in H:
        b, d, pno = sl["bar"], sl["dur"], sl["pno"]
        if 48 <= b < 56:
            voicing = pno[1:4] if len(pno) >= 4 else pno
            if b < 54:
                tr.add_chord(b + 0.125, voicing, min(d, 0.45), 68, strum=0.012, humanize_t=0.003)
            elif b == 55:
                tr.add_chord(b, voicing + [transpose_note(voicing[-1], 12)], 0.75, 76, strum=0.018)


def write_bass(tr: TrackBuilder, H):
    """Electric Bass (Finger): warm melodic basslines, tight pocket grooves, walking jazz-fusion lines."""
    for idx, sl in enumerate(H):
        b, d, root = sl["bar"], sl["dur"], sl["bass"]
        fifth = transpose_note(root, 7)
        octv = transpose_note(root, 12)
        next_root = H[idx + 1]["bass"] if idx + 1 < len(H) else root
        # Smooth approach tone (half-step or whole-step into next root)
        nr_deg = mp.N(next_root).degree
        r_deg = mp.N(root).degree
        approach_deg = nr_deg - 1 if nr_deg > r_deg else nr_deg + 1
        approach = str(mp.degree_to_note(approach_deg))

        # Intro: silent until subtle low warmth on bars 6-7
        if b < 6:
            continue
        elif 6 <= b < 8:
            tr.add(b, root, d * 0.90, 74 if b < 7 else 82, humanize_t=0.003)

        # Theme A1 & A2 (Bars 8-23): bouncy, melodic fingerstyle groove
        elif 8 <= b < 24:
            vel = 88 if b < 16 else 94
            if d >= 0.75:
                tr.add(b + 0.0, root, 0.34, vel, humanize_t=0.003, humanize_v=3)
                tr.add(b + 0.375, fifth, 0.12, vel - 8, humanize_t=0.003, humanize_v=3)
                tr.add(b + 0.50, octv, 0.22, vel - 4, humanize_t=0.003, humanize_v=3)
                tr.add(b + 0.75, fifth, 0.12, vel - 6, humanize_t=0.003, humanize_v=3)
                tr.add(b + 0.875, approach, 0.11, vel - 4, humanize_t=0.003, humanize_v=3)
            else:
                tr.add(b, root, d * 0.65, vel, humanize_t=0.003)
                tr.add(b + d * 0.70, approach, d * 0.28, vel - 6, humanize_t=0.003)

        # Chorus B1 (Bars 24-39): driving cinematic groove locked with kick drum
        elif 24 <= b < 40:
            vel = 96 if b < 32 else 100
            if d >= 0.75:
                tr.add(b + 0.0, root, 0.34, vel, humanize_t=0.0025, humanize_v=3)
                tr.add(b + 0.375, root, 0.11, vel - 6, humanize_t=0.0025)
                tr.add(b + 0.50, fifth, 0.22, vel - 2, humanize_t=0.0025)
                tr.add(b + 0.75, octv, 0.11, vel - 4, humanize_t=0.0025)
                tr.add(b + 0.875, approach, 0.11, vel - 2, humanize_t=0.0025)
            else:
                tr.add(b, root, d * 0.60, vel)
                tr.add(b + d * 0.65, fifth, d * 0.32, vel - 6)

        # Jazz-Fusion Interlude (Bars 40-55): funky, syncopated walking/slap-pocket bass!
        elif 40 <= b < 56:
            vel = 98
            if b == 55:
                # Big sustained break note
                tr.add(b, root, 0.72, 100)
            elif d >= 0.75:
                b7 = transpose_note(root, 10)
                tr.add(b + 0.0, root, 0.18, vel, humanize_t=0.0025)
                tr.add(b + 0.1875, octv, 0.10, vel - 6, humanize_t=0.0025)
                tr.add(b + 0.375, fifth, 0.14, vel - 2, humanize_t=0.0025)
                tr.add(b + 0.5625, b7, 0.12, vel - 4, humanize_t=0.0025)
                tr.add(b + 0.75, octv, 0.10, vel - 5, humanize_t=0.0025)
                tr.add(b + 0.875, approach, 0.11, vel - 2, humanize_t=0.0025)
            else:
                tr.add(b, root, d * 0.55, vel)
                tr.add(b + d * 0.60, approach, d * 0.35, vel - 4)

        # Bridge (Bars 56-63): bass drops out on 56-59 for pure orchestral intimacy, enters softly on 60-63!
        elif 60 <= b < 64:
            tr.add(b, root, d * 0.92, 76, humanize_t=0.004)

        # Bridge Swell (Bars 64-71): pulsing 8th-note crescendo into G Major!
        elif 64 <= b < 72:
            prog = (b - 64) / 7.0
            vel = int(80 + prog * 24)
            steps = max(2, int(round(d * 8)))
            for s in range(steps):
                n = octv if (s == 6 and b >= 68) else root
                tr.add(b + s * 0.125, n, 0.11, vel - (6 if s % 2 == 1 else 0), humanize_t=0.002)

        # Grand Finale (Bars 72-91): powerful, soaring melodic bass in G Major!
        elif 72 <= b < 92:
            vel = 102 if b < 88 else 104
            if b == 91:
                tr.add(b, root, 0.95, 92)
            elif d >= 0.75:
                tr.add(b + 0.0, root, 0.24, vel, humanize_t=0.002)
                tr.add(b + 0.25, fifth, 0.11, vel - 8, humanize_t=0.002)
                tr.add(b + 0.375, root, 0.12, vel - 4, humanize_t=0.002)
                tr.add(b + 0.50, octv, 0.20, vel - 2, humanize_t=0.002)
                tr.add(b + 0.75, fifth, 0.11, vel - 6, humanize_t=0.002)
                tr.add(b + 0.875, approach, 0.11, vel - 2, humanize_t=0.002)
            else:
                tr.add(b, root, d * 0.58, vel)
                tr.add(b + d * 0.62, approach, d * 0.34, vel - 4)

        # Twilight Coda (Bars 92-100): soft warm roots fading away
        elif 92 <= b < 96:
            tr.add(b, root, d * 0.88, max(54, 72 - int((b - 92) * 5)), humanize_t=0.004)


def write_flute(tr: TrackBuilder):
    """Flute: expressive main storyteller (Theme A1, A2, Chorus B1, Fusion stabs, Bridge duet, Finale A+B counterpoint, Coda)."""
    tr.cc(0.0, 11, 95)
    tr.cc(0.0, 1, 18)  # subtle natural vibrato

    # Theme A1 (Bars 8-15)
    tr.cc_ramp(7.8, 8.2, 11, 72, 102, steps=4)
    tr.add_phrase(8.0, THEME_A1, base_vel=92, legato=0.95)

    # Theme A2 (Bars 16-23)
    tr.cc_ramp(16.0, 20.0, 11, 96, 110, steps=6)
    tr.add_phrase(16.0, THEME_A2_FLUTE, base_vel=96, legato=0.96)

    # Chorus B1 (Bars 24-39) - soaring unison/octave with Violin
    tr.cc_ramp(24.0, 38.0, 11, 104, 118, steps=8)
    tr.cc(24.0, 1, 28)
    tr.add_phrase(24.0, CHORUS_B_LEAD, base_vel=98, legato=0.96)

    # Jazz-Fusion Interlude (Bars 40-55): cheeky staccato call-and-response stabs!
    tr.cc(40.0, 11, 100)
    tr.cc(40.0, 1, 12)
    stabs = [
        (41.625, [("E5", 0.08, 0.95), ("G5", 0.08, 1.00), ("A5", 0.14, 1.06)]),
        (43.625, [("F5", 0.08, 0.96), ("G5", 0.08, 1.02), ("A5", 0.14, 1.08)]),
        (45.50,  [("E5", 0.10, 0.94), ("G5", 0.10, 1.00), ("Bb5", 0.16, 1.06)]),
        (47.25,  [("G5", 0.10, 0.96), ("F5", 0.10, 0.94), ("Eb5", 0.15, 1.00)]),
        # Playful trills answering the Piano Solo
        (49.50,  [("A5", 0.0625, 0.92), ("Bb5", 0.0625, 0.96), ("A5", 0.0625, 0.92), ("F#5", 0.18, 0.98)]),
        (51.50,  [("G5", 0.08, 0.95), ("Bb5", 0.08, 1.00), ("C#6", 0.20, 1.06)]),
        (54.0,   [("A5", 0.125, 0.96), ("Bb5", 0.125, 1.00), ("C6", 0.125, 1.04), ("C6", 0.125, 1.04),
                  ("D6", 0.125, 1.08), ("E6", 0.125, 1.12), ("F6", 0.25, 1.14)]),
    ]
    for st, phr in stabs:
        tr.add_phrase(st, phr, base_vel=92, legato=0.80)

    # Bridge Duet (Bars 60-63) & Swell (Bars 64-71)
    tr.cc(59.8, 1, 24)
    tr.cc_ramp(59.8, 63.5, 11, 76, 102, steps=8)
    tr.add_phrase(60.0, BRIDGE_FLUTE_DUET, base_vel=86, legato=0.98)

    tr.cc_ramp(64.0, 71.5, 11, 88, 120, steps=10)
    tr.add_phrase(64.0, BRIDGE_SWELL_LEAD, base_vel=94, legato=0.97)

    # Grand Finale in G Major (Bars 72-87):
    # Bars 72-79: Flute joins Violin soaring on Chorus B2a in G Major! (exact 8.0-bar slice [:34])
    tr.cc(72.0, 11, 116)
    tr.cc(72.0, 1, 30)
    b2_g = transpose_phrase(CHORUS_B_LEAD, 2)
    tr.add_phrase(72.0, b2_g[:34], base_vel=100, legato=0.97)

    # Bars 80-87: DOUBLE-THEME COUNTERPOINT!!
    # While Violin carries Chorus B2b in G Major, Flute sings Theme A in G Major right against it!
    a_counter_g = [
        # Bar 80 (Am9)
        ("E5", 0.125, 0.96), ("G5", 0.375, 1.06), ("A5", 0.125, 1.02), ("B5", 0.25, 1.08), ("A5", 0.125, 1.00),
        # Bar 81 (D13)
        ("F#5", 0.25, 1.02), ("A5", 0.25, 1.06), ("G5", 0.25, 1.02), ("E5", 0.25, 0.98),
        # Bar 82 (Bm7 -> E7#9)
        ("D5", 0.125, 0.96), ("F#5", 0.375, 1.06), ("G#5", 0.25, 1.08), ("B5", 0.25, 1.10),
        # Bar 83 (Am9 -> B7/D#)
        ("C6", 0.25, 1.12), ("A5", 0.25, 1.06), ("G5", 0.25, 1.04), ("F#5", 0.25, 1.02),
        # Bar 84 (Em9 -> Em9/D)
        ("G5", 0.25, 1.06), ("B5", 0.25, 1.10), ("D6", 0.375, 1.14), ("B5", 0.125, 1.06),
        # Bar 85 (Cmaj9 -> A9/C#)
        ("B5", 0.25, 1.08), ("A5", 0.25, 1.06), ("B5", 0.25, 1.10), ("C#6", 0.25, 1.14),
        # Bar 86 (G/D -> D13sus4)
        ("D6", 0.50, 1.16), ("B5", 0.25, 1.08), ("A5", 0.25, 1.04),
        # Bar 87 (Em9 - deceptive peak!)
        ("G5", 0.75, 1.10), (None, 0.25, 0.0),
    ]
    tr.add_phrase(80.0, a_counter_g, base_vel=100, legato=0.97)

    # Apotheosis (Bars 88-91)
    tr.add_phrase(88.0, APOTHEOSIS_LEAD_G, base_vel=102, legato=0.98)

    # Twilight Coda (Bars 92-100): Flute opens bars 92-95 tenderly (exact 4.0-bar slice [:16])
    tr.cc_ramp(91.8, 96.0, 11, 90, 72, steps=8)
    tr.cc(92.0, 1, 18)
    tr.add_phrase(92.0, CODA_LEAD_G[:16], base_vel=82, legato=0.97)
    # Final delicate octave shimmer on bar 99
    tr.cc_ramp(98.8, 100.8, 11, 72, 32, steps=8)
    tr.add(99.0, "B5", 1.75, 68, humanize_t=0.004)


def write_violin(tr: TrackBuilder):
    """Solo Violin: expressive lyrical foil — harmonies in A2, soaring lead in Choruses & Finale, tender Coda."""
    tr.cc(0.0, 11, 90)
    tr.cc(0.0, 1, 26)

    # Theme A2 harmony & counter-line (Bars 16-23)
    tr.cc_ramp(15.8, 20.0, 11, 78, 106, steps=8)
    tr.add_phrase(16.0, THEME_A2_VIOLIN_HARM, base_vel=90, legato=0.98)

    # Chorus B1 (Bars 24-39): lush singing lead
    tr.cc_ramp(24.0, 38.0, 11, 102, 116, steps=8)
    tr.cc(24.0, 1, 34)
    tr.add_phrase(24.0, CHORUS_B_LEAD, base_vel=98, legato=0.98)

    # Bridge Swell (Bars 64-71): joins Flute & Cello climbing into modulation
    tr.cc_ramp(63.8, 71.8, 11, 76, 120, steps=12)
    tr.add_phrase(64.0, BRIDGE_SWELL_LEAD, base_vel=96, legato=0.98)

    # Grand Modulated Finale (Bars 72-87): soaring G Major Chorus B2 lead!
    tr.cc(72.0, 11, 118)
    tr.cc(72.0, 1, 38)
    b2_g = transpose_phrase(CHORUS_B_LEAD, 2)
    # Tweak the very last note on bar 87 (Em9 deceptive resolution) to G5 -> B5 lift
    b2_g[-2] = ("G5", 0.50, 1.12)
    b2_g[-1] = ("B5", 0.25, 1.10)
    b2_g.append((None, 0.25, 0.0))
    tr.add_phrase(72.0, b2_g, base_vel=102, legato=0.98)

    # Apotheosis (Bars 88-91): soaring G Major climax
    tr.add_phrase(88.0, APOTHEOSIS_LEAD_G, base_vel=104, legato=0.98)

    # Twilight Coda (Bars 92-100): joins in at exact Bar 96 (slice [16:]) for the poignant final cadence
    tr.cc_ramp(95.8, 98.5, 11, 86, 76, steps=6)
    tr.add_phrase(96.0, CODA_LEAD_G[16:], base_vel=82, legato=0.98)
    tr.cc_ramp(99.0, 100.9, 11, 78, 24, steps=10)


def write_cello(tr: TrackBuilder, H):
    """Solo Cello: warm low-mid counter-melodies in A1/Chorus, stars in the Emotional Bridge, rich Finale foundation."""
    tr.cc(0.0, 11, 88)
    tr.cc(0.0, 1, 24)

    # Intro warm sustained drone-like sigh on Bars 4-7
    tr.cc_ramp(4.0, 7.8, 11, 48, 92, steps=8)
    tr.add_phrase(4.0, [
        ("D3", 1.0, 0.86), ("G3", 1.0, 0.90), ("Bb3", 0.5, 0.94), ("C4", 0.5, 0.98), ("E4", 0.95, 1.02)
    ], base_vel=82, legato=0.98)

    # Chorus B1 warm melodic cello lines (Bars 24-39)
    tr.cc_ramp(24.0, 38.0, 11, 90, 106, steps=8)
    for sl in H:
        b, d = sl["bar"], sl["dur"]
        if 24 <= b < 40:
            note = transpose_note(sl["bass"], 12)
            tr.add(b, note, d * 0.94, 86, humanize_t=0.004)

    # EMOTIONAL BRIDGE STAR SOLO (Bars 56-63)!
    tr.cc(55.8, 1, 34)
    tr.cc_ramp(55.8, 58.5, 11, 82, 108, steps=8)
    tr.cc_ramp(59.0, 62.5, 11, 96, 112, steps=8)
    tr.cc_ramp(62.5, 63.9, 11, 112, 96, steps=4)
    tr.add_phrase(56.0, BRIDGE_CELLO_SOLO, base_vel=96, legato=0.98)

    # Bridge Swell (Bars 64-71): passionate rising octave below lead
    tr.cc_ramp(64.0, 71.5, 11, 92, 118, steps=10)
    tr.add_phrase(64.0, transpose_phrase(BRIDGE_SWELL_LEAD, -12), base_vel=94, legato=0.98)

    # Grand Finale (Bars 72-91): lush resonant baritone counter-lines
    tr.cc(72.0, 11, 108)
    for sl in H:
        b, d = sl["bar"], sl["dur"]
        if 72 <= b < 92:
            note = transpose_note(sl["bass"], 12)
            tr.add(b, note, d * 0.95, 92, humanize_t=0.003)

    # Coda warm low sigh (Bars 92-100)
    tr.cc_ramp(92.0, 100.8, 11, 82, 26, steps=12)
    coda_cello = [
        ("G3", 1.0, 0.86), ("F#3", 1.0, 0.84), ("E3", 1.0, 0.82), ("C3", 1.0, 0.82),
        ("A2", 1.0, 0.80), ("C3", 1.0, 0.80), ("D3", 1.0, 0.78), ("G2", 1.9, 0.76),
    ]
    tr.add_phrase(92.0, coda_cello, base_vel=78, legato=0.98)


def write_strings(tr: TrackBuilder, H):
    """String Ensemble 1: lush cinematic harmonic bed with breathing CC11 expression curves."""
    tr.cc(0.0, 11, 40)

    # Expression arcs across the entire piece so strings breathe like a real orchestra
    tr.cc_ramp(0.0, 7.8, 11, 32, 86, steps=12)     # Intro mist swelling
    tr.cc_ramp(19.5, 23.8, 11, 48, 98, steps=8)    # A2 emotional swell into Chorus
    tr.cc_ramp(24.0, 31.5, 11, 88, 102, steps=8)   # Chorus B1a
    tr.cc_ramp(32.0, 38.5, 11, 96, 112, steps=8)   # Chorus B1b climax
    tr.cc_ramp(38.8, 39.9, 11, 110, 62, steps=4)   # Release into Fusion Interlude
    tr.cc_ramp(54.0, 55.8, 11, 60, 100, steps=6)   # Brief swell into break
    tr.cc_ramp(56.0, 63.5, 11, 56, 84, steps=10)   # Bridge ethereal halo
    tr.cc_ramp(64.0, 71.8, 11, 76, 122, steps=14)  # Huge modulation crescendo!
    tr.cc_ramp(72.0, 87.5, 11, 108, 120, steps=10) # Grand Finale full glory
    tr.cc_ramp(88.0, 91.5, 11, 120, 92, steps=8)   # Apotheosis -> gentle landing
    tr.cc_ramp(92.0, 100.9, 11, 78, 22, steps=14)  # Twilight fade to silence

    for sl in H:
        b, d, strg = sl["bar"], sl["dur"], sl["strg"]

        # Silent during light bouncy Theme A1 (8-19) and Fusion Interlude (40-53) for contrast!
        if (8 <= b < 20) or (40 <= b < 54):
            continue

        if b < 8:
            tr.add_chord(b, strg, d * 0.98, 66, humanize_t=0.004, humanize_v=2)
        elif 20 <= b < 24:
            tr.add_chord(b, strg, d * 0.98, 76, humanize_t=0.003, humanize_v=2)
        elif 24 <= b < 40:
            tr.add_chord(b, strg, d * 0.98, 82 if b < 32 else 88, humanize_t=0.003, humanize_v=2)
        elif 54 <= b < 56:
            tr.add_chord(b, strg, min(d, 0.78), 86)
        elif 56 <= b < 64:
            tr.add_chord(b, strg, d * 0.98, 68, humanize_t=0.005, humanize_v=2)
        elif 64 <= b < 72:
            vel = int(76 + ((b - 64) / 7.0) * 20)
            tr.add_chord(b, strg, d * 0.98, vel, humanize_t=0.003, humanize_v=2)
        elif 72 <= b < 92:
            # Add high octave shimmer on the Finale!
            voicing = strg if len(strg) >= 5 else strg + [transpose_note(strg[0], 12)]
            tr.add_chord(b, voicing, d * 0.98, 90 if b < 88 else 94, humanize_t=0.003, humanize_v=2)
        else:
            tr.add_chord(b, strg, d * 0.98, 66, humanize_t=0.005, humanize_v=2)


def write_pizzicato(tr: TrackBuilder, H):
    """Pizzicato Strings: playful, buoyant chamber pulse in Theme A1/A2 and funky stabs in Fusion Interlude."""
    for sl in H:
        b, d, pno = sl["bar"], sl["dur"], sl["pno"]
        tri = pno[1:4] if len(pno) >= 4 else pno

        if 8 <= b < 24:
            vel = 78 if b < 16 else 84
            # Playful bouncy offbeat chamber rhythm
            if d >= 0.75:
                tr.add(b + 0.0, pno[0], 0.10, vel - 4, humanize_t=0.003)
                tr.add_chord(b + 0.25, tri, 0.10, vel, humanize_t=0.003)
                tr.add(b + 0.50, pno[1], 0.10, vel - 6, humanize_t=0.003)
                tr.add_chord(b + 0.625, tri, 0.10, vel - 2, humanize_t=0.003)
                tr.add_chord(b + 0.875, tri[1:], 0.08, vel - 6, humanize_t=0.003)
            else:
                tr.add_chord(b + 0.125, tri, 0.10, vel, humanize_t=0.003)
                tr.add_chord(b + 0.375, tri, 0.10, vel - 4, humanize_t=0.003)

        # Funky rhythmic stabs in the Jazz-Fusion Interlude (Bars 40-47)
        elif 40 <= b < 48:
            if d >= 0.75:
                tr.add_chord(b + 0.125, tri, 0.08, 80, humanize_t=0.003)
                tr.add_chord(b + 0.50, tri, 0.08, 84, humanize_t=0.003)
                tr.add_chord(b + 0.625, tri, 0.08, 76, humanize_t=0.003)
            else:
                tr.add_chord(b + 0.25, tri, 0.08, 82, humanize_t=0.003)

        # Crisp driving pulse in the Bridge Swell (Bars 64-68)
        elif 64 <= b < 68:
            steps = max(2, int(round(d * 4)))
            for s in range(steps):
                tr.add_chord(b + s * 0.25, tri, 0.10, 74 + s * 2, humanize_t=0.003)


def write_french_horn(tr: TrackBuilder):
    """French Horn: noble cinematic counter-melodies in Chorus B1, Bridge Swell, and Grand Modulated Finale."""
    tr.cc(0.0, 11, 90)

    # Chorus B1 (Bars 24-39)
    tr.cc_ramp(23.8, 25.5, 11, 72, 102, steps=6)
    tr.cc_ramp(32.0, 38.5, 11, 98, 112, steps=8)
    tr.add_phrase(24.0, CHORUS_HORN_COUNTER, base_vel=92, legato=0.96)

    # Bridge Swell (Bars 66-71): noble rising brass call announcing the key change!
    tr.cc_ramp(65.8, 71.8, 11, 64, 120, steps=12)
    horn_build = [
        # Bar 66 (Am7 -> Dm9)
        ("E4", 0.50, 0.88), ("F4", 0.50, 0.92),
        # Bar 67 (Ebmaj9) - dramatic heroic horn fifth!
        ("G4", 0.50, 1.00), ("Bb4", 0.50, 1.04),
        # Bar 68 (Cm9)
        ("C5", 0.50, 1.06), ("D5", 0.50, 1.08),
        # Bar 69 (D13sus4)
        ("G4", 0.25, 1.04), ("A4", 0.25, 1.08), ("C5", 0.50, 1.10),
        # Bar 70 (D7sus4 -> D7/F#)
        ("D5", 0.50, 1.12), ("C5", 0.25, 1.10), ("B4", 0.25, 1.08),
        # Bar 71 (D9)
        ("A4", 0.25, 1.10), ("B4", 0.25, 1.12), ("C5", 0.25, 1.14), ("D5", 0.25, 1.16),
    ]
    tr.add_phrase(66.0, horn_build, base_vel=94, legato=0.96)

    # Grand Finale in G Major (Bars 72-87): transposed +2 semitones, bold and soaring!
    tr.cc(72.0, 11, 114)
    tr.add_phrase(72.0, transpose_phrase(CHORUS_HORN_COUNTER, 2), base_vel=98, legato=0.96)

    # Apotheosis (Bars 88-91): radiant final horn fanfare
    tr.cc_ramp(88.0, 91.9, 11, 116, 78, steps=8)
    apoth_horn = [
        ("G4", 0.50, 1.08), ("B4", 0.50, 1.12),
        ("C5", 0.50, 1.12), ("Eb5", 0.50, 1.10),
        ("D5", 0.50, 1.10), ("C5", 0.25, 1.04), ("A4", 0.25, 1.00),
        ("B4", 0.90, 1.02),
    ]
    tr.add_phrase(88.0, apoth_horn, base_vel=98, legato=0.97)


def write_choir(tr: TrackBuilder, H):
    """Choir Aahs: subtle heavenly atmospheric halo in Bridge, Grand Finale, and Apotheosis."""
    tr.cc(0.0, 11, 30)
    tr.cc_ramp(56.0, 63.0, 11, 36, 76, steps=10)
    tr.cc_ramp(64.0, 71.8, 11, 68, 108, steps=12)
    tr.cc_ramp(72.0, 89.5, 11, 96, 112, steps=10)
    tr.cc_ramp(90.0, 92.5, 11, 106, 30, steps=8)

    for sl in H:
        b, d, strg = sl["bar"], sl["dur"], sl["strg"]
        if 56 <= b < 92:
            # Keep choir in silky upper-mid 3-voice open harmony so it never muddies the mix
            voicing = strg[:3]
            vel = 64 if b < 64 else (74 if b < 72 else 80)
            tr.add_chord(b, voicing, d * 0.98, vel, humanize_t=0.005, humanize_v=2)


def write_timpani(tr: TrackBuilder, H):
    """Timpani: dramatic swells, low resonant punctuation in Choruses, Bridge build, and Finale."""
    # Gentle low roll on Bar 7 into Theme A1
    for i in range(8):
        tr.add(7.0 + i * 0.125, "C2", 0.12, 46 + i * 5)

    # Chorus B1 tasteful resonant downbeats on major arrivals
    for sl in H:
        b, bass = sl["bar"], sl["bass"]
        # Map bass into Timpani's best resonant octave (E2..F3)
        deg = mp.N(bass).degree
        while deg < 40:
            deg += 12
        while deg > 55:
            deg -= 12
        timp_n = str(mp.degree_to_note(deg))

        if b in (24, 28, 32, 36, 39):
            tr.add(b, timp_n, 0.35, 86, humanize_t=0.003)
        elif b == 63:
            # Soft eerie roll on A2 at end of intimate bridge
            for i in range(8):
                tr.add(63.0 + i * 0.125, "A2", 0.12, 42 + i * 6)
        elif 67 <= b < 72:
            # Driving cinematic crescendo roll into G Major!
            steps = 8 if b < 71 else 16
            step_d = 1.0 / steps
            base_v = 60 + (b - 67) * 9
            for i in range(steps):
                v = min(114, base_v + int(i * (18 / steps)))
                tr.add(b + i * step_d, timp_n, step_d * 0.9, v, humanize_t=0.002)
        elif 72 <= b < 92:
            if b in (72, 76, 80, 84, 88, 91):
                tr.add(b, timp_n, 0.45, 98 if b < 91 else 90, humanize_t=0.002)
            elif b in (75, 79, 83, 87, 90):
                tr.add(b + 0.5, timp_n, 0.22, 84)
                tr.add(b + 0.75, timp_n, 0.22, 92)


def write_taiko(tr: TrackBuilder):
    """Taiko Drum: epic cinematic thunder on the Bridge build (Bars 68-71) and Grand Finale (Bars 72-91)."""
    # Bridge build (Bars 68-71)
    for b in range(68, 72):
        base = 76 + (b - 68) * 8
        tr.add(b + 0.0, "G2", 0.22, base, humanize_t=0.003)
        tr.add(b + 0.375, "D2", 0.18, base - 6, humanize_t=0.003)
        tr.add(b + 0.50, "G2", 0.22, base + 2, humanize_t=0.003)
        if b >= 70:
            tr.add(b + 0.75, "D2", 0.12, base + 4)
            tr.add(b + 0.875, "G2", 0.12, base + 8)

    # Grand Finale (Bars 72-90): driving heroic ostinato
    for b in range(72, 91):
        v = 96 if b < 88 else 102
        tr.add(b + 0.0, "G2", 0.22, v, humanize_t=0.003)
        tr.add(b + 0.375, "D2", 0.16, v - 10, humanize_t=0.003)
        tr.add(b + 0.625, "D2", 0.16, v - 8, humanize_t=0.003)
        if b % 4 == 3:
            # Cinematic 3-hit cadence fill
            tr.add(b + 0.75, "G2", 0.12, v - 2)
            tr.add(b + 0.875, "G2", 0.12, v + 4)
    # Final deep boom on Bar 91
    tr.add(91.0, "G2", 0.50, 96)


def write_drums(tr: TrackBuilder):
    """Standard Drum Kit (Channel 9): organic grooves, ghost notes, jazz-fusion pocket, realistic fills."""
    def hit(t, name, vel, ht=0.0025, hv=3):
        tr.add(t, DRUM[name], 0.08, vel, humanize_t=ht, humanize_v=hv)

    # Intro: delicate triangle shimmer & soft cymbal swell on Bar 7
    hit(2.0, "TRI", 54)
    hit(6.0, "TRI", 58)
    for i in range(8):
        hit(7.0 + i * 0.125, "SHK", 42 + i * 5)
    hit(7.875, "S", 58)
    hit(7.9375, "S", 68)

    # Theme A1 (Bars 8-15): intimate acoustic groove (cross-stick rim, silky hats, shaker, soft kick)
    for b in range(8, 16):
        if b == 8:
            hit(b, "SPL", 76)
        hit(b + 0.0, "K", 84)
        hit(b + 0.375, "K", 74)
        if b % 2 == 1:
            hit(b + 0.625, "K", 72)
        hit(b + 0.25, "RIM", 78)
        hit(b + 0.75, "RIM", 80)
        for s in range(8):
            hat_v = 64 if s % 2 == 0 else 48
            hit(b + s * 0.125, "CHH", hat_v)
            if s % 2 == 1:
                hit(b + s * 0.125, "SHK", 46)
        if b == 15:
            # Tasteful lift fill into A2
            hit(b + 0.75, "S", 76)
            hit(b + 0.875, "HT", 80)
            hit(b + 0.9375, "MT", 82)

    # Theme A2 (Bars 16-23): warm full acoustic snare + ghost notes + open hat accents
    for b in range(16, 24):
        if b == 16:
            hit(b, "CR1", 82)
        hit(b + 0.0, "K", 92)
        hit(b + 0.375, "K", 82)
        hit(b + 0.625, "K", 78)
        hit(b + 0.25, "S", 88)
        hit(b + 0.4375, "S2", 42)  # soft ghost note!
        hit(b + 0.75, "S", 92)
        hit(b + 0.9375, "S2", 44)  # soft ghost note!
        for s in range(8):
            if s == 7 and b % 2 == 1 and b < 23:
                hit(b + s * 0.125, "OHH", 68)
            else:
                hit(b + s * 0.125, "CHH", 70 if s % 2 == 0 else 52)
        if b == 23:
            # Driving tom/snare fill launching Chorus B1!
            hit(b + 0.50, "S", 86)
            hit(b + 0.625, "S", 82)
            hit(b + 0.75, "HT", 90)
            hit(b + 0.8125, "MT", 92)
            hit(b + 0.875, "LT", 96)
            hit(b + 0.9375, "K", 94)

    # Chorus B1 (Bars 24-39): wide cinematic groove (hats on B1a -> shimmering Ride + Tambourine on B1b!)
    for b in range(24, 40):
        is_b1b = b >= 32
        if b in (24, 32):
            hit(b, "CR1", 96)
        elif b in (28, 36):
            hit(b, "CR2", 86)
        hit(b + 0.0, "K", 98)
        hit(b + 0.375, "K", 88)
        hit(b + 0.50, "K", 82)
        if b % 2 == 1:
            hit(b + 0.875, "K", 84)
        hit(b + 0.25, "S", 96)
        hit(b + 0.75, "S", 100)
        hit(b + 0.4375, "S2", 46)
        for s in range(8):
            cym = "RIDE" if is_b1b else "CHH"
            v = (78 if s % 2 == 0 else 62) if is_b1b else (74 if s % 2 == 0 else 56)
            hit(b + s * 0.125, cym, v)
            if is_b1b and s % 2 == 1:
                hit(b + s * 0.125, "TAMB", 54)
        if b == 31:
            hit(b + 0.75, "S", 94)
            hit(b + 0.875, "HT", 92)
            hit(b + 0.9375, "MT", 96)
        elif b == 39:
            hit(b + 0.0, "CR1", 90)
            hit(b + 0.75, "S", 82)
            hit(b + 0.875, "S2", 74)

    # Jazz-Fusion Interlude (Bars 40-55): tight syncopated funk-jazz pocket!
    for b in range(40, 55):
        if b == 40:
            hit(b, "SPL", 82)
        elif b == 48:
            hit(b, "CR2", 88)
        # Syncopated kick
        hit(b + 0.0, "K", 94)
        hit(b + 0.1875, "K", 76)
        hit(b + 0.5625, "K", 86)
        if b % 2 == 1:
            hit(b + 0.875, "K", 82)
        # Crisp backbeat + juicy 16th ghost notes
        hit(b + 0.25, "S", 92)
        hit(b + 0.4375, "S2", 48)
        hit(b + 0.6875, "S2", 46)
        hit(b + 0.75, "S", 96)
        hit(b + 0.9375, "S2", 50)
        # 16th hi-hat / ride-bell groove
        use_ride = b >= 48
        for s in range(16):
            t = b + s * 0.0625
            if use_ride:
                if s % 2 == 0:
                    hit(t, "BELL" if s in (0, 6, 12) else "RIDE", 74 if s % 4 == 0 else 58)
            else:
                if s == 6:
                    hit(t, "OHH", 72)
                elif s == 7:
                    hit(t, "PHH", 54)
                else:
                    hit(t, "CHH", 68 if s % 4 == 0 else (56 if s % 2 == 0 else 40))
        if b == 47:
            hit(b + 0.625, "S", 86)
            hit(b + 0.75, "HT", 90)
            hit(b + 0.875, "LT", 94)
        elif b == 54:
            # Syncopated unison kicks on Gm9 -> Am7 -> Bbmaj7 climb!
            hit(b + 0.0, "CR1", 86)
            hit(b + 0.375, "CR2", 86)
            hit(b + 0.75, "S", 94)
            hit(b + 0.875, "S", 98)
    # Bar 55: Dramatic resonant crash & silence before Emotional Bridge
    hit(55.0, "CR1", 92)
    hit(55.0, "K", 96)

    # Bridge (Bars 56-63): SILENT for pure orchestral intimacy!
    # Bridge Swell (Bars 64-71): building cinematic percussion into G Major!
    for b in range(64, 72):
        prog = (b - 64) / 7.0
        if b < 68:
            # Soft pulsing ride & shaker awakening
            for s in range(4):
                hit(b + s * 0.25, "RIDE", int(54 + prog * 28))
            hit(b + 0.0, "K", int(68 + prog * 24))
        else:
            # Driving 8th-note snare/tom crescendo!
            for s in range(8):
                v = int(68 + prog * 28 + s * 1.8)
                hit(b + s * 0.125, "S" if b < 71 else ("S" if s < 4 else "HT" if s < 6 else "LT"), min(114, v))
            hit(b + 0.0, "K", int(88 + prog * 18))
            hit(b + 0.5, "K", int(86 + prog * 18))
            if b == 68:
                hit(b, "CR2", 84)
            if b == 71:
                hit(b + 0.875, "CR1", 94)

    # Grand Modulated Finale (Bars 72-91): massive triumphant groove!
    for b in range(72, 91):
        if b in (72, 80, 88):
            hit(b, "CR1", 104)
            hit(b, "CR2", 92)
        elif b in (76, 84):
            hit(b, "CR2", 94)
        hit(b + 0.0, "K", 104)
        hit(b + 0.375, "K", 94)
        hit(b + 0.50, "K", 88)
        hit(b + 0.875, "K", 90)
        hit(b + 0.25, "S", 102)
        hit(b + 0.75, "S", 106)
        hit(b + 0.4375, "S2", 52)
        for s in range(8):
            hit(b + s * 0.125, "RIDE", 82 if s % 2 == 0 else 66)
            if s % 2 == 1:
                hit(b + s * 0.125, "TAMB", 60)
        if b in (79, 87):
            # Heroic tom fill
            hit(b + 0.50, "S", 96)
            hit(b + 0.625, "HT", 96)
            hit(b + 0.75, "MT", 100)
            hit(b + 0.875, "LT", 104)
        elif b == 90:
            hit(b + 0.75, "S", 92)
            hit(b + 0.875, "MT", 90)

    # Bar 91: Big warm resolving crash, then drums exit peacefully for the Twilight Coda
    hit(91.0, "CR1", 96)
    hit(91.0, "K", 94)
    # Single delicate triangle chime on the final Coda chord
    hit(99.0, "TRI", 52)


def build_tempo_events() -> List[mp.event]:
    """Expressive tempo map: breathing intro, tight 112 BPM groove, 106 BPM bridge, 114 BPM climax, smooth ritardando."""
    tempo_points = [
        # Intro (Bars 0-7): gentle cinematic acceleration 100 -> 112 BPM
        (0.0, 100.0),
        (6.0, 103.0),
        (6.5, 106.0),
        (7.0, 109.0),
        (7.5, 111.0),
        # Main sections A1, A2, Chorus B1, Fusion Interlude (Bars 8-55): tight 112 BPM
        (8.0, 112.0),
        # Slight dramatic breath on Bar 55 break
        (55.5, 108.0),
        # Emotional Bridge (Bars 56-63): broad, aching 106 BPM
        (56.0, 106.0),
        # Bridge Swell (Bars 64-71): unstoppable acceleration into 114 BPM!
        (64.0, 108.0),
        (67.0, 110.0),
        (69.0, 112.0),
        (71.0, 113.0),
        # Grand Modulated Finale (Bars 72-91): exhilarating 114 BPM!
        (72.0, 114.0),
        # Slight majestic broadening on the final bar of Apotheosis
        (90.5, 110.0),
        (91.0, 107.0),
        # Twilight Coda (Bars 92-100): smooth organic ritardando from 104 down to 72 BPM
        (92.0, 104.0),
        (95.0, 100.0),
        (96.0, 96.0),
        (97.0, 90.0),
        (97.5, 86.0),
        (98.0, 82.0),
        (98.5, 78.0),
        (99.0, 74.0),
        (100.0, 72.0),
    ]
    return [
        mp.event("set_tempo", track=0, start_time=st, is_meta=True, tempo=mido.bpm2tempo(bpm))
        for st, bpm in tempo_points
    ]


def compose() -> mp.piece:
    H = build_harmony_timeline()

    # 16-Channel General MIDI Orchestration (carefully panned, balanced, and non-clipping)
    tracks = {
        "piano":   TrackBuilder("Acoustic Grand Piano", instrument=1,   channel=0,  pan=62, volume=106, reverb=48, chorus=10),
        "harp":    TrackBuilder("Orchestral Harp",      instrument=47,  channel=1,  pan=74, volume=98,  reverb=68, chorus=12),
        "celesta": TrackBuilder("Celesta",              instrument=9,   channel=2,  pan=80, volume=92,  reverb=72, chorus=15),
        "rhodes":  TrackBuilder("Electric Piano 1",     instrument=5,   channel=3,  pan=50, volume=94,  reverb=44, chorus=28),
        "vibes":   TrackBuilder("Vibraphone",           instrument=12,  channel=4,  pan=72, volume=104, reverb=52, chorus=18),
        "bass":    TrackBuilder("Electric Bass Finger", instrument=34,  channel=5,  pan=64, volume=112, reverb=12, chorus=6),
        "flute":   TrackBuilder("Flute",                instrument=74,  channel=6,  pan=56, volume=106, reverb=60, chorus=10),
        "violin":  TrackBuilder("Violin",               instrument=41,  channel=7,  pan=48, volume=104, reverb=62, chorus=14),
        "cello":   TrackBuilder("Cello",                instrument=43,  channel=8,  pan=76, volume=108, reverb=62, chorus=12),
        "drums":   TrackBuilder("Standard Drum Kit",    instrument=1,   channel=9,  pan=64, volume=108, reverb=26, chorus=0),
        "strings": TrackBuilder("String Ensemble 1",    instrument=49,  channel=10, pan=64, volume=88,  reverb=74, chorus=22),
        "pizz":    TrackBuilder("Pizzicato Strings",    instrument=46,  channel=11, pan=52, volume=98,  reverb=48, chorus=8),
        "horn":    TrackBuilder("French Horn",          instrument=61,  channel=12, pan=74, volume=96,  reverb=66, chorus=10),
        "choir":   TrackBuilder("Choir Aahs",           instrument=53,  channel=13, pan=64, volume=76,  reverb=82, chorus=24),
        "timpani": TrackBuilder("Timpani",              instrument=48,  channel=14, pan=56, volume=102, reverb=56, chorus=0),
        "taiko":   TrackBuilder("Taiko Drum",           instrument=117, channel=15, pan=70, volume=102, reverb=52, chorus=0),
    }

    # Populate each instrument part
    write_piano(tracks["piano"], H)
    write_harp(tracks["harp"], H)
    write_celesta(tracks["celesta"])
    write_rhodes(tracks["rhodes"], H)
    write_vibraphone(tracks["vibes"], H)
    write_bass(tracks["bass"], H)
    write_flute(tracks["flute"])
    write_violin(tracks["violin"])
    write_cello(tracks["cello"], H)
    write_drums(tracks["drums"])
    write_strings(tracks["strings"], H)
    write_pizzicato(tracks["pizz"], H)
    write_french_horn(tracks["horn"])
    write_choir(tracks["choir"], H)
    write_timpani(tracks["timpani"], H)
    write_taiko(tracks["taiko"])

    # Compile into a musicpy.piece
    order = [
        "piano", "harp", "celesta", "rhodes", "vibes", "bass",
        "flute", "violin", "cello", "drums", "strings", "pizz",
        "horn", "choir", "timpani", "taiko",
    ]
    mp_tracks = []
    instruments = []
    start_times = []
    channels = []
    track_names = []
    pans = []
    volumes = []
    other_messages = list(build_tempo_events())

    for idx, key in enumerate(order):
        tb = tracks[key]
        ch, st = tb.to_musicpy_chord()
        mp_tracks.append(ch)
        instruments.append(tb.instrument)
        start_times.append(st)
        channels.append(tb.channel)
        track_names.append(tb.name)
        pans.append([mp.pan(tb.pan, start_time=0, mode="value")])
        volumes.append([mp.volume(tb.volume, start_time=0, mode="value")])

        # Initial Reverb (CC91) & Chorus (CC93)
        other_messages.append(mp.event("control_change", track=idx, start_time=0.0, channel=tb.channel, control=91, value=tb.reverb))
        other_messages.append(mp.event("control_change", track=idx, start_time=0.0, channel=tb.channel, control=93, value=tb.chorus))

        # Per-track dynamic CCs (CC64 sustain, CC11 expression, CC1 vibrato)
        for cc_t, cc_num, cc_val in sorted(tb.ccs, key=lambda x: (x[0], x[1])):
            other_messages.append(
                mp.event("control_change", track=idx, start_time=cc_t, channel=tb.channel, control=cc_num, value=cc_val)
            )

    song = mp.piece(
        tracks=mp_tracks,
        instruments=instruments,
        bpm=100,
        start_times=start_times,
        track_names=track_names,
        channels=channels,
        name="Lanterns Over the Glass Sea",
        pan=pans,
        volume=volumes,
        other_messages=other_messages,
    )
    return song


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    song = compose()
    mp.write(song, name=MIDI_PATH)
    mid = mido.MidiFile(MIDI_PATH)
    total_notes = sum(1 for tr in mid.tracks for m in tr if m.type == "note_on" and m.velocity > 0)
    print(f"Wrote {MIDI_PATH}")
    print(f"Tracks: {len(mid.tracks)} | Total notes: {total_notes} | MIDI duration: {mid.length:.2f}s ({int(mid.length // 60)}:{mid.length % 60:05.2f})")


if __name__ == "__main__":
    main()
