"""
Glass Observatory — An original cinematic neo-classical / melodic orchestral piece
composed with musicpy and post-processed with mido_fix for expressive MIDI dynamics.

Key arc: D minor -> F major -> Bb / Db major (chromatic mediant) -> G major
Form: 100 bars (~3:35-3:45 with expressive rubato & reverb tail)
"""

from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import mido_fix as mido
import musicpy as mp

# Output paths (strictly inside gemini-helium directory)
OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/music/gemini-helium"
MID_PATH = os.path.join(OUT_DIR, "glass_observatory.mid")
MP3_PATH = os.path.join(OUT_DIR, "glass_observatory.mp3")

TICKS_PER_BEAT = 960
BEATS_PER_BAR = 4
TOTAL_BARS = 100

RNG = random.Random(20260401)

# ---------------------------------------------------------------------------
# General MIDI Drum Map (Channel 9)
# ---------------------------------------------------------------------------
KICK = 36
KICK_ALT = 35
SIDESTICK = 37
SNARE = 38
SNARE_RIM = 40
HH_CLOSED = 42
HH_PEDAL = 44
HH_OPEN = 46
TOM_LOW = 43
TOM_LOW_MID = 45
TOM_MID = 47
TOM_HIGH_MID = 48
TOM_HIGH = 50
CRASH_1 = 49
CRASH_2 = 57
RIDE_1 = 51
RIDE_BELL = 53
RIDE_2 = 59
TAMBOURINE = 54
SPLASH = 55
SHAKER = 82

# ---------------------------------------------------------------------------
# Musical Data Structures & Helpers (built on musicpy primitives)
# ---------------------------------------------------------------------------
@dataclass
class RawEvent:
    start_beat: float
    pitch: int
    dur_beat: float
    vel: int


def clamp(val: float, lo: int, hi: int) -> int:
    return max(lo, min(hi, int(round(val))))


def n2d(note_str: str) -> int:
    """Convert a note name like 'C4', 'Bb3', 'F#5' to MIDI degree via musicpy."""
    return int(mp.N(note_str).degree)


def parse_chord_spec(symbol: str) -> Tuple[int, List[int]]:
    """
    Parse a chord symbol with optional slash bass (e.g. 'Cadd9/E', 'Bbmaj7#11', 'D13sus4')
    using musicpy's chord parser. Returns (bass_pc, unique_pitch_classes_in_order).
    """
    if "/" in symbol:
        chord_part, bass_part = symbol.split("/", 1)
        bass_pc = n2d(bass_part + "3") % 12
    else:
        chord_part = symbol
        bass_pc = None

    # Normalize a couple of extended symbols for clean musicpy lookup
    chord_part_clean = chord_part.strip()
    ch = mp.C(chord_part_clean, 3)
    pcs: List[int] = []
    for n in ch.notes:
        pc = int(n.degree) % 12
        if pc not in pcs:
            pcs.append(pc)

    if bass_pc is None:
        bass_pc = pcs[0]
    return bass_pc, pcs


def build_bass_pitch(bass_pc: int, target_low: int = 36, target_high: int = 47) -> int:
    """Place bass pitch class cleanly within [target_low, target_high]."""
    p = target_low + ((bass_pc - target_low) % 12)
    if p > target_high:
        p -= 12
    return p


def build_voicing(
    symbol: str,
    low: int = 48,
    high: int = 72,
    max_notes: int = 5,
    prev_voicing: Optional[List[int]] = None,
    avoid_below_melody_pcs: Optional[Sequence[int]] = None,
) -> Tuple[int, List[int]]:
    """
    Build a lush, voice-led open voicing within [low, high].
    Avoids placing chord tones a harsh m2/m9 below prominent sustained melody notes.
    Returns (bass_pitch, sorted_upper_pitches).
    """
    bass_pc, pcs = parse_chord_spec(symbol)
    bass_pitch = build_bass_pitch(bass_pc, 36, 47)

    # Filter out harsh semitone-below-melody tensions (e.g. E under F, F# under G, B under C)
    if avoid_below_melody_pcs:
        clash_pcs = {(mpc - 1) % 12 for mpc in avoid_below_melody_pcs}
        filtered = [pc for pc in pcs if pc not in clash_pcs or pc == pcs[0]]
        if len(filtered) >= 3:
            pcs = filtered

    # Prioritize color tones (3rd, 7th, 9th/#11, 5th, root) when trimming
    if len(pcs) > max_notes:
        ordered = [pcs[0]] + pcs[1 : max_notes - 1] + [pcs[-1]]
    else:
        ordered = pcs

    # Generate candidate pitches inside [low, high] for each pitch class
    if prev_voicing:
        center = sum(prev_voicing) / len(prev_voicing)
    else:
        center = (low + high) / 2.0

    # First place each pc closest to previous center (or chord span)
    chosen: List[int] = []
    # Spread nicely across [low, high]
    span_targets = [
        low + (high - low) * (i / max(1, len(ordered) - 1)) * 0.85 + (high - low) * 0.075
        for i in range(len(ordered))
    ]
    for i, pc in enumerate(ordered):
        cands = [p for p in range(low, high + 1) if p % 12 == pc]
        if not cands:
            cands = [low + ((pc - low) % 12)]
        # Blend voice-leading closeness with open spacing
        if prev_voicing:
            best = min(
                cands,
                key=lambda p: (
                    min(abs(p - pv) for pv in prev_voicing) * 0.65
                    + abs(p - span_targets[i]) * 0.25
                    + abs(p - center) * 0.10
                ),
            )
        else:
            best = min(cands, key=lambda p: abs(p - span_targets[i]))
        if best in chosen:
            # shift up or down an octave if possible
            alts = [p for p in cands if p not in chosen]
            if alts:
                best = min(alts, key=lambda p: abs(p - span_targets[i]))
        chosen.append(best)

    chosen = sorted(set(chosen))
    # Ensure bottom two voices are at least a minor 3rd apart to prevent mud
    if len(chosen) >= 2 and chosen[1] - chosen[0] < 3 and chosen[0] < 55:
        if chosen[1] + 12 <= high + 2:
            chosen[1] += 12
            chosen.sort()

    return bass_pitch, chosen


def chord_tones_in_range(symbol: str, low: int, high: int) -> List[int]:
    _, pcs = parse_chord_spec(symbol)
    pc_set = set(pcs)
    return [p for p in range(low, high + 1) if p % 12 in pc_set]


def scale_tones_in_range(root_name: str, mode: str, low: int, high: int) -> List[int]:
    sc = mp.scale(root_name, mode)
    pcs = {int(n.degree) % 12 for n in sc.notes}
    return [p for p in range(low, high + 1) if p % 12 in pcs]


def bar_beat(bar: int, beat: float = 0.0) -> float:
    return bar * BEATS_PER_BAR + beat


class TrackBuilder:
    """Collects musical events and converts them cleanly into a musicpy chord/track."""

    def __init__(self, name: str, channel: int, instrument: str, pan: int, vol: int, reverb: int, chorus: int = 0, is_drum: bool = False):
        self.name = name
        self.channel = channel
        self.instrument = instrument
        self.pan = pan
        self.vol = vol
        self.reverb = reverb
        self.chorus = chorus
        self.is_drum = is_drum
        self.events: List[RawEvent] = []
        self.cc_events: List[Tuple[float, int, int]] = []  # (beat, control, value)

    def add(self, start_beat: float, pitch: int, dur_beat: float, vel: int, jitter_ms: float = 0.0, bpm_ref: float = 112.0, vel_jit: int = 0):
        if start_beat < 0:
            start_beat = 0.0
        if jitter_ms > 0.0:
            beat_jit = (RNG.uniform(-jitter_ms, jitter_ms) / 1000.0) * (bpm_ref / 60.0)
            start_beat = max(0.0, start_beat + beat_jit)
        if vel_jit > 0:
            vel += RNG.randint(-vel_jit, vel_jit)
        p_lo, p_hi = (35, 82) if self.is_drum else (21, 108)
        self.events.append(
            RawEvent(
                start_beat=round(start_beat * TICKS_PER_BEAT) / TICKS_PER_BEAT,
                pitch=clamp(pitch, p_lo, p_hi),
                dur_beat=max(1 / 16, dur_beat),
                vel=clamp(vel, 1, 127),
            )
        )

    def add_note_name(self, start_beat: float, note_name: str, dur_beat: float, vel: int, jitter_ms: float = 0.0, vel_jit: int = 0):
        self.add(start_beat, n2d(note_name), dur_beat, vel, jitter_ms=jitter_ms, vel_jit=vel_jit)

    def cc(self, beat: float, control: int, value: int):
        self.cc_events.append((max(0.0, beat), int(control), clamp(value, 0, 127)))

    def cc_ramp(self, start_beat: float, end_beat: float, control: int, v_start: int, v_end: int, steps: int = 8, curve: str = "linear"):
        for i in range(steps + 1):
            t = i / max(1, steps)
            if curve == "ease_in":
                tt = t * t
            elif curve == "ease_out":
                tt = 1.0 - (1.0 - t) * (1.0 - t)
            elif curve == "sine":
                tt = 0.5 - 0.5 * math.cos(math.pi * t)
            else:
                tt = t
            val = v_start + (v_end - v_start) * tt
            self.cc(start_beat + (end_beat - start_beat) * t, control, clamp(val, 0, 127))

    def sustain_bar(self, bar: int, splits: int = 1):
        """Clean acoustic pedal re-catch per bar or half-bar (avoids harmonic mud)."""
        seg = BEATS_PER_BAR / splits
        for s in range(splits):
            b0 = bar_beat(bar, s * seg)
            if b0 > 0.01:
                self.cc(b0 - 0.04, 64, 0)
            self.cc(b0 + 0.03, 64, 118)
        if bar == TOTAL_BARS - 1:
            self.cc(bar_beat(bar, BEATS_PER_BAR + 3.0), 64, 0)

    def resolve_overlaps(self):
        """Prevent same-pitch note overlap from cutting off newly struck notes."""
        by_pitch = {}
        for ev in self.events:
            by_pitch.setdefault(ev.pitch, []).append(ev)
        cleaned: List[RawEvent] = []
        min_gap = 1.0 / 32.0
        for pitch, evs in by_pitch.items():
            evs.sort(key=lambda e: (e.start_beat, -e.vel))
            # Deduplicate identical/near-identical start times (keep louder)
            dedup: List[RawEvent] = []
            for e in evs:
                if dedup and abs(e.start_beat - dedup[-1].start_beat) < (1.0 / 48.0):
                    if e.vel > dedup[-1].vel:
                        dedup[-1] = e
                else:
                    dedup.append(e)
            for i in range(len(dedup) - 1):
                max_dur = dedup[i + 1].start_beat - dedup[i].start_beat - min_gap
                if max_dur < 1.0 / 32.0:
                    dedup[i].dur_beat = max(1.0 / 64.0, dedup[i + 1].start_beat - dedup[i].start_beat - 0.005)
                elif dedup[i].dur_beat > max_dur:
                    dedup[i].dur_beat = max_dur
            cleaned.extend(dedup)
        cleaned.sort(key=lambda e: (e.start_beat, e.pitch))
        self.events = cleaned

    def to_musicpy_chord(self) -> mp.chord:
        self.resolve_overlaps()
        if not self.events:
            raise ValueError(f"Track {self.name} has no events!")
        notes: List[mp.note] = []
        intervals: List[float] = []
        for idx, ev in enumerate(self.events):
            n_obj = mp.degree_to_note(ev.pitch)
            notes.append(
                mp.note(
                    n_obj.name,
                    n_obj.num,
                    duration=ev.dur_beat / 4.0,
                    volume=ev.vel,
                    channel=self.channel,
                )
            )
            if idx < len(self.events) - 1:
                intervals.append((self.events[idx + 1].start_beat - ev.start_beat) / 4.0)
            else:
                intervals.append(0.0)
        return mp.chord(
            notes=notes,
            interval=intervals,
            start_time=self.events[0].start_beat / 4.0,
        )


# ---------------------------------------------------------------------------
# Harmonic Progression Plan (100 bars total)
# Each entry: (chord_symbol,) or (chord_symbol_beat0_2, chord_symbol_beat2_4)
# ---------------------------------------------------------------------------
def build_progression() -> List[List[Tuple[float, float, str]]]:
    """Return list of 100 bars, each bar is a list of (beat_offset, beat_len, chord_symbol)."""
    bars: List[List[Tuple[float, float, str]]] = []

    def add_full(symbols: Sequence[str]):
        for s in symbols:
            if "|" in s:
                parts = [p.strip() for p in s.split("|")]
                seg = BEATS_PER_BAR / len(parts)
                bars.append([(i * seg, seg, p) for i, p in enumerate(parts)])
            else:
                bars.append([(0.0, 4.0, s.strip())])

    # I. Intro (0-7): D minor — "Frost on the Dome"
    add_full([
        "Dm9", "Bbmaj7#11", "Fmaj9", "Csus4|C",
        "Dm9", "Bbmaj7", "Gm9", "Asus4|A",
    ])
    # II. Verse A (8-23): D minor — "Starlight Pulses"
    add_full([
        "Dm9", "Cadd9/E", "Fmaj9", "Bbmaj7",
        "Gm9", "Dm7/F", "Em7b5", "A7sus4|A7",
        "Dm9", "Cadd9/E", "Fmaj9", "Bbmaj7",
        "Gm9", "Dm7/F", "Em7b5", "A7sus4|C/E",
    ])
    # III. Chorus 1 (24-39): F major — "Opening the Aperture"
    add_full([
        "Fmaj9", "Cadd9/E", "Dm9", "Bbmaj7#11",
        "F/A", "Gm9", "Bbmaj7/C", "Cadd9",
        "Fmaj9", "Cadd9/E", "Dm9", "Bbmaj7#11",
        "F/A", "Gm9", "C7sus4", "C7sus4|Dm9",
    ])
    # IV. Interlude (40-47): D Dorian/minor — "Pendulum"
    add_full([
        "Dm9", "G13/D", "Bbmaj7#11", "Asus4|A7",
        "Dm9", "G13/D", "Ebmaj7#11", "A7sus4",
    ])
    # V. Bridge (48-63): Bb -> Db major -> Ascent into G major — "Nebula Drift"
    add_full([
        "Bbmaj9", "F/A", "Gm9", "Ebmaj7#11",
        "Dbmaj9", "Ab/C", "Bbm9", "Gbmaj7#11",
        "Ebmaj9", "F/Eb", "Dm9", "Gm9",
        "Ebmaj7#11", "C7sus4", "D7sus4", "D7/F#",
    ])
    # VI. Climax / Chorus 2 (64-79): G major — "Constellations"
    add_full([
        "Gmaj9", "Dadd9/F#", "Em9", "Cmaj7#11",
        "G/B", "Am9", "Cmaj9", "D13sus4",
        "Gmaj9", "Dadd9/F#", "Em9", "Cmaj7#11",
        "G/B", "Am9", "Am9|G/B", "Cmaj7#11|D7sus4",
    ])
    # VII. Euphoric Tag / Peak (80-87): G major — "Meridian"
    add_full([
        "Em9", "Cmaj7#11", "Gmaj9", "Dadd9/F#",
        "Am9", "G/B", "Cmaj7#11", "D13sus4|D7",
    ])
    # VIII. Outro (88-99): G major — "Dawn Behind Glass"
    add_full([
        "Gmaj9", "Cmaj7#11", "Em9", "Dsus4|D",
        "Gmaj9", "Cmaj7#11", "Am9", "D13sus4",
        "Cmaj9", "Cmaj9", "Gmaj9", "Gmaj9",
    ])

    assert len(bars) == TOTAL_BARS, f"Expected {TOTAL_BARS} bars, got {len(bars)}"
    return bars


# ---------------------------------------------------------------------------
# Melodic Themes (beat_offset, note_name, dur_beat, vel_scale)
# ---------------------------------------------------------------------------
OBSERVATORY_THEME_DM: List[List[Tuple[float, str, float, float]]] = [
    [(0.0, "A4", 1.45, 1.00), (1.5, "C5", 0.48, 0.92), (2.0, "E5", 0.98, 1.08), (3.0, "D5", 0.98, 0.95)],
    [(0.0, "A4", 0.96, 0.92), (1.0, "G4", 0.48, 0.85), (1.5, "F4", 0.48, 0.88), (2.0, "E5", 1.45, 1.12), (3.5, "D5", 0.48, 0.92)],
    [(0.0, "C5", 1.45, 1.04), (1.5, "A4", 0.48, 0.90), (2.0, "G4", 0.96, 0.94), (3.0, "F4", 0.96, 0.86)],
    [(0.0, "G4", 1.45, 0.94), (1.5, "A4", 0.48, 0.90), (2.0, "G4", 0.96, 0.92), (3.0, "E4", 0.96, 0.84)],
    [(0.0, "A4", 1.45, 1.02), (1.5, "C5", 0.48, 0.95), (2.0, "F5", 0.98, 1.14), (3.0, "E5", 0.96, 1.02)],
    [(0.0, "D5", 0.96, 1.02), (1.0, "C5", 0.48, 0.94), (1.5, "A4", 0.48, 0.90), (2.0, "C5", 0.96, 0.98), (3.0, "A4", 0.96, 0.88)],
    [(0.0, "A4", 0.96, 0.96), (1.0, "Bb4", 0.48, 0.98), (1.5, "D5", 0.48, 1.05), (2.0, "C5", 0.96, 0.98), (3.0, "Bb4", 0.96, 0.90)],
    [(0.0, "A4", 1.92, 0.96), (2.0, "G4", 0.48, 0.88), (2.5, "F4", 0.48, 0.86), (3.0, "E4", 0.96, 0.84)],
]

# Radiant G major transformation of the Observatory Theme (+5 semitones, major brightness!)
OBSERVATORY_THEME_G: List[List[Tuple[float, str, float, float]]] = [
    [(0.0, "D5", 1.45, 1.02), (1.5, "F#5", 0.48, 0.96), (2.0, "A5", 0.98, 1.12), (3.0, "G5", 0.96, 1.00)],
    [(0.0, "F#5", 0.96, 1.00), (1.0, "E5", 0.48, 0.92), (1.5, "D5", 0.48, 0.94), (2.0, "A5", 1.45, 1.15), (3.5, "G5", 0.48, 0.96)],
    [(0.0, "E5", 1.45, 1.05), (1.5, "G5", 0.48, 0.96), (2.0, "F#5", 0.96, 1.02), (3.0, "E5", 0.96, 0.92)],
    [(0.0, "F#5", 1.45, 1.00), (1.5, "G5", 0.48, 0.96), (2.0, "F#5", 0.96, 1.00), (3.0, "D5", 0.96, 0.90)],
    [(0.0, "D5", 1.45, 1.04), (1.5, "F#5", 0.48, 0.98), (2.0, "B5", 0.98, 1.18), (3.0, "A5", 0.96, 1.06)],
    [(0.0, "G5", 0.96, 1.04), (1.0, "F#5", 0.48, 0.96), (1.5, "E5", 0.48, 0.94), (2.0, "G5", 0.96, 1.02), (3.0, "E5", 0.96, 0.94)],
    [(0.0, "D5", 0.96, 0.98), (1.0, "E5", 0.48, 1.00), (1.5, "G5", 0.48, 1.08), (2.0, "B5", 0.96, 1.10), (3.0, "G5", 0.96, 0.96)],
    [(0.0, "A5", 1.92, 1.06), (2.0, "G5", 0.48, 0.96), (2.5, "E5", 0.48, 0.94), (3.0, "F#5", 0.96, 0.98)],
]

# Lyrical Flute Theme for Verse A2 (bars 16-23)
VERSE_FLUTE_THEME: List[List[Tuple[float, str, float, float]]] = [
    [(0.5, "F5", 1.40, 0.96), (2.0, "E5", 0.96, 0.94), (3.0, "D5", 0.96, 0.88)],
    [(0.0, "E5", 1.45, 0.98), (1.5, "C5", 0.48, 0.88), (2.0, "G4", 1.85, 0.86)],
    [(0.5, "A4", 0.48, 0.88), (1.0, "C5", 0.48, 0.92), (1.5, "F5", 1.40, 1.04), (3.0, "E5", 0.96, 0.94)],
    [(0.0, "D5", 1.45, 0.98), (1.5, "C5", 0.48, 0.90), (2.0, "A4", 1.85, 0.86)],
    [(0.5, "Bb4", 0.96, 0.94), (1.5, "D5", 0.96, 1.00), (2.5, "F5", 0.96, 1.06), (3.5, "E5", 0.48, 0.92)],
    [(0.0, "D5", 1.45, 0.98), (1.5, "A4", 0.48, 0.88), (2.0, "C5", 0.96, 0.94), (3.0, "A4", 0.96, 0.88)],
    [(0.0, "Bb4", 1.45, 0.96), (1.5, "A4", 0.48, 0.90), (2.0, "G4", 0.96, 0.90), (3.0, "D5", 0.96, 1.00)],
    [(0.0, "D5", 1.45, 0.96), (1.5, "C#5", 0.48, 0.94), (2.0, "E5", 0.96, 1.02), (3.0, "G5", 0.96, 1.08)],
]

# Soaring Chorus 1 Theme (F major, 16 bars: 24-39)
CHORUS_THEME_F: List[List[Tuple[float, str, float, float]]] = [
    # Phrase 1 (24-31)
    [(0.0, "A5", 1.45, 1.06), (1.5, "G5", 0.48, 0.98), (2.0, "F5", 0.96, 1.02), (3.0, "C5", 0.96, 0.92)],
    [(0.0, "G5", 1.45, 1.04), (1.5, "F5", 0.48, 0.96), (2.0, "E5", 0.96, 1.00), (3.0, "D5", 0.96, 0.92)],
    [(0.0, "F5", 0.96, 1.02), (1.0, "E5", 0.48, 0.94), (1.5, "D5", 0.48, 0.92), (2.0, "A4", 0.48, 0.88), (2.5, "C5", 0.48, 0.92), (3.0, "E5", 0.96, 1.02)],
    [(0.0, "F5", 0.96, 1.04), (1.0, "E5", 0.96, 1.02), (2.0, "D5", 0.96, 0.96), (3.0, "C5", 0.96, 0.90)],
    [(0.0, "C5", 0.96, 0.94), (1.0, "F5", 0.96, 1.02), (2.0, "G5", 0.96, 1.06), (3.0, "A5", 0.96, 1.12)],
    [(0.0, "Bb5", 1.45, 1.14), (1.5, "A5", 0.48, 1.04), (2.0, "G5", 0.96, 1.02), (3.0, "F5", 0.96, 0.94)],
    [(0.0, "E5", 0.96, 0.98), (1.0, "D5", 0.96, 0.94), (2.0, "C5", 0.48, 0.90), (2.5, "D5", 0.48, 0.94), (3.0, "F5", 0.96, 1.02)],
    [(0.0, "G5", 1.92, 1.08), (2.0, "E5", 0.96, 0.96), (3.0, "D5", 0.96, 0.92)],
    # Phrase 2 (32-39, soaring peak!)
    [(0.0, "A5", 1.45, 1.08), (1.5, "G5", 0.48, 1.00), (2.0, "F5", 0.96, 1.04), (3.0, "C5", 0.96, 0.94)],
    [(0.0, "G5", 1.45, 1.06), (1.5, "A5", 0.48, 1.08), (2.0, "G5", 0.96, 1.02), (3.0, "E5", 0.96, 0.96)],
    [(0.0, "A5", 0.96, 1.10), (1.0, "G5", 0.48, 1.02), (1.5, "F5", 0.48, 0.98), (2.0, "E5", 0.96, 0.98), (3.0, "D5", 0.96, 0.94)],
    [(0.0, "E5", 1.45, 1.06), (1.5, "F5", 0.48, 1.06), (2.0, "D5", 0.96, 0.98), (3.0, "C5", 0.96, 0.92)],
    [(0.0, "F5", 0.96, 1.02), (1.0, "A5", 0.96, 1.10), (2.0, "C6", 1.45, 1.18), (3.5, "Bb5", 0.48, 1.06)],
    [(0.0, "A5", 0.96, 1.06), (1.0, "Bb5", 0.96, 1.10), (2.0, "G5", 0.96, 1.02), (3.0, "F5", 0.96, 0.96)],
    [(0.0, "G5", 1.45, 1.06), (1.5, "F5", 0.48, 0.98), (2.0, "E5", 0.96, 0.98), (3.0, "D5", 0.96, 0.94)],
    [(0.0, "G5", 1.85, 1.04), (2.0, "F5", 0.96, 0.98), (3.0, "E5", 0.96, 0.92)],
]

# Bridge Solo Cello Theme (bars 48-55: Bb major -> Db major!)
BRIDGE_CELLO_THEME: List[List[Tuple[float, str, float, float]]] = [
    [(0.0, "F3", 1.45, 0.96), (1.5, "A3", 0.48, 0.92), (2.0, "C4", 1.45, 1.08), (3.5, "Bb3", 0.48, 0.96)],
    [(0.0, "A3", 1.45, 1.00), (1.5, "G3", 0.48, 0.92), (2.0, "F3", 1.88, 0.88)],
    [(0.0, "G3", 0.96, 0.94), (1.0, "A3", 0.48, 0.96), (1.5, "Bb3", 0.48, 1.00), (2.0, "D4", 1.45, 1.12), (3.5, "C4", 0.48, 0.98)],
    [(0.0, "A3", 1.45, 1.04), (1.5, "G3", 0.48, 0.94), (2.0, "F3", 0.96, 0.92), (3.0, "G3", 0.96, 0.96)],
    # Magical Db major lift!
    [(0.0, "Ab3", 1.45, 1.04), (1.5, "C4", 0.48, 1.00), (2.0, "Eb4", 1.45, 1.16), (3.5, "Db4", 0.48, 1.02)],
    [(0.0, "C4", 1.45, 1.06), (1.5, "Bb3", 0.48, 0.96), (2.0, "Ab3", 1.88, 0.94)],
    [(0.0, "F3", 0.96, 0.96), (1.0, "Ab3", 0.48, 0.98), (1.5, "C4", 0.48, 1.04), (2.0, "Db4", 0.96, 1.10), (3.0, "F4", 0.96, 1.18)],
    [(0.0, "Eb4", 1.45, 1.12), (1.5, "Db4", 0.48, 1.02), (2.0, "C4", 0.96, 0.98), (3.0, "Bb3", 0.96, 0.94)],
]

# Peak Euphoric Tag melody (bars 80-87, G major)
TAG_THEME_G: List[List[Tuple[float, str, float, float]]] = [
    [(0.0, "B5", 1.45, 1.12), (1.5, "A5", 0.48, 1.04), (2.0, "G5", 0.96, 1.06), (3.0, "F#5", 0.96, 1.02)],
    [(0.0, "G5", 1.45, 1.08), (1.5, "F#5", 0.48, 1.02), (2.0, "E5", 0.96, 1.00), (3.0, "B5", 0.96, 1.14)],
    [(0.0, "D6", 1.45, 1.20), (1.5, "B5", 0.48, 1.08), (2.0, "A5", 0.96, 1.08), (3.0, "G5", 0.96, 1.04)],
    [(0.0, "A5", 1.45, 1.10), (1.5, "G5", 0.48, 1.04), (2.0, "F#5", 0.96, 1.02), (3.0, "D5", 0.96, 0.98)],
    [(0.0, "E5", 0.96, 1.02), (1.0, "G5", 0.96, 1.08), (2.0, "A5", 0.96, 1.12), (3.0, "B5", 0.96, 1.16)],
    [(0.0, "D6", 1.45, 1.20), (1.5, "B5", 0.48, 1.08), (2.0, "G5", 0.96, 1.06), (3.0, "B5", 0.96, 1.12)],
    [(0.0, "C6", 0.96, 1.18), (1.0, "B5", 0.96, 1.12), (2.0, "A5", 0.96, 1.08), (3.0, "G5", 0.96, 1.04)],
    [(0.0, "A5", 1.85, 1.16), (2.0, "F#5", 1.45, 1.10)],  # breath on beat 3.5!
]

# Helper to transpose a theme phrase up by semitones using musicpy note degrees
def transpose_phrase(phrase: List[List[Tuple[float, str, float, float]]], semitones: int) -> List[List[Tuple[float, str, float, float]]]:
    out = []
    for bar_notes in phrase:
        nb = []
        for off, name, dur, vs in bar_notes:
            nn = mp.degree_to_note(n2d(name) + semitones)
            nb.append((off, f"{nn.name}{nn.num}", dur, vs))
        out.append(nb)
    return out


# ---------------------------------------------------------------------------
# Composition Engine
# ---------------------------------------------------------------------------
def compose() -> Tuple[mp.piece, List[TrackBuilder]]:
    prog = build_progression()

    # Create 15 widescreen stereo-sculpted, crystal-clear tracks
    piano = TrackBuilder("Piano", 0, "Acoustic Grand Piano", pan=46, vol=104, reverb=46, chorus=10)
    strings = TrackBuilder("Strings", 1, "String Ensemble 1", pan=84, vol=82, reverb=74, chorus=20)
    cello = TrackBuilder("Cello", 2, "Cello", pan=98, vol=92, reverb=62, chorus=8)
    flute = TrackBuilder("Flute", 3, "Flute", pan=32, vol=100, reverb=68, chorus=10)
    harp = TrackBuilder("Harp", 4, "Orchestral Harp", pan=16, vol=90, reverb=70, chorus=14)
    vibes = TrackBuilder("Vibraphone", 5, "Vibraphone", pan=108, vol=84, reverb=64, chorus=22)
    celesta = TrackBuilder("Celesta", 6, "Celesta", pan=116, vol=94, reverb=76, chorus=16)
    bass = TrackBuilder("Bass", 7, "Electric Bass (finger)", pan=64, vol=104, reverb=16, chorus=0)
    pad = TrackBuilder("WarmPad", 8, "Pad 2 (warm)", pan=64, vol=36, reverb=82, chorus=28)
    drums = TrackBuilder("Drums", 9, "Acoustic Grand Piano", pan=64, vol=106, reverb=34, chorus=0, is_drum=True)
    horn = TrackBuilder("FrenchHorn", 10, "French Horn", pan=96, vol=88, reverb=72, chorus=12)
    violin = TrackBuilder("Violin", 11, "Violin", pan=22, vol=96, reverb=68, chorus=12)
    rhodes = TrackBuilder("EPiano", 12, "Electric Piano 1", pan=102, vol=74, reverb=48, chorus=34)
    timpani = TrackBuilder("Timpani", 13, "Timpani", pan=52, vol=98, reverb=76, chorus=0)
    glock = TrackBuilder("Glockenspiel", 14, "Glockenspiel", pan=112, vol=68, reverb=76, chorus=12)

    tracks = [piano, strings, cello, flute, harp, vibes, celesta, bass, pad, drums, horn, violin, rhodes, timpani, glock]

    # Voice-leading memory
    prev_piano_v: Optional[List[int]] = None
    prev_str_v: Optional[List[int]] = None
    prev_horn_v: Optional[List[int]] = None
    prev_rhodes_v: Optional[List[int]] = None

    # Pre-transpose Chorus theme phrase 1 (+2 semitones) for Climax Chorus 2 in G major!
    chorus_theme_g = transpose_phrase(CHORUS_THEME_F[8:16], 2)

    # Precompute prominent sustained melody pitch classes per bar so chord voicings never place a harsh m2/m9 below them
    bar_melody_pcs: List[List[int]] = [[] for _ in range(TOTAL_BARS)]
    def _record_pcs(b: int, phrase_bar: List[Tuple[float, str, float, float]]):
        bar_melody_pcs[b] = list({n2d(nm) % 12 for _, nm, dur, _ in phrase_bar if dur >= 0.75})

    for b in range(8):
        _record_pcs(b, OBSERVATORY_THEME_DM[b])
    for b in range(16, 24):
        _record_pcs(b, VERSE_FLUTE_THEME[b - 16])
    for b in range(24, 40):
        _record_pcs(b, CHORUS_THEME_F[b - 24])
    for b in range(48, 56):
        _record_pcs(b, BRIDGE_CELLO_THEME[b - 48])
    for b in range(64, 72):
        _record_pcs(b, OBSERVATORY_THEME_G[b - 64])
    for b in range(72, 80):
        _record_pcs(b, chorus_theme_g[b - 72])
    for b in range(80, 88):
        _record_pcs(b, TAG_THEME_G[b - 80])
    for b in range(88, 96):
        _record_pcs(b, OBSERVATORY_THEME_G[b - 88])

    # Helper for harp upward glissando / roll
    def harp_sweep(bar: int, beat: float, symbol: str, low: int, high: int, dur_span: float, vel_start: int, vel_end: int, note_dur: float = 2.6, max_notes: int = 8):
        tones = chord_tones_in_range(symbol, low, high)
        if len(tones) > max_notes:
            step = max(1, len(tones) // max_notes)
            tones = tones[::step][:max_notes]
        if not tones:
            return
        for i, p in enumerate(tones):
            t = i / max(1, len(tones) - 1) if len(tones) > 1 else 0.0
            v = int(vel_start + (vel_end - vel_start) * t)
            harp.add(bar_beat(bar, beat + t * dur_span), p, note_dur, v, jitter_ms=6, vel_jit=3)

    # Helper for clean piano arpeggio patterns
    def piano_arp_16(bar: int, b_off: float, b_len: float, bass_p: int, voicing: List[int], base_vel: int, pattern: Sequence[int]):
        tones = [bass_p + 12 if bass_p < 43 else bass_p] + [p for p in voicing if p >= 50]
        if len(tones) < 4:
            tones = tones + [tones[-1] + 12]
        n_steps = int(round(b_len * 4))  # 16th notes
        for i in range(n_steps):
            idx = pattern[i % len(pattern)] % len(tones)
            p = tones[idx]
            accent = 10 if i % 4 == 0 else (4 if i % 2 == 0 else -5)
            dur = 0.72 if i % 4 == 0 else 0.45
            piano.add(bar_beat(bar, b_off + i * 0.25), p, dur, base_vel + accent, jitter_ms=7, vel_jit=4)

    def piano_arp_8(bar: int, b_off: float, b_len: float, bass_p: int, voicing: List[int], base_vel: int, pattern: Sequence[int]):
        tones = [bass_p + 12 if bass_p < 42 else bass_p] + [p for p in voicing if p >= 48]
        if len(tones) < 4:
            tones = tones + [tones[-1] + 12]
        n_steps = int(round(b_len * 2))  # 8th notes
        for i in range(n_steps):
            idx = pattern[i % len(pattern)] % len(tones)
            p = tones[idx]
            accent = 9 if i % 4 == 0 else (3 if i % 2 == 0 else -4)
            piano.add(bar_beat(bar, b_off + i * 0.5), p, 1.35, base_vel + accent, jitter_ms=10, vel_jit=4)

    # Helper to play a melodic phrase bar
    def emit_melody(tb: TrackBuilder, bar: int, notes: List[Tuple[float, str, float, float]], base_vel: int, octave_shift: int = 0, jitter_ms: float = 9, double_oct_down_vel: Optional[int] = None):
        for off, nname, dur, vs in notes:
            p = n2d(nname) + 12 * octave_shift
            v = clamp(base_vel * vs, 18, 120)
            tb.add(bar_beat(bar, off), p, dur, v, jitter_ms=jitter_ms, vel_jit=3)
            if double_oct_down_vel is not None:
                tb.add(bar_beat(bar, off), p - 12, dur, clamp(double_oct_down_vel * vs, 16, 110), jitter_ms=jitter_ms + 2, vel_jit=3)

    # -----------------------------------------------------------------------
    # Loop over all 100 bars and sculpt each section with distinct craft
    # -----------------------------------------------------------------------
    for bar in range(TOTAL_BARS):
        segs = prog[bar]
        bar_avoid = bar_melody_pcs[bar]
        piano.sustain_bar(bar, splits=len(segs))
        vibes.sustain_bar(bar, splits=1)

        # ---- SECTION I: INTRO (0-7) "Frost on the Dome" ----
        if 0 <= bar <= 7:
            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 48, 69, 4, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, sv = build_voicing(sym, 55, 76, 4, prev_str_v, bar_avoid)
                prev_str_v = sv

                # Intimate broken left-hand piano arpeggio
                arp_vel = 42 + int(bar * 2.2)
                piano.add(bar_beat(bar, b_off), bp, b_len - 0.1, arp_vel + 4, jitter_ms=11, vel_jit=3)
                piano_arp_8(bar, b_off, b_len, bp, pv, arp_vel - 2, [0, 1, 2, 3, 2, 1, 3, 2])

                # Pad whisper fades in gently from bar 0
                if seg_i == 0:
                    for p in sv[:3]:
                        pad.add(bar_beat(bar, 0.0), p, 3.9, 34 + bar * 2)
                # Cello low resonant pedal swells softly from bar 2
                if bar >= 2:
                    cello.add(bar_beat(bar, b_off), bp + (12 if bp < 40 else 0), b_len - 0.05, 42 + bar * 3)

            # Observatory Theme solo on Piano!
            emit_melody(piano, bar, OBSERVATORY_THEME_DM[bar], base_vel=64 + bar * 2, jitter_ms=12)

            # Delicate celesta glints on key phrase beats
            if bar in (0, 2, 4, 6, 7):
                top_note = OBSERVATORY_THEME_DM[bar][2 if len(OBSERVATORY_THEME_DM[bar]) > 2 else 0][1]
                celesta.add(bar_beat(bar, 2.0), n2d(top_note) + 12, 2.0, 44 + bar, jitter_ms=8, vel_jit=3)
                if bar in (4, 6):
                    celesta.add(bar_beat(bar, 3.5), n2d(OBSERVATORY_THEME_DM[bar][-1][1]) + 12, 1.5, 38, jitter_ms=8)

            # Soft harp upward glint on bars 4 & 7
            if bar == 4:
                harp_sweep(bar, 0.0, segs[0][2], 60, 81, 0.35, 36, 48, note_dur=3.0, max_notes=6)
            if bar == 7:
                harp_sweep(bar, 2.0, segs[-1][2], 57, 79, 0.45, 38, 54, note_dur=2.5, max_notes=7)

        # ---- SECTION II: VERSE A (8-23) "Starlight Pulses" ----
        elif 8 <= bar <= 23:
            v_rel = bar - 8
            is_a2 = bar >= 16
            energy = 0.0 if not is_a2 else (bar - 16) / 7.0

            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 48, 70, 5, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, sv = build_voicing(sym, 55, 76, 4, prev_str_v, bar_avoid)
                prev_str_v = sv
                _, rv = build_voicing(sym, 52, 72, 4, prev_rhodes_v, bar_avoid)
                prev_rhodes_v = rv

                # Crisp hypnotic piano 8th-note ostinato
                p_vel = 58 if not is_a2 else int(62 + energy * 10)
                piano.add(bar_beat(bar, b_off), bp, b_len - 0.1, p_vel + 6, jitter_ms=8, vel_jit=3)
                piano_arp_8(bar, b_off, b_len, bp, pv, p_vel, [0, 2, 1, 3, 2, 4 % len(pv), 1, 3])

                # Electric Piano (Rhodes) warm off-beat shimmer
                for p in rv[:3]:
                    rhodes.add(bar_beat(bar, b_off + 0.0), p, b_len - 0.1, 44 + (8 if is_a2 else 0), jitter_ms=9, vel_jit=3)
                    if b_len >= 4.0:
                        rhodes.add(bar_beat(bar, b_off + 2.5), p + 12 if p < 62 else p, 1.3, 36 + (6 if is_a2 else 0), jitter_ms=10)

                # Harp interlocking delicate plucks
                htones = chord_tones_in_range(sym, 57, 79)
                if htones:
                    for step_i, bo in enumerate([0.5, 1.5, 2.5, 3.0, 3.5]):
                        if b_off <= bo < b_off + b_len:
                            hp = htones[(step_i * 2 + bar) % len(htones)]
                            harp.add(bar_beat(bar, bo), hp, 1.3, 42 + (8 if is_a2 else 0), jitter_ms=9, vel_jit=4)

                # Warm Pad & Cello pulse
                for p in sv[:3]:
                    pad.add(bar_beat(bar, b_off), p, b_len - 0.05, 40 + (10 if is_a2 else 0))
                if not is_a2:
                    cello.add(bar_beat(bar, b_off), bp + 12 if bp < 41 else bp, b_len - 0.08, 52 + (v_rel % 4) * 2)
                else:
                    # Cello plays gentle breathing half-notes in A2
                    cello.add(bar_beat(bar, b_off), bp + 12 if bp < 41 else bp, b_len * 0.5 - 0.06, 60 + int(energy * 12))
                    if b_len >= 4.0:
                        cello.add(bar_beat(bar, b_off + 2.0), sv[0], 1.9, 54 + int(energy * 12))

                # Bass enters warm on bar 12 (soft) -> fuller Groove on bar 16!
                if 12 <= bar <= 15:
                    bass.add(bar_beat(bar, b_off), bp, b_len * 0.72, 62, jitter_ms=6, vel_jit=3)
                elif is_a2:
                    bass.add(bar_beat(bar, b_off), bp, 1.35, 76 + int(energy * 10), jitter_ms=5, vel_jit=3)
                    if b_len >= 4.0:
                        bass.add(bar_beat(bar, b_off + 1.5), bp, 0.42, 64, jitter_ms=6)
                        bass.add(bar_beat(bar, b_off + 2.0), bp + 7 if bp + 7 <= 52 else bp, 0.9, 72 + int(energy * 8), jitter_ms=5)
                        # Passing pickup into next chord
                        next_bp = build_bass_pitch(parse_chord_spec(prog[bar + 1][0][2])[0], 36, 47) if bar < TOTAL_BARS - 1 else bp
                        pick_p = bp + 2 if next_bp > bp else bp - 1
                        bass.add(bar_beat(bar, b_off + 3.5), pick_p, 0.45, 68, jitter_ms=5)

                # Soft strings enter from bar 18 to sweep into Chorus 1
                if bar >= 18:
                    st_vel = 40 + (bar - 18) * 7
                    for p in sv:
                        strings.add(bar_beat(bar, b_off), p, b_len - 0.04, st_vel)

            # Melody in Verse A1: Vibraphone plays spare echoes of motif
            if not is_a2:
                m_bar = OBSERVATORY_THEME_DM[v_rel]
                emit_melody(vibes, bar, m_bar[:2], base_vel=56, jitter_ms=10)
                if bar % 2 == 1:
                    celesta.add(bar_beat(bar, 2.5), n2d(m_bar[-1][1]) + 12, 1.8, 42, jitter_ms=9)
            else:
                # Verse A2: Lyrical Flute Theme A!
                emit_melody(flute, bar, VERSE_FLUTE_THEME[bar - 16], base_vel=78 + int(energy * 10), jitter_ms=10)
                # Subtle vibraphone twinkle on bar 2/4
                if bar % 2 == 0:
                    vtones = chord_tones_in_range(segs[0][2], 64, 79)
                    if vtones:
                        vibes.add(bar_beat(bar, 2.0), vtones[-1], 1.8, 48, jitter_ms=9)

            # Verse Drums: soft intimate kick + sidestick + shaker -> growing groove in A2
            if bar >= 10:
                kick_v = 56 if not is_a2 else int(70 + energy * 14)
                drums.add(bar_beat(bar, 0.0), KICK, 0.25, kick_v, jitter_ms=4, vel_jit=3)
                if is_a2 or bar >= 12:
                    drums.add(bar_beat(bar, 2.0), KICK, 0.25, kick_v - 10, jitter_ms=5, vel_jit=3)
                if is_a2:
                    drums.add(bar_beat(bar, 2.5), KICK, 0.2, kick_v - 18, jitter_ms=6, vel_jit=3)
                # Sidestick on 2 & 4 (bars 10-21), transition to soft snare on 22-23
                stick_p = SIDESTICK if bar < 22 else SNARE
                stick_v = 48 if not is_a2 else (64 if bar < 22 else 74)
                drums.add(bar_beat(bar, 1.0), stick_p, 0.2, stick_v, jitter_ms=5, vel_jit=3)
                drums.add(bar_beat(bar, 3.0), stick_p, 0.2, stick_v + 4, jitter_ms=5, vel_jit=3)
                # Shaker 16ths in Verse A2
                if is_a2:
                    for s16 in range(8):
                        sh_v = 32 if s16 % 2 == 0 else 20
                        drums.add(bar_beat(bar, s16 * 0.5), SHAKER, 0.12, sh_v + int(energy * 10), jitter_ms=6, vel_jit=3)
                        if bar >= 18:
                            drums.add(bar_beat(bar, s16 * 0.5), HH_CLOSED, 0.12, (42 if s16 % 2 == 0 else 28) + int(energy * 8), jitter_ms=5, vel_jit=3)
                # Lift fill on bar 23 leading into Chorus 1!
                if bar == 23:
                    for f_i, (bt, dp, dv) in enumerate([
                        (2.5, TOM_HIGH, 70), (3.0, TOM_MID, 76), (3.25, SNARE, 74),
                        (3.5, TOM_LOW_MID, 82), (3.75, SNARE, 88),
                    ]):
                        drums.add(bar_beat(bar, bt), dp, 0.2, dv, jitter_ms=4)
                    harp_sweep(bar, 2.5, segs[-1][2], 53, 81, 0.55, 48, 72, note_dur=2.5, max_notes=9)

        # ---- SECTION III: CHORUS 1 (24-39) F major — "Opening the Aperture" ----
        elif 24 <= bar <= 39:
            c_idx = bar - 24
            second_half = c_idx >= 8
            energy = 0.65 if not second_half else 0.90

            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 48, 72, 5, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, sv = build_voicing(sym, 53, 77, 5, prev_str_v, bar_avoid)
                prev_str_v = sv
                _, hv = build_voicing(sym, 50, 67, 3, prev_horn_v, bar_avoid)
                prev_horn_v = hv

                # Driving shimmering piano pattern (8ths + rhythmic chord accents)
                piano.add(bar_beat(bar, b_off), bp, b_len - 0.08, 78 + (6 if second_half else 0), jitter_ms=6, vel_jit=3)
                piano.add(bar_beat(bar, b_off), bp + 12 if bp < 43 else bp, 0.9, 68, jitter_ms=6)
                piano_arp_16(bar, b_off, b_len, bp, pv, 64 + (6 if second_half else 0), [0, 2, 1, 3, 2, 4 % len(pv), 3, 1])

                # Lush wide Strings Ensemble bed
                for p in sv:
                    strings.add(bar_beat(bar, b_off), p, b_len - 0.04, 68 + (8 if second_half else 0))

                # French Horn warm heroic harmonic pad + counter-swell
                for p in hv[:2]:
                    horn.add(bar_beat(bar, b_off), p, b_len - 0.08, 62 + (10 if second_half else 0))

                # Pad glue
                for p in sv[:3]:
                    pad.add(bar_beat(bar, b_off), p, b_len - 0.04, 52 + (6 if second_half else 0))

                # Cello rich driving melodic anchor
                cello.add(bar_beat(bar, b_off), bp + 12 if bp < 40 else bp, b_len * 0.5 - 0.05, 72 + (6 if second_half else 0))
                if b_len >= 4.0:
                    cello.add(bar_beat(bar, b_off + 2.0), sv[0], 1.9, 68 + (6 if second_half else 0))

                # Melodic punchy fingered Bass
                bass.add(bar_beat(bar, b_off), bp, 0.9, 86 + (6 if second_half else 0), jitter_ms=4, vel_jit=3)
                if b_len >= 4.0:
                    bass.add(bar_beat(bar, b_off + 1.0), bp, 0.42, 70, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 1.5), bp + 12 if bp < 41 else bp, 0.45, 76, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 2.0), bp + 7 if bp + 7 <= 53 else bp, 0.9, 80, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 3.0), bp, 0.42, 74, jitter_ms=5)
                    next_bp = build_bass_pitch(parse_chord_spec(prog[bar + 1][0][2])[0], 36, 47) if bar < TOTAL_BARS - 1 else bp
                    pick_p = bp + 2 if next_bp > bp else bp - 1
                    bass.add(bar_beat(bar, b_off + 3.5), pick_p, 0.45, 78, jitter_ms=5)
                else:
                    bass.add(bar_beat(bar, b_off + 1.0), bp, 0.85, 78, jitter_ms=5)

            # Main Chorus 1 Melody: Violin + high Strings lead!
            mel = CHORUS_THEME_F[c_idx]
            emit_melody(violin, bar, mel, base_vel=86 + (8 if second_half else 0), jitter_ms=8)
            emit_melody(strings, bar, mel, base_vel=64 + (8 if second_half else 0), octave_shift=-1 if second_half else 0, jitter_ms=8)
            # Flute airy harmony / echoes in second half of Chorus 1
            if second_half:
                emit_melody(flute, bar, mel, base_vel=72, jitter_ms=9)
            elif c_idx % 2 == 1:
                flute.add(bar_beat(bar, 2.0), n2d(mel[-1][1]), 1.6, 66, jitter_ms=9)

            # Harp sweeping sparkle on phrase boundaries
            if c_idx in (0, 4, 8, 12):
                harp_sweep(bar, 0.0, segs[0][2], 53, 84, 0.36, 50, 74, note_dur=2.8, max_notes=9)

            # Celesta + Glockenspiel starlight glints in second half
            if second_half and c_idx % 2 == 0:
                celesta.add(bar_beat(bar, 0.0), n2d(mel[0][1]) + 12, 1.8, 66, jitter_ms=7)
                glock.add(bar_beat(bar, 0.0), n2d(mel[0][1]) + 12, 1.4, 54, jitter_ms=6)
                if len(mel) > 2:
                    celesta.add(bar_beat(bar, 2.0), n2d(mel[2][1]) + 12, 1.6, 62, jitter_ms=7)
                    glock.add(bar_beat(bar, 2.0), n2d(mel[2][1]) + 12, 1.3, 50, jitter_ms=6)

            # Chorus 1 Drums: full modern pop-orchestral pulse!
            if c_idx in (0, 8):
                drums.add(bar_beat(bar, 0.0), CRASH_1 if c_idx == 0 else CRASH_2, 1.5, 86 + (6 if second_half else 0), jitter_ms=3)
            for bt, dv in [(0.0, 90), (1.5, 62), (2.0, 82), (2.75, 58)]:
                drums.add(bar_beat(bar, bt), KICK, 0.25, dv + (4 if second_half else 0), jitter_ms=4, vel_jit=3)
            drums.add(bar_beat(bar, 1.0), SNARE, 0.2, 86 + (4 if second_half else 0), jitter_ms=4, vel_jit=3)
            drums.add(bar_beat(bar, 3.0), SNARE, 0.2, 90 + (4 if second_half else 0), jitter_ms=4, vel_jit=3)
            # Subtle snare ghost notes
            drums.add(bar_beat(bar, 1.75), SNARE, 0.12, 30, jitter_ms=6, vel_jit=4)
            drums.add(bar_beat(bar, 3.75), SNARE, 0.12, 34, jitter_ms=6, vel_jit=4)
            # Dynamic hi-hat 8ths + open hat lift on 3.5 every 4th bar
            for h_i in range(8):
                bt = h_i * 0.5
                is_open = (h_i == 7 and c_idx % 4 == 3)
                hp = HH_OPEN if is_open else HH_CLOSED
                hv_v = (58 if h_i % 2 == 0 else 40) + (8 if second_half else 0)
                if is_open:
                    hv_v = 68
                drums.add(bar_beat(bar, bt), hp, 0.4 if is_open else 0.15, hv_v, jitter_ms=5, vel_jit=3)
                if second_half and h_i % 2 == 1:
                    drums.add(bar_beat(bar, bt), TAMBOURINE, 0.18, 42, jitter_ms=6, vel_jit=3)
            if c_idx == 7:
                drums.add(bar_beat(bar, 3.25), TOM_HIGH, 0.18, 72)
                drums.add(bar_beat(bar, 3.5), TOM_MID, 0.18, 78)
                drums.add(bar_beat(bar, 3.75), TOM_LOW, 0.2, 84)
            elif c_idx == 15:
                drums.add(bar_beat(bar, 2.5), TOM_MID, 0.18, 74)
                drums.add(bar_beat(bar, 3.0), TOM_LOW, 0.2, 80)
                drums.add(bar_beat(bar, 3.5), SNARE, 0.18, 76)
                drums.add(bar_beat(bar, 3.75), SNARE, 0.18, 86)

            # Soft timpani punctuation on big landings
            if c_idx in (0, 8):
                timpani.add(bar_beat(bar, 0.0), n2d("F2"), 2.0, 76 + (8 if c_idx == 8 else 0))

        # ---- SECTION IV: INTERLUDE (40-47) D Dorian/minor — "Pendulum" ----
        elif 40 <= bar <= 47:
            i_rel = bar - 40
            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 50, 72, 4, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, rv = build_voicing(sym, 52, 74, 4, prev_rhodes_v, bar_avoid)
                prev_rhodes_v = rv

                # Crisp staccato-feeling Rhodes & Piano rhythmic hits (syncopated!)
                for sync_bt, sync_v in [(0.0, 68), (0.75, 56), (1.5, 62), (2.5, 66), (3.25, 58)]:
                    if b_off <= sync_bt < b_off + b_len:
                        for p in rv[:3]:
                            rhodes.add(bar_beat(bar, sync_bt), p, 0.42, sync_v, jitter_ms=6, vel_jit=3)
                piano.add(bar_beat(bar, b_off), bp, 0.75, 66, jitter_ms=6)
                piano_arp_8(bar, b_off, b_len, bp, pv, 58, [0, 3, 1, 2, 0, 2, 3, 1])

                # Playful interlocking Vibraphone polyrhythm (3-over-4 accent feel!)
                vtones = chord_tones_in_range(sym, 62, 84)
                if vtones:
                    for s8 in range(int(b_len * 2)):
                        accent = 12 if (s8 % 3 == 0) else -4
                        vp = vtones[(s8 * 2 + i_rel) % len(vtones)]
                        vibes.add(bar_beat(bar, b_off + s8 * 0.5), vp, 0.85, 62 + accent, jitter_ms=7, vel_jit=4)

                # Bouncy syncopated Bass
                bass.add(bar_beat(bar, b_off), bp, 0.65, 82, jitter_ms=4)
                if b_len >= 4.0:
                    bass.add(bar_beat(bar, b_off + 0.75), bp + 7 if bp + 7 <= 52 else bp, 0.35, 70, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 1.5), bp + 10 if bp + 10 <= 53 else bp + 5, 0.42, 74, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 2.5), bp, 0.65, 80, jitter_ms=4)
                    bass.add(bar_beat(bar, b_off + 3.5), bp + 5 if bp + 5 <= 50 else bp, 0.42, 72, jitter_ms=5)

            # Call & Response between Flute (even bars) and French Horn (odd bars)!
            if i_rel % 2 == 0:
                calls = [
                    [(0.0, "A5", 0.48, 1.0), (0.5, "G5", 0.48, 0.92), (1.0, "F5", 0.92, 1.04), (2.5, "E5", 0.48, 0.92), (3.0, "D5", 0.85, 0.96)],
                    [(0.0, "D5", 0.48, 0.96), (0.5, "F5", 0.48, 1.0), (1.0, "A5", 0.92, 1.1), (2.0, "G5", 0.92, 1.0), (3.0, "F5", 0.85, 0.94)],
                    [(0.0, "F5", 0.48, 1.0), (0.5, "A5", 0.48, 1.04), (1.0, "B5", 0.92, 1.12), (2.5, "A5", 0.48, 0.98), (3.0, "G5", 0.85, 0.96)],
                    [(0.0, "G5", 0.48, 1.02), (0.5, "F5", 0.48, 0.96), (1.0, "E5", 0.92, 1.0), (2.0, "D5", 0.92, 0.94), (3.0, "Bb4", 0.85, 0.92)],
                ]
                emit_melody(flute, bar, calls[i_rel // 2], base_vel=82, jitter_ms=7)
            else:
                answers = [
                    [(0.5, "B4", 0.48, 0.96), (1.0, "A4", 0.48, 0.92), (1.5, "G4", 0.92, 1.0), (3.0, "E4", 0.85, 0.9)],
                    [(0.5, "E4", 0.48, 0.92), (1.0, "G4", 0.48, 0.96), (1.5, "A4", 0.92, 1.04), (3.0, "C#5", 0.85, 1.0)],
                    [(0.5, "D5", 0.48, 1.02), (1.0, "B4", 0.48, 0.96), (1.5, "A4", 0.92, 1.0), (3.0, "G4", 0.85, 0.9)],
                    [(0.0, "A4", 1.85, 0.96), (2.0, "G4", 0.92, 0.88), (3.0, "F4", 0.9, 0.82)],
                ]
                emit_melody(horn, bar, answers[i_rel // 2], base_vel=78, jitter_ms=8)

            # Funky, crisp ghost-note groove!
            drums.add(bar_beat(bar, 0.0), KICK, 0.25, 82, jitter_ms=4)
            drums.add(bar_beat(bar, 1.5), KICK, 0.2, 68, jitter_ms=5)
            drums.add(bar_beat(bar, 2.5), KICK, 0.2, 76, jitter_ms=5)
            drums.add(bar_beat(bar, 1.0), SIDESTICK if i_rel < 4 else SNARE, 0.18, 72, jitter_ms=4)
            drums.add(bar_beat(bar, 3.0), SNARE, 0.18, 78, jitter_ms=4)
            for gbt in [0.75, 1.75, 2.25, 3.75]:
                drums.add(bar_beat(bar, gbt), SNARE, 0.1, 28, jitter_ms=6, vel_jit=4)
            for s16 in range(16):
                bt = s16 * 0.25
                if s16 % 2 == 0 or s16 in (5, 13):
                    hv = 50 if s16 % 4 == 0 else (34 if s16 % 2 == 0 else 24)
                    drums.add(bar_beat(bar, bt), HH_CLOSED, 0.12, hv, jitter_ms=5, vel_jit=3)
            if i_rel == 7:
                # Smooth fade out to drop into the hushed Bridge!
                drums.add(bar_beat(bar, 3.0), HH_OPEN, 0.6, 52)
                harp_sweep(bar, 2.0, segs[0][2], 50, 74, 0.65, 50, 32, note_dur=2.8, max_notes=7)

        # ---- SECTION V: BRIDGE (48-63) Bb -> Db major -> Ascent — "Nebula Drift" ----
        elif 48 <= bar <= 63:
            b_rel = bar - 48
            is_build = b_rel >= 8
            build_t = (b_rel - 8) / 7.0 if is_build else 0.0

            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 48, 70, 5, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, sv = build_voicing(sym, 53, 76 + int(build_t * 6), 5, prev_str_v, bar_avoid)
                prev_str_v = sv
                _, hv = build_voicing(sym, 48, 67, 3, prev_horn_v, bar_avoid)
                prev_horn_v = hv

                if not is_build:
                    # Hushed dreamy sparse chords on piano
                    piano.add(bar_beat(bar, b_off), bp, b_len - 0.1, 48, jitter_ms=13)
                    for i, p in enumerate(pv[:4]):
                        piano.add(bar_beat(bar, b_off + 0.08 * i), p, b_len - 0.15, 44 + i * 2, jitter_ms=12, vel_jit=3)
                    # Deep starlight Pad
                    for p in sv[:3]:
                        pad.add(bar_beat(bar, b_off), p, b_len - 0.04, 42 + (6 if b_rel >= 4 else 0))
                    # Delicate Strings sigh in Db major section (52-55)
                    if b_rel >= 4:
                        for p in sv:
                            strings.add(bar_beat(bar, b_off), p, b_len - 0.04, 48 + (b_rel - 4) * 3)
                        # Ethereal Celesta, Glockenspiel & Harp starlight in Db major!
                        ctones = chord_tones_in_range(sym, 68, 92)
                        if ctones:
                            for idx, bt in enumerate([0.5, 2.0, 3.0]):
                                celesta.add(bar_beat(bar, bt), ctones[(idx * 2 + b_rel) % len(ctones)], 2.2, 58 + b_rel, jitter_ms=10)
                            glock.add(bar_beat(bar, 1.5), ctones[-1], 2.0, 44, jitter_ms=9)
                        harp_sweep(bar, 0.0, sym, 53, 80, 0.45, 42, 62, note_dur=3.2, max_notes=7)
                    else:
                        harp_sweep(bar, 0.0, sym, 50, 74, 0.50, 34, 46, note_dur=3.2, max_notes=6)
                else:
                    # THE ASCENT (bars 56-63): relentless emotional crescendo into G major!
                    p_vel = int(56 + build_t * 36)
                    piano.add(bar_beat(bar, b_off), bp, b_len - 0.05, p_vel + 8, jitter_ms=6)
                    piano_arp_16(bar, b_off, b_len, bp, pv, p_vel, [0, 1, 2, 3, 2, 4 % len(pv), 3, 2])
                    # Swelling Strings + Violin rising octave line
                    s_vel = int(50 + build_t * 48)
                    for p in sv:
                        strings.add(bar_beat(bar, b_off), p, b_len - 0.04, s_vel)
                    if b_rel >= 10:
                        violin.add(bar_beat(bar, b_off), sv[-1] + (12 if b_rel >= 13 else 0), b_len - 0.04, s_vel + 6)
                    # Noble French Horn swells
                    if b_rel >= 10:
                        for p in hv[:2]:
                            horn.add(bar_beat(bar, b_off), p, b_len - 0.05, int(52 + build_t * 42))
                    # Cello drives warm ascending pulse
                    cello.add(bar_beat(bar, b_off), bp + 12 if bp < 41 else bp, b_len - 0.06, int(58 + build_t * 36))
                    # Bass enters driving 8ths on bar 58 -> huge octave push on 63!
                    if b_rel >= 10:
                        for e8 in range(8):
                            bass.add(bar_beat(bar, e8 * 0.5), bp, 0.42, int(62 + build_t * 32 + (6 if e8 % 2 == 0 else -4)), jitter_ms=5)
                    # Pad swells wide
                    for p in sv[:3]:
                        pad.add(bar_beat(bar, b_off), p, b_len - 0.04, int(44 + build_t * 28))

            # Solo weeping Cello melody in bars 48-55!
            if not is_build:
                emit_melody(cello, bar, BRIDGE_CELLO_THEME[b_rel], base_vel=82 + (6 if b_rel >= 4 else 0), jitter_ms=14)
                # Subtle flute echo in bars 52-55 (Db major wonder)
                if b_rel >= 4:
                    top_n = BRIDGE_CELLO_THEME[b_rel][2][1] if len(BRIDGE_CELLO_THEME[b_rel]) > 2 else BRIDGE_CELLO_THEME[b_rel][0][1]
                    flute.add(bar_beat(bar, 2.0), n2d(top_n) + 12, 1.9, 54 + (b_rel - 4) * 5, jitter_ms=10)
            else:
                # Build drums: deep heartbeat toms -> massive 16th-note snare/timpani crescendo on bars 62-63!
                if b_rel in (8, 9, 10, 11):
                    drums.add(bar_beat(bar, 0.0), TOM_LOW, 0.4, int(54 + build_t * 38))
                    drums.add(bar_beat(bar, 2.0), TOM_LOW, 0.4, int(50 + build_t * 38))
                    if b_rel >= 10:
                        drums.add(bar_beat(bar, 1.0), TOM_MID, 0.3, int(48 + build_t * 36))
                        drums.add(bar_beat(bar, 3.0), TOM_MID, 0.3, int(52 + build_t * 38))
                elif b_rel == 12:
                    for q in range(4):
                        drums.add(bar_beat(bar, q), KICK, 0.3, 68 + q * 4)
                        drums.add(bar_beat(bar, q), TOM_LOW, 0.3, 66 + q * 4)
                elif b_rel == 13:
                    for e8 in range(8):
                        drums.add(bar_beat(bar, e8 * 0.5), KICK if e8 % 2 == 0 else TOM_LOW, 0.25, 68 + e8 * 3)
                        drums.add(bar_beat(bar, e8 * 0.5), SNARE, 0.18, 42 + e8 * 5)
                elif b_rel == 14:
                    for s16 in range(16):
                        drums.add(bar_beat(bar, s16 * 0.25), SNARE, 0.14, 48 + s16 * 3, jitter_ms=3)
                        if s16 % 4 == 0:
                            drums.add(bar_beat(bar, s16 * 0.25), KICK, 0.25, 86)
                            timpani.add(bar_beat(bar, s16 * 0.25), n2d("D2"), 0.8, 66 + s16 * 2)
                elif b_rel == 15:
                    # Dramatic crescendo roll + upward harp launch directly into G major!
                    for s16 in range(14):
                        drums.add(bar_beat(bar, s16 * 0.25), SNARE, 0.14, 66 + s16 * 3, jitter_ms=3)
                        if s16 % 2 == 0:
                            timpani.add(bar_beat(bar, s16 * 0.25), n2d("D2"), 0.45, 68 + s16 * 3)
                    drums.add(bar_beat(bar, 3.5), TOM_MID, 0.2, 102)
                    drums.add(bar_beat(bar, 3.75), TOM_LOW, 0.2, 108)
                    harp_sweep(bar, 2.0, "D7/F#", 45, 86, 1.4, 54, 96, note_dur=2.5, max_notes=12)

        # ---- SECTION VI: CLIMAX / CHORUS 2 (64-79) G MAJOR — "Constellations" ----
        elif 64 <= bar <= 79:
            k_idx = bar - 64
            second_half = k_idx >= 8

            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 48, 74, 5, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, sv = build_voicing(sym, 55, 79, 5, prev_str_v, bar_avoid)
                prev_str_v = sv
                _, hv = build_voicing(sym, 50, 69, 3, prev_horn_v, bar_avoid)
                prev_horn_v = hv

                # Full soaring Acoustic Piano sparkle + strong bass octaves
                piano.add(bar_beat(bar, b_off), bp, b_len - 0.06, 88, jitter_ms=5)
                piano.add(bar_beat(bar, b_off), bp + 12 if bp < 43 else bp, 1.0, 78, jitter_ms=5)
                piano_arp_16(bar, b_off, b_len, bp, pv, 74 + (4 if second_half else 0), [0, 2, 4 % len(pv), 3, 1, 3, 2, 4 % len(pv)])

                # Lush full Strings Ensemble
                for p in sv:
                    strings.add(bar_beat(bar, b_off), p, b_len - 0.04, 78 + (6 if second_half else 0))

                # Heroic French Horn harmony
                for p in hv[:2]:
                    horn.add(bar_beat(bar, b_off), p, b_len - 0.06, 76 + (8 if second_half else 0))

                # Deep Cello anchor
                cello.add(bar_beat(bar, b_off), bp + 12 if bp < 41 else bp, b_len - 0.05, 80)

                # Pad fullness
                for p in sv[:3]:
                    pad.add(bar_beat(bar, b_off), p, b_len - 0.04, 58)

                # Vibraphone shimmer chords on 2 & 4
                if b_len >= 4.0:
                    for p in pv[1:4]:
                        vibes.add(bar_beat(bar, b_off + 1.0), p + 12 if p < 62 else p, 1.2, 52, jitter_ms=7)
                        vibes.add(bar_beat(bar, b_off + 3.0), p + 12 if p < 62 else p, 1.2, 52, jitter_ms=7)

                # Big energetic melodic fingered Bass
                bass.add(bar_beat(bar, b_off), bp, 0.9, 96, jitter_ms=4)
                if b_len >= 4.0:
                    bass.add(bar_beat(bar, b_off + 1.0), bp, 0.42, 78, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 1.5), bp + 12 if bp < 43 else bp, 0.45, 84, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 2.0), bp + 7 if bp + 7 <= 55 else bp, 0.9, 88, jitter_ms=5)
                    bass.add(bar_beat(bar, b_off + 3.0), bp, 0.42, 82, jitter_ms=5)
                    next_bp = build_bass_pitch(parse_chord_spec(prog[bar + 1][0][2])[0], 36, 47) if bar < TOTAL_BARS - 1 else bp
                    bass.add(bar_beat(bar, b_off + 3.5), bp + 2 if next_bp > bp else bp - 1, 0.45, 86, jitter_ms=5)
                else:
                    bass.add(bar_beat(bar, b_off + 1.0), bp, 0.85, 86, jitter_ms=5)

            # Melodic peak! First 8 bars: Observatory Theme radiant in G major;
            # Next 8 bars: Elevated Chorus Theme in G major!
            mel = OBSERVATORY_THEME_G[k_idx] if not second_half else chorus_theme_g[k_idx - 8]
            emit_melody(violin, bar, mel, base_vel=98, jitter_ms=7)
            emit_melody(strings, bar, mel, base_vel=78, octave_shift=-1, jitter_ms=7)
            emit_melody(flute, bar, mel, base_vel=86, jitter_ms=8)
            emit_melody(piano, bar, mel, base_vel=88, jitter_ms=7)
            # French horn heroic counter-line doubling every other beat in G major!
            if k_idx in (0, 2, 4, 6, 8, 10, 12, 14):
                horn.add(bar_beat(bar, 0.0), n2d(mel[0][1]) - 12, 1.9, 84)
                if len(mel) > 2:
                    horn.add(bar_beat(bar, 2.0), n2d(mel[2][1]) - 12, 1.9, 88)

            # Sparkling Celesta, Glockenspiel & Harp cascades!
            if k_idx % 2 == 0:
                celesta.add(bar_beat(bar, 0.0), n2d(mel[0][1]) + 12, 1.8, 72, jitter_ms=6)
                glock.add(bar_beat(bar, 0.0), n2d(mel[0][1]) + 12, 1.4, 60, jitter_ms=6)
                if len(mel) > 2:
                    celesta.add(bar_beat(bar, 2.0), n2d(mel[2][1]) + 12, 1.6, 68, jitter_ms=6)
                    glock.add(bar_beat(bar, 2.0), n2d(mel[2][1]) + 12, 1.3, 56, jitter_ms=6)
            if k_idx in (0, 4, 8, 12):
                harp_sweep(bar, 0.0, segs[0][2], 55, 88, 0.34, 64, 92, note_dur=2.8, max_notes=10)

            # Big Climax Drums: Crash landings + bright Ride / Ride Bell shimmer + crisp fills!
            if k_idx in (0, 4, 8, 12):
                drums.add(bar_beat(bar, 0.0), CRASH_1 if k_idx % 8 == 0 else CRASH_2, 1.8, 98, jitter_ms=3)
            for bt, dv in [(0.0, 98), (0.75, 62), (1.5, 76), (2.0, 90), (2.75, 66)]:
                drums.add(bar_beat(bar, bt), KICK, 0.25, dv, jitter_ms=4, vel_jit=3)
            drums.add(bar_beat(bar, 1.0), SNARE, 0.2, 96, jitter_ms=4, vel_jit=3)
            drums.add(bar_beat(bar, 3.0), SNARE, 0.2, 100, jitter_ms=4, vel_jit=3)
            drums.add(bar_beat(bar, 1.75), SNARE, 0.12, 34, jitter_ms=6)
            drums.add(bar_beat(bar, 3.75), SNARE, 0.12, 38, jitter_ms=6)
            # Ride cymbal & ride bell in Climax!
            for r_i in range(8):
                bt = r_i * 0.5
                rp = RIDE_BELL if (second_half and r_i in (0, 4)) else RIDE_1
                rv_v = 68 if r_i % 2 == 0 else 48
                if rp == RIDE_BELL:
                    rv_v = 74
                drums.add(bar_beat(bar, bt), rp, 0.4, rv_v, jitter_ms=5, vel_jit=3)
                if r_i % 2 == 1:
                    drums.add(bar_beat(bar, bt), TAMBOURINE, 0.18, 48, jitter_ms=5, vel_jit=3)
            if k_idx in (7, 15):
                drums.add(bar_beat(bar, 2.5), TOM_HIGH, 0.18, 86)
                drums.add(bar_beat(bar, 3.0), TOM_MID, 0.18, 90)
                drums.add(bar_beat(bar, 3.5), TOM_LOW_MID, 0.18, 94)
                drums.add(bar_beat(bar, 3.75), TOM_LOW, 0.2, 98)
            if k_idx in (0, 8):
                timpani.add(bar_beat(bar, 0.0), n2d("G2"), 2.2, 92)
            elif k_idx in (4, 12):
                timpani.add(bar_beat(bar, 0.0), n2d("G2"), 1.6, 82)

        # ---- SECTION VII: EUPHORIC TAG / PEAK (80-87) G major — "Meridian" ----
        elif 80 <= bar <= 87:
            t_idx = bar - 80
            is_final_hit = (t_idx == 7)

            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 48, 76, 5, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, sv = build_voicing(sym, 55, 81, 5, prev_str_v, bar_avoid)
                prev_str_v = sv
                _, hv = build_voicing(sym, 50, 70, 3, prev_horn_v, bar_avoid)
                prev_horn_v = hv

                if not is_final_hit:
                    piano.add(bar_beat(bar, b_off), bp, b_len - 0.06, 92, jitter_ms=5)
                    piano_arp_16(bar, b_off, b_len, bp, pv, 78, [0, 3, 1, 4 % len(pv), 2, 3, 4 % len(pv), 1])
                    for p in sv:
                        strings.add(bar_beat(bar, b_off), p, b_len - 0.04, 82)
                    for p in hv[:2]:
                        horn.add(bar_beat(bar, b_off), p, b_len - 0.06, 80)
                    cello.add(bar_beat(bar, b_off), bp + 12 if bp < 41 else bp, b_len - 0.05, 84)
                    for p in sv[:3]:
                        pad.add(bar_beat(bar, b_off), p, b_len - 0.04, 60)
                    bass.add(bar_beat(bar, b_off), bp, 0.9, 98, jitter_ms=4)
                    bass.add(bar_beat(bar, b_off + 1.0), bp, 0.42, 82)
                    bass.add(bar_beat(bar, b_off + 1.5), bp + 12 if bp < 43 else bp, 0.45, 88)
                    bass.add(bar_beat(bar, b_off + 2.0), bp + 7 if bp + 7 <= 55 else bp, 0.9, 92)
                    bass.add(bar_beat(bar, b_off + 3.0), bp, 0.42, 86)
                    bass.add(bar_beat(bar, b_off + 3.5), bp + 2, 0.45, 88)
                else:
                    # Dramatic final half-bar ensemble swells -> breath on beat 3.5!
                    hit_dur = 1.6 if seg_i == 0 else 1.45
                    piano.add(bar_beat(bar, b_off), bp, hit_dur, 94)
                    for p in pv:
                        piano.add(bar_beat(bar, b_off), p, hit_dur, 88, jitter_ms=5)
                    for p in sv:
                        strings.add(bar_beat(bar, b_off), p, hit_dur, 86)
                    for p in hv[:2]:
                        horn.add(bar_beat(bar, b_off), p, hit_dur, 86)
                    bass.add(bar_beat(bar, b_off), bp, hit_dur, 96)
                    cello.add(bar_beat(bar, b_off), bp + 12, hit_dur, 88)
                    timpani.add(bar_beat(bar, b_off), n2d("D2"), hit_dur + 0.5, 90 if seg_i == 0 else 96)

            mel = TAG_THEME_G[t_idx]
            emit_melody(violin, bar, mel, base_vel=102, jitter_ms=7)
            emit_melody(flute, bar, mel, base_vel=90, jitter_ms=7)
            emit_melody(piano, bar, mel, base_vel=92, jitter_ms=7)
            emit_melody(strings, bar, mel, base_vel=80, octave_shift=-1, jitter_ms=7)

            if t_idx in (0, 2, 4, 6):
                harp_sweep(bar, 0.0, segs[0][2], 55, 88, 0.34, 66, 92, note_dur=2.8, max_notes=10)
            if t_idx % 2 == 0:
                celesta.add(bar_beat(bar, 0.0), n2d(mel[0][1]) + 12, 1.8, 74)
                glock.add(bar_beat(bar, 0.0), n2d(mel[0][1]) + 12, 1.5, 62)

            if not is_final_hit:
                if t_idx in (0, 4):
                    drums.add(bar_beat(bar, 0.0), CRASH_1, 1.8, 100)
                for bt, dv in [(0.0, 100), (0.75, 68), (1.5, 80), (2.0, 92), (2.75, 70), (3.5, 76)]:
                    drums.add(bar_beat(bar, bt), KICK, 0.25, dv, jitter_ms=4)
                drums.add(bar_beat(bar, 1.0), SNARE, 0.2, 100)
                drums.add(bar_beat(bar, 3.0), SNARE, 0.2, 104)
                for r_i in range(8):
                    drums.add(bar_beat(bar, r_i * 0.5), RIDE_BELL if r_i % 4 == 0 else RIDE_1, 0.38, 72 if r_i % 2 == 0 else 52)
                    if r_i % 2 == 1:
                        drums.add(bar_beat(bar, r_i * 0.5), TAMBOURINE, 0.18, 52)
            else:
                drums.add(bar_beat(bar, 0.0), CRASH_1, 2.0, 102)
                drums.add(bar_beat(bar, 0.0), KICK, 0.3, 100)
                drums.add(bar_beat(bar, 2.0), CRASH_2, 2.2, 96)
                drums.add(bar_beat(bar, 2.0), KICK, 0.3, 98)

        # ---- SECTION VIII: OUTRO (88-99) G major — "Dawn Behind Glass" ----
        else:
            o_idx = bar - 88
            fade = max(0.0, 1.0 - (o_idx / 11.0))

            for seg_i, (b_off, b_len, sym) in enumerate(segs):
                bp, pv = build_voicing(sym, 48, 71, 4, prev_piano_v, bar_avoid)
                prev_piano_v = pv
                _, sv = build_voicing(sym, 55, 76, 4, prev_str_v, bar_avoid)
                prev_str_v = sv

                if bar < 98:
                    # Gentle fading piano broken chords
                    p_vel = int(42 + fade * 26)
                    piano.add(bar_beat(bar, b_off), bp, b_len - 0.1, p_vel + 4, jitter_ms=13)
                    piano_arp_8(bar, b_off, b_len, bp, pv, p_vel, [0, 1, 2, 3, 2, 1, 3, 2])
                    # Soft fading warm Pad & Cello
                    for p in sv[:3]:
                        pad.add(bar_beat(bar, b_off), p, b_len - 0.05, int(28 + fade * 22))
                    cello.add(bar_beat(bar, b_off), bp + (12 if bp < 40 else 0), b_len - 0.06, int(38 + fade * 28))
                    if bar < 95:
                        for p in sv[:3]:
                            strings.add(bar_beat(bar, b_off), p, b_len - 0.05, int(32 + fade * 26))
                elif bar == 98:
                    # Final radiant wide-voiced Gmaj9 chord blooming and ringing into silence!
                    final_chord = ["G2", "D3", "A3", "B3", "D4", "F#4", "A4", "B4", "G5"]
                    for idx, fn in enumerate(final_chord):
                        piano.add_note_name(bar_beat(bar, 0.0 + idx * 0.06), fn, 7.6, 56 - idx * 2, jitter_ms=6)
                    for fn in ["G3", "D4", "F#4", "A4", "B4"]:
                        pad.add_note_name(bar_beat(bar, 0.0), fn, 7.8, 36)
                        strings.add_note_name(bar_beat(bar, 0.0), fn, 7.6, 40)
                    cello.add_note_name(bar_beat(bar, 0.0), "G2", 7.6, 48)
                    cello.add_note_name(bar_beat(bar, 0.0), "D3", 7.6, 42)
                    # Final magical upward harp harmonic shimmer!
                    harp_sweep(bar, 0.35, "Gmaj9", 55, 91, 1.35, 42, 68, note_dur=7.2, max_notes=11)
                    celesta.add_note_name(bar_beat(bar, 1.8), "F#6", 5.8, 56)
                    celesta.add_note_name(bar_beat(bar, 2.5), "G6", 5.8, 60)
                    celesta.add_note_name(bar_beat(bar, 3.2), "A6", 5.2, 48)
                    glock.add_note_name(bar_beat(bar, 2.5), "G6", 5.5, 46)
                    flute.add_note_name(bar_beat(bar, 0.5), "B5", 6.2, 50)

            # Outro returns to the hushed Observatory Theme in radiant G major (bars 88-95)!
            if o_idx < 8:
                mel = OBSERVATORY_THEME_G[o_idx]
                emit_melody(piano, bar, mel, base_vel=int(50 + fade * 24), octave_shift=0, jitter_ms=13)
                if o_idx < 4:
                    emit_melody(flute, bar, mel[:2], base_vel=int(48 + fade * 20), jitter_ms=12)
                if o_idx in (0, 2, 4, 6):
                    celesta.add(bar_beat(bar, 2.0), n2d(mel[2 if len(mel) > 2 else 0][1]) + 12, 2.2, int(36 + fade * 18))
            elif bar in (96, 97):
                # Suspended Cmaj9 breathing gently before Gmaj9
                piano.add_note_name(bar_beat(bar, 0.0), "E5", 2.0, 48)
                piano.add_note_name(bar_beat(bar, 2.0), "D5", 1.9, 44)
                if bar == 97:
                    piano.add_note_name(bar_beat(bar, 2.0), "F#5", 1.9, 42)
                    harp_sweep(bar, 1.0, "Cmaj9", 55, 83, 0.75, 34, 48, note_dur=3.5, max_notes=8)

    # -----------------------------------------------------------------------
    # Global Expressive CC11 Curves (breathing, swells, crescendo, fadeout!)
    # -----------------------------------------------------------------------
    for tb in (strings, violin, cello, flute, horn, pad):
        tb.cc_ramp(bar_beat(0), bar_beat(7, 3.5), 11, 56, 86, steps=16, curve="sine")
        tb.cc_ramp(bar_beat(8), bar_beat(15, 3.5), 11, 74, 88, steps=12, curve="linear")
        tb.cc_ramp(bar_beat(16), bar_beat(23, 3.5), 11, 82, 106, steps=16, curve="ease_in")
        tb.cc_ramp(bar_beat(24), bar_beat(31, 3.5), 11, 102, 114, steps=16, curve="sine")
        tb.cc_ramp(bar_beat(32), bar_beat(39, 3.5), 11, 108, 118, steps=16, curve="ease_in")
        tb.cc_ramp(bar_beat(40), bar_beat(47, 3.5), 11, 90, 74, steps=12, curve="ease_out")
        # Bridge solo intimacy -> Db glow -> relentless Ascent!
        tb.cc_ramp(bar_beat(48), bar_beat(51, 3.5), 11, 72, 86, steps=10, curve="sine")
        tb.cc_ramp(bar_beat(52), bar_beat(55, 3.5), 11, 82, 98, steps=10, curve="sine")
        tb.cc_ramp(bar_beat(56), bar_beat(63, 3.8), 11, 70, 124, steps=24, curve="ease_in")
        # Climax full glory!
        tb.cc_ramp(bar_beat(64), bar_beat(79, 3.5), 11, 118, 124, steps=16, curve="sine")
        tb.cc_ramp(bar_beat(80), bar_beat(87, 3.0), 11, 122, 126, steps=12, curve="linear")
        # Outro tender fade into silence (let final Gmaj9 breathe organically)
        tb.cc_ramp(bar_beat(88), bar_beat(97, 3.5), 11, 98, 72, steps=20, curve="ease_out")
        tb.cc_ramp(bar_beat(98), bar_beat(99, 3.9), 11, 86, 40, steps=16, curve="ease_out")

    # Subtle 2-bar phrasing swells inside Choruses for orchestral realism
    for tb in (strings, horn, violin):
        for b in range(24, 40, 2):
            tb.cc_ramp(bar_beat(b), bar_beat(b + 1, 2.0), 11, 100, 116, steps=6, curve="sine")
        for b in range(64, 80, 2):
            tb.cc_ramp(bar_beat(b), bar_beat(b + 1, 2.0), 11, 110, 125, steps=6, curve="sine")

    # Build musicpy piece!
    mp_chords = [tb.to_musicpy_chord() for tb in tracks]
    piece = mp.piece(
        tracks=mp_chords,
        instruments=[tb.instrument for tb in tracks],
        bpm=112,
        start_times=[0 for _ in tracks],
        track_names=[tb.name for tb in tracks],
        channels=[tb.channel for tb in tracks],
    )
    return piece, tracks


# ---------------------------------------------------------------------------
# Expressive MIDI Post-Processing with mido_fix (CCs, Pan, Reverb, Rubato)
# ---------------------------------------------------------------------------
def build_tempo_events() -> List[Tuple[float, float]]:
    """Return list of (beat, bpm) points for natural rubato & pacing."""
    pts: List[Tuple[float, float]] = [
        (bar_beat(0), 104.0),
        (bar_beat(4), 106.0),
        (bar_beat(6), 108.0),
        (bar_beat(7, 2.0), 104.0),  # tiny breath before Verse A
        (bar_beat(8), 112.0),
        (bar_beat(23, 2.0), 113.0),
        (bar_beat(24), 114.0),
        (bar_beat(40), 112.0),
        (bar_beat(47, 2.0), 108.0),  # gentle drop into Bridge
        (bar_beat(48), 106.0),
        (bar_beat(52), 107.0),
        (bar_beat(56), 109.0),
        (bar_beat(58), 111.0),
        (bar_beat(60), 113.0),
        (bar_beat(62), 115.0),
        (bar_beat(63, 2.0), 112.0),  # tiny epic breath before G major bloom!
        (bar_beat(64), 116.0),
        (bar_beat(80), 117.0),
        (bar_beat(87, 2.5), 106.0),  # dramatic breath into Outro
        (bar_beat(88), 108.0),
        (bar_beat(92), 100.0),
        (bar_beat(94), 94.0),
        (bar_beat(96), 86.0),
        (bar_beat(98), 76.0),
    ]
    return pts


def inject_expressive_midi(mid_path: str, tracks: List[TrackBuilder]):
    """Read musicpy-generated MIDI, inject pan/volume/reverb/chorus/CC11/CC64 & tempo map."""
    mid = mido.MidiFile(mid_path)
    tpb = mid.ticks_per_beat

    # Convert each track to absolute-tick event list
    for i, mtrack in enumerate(mid.tracks):
        abs_msgs: List[Tuple[int, int, mido.Message]] = []  # (abs_tick, order_priority, msg)
        cur_t = 0
        for msg in mtrack:
            cur_t += msg.time
            if msg.type in ("end_of_track", "set_tempo"):
                continue
            # Keep program_change early
            prio = 0 if msg.type in ("track_name", "program_change") else (2 if msg.type == "note_off" else 3)
            abs_msgs.append((cur_t, prio, msg))

        tb = tracks[i]
        # Initial mix CCs at tick 0 (priority 1: after program_change, before notes)
        init_ccs = [
            (7, tb.vol),
            (10, tb.pan),
            (91, tb.reverb),
            (93, tb.chorus),
            (11, 100 if i != 9 else 127),
        ]
        for ctrl, val in init_ccs:
            abs_msgs.append((0, 1, mido.Message("control_change", channel=tb.channel, control=ctrl, value=val, time=0)))

        # Dynamic CC events (CC11 swells, CC64 sustain pedal)
        for beat, ctrl, val in tb.cc_events:
            tick = int(round(beat * tpb))
            abs_msgs.append((tick, 1, mido.Message("control_change", channel=tb.channel, control=ctrl, value=val, time=0)))

        # Inject tempo map into track 0
        if i == 0:
            for beat, bpm in build_tempo_events():
                tick = int(round(beat * tpb))
                abs_msgs.append((tick, 0, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0)))

        # Sort cleanly by (abs_tick, priority) and convert back to delta times
        abs_msgs.sort(key=lambda item: (item[0], item[1]))
        new_track = mido.MidiTrack()
        last_t = 0
        for abs_t, _, msg in abs_msgs:
            delta = max(0, abs_t - last_t)
            new_track.append(msg.copy(time=delta))
            last_t = abs_t
        new_track.append(mido.MetaMessage("end_of_track", time=0))
        mid.tracks[i] = new_track

    mid.save(mid_path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    piece, tracks = compose()
    mp.write(piece, name=MID_PATH, ticks_per_beat=TICKS_PER_BEAT)
    inject_expressive_midi(MID_PATH, tracks)

    # Report stats
    mid = mido.MidiFile(MID_PATH)
    total_notes = sum(1 for tr in mid.tracks for m in tr if m.type == "note_on" and m.velocity > 0)
    print(f"Saved MIDI: {MID_PATH}")
    print(f"Tracks: {len(mid.tracks)} | Total note-ons: {total_notes} | Estimated MIDI duration: {mid.length:.2f}s ({int(mid.length // 60)}:{mid.length % 60:05.2f})")
    for tb in tracks:
        print(f"  Ch {tb.channel:2d} | {tb.name:11s} | {tb.instrument:23s} | notes={len(tb.events):4d} | pan={tb.pan:3d} vol={tb.vol:3d} rev={tb.reverb:2d}")


if __name__ == "__main__":
    main()
