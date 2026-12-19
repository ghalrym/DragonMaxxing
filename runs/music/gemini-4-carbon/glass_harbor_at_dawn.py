#!/usr/bin/env python3
"""
"Glass Harbor at Dawn" — A 6-Movement Symphonic Jazz-Fusion Suite in musicpy.

Movements (88 bars, ~3m 38s):
  I.   Prologue: Lanterns on Still Water        (Bars  0–15, Eb Major / C Dorian, 76–82 BPM rubato)
  II.  Awakening Groove: First Light            (Bars 16–31, Eb Major -> G Minor, 104 BPM)
  III. First Chorus: Sails Catch the Wind       (Bars 32–47, Eb Major -> E Dorian pivot, 108 BPM)
  IV.  Fusion Soli: Currents & Crosswinds       (Bars 48–63, E Dorian -> C13sus4 storm build, 114 BPM)
  V.   Grand Climax: Sunburst Above the Harbor  (Bars 64–79, Transposed up to F Major, 106 BPM)
  VI.  Epilogue: Reflections in Amber Glass     (Bars 80–87, F Major / Db Lydian coda, 82->60 BPM)
"""

import os
import math
import random
import musicpy as mp

# Ensure headless execution safety for pygame inside musicpy
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/music/gemini-4-carbon"
MID_PATH = os.path.join(OUT_DIR, "glass_harbor_at_dawn.mid")

RNG = random.Random(20261216)

# In musicpy, 1.0 = 1 full 4/4 bar, 0.25 = 1 quarter-note beat, 0.0625 = 1 sixteenth note.
BEAT = 0.25
EIGHTH = 0.125
SIXTEENTH = 0.0625


def note_obj(pitch_or_note, dur_bars: float, vel: int) -> mp.note:
    """Create a musicpy note via mp.N / mp.degree_to_note with clamped velocity and duration."""
    v = max(1, min(127, int(round(vel))))
    d = max(0.01, float(dur_bars))
    if isinstance(pitch_or_note, mp.note):
        n = mp.N(f"{pitch_or_note.name}{pitch_or_note.num}")
    elif isinstance(pitch_or_note, int):
        n = mp.degree_to_note(pitch_or_note)
    else:
        n = mp.N(str(pitch_or_note))
    n.duration = d
    n.volume = v
    return n


def chord_notes(spec, rootpitch: int = 4):
    """Resolve either a musicpy chord symbol (via mp.C) or an explicit list of note names."""
    if isinstance(spec, mp.chord):
        return list(spec.notes)
    if isinstance(spec, str):
        return list(mp.C(spec, rootpitch).notes)
    return [mp.N(x) if not isinstance(x, mp.note) else x for x in spec]


class TrackBuilder:
    """
    Collects musicpy notes/chords along exact bar timelines, prevents overlapping
    same-pitch note-off collisions on a MIDI channel, and compiles to an mp.chord track.
    """

    def __init__(self, name: str, instrument, channel: int, pan_val: int, vol_val: int):
        self.name = name
        self.instrument = instrument
        self.channel = channel
        self.pan_val = pan_val
        self.vol_val = vol_val
        self.events = []  # tuples of (start_bar, dur_bar, mp_note)
        self.ccs = []     # tuples of (start_bar, control, value)
        self.bends = []   # tuples of (start_bar, cents)

    def add_note(self, pitch, start_bar: float, dur_bars: float, vel: int, jitter: float = 0.0):
        t = max(0.0, float(start_bar) + (RNG.uniform(-jitter, jitter) if jitter > 0 else 0.0))
        n = note_obj(pitch, dur_bars, vel)
        self.events.append((t, float(dur_bars), n))

    def add_chord(
        self,
        pitches,
        start_bar: float,
        dur_bars: float,
        vel: int,
        roll_bars: float = 0.0,
        top_boost: int = 6,
        jitter: float = 0.0,
    ):
        ns = chord_notes(pitches)
        if not ns:
            return
        count = len(ns)
        for idx, n_item in enumerate(ns):
            offset = idx * roll_bars
            # Top note sings slightly brighter; inner voices sit gently underneath
            if idx == count - 1 and count > 1:
                v = vel + top_boost
            elif 0 < idx < count - 1:
                v = vel - 4
            else:
                v = vel + 2
            v += RNG.randint(-2, 2)
            d = max(0.015, dur_bars - offset)
            self.add_note(n_item, start_bar + offset, d, v, jitter=jitter)

    def add_line(self, phrase, bar_offset: float, vel_scale: float = 1.0, legato: float = 0.98, jitter: float = 0.0012):
        """
        Add a melodic phrase given as [(pitch, beat_start, beat_dur, vel), ...]
        where beat_start and beat_dur are in quarter-note beats (0..4 per bar).
        """
        for item in phrase:
            pitch, b_start, b_dur, vel = item
            if pitch is None or pitch == "R":
                continue
            start_bar = bar_offset + b_start * BEAT
            dur_bar = max(0.015, b_dur * BEAT * legato)
            v = int(round(vel * vel_scale)) + RNG.randint(-2, 2)
            self.add_note(pitch, start_bar, dur_bar, v, jitter=jitter)

    def add_cc(self, start_bar: float, control: int, value: int):
        self.ccs.append((max(0.0, float(start_bar)), int(control), max(0, min(127, int(round(value))))))

    def add_swell(self, start_bar: float, dur_bars: float, v_start: int, v_peak: int, v_end: int, peak_pos: float = 0.55, steps: int = 10, cc: int = 11):
        """Smooth CC11 expression (or CC1 vibrato) arch over a phrase."""
        for s in range(steps + 1):
            frac = s / steps
            t = start_bar + dur_bars * frac
            if frac <= peak_pos:
                u = frac / max(0.01, peak_pos)
                # Smooth cosine interpolation
                w = 0.5 - 0.5 * math.cos(math.pi * u)
                val = v_start + (v_peak - v_start) * w
            else:
                u = (frac - peak_pos) / max(0.01, 1.0 - peak_pos)
                w = 0.5 - 0.5 * math.cos(math.pi * u)
                val = v_peak + (v_end - v_peak) * w
            self.add_cc(t, cc, int(round(val)))

    def add_sustain_pedal(self, start_bar: float, end_bar: float):
        """Realistic piano damper pedal: lift slightly before end_bar, depress cleanly after start_bar."""
        on_t = start_bar + 0.006
        off_t = max(on_t + 0.01, end_bar - 0.010)
        self.add_cc(on_t, 64, 127)
        self.add_cc(off_t, 64, 0)

    def compile(self, ensure_anchor_zero: bool = False):
        """Compile collected events into a native musicpy mp.chord + start_time."""
        if not self.events:
            # Silent dummy note if a track were unused (all our tracks are used)
            c = mp.chord([note_obj("C4", 0.02, 1)], interval=[0.02])
            return c, 0.0

        # Sort by onset time, then MIDI degree
        sorted_ev = sorted(self.events, key=lambda x: (x[0], x[2].degree))

        # Prevent overlapping identical pitches on the same channel (avoids early note_off cutoffs)
        by_degree = {}
        cleaned = []
        for idx, (t, d, n) in enumerate(sorted_ev):
            deg = n.degree
            if deg in by_degree:
                prev_idx = by_degree[deg]
                prev_t, prev_d, prev_n = cleaned[prev_idx]
                gap = 0.002 if self.channel == 9 else 0.004
                if prev_t + prev_d > t - gap:
                    new_d = max(0.008, (t - gap) - prev_t)
                    prev_n.duration = new_d
                    cleaned[prev_idx] = (prev_t, new_d, prev_n)
            n.duration = d
            cleaned.append((t, d, n))
            by_degree[deg] = len(cleaned) - 1

        if ensure_anchor_zero and cleaned[0][0] > 0.0:
            # Anchor track 0 at bar 0.0 so piece-wide tempo meta-messages align to absolute bar 0
            anchor = note_obj("C1", 0.01, 1)
            cleaned.insert(0, (0.0, 0.01, anchor))

        start_time = cleaned[0][0]
        notes = []
        intervals = []
        for i in range(len(cleaned)):
            t, d, n = cleaned[i]
            notes.append(n)
            if i < len(cleaned) - 1:
                dt = max(0.0, cleaned[i + 1][0] - t)
                intervals.append(dt)
            else:
                intervals.append(d)

        ch = mp.chord(notes, interval=intervals)
        if self.bends:
            ch.pitch_bends = [
                mp.pitch_bend(cents, start_time=max(0.0, t - start_time), mode="cents", channel=self.channel)
                for (t, cents) in sorted(self.bends, key=lambda x: x[0])
            ]
        return ch, start_time


# ==============================================================================
# HARMONIC PLAN (88 Bars across 6 Movements)
# Each bar entry is a list of chord segments:
#   (beat_start, beat_dur, bass_note, Fifth_note, spread_voicing, upper_arp_tones)
# We combine musicpy's mp.C(...) chord structures with hand-voiced Bill Evans /
# Joe Hisaishi / Lyle Mays spread voicings for crystal-clear register balance.
# ==============================================================================

def V(bass, fifth, mid_voicing, arp_tones, symbol=None):
    """Helper storing rich multi-register voicing data alongside musicpy chord reference."""
    ref = mp.C(symbol, 4) if symbol else mp.chord(mid_voicing)
    return {
        "bass": bass,
        "fifth": fifth,
        "mid": mid_voicing,
        "arp": arp_tones,
        "ref": ref,
    }


# Reusable richly voiced harmonic colors
H_EB = {
    "Ebmaj9":     V("Eb2", "Bb2", ["G3", "Bb3", "D4", "F4"],     ["Bb4", "D5", "F5", "G5", "Bb5"], "Ebmaj9"),
    "Ebmaj9/G":   V("G2",  "Eb3", ["Bb3", "D4", "Eb4", "F4"],    ["Bb4", "D5", "F5", "G5", "Bb5"], "Ebmaj9"),
    "Fm9/Eb":     V("Eb2", "C3",  ["Ab3", "C4", "Eb4", "G4"],    ["Ab4", "C5", "Eb5", "G5", "Ab5"], "Fm9"),
    "Cm11":       V("C2",  "G2",  ["Bb3", "D4", "Eb4", "G4"],    ["G4", "Bb4", "D5", "Eb5", "F5"], "Cm11"),
    "Cm9":        V("C2",  "G2",  ["Bb3", "D4", "Eb4", "G4"],    ["Bb4", "D5", "Eb5", "G5", "Bb5"], "Cm9"),
    "Abmaj9#11":  V("Ab1", "Eb2", ["C4", "D4", "Eb4", "G4"],     ["Bb4", "C5", "D5", "G5", "Bb5"], "Abmaj9#11"),
    "Fm9":        V("F2",  "C3",  ["Ab3", "C4", "Eb4", "G4"],    ["Ab4", "C5", "Eb5", "G5", "C6"], "Fm9"),
    "Fm11":       V("F2",  "C3",  ["Ab3", "Bb3", "Eb4", "G4"],   ["Ab4", "Bb4", "Eb5", "G5", "Bb5"], "Fm11"),
    "Bb13sus4":   V("Bb1", "F2",  ["Ab3", "C4", "Eb4", "G4"],    ["Ab4", "C5", "Eb5", "F5", "G5"], "Bb13sus4"),
    "Bb7b9":      V("Bb1", "F2",  ["Ab3", "Cb4", "D4", "G4"],    ["Ab4", "B4", "D5", "F5", "G5"]),
    "Bb13":       V("Bb1", "F2",  ["Ab3", "C4", "D4", "G4"],     ["Ab4", "C5", "D5", "F5", "G5"], "Bb13"),
    "Gm7":        V("G2",  "D3",  ["Bb3", "D4", "F4", "A4"],     ["Bb4", "D5", "F5", "A5", "Bb5"], "Gm9"),
    "Gm11":       V("G2",  "D3",  ["Bb3", "C4", "F4", "A4"],     ["Bb4", "C5", "D5", "F5", "A5"], "Gm11"),
    "C7b9":       V("C2",  "G2",  ["Bb3", "Db4", "E4", "A4"],    ["Bb4", "Db5", "E5", "G5", "A5"]),
    "Dbmaj9#11":  V("Db2", "Ab2", ["F3", "C4", "Eb4", "G4"],     ["Ab4", "C5", "Eb5", "G5", "Ab5"], "Dbmaj9#11"),
    "Dm7b5":      V("D2",  "Ab2", ["C4", "F4", "Ab4"],           ["C5", "D5", "F5", "Ab5", "C6"], "Dm7b5"),
    "G7alt":      V("G1",  "F2",  ["B3", "Eb4", "F4", "Bb4"],    ["B4", "Eb5", "F5", "Ab5", "Bb5"]),
    "G7#5/B":     V("B1",  "G2",  ["F3", "B3", "Eb4", "G4"],     ["B4", "D5", "Eb5", "F5", "G5"]),
    "Bbm9":       V("Bb1", "F2",  ["Ab3", "C4", "Db4", "F4"],    ["Ab4", "C5", "Db5", "F5", "Ab5"], "Bbm9"),
    "Eb13b9":     V("Eb2", "Bb2", ["G3", "Db4", "Fb4", "C5"],    ["G4", "Db5", "E5", "G5", "C6"]),
    "Eb13/Bb":    V("Bb1", "G2",  ["Db4", "F4", "G4", "C5"],     ["Bb4", "Db5", "F5", "G5", "C6"]),
    "A13#11":     V("A1",  "E2",  ["G3", "B3", "C#4", "D#4", "F#4"], ["B4", "C#5", "D#5", "F#5", "A5"], "A13#11"),
    "F13sus4":    V("F2",  "C3",  ["Eb3", "G3", "Bb3", "D4"],    ["G4", "Bb4", "C5", "D5", "F5"], "F13sus4"),
    "F13":        V("F2",  "C3",  ["Eb3", "A3", "D4", "G4"],     ["A4", "C5", "D5", "Eb5", "G5"], "F13"),
    "Bbmaj9":     V("Bb1", "F2",  ["A3", "C4", "D4", "F4"],      ["A4", "C5", "D5", "F5", "A5"], "Bbmaj9"),
    "Ebmaj9#11":  V("Eb2", "Bb2", ["G3", "A3", "D4", "F4"],      ["A4", "Bb4", "D5", "F5", "A5"], "Ebmaj9#11"),
    "Am7b5":      V("A1",  "E2",  ["G3", "C4", "Eb4", "G4"],     ["A4", "C5", "Eb5", "G5", "A5"], "Am7b5"),
    "D7#9":       V("D2",  "A2",  ["F#3", "C4", "F4"],           ["A4", "C5", "F5", "F#5", "A5"]),
}

H_EDOR = {
    "F#m7b5":     V("F#2", "C3",  ["A3", "C4", "E4", "A4"],      ["A4", "C5", "E5", "F#5", "A5"], "F#m7b5"),
    "B7alt":      V("B1",  "F#2", ["A3", "D4", "D#4", "G4"],     ["A4", "D5", "D#5", "G5", "B5"]),
    "Em9":        V("E2",  "B2",  ["G3", "D4", "F#4", "B4"],     ["B4", "D5", "F#5", "G5", "B5"], "Em9"),
    "Em11":       V("E2",  "B2",  ["G3", "A3", "D4", "F#4"],     ["A4", "B4", "D5", "F#5", "A5"], "Em11"),
    "Cmaj9#11":   V("C2",  "G2",  ["B3", "D4", "E4", "F#4"],     ["B4", "D5", "E5", "F#5", "B5"], "Cmaj9#11"),
    "Am11":       V("A1",  "E2",  ["G3", "B3", "C4", "D4", "E4"],["G4", "B4", "C5", "D5", "G5"], "Am11"),
    "D/E":        V("E2",  "B2",  ["A3", "D4", "F#4", "A4"],     ["A4", "D5", "F#5", "A5", "D6"]),
    "Fmaj7#11/E": V("E2",  "C3",  ["A3", "B3", "C4", "E4"],      ["A4", "B4", "C5", "E5", "A5"]),
    "Dm11":       V("D2",  "A2",  ["F3", "G3", "C4", "E4"],      ["A4", "C5", "E5", "F5", "A5"], "Dm11"),
    "G13":        V("G1",  "D2",  ["F3", "A3", "B3", "E4"],      ["A4", "B4", "D5", "E5", "G5"], "G13"),
    "Asus2/C#":   V("C#2", "A2",  ["E3", "A3", "B3", "E4"],      ["A4", "B4", "C#5", "E5", "A5"]),
    "Cm6":        V("C2",  "G2",  ["Eb3", "A3", "D4", "G4"],     ["A4", "C5", "D5", "Eb5", "G5"], "Cm6"),
    "Gmaj9/B":    V("B1",  "G2",  ["A3", "B3", "D4", "F#4"],     ["A4", "B4", "D5", "F#5", "A5"]),
    "Bb13#11":    V("Bb1", "F2",  ["Ab3", "C4", "D4", "E4", "G4"],["C5", "D5", "E5", "G5", "Bb5"], "Bb13#11"),
    "Bm11":       V("B1",  "F#2", ["A3", "C#4", "D4", "E4", "F#4"],["A4", "C#5", "D5", "F#5", "A5"], "Bm11"),
    "Abmaj9/Bb":  V("Bb1", "F2",  ["Ab3", "C4", "Eb4", "G4"],    ["Bb4", "C5", "Eb5", "G5", "Bb5"]),
    "Gm11/C":     V("C2",  "G2",  ["Bb3", "C4", "D4", "F4", "A4"],["Bb4", "D5", "F5", "G5", "A5"]),
    "C13sus4":    V("C2",  "G2",  ["Bb3", "D4", "F4", "A4"],     ["Bb4", "D5", "F5", "G5", "A5"], "C13sus4"),
    "C7b9#5":     V("C2",  "G2",  ["Bb3", "Db4", "E4", "Ab4"],   ["Bb4", "Db5", "E5", "Ab5", "C6"]),
}

H_F = {
    "Fmaj9":      V("F2",  "C3",  ["A3", "C4", "E4", "G4"],      ["C5", "E5", "G5", "A5", "C6"], "Fmaj9"),
    "Fmaj9/A":    V("A1",  "F2",  ["C4", "E4", "G4", "A4"],      ["C5", "E5", "G5", "A5", "C6"], "Fmaj9"),
    "Fmaj9/C":    V("C2",  "G2",  ["A3", "C4", "E4", "G4"],      ["C5", "E5", "G5", "A5", "C6"], "Fmaj9"),
    "Fmaj13#11":  V("F1",  "C2",  ["A2", "G3", "A3", "C4", "E4", "B4", "D5"], ["C5", "E5", "G5", "A5", "B5", "F6"], "Fmaj13#11"),
    "A7#5/C#":    V("C#2", "A2",  ["G3", "C#4", "F4", "A4"],     ["C#5", "E5", "F5", "G5", "A5"]),
    "Dm11":       V("D2",  "A2",  ["C4", "E4", "F4", "A4"],      ["A4", "C5", "E5", "F5", "G5"], "Dm11"),
    "Dm9":        V("D2",  "A2",  ["F3", "C4", "E4", "A4"],      ["A4", "C5", "E5", "F5", "A5"], "Dm9"),
    "F13/C":      V("C2",  "A2",  ["Eb4", "G4", "A4", "D5"],     ["C5", "Eb5", "G5", "A5", "D6"]),
    "B13#11":     V("B1",  "F#2", ["A3", "C#4", "D#4", "E#4", "G#4"], ["C#5", "D#5", "F5", "G#5", "B5"], "B13#11"),
    "Bbmaj9#11":  V("Bb1", "F2",  ["D4", "E4", "F4", "A4"],      ["C5", "D5", "E5", "A5", "C6"], "Bbmaj9#11"),
    "Am7":        V("A1",  "E2",  ["G3", "C4", "E4", "G4"],      ["A4", "C5", "E5", "G5", "A5"], "Am7"),
    "Am11":       V("A1",  "E2",  ["G3", "C4", "D4", "E4"],      ["A4", "C5", "D5", "E5", "A5"], "Am11"),
    "Gm11":       V("G1",  "D2",  ["Bb3", "C4", "F4", "A4"],     ["Bb4", "C5", "F5", "A5", "C6"], "Gm11"),
    "Gm9":        V("G1",  "D2",  ["Bb3", "D4", "F4", "A4"],     ["Bb4", "D5", "F5", "A5", "D6"], "Gm9"),
    "Ebmaj9#11":  V("Eb2", "Bb2", ["G3", "D4", "F4", "A4"],      ["Bb4", "D5", "F5", "A5", "Bb5"], "Ebmaj9#11"),
    "C13sus4":    V("C2",  "G2",  ["Bb3", "D4", "F4", "A4"],     ["Bb4", "D5", "F5", "G5", "A5"], "C13sus4"),
    "C9sus4":     V("C2",  "G2",  ["Bb3", "D4", "F4", "G4"],     ["Bb4", "D5", "F5", "G5", "C6"], "C9sus4"),
    "Em7b5":      V("E2",  "Bb2", ["D4", "G4", "Bb4"],           ["D5", "E5", "G5", "Bb5", "D6"], "Em7b5"),
    "A7b9#5":     V("A1",  "E2",  ["G3", "C#4", "F4", "Bb4"],    ["C#5", "F5", "G5", "Bb5", "C#6"]),
    "Cm9":        V("C2",  "G2",  ["Bb3", "D4", "Eb4", "G4"],    ["Bb4", "D5", "Eb5", "G5", "Bb5"], "Cm9"),
    "F13b9":      V("F2",  "C3",  ["Eb3", "A3", "D4", "Gb4"],    ["A4", "D5", "Eb5", "Gb5", "A5"]),
    "Bbm6":       V("Bb1", "F2",  ["Db4", "F4", "G4", "C5"],     ["Bb4", "Db5", "F5", "G5", "C6"], "Bbm6"),
    "Bbm6/Db":    V("Db2", "Bb2", ["F3", "Bb3", "G4", "C5"],     ["Bb4", "Db5", "F5", "G5", "C6"], "Bbm6"),
    "Dbmaj9#11":  V("Db2", "Ab2", ["F3", "C4", "Eb4", "G4"],     ["Ab4", "C5", "Eb5", "G5", "C6"], "Dbmaj9#11"),
}

ALL_H = {}
ALL_H.update(H_EB)
ALL_H.update(H_EDOR)
ALL_H.update(H_F)


def build_progression():
    """Return 88-bar list where prog[bar] = [(beat_start, beat_dur, chord_dict, name), ...]."""
    raw = [
        # --- Movement I: Prologue (Bars 0–15, Eb Major / C Dorian) ---
        [(0, 4, "Ebmaj9")],                                 # 0
        [(0, 4, "Cm11")],                                   # 1
        [(0, 4, "Abmaj9#11")],                              # 2
        [(0, 2, "Fm9"), (2, 2, "Bb13sus4")],                # 3
        [(0, 4, "Ebmaj9")],                                 # 4  Harbor Motif A1
        [(0, 2, "Gm7"), (2, 2, "C7b9")],                    # 5  Harbor Motif A2
        [(0, 4, "Fm9")],                                    # 6  Harbor Motif A3
        [(0, 2, "Dbmaj9#11"), (2, 1, "Bb13sus4"), (3, 1, "Bb7b9")],  # 7  Harbor Motif A4
        [(0, 4, "Ebmaj9")],                                 # 8  Cello & English Horn duet
        [(0, 2, "Dm7b5"), (2, 2, "G7alt")],                 # 9
        [(0, 4, "Cm11")],                                   # 10
        [(0, 2, "Bbm9"), (2, 2, "Eb13b9")],                 # 11
        [(0, 4, "Abmaj9#11")],                              # 12
        [(0, 2, "Gm7"), (2, 2, "Cm9")],                     # 13
        [(0, 4, "Fm11")],                                   # 14
        [(0, 4, "Bb13sus4")],                               # 15 Harp sweep into groove

        # --- Movement II: Awakening Groove (Bars 16–31, 104 BPM) ---
        [(0, 4, "Ebmaj9")],                                 # 16
        [(0, 4, "Fm9/Eb")],                                 # 17 Pedal Eb warmth!
        [(0, 4, "Ebmaj9/G")],                               # 18
        [(0, 4, "Abmaj9#11")],                              # 19
        [(0, 2, "Gm11"), (2, 2, "Cm9")],                    # 20
        [(0, 4, "Fm11")],                                   # 21
        [(0, 2, "Dbmaj9#11"), (2, 2, "Bb13sus4")],          # 22
        [(0, 2, "Ebmaj9"), (2, 2, "D7#9")],                 # 23 Pivot to G minor!
        [(0, 4, "Gm11")],                                   # 24 Breakwater Theme B
        [(0, 4, "Cm11")],                                   # 25
        [(0, 2, "F13sus4"), (2, 2, "F13")],                 # 26
        [(0, 4, "Bbmaj9")],                                 # 27
        [(0, 4, "Ebmaj9#11")],                              # 28
        [(0, 2, "Dm7b5"), (2, 2, "G7alt")],                 # 29
        [(0, 2, "Cm11"), (2, 2, "F13")],                    # 30
        [(0, 2, "Fm9"), (2, 2, "Bb13sus4")],                # 31 Drum fill into Chorus!

        # --- Movement III: First Chorus (Bars 32–47, 108 BPM) ---
        [(0, 4, "Ebmaj9")],                                 # 32 Horizon Chorus!
        [(0, 4, "G7#5/B")],                                 # 33
        [(0, 4, "Cm11")],                                   # 34
        [(0, 2, "Eb13/Bb"), (2, 2, "A13#11")],              # 35 Tritone glide -> Ab!
        [(0, 4, "Abmaj9#11")],                              # 36
        [(0, 2, "Gm7"), (2, 2, "Cm9")],                     # 37
        [(0, 4, "Fm11")],                                   # 38
        [(0, 2, "Dbmaj9#11"), (2, 2, "Bb13sus4")],          # 39
        [(0, 4, "Ebmaj9")],                                 # 40
        [(0, 2, "Dm7b5"), (2, 2, "G7alt")],                 # 41
        [(0, 4, "Cm9")],                                    # 42
        [(0, 2, "Am7b5"), (2, 2, "D7#9")],                  # 43
        [(0, 4, "Gm11")],                                   # 44
        [(0, 2, "Cm9"), (2, 2, "F13")],                     # 45
        [(0, 2, "F#m7b5"), (2, 2, "B7alt")],                # 46 Pivot to E Dorian!
        [(0, 2, "Em11"), (2, 2, "B7alt")],                  # 47 Launch Fusion Soli!

        # --- Movement IV: Jazz-Fusion Soli & Storm Build (Bars 48–63, 114 BPM) ---
        [(0, 4, "Em9")],                                    # 48 Piano Solo
        [(0, 4, "Cmaj9#11")],                               # 49
        [(0, 4, "Am11")],                                   # 50
        [(0, 2, "F#m7b5"), (2, 2, "B7alt")],                # 51
        [(0, 4, "Em9")],                                    # 52 Vibraphone & Flute Trading
        [(0, 2, "D/E"), (2, 2, "Fmaj7#11/E")],              # 53 Modal pedal on E!
        [(0, 2, "Dm11"), (2, 2, "G13")],                    # 54
        [(0, 2, "Cmaj9#11"), (2, 2, "B7alt")],              # 55
        [(0, 4, "Em11")],                                   # 56 Ensemble Unison Riff!
        [(0, 2, "Asus2/C#"), (2, 2, "Cm6")],                # 57
        [(0, 2, "Gmaj9/B"), (2, 2, "Bb13#11")],             # 58
        [(0, 2, "Am11"), (2, 2, "Bm11")],                   # 59
        [(0, 4, "Cm11")],                                   # 60 Orchestral Storm Re-transition
        [(0, 4, "Abmaj9/Bb")],                              # 61
        [(0, 4, "Gm11/C")],                                 # 62 Modulation lift to F Major!
        [(0, 2, "C13sus4"), (2, 2, "C7b9#5")],              # 63 Timpani + Harp + Fill -> F!

        # --- Movement V: Grand Climax in F Major (Bars 64–79, 106 BPM) ---
        [(0, 4, "Fmaj9")],                                  # 64 Horizon Chorus in F Major!
        [(0, 4, "A7#5/C#")],                                # 65
        [(0, 4, "Dm11")],                                   # 66
        [(0, 2, "F13/C"), (2, 2, "B13#11")],                # 67 Tritone glide -> Bb!
        [(0, 4, "Bbmaj9#11")],                              # 68
        [(0, 2, "Am7"), (2, 2, "Dm9")],                     # 69
        [(0, 4, "Gm11")],                                   # 70
        [(0, 2, "Ebmaj9#11"), (2, 2, "C13sus4")],           # 71
        [(0, 4, "Fmaj9")],                                  # 72 Harbor Motif Triumphant in F!
        [(0, 2, "Em7b5"), (2, 2, "A7b9#5")],                # 73
        [(0, 4, "Dm11")],                                   # 74
        [(0, 2, "Cm9"), (2, 2, "F13b9")],                   # 75
        [(0, 4, "Bbmaj9#11")],                              # 76 Emotional Summit!
        [(0, 4, "Bbm6")],                                   # 77 Minor-plagal iv6 heart-melt!
        [(0, 2, "Am11"), (2, 2, "Dm9")],                    # 78
        [(0, 2, "Gm11"), (2, 2, "C13sus4")],                # 79 Gentle ritardando into Coda

        # --- Movement VI: Epilogue / Coda (Bars 80–87, 82 -> 60 BPM) ---
        [(0, 4, "Dbmaj9#11")],                              # 80 Deceptive Lydian float!
        [(0, 2, "C13sus4"), (2, 2, "Fmaj9/A")],             # 81
        [(0, 2, "Gm11"), (2, 2, "Bbm6/Db")],                # 82
        [(0, 2, "Fmaj9/C"), (2, 2, "Dm11")],                # 83
        [(0, 4, "Gm9")],                                    # 84 Intimate chamber farewell
        [(0, 2, "Dbmaj9#11"), (2, 2, "C9sus4")],            # 85
        [(0, 4, "Fmaj9")],                                  # 86 Harp harmonics
        [(0, 4, "Fmaj13#11")],                              # 87 Final rolled bell chord
    ]
    assert len(raw) == 88, f"Expected 88 bars, got {len(raw)}"
    prog = []
    for bar_segs in raw:
        prog.append([(b, d, ALL_H[name], name) for (b, d, name) in bar_segs])
    return prog


# ==============================================================================
# MELODIC MOTIFS & SOLOS
# Formatted per bar as [(pitch, beat_start, beat_dur, velocity), ...]
# ==============================================================================

# 1. Primary "Harbor Motif" in Eb Major (Bars 4–7: Piano, Bars 8–15: Cello + Eng Horn)
HARBOR_MOTIF_EB_4_7 = {
    4: [("Bb4", 0.0, 1.5, 82), ("F5", 1.5, 0.5, 88), ("G5", 2.0, 0.75, 92), ("F5", 2.75, 0.25, 84), ("Eb5", 3.0, 0.5, 82), ("D5", 3.5, 0.5, 79)],
    5: [("D5", 0.0, 1.0, 82), ("Bb4", 1.0, 0.5, 77), ("D5", 1.5, 0.5, 83), ("E5", 2.0, 1.0, 89), ("F5", 3.0, 0.5, 86), ("G5", 3.5, 0.5, 90)],
    6: [("Ab5", 0.0, 1.5, 94), ("G5", 1.5, 0.5, 88), ("F5", 2.0, 0.75, 86), ("Eb5", 2.75, 0.25, 80), ("C5", 3.0, 0.5, 78), ("Eb5", 3.5, 0.5, 84)],
    7: [("G5", 0.0, 1.0, 90), ("F5", 1.0, 0.5, 84), ("Eb5", 1.5, 0.5, 82), ("Eb5", 2.0, 0.75, 85), ("D5", 2.75, 0.25, 80), ("C5", 3.0, 0.5, 77), ("Bb4", 3.5, 0.5, 75)],
}

# Solo Cello baritone variation of Harbor Motif (Bars 8–15)
CELLO_DUET_8_15 = {
    8:  [("Bb3", 0.0, 1.5, 84), ("F4", 1.5, 0.5, 88), ("G4", 2.0, 1.0, 91), ("F4", 3.0, 0.5, 85), ("Eb4", 3.5, 0.5, 82)],
    9:  [("D4", 0.0, 1.5, 84), ("F4", 1.5, 0.5, 86), ("B3", 2.0, 1.0, 88), ("C4", 3.0, 0.5, 84), ("D4", 3.5, 0.5, 86)],
    10: [("Eb4", 0.0, 1.5, 89), ("D4", 1.5, 0.5, 84), ("C4", 2.0, 1.0, 86), ("Bb3", 3.0, 1.0, 82)],
    11: [("Db4", 0.0, 1.0, 86), ("F4", 1.0, 1.0, 90), ("G4", 2.0, 1.0, 92), ("Ab4", 3.0, 0.5, 88), ("Bb4", 3.5, 0.5, 90)],
    12: [("C5", 0.0, 1.5, 94), ("Bb4", 1.5, 0.5, 88), ("G4", 2.0, 1.0, 89), ("Eb4", 3.0, 0.5, 83), ("F4", 3.5, 0.5, 85)],
    13: [("G4", 0.0, 1.5, 88), ("F4", 1.5, 0.5, 84), ("Eb4", 2.0, 1.0, 85), ("D4", 3.0, 0.5, 81), ("C4", 3.5, 0.5, 79)],
    14: [("Ab3", 0.0, 1.0, 83), ("C4", 1.0, 0.5, 85), ("Eb4", 1.5, 0.5, 87), ("G4", 2.0, 1.25, 91), ("F4", 3.25, 0.75, 86)],
    15: [("F4", 0.0, 2.5, 88), ("Eb4", 2.5, 0.75, 82), ("D4", 3.25, 0.75, 80)],
}

# English Horn tender pastoral counter-melody (Bars 8–15, answering Cello's long notes!)
ENG_HORN_8_15 = {
    8:  [("G4", 2.0, 1.0, 76), ("Bb4", 3.0, 1.0, 80)],
    9:  [("Ab4", 0.0, 1.0, 80), ("F4", 1.0, 1.0, 77), ("G4", 2.0, 1.5, 82), ("F4", 3.5, 0.5, 78)],
    10: [("G4", 1.5, 0.5, 78), ("Bb4", 2.0, 1.0, 84), ("C5", 3.0, 0.5, 86), ("D5", 3.5, 0.5, 84)],
    11: [("F5", 0.0, 1.5, 87), ("Eb5", 1.5, 0.5, 83), ("Db5", 2.0, 1.0, 85), ("C5", 3.0, 1.0, 82)],
    12: [("D5", 1.5, 0.5, 82), ("Eb5", 2.0, 1.0, 86), ("C5", 3.0, 1.0, 82)],
    13: [("Bb4", 0.0, 1.5, 83), ("A4", 1.5, 0.5, 79), ("G4", 2.0, 1.5, 82), ("Eb4", 3.5, 0.5, 77)],
    14: [("F4", 0.0, 1.5, 80), ("Ab4", 1.5, 0.5, 82), ("C5", 2.0, 1.0, 86), ("Bb4", 3.0, 1.0, 84)],
    15: [("C5", 0.0, 2.0, 85), ("Bb4", 2.0, 1.5, 80)],
}

# 2. Movement II Buoyant Syncopated Groove Theme (Bars 16–23: Piano + Flute; Bars 24–31: Vibes + Violins)
GROOVE_MELODY_16_23 = {
    16: [("Bb4", 0.0, 0.75, 88), ("F5", 0.75, 0.75, 92), ("G5", 1.5, 1.0, 94), ("F5", 2.5, 0.5, 86), ("Eb5", 3.0, 0.5, 88), ("D5", 3.5, 0.5, 84)],
    17: [("C5", 0.0, 1.25, 87), ("Eb5", 1.25, 0.25, 82), ("F5", 1.5, 0.75, 90), ("G5", 2.25, 0.75, 92), ("Ab5", 3.0, 1.0, 94)],
    18: [("G5", 0.0, 0.75, 90), ("F5", 0.75, 0.75, 87), ("Eb5", 1.5, 0.75, 88), ("Bb4", 2.25, 0.75, 82), ("D5", 3.0, 0.5, 86), ("Eb5", 3.5, 0.5, 89)],
    19: [("D5", 0.0, 1.5, 92), ("C5", 1.5, 0.5, 85), ("Eb5", 2.0, 0.75, 88), ("G5", 2.75, 0.75, 93), ("F5", 3.5, 0.5, 88)],
    20: [("F5", 0.0, 0.75, 89), ("D5", 0.75, 0.75, 85), ("Eb5", 1.5, 0.5, 87), ("G5", 2.0, 1.0, 92), ("F5", 3.0, 0.5, 86), ("Eb5", 3.5, 0.5, 85)],
    21: [("C5", 0.0, 0.75, 86), ("Eb5", 0.75, 0.75, 89), ("G5", 1.5, 0.75, 92), ("Bb5", 2.25, 0.75, 96), ("Ab5", 3.0, 0.5, 92), ("G5", 3.5, 0.5, 89)],
    22: [("G5", 0.0, 1.25, 92), ("F5", 1.25, 0.25, 85), ("Eb5", 1.5, 0.5, 88), ("F5", 2.0, 1.25, 91), ("Eb5", 3.25, 0.75, 86)],
    23: [("Eb5", 0.0, 1.5, 88), ("D5", 1.5, 0.5, 85), ("F#5", 2.0, 0.75, 92), ("G5", 2.75, 0.5, 94), ("A5", 3.25, 0.75, 96)],
}

BREAKWATER_THEME_24_31 = {
    24: [("Bb5", 0.0, 1.25, 94), ("A5", 1.25, 0.25, 86), ("G5", 1.5, 0.75, 90), ("F5", 2.25, 0.75, 88), ("D5", 3.0, 1.0, 86)],
    25: [("Eb5", 0.0, 0.75, 89), ("F5", 0.75, 0.75, 91), ("G5", 1.5, 1.0, 94), ("Bb5", 2.5, 0.5, 95), ("A5", 3.0, 0.5, 91), ("G5", 3.5, 0.5, 88)],
    26: [("F5", 0.0, 1.5, 90), ("Eb5", 1.5, 0.5, 86), ("D5", 2.0, 0.75, 89), ("C5", 2.75, 0.5, 84), ("D5", 3.25, 0.75, 88)],
    27: [("F5", 0.0, 1.5, 92), ("D5", 1.5, 0.5, 86), ("C5", 2.0, 1.0, 85), ("Bb4", 3.0, 0.5, 83), ("D5", 3.5, 0.5, 88)],
    28: [("A5", 0.0, 1.5, 95), ("G5", 1.5, 0.5, 91), ("F5", 2.0, 1.0, 90), ("D5", 3.0, 0.5, 85), ("Eb5", 3.5, 0.5, 88)],
    29: [("F5", 0.0, 1.0, 91), ("Ab5", 1.0, 1.0, 94), ("G5", 2.0, 0.75, 93), ("F5", 2.75, 0.5, 88), ("Eb5", 3.25, 0.75, 87)],
    30: [("Eb5", 0.0, 0.75, 89), ("G5", 0.75, 0.75, 92), ("Bb5", 1.5, 0.5, 95), ("A5", 2.0, 1.0, 94), ("G5", 3.0, 0.5, 90), ("F5", 3.5, 0.5, 88)],
    31: [("Ab5", 0.0, 1.0, 93), ("G5", 1.0, 0.5, 90), ("F5", 1.5, 0.5, 89), ("Bb5", 2.0, 1.25, 98), ("Ab5", 3.25, 0.375, 94), ("G5", 3.625, 0.375, 95)],
}

# 3. Movement III "Horizon Chorus" in Eb Major (Bars 32–47)
HORIZON_CHORUS_EB_32_47 = {
    32: [("Bb5", 0.0, 1.5, 98), ("G5", 1.5, 0.5, 92), ("F5", 2.0, 0.75, 94), ("Eb5", 2.75, 0.5, 90), ("F5", 3.25, 0.75, 94)],
    33: [("G5", 0.0, 1.5, 98), ("Ab5", 1.5, 0.5, 95), ("G5", 2.0, 1.0, 96), ("F5", 3.0, 0.5, 91), ("D5", 3.5, 0.5, 89)],
    34: [("Eb5", 0.0, 1.25, 95), ("G5", 1.25, 0.25, 90), ("Bb5", 1.5, 1.0, 99), ("C6", 2.5, 0.5, 101), ("Bb5", 3.0, 0.5, 96), ("G5", 3.5, 0.5, 92)],
    35: [("F5", 0.0, 1.5, 94), ("G5", 1.5, 0.5, 93), ("F#5", 2.0, 1.0, 96), ("E5", 3.0, 0.5, 92), ("D#5", 3.5, 0.5, 93)],
    36: [("D5", 0.0, 1.5, 97), ("Eb5", 1.5, 0.5, 94), ("G5", 2.0, 1.0, 98), ("Bb5", 3.0, 0.5, 99), ("C6", 3.5, 0.5, 101)],
    37: [("Bb5", 0.0, 1.0, 98), ("G5", 1.0, 0.5, 92), ("F5", 1.5, 0.5, 90), ("Eb5", 2.0, 1.0, 93), ("G5", 3.0, 1.0, 95)],
    38: [("Ab5", 0.0, 1.5, 98), ("G5", 1.5, 0.5, 93), ("F5", 2.0, 1.0, 94), ("Eb5", 3.0, 0.5, 89), ("C5", 3.5, 0.5, 87)],
    39: [("G5", 0.0, 1.5, 96), ("F5", 1.5, 0.5, 92), ("F5", 2.0, 1.25, 95), ("G5", 3.25, 0.375, 94), ("Ab5", 3.625, 0.375, 96)],
    40: [("Bb5", 0.0, 1.5, 100), ("C6", 1.5, 0.5, 101), ("Bb5", 2.0, 0.75, 98), ("G5", 2.75, 0.5, 92), ("F5", 3.25, 0.75, 94)],
    41: [("Ab5", 0.0, 1.5, 98), ("F5", 1.5, 0.5, 92), ("G5", 2.0, 1.0, 97), ("F5", 3.0, 0.5, 92), ("D5", 3.5, 0.5, 90)],
    42: [("Eb5", 0.0, 1.5, 95), ("G5", 1.5, 0.5, 94), ("C6", 2.0, 1.0, 101), ("Bb5", 3.0, 0.5, 97), ("G5", 3.5, 0.5, 93)],
    43: [("G5", 0.0, 1.0, 95), ("Eb5", 1.0, 0.5, 90), ("C5", 1.5, 0.5, 88), ("F#5", 2.0, 1.0, 96), ("G5", 3.0, 0.5, 96), ("A5", 3.5, 0.5, 99)],
    44: [("Bb5", 0.0, 1.5, 101), ("A5", 1.5, 0.5, 96), ("G5", 2.0, 1.0, 97), ("D5", 3.0, 0.5, 90), ("F5", 3.5, 0.5, 93)],
    45: [("Eb5", 0.0, 1.0, 94), ("G5", 1.0, 0.5, 95), ("Bb5", 1.5, 0.5, 98), ("A5", 2.0, 1.0, 98), ("G5", 3.0, 0.5, 94), ("F5", 3.5, 0.5, 92)],
    46: [("E5", 0.0, 1.0, 95), ("F#5", 1.0, 0.5, 96), ("A5", 1.5, 0.5, 99), ("G5", 2.0, 1.0, 98), ("F#5", 3.0, 0.5, 96), ("D#5", 3.5, 0.5, 95)],
    47: [("E5", 0.0, 2.0, 99), ("F#5", 2.0, 0.75, 96), ("G5", 2.75, 0.75, 98), ("A5", 3.5, 0.5, 100)],
}

# French Horn / Cello noble counter-line in Chorus (Bars 32–47)
HORN_COUNTER_32_47 = {
    32: [("Bb3", 0.0, 2.0, 82), ("D4", 2.0, 2.0, 85)],
    33: [("F4", 0.0, 2.0, 86), ("Eb4", 2.0, 1.0, 84), ("D4", 3.0, 1.0, 82)],
    34: [("Eb4", 0.0, 2.5, 86), ("D4", 2.5, 1.5, 83)],
    35: [("Db4", 0.0, 2.0, 85), ("C#4", 2.0, 2.0, 86)],
    36: [("C4", 0.0, 1.5, 85), ("Eb4", 1.5, 0.5, 84), ("G4", 2.0, 2.0, 89)],
    37: [("F4", 0.0, 2.0, 86), ("Eb4", 2.0, 2.0, 84)],
    38: [("C4", 0.0, 2.0, 83), ("Eb4", 2.0, 1.0, 86), ("F4", 3.0, 1.0, 87)],
    39: [("Eb4", 0.0, 2.0, 86), ("Eb4", 2.0, 1.5, 87), ("D4", 3.5, 0.5, 84)],
    40: [("G4", 0.0, 2.0, 88), ("F4", 2.0, 2.0, 86)],
    41: [("F4", 0.0, 2.0, 86), ("Eb4", 2.0, 1.0, 86), ("B3", 3.0, 1.0, 83)],
    42: [("C4", 0.0, 2.0, 85), ("Eb4", 2.0, 2.0, 88)],
    43: [("Eb4", 0.0, 2.0, 86), ("D4", 2.0, 1.0, 87), ("C4", 3.0, 1.0, 85)],
    44: [("D4", 0.0, 2.0, 89), ("F4", 2.0, 2.0, 88)],
    45: [("G4", 0.0, 2.0, 89), ("F4", 2.0, 1.0, 88), ("Eb4", 3.0, 1.0, 85)],
    46: [("C4", 0.0, 2.0, 86), ("B3", 2.0, 2.0, 88)],
    47: [("B3", 0.0, 2.0, 89), ("D#4", 2.0, 2.0, 91)],
}

# 4. Movement IV Jazz-Fusion Solos & Tight Ensemble Unison Break (Bars 48–63)
# Bars 48–51: Chick Corea / Lyle Mays style Grand Piano fusion solo in E Dorian
PIANO_SOLO_48_51 = {
    48: [
        ("B4", 0.0, 0.5, 94), ("D5", 0.5, 0.25, 88), ("E5", 0.75, 0.5, 96),
        ("F#5", 1.25, 0.25, 90), ("G5", 1.5, 0.75, 98), ("F#5", 2.25, 0.25, 89),
        ("E5", 2.5, 0.25, 91), ("D5", 2.75, 0.25, 88), ("B4", 3.0, 0.5, 93), ("D5", 3.5, 0.5, 95),
    ],
    49: [
        ("F#5", 0.0, 0.75, 99), ("G5", 0.75, 0.25, 92), ("A5", 1.0, 0.25, 95),
        ("B5", 1.25, 0.5, 101), ("A5", 1.75, 0.25, 92), ("G5", 2.0, 0.25, 94),
        ("F#5", 2.25, 0.25, 90), ("E5", 2.5, 0.5, 95), ("D5", 3.0, 0.5, 90), ("E5", 3.5, 0.5, 94),
    ],
    50: [
        ("C5", 0.0, 0.375, 93), ("D5", 0.375, 0.375, 91), ("E5", 0.75, 0.5, 97),
        ("G5", 1.25, 0.25, 92), ("A5", 1.5, 0.5, 99), ("C6", 2.0, 0.5, 103),
        ("B5", 2.5, 0.25, 96), ("A5", 2.75, 0.25, 93), ("G5", 3.0, 0.25, 92),
        ("E5", 3.25, 0.25, 89), ("D5", 3.5, 0.5, 91),
    ],
    51: [
        ("C5", 0.0, 0.5, 95), ("A4", 0.5, 0.25, 88), ("C5", 0.75, 0.25, 91),
        ("E5", 1.0, 0.5, 96), ("F#5", 1.5, 0.5, 98), ("G5", 2.0, 0.375, 101),
        ("F#5", 2.375, 0.375, 95), ("D#5", 2.75, 0.5, 98), ("C5", 3.25, 0.25, 90),
        ("B4", 3.5, 0.5, 94),
    ],
}

# Bars 52–55: Vibraphone & Solo Flute virtuosic trading phrases
VIBES_FLUTE_SOLO_52_55 = {
    52: [
        ("E5", 0.0, 0.5, 94), ("F#5", 0.5, 0.25, 89), ("G5", 0.75, 0.5, 96),
        ("B5", 1.25, 0.75, 100), ("A5", 2.0, 0.5, 94), ("G5", 2.5, 0.25, 90),
        ("F#5", 2.75, 0.25, 88), ("E5", 3.0, 1.0, 93),
    ],
    53: [
        ("F#5", 0.0, 0.5, 95), ("A5", 0.5, 0.5, 98), ("D6", 1.0, 0.75, 102),
        ("C6", 1.75, 0.25, 96), ("B5", 2.0, 0.75, 100), ("A5", 2.75, 0.5, 94),
        ("E5", 3.25, 0.75, 91),
    ],
    54: [
        ("F5", 0.0, 0.25, 92), ("G5", 0.25, 0.25, 90), ("A5", 0.5, 0.5, 96),
        ("C6", 1.0, 0.5, 100), ("E6", 1.5, 0.5, 103), ("D6", 2.0, 0.5, 100),
        ("B5", 2.5, 0.25, 94), ("A5", 2.75, 0.25, 92), ("G5", 3.0, 0.5, 95), ("E5", 3.5, 0.5, 91),
    ],
    55: [
        ("F#5", 0.0, 0.75, 98), ("E5", 0.75, 0.25, 91), ("D5", 1.0, 0.5, 93),
        ("B4", 1.5, 0.5, 90), ("D#5", 2.0, 0.5, 97), ("F#5", 2.5, 0.25, 94),
        ("G5", 2.75, 0.25, 96), ("A5", 3.0, 0.5, 99), ("B5", 3.5, 0.5, 102),
    ],
}

# Bars 56–59: Snarky Puppy / Pat Metheny style tight syncopated ENSEMBLE UNISON RIFF!
UNISON_SOLI_56_59 = {
    56: [
        ("E5", 0.0, 0.5, 98), ("G5", 0.5, 0.25, 92), ("A5", 0.75, 0.5, 100),
        ("B5", 1.5, 0.5, 102), ("A5", 2.0, 0.25, 94), ("G5", 2.25, 0.5, 97),
        ("F#5", 3.0, 0.5, 95), ("E5", 3.5, 0.5, 94),
    ],
    57: [
        ("E5", 0.0, 0.75, 98), ("C#5", 0.75, 0.5, 94), ("A4", 1.25, 0.75, 92),
        ("C5", 2.0, 0.5, 96), ("D5", 2.5, 0.25, 93), ("Eb5", 2.75, 0.5, 99), ("G5", 3.25, 0.75, 101),
    ],
    58: [
        ("F#5", 0.0, 0.75, 99), ("D5", 0.75, 0.5, 93), ("B4", 1.25, 0.75, 91),
        ("D5", 2.0, 0.5, 96), ("E5", 2.5, 0.25, 95), ("G5", 2.75, 0.5, 100), ("Bb5", 3.25, 0.75, 103),
    ],
    59: [
        ("A5", 0.0, 0.5, 100), ("G5", 0.5, 0.25, 94), ("E5", 0.75, 0.5, 96),
        ("D5", 1.25, 0.75, 94), ("F#5", 2.0, 0.5, 99), ("A5", 2.5, 0.5, 101),
        ("B5", 3.0, 0.5, 103), ("C#6", 3.5, 0.5, 104),
    ],
}

# Bars 60–63: Soaring Symphonic Storm Re-transition climbing into F Major!
STORM_BUILD_60_63 = {
    60: [("Eb5", 0.0, 1.0, 96), ("F5", 1.0, 0.5, 95), ("G5", 1.5, 1.5, 99), ("Bb5", 3.0, 1.0, 100)],
    61: [("C6", 0.0, 1.5, 102), ("Bb5", 1.5, 0.5, 98), ("Ab5", 2.0, 1.0, 99), ("G5", 3.0, 1.0, 98)],
    62: [("A5", 0.0, 1.5, 103), ("G5", 1.5, 0.5, 99), ("F5", 2.0, 1.0, 100), ("A5", 3.0, 1.0, 103)],
    63: [("Bb5", 0.0, 1.0, 105), ("A5", 1.0, 0.5, 102), ("G5", 1.5, 0.5, 101), ("Ab5", 2.0, 1.0, 106), ("Bb5", 3.0, 0.5, 107), ("B5", 3.5, 0.5, 108)],
}

# 5. Movement V Transposed Climax in F Major (Bars 64–71: Horizon Chorus +2 semitones; Bars 72–79: Harbor Motif Triumphant in F!)
def transpose_phrase_dict(pdict, semitones: int, start_shift: int, length: int, vel_add: int = 4):
    out = {}
    for b in range(length):
        src_bar = min(pdict.keys()) + b
        if src_bar not in pdict:
            continue
        new_items = []
        for (pitch, bs, bd, vel) in pdict[src_bar]:
            n = mp.N(pitch).up(semitones)
            new_items.append((f"{n.name}{n.num}", bs, bd, min(115, vel + vel_add)))
        out[start_shift + b] = new_items
    return out


CLIMAX_CHORUS_F_64_71 = transpose_phrase_dict(HORIZON_CHORUS_EB_32_47, semitones=2, start_shift=64, length=8, vel_add=5)
CLIMAX_HORNS_F_64_71 = transpose_phrase_dict(HORN_COUNTER_32_47, semitones=2, start_shift=64, length=8, vel_add=7)

HARBOR_CLIMAX_F_72_79 = {
    72: [("C5", 0.0, 1.5, 104), ("G5", 1.5, 0.5, 106), ("A5", 2.0, 0.75, 109), ("G5", 2.75, 0.25, 100), ("F5", 3.0, 0.5, 102), ("E5", 3.5, 0.5, 100)],
    73: [("E5", 0.0, 1.0, 103), ("G5", 1.0, 0.5, 101), ("Bb5", 1.5, 0.5, 105), ("A5", 2.0, 1.0, 107), ("G5", 3.0, 0.5, 103), ("F5", 3.5, 0.5, 102)],
    74: [("F5", 0.0, 1.5, 105), ("E5", 1.5, 0.5, 99), ("D5", 2.0, 1.0, 100), ("C5", 3.0, 0.5, 96), ("F5", 3.5, 0.5, 102)],
    75: [("Eb5", 0.0, 1.0, 102), ("G5", 1.0, 1.0, 105), ("A5", 2.0, 1.0, 108), ("Bb5", 3.0, 0.5, 107), ("C6", 3.5, 0.5, 110)],
    76: [("D6", 0.0, 1.5, 112), ("C6", 1.5, 0.5, 107), ("A5", 2.0, 1.0, 108), ("F5", 3.0, 0.5, 102), ("G5", 3.5, 0.5, 105)],
    77: [("Db6", 0.0, 1.5, 108), ("C6", 1.5, 0.5, 105), ("Bb5", 2.0, 1.0, 104), ("G5", 3.0, 1.0, 100)],
    78: [("A5", 0.0, 1.5, 103), ("G5", 1.5, 0.5, 98), ("F5", 2.0, 1.0, 99), ("E5", 3.0, 0.5, 94), ("D5", 3.5, 0.5, 92)],
    79: [("Bb4", 0.0, 1.0, 92), ("D5", 1.0, 0.5, 93), ("F5", 1.5, 0.5, 95), ("A5", 2.0, 1.25, 97), ("G5", 3.25, 0.75, 90)],
}

HORN_COUNTER_F_72_79 = {
    72: [("A3", 0.0, 2.0, 92), ("C4", 2.0, 2.0, 94)],
    73: [("Bb3", 0.0, 2.0, 92), ("C#4", 2.0, 2.0, 95)],
    74: [("D4", 0.0, 2.0, 95), ("F4", 2.0, 2.0, 94)],
    75: [("G4", 0.0, 2.0, 95), ("Gb4", 2.0, 2.0, 96)],
    76: [("F4", 0.0, 1.5, 97), ("A4", 1.5, 0.5, 96), ("C5", 2.0, 2.0, 99)],
    77: [("Bb4", 0.0, 2.0, 97), ("G4", 2.0, 2.0, 94)],
    78: [("E4", 0.0, 2.0, 91), ("F4", 2.0, 2.0, 90)],
    79: [("D4", 0.0, 2.0, 88), ("F4", 2.0, 1.0, 87), ("E4", 3.0, 1.0, 83)],
}

# 6. Movement VI Coda Melodies (Bars 80–87)
CODA_MELODY_80_87 = {
    80: [("C6", 0.0, 1.5, 86), ("G5", 1.5, 0.5, 80), ("Ab5", 2.0, 1.5, 83), ("Eb5", 3.5, 0.5, 76)],
    81: [("G5", 0.0, 1.5, 82), ("F5", 1.5, 0.5, 78), ("E5", 2.0, 1.5, 81), ("C5", 3.5, 0.5, 75)],
    82: [("D5", 0.0, 1.5, 79), ("F5", 1.5, 0.5, 81), ("G5", 2.0, 1.5, 82), ("F5", 3.5, 0.5, 76)],
    83: [("E5", 0.0, 2.0, 78), ("D5", 2.0, 1.5, 75), ("C5", 3.5, 0.5, 72)],
    84: [("C5", 0.0, 1.5, 76), ("G5", 1.5, 0.5, 79), ("A5", 2.0, 1.25, 82), ("G5", 3.25, 0.75, 75)],
    85: [("G5", 0.0, 1.5, 78), ("F5", 1.5, 0.5, 74), ("F5", 2.0, 1.25, 76), ("E5", 3.25, 0.75, 70)],
    86: [("F5", 0.0, 3.5, 74)],
    87: [("A5", 0.25, 3.75, 70)],
}


# ==============================================================================
# MAIN ORCHESTRATION ENGINE
# ==============================================================================

def compose_piece() -> mp.piece:
    prog = build_progression()

    # Initialize all 16 distinct GeneralUser GS channels (0..15, Ch 9 = Drums)
    # Wide, balanced concert-hall & fusion-studio stereo stage + calibrated headroom
    piano    = TrackBuilder("Stereo Grand Piano",     "Acoustic Grand Piano",    0,  pan_val=44, vol_val=95)
    rhodes   = TrackBuilder("Tine Electric Piano",    "Electric Piano 1",        1,  pan_val=75, vol_val=80)
    vibes    = TrackBuilder("Vibraphone",             "Vibraphone",              2,  pan_val=24, vol_val=88)
    guitar   = TrackBuilder("Nylon Acoustic Guitar",  "Acoustic Guitar (nylon)", 3,  pan_val=18, vol_val=86)
    abass    = TrackBuilder("Upright Acoustic Bass",  "Acoustic Bass",           4,  pan_val=50, vol_val=88)
    ebass    = TrackBuilder("Finger Electric Bass",   "Electric Bass (finger)",  5,  pan_val=50, vol_val=90)
    cello    = TrackBuilder("Solo Cello",             "Cello",                   6,  pan_val=66, vol_val=88)
    flute    = TrackBuilder("Solo Flute",             "Flute",                   7,  pan_val=36, vol_val=88)
    enghorn  = TrackBuilder("Solo English Horn",      "English Horn",            8,  pan_val=62, vol_val=86)
    drums    = TrackBuilder("Studio Drum Kit",        1,                         9,  pan_val=50, vol_val=92)
    harp     = TrackBuilder("Orchestral Harp",        "Orchestral Harp",         10, pan_val=14, vol_val=86)
    pizz     = TrackBuilder("Pizzicato Strings",      "Pizzicato Strings",       11, pan_val=84, vol_val=85)
    wstrings = TrackBuilder("Warm Legato Strings",    "String Ensemble 2",       12, pan_val=32, vol_val=74)
    fstrings = TrackBuilder("Soaring Violins",        "String Ensemble 1",       13, pan_val=70, vol_val=88)
    horns    = TrackBuilder("Noble French Horns",     "French Horn",             14, pan_val=28, vol_val=84)
    timpani  = TrackBuilder("Orchestral Timpani",     "Timpani",                 15, pan_val=76, vol_val=84)

    all_tracks = [
        piano, rhodes, vibes, guitar, abass, ebass, cello, flute,
        enghorn, drums, harp, pizz, wstrings, fstrings, horns, timpani,
    ]

    # Set subtle reverb (CC91) and chorus (CC93) initialization per channel
    reverb_levels = {
        0: 54, 1: 48, 2: 62, 3: 46, 4: 30, 5: 24, 6: 60, 7: 64,
        8: 60, 9: 34, 10: 68, 11: 45, 12: 72, 13: 68, 14: 66, 15: 62,
    }
    for tb in all_tracks:
        tb.add_cc(0.0, 91, reverb_levels[tb.channel])
        tb.add_cc(0.0, 11, 105)

    # --------------------------------------------------------------------------
    # 1. STEREO GRAND PIANO (Ch 0) — Sustain pedal, accompaniment & lead themes
    # --------------------------------------------------------------------------
    # Opening atmospheric bell crystals (Bars 0–3)
    intro_piano_bells = {
        0: [("Bb5", 1.5, 1.0, 72), ("G5", 2.5, 0.75, 68), ("F5", 3.25, 0.75, 66)],
        1: [("G5", 1.5, 1.0, 73), ("F5", 2.5, 0.5, 68), ("Eb5", 3.0, 0.5, 67), ("D5", 3.5, 0.5, 65)],
        2: [("D5", 1.0, 1.0, 75), ("Eb5", 2.0, 1.0, 77), ("G5", 3.0, 0.5, 79), ("F5", 3.5, 0.5, 74)],
        3: [("Eb5", 0.5, 1.5, 73), ("D5", 2.5, 0.75, 69), ("C5", 3.25, 0.75, 66)],
    }

    for bar in range(88):
        segs = prog[bar]
        for (bs, bd, ch_data, cname) in segs:
            seg_start = bar + bs * BEAT
            seg_end = bar + (bs + bd) * BEAT
            piano.add_sustain_pedal(seg_start, seg_end)

            # Movement I (0–15): Lyrical nocturnal left-hand tenths & broken arpeggios
            if bar < 8:
                piano.add_note(ch_data["bass"], seg_start, bd * BEAT * 0.95, 66 if bar < 4 else 72)
                if bd >= 2:
                    piano.add_note(ch_data["fifth"], seg_start + 0.5 * BEAT, (bd - 0.5) * BEAT * 0.9, 58)
                    piano.add_chord(ch_data["mid"], seg_start + 1.0 * BEAT, (bd - 1.0) * BEAT * 0.9, 60, roll_bars=0.008)
                else:
                    piano.add_chord(ch_data["mid"][:3], seg_start + 0.25 * BEAT, 0.7 * BEAT, 58, roll_bars=0.006)

            elif 8 <= bar < 16:
                # Shimmering 16th-note water-reflection arpeggios accompanying Cello & English Horn!
                piano.add_note(ch_data["bass"], seg_start, bd * BEAT * 0.95, 68)
                arp_pool = ch_data["mid"][1:] + ch_data["arp"][:3]
                steps = int(bd * 4)  # 16th notes
                pattern_idx = [0, 1, 2, 3, 4, 3, 2, 1, 0, 2, 3, 5, 4, 3, 2, 1]
                for s in range(steps):
                    if bar == 15 and s > 10:
                        continue  # Leave breath for Harp glissando at end of bar 15
                    note_pick = arp_pool[pattern_idx[s % len(pattern_idx)] % len(arp_pool)]
                    vel_arp = 56 + int(8 * math.sin(math.pi * s / max(1, steps)))
                    piano.add_note(note_pick, seg_start + s * SIXTEENTH, 1.6 * SIXTEENTH, vel_arp, jitter=0.001)

            elif 16 <= bar < 32:
                # Movement II: Syncopated acoustic-fusion comping (when not playing melody, or LH under melody)
                if bar < 24:
                    # Left-hand warm ninths/tenths supporting Piano+Flute lead
                    piano.add_note(ch_data["bass"], seg_start, min(1.5, bd) * BEAT, 72)
                    piano.add_chord(ch_data["mid"][:3], seg_start + 0.75 * BEAT, 0.7 * BEAT, 64, roll_bars=0.005)
                    if bd >= 4:
                        piano.add_chord(ch_data["mid"][1:], seg_start + 2.25 * BEAT, 0.9 * BEAT, 66, roll_bars=0.005)
                else:
                    # Sparkling rhythmic comping & upper bell answers under Vibes+Violins B-theme
                    hits = [(0.0, 0.6, 68), (1.5, 0.6, 70), (2.75, 0.75, 67)] if bd == 4 else [(0.0, 0.75, 69), (1.25, 0.6, 66)]
                    for (hb, hd, hv) in hits:
                        if hb < bd:
                            piano.add_chord(ch_data["mid"], seg_start + hb * BEAT, hd * BEAT, hv, roll_bars=0.006)

            elif 32 <= bar < 48:
                # Movement III Chorus: Sweeping Hisaishi/Metheny broken tenth LH + soaring octave RH!
                piano.add_note(ch_data["bass"], seg_start, 1.4 * BEAT, 82)
                piano.add_note(ch_data["fifth"], seg_start + 0.5 * BEAT, 1.2 * BEAT, 74)
                piano.add_chord(ch_data["mid"][:3], seg_start + 1.0 * BEAT, 1.0 * BEAT, 74, roll_bars=0.005)
                if bd == 4:
                    piano.add_note(ch_data["fifth"], seg_start + 2.0 * BEAT, 0.9 * BEAT, 73)
                    piano.add_chord(ch_data["mid"], seg_start + 2.5 * BEAT, 1.2 * BEAT, 76, roll_bars=0.006)

            elif 48 <= bar < 64:
                # Movement IV Soli: Jazz-fusion LH rootless comping stabs during Piano solo & Unison break
                if bar < 56:
                    stabs = [(0.0, 0.5, 74), (1.75, 0.5, 78), (3.0, 0.6, 75)] if bd == 4 else [(0.0, 0.6, 76), (1.5, 0.45, 74)]
                    for (hb, hd, hv) in stabs:
                        if hb < bd:
                            piano.add_chord(ch_data["mid"], seg_start + hb * BEAT, hd * BEAT, hv, roll_bars=0.004)
                elif 60 <= bar < 64:
                    # Dramatic rising 16th-note orchestral piano arpeggio storm!
                    piano.add_note(ch_data["bass"], seg_start, bd * BEAT * 0.95, 88 + (bar - 60) * 3)
                    storm_pool = ch_data["mid"] + ch_data["arp"][:4]
                    steps = int(bd * 4)
                    for s in range(steps):
                        n_pick = storm_pool[s % len(storm_pool)]
                        piano.add_note(n_pick, seg_start + s * SIXTEENTH, 1.5 * SIXTEENTH, 76 + (bar - 60) * 4 + (s % 4) * 2)

            elif 64 <= bar < 80:
                # Movement V Grand Climax in F Major: Rich concert-grand arpeggiated LH tenths!
                piano.add_note(ch_data["bass"], seg_start, 1.5 * BEAT, 90)
                piano.add_note(ch_data["fifth"], seg_start + 0.5 * BEAT, 1.3 * BEAT, 82)
                piano.add_chord(ch_data["mid"], seg_start + 1.0 * BEAT, 1.0 * BEAT, 82, roll_bars=0.006)
                if bd == 4:
                    piano.add_note(mp.N(ch_data["bass"]).up(12), seg_start + 2.0 * BEAT, 0.9 * BEAT, 80)
                    piano.add_chord(ch_data["mid"], seg_start + 2.5 * BEAT, 1.3 * BEAT, 84, roll_bars=0.006)

            else:
                # Movement VI Coda (80–87): Warm rolled resonant chords fading to stillness
                vel_coda = max(54, 74 - (bar - 80) * 3)
                roll = 0.016 if bar == 87 else 0.010
                piano.add_note(ch_data["bass"], seg_start, bd * BEAT * 0.96, vel_coda + 3)
                if bar == 87:
                    # Final slow crystalline full-range rolled Fmaj13#11 chord
                    piano.add_chord(["C2", "A2", "G3", "A3", "C4", "E4", "G4", "B4", "D5"], seg_start + 0.04, 3.8 * BEAT, 68, roll_bars=0.022)
                else:
                    piano.add_chord(ch_data["mid"], seg_start + 0.5 * BEAT, (bd - 0.5) * BEAT * 0.94, vel_coda, roll_bars=roll)

    # Add Piano Right-Hand Melodies & Solos
    for b, ph in intro_piano_bells.items():
        piano.add_line(ph, b)
    for b, ph in HARBOR_MOTIF_EB_4_7.items():
        piano.add_line(ph, b)
    for b, ph in GROOVE_MELODY_16_23.items():
        piano.add_line(ph, b)
    # Octave-reinforced Piano lead in Chorus (32–47) and Climax (64–79)
    for b, ph in HORIZON_CHORUS_EB_32_47.items():
        piano.add_line(ph, b, vel_scale=0.96)
        lower_oct = [(f"{mp.N(p).down(12).name}{mp.N(p).down(12).num}", bs, bd, max(60, v - 14)) for (p, bs, bd, v) in ph]
        piano.add_line(lower_oct, b, vel_scale=0.92)
    for b, ph in PIANO_SOLO_48_51.items():
        piano.add_line(ph, b, legato=0.92)
    for b, ph in UNISON_SOLI_56_59.items():
        piano.add_line(ph, b, legato=0.88)
    for b, ph in CLIMAX_CHORUS_F_64_71.items():
        piano.add_line(ph, b, vel_scale=0.98)
        lower_oct = [(f"{mp.N(p).down(12).name}{mp.N(p).down(12).num}", bs, bd, max(65, v - 12)) for (p, bs, bd, v) in ph]
        piano.add_line(lower_oct, b, vel_scale=0.94)
    for b, ph in HARBOR_CLIMAX_F_72_79.items():
        piano.add_line(ph, b, vel_scale=0.98)
        lower_oct = [(f"{mp.N(p).down(12).name}{mp.N(p).down(12).num}", bs, bd, max(65, v - 12)) for (p, bs, bd, v) in ph]
        piano.add_line(lower_oct, b, vel_scale=0.93)
    for b, ph in CODA_MELODY_80_87.items():
        piano.add_line(ph, b, legato=1.02)

    # --------------------------------------------------------------------------
    # 2. TINE ELECTRIC PIANO / RHODES (Ch 1) — Airy upper-extension fusion comping
    # --------------------------------------------------------------------------
    for bar in range(12, 86):
        segs = prog[bar]
        for (bs, bd, ch_data, _) in segs:
            seg_start = bar + bs * BEAT
            airy_voicing = ch_data["mid"][1:] + ch_data["arp"][:1]
            if 12 <= bar < 16 or 80 <= bar < 86:
                rhodes.add_chord(airy_voicing, seg_start, bd * BEAT * 0.92, 62, roll_bars=0.010)
            elif 16 <= bar < 32:
                # Classic dotted-eighth fusion clave comping (0.0, 0.75, 1.5, 2.5, 3.5)
                pattern = [(0.0, 0.65, 72), (1.5, 0.7, 76), (2.75, 0.6, 71), (3.5, 0.45, 68)] if bd == 4 else [(0.0, 0.7, 73), (1.25, 0.65, 71)]
                for (hb, hd, hv) in pattern:
                    if hb < bd:
                        rhodes.add_chord(airy_voicing, seg_start + hb * BEAT, hd * BEAT, hv, roll_bars=0.005, jitter=0.0015)
            elif 32 <= bar < 48 or 64 <= bar < 80:
                vel_r = 76 if bar < 48 else 82
                hits = [(0.0, 1.25, vel_r), (1.5, 1.25, vel_r + 3), (3.0, 0.9, vel_r - 2)] if bd == 4 else [(0.0, 1.1, vel_r), (1.25, 0.7, vel_r - 2)]
                for (hb, hd, hv) in hits:
                    if hb < bd:
                        rhodes.add_chord(airy_voicing, seg_start + hb * BEAT, hd * BEAT, hv, roll_bars=0.006)
            elif 48 <= bar < 64:
                hits = [(0.5, 0.5, 80), (1.5, 0.65, 84), (2.75, 0.55, 81)] if bd == 4 else [(0.0, 0.6, 82), (1.25, 0.6, 80)]
                for (hb, hd, hv) in hits:
                    if hb < bd:
                        rhodes.add_chord(airy_voicing, seg_start + hb * BEAT, hd * BEAT, hv, roll_bars=0.004)

    # --------------------------------------------------------------------------
    # 3. VIBRAPHONE (Ch 2) — Shimmering bell counter-arpeggios, B-Theme & Soli
    # --------------------------------------------------------------------------
    for bar in range(8, 88):
        segs = prog[bar]
        if 8 <= bar < 16:
            # Delicate bell accents on beat 1 and beat 3
            for (bs, bd, ch_data, _) in segs:
                vibes.add_note(ch_data["arp"][2], bar + (bs + 0.5) * BEAT, 1.5 * BEAT, 64)
        elif 16 <= bar < 24:
            # Pat Metheny / Lyle Mays shimmering offbeat mallet echoes
            for (bs, bd, ch_data, _) in segs:
                if bd >= 2:
                    vibes.add_note(ch_data["arp"][0], bar + (bs + 0.75) * BEAT, 0.75 * BEAT, 72)
                    vibes.add_note(ch_data["arp"][2], bar + (bs + 1.5) * BEAT, 0.75 * BEAT, 76)
                if bd == 4:
                    vibes.add_note(ch_data["arp"][3], bar + 3.0 * BEAT, 0.9 * BEAT, 75)
        elif 24 <= bar < 32:
            vibes.add_line(BREAKWATER_THEME_24_31[bar], bar, vel_scale=1.02, legato=1.15)
        elif 32 <= bar < 48:
            # Shimmering eighth-note upper arpeggio halo in Chorus
            for (bs, bd, ch_data, _) in segs:
                pool = ch_data["arp"][:4]
                for e in range(int(bd * 2)):
                    vibes.add_note(pool[(e * 2 + 1) % len(pool)], bar + (bs + e * 0.5) * BEAT, 0.6 * BEAT, 74 + (e % 3) * 3)
        elif 48 <= bar < 52:
            # Soft shimmering mallet bell comping behind Piano Solo!
            for (bs, bd, ch_data, _) in segs:
                vibes.add_note(ch_data["arp"][1], bar + (bs + 1.5) * BEAT, 1.0 * BEAT, 70)
        elif 52 <= bar < 56:
            vibes.add_line(VIBES_FLUTE_SOLO_52_55[bar], bar, vel_scale=1.04, legato=1.1)
        elif 56 <= bar < 60:
            vibes.add_line(UNISON_SOLI_56_59[bar], bar, vel_scale=1.02, legato=0.95)
        elif 64 <= bar < 80:
            # Radiant climax mallet arpeggios
            for (bs, bd, ch_data, _) in segs:
                pool = ch_data["arp"][:4]
                for e in range(int(bd * 2)):
                    vibes.add_note(pool[e % len(pool)], bar + (bs + e * 0.5) * BEAT, 0.65 * BEAT, 82 + (e % 2) * 4)
        elif 80 <= bar < 88:
            # Coda gentle bell harmonics
            ch0 = segs[0][2]
            vibes.add_note(ch0["arp"][1], bar + 1.0 * BEAT, 2.5 * BEAT, max(50, 70 - (bar - 80) * 3))

    # --------------------------------------------------------------------------
    # 4. NYLON ACOUSTIC GUITAR (Ch 3) — Fingerstyle patterns & fusion strums
    # --------------------------------------------------------------------------
    for bar in range(4, 87):
        segs = prog[bar]
        if 4 <= bar < 16 or 82 <= bar < 87:
            for (bs, bd, ch_data, _) in segs:
                seg_start = bar + bs * BEAT
                notes_g = ch_data["mid"][:4]
                steps = int(bd * 2)  # gentle 8th fingerpicking
                order = [0, 1, 2, 3, 2, 1, 2, 3]
                for s in range(steps):
                    guitar.add_note(notes_g[order[s % len(order)] % len(notes_g)], seg_start + s * EIGHTH, 1.4 * EIGHTH, 66, jitter=0.0015)
        elif 16 <= bar < 32:
            # Crisp 3+3+3+3+2+2 syncopated 16th acoustic pluck ostinato!
            clave_16 = [0, 3, 6, 9, 12, 14]
            for (bs, bd, ch_data, _) in segs:
                notes_g = ch_data["mid"][1:] + ch_data["arp"][:1]
                for idx, step16 in enumerate(clave_16):
                    b_pos = step16 * 0.25
                    if bs <= b_pos < bs + bd:
                        guitar.add_chord(notes_g[:3] if idx % 2 == 0 else notes_g[1:], bar + b_pos * BEAT, 0.42 * BEAT, 76 + (idx % 2) * 5, roll_bars=0.005, jitter=0.0012)
        elif 48 <= bar < 56:
            # Rhythmic acoustic comping texture in E Dorian solo section
            for (bs, bd, ch_data, _) in segs:
                if bd >= 2:
                    guitar.add_chord(ch_data["mid"][1:4], bar + (bs + 0.75) * BEAT, 0.5 * BEAT, 76, roll_bars=0.005)
                    guitar.add_chord(ch_data["arp"][:3], bar + (bs + 1.5) * BEAT, 0.6 * BEAT, 80, roll_bars=0.005)

    # --------------------------------------------------------------------------
    # 5. BASSES: UPRIGHT ACOUSTIC BASS (Ch 4) & FINGER ELECTRIC BASS (Ch 5)
    # --------------------------------------------------------------------------
    for bar in range(4, 16):
        for (bs, bd, ch_data, _) in prog[bar]:
            seg_start = bar + bs * BEAT
            abass.add_note(ch_data["bass"], seg_start, min(2.0, bd) * BEAT * 0.94, 74)
            if bd == 4 and bar >= 8:
                abass.add_note(ch_data["fifth"], seg_start + 2.0 * BEAT, 1.4 * BEAT, 70)
                # Chromatic/scale passing quarter note on beat 3.5 into next bar
                next_bass = mp.N(prog[bar + 1][0][2]["bass"])
                approach = next_bass.down(1) if bar % 2 == 0 else next_bass.up(2)
                abass.add_note(approach, seg_start + 3.5 * BEAT, 0.48 * BEAT, 68)

    for bar in range(80, 88):
        for (bs, bd, ch_data, _) in prog[bar]:
            abass.add_note(ch_data["bass"], bar + bs * BEAT, bd * BEAT * 0.94, max(56, 72 - (bar - 80) * 2))

    # Finger Electric Bass (Bars 16–79): Tight kick-locked jazz-fusion groove!
    for bar in range(16, 80):
        if 56 <= bar < 60:
            # Join the razor-sharp Ensemble Unison Riff two octaves lower!
            unison_low = [(f"{mp.N(p).down(24).name}{mp.N(p).down(24).num}", bs, bd, min(100, v - 4)) for (p, bs, bd, v) in UNISON_SOLI_56_59[bar]]
            ebass.add_line(unison_low, bar, legato=0.90, jitter=0.0008)
            continue

        segs = prog[bar]
        next_bar_root = mp.N(prog[bar + 1][0][2]["bass"])
        for s_idx, (bs, bd, ch_data, _) in enumerate(segs):
            seg_start = bar + bs * BEAT
            root = mp.N(ch_data["bass"])
            # Keep electric bass in punchy E1..E3 register
            if root.degree < mp.N("D1").degree:
                root = root.up(12)
            fifth = mp.N(ch_data["fifth"])
            if fifth.degree > root.degree + 14:
                fifth = fifth.down(12)
            octave = root.up(12)
            vel_b = 84 if (bar < 32) else (90 if bar < 64 else 94)

            if bd == 4:
                # Syncopated Snarky/Metheny fusion pocket: 0.0 (root), 1.25 (ghost 5th), 1.5 (octave/root), 2.5 (root), 3.0 (5th), 3.5 (approach)
                ebass.add_note(root, seg_start + 0.0 * BEAT, 1.2 * BEAT, vel_b)
                ebass.add_note(fifth, seg_start + 1.25 * BEAT, 0.22 * BEAT, vel_b - 16)
                ebass.add_note(octave if bar >= 32 else fifth, seg_start + 1.5 * BEAT, 0.95 * BEAT, vel_b - 2)
                ebass.add_note(root, seg_start + 2.5 * BEAT, 0.48 * BEAT, vel_b - 4)
                ebass.add_note(fifth, seg_start + 3.0 * BEAT, 0.48 * BEAT, vel_b - 3)
                appr = next_bar_root.down(1) if (bar % 3 != 0) else next_bar_root.up(1)
                ebass.add_note(appr, seg_start + 3.5 * BEAT, 0.46 * BEAT, vel_b - 2)
            elif bd == 2:
                target = mp.N(segs[s_idx + 1][2]["bass"]) if s_idx + 1 < len(segs) else next_bar_root
                ebass.add_note(root, seg_start + 0.0 * BEAT, 0.95 * BEAT, vel_b)
                ebass.add_note(fifth, seg_start + 1.0 * BEAT, 0.48 * BEAT, vel_b - 5)
                ebass.add_note(target.down(1), seg_start + 1.5 * BEAT, 0.46 * BEAT, vel_b - 3)
            else:
                ebass.add_note(root, seg_start, bd * BEAT * 0.92, vel_b)

    # --------------------------------------------------------------------------
    # 6. SOLO CELLO (Ch 6), SOLO FLUTE (Ch 7), SOLO ENGLISH HORN (Ch 8)
    # --------------------------------------------------------------------------
    # Solo Cello: Movement I duet lead (8–15), Chorus/Climax counter-theme, & Coda farewell!
    for b, ph in CELLO_DUET_8_15.items():
        cello.add_line(ph, b, legato=1.0)
        cello.add_swell(b, 1.0, 78, 114, 84, cc=11)
        cello.add_swell(b, 1.0, 15, 56, 22, cc=1)

    for b, ph in HORN_COUNTER_32_47.items():
        cello.add_line(ph, b, vel_scale=0.95, legato=1.0)
        cello.add_swell(b, 1.0, 82, 112, 86, cc=11)

    for b, ph in CLIMAX_HORNS_F_64_71.items():
        cello.add_line(ph, b, vel_scale=0.96, legato=1.0)
        cello.add_swell(b, 1.0, 88, 118, 92, cc=11)

    for b, ph in HORN_COUNTER_F_72_79.items():
        cello.add_line(ph, b, vel_scale=0.96, legato=1.0)
        cello.add_swell(b, 1.0, 88, 118, 90, cc=11)

    # Coda Cello sings the final warm baritone answer in Bars 81–87
    coda_cello = {
        80: [("Ab3", 0.0, 2.0, 76), ("Eb3", 2.0, 2.0, 74)],
        81: [("G3", 0.0, 2.0, 75), ("A3", 2.0, 2.0, 76)],
        82: [("Bb3", 0.0, 2.0, 76), ("Db4", 2.0, 2.0, 78)],
        83: [("C4", 0.0, 2.0, 75), ("A3", 2.0, 2.0, 72)],
        84: [("Bb3", 0.0, 2.0, 72), ("D4", 2.0, 2.0, 74)],
        85: [("F4", 0.0, 2.0, 74), ("E4", 2.0, 1.0, 70), ("C4", 3.0, 1.0, 68)],
        86: [("C4", 0.0, 3.8, 70)],
        87: [("A3", 0.1, 3.8, 66)],
    }
    for b, ph in coda_cello.items():
        cello.add_line(ph, b, legato=1.0)
        cello.add_swell(b, 1.0, 68, 98, 64, cc=11)

    # Solo English Horn: Movement I counter-melody (8–15), Breakwater warmth (24–31), Climax tenor harmony (72–79)
    for b, ph in ENG_HORN_8_15.items():
        enghorn.add_line(ph, b, legato=1.0)
        enghorn.add_swell(b, 1.0, 76, 110, 80, cc=11)
        enghorn.add_swell(b, 1.0, 14, 48, 18, cc=1)

    for b, ph in UNISON_SOLI_56_59.items():
        low_eh = [(f"{mp.N(p).down(12).name}{mp.N(p).down(12).num}", bs, bd, min(104, v)) for (p, bs, bd, v) in ph]
        enghorn.add_line(low_eh, b, vel_scale=0.95, legato=0.88)
        enghorn.add_swell(b, 1.0, 90, 116, 94, cc=11)

    for b, ph in HORN_COUNTER_F_72_79.items():
        up_oct = [(f"{mp.N(p).up(12).name}{mp.N(p).up(12).num}", bs, bd, min(102, v)) for (p, bs, bd, v) in ph]
        enghorn.add_line(up_oct, b, vel_scale=0.92, legato=1.0)
        enghorn.add_swell(b, 1.0, 86, 114, 88, cc=11)

    # Solo Flute: Movement II groove melody (16–23), Trading Fusion Solo (53, 55),
    # Unison Riff sparkle (56–59), Storm climb (60–63), Climax & High Descant (64–79), Coda (80–83)
    for b, ph in GROOVE_MELODY_16_23.items():
        flute.add_line(ph, b, vel_scale=0.94, legato=0.95)
        flute.add_swell(b, 1.0, 84, 112, 88, cc=11)
        flute.add_swell(b, 1.0, 16, 50, 20, cc=1)

    for b in (53, 55):
        flute.add_line(VIBES_FLUTE_SOLO_52_55[b], b, vel_scale=0.98, legato=0.94)
        flute.add_swell(b, 1.0, 90, 118, 92, cc=11)

    for b, ph in UNISON_SOLI_56_59.items():
        flute.add_line(ph, b, vel_scale=0.95, legato=0.88)
        flute.add_swell(b, 1.0, 90, 116, 94, cc=11)

    for b, ph in STORM_BUILD_60_63.items():
        flute.add_line(ph, b, vel_scale=0.96, legato=0.98)
        flute.add_swell(b, 1.0, 88, 120, 98, cc=11)

    for b, ph in CLIMAX_CHORUS_F_64_71.items():
        flute.add_line(ph, b, vel_scale=0.92, legato=0.96)
        flute.add_swell(b, 1.0, 88, 116, 90, cc=11)

    # Radiant High Flute Descant Counter-Melody soaring above the F-Major Harbor Motif Climax (72–79)!
    flute_descant_72_79 = {
        72: [("A5", 1.5, 0.5, 96), ("C6", 2.0, 1.0, 102), ("D6", 3.0, 0.5, 100), ("C6", 3.5, 0.5, 96)],
        73: [("Bb5", 0.0, 1.5, 98), ("D6", 1.5, 0.5, 102), ("C#6", 2.0, 1.5, 104), ("E6", 3.5, 0.5, 105)],
        74: [("F6", 0.0, 1.5, 106), ("E6", 1.5, 0.5, 100), ("C6", 2.0, 1.0, 98), ("A5", 3.0, 1.0, 95)],
        75: [("Bb5", 0.0, 1.0, 98), ("D6", 1.0, 1.0, 102), ("Eb6", 2.0, 1.5, 105), ("D6", 3.5, 0.5, 102)],
        76: [("F6", 0.0, 1.5, 108), ("E6", 1.5, 0.5, 104), ("D6", 2.0, 1.0, 104), ("C6", 3.0, 1.0, 100)],
        77: [("F6", 0.0, 1.5, 106), ("Db6", 1.5, 0.5, 102), ("C6", 2.0, 1.0, 100), ("Bb5", 3.0, 1.0, 98)],
        78: [("C6", 0.0, 1.5, 100), ("D6", 1.5, 0.5, 98), ("A5", 2.0, 2.0, 96)],
        79: [("Bb5", 0.0, 2.0, 94), ("C6", 2.0, 1.5, 92)],
    }
    for b, ph in flute_descant_72_79.items():
        flute.add_line(ph, b, legato=0.98)
        flute.add_swell(b, 1.0, 88, 118, 90, cc=11)
        flute.add_swell(b, 1.0, 18, 56, 22, cc=1)

    for b in range(80, 84):
        flute.add_line(CODA_MELODY_80_87[b], b, vel_scale=0.88, legato=1.0)
        flute.add_swell(b, 1.0, 72, 98, 68, cc=11)

    # --------------------------------------------------------------------------
    # 7. ORCHESTRAL HARP (Ch 10) & PIZZICATO STRINGS (Ch 11)
    # --------------------------------------------------------------------------
    # Harp: Introductory bell harmonics (Bars 0–3), sweeping glissandi at major transitions (15, 31, 63, 71, 79, 86)
    for bar in range(0, 4):
        ch_data = prog[bar][0][2]
        for idx, p in enumerate(ch_data["arp"][:4]):
            harp.add_note(p, bar + (0.25 + idx * 0.5) * BEAT, 1.6 * BEAT, 60 - idx * 2)

    def add_harp_gliss(bar_idx: int, beat_start: float, beat_span: float, scale_notes, vel_start: int, vel_end: int):
        cnt = len(scale_notes)
        dt = (beat_span * BEAT) / max(1, cnt)
        for i, p in enumerate(scale_notes):
            v = int(round(vel_start + (vel_end - vel_start) * (i / max(1, cnt - 1))))
            harp.add_note(p, bar_idx + beat_start * BEAT + i * dt, 0.35, v)

    add_harp_gliss(15, 1.5, 2.4, ["Bb2", "C3", "Eb3", "F3", "Ab3", "Bb3", "C4", "Eb4", "F4", "G4", "Bb4", "C5", "Eb5", "G5", "Bb5"], 58, 86)
    add_harp_gliss(31, 2.0, 1.9, ["Bb2", "C3", "Eb3", "F3", "G3", "Bb3", "C4", "Eb4", "F4", "G4", "Bb4", "C5", "Eb5", "G5"], 64, 92)
    add_harp_gliss(63, 1.5, 2.4, ["C3", "E3", "G3", "Bb3", "C4", "Db4", "E4", "G4", "Ab4", "Bb4", "C5", "E5", "G5", "Bb5", "C6"], 70, 102)
    add_harp_gliss(71, 2.0, 1.9, ["C3", "F3", "G3", "Bb3", "C4", "D4", "F4", "G4", "A4", "C5", "D5", "F5", "A5", "C6"], 68, 96)
    add_harp_gliss(79, 2.0, 1.8, ["C3", "F3", "G3", "A3", "Bb3", "D4", "F4", "G4", "A4", "C5", "F5", "A5"], 72, 62)
    add_harp_gliss(86, 0.5, 3.0, ["F3", "A3", "C4", "E4", "G4", "A4", "C5", "E5", "G5", "A5", "C6"], 64, 54)

    # Pizzicato Strings: Playful harbor-light clockwork ostinato in Movement II (16–31) & Unison Riff (56–59)!
    for bar in range(16, 32):
        for (bs, bd, ch_data, _) in prog[bar]:
            pool = ch_data["mid"][1:] + ch_data["arp"][:2]
            pizz_beats = [0.0, 0.75, 1.5, 2.25, 3.0, 3.5]
            for idx, pb in enumerate(pizz_beats):
                if bs <= pb < bs + bd:
                    pizz.add_note(pool[idx % len(pool)], bar + pb * BEAT, 0.22 * BEAT, 68 + (idx % 2) * 4, jitter=0.0012)

    for b, ph in UNISON_SOLI_56_59.items():
        pizz.add_line(ph, b, vel_scale=0.92, legato=0.5)

    # --------------------------------------------------------------------------
    # 8. STRINGS ORCHESTRA: WARM LEGATO (Ch 12) & SOARING VIOLINS (Ch 13)
    # --------------------------------------------------------------------------
    # Warm Legato Strings (Ch 12): Open, airy divisi pads (avoiding 180-320 Hz mud) with CC11 breathing
    for bar in range(2, 88):
        if 16 <= bar < 24 or 48 <= bar < 56:
            continue  # Keep groove entrance & piano/vibes solos crisp, open, and uncluttered!
        for (bs, bd, ch_data, _) in prog[bar]:
            seg_start = bar + bs * BEAT
            pad_notes = ch_data["mid"][1:] + ch_data["arp"][:1]
            if bar < 8:
                base_v, pk_cc = 52, 76
            elif bar < 16:
                base_v, pk_cc = 60, 88
            elif bar < 32:
                base_v, pk_cc = 64, 92
            elif bar < 48:
                base_v, pk_cc = 72, 104
            elif bar < 64:
                base_v, pk_cc = 74 + (bar - 56) * 2, 110
            elif bar < 80:
                base_v, pk_cc = 78, 114
            else:
                base_v, pk_cc = max(46, 64 - (bar - 80) * 3), max(54, 82 - (bar - 80) * 4)

            wstrings.add_chord(pad_notes, seg_start, bd * BEAT * 0.98, base_v, top_boost=4)
            wstrings.add_swell(seg_start, bd * BEAT, max(45, pk_cc - 24), pk_cc, max(45, pk_cc - 18), cc=11)

    # Soaring Violins (Ch 13): B-Theme (24–31), Chorus Lead (32–47), Unison Riff + Storm (56–63), Grand Climax (64–79), Coda (80–82)
    for b, ph in BREAKWATER_THEME_24_31.items():
        fstrings.add_line(ph, b, vel_scale=0.86, legato=1.0)
        fstrings.add_swell(b, 1.0, 76, 104, 82, cc=11)

    for b, ph in HORIZON_CHORUS_EB_32_47.items():
        fstrings.add_line(ph, b, vel_scale=0.92, legato=1.0)
        fstrings.add_swell(b, 1.0, 84, 114, 88, cc=11)

    for b, ph in UNISON_SOLI_56_59.items():
        fstrings.add_line(ph, b, vel_scale=0.94, legato=0.85)
        fstrings.add_swell(b, 1.0, 92, 114, 94, cc=11)

    for b, ph in STORM_BUILD_60_63.items():
        fstrings.add_line(ph, b, vel_scale=0.96, legato=1.0)
        fstrings.add_swell(b, 1.0, 88, 120, 102, cc=11)

    for b, ph in CLIMAX_CHORUS_F_64_71.items():
        fstrings.add_line(ph, b, vel_scale=0.96, legato=1.0)
        fstrings.add_swell(b, 1.0, 92, 120, 96, cc=11)

    for b, ph in HARBOR_CLIMAX_F_72_79.items():
        fstrings.add_line(ph, b, vel_scale=0.96, legato=1.0)
        fstrings.add_swell(b, 1.0, 92, 122, 94, cc=11)

    # --------------------------------------------------------------------------
    # 9. NOBLE FRENCH HORNS (Ch 14) & ORCHESTRAL TIMPANI (Ch 15)
    # --------------------------------------------------------------------------
    for b, ph in HORN_COUNTER_32_47.items():
        horns.add_line(ph, b, vel_scale=0.92, legato=1.0)
        horns.add_swell(b, 1.0, 76, 108, 82, cc=11)

    # Storm Build Heroic Horn Calls (Bars 60–63)
    storm_horns = {
        60: [("G3", 0.0, 2.0, 88), ("C4", 2.0, 2.0, 92)],
        61: [("Eb4", 0.0, 2.0, 94), ("F4", 2.0, 2.0, 96)],
        62: [("G4", 0.0, 2.5, 99), ("F4", 2.5, 1.5, 96)],
        63: [("G4", 0.0, 2.0, 101), ("Ab4", 2.0, 1.0, 104), ("Bb4", 3.0, 1.0, 106)],
    }
    for b, ph in storm_horns.items():
        horns.add_line(ph, b, legato=1.0)
        horns.add_swell(b, 1.0, 84, 118, 98, cc=11)

    for b, ph in CLIMAX_HORNS_F_64_71.items():
        horns.add_line(ph, b, vel_scale=0.96, legato=1.0)
        horns.add_swell(b, 1.0, 88, 118, 92, cc=11)

    for b, ph in HORN_COUNTER_F_72_79.items():
        horns.add_line(ph, b, vel_scale=0.96, legato=1.0)
        horns.add_swell(b, 1.0, 88, 118, 90, cc=11)

    # Orchestral Timpani: Dramatic rolls & cadential punches only at structural peaks!
    def add_timpani_roll(bar_idx: int, pitch: str, beat_start: float, beat_span: float, v_start: int, v_end: int):
        steps = int(beat_span * 8)  # 32nd-note roll
        dt = (beat_span * BEAT) / max(1, steps)
        for i in range(steps):
            v = int(round(v_start + (v_end - v_start) * (i / max(1, steps - 1))))
            timpani.add_note(pitch, bar_idx + beat_start * BEAT + i * dt, dt * 1.3, v)

    add_timpani_roll(31, "Bb2", 2.0, 2.0, 52, 86)
    timpani.add_note("Eb2", 32.0, 1.5 * BEAT, 88)
    add_timpani_roll(62, "C2", 2.0, 2.0, 56, 84)
    add_timpani_roll(63, "C2", 0.0, 3.75, 64, 102)
    timpani.add_note("F2", 64.0, 2.0 * BEAT, 98)
    timpani.add_note("Bb1", 68.0, 1.5 * BEAT, 90)
    add_timpani_roll(71, "C2", 2.5, 1.5, 60, 94)
    timpani.add_note("F2", 72.0, 2.0 * BEAT, 96)
    timpani.add_note("Bb1", 76.0, 2.0 * BEAT, 94)

    # --------------------------------------------------------------------------
    # 10. STUDIO DRUM KIT & PERCUSSION (Ch 9) — Balanced to GeneralUser GS!
    # GM Map: 36 Kick, 37 SideStick, 38 Snare1, 40 Snare2, 42 CHH, 44 PHH, 46 OHH,
    #         49 Crash1, 57 Crash2, 55 Splash, 51 Ride, 53 RideBell,
    #         41/43/45/47/48/50 Toms, 81 OpenTriangle, 82 Shaker, 84 BellTree
    # --------------------------------------------------------------------------
    # Bar 15 transition shimmer into Movement II
    drums.add_note(84, 15 + 2.0 * BEAT, 2.0 * BEAT, 58)  # Bell Tree
    drums.add_note(81, 16.0, 1.5 * BEAT, 52)             # Delicate Open Triangle on Bar 16!

    for bar in range(16, 80):
        b0 = float(bar)
        is_fill_bar = bar in (23, 31, 39, 47, 55, 63, 71, 79)

        # Structural Cymbal Accents
        if bar in (24, 32, 40, 48, 56, 64, 72, 76):
            crash_note = 49 if bar % 16 == 0 else (57 if bar in (40, 56, 72, 76) else 55)
            crash_vel = 88 if bar >= 64 else (80 if bar >= 32 else 70)
            drums.add_note(crash_note, b0, 2.0 * BEAT, crash_vel)

        if 16 <= bar < 24:
            # Light Chamber-Fusion Pocket: Kick, gentle Side-Stick (vel 40), ghost snare, crisp 16th HH + Shaker
            for k_b, k_v in [(0.0, 74), (1.5, 68), (2.5, 70)]:
                drums.add_note(36, b0 + k_b * BEAT, 0.25 * BEAT, k_v)
            for r_b in (1.0, 3.0):
                drums.add_note(37, b0 + r_b * BEAT, 0.2 * BEAT, 42)  # Side-stick is hot in SF2 -> vel 42!
            for g_b in (1.75, 2.25, 3.75):
                if not (is_fill_bar and g_b >= 3.0):
                    drums.add_note(38, b0 + g_b * BEAT, 0.15 * BEAT, 30, jitter=0.0015)
            for s16 in range(16):
                hb = s16 * 0.25
                hv = 92 if s16 % 4 == 0 else (68 if s16 % 2 == 1 else 78)
                drums.add_note(42, b0 + hb * BEAT, 0.15 * BEAT, hv, jitter=0.0012)
                if s16 % 2 == 0:
                    drums.add_note(82, b0 + hb * BEAT, 0.15 * BEAT, 48, jitter=0.0015)
            if is_fill_bar:
                for fb, fn, fv in [(3.0, 38, 66), (3.25, 38, 72), (3.5, 48, 78), (3.75, 45, 82)]:
                    drums.add_note(fn, b0 + fb * BEAT, 0.2 * BEAT, fv)

        elif 24 <= bar < 32:
            # Crisp Snare Backbeat + Open Hi-Hat lift!
            for k_b, k_v in [(0.0, 78), (1.5, 72), (2.5, 75), (3.5, 66)]:
                if not (is_fill_bar and k_b >= 3.0):
                    drums.add_note(36, b0 + k_b * BEAT, 0.25 * BEAT, k_v)
            drums.add_note(38, b0 + 1.0 * BEAT, 0.25 * BEAT, 86)
            if not is_fill_bar:
                drums.add_note(40, b0 + 3.0 * BEAT, 0.25 * BEAT, 88)
            for g_b in (0.75, 1.75, 2.25):
                drums.add_note(38, b0 + g_b * BEAT, 0.15 * BEAT, 34, jitter=0.0015)
            for s16 in range(16 if not is_fill_bar else 10):
                hb = s16 * 0.25
                if s16 == 14:
                    drums.add_note(46, b0 + hb * BEAT, 0.35 * BEAT, 94)  # Open HH bark!
                else:
                    hv = 96 if s16 % 4 == 0 else (72 if s16 % 2 == 1 else 82)
                    drums.add_note(42, b0 + hb * BEAT, 0.15 * BEAT, hv, jitter=0.0012)
            if is_fill_bar:
                fill_31 = [(2.5, 38, 82), (2.75, 38, 86), (3.0, 50, 88), (3.25, 48, 90), (3.5, 47, 92), (3.75, 43, 96)]
                for fb, fn, fv in fill_31:
                    drums.add_note(fn, b0 + fb * BEAT, 0.22 * BEAT, fv)

        elif 56 <= bar < 60:
            # Tight Syncopated Ensemble Unison Break — Drums punch the unison rhythmic hits!
            for (_, bs, _, v) in UNISON_SOLI_56_59[bar]:
                if bs in (0.0, 0.75, 1.5, 2.75):
                    drums.add_note(36, b0 + bs * BEAT, 0.22 * BEAT, 88)
                if bs in (1.5, 3.0, 3.25):
                    drums.add_note(40, b0 + bs * BEAT, 0.22 * BEAT, 94)
                drums.add_note(53 if bs in (0.0, 1.5, 2.75) else 51, b0 + bs * BEAT, 0.25 * BEAT, 86)
            drums.add_note(44, b0 + 1.0 * BEAT, 0.2 * BEAT, 82)
            drums.add_note(44, b0 + 3.0 * BEAT, 0.2 * BEAT, 82)

        else:
            # Driving Symphonic-Fusion Ride Cymbal Groove (Chorus 32–47, Solos 48–55, Storm 60–63, Climax 64–79)
            energy = 5 if bar >= 64 else (3 if bar >= 48 else 0)
            kicks = [(0.0, 84 + energy), (0.75, 70 + energy), (1.5, 80 + energy), (2.5, 82 + energy)]
            if bar % 2 == 1 and not is_fill_bar:
                kicks.append((3.5, 74 + energy))
            for k_b, k_v in kicks:
                if not (is_fill_bar and k_b >= 2.5):
                    drums.add_note(36, b0 + k_b * BEAT, 0.25 * BEAT, k_v)

            drums.add_note(40, b0 + 1.0 * BEAT, 0.25 * BEAT, 92 + energy)
            if not is_fill_bar:
                drums.add_note(38, b0 + 3.0 * BEAT, 0.25 * BEAT, 94 + energy)
            # Subtle tambourine shimmer on backbeats during the F-Major Grand Climax
            if bar >= 64 and not is_fill_bar:
                drums.add_note(54, b0 + 1.0 * BEAT, 0.2 * BEAT, 56, jitter=0.0015)
                drums.add_note(54, b0 + 3.0 * BEAT, 0.2 * BEAT, 58, jitter=0.0015)

            # Ghost-note fusion funk pocket
            for g_b, g_v in [(0.5, 32), (1.75, 38), (2.25, 36), (3.75, 40)]:
                if not (is_fill_bar and g_b >= 2.25):
                    drums.add_note(38, b0 + g_b * BEAT, 0.14 * BEAT, g_v + energy, jitter=0.0014)

            # Shimmering Ride Cymbal + Syncopated Ride Bell + Pedal Hi-Hat on 2 & 4
            ride_limit = 8 if not is_fill_bar else 4
            for e in range(ride_limit):
                rb = e * 0.5
                is_bell = (e in (0, 3, 6)) and (bar >= 32)
                drums.add_note(53 if is_bell else 51, b0 + rb * BEAT, 0.4 * BEAT, (88 if is_bell else 82) + energy, jitter=0.001)
                if e % 2 == 1 and bar >= 48:
                    # Subtle 16th ride skip ("ding-ding-a-ding")
                    drums.add_note(51, b0 + (rb + 0.25) * BEAT, 0.2 * BEAT, 68 + energy, jitter=0.0012)
            drums.add_note(44, b0 + 1.0 * BEAT, 0.2 * BEAT, 84)
            drums.add_note(44, b0 + 3.0 * BEAT, 0.2 * BEAT, 84)

            if is_fill_bar:
                if bar == 63:
                    # Grand Launch Fill into the F-Major Climax!
                    grand_fill = [
                        (2.0, 38, 88), (2.25, 40, 92), (2.5, 50, 94), (2.75, 48, 96),
                        (3.0, 47, 98), (3.25, 45, 100), (3.5, 43, 103), (3.75, 36, 100), (3.75, 40, 105),
                    ]
                elif bar == 79:
                    # Warm gentle decrescendo fill into Coda
                    grand_fill = [(2.5, 47, 76), (3.0, 45, 72), (3.5, 43, 68)]
                else:
                    grand_fill = [
                        (2.5, 38, 84), (2.75, 40, 88), (3.0, 48, 90),
                        (3.25, 47, 92), (3.5, 45, 94), (3.75, 43, 96),
                    ]
                for fb, fn, fv in grand_fill:
                    drums.add_note(fn, b0 + fb * BEAT, 0.22 * BEAT, fv)

    # Coda gentle Bell Tree & Triangle shimmer at Bar 80 and Bar 87
    drums.add_note(55, 80.0, 2.5 * BEAT, 58)  # Soft Splash shimmer
    drums.add_note(84, 80.0, 3.0 * BEAT, 54)  # Bell Tree
    drums.add_note(81, 86.0, 2.5 * BEAT, 46)  # Delicate final Open Triangle

    # ==========================================================================
    # COMPILE ALL TRACKS, TEMPO CURVE, AND MIDI CC EVENTS INTO musicpy.P
    # ==========================================================================
    compiled_tracks = []
    start_times = []
    instruments = []
    channels = []
    track_names = []
    pan_msgs = []
    vol_msgs = []
    other_messages = []

    for t_idx, tb in enumerate(all_tracks):
        ch_obj, st = tb.compile(ensure_anchor_zero=(t_idx == 0))
        compiled_tracks.append(ch_obj)
        start_times.append(st)
        instruments.append(tb.instrument)
        channels.append(tb.channel)
        track_names.append(tb.name)
        pan_msgs.append([mp.pan(tb.pan_val, start_time=0, mode="percentage", channel=tb.channel, track=t_idx)])
        vol_msgs.append([mp.volume(tb.vol_val, start_time=0, mode="percentage", channel=tb.channel, track=t_idx)])

        for (cc_time, ctrl, val) in sorted(tb.ccs, key=lambda x: x[0]):
            other_messages.append(
                mp.event(
                    "control_change",
                    track=t_idx,
                    start_time=cc_time,
                    channel=tb.channel,
                    control=ctrl,
                    value=val,
                )
            )

    # Expressive Tempo Map across all 88 bars (anchored on Track 0 starting at bar 0.0)
    # Calibrated to deliver a natural ~3m 38s (~218s) performance arc!
    tempo_points = [
        # Movement I: Rubato nocturnal prologue (Bars 0–15)
        (0.0, 76), (2.0, 79), (4.0, 80), (7.5, 77),
        (8.0, 81), (12.0, 83), (14.5, 79), (15.5, 74),
        # Movement II: Awakening fusion groove (Bars 16–31)
        (16.0, 104), (24.0, 106), (31.5, 103),
        # Movement III: First symphonic-fusion chorus (Bars 32–47)
        (32.0, 108), (40.0, 110), (46.0, 112),
        # Movement IV: Jazz-fusion solos, unison riff & storm build (Bars 48–63)
        (48.0, 114), (56.0, 115), (60.0, 112), (62.5, 108), (63.5, 102),
        # Movement V: Grand transposed climax in F Major (Bars 64–79)
        (64.0, 106), (72.0, 105), (76.0, 103), (78.5, 97), (79.5, 90),
        # Movement VI: Amber glass reflections coda (Bars 80–87)
        (80.0, 82), (82.0, 78), (84.0, 73), (85.5, 68), (86.5, 62), (87.25, 56),
    ]
    compiled_tracks[0].tempos = [mp.tempo(bpm_val, start_time=t_bar, track=0) for (t_bar, bpm_val) in tempo_points]

    piece = mp.P(
        tracks=compiled_tracks,
        instruments=instruments,
        bpm=76,
        start_times=start_times,
        track_names=track_names,
        channels=channels,
        name="Glass Harbor at Dawn",
        pan=pan_msgs,
        volume=vol_msgs,
        other_messages=other_messages,
    )
    return piece


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    piece = compose_piece()
    mp.write(piece, name=MID_PATH)
    mid = mp.mido.MidiFile(MID_PATH)
    total_notes = sum(1 for tr in mid.tracks for m in tr if m.type == "note_on" and m.velocity > 0)
    print(f"Wrote {MID_PATH}")
    print(f"MIDI tracks: {len(mid.tracks)} | Note count: {total_notes} | MIDI duration: {mid.length:.2f}s")


if __name__ == "__main__":
    main()
