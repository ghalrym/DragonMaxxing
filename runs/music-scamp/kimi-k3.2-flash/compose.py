#!/usr/bin/env python3
"""Compose and render 'Lanterns in the Undertow' with SCAMP."""

from __future__ import annotations

import json
import math
import os
import random
import subprocess

from scamp import Session, Envelope, TempoEnvelope
from clockblocks.moment import Moment
from render_scamp import render_performance

HERE = os.path.dirname(os.path.abspath(__file__))
STEM = "lanterns_in_the_undertow"
MP3_PATH = os.path.join(HERE, f"{STEM}.mp3")
MID_PATH = os.path.join(HERE, f"{STEM}.mid")

PRESETS = {
    "Piano": 0,
    "Harp": 46,
    "Cello": 42,
    "Flute": 73,
    "Strings": 48,
    "Celesta": 8,
    "Pizzicato": 45,
    "Timpani": 47,
}

PAN = {
    "Piano": -0.22,
    "Harp": 0.58,
    "Cello": -0.48,
    "Flute": 0.20,
    "Strings": 0.05,
    "Celesta": -0.62,
    "Pizzicato": -0.38,
    "Timpani": 0.10,
}

GAIN_DB = {
    "Piano": -2.018,
    "Harp": -4.018,
    "Cello": -1.518,
    "Flute": 3.482,
    "Strings": -3.518,
    "Celesta": -0.018,
    "Pizzicato": -1.018,
    "Timpani": -4.518,
}

TEMPO_POINTS = [
    (0.0, 80.0),
    (4.0, 84.0),
    (8.0, 96.0),
    (14.0, 110.0),
    (20.0, 118.0),
    (24.0, 126.0),
    (28.0, 118.0),
    (32.0, 103.0),
    (36.0, 88.0),
    (40.0, 74.0),
]

rng = random.Random(20261221)
events: dict[str, list[dict]] = {name: [] for name in PRESETS}


def add(part: str, t: float, pitch, dur: float, vol: float,
        vib: float = 0.0, swell: bool = False, bend_from: float = 0.0) -> None:
    if dur <= 0.03:
        return
    events[part].append({
        "t": float(t), "pitch": pitch, "dur": float(dur), "vol": float(vol),
        "vib": float(vib), "swell": swell, "bend_from": float(bend_from),
    })


def rolled_chord(part: str, t: float, pitches: list[float], spread: float, dur: float,
                 vol: float, crescendo: float = 0.15, swell: bool = False) -> None:
    n = max(1, len(pitches))
    for i, p in enumerate(pitches):
        frac = i / max(1, n - 1)
        add(part, t + spread * frac, p, max(0.2, dur - spread * frac),
            min(0.97, vol * (1.0 - crescendo / 2 + crescendo * frac)), swell=swell)


def vibrato_envelope(base_pitch: float, dur: float, depth: float, bend_from: float) -> Envelope:
    pts = []
    cur = 0.0
    if abs(bend_from) > 1e-4:
        slide_len = min(dur * 0.28, 0.32)
        pts.append((0.0, base_pitch + bend_from))
        pts.append((slide_len * 0.65, base_pitch + bend_from * 0.22))
        cur = slide_len
        pts.append((cur, base_pitch))
    else:
        pts.append((0.0, base_pitch))

    onset = max(cur, min(0.34, dur * 0.34))
    if onset > cur + 0.01:
        pts.append((onset, base_pitch))
    end_vib = dur * 0.97
    period = 0.30
    amp = 0.0
    t_v = onset
    phase = 0.0
    while t_v < end_vib:
        ramp = min(1.0, (t_v - onset) / max(0.12, dur * 0.22))
        amp = depth * ramp
        val = base_pitch + amp * math.sin(phase)
        pts.append((t_v, val))
        step = period / 4.0
        t_v += step
        phase += math.pi / 2.0
    pts.append((dur, base_pitch - (0.02 if depth > 0 else 0.0)))
    pts.sort(key=lambda p: p[0])
    clean = [pts[0]]
    for p in pts[1:]:
        if p[0] > clean[-1][0] + 1e-4:
            clean.append(p)
    return Envelope.from_points(*clean).normalize_to_duration(dur)


def volume_envelope(dur: float, vel: float) -> Envelope:
    return Envelope.from_points(
        (0.0, vel * 0.52),
        (dur * 0.22, vel),
        (dur * 0.62, vel * 0.90),
        (dur, vel * 0.58),
    ).normalize_to_duration(dur)


# ---------------------------------------------------------------------------
# Sustained string pad
# ---------------------------------------------------------------------------
PAD_CHORDS = [
    (0.0, 2.12, [50, 57, 64], 0.32),
    (2.0, 2.12, [53, 57, 62], 0.34),
    (4.0, 2.12, [55, 58, 62], 0.37),
    (6.0, 1.06, [52, 57, 62], 0.36),
    (7.0, 1.06, [52, 55, 61], 0.41),
    (8.0, 2.12, [50, 57, 64], 0.43),
    (10.0, 2.12, [53, 57, 64], 0.44),
    (12.0, 2.12, [48, 55, 64], 0.43),
    (14.0, 1.06, [52, 57, 62], 0.44),
    (15.0, 1.06, [52, 55, 61], 0.49),
    (16.0, 2.12, [55, 58, 65], 0.47),
    (18.0, 2.12, [55, 59, 64], 0.51),
    (20.0, 2.12, [53, 57, 64], 0.55),
    (22.0, 2.12, [52, 55, 61], 0.57),
    (24.0, 2.12, [50, 57, 64, 69], 0.60),
    (26.0, 2.12, [50, 57, 62], 0.58),
    (28.0, 2.12, [53, 57, 64], 0.55),
    (30.0, 1.06, [52, 57, 62], 0.50),
    (31.0, 1.06, [52, 55, 61], 0.54),
    (32.0, 2.12, [50, 57, 64], 0.44),
    (34.0, 2.12, [50, 53, 58], 0.38),
    (36.0, 2.12, [52, 57, 64], 0.36),
    (38.0, 2.35, [50, 57, 64], 0.33),
]
for t, d, notes, v in PAD_CHORDS:
    for p in notes:
        jitter = rng.uniform(0.0, 0.008)
        add("Strings", max(0.0, t + jitter), p, d - jitter, v * rng.uniform(0.95, 1.04), swell=False)

# ---------------------------------------------------------------------------
# Flute — main lyrical voice (motif: dotted-8th, 16th, 8th, quarter; 0,-2,-5,+2)
# ---------------------------------------------------------------------------
flute_notes = [
    # Intro statement and dominant lead-in
    (3.50, 69, 0.44, 0.42, 0.08),
    (4.00, 74, 0.65, 0.54, 0.09),
    (4.75, 72, 0.22, 0.48, 0.0),
    (5.00, 69, 0.45, 0.52, 0.0),
    (5.50, 76, 1.38, 0.58, 0.12),
    (7.00, 67, 0.40, 0.50, 0.0),
    (7.50, 70, 0.22, 0.55, 0.0),
    (7.75, 73, 0.24, 0.60, 0.0),
    # Main A
    (8.00, 69, 1.22, 0.68, 0.11),
    (9.25, 72, 0.42, 0.63, 0.0),
    (9.75, 74, 0.24, 0.67, 0.0),
    (10.00, 76, 0.70, 0.73, 0.10),
    (10.75, 74, 0.22, 0.64, 0.0),
    (11.00, 72, 0.45, 0.65, 0.0),
    (11.50, 69, 1.40, 0.66, 0.12),
    (12.00, 72, 0.65, 0.68, 0.08),
    (12.75, 71, 0.22, 0.62, 0.0),
    (13.00, 69, 0.45, 0.65, 0.0),
    (13.50, 71, 0.46, 0.66, 0.0),
    (14.00, 74, 0.65, 0.73, 0.10),
    (14.75, 73, 0.22, 0.68, 0.0),
    (15.00, 69, 0.45, 0.67, 0.0),
    (15.50, 73, 0.20, 0.71, 0.0),
    (15.75, 74, 0.24, 0.75, 0.0),
    # Main B — rising variation
    (16.00, 74, 0.65, 0.76, 0.09),
    (16.75, 72, 0.22, 0.69, 0.0),
    (17.00, 70, 0.45, 0.72, 0.0),
    (17.50, 69, 0.45, 0.70, 0.0),
    (18.00, 71, 0.58, 0.78, 0.08),
    (18.60, 74, 0.34, 0.75, 0.0),
    (19.00, 76, 0.44, 0.80, 0.0),
    (19.50, 79, 1.15, 0.84, 0.13),
    (20.00, 81, 0.70, 0.86, 0.11),
    (20.75, 79, 0.22, 0.79, 0.0),
    (21.00, 77, 0.42, 0.81, 0.0),
    (21.50, 76, 1.20, 0.81, 0.13),
    (22.00, 70, 0.44, 0.78, 0.0),
    (22.45, 69, 0.20, 0.75, 0.0),
    (22.68, 73, 0.45, 0.82, 0.0),
    (23.18, 76, 0.26, 0.85, 0.0),
    (23.48, 77, 0.20, 0.86, 0.0),
    (23.70, 79, 0.28, 0.89, 0.0),
    # Climax — augmented motif and radiant peak
    (24.00, 81, 0.70, 0.90, 0.12),
    (24.75, 79, 0.22, 0.81, 0.0),
    (25.00, 77, 0.45, 0.86, 0.0),
    (25.50, 76, 1.22, 0.85, 0.14),
    (26.00, 77, 0.65, 0.88, 0.10),
    (26.75, 76, 0.22, 0.80, 0.0),
    (27.00, 81, 0.45, 0.90, 0.08),
    (27.50, 79, 1.18, 0.86, 0.14),
    (28.00, 81, 0.65, 0.86, 0.11),
    (28.75, 79, 0.22, 0.78, 0.0),
    (29.00, 77, 0.45, 0.82, 0.0),
    (29.50, 76, 1.10, 0.80, 0.13),
    (30.00, 74, 0.45, 0.78, 0.0),
    (30.46, 76, 0.20, 0.74, 0.0),
    (30.68, 77, 0.30, 0.80, 0.0),
    (31.00, 79, 0.44, 0.84, 0.08),
    (31.46, 77, 0.20, 0.80, 0.0),
    (31.68, 76, 0.30, 0.80, 0.0),
    # Coda — motif fragments dissolving into Dadd9
    (32.00, 74, 0.90, 0.72, 0.11),
    (33.00, 72, 0.22, 0.62, 0.0),
    (33.25, 69, 0.40, 0.64, 0.0),
    (33.68, 76, 1.04, 0.68, 0.11),
    (34.75, 77, 0.68, 0.68, 0.10),
    (35.50, 74, 0.45, 0.61, 0.0),
    (36.00, 76, 1.32, 0.66, 0.11),
    (37.40, 74, 0.20, 0.57, 0.0),
    (37.62, 73, 0.36, 0.61, 0.0),
    (38.00, 74, 2.15, 0.58, 0.09),
]
for i, (t, p, d, v, vib) in enumerate(flute_notes):
    bend = -0.28 if (d >= 0.9 and i % 3 == 1) else (-0.16 if (d >= 0.65 and i % 5 == 0) else 0.0)
    add("Flute", t + rng.uniform(-0.007, 0.007), p, d, v, vib=vib, swell=(d >= 0.6), bend_from=bend)

# ---------------------------------------------------------------------------
# Cello — bass foundation, contrary-motion lines, soaring countermelody
# ---------------------------------------------------------------------------
cello_notes = [
    (0.00, 38, 2.05, 0.52, 0.08),
    (2.00, 41, 2.05, 0.50, 0.08),
    (4.00, 43, 2.05, 0.53, 0.08),
    (6.00, 45, 1.95, 0.55, 0.08),
    # Main A counterline
    (8.00, 53, 1.18, 0.57, 0.08),
    (9.22, 52, 0.34, 0.52, 0.0),
    (9.58, 53, 0.38, 0.55, 0.0),
    (10.00, 50, 1.65, 0.56, 0.09),
    (11.70, 53, 0.28, 0.53, 0.0),
    (12.00, 52, 0.76, 0.56, 0.06),
    (12.80, 55, 0.38, 0.58, 0.0),
    (13.20, 57, 0.76, 0.60, 0.08),
    (14.00, 55, 0.68, 0.58, 0.07),
    (14.72, 53, 0.25, 0.54, 0.0),
    (15.00, 52, 0.42, 0.56, 0.0),
    (15.50, 49, 0.46, 0.58, 0.0),
    # Main B contrary motion + bass ascent
    (16.00, 50, 1.50, 0.60, 0.09),
    (17.55, 53, 0.42, 0.56, 0.0),
    (18.00, 55, 0.72, 0.64, 0.08),
    (18.75, 53, 0.24, 0.58, 0.0),
    (19.00, 52, 0.44, 0.60, 0.0),
    (19.50, 50, 0.45, 0.58, 0.0),
    (20.00, 45, 0.95, 0.64, 0.06),
    (21.00, 48, 0.45, 0.66, 0.0),
    (21.50, 50, 0.45, 0.68, 0.0),
    (22.00, 53, 0.45, 0.70, 0.0),
    (22.50, 55, 0.24, 0.71, 0.0),
    (22.78, 58, 0.45, 0.74, 0.0),
    (23.26, 60, 0.22, 0.76, 0.0),
    (23.50, 61, 0.48, 0.80, 0.0),
    # Climax lyrical counterline
    (24.00, 62, 1.40, 0.72, 0.12),
    (25.45, 60, 0.50, 0.66, 0.0),
    (26.00, 57, 0.78, 0.69, 0.09),
    (26.80, 60, 0.19, 0.64, 0.0),
    (27.00, 62, 0.44, 0.70, 0.0),
    (27.50, 65, 1.18, 0.75, 0.12),
    (28.00, 60, 0.64, 0.68, 0.09),
    (28.75, 57, 0.22, 0.62, 0.0),
    (29.00, 60, 0.44, 0.67, 0.0),
    (29.50, 64, 1.12, 0.72, 0.12),
    (30.00, 55, 0.44, 0.64, 0.0),
    (30.48, 57, 0.20, 0.62, 0.0),
    (30.70, 58, 0.26, 0.66, 0.0),
    (31.00, 61, 0.44, 0.72, 0.06),
    (31.50, 62, 0.48, 0.72, 0.0),
    # Coda
    (32.00, 50, 1.95, 0.56, 0.09),
    (34.00, 53, 1.48, 0.53, 0.09),
    (35.52, 50, 0.46, 0.50, 0.0),
    (36.00, 52, 1.92, 0.52, 0.09),
    (38.00, 38, 2.55, 0.55, 0.05),
    (38.02, 45, 2.45, 0.44, 0.05),
]
for t, p, d, v, vib in cello_notes:
    overlaps_next = t >= 37.9
    add("Cello", t + rng.uniform(-0.005, 0.005), p, d, v,
        vib=0.0 if overlaps_next else vib, swell=False,
        bend_from=0.0 if (overlaps_next or d < 1.3) else -0.18)

# ---------------------------------------------------------------------------
# Harp — cascading currents, rolled chords, triplet filigree
# ---------------------------------------------------------------------------
harp_pools = {
    0:  [38, 50, 57, 62, 64, 65, 69, 74],
    2:  [34, 46, 53, 57, 58, 62, 65, 69],
    4:  [43, 50, 55, 58, 62, 65, 69, 74],
    6:  [33, 45, 52, 57, 62, 64, 69, 73],
    8:  [38, 45, 50, 53, 57, 60, 64, 69, 72],
    10: [34, 46, 53, 57, 60, 62, 64, 65, 69],
    12: [36, 48, 55, 60, 62, 64, 67, 71, 74],
    14: [33, 45, 52, 57, 61, 62, 64, 69, 73],
    16: [43, 50, 55, 58, 62, 65, 69, 74, 77],
    18: [43, 50, 55, 59, 62, 64, 67, 69, 71, 74],
    20: [41, 48, 53, 57, 60, 64, 67, 72, 76],
    22: [33, 45, 52, 55, 58, 61, 64, 69, 70, 73],
    24: [38, 50, 53, 57, 60, 64, 69, 72, 74, 76, 81],
    26: [34, 46, 53, 57, 60, 62, 65, 69, 72, 74, 77],
    28: [41, 48, 53, 57, 60, 64, 67, 69, 72, 76, 77],
    30: [33, 45, 52, 57, 61, 64, 69, 70, 73, 76],
    32: [38, 50, 53, 57, 60, 64, 69, 74],
    34: [34, 46, 53, 58, 62, 65, 70, 74],
    36: [33, 45, 52, 57, 62, 64, 69, 76],
    38: [38, 50, 57, 62, 64, 69, 74, 76, 81],
}

# Opening accelerando harp sweeps + answering droplets
for t in [0.0, 2.0, 4.0]:
    pool = harp_pools[int(t)]
    picked = pool[:7]
    gaps = [0.0, 0.10, 0.21, 0.35, 0.53, 0.76, 1.04]
    for i, (off, p) in enumerate(zip(gaps, picked)):
        add("Harp", t + off, p, 2.1 - off, 0.38 + 0.055 * i)
    for j, p in enumerate(reversed(pool[2:6])):
        tt = t + 1.38 + j * 0.16
        add("Harp", tt, p, 0.9, 0.40 - j * 0.04)

# Dominant 6-8: cross-rhythm 5 against 4
for i, off in enumerate([0.0, 0.40, 0.80, 1.20, 1.60]):
    p = [45, 52, 57, 62, 64][i]
    add("Harp", 6.0 + off, p, 1.4, 0.42 + i * 0.04)
for i, off in enumerate([1.72, 1.84, 1.92]):
    add("Harp", 6.0 + off, [69, 73, 76][i], 0.6, 0.52 + i * 0.04)

# Main triplet arpeggio flow with wide voicings and breathing gaps
main_bars = [8, 10, 12, 14, 16, 18, 20, 22]
main_shapes = [
    [0, 2, 4, 5, 3, 6],
    [0, 2, 3, 5, 4, 7],
    [0, 2, 4, 6, 5, 3],
    [0, 1, 3, 4, 6, 7],
]
for bar_idx, bar_t in enumerate(main_bars):
    pool = harp_pools[bar_t]
    shape = main_shapes[bar_idx % len(main_shapes)]
    # triplet 8ths: 6 per 2 beats, with occasional rest for transparency
    for step in range(6):
        if bar_t in (12, 22) and step == 3:
            continue
        off = step / 3.0
        idx = shape[step % len(shape)] % len(pool)
        p = pool[idx]
        accent = 0.10 if step in (0, 3) else 0.0
        swell_boost = (bar_idx / 7.0) * 0.08
        v = 0.43 + accent + swell_boost + rng.uniform(-0.025, 0.025)
        add("Harp", bar_t + off + rng.uniform(-0.006, 0.006), p, 0.85, v)
    # deep bass anchor on chord downbeat
    add("Harp", bar_t, pool[0], 1.9, 0.56 + (bar_idx / 7.0) * 0.1)

# Climax: big rolls + sweeping 12-note cascades in each 2-beat span
for bar_idx, bar_t in enumerate([24, 26, 28, 30]):
    pool = harp_pools[bar_t]
    rolled_chord("Harp", bar_t, pool[:7], 0.18, 2.2, 0.68 + 0.02 * (bar_idx % 2), crescendo=0.3)
    # 8-note ascending/descending run in second beat (32nd/16th feel)
    run_notes = pool[3:] if bar_t != 30 else list(reversed(pool[2:]))
    offsets = [1.0, 1.125, 1.25, 1.375, 1.5, 1.625, 1.75, 1.875]
    for i, (off, p) in enumerate(zip(offsets, run_notes)):
        add("Harp", bar_t + off, p, 0.75, 0.46 + i * 0.035)

# Coda spacious rolls and harmonic chimes
for bar_t, base_v in [(32, 0.50), (34, 0.46), (36, 0.44)]:
    pool = harp_pools[bar_t]
    rolled_chord("Harp", bar_t, pool[:6], 0.32, 2.3, base_v, crescendo=0.2, swell=False)
    for j, p in enumerate(pool[-3:]):
        add("Harp", bar_t + 1.1 + j * 0.25, p, 1.3, base_v * 0.72)
rolled_chord("Harp", 38.0, harp_pools[38], 0.50, 2.25, 0.52, crescendo=0.12)

# ---------------------------------------------------------------------------
# Piano — syncopated LH bass, 16th-note minimalist ostinato, resonant chords
# ---------------------------------------------------------------------------
Piano_Bass_Roots = {
    8: (38, 45), 10: (34, 41), 12: (36, 43), 14: (33, 45),
    16: (43, 50), 18: (43, 50), 20: (41, 48), 22: (33, 45),
    24: (38, 45), 26: (34, 41), 28: (41, 48), 30: (33, 45),
}

# Subtle piano entry at 4-8: broken chords & bass pulse
for t, notes in [(4.0, [50, 57, 65]), (5.0, [53, 58, 62]), (6.0, [52, 57, 64]), (7.0, [52, 55, 61])]:
    rolled_chord("Piano", t, notes, 0.09, 1.2, 0.40, crescendo=0.2)
for t, b in [(4.0, 38), (5.5, 43), (6.0, 45), (7.5, 40)]:
    add("Piano", t, b, 0.7, 0.48)

ostinato_offsets = [0.0, 0.25, 0.75, 1.0, 1.25, 1.75]
for bar_t, (b1, b2) in Piano_Bass_Roots.items():
    is_climax = bar_t >= 24
    # LH 3-3-2 inspired bass hits: 0, 1.5, 3.0 within 4 beats (handled per 2-beat bar)
    add("Piano", bar_t, b1, 1.35, 0.54 if not is_climax else 0.68)
    add("Piano", bar_t + 1.5, b2, 0.55, 0.43 if not is_climax else 0.56)
    if is_climax:
        add("Piano", bar_t, b1 + 12, 0.6, 0.58)  # octave punch

    pool = harp_pools[bar_t]
    # mid-register 16th ostinato figures (5-note cells rotated per bar)
    mid_pool = [p for p in pool if 53 <= p <= 72]
    if len(mid_pool) < 5:
        mid_pool = sorted(set(mid_pool + [60, 64, 67, 69, 72]))
    rot = (bar_t * 3) % len(mid_pool)
    for step, off in enumerate(ostinato_offsets):
        if bar_t in (12, 20) and step == 4:
            continue
        p_actual = mid_pool[(rot + step * 2) % len(mid_pool)]
        accent = 0.12 if off in (0.0, 1.0) else 0.0
        v = (0.34 if not is_climax else 0.43) + accent + rng.uniform(-0.025, 0.025)
        dur = 0.44 if step % 2 == 0 else 0.32
        add("Piano", bar_t + off + rng.uniform(-0.005, 0.005), p_actual, dur, v)

# Piano resonant punctuation in intro & coda
rolled_chord("Piano", 0.04, [50, 57, 64], 0.14, 2.4, 0.34)
rolled_chord("Piano", 2.02, [50, 53, 57, 62], 0.12, 2.0, 0.35)
for t, notes, v in [
    (32.0, [38, 50, 57, 64], 0.50),
    (34.0, [34, 46, 53, 58, 62], 0.43),
    (36.0, [33, 45, 52, 57, 64], 0.43),
]:
    rolled_chord("Piano", t, notes, 0.11, 2.6, v)
rolled_chord("Piano", 38.0, [38, 45, 50, 57, 64, 69], 0.20, 2.35, 0.50)
add("Piano", 39.5, 86, 0.75, 0.24)  # faint high harmonic-like D6 sparkle

# ---------------------------------------------------------------------------
# Pizzicato Strings — 3-3-2 pulse and offbeat plucks
# ---------------------------------------------------------------------------
pizz_roots = {
    8: (50, 57, 62), 10: (46, 53, 62), 12: (48, 55, 64), 14: (45, 52, 61),
    16: (43, 50, 58), 18: (43, 55, 59), 20: (41, 48, 57), 22: (45, 52, 58),
    24: (50, 57, 62), 26: (46, 53, 62), 28: (41, 48, 57), 30: (45, 52, 61),
}
for bar_t, (root, fifth, third) in pizz_roots.items():
    is_climax = bar_t >= 24
    if not is_climax:
        # 3-3-2 over 4 beats across consecutive pairs: offsets 0, 1.5 in each 2-beat half
        # Even bars get 0 and 1.5; odd pair-halves align at 8k + [0, 1.5, 3.0]
        pass

# Build exact 3-3-2 pattern over 4-beat hyperbeats (8, 12, 16, 20, 24, 28)
for hyper in [8, 12, 16, 20, 24, 28]:
    r1 = pizz_roots[hyper][0]
    r2 = pizz_roots[hyper + 2][0]
    boost = 0.06 if hyper >= 24 else 0.0
    for off, p, v in [
        (0.0, r1, 0.62 + boost),
        (1.5, r2 + 12, 0.50 + boost),
        (3.0, r2, 0.56 + boost),
        (0.75, r1 + 12, 0.36 + boost),
        (2.50, r2 + 7, 0.38 + boost),
    ]:
        dur = 0.32 if off not in (0.0, 3.0) else 0.45
        add("Pizzicato", hyper + off + rng.uniform(-0.004, 0.004), p, dur, v)
# Extra drive on climax beat 31.5-32
add("Pizzicato", 31.5, 45, 0.2, 0.56)
add("Pizzicato", 31.75, 52, 0.2, 0.62)
for t, p, v in [(32.0, 50, 0.48), (33.5, 57, 0.38), (34.75, 46, 0.40)]:
    add("Pizzicato", t, p, 0.45, v)

# ---------------------------------------------------------------------------
# Celesta — crystalline harmonic sparks and bell echoes
# ---------------------------------------------------------------------------
celesta_notes = [
    (0.00, 86, 2.2, 0.34), (0.65, 81, 2.0, 0.26), (1.40, 76, 1.8, 0.25),
    (2.05, 81, 2.0, 0.30), (3.05, 77, 1.8, 0.26),
    (4.05, 86, 1.9, 0.30), (5.55, 88, 1.5, 0.27), (6.05, 81, 1.6, 0.28),
    (7.76, 85, 0.8, 0.32),
    (8.05, 76, 1.3, 0.24), (10.05, 76, 1.3, 0.24), (12.05, 79, 1.3, 0.24), (14.05, 81, 1.3, 0.25),
    (16.05, 82, 1.2, 0.25), (18.05, 83, 1.2, 0.28), (19.50, 91, 1.3, 0.26),
    (20.02, 81, 1.4, 0.30), (21.50, 88, 1.4, 0.27), (22.05, 82, 1.2, 0.27),
    # Climax bell punctuation & motif shimmer
    (24.02, 86, 1.8, 0.42), (24.75, 79, 0.9, 0.28), (25.50, 88, 1.5, 0.34),
    (26.02, 86, 1.6, 0.38), (27.00, 93, 1.5, 0.36), (27.50, 91, 1.4, 0.33),
    (28.02, 81, 1.5, 0.36), (29.50, 88, 1.4, 0.32),
    (30.02, 86, 1.2, 0.30), (31.00, 79, 1.1, 0.28),
    # Coda
    (32.02, 86, 2.0, 0.32), (33.68, 88, 1.6, 0.26), (36.02, 88, 2.0, 0.28),
    (38.02, 86, 2.8, 0.38), (38.22, 81, 2.6, 0.32), (38.48, 76, 2.4, 0.28),
]
for t, p, d, v in celesta_notes:
    add("Celesta", t, p, d, v)

# ---------------------------------------------------------------------------
# Timpani — deep cinematic anchors
# ---------------------------------------------------------------------------
timpani_notes = [
    (8.00, 38, 1.6, 0.52),
    (14.00, 45, 0.6, 0.40), (14.5, 45, 0.6, 0.46), (15.0, 45, 0.6, 0.52), (15.5, 45, 0.5, 0.60),
    (22.00, 45, 0.8, 0.48), (22.75, 45, 0.4, 0.50), (23.25, 45, 0.35, 0.56), (23.50, 45, 0.3, 0.62), (23.75, 45, 0.25, 0.68),
    (24.00, 38, 1.8, 0.78), (24.00, 45, 1.5, 0.64),
    (26.00, 46, 1.5, 0.66),
    (28.00, 41, 1.5, 0.64),
    (30.00, 45, 1.0, 0.60), (31.00, 45, 0.4, 0.52), (31.5, 45, 0.3, 0.58), (31.75, 45, 0.25, 0.64),
    (32.00, 38, 1.8, 0.54),
    (38.00, 38, 2.6, 0.42),
]
for t, p, d, v in timpani_notes:
    add("Timpani", t, p, d, v)


# ---------------------------------------------------------------------------
# Sanitize overlaps per part/pitch, transcribe via fast-forward, and render
# ---------------------------------------------------------------------------
def clean_part_events(ev_list: list[dict], monophonic: bool = False) -> list[dict]:
    ev_list = sorted(ev_list, key=lambda e: (e["t"], -e["dur"]))
    dedup: list[dict] = []
    last_pitch_t: dict[float, float] = {}
    for e in ev_list:
        p = e["pitch"]
        if p in last_pitch_t and e["t"] - last_pitch_t[p] < 0.08:
            continue
        last_pitch_t[p] = e["t"]
        dedup.append(dict(e))
    if monophonic:
        for prev, nxt in zip(dedup, dedup[1:]):
            max_dur = nxt["t"] - 0.018 - prev["t"]
            if prev["dur"] > max_dur:
                prev["dur"] = max(0.08, max_dur)
    else:
        for p in {e["pitch"] for e in dedup}:
            same = sorted([e for e in dedup if e["pitch"] == p], key=lambda x: x["t"])
            for prev, nxt in zip(same, same[1:]):
                max_end = nxt["t"] - 0.01
                if prev["t"] + prev["dur"] > max_end:
                    prev["dur"] = max(0.08, max_end - prev["t"])
    return [e for e in dedup if e["dur"] >= 0.075]


for name in events:
    events[name] = clean_part_events(events[name], monophonic=(name in ("Flute", "Cello")))


def build_and_transcribe():
    s = Session(tempo=TEMPO_POINTS[0][1])
    s.apply_tempo_envelope(
        TempoEnvelope.from_points(*TEMPO_POINTS, units="tempo", duration_units="beats")
    )
    parts = {name: s.new_silent_part(name) for name in PRESETS}
    s.start_transcribing()

    all_ev = []
    for name, ev_list in events.items():
        for e in ev_list:
            all_ev.append((e["t"], name, e))
    all_ev.sort(key=lambda item: item[0])

    s.fast_forward(True)
    cur_beat = 0.0
    for t, name, e in all_ev:
        if t > cur_beat + 1e-7:
            s.wait_until(Moment.at_beat(t))
            cur_beat = float(s.beat)
        dur = e["dur"]
        pitch = e["pitch"]
        vol = e["vol"]
        if isinstance(pitch, (int, float)) and (e["vib"] > 0 or abs(e["bend_from"]) > 1e-4):
            pitch_arg = vibrato_envelope(pitch, dur, e["vib"], e["bend_from"])
        else:
            pitch_arg = pitch
        vol_arg = volume_envelope(dur, vol) if e["swell"] else vol
        parts[name].play_note(pitch_arg, vol_arg, dur, blocking=False)

    end_beat = max(t + e["dur"] for t, _, e in all_ev) + 2.5
    s.wait_until(Moment.at_beat(end_beat))
    s.fast_forward(False)
    perf = s.stop_transcribing()
    return perf


def mp3_duration(path: str) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ], text=True)
    return float(out.strip())


def main():
    perf = build_and_transcribe()
    tail = 2.8
    info = render_performance(
        perf, MP3_PATH, midi_path=MID_PATH,
        presets=PRESETS, pan=PAN, gain_db=GAIN_DB,
        pitch_bend_range=2, tail_sec=tail,
    )
    # Normalize final mix to target peak ~0.86 without tripping renderer's 0.96 internal cap
    for _ in range(5):
        peak = float(info["peak"])
        if peak >= 0.935:
            delta_db = -2.5
        else:
            delta_db = 20.0 * math.log10(0.86 / max(peak, 1e-6))
            if abs(delta_db) < 0.12:
                break
        for k in GAIN_DB:
            GAIN_DB[k] = round(GAIN_DB[k] + delta_db, 3)
        info = render_performance(
            perf, MP3_PATH, midi_path=MID_PATH,
            presets=PRESETS, pan=PAN, gain_db=GAIN_DB,
            pitch_bend_range=2, tail_sec=tail,
        )

    exact_dur = mp3_duration(MP3_PATH)
    stats = {
        "title": "Lanterns in the Undertow",
        "mp3_duration_ffprobe": exact_dur,
        "pcm_duration_render_performance": float(info["duration"]),
        "peak_linear": float(info["peak"]),
        "peak_dbfs": float(info["peak_dbfs"]),
        "rms_dbfs": float(info["rms_dbfs"]),
        "mp3_path": MP3_PATH,
        "mid_path": MID_PATH,
        "py_path": os.path.abspath(__file__),
        "part_notes": {k: len(v) for k, v in events.items()},
        "gain_db": GAIN_DB,
    }
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
