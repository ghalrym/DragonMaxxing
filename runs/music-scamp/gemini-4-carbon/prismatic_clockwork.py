"""
Prismatic Clockwork — Miniature Symphonic Poem for Solo Strings & Prism Ensemble
Composed and rendered headlessly with SCAMP 0.13 + GeneralUser GS (TinySoundFont).

Musical Architecture (50 beats, ~28.3s total stereo audio):
  I.   Spectral Dawn (Beats 0–8): Awakens on the pure acoustic overtone series of D2
       (including pure 5th, 7th, 11th, and 15th partials), then continuously focuses
       via microtonal pitch-bend envelopes into crisp 12-TET D Lydian while accelerating.
  II.  The Aksak Clockwork (Beats 8–28): Four 5/4 bars subdivided 3+3+2+2 (10/8),
       driven by Clarence Barlow's metric indispensability across stereo-hocketed
       Marimba, Harp, Pizzicato Strings, and Piano beneath an impassioned lyrical
       duet of Solo Violin and Solo Cello (with progressive vibrato and portamento).
  III. Chromatic Surge & Grand Lydian Climax (Beats 28–44): Third-relation shift to
       Bb Lydian-Augmented and C Lydian, a tutti octave pitch-bend glissando and
       feathered-beam child-clock cascades, cresting on a soaring Dmaj9(#11) climax.
  IV.  Return to the Prism (Beats 44–50): Decelerating clockwork echoes dissolve back
       via continuous microtonal pitch bends into pure beatless spectral resonance.
"""

from __future__ import annotations

import math
from pathlib import Path

from scamp import (
    Envelope,
    Moment,
    Session,
    fork,
    set_rate,
    set_rate_target,
    wait,
    wait_for_children_to_finish,
    wait_until,
)
from scamp_extensions.pitch import Scale, hertz_to_midi, midi_to_hertz
from scamp_extensions.rhythm import indispensability_array_from_expression
from render_scamp import render_performance


OUT_DIR = Path("/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/gemini-4-carbon")
MP3_PATH = OUT_DIR / "prismatic_clockwork.mp3"
MID_PATH = OUT_DIR / "prismatic_clockwork.mid"

# Pure acoustic harmonics of D2 (MIDI 38.0)
F0_D2 = midi_to_hertz(38.0)
H = {n: float(hertz_to_midi(F0_D2 * n)) for n in range(1, 21)}

# Barlow metric indispensability for 10/8 Aksak (3+3+2+2 eighth notes in a 5/4 bar)
IND_3322 = indispensability_array_from_expression("3+3+2+2", normalize=True)

# D Lydian scale for melodic & feathered-beam flourishes
D_LYDIAN = Scale.lydian(62)


# ---------------------------------------------------------------------------
# Expressive SCAMP Envelope Helpers
# ---------------------------------------------------------------------------

def bow_swell(start: float = 0.16, peak: float = 0.86, end: float = 0.26, peak_pos: float = 0.45) -> Envelope:
    """Continuous CC11 dynamic envelope modeling an organic string bow or breath swell."""
    return Envelope.from_levels_and_durations(
        [start, peak, end],
        [peak_pos, max(0.05, 1.0 - peak_pos)],
        curve_shapes=[1.3, -1.2],
    )


def fp_cresc(attack: float = 0.88, dip: float = 0.24, final: float = 0.92) -> Envelope:
    """Classic orchestral fortepiano-crescendo (fp < ff) for brass and strings."""
    return Envelope.from_levels_and_durations(
        [attack, dip, final],
        [0.10, 0.90],
        curve_shapes=[-2.8, 1.7],
    )


def fade_niente(start: float = 0.54, mid: float = 0.38, end: float = 0.045) -> Envelope:
    """Smooth al-niente release envelope keeping warm coda presence before natural decay."""
    return Envelope.from_levels_and_durations(
        [start, mid, end],
        [0.58, 0.42],
        curve_shapes=[-0.3, -1.5],
    )


def expressive_pitch(
    target: float,
    dur_beats: float,
    approx_bpm: float = 132.0,
    slide_from: float | None = None,
    slide_frac: float = 0.14,
    vib_depth: float = 0.14,
    vib_hz: float = 5.5,
    vib_onset: float = 0.20,
) -> Envelope | float:
    """
    Build a continuous SCAMP pitch envelope combining initial finger portamento
    with progressive bell-enveloped human vibrato.
    """
    dur_sec = dur_beats * 60.0 / approx_bpm
    if slide_from is None and (dur_sec < 0.26 or vib_depth <= 0.0):
        return target

    levels: list[float] = []
    durations: list[float] = []
    curves: list[float] = []
    cursor = 0.0

    if slide_from is not None and abs(slide_from - target) > 1e-4:
        sf = min(slide_frac, 0.35)
        levels.extend([slide_from, target])
        durations.append(sf)
        curves.append(-2.2)
        cursor = sf
    else:
        levels.append(target)

    onset = max(cursor, min(vib_onset, 0.65))
    if onset > cursor + 1e-3:
        levels.append(target)
        durations.append(onset - cursor)
        curves.append(0.0)
        cursor = onset

    rem_frac = 1.0 - cursor
    rem_sec = dur_sec * rem_frac
    half_cycles = int(round(rem_sec * vib_hz * 2.0))

    if half_cycles >= 2 and vib_depth > 0.0:
        step = rem_frac / half_cycles
        for k in range(1, half_cycles + 1):
            progress = k / half_cycles
            # Sinusoidal bloom envelope: vibrato swells mid-note and settles at release
            amp = vib_depth * math.sin(math.pi * progress)
            sign = 1.0 if (k % 2 == 1) else -1.0
            if k == half_cycles:
                levels.append(target)
            else:
                levels.append(target + sign * amp)
            durations.append(step)
            curves.append(0.0)
    else:
        if rem_frac > 1e-3:
            levels.append(target)
            durations.append(rem_frac)
            curves.append(0.0)

    return Envelope.from_levels_and_durations(levels, durations, curve_shapes=curves)


def play_timpani_roll(timp, pitch: float, dur_beats: float, v_start: float, v_end: float, subdiv: float = 0.125) -> None:
    """Rapid 32nd-note timpani roll with exponential dynamic contour."""
    steps = max(2, int(round(dur_beats / subdiv)))
    actual_dt = dur_beats / steps
    for i in range(steps):
        t = i / max(1, steps - 1)
        shaped = t ** 1.45 if v_end >= v_start else (1.0 - t) ** 1.4
        vol = v_start + (v_end - v_start) * shaped if v_end >= v_start else v_end + (v_start - v_end) * shaped
        # Subtle mallet alternation micro-humanization
        alt = 0.94 if (i % 2 == 1) else 1.0
        timp.play_note(pitch, min(0.98, vol * alt), actual_dt)


# ---------------------------------------------------------------------------
# Instrument Part Scripts (Forked Polyphonically)
# ---------------------------------------------------------------------------

def part_solo_violin(vln) -> None:
    # --- SECTION I: Spectral Dawn (0..8) ---
    wait_until(3.2)
    # Enter high on pure 12th partial (A5 = 81.02), dip into pure quarter-tone 11th partial (79.513)
    vln.play_note(
        Envelope.from_levels_and_durations([H[12], H[12], H[11]], [0.45, 0.55], [0.0, -1.2]),
        bow_swell(0.04, 0.58, 0.42, 0.6),
        2.3,
    )
    # Prism focus: bend pure 11th partial (79.513) into crisp 12-TET G#5 (80.0) and rise to A5 (81.0)
    vln.play_note(
        Envelope.from_levels_and_durations([H[11], 80.0, 81.0], [0.55, 0.45], [0.8, -1.4]),
        Envelope.from_levels_and_durations([0.40, 0.55, 0.86], [0.4, 0.6], [0.5, 1.6]),
        2.5,
    )

    # --- SECTION II: Aksak Clockwork (8..28, four 5/4 bars) ---
    # Bar 1 (8..13): Dmaj9(#11) — Lyrical soaring theme
    wait_until(8.0)
    vln.play_note(expressive_pitch(81.0, 1.5, 140, vib_depth=0.15, vib_hz=5.8), bow_swell(0.68, 0.88, 0.55), 1.5)
    vln.play_note(78.0, 0.66, 0.5, "staccato")
    vln.play_note(
        expressive_pitch(80.0, 1.5, 140, slide_from=78.4, slide_frac=0.16, vib_depth=0.16, vib_hz=5.8),
        bow_swell(0.55, 0.90, 0.62),
        1.5,
    )
    vln.play_note(81.0, 0.74, 0.5, "tenuto")
    # Agile triplet turn at beat 12..13
    for p, d, vol in [(83.0, 0.33, 0.78), (81.0, 0.33, 0.72), (78.0, 0.34, 0.68)]:
        vln.play_note(p, vol, d)

    # Bar 2 (13..18): Bm11
    wait_until(13.0)
    vln.play_note(expressive_pitch(76.0, 1.0, 140, vib_depth=0.13), bow_swell(0.58, 0.78, 0.52), 1.0)
    vln.play_note(74.0, 0.62, 0.5, "staccato")
    vln.play_note(
        expressive_pitch(83.0, 1.5, 141, slide_from=79.5, slide_frac=0.15, vib_depth=0.17, vib_hz=6.0),
        bow_swell(0.56, 0.92, 0.66),
        1.5,
    )
    vln.play_note(81.0, 0.76, 0.5)
    vln.play_note(78.0, 0.70, 0.5)
    vln.play_note(76.0, 0.66, 0.5)
    vln.play_note(78.0, 0.74, 0.5)

    # Bar 3 (18..23): Gmaj9(#11) — Answer Solo Cello in canon at 19.5
    wait_until(18.0)
    vln.play_note(expressive_pitch(74.0, 1.5, 144, vib_depth=0.12), bow_swell(0.65, 0.45, 0.18), 1.5)
    vln.play_note(
        expressive_pitch(86.0, 1.5, 145, slide_from=82.5, slide_frac=0.14, vib_depth=0.16, vib_hz=6.0),
        bow_swell(0.52, 0.90, 0.68),
        1.5,
    )
    vln.play_note(85.0, 0.78, 0.5)
    vln.play_note(83.0, 0.74, 0.5)
    vln.play_note(expressive_pitch(81.0, 1.0, 146, vib_depth=0.14), bow_swell(0.62, 0.80, 0.50), 1.0)

    # Bar 4 (23..28): Em9 -> A13sus4 — Ascending parallel 6ths duet with Solo Cello
    wait_until(23.0)
    vln.play_note(expressive_pitch(76.0, 1.5, 146, slide_from=74.5, vib_depth=0.14), bow_swell(0.48, 0.78, 0.60), 1.5)
    vln.play_note(expressive_pitch(78.0, 1.5, 147, slide_from=76.5, vib_depth=0.15), bow_swell(0.56, 0.84, 0.68), 1.5)
    vln.play_note(79.0, 0.78, 0.5)
    vln.play_note(80.0, 0.84, 0.5)
    vln.play_note(
        expressive_pitch(81.0, 1.0, 148, vib_depth=0.17, vib_hz=6.1),
        Envelope.from_levels_and_durations([0.70, 0.95], [1.0], [1.4]),
        1.0,
    )

    # --- SECTION III: Chromatic Surge & Grand Climax (28..44) ---
    # Bar 5 (28..32): Bbmaj7(#11,#5)
    wait_until(28.0)
    vln.play_note(
        expressive_pitch(86.0, 1.5, 146, slide_from=82.0, slide_frac=0.13, vib_depth=0.18, vib_hz=6.1),
        bow_swell(0.72, 0.95, 0.72),
        1.5,
    )
    vln.play_note(84.0, 0.80, 0.5)
    vln.play_note(expressive_pitch(81.0, 1.0, 146, vib_depth=0.15), bow_swell(0.68, 0.86, 0.65), 1.0)
    vln.play_note(84.0, 0.82, 0.5)
    vln.play_note(86.0, 0.88, 0.5)

    # Bar 6 (32..36): Cmaj9(#11) -> A7sus4(add9)/C#
    wait_until(32.0)
    vln.play_note(
        expressive_pitch(88.0, 1.5, 145, slide_from=86.0, slide_frac=0.12, vib_depth=0.18, vib_hz=6.2),
        bow_swell(0.76, 0.96, 0.74),
        1.5,
    )
    vln.play_note(86.0, 0.82, 0.5)
    for p, vol in [(85.0, 0.78), (86.0, 0.84), (88.0, 0.90), (90.0, 0.94)]:
        vln.play_note(p, vol, 0.5)

    # Launch Ramp (36..38): Virtuosic run + dramatic glissando up to high A6 (93)
    wait_until(36.0)
    for p, vol in [(81.0, 0.72), (83.0, 0.77), (85.0, 0.82), (86.0, 0.87)]:
        vln.play_note(p, vol, 0.25)
    vln.play_note(
        Envelope.from_levels_and_durations([88.0, 93.0], [1.0], [1.5]),
        Envelope.from_levels_and_durations([0.82, 0.98], [1.0], [1.4]),
        1.0,
    )

    # THE GRAND CLIMAX (38..44)
    wait_until(38.0)
    vln.play_note(
        expressive_pitch(93.0, 1.5, 98, vib_depth=0.20, vib_hz=6.2, vib_onset=0.15),
        bow_swell(0.86, 0.98, 0.82, 0.5),
        1.5,
    )
    vln.play_note(92.0, 0.86, 0.5)
    vln.play_note(
        expressive_pitch(90.0, 1.0, 95, slide_from=92.0, slide_frac=0.14, vib_depth=0.18, vib_hz=6.0),
        bow_swell(0.80, 0.95, 0.76),
        1.0,
    )
    vln.play_note(88.0, 0.84, 0.5)
    vln.play_note(86.0, 0.80, 0.5)
    # Beats 42..44: Broad cadential soar over Gmaj9(#11) -> Asus4
    vln.play_note(
        expressive_pitch(83.0, 0.5, 90, slide_from=81.0, slide_frac=0.2),
        0.78,
        0.5,
    )
    vln.play_note(86.0, 0.84, 0.5)
    vln.play_note(
        expressive_pitch(88.0, 1.0, 88, slide_from=90.0, slide_frac=0.18, vib_depth=0.16, vib_hz=5.6),
        bow_swell(0.85, 0.72, 0.52),
        1.0,
    )

    # --- SECTION IV: Return to the Spectral Prism (44..50) ---
    wait_until(44.0)
    vln.play_note(
        expressive_pitch(81.0, 1.5, 82, slide_from=85.0, slide_frac=0.18, vib_depth=0.12, vib_hz=5.2),
        bow_swell(0.54, 0.62, 0.44),
        1.5,
    )
    # Continuous reverse-prism bend: 12-TET G#5 (80.0) -> pure 11th partial (79.513), then harmonic D6 whisper
    vln.play_note(
        Envelope.from_levels_and_durations([80.0, H[11], H[11]], [0.55, 0.45], [-1.2, 0.0]),
        bow_swell(0.42, 0.48, 0.28),
        1.8,
    )
    vln.play_note(
        Envelope.from_levels_and_durations([H[15], H[16], H[16]], [0.22, 0.78], [-2.0, 0.0]),
        fade_niente(0.42, 0.28, 0.045),
        2.3,
    )


def part_solo_cello(vc) -> None:
    # --- SECTION I: Spectral Dawn (0..8) ---
    wait_until(1.4)
    # Awaken on pure 3rd partial A3 (57.02) sliding up a pure fifth to E4 (64.04)
    vc.play_note(
        expressive_pitch(H[9] - 12.0, 2.2, 80, slide_from=H[3], slide_frac=0.20, vib_depth=0.15, vib_hz=5.0),
        bow_swell(0.05, 0.68, 0.48, 0.55),
        2.2,
    )
    # Microtonal spectral melody through pure 5th partial (65.863) and lower-octave 11th partial (67.513)
    vc.play_note(
        Envelope.from_levels_and_durations([H[5], H[11] - 12.0, H[6]], [0.48, 0.52], [0.5, -1.2]),
        bow_swell(0.44, 0.74, 0.52),
        2.4,
    )
    # Energizing spiccato pickups (6.0..8.0)
    for p, d, vol in [(62.0, 0.5, 0.52), (64.0, 0.5, 0.60), (66.0, 0.5, 0.70), (69.0, 0.5, 0.82)]:
        vc.play_note(p, vol, d, "staccato")

    # --- SECTION II: Aksak Clockwork (8..28) ---
    # Bar 1 (8..13): Dmaj9(#11) — Counterpoint under Violin
    wait_until(8.0)
    wait(0.5)
    vc.play_note(50.0, 0.68, 0.5, "staccato")
    vc.play_note(57.0, 0.72, 0.5, "staccato")
    vc.play_note(
        expressive_pitch(66.0, 2.0, 140, slide_from=64.0, slide_frac=0.14, vib_depth=0.16, vib_hz=5.2),
        bow_swell(0.55, 0.84, 0.52),
        2.0,
    )
    vc.play_note(64.0, 0.66, 0.5, "staccato")
    vc.play_note(62.0, 0.70, 0.5, "tenuto")
    vc.play_note(61.0, 0.68, 0.5, "staccato")

    # Bar 2 (13..18): Bm11
    wait_until(13.0)
    vc.play_note(
        expressive_pitch(59.0, 1.5, 140, vib_depth=0.14, vib_hz=5.1),
        bow_swell(0.62, 0.82, 0.56),
        1.5,
    )
    vc.play_note(66.0, 0.74, 0.5)
    vc.play_note(
        expressive_pitch(69.0, 1.5, 141, slide_from=66.5, slide_frac=0.15, vib_depth=0.16, vib_hz=5.3),
        bow_swell(0.58, 0.86, 0.58),
        1.5,
    )
    vc.play_note(66.0, 0.72, 0.75)
    vc.play_note(64.0, 0.68, 0.75)

    # Bar 3 (18..23): Gmaj9(#11) — Cello takes passionate tenor lead!
    wait_until(18.0)
    vc.play_note(
        expressive_pitch(66.0, 1.5, 144, slide_from=62.0, slide_frac=0.16, vib_depth=0.17, vib_hz=5.4),
        bow_swell(0.64, 0.92, 0.70),
        1.5,
    )
    vc.play_note(
        expressive_pitch(71.0, 1.5, 145, slide_from=67.5, slide_frac=0.15, vib_depth=0.18, vib_hz=5.5),
        bow_swell(0.68, 0.94, 0.72),
        1.5,
    )
    vc.play_note(expressive_pitch(69.0, 1.0, 146, vib_depth=0.15), bow_swell(0.70, 0.84, 0.60), 1.0)
    vc.play_note(67.0, 0.72, 0.5)
    vc.play_note(66.0, 0.76, 0.5)

    # Bar 4 (23..28): Em9 -> A13sus4 — Ascending parallel 6ths duet with Violin
    wait_until(23.0)
    vc.play_note(expressive_pitch(67.0, 1.5, 146, vib_depth=0.15), bow_swell(0.52, 0.80, 0.62), 1.5)
    vc.play_note(expressive_pitch(69.0, 1.5, 147, slide_from=67.5, vib_depth=0.16), bow_swell(0.58, 0.86, 0.68), 1.5)
    vc.play_note(expressive_pitch(71.0, 1.0, 148, vib_depth=0.16), bow_swell(0.68, 0.88, 0.74), 1.0)
    vc.play_note(
        expressive_pitch(73.0, 1.0, 148, slide_from=71.5, vib_depth=0.18, vib_hz=5.6),
        Envelope.from_levels_and_durations([0.72, 0.95], [1.0], [1.4]),
        1.0,
    )

    # --- SECTION III: Chromatic Surge & Grand Climax (28..44) ---
    # Bar 5 (28..32): Bbmaj7(#11,#5)
    wait_until(28.0)
    vc.play_note(
        expressive_pitch(62.0, 1.0, 146, vib_depth=0.15),
        bow_swell(0.74, 0.90, 0.68),
        1.0,
    )
    vc.play_note(66.0, 0.80, 0.5)
    vc.play_note(
        expressive_pitch(69.0, 1.5, 146, slide_from=66.5, vib_depth=0.17, vib_hz=5.5),
        bow_swell(0.70, 0.92, 0.72),
        1.5,
    )
    vc.play_note(expressive_pitch(72.0, 1.0, 146, vib_depth=0.16), bow_swell(0.74, 0.90, 0.72), 1.0)

    # Bar 6 (32..36): Cmaj9(#11) -> A7sus4(add9)/C#
    wait_until(32.0)
    vc.play_note(expressive_pitch(64.0, 1.0, 145, vib_depth=0.15), bow_swell(0.74, 0.90, 0.70), 1.0)
    vc.play_note(67.0, 0.82, 0.5)
    vc.play_note(71.0, 0.86, 0.5)
    for p, vol in [(69.0, 0.78), (71.0, 0.84), (73.0, 0.89), (74.0, 0.94)]:
        vc.play_note(p, vol, 0.5)

    # Launch Ramp (36..38): Sweeping cello glissando & surge
    wait_until(36.0)
    vc.play_note(
        Envelope.from_levels_and_durations([57.0, 69.0], [1.0], [1.3]),
        Envelope.from_levels_and_durations([0.65, 0.96], [1.0], [1.5]),
        2.0,
    )

    # THE GRAND CLIMAX (38..44) — High Tenor Soaring Counter-Melody
    wait_until(38.0)
    vc.play_note(
        expressive_pitch(66.0, 1.0, 98, vib_depth=0.17, vib_hz=5.4),
        bow_swell(0.84, 0.96, 0.80),
        1.0,
    )
    vc.play_note(
        expressive_pitch(74.0, 1.0, 98, slide_from=69.0, slide_frac=0.18, vib_depth=0.19, vib_hz=5.6),
        bow_swell(0.82, 0.97, 0.82),
        1.0,
    )
    vc.play_note(
        expressive_pitch(73.0, 1.0, 95, vib_depth=0.17, vib_hz=5.5),
        bow_swell(0.80, 0.94, 0.76),
        1.0,
    )
    vc.play_note(
        expressive_pitch(78.0, 1.0, 94, slide_from=74.0, slide_frac=0.16, vib_depth=0.19, vib_hz=5.6),
        bow_swell(0.80, 0.95, 0.78),
        1.0,
    )
    vc.play_note(
        expressive_pitch(71.0, 1.0, 90, vib_depth=0.16, vib_hz=5.3),
        bow_swell(0.76, 0.88, 0.70),
        1.0,
    )
    vc.play_note(
        expressive_pitch(69.0, 1.0, 88, vib_depth=0.15, vib_hz=5.2),
        bow_swell(0.78, 0.70, 0.52),
        1.0,
    )

    # --- SECTION IV: Return to the Spectral Prism (44..50) ---
    wait_until(44.0)
    vc.play_note(
        expressive_pitch(66.0, 1.8, 80, slide_from=64.0, slide_frac=0.16, vib_depth=0.13, vib_hz=4.9),
        bow_swell(0.50, 0.60, 0.44),
        1.8,
    )
    # Settle continuously from 12-TET F#4 (66.0) into pure beatless 5/4 Just-Intonation third (65.863)
    vc.play_note(
        Envelope.from_levels_and_durations([66.0, H[5], H[5]], [0.35, 0.65], [-1.4, 0.0]),
        fade_niente(0.52, 0.34, 0.045),
        4.0,
    )


def part_flute(fl) -> None:
    # --- SECTION I: Feathered-Beam Child Clock Arabesque (5.1..7.95) ---
    wait_until(5.1)

    def feathered_intro() -> None:
        set_rate(0.78)
        set_rate_target(2.25, Moment.at_beat(3.5))
        pitches = [74.0, 76.0, 78.0, 80.0, 81.0, 83.0, 85.0]
        for idx, p in enumerate(pitches):
            vol = 0.34 + 0.07 * idx
            fl.play_note(p, vol, 0.5)

    fork(feathered_intro)
    wait_for_children_to_finish()

    # --- SECTION II: Sparkling Woodwind Replies ---
    wait_until(8.0)
    fl.play_note(86.0, bow_swell(0.72, 0.55, 0.10), 1.0)

    wait_until(15.5)
    for p, d, vol in [(83.0, 0.5, 0.54), (85.0, 0.5, 0.60), (86.0, 1.0, 0.68), (81.0, 0.5, 0.52)]:
        fl.play_note(p, vol, d)

    # Bar 3 canon harmony in 3rds/6ths with Violin
    wait_until(19.5)
    fl.play_note(expressive_pitch(81.0, 1.5, 145, vib_depth=0.11, vib_hz=5.4), bow_swell(0.45, 0.74, 0.55), 1.5)
    fl.play_note(79.0, 0.66, 0.5)
    fl.play_note(78.0, 0.64, 0.5)
    fl.play_note(76.0, 0.58, 0.5)

    # Bar 4 rising shimmer
    wait_until(25.5)
    for p, vol in [(79.0, 0.52), (81.0, 0.60), (83.0, 0.68), (85.0, 0.76), (88.0, 0.84)]:
        fl.play_note(p, vol, 0.5)

    # --- SECTION III: Chromatic Surge & Feathered Rocket ---
    wait_until(28.0)
    fl.play_note(expressive_pitch(90.0, 1.5, 146, vib_depth=0.12, vib_hz=5.6), bow_swell(0.65, 0.84, 0.60), 1.5)
    fl.play_note(88.0, 0.72, 0.5)
    fl.play_note(86.0, 0.68, 1.0)
    fl.play_note(88.0, 0.74, 0.5)
    fl.play_note(90.0, 0.80, 0.5)

    wait_until(32.0)
    fl.play_note(expressive_pitch(91.0, 1.5, 145, vib_depth=0.12, vib_hz=5.6), bow_swell(0.68, 0.86, 0.64), 1.5)
    fl.play_note(90.0, 0.74, 0.5)
    for p, vol in [(88.0, 0.72), (90.0, 0.78), (91.0, 0.83), (93.0, 0.88)]:
        fl.play_note(p, vol, 0.5)

    # Launch Ramp (36.0..37.95): Accelerating child-clock flute rocket
    wait_until(36.0)

    def feathered_rocket() -> None:
        set_rate(0.85)
        set_rate_target(2.4, Moment.at_beat(3.2))
        run = [76.0, 78.0, 80.0, 81.0, 83.0, 85.0, 86.0, 88.0, 90.0, 92.0]
        for idx, p in enumerate(run):
            fl.play_note(p, 0.52 + 0.042 * idx, 0.3)

    fork(feathered_rocket)
    wait_for_children_to_finish()

    # Climax filigree (38..44)
    wait_until(38.0)
    fl.play_note(expressive_pitch(86.0, 1.5, 98, vib_depth=0.13, vib_hz=5.5), bow_swell(0.74, 0.88, 0.68), 1.5)
    fl.play_note(88.0, 0.78, 0.5)
    fl.play_note(expressive_pitch(85.0, 1.0, 95, vib_depth=0.12), bow_swell(0.70, 0.85, 0.66), 1.0)
    for p, vol in [(86.0, 0.74), (90.0, 0.82), (88.0, 0.76), (86.0, 0.72)]:
        fl.play_note(p, vol, 0.25)
    fl.play_note(expressive_pitch(86.0, 1.0, 90, vib_depth=0.12), bow_swell(0.70, 0.82, 0.64), 1.0)
    fl.play_note(expressive_pitch(85.0, 1.0, 88, vib_depth=0.11), bow_swell(0.68, 0.60, 0.44), 1.0)

    # --- SECTION IV: Pure 15th Partial Crystal Halo (45.2..49.7) ---
    wait_until(45.2)
    fl.play_note(
        Envelope.from_levels_and_durations([85.0, H[15], H[15]], [0.35, 0.65], [-1.2, 0.0]),
        fade_niente(0.48, 0.32, 0.045),
        4.5,
    )


def part_horns(hn1, hn2) -> None:
    """Two dedicated French Horn parts for independent microtonal bends & fp-crescendo brass swells."""
    def run_hn1() -> None:
        # Section I: Pure 5th partial (65.863) -> 12-TET F#4 (66.0) prism focus with fp_cresc
        wait_until(0.8)
        hn1.play_note(H[5], bow_swell(0.03, 0.48, 0.34, 0.6), 4.2)
        hn1.play_note(
            Envelope.from_levels_and_durations([H[5], 66.0], [1.0], [0.8]),
            fp_cresc(0.64, 0.26, 0.82),
            3.0,
        )

        # Section II: Warm rhythmic horn punctuation & Bar 4 dominant swell
        wait_until(18.0)
        hn1.play_note(66.0, bow_swell(0.18, 0.56, 0.24), 3.0)
        wait_until(26.0)
        hn1.play_note(69.0, fp_cresc(0.76, 0.30, 0.88), 2.0)

        # Section III: Golden horn calls & Climax fanfare
        wait_until(28.0)
        hn1.play_note(66.0, fp_cresc(0.84, 0.34, 0.86), 2.0)
        hn1.play_note(69.0, bow_swell(0.56, 0.84, 0.62), 2.0)
        hn1.play_note(67.0, fp_cresc(0.84, 0.36, 0.88), 2.0)
        hn1.play_note(69.0, Envelope.from_levels_and_durations([0.52, 0.90], [1.0], [1.3]), 2.0)
        # Launch swell (36..38)
        hn1.play_note(73.0, Envelope.from_levels_and_durations([0.38, 0.94], [1.0], [1.6]), 2.0)

        # Climax (38..44)
        wait_until(38.0)
        hn1.play_note(74.0, fp_cresc(0.92, 0.42, 0.92), 2.0)
        hn1.play_note(73.0, bow_swell(0.68, 0.88, 0.68), 1.0)
        hn1.play_note(69.0, bow_swell(0.66, 0.86, 0.66), 1.0)
        hn1.play_note(71.0, bow_swell(0.64, 0.84, 0.64), 1.0)
        hn1.play_note(69.0, bow_swell(0.72, 0.62, 0.42), 1.0)

        # Section IV: Pure 6th partial A4 (69.02) halo
        wait_until(44.0)
        hn1.play_note(H[6], fade_niente(0.38, 0.20, 0.015), 5.6)

    def run_hn2() -> None:
        # Section I: Pure 3rd partial A3 (57.02), then pure 7th partial (71.688) bending up to C#5 (73.0)!
        wait_until(1.2)
        hn2.play_note(H[3], bow_swell(0.03, 0.46, 0.30, 0.6), 3.8)
        hn2.play_note(
            Envelope.from_levels_and_durations([H[7], 73.0], [1.0], [1.1]),
            Envelope.from_levels_and_durations([0.22, 0.78], [1.0], [1.5]),
            3.0,
        )

        # Section II
        wait_until(18.0)
        hn2.play_note(62.0, bow_swell(0.16, 0.52, 0.22), 3.0)
        wait_until(26.0)
        hn2.play_note(64.0, fp_cresc(0.72, 0.28, 0.84), 2.0)

        # Section III
        wait_until(28.0)
        hn2.play_note(62.0, fp_cresc(0.80, 0.32, 0.82), 2.0)
        hn2.play_note(66.0, bow_swell(0.52, 0.80, 0.58), 2.0)
        hn2.play_note(64.0, fp_cresc(0.80, 0.34, 0.84), 2.0)
        hn2.play_note(64.0, Envelope.from_levels_and_durations([0.48, 0.86], [1.0], [1.3]), 2.0)
        hn2.play_note(69.0, Envelope.from_levels_and_durations([0.36, 0.90], [1.0], [1.6]), 2.0)

        # Climax (38..44)
        wait_until(38.0)
        hn2.play_note(69.0, fp_cresc(0.88, 0.40, 0.88), 2.0)
        hn2.play_note(66.0, bow_swell(0.64, 0.84, 0.64), 2.0)
        hn2.play_note(67.0, bow_swell(0.62, 0.80, 0.60), 1.0)
        hn2.play_note(64.0, bow_swell(0.68, 0.58, 0.38), 1.0)

        # Section IV: Pure lower-9th partial E4 (64.039)
        wait_until(44.0)
        hn2.play_note(
            Envelope.from_levels_and_durations([64.0, H[9] - 12.0, H[9] - 12.0], [0.35, 0.65], [-1.0, 0.0]),
            fade_niente(0.34, 0.18, 0.015),
            5.4,
        )

    fork(run_hn1)
    fork(run_hn2)
    wait_for_children_to_finish()


def part_divisi_strings(str_hi, str_mid, str_lo) -> None:
    """
    Three stereo-spread orchestral string sections (Violins, Violas, Celli/Basses).
    Each section is strictly monophonic on its own Synth & MIDI channel so continuous
    bow swells, fp-crescendos, and full-octave pitch-bend glissandi have zero channel collisions.
    """
    def run_voice(inst, sec1, sec2, sec3, gliss_base, climax, coda_p) -> None:
        # Section I: Niente open-fifth spectral cushion
        inst.play_note(sec1[0], bow_swell(0.03, 0.50, 0.34, 0.58), 5.0)
        inst.play_note(
            sec1[1],
            Envelope.from_levels_and_durations([0.32, 0.70], [1.0], [1.4]),
            3.0,
        )

        # Section II: Enter warmly on Bar 3 (18..28) so Bars 1-2 showcase crisp clockwork clarity
        wait_until(18.0)
        inst.play_note(sec2[0], bow_swell(0.16, 0.54, 0.38, 0.55), 5.0)
        inst.play_note(sec2[1], bow_swell(0.32, 0.62, 0.50, 0.65), 3.0)
        inst.play_note(
            sec2[2],
            Envelope.from_levels_and_durations([0.46, 0.80], [1.0], [1.4]),
            2.0,
        )

        # Section III: Bar 5 (Bbmaj7#11#5) & Bar 6 (Cmaj9#11 -> A7sus4/C#)
        wait_until(28.0)
        inst.play_note(sec3[0], fp_cresc(0.74, 0.36, 0.76), 4.0)
        inst.play_note(sec3[1], bow_swell(0.54, 0.78, 0.64), 2.0)
        inst.play_note(
            sec3[2],
            Envelope.from_levels_and_durations([0.56, 0.84], [1.0], [1.3]),
            2.0,
        )

        # Launch Ramp (36..38): Continuous synchronized +12 semitone octave pitch-bend glissando!
        wait_until(36.0)
        inst.play_note(
            Envelope.from_levels_and_durations([gliss_base, gliss_base + 12.0], [1.0], [1.3]),
            Envelope.from_levels_and_durations([0.34, 0.92], [1.0], [1.7]),
            2.0,
        )

        # THE GRAND CLIMAX (38..44)
        wait_until(38.0)
        inst.play_note(climax[0], bow_swell(0.76, 0.88, 0.72, 0.45), 2.0)
        inst.play_note(climax[1], bow_swell(0.70, 0.84, 0.70), 1.0)
        inst.play_note(climax[2], bow_swell(0.70, 0.84, 0.68), 1.0)
        inst.play_note(climax[3], bow_swell(0.68, 0.82, 0.66), 1.0)
        inst.play_note(climax[4], bow_swell(0.70, 0.60, 0.42), 1.0)

        # Section IV: Pure open-fifth harmonic cushion fading al niente (end at 49.4)
        wait_until(44.0)
        inst.play_note(coda_p, fade_niente(0.46, 0.28, 0.040), 5.4)

    fork(
        run_voice,
        args=(
            str_hi,
            (69.0, 74.0),
            (71.0, 74.0, 76.0),
            (74.0, 76.0, 76.0),
            69.0,
            (80.0, 78.0, 81.0, 78.0, 79.0),
            62.0,
        ),
    )
    fork(
        run_voice,
        args=(
            str_mid,
            (62.0, 66.0),
            (66.0, 67.0, 71.0),
            (66.0, 67.0, 67.0),
            64.0,
            (74.0, 73.0, 74.0, 71.0, 74.0),
            H[3],
        ),
    )
    fork(
        run_voice,
        args=(
            str_lo,
            (50.0, 50.0),
            (55.0, 52.0, 57.0),
            (46.0, 48.0, 49.0),
            57.0,
            (50.0, 49.0, 47.0, 43.0, 45.0),
            38.0,
        ),
    )
    wait_for_children_to_finish()


def part_clockwork_marimba(mar) -> None:
    """
    Stereo-right perpetual clockwork engine driven by Barlow's 3+3+2+2 metric indispensability.
    """
    wait_until(8.0)

    bars_5_4 = [
        # Bar 1 (8..13): Dmaj9(#11)
        [62, 69, 66, 64, 73, 69, 68, 76, 69, 78],
        # Bar 2 (13..18): Bm11
        [59, 66, 62, 64, 69, 66, 73, 69, 74, 76],
        # Bar 3 (18..23): Gmaj9(#11)
        [55, 62, 66, 67, 71, 66, 73, 69, 74, 78],
        # Bar 4 (23..28): Em9 (6 pulses) -> A13sus4 (4 pulses)
        [52, 59, 64, 67, 71, 66, 57, 64, 71, 76],
    ]

    for bar_idx, notes in enumerate(bars_5_4):
        surge = 0.03 * bar_idx
        for i, pitch in enumerate(notes):
            w = IND_3322[i]
            vol = min(0.92, 0.34 + 0.46 * w + surge)
            artic = "tenuto" if w >= 0.65 else "staccato"
            mar.play_note(pitch, vol, 0.5, artic)

    # Section III: 16th-note driving motor across Bar 5 (Bbmaj7#11#5) & Bar 6 (Cmaj9#11 -> A7sus4)
    wait_until(28.0)
    bar5_16ths = [58, 62, 66, 69, 72, 69, 66, 62, 66, 69, 74, 76, 78, 76, 74, 69]
    for i, p in enumerate(bar5_16ths):
        accent = 0.14 if (i % 4 == 0) else (0.06 if (i % 2 == 0) else 0.0)
        mar.play_note(p, 0.52 + accent + 0.01 * i, 0.25)

    wait_until(32.0)
    bar6_16ths = [60, 64, 67, 71, 74, 78, 74, 71, 61, 67, 69, 74, 76, 79, 81, 85]
    for i, p in enumerate(bar6_16ths):
        accent = 0.14 if (i % 4 == 0) else 0.04
        mar.play_note(p, min(0.94, 0.56 + accent + 0.014 * i), 0.25)

    # Climax rhythmic sparkle (38..44)
    wait_until(38.0)
    climax_eighths = [62, 69, 74, 78, 61, 69, 66, 74, 55, 62, 69, 74]
    for i, p in enumerate(climax_eighths):
        mar.play_note(p, 0.72 if (i % 2 == 0) else 0.54, 0.5)

    # Section IV: Decelerating clockwork watch winding gently to rest (44.0..47.2)
    wait_until(44.0)
    coda_pulses = [(62, 0.5, 0.44), (69, 0.5, 0.34), (66, 0.5, 0.30), (68, 0.65, 0.24), (69, 0.85, 0.16)]
    for p, d, vol in coda_pulses:
        mar.play_note(p, vol, d)


def part_pizzicato(pizz) -> None:
    """Crisp Aksak 3+3+2+2 pizzicato skeleton interlocking with Marimba and Harp."""
    wait_until(8.0)
    aksak_bars = [
        # (pitch_or_chord, dur, vol) summing to 5.0 beats (1.5 + 1.5 + 1.0 + 1.0)
        [(50, 1.5, 0.72), (57, 1.5, 0.62), (66, 1.0, 0.66), (64, 1.0, 0.68)],
        [(47, 1.5, 0.72), (54, 1.5, 0.62), (62, 1.0, 0.66), (61, 1.0, 0.68)],
        [(43, 1.5, 0.74), (50, 1.5, 0.64), (59, 1.0, 0.68), (62, 1.0, 0.70)],
        [(40, 1.5, 0.76), (47, 1.5, 0.68), (45, 1.0, 0.78), (57, 1.0, 0.84)],
    ]
    for bar in aksak_bars:
        for p, d, vol in bar:
            pizz.play_note(p, vol, d)

    # Section III urgent quarter/eighth pulse
    wait_until(28.0)
    for p, d, vol in [
        (46, 1.0, 0.80), (58, 1.0, 0.68), (62, 1.0, 0.72), (66, 1.0, 0.76),
        (48, 1.0, 0.82), (60, 1.0, 0.74), (49, 0.5, 0.80), (57, 0.5, 0.78), (61, 0.5, 0.84), (69, 0.5, 0.88),
    ]:
        pizz.play_note(p, vol, d)

    # Section IV quiet final plucks
    wait_until(44.0)
    for p, d, vol in [(50, 1.5, 0.44), (57, 1.5, 0.30), (62, 1.5, 0.18)]:
        pizz.play_note(p, vol, d)


def part_harp(harp) -> None:
    # --- SECTION I: Spectral Overtone Arpeggio ---
    # Use partials 2, 3, 4, 6, 8, 9, 12, 16 (pure integers near 12-TET so overlapping rings stay crystal-pure)
    intro_arp = [50.0, 57.02, 62.0, 69.02, 74.0, 76.039, 81.02, 86.0]
    for idx, p in enumerate(intro_arp):
        harp.play_note(p, 0.36 + 0.04 * idx, 0.42)
    wait_until(6.2)
    for p, vol in [(62.0, 0.46), (66.0, 0.54), (69.0, 0.62), (73.0, 0.70), (76.0, 0.76), (80.0, 0.82)]:
        harp.play_note(p, vol, 0.3)

    # --- SECTION II: Stereo-Left Hocket with Marimba ---
    wait_until(8.0)
    harp_bars = [
        # Each bar: 10 eighth slots (None = rest for crisp stereo hocket!)
        [74, None, 80, 81, None, 78, 85, None, 80, 86],
        [71, None, 78, 81, None, 76, 83, None, 78, 85],
        [67, None, 74, 78, None, 81, 85, None, 83, 86],
        [64, None, 71, 74, None, 78, 76, 79, 81, 85],
    ]
    for bar_idx, slots in enumerate(harp_bars):
        for i, p in enumerate(slots):
            if p is None:
                wait(0.5)
            else:
                w = IND_3322[i]
                harp.play_note(p, min(0.88, 0.44 + 0.34 * w + 0.03 * bar_idx), 0.5)

    # --- SECTION III: Sweeping Arpeggios & Feathered 3-Octave Glissando ---
    wait_until(28.0)
    for p in [58, 62, 66, 69, 74, 76, 81, 86]:
        harp.play_note(p, 0.68, 0.5)
    wait_until(32.0)
    for p in [60, 64, 67, 71, 74, 78, 61, 69, 76, 81]:
        harp.play_note(p, 0.74, 0.4)

    # Launch Ramp (36.0..37.96): True feathered-beam harp glissando across 16 D-Lydian degrees!
    wait_until(36.0)

    def harp_feathered_gliss() -> None:
        set_rate(0.82)
        set_rate_target(2.55, Moment.at_beat(3.3))
        gliss_pitches = [D_LYDIAN[i] - 12.0 for i in range(16)]  # D3 up to E5+
        for idx, p in enumerate(gliss_pitches):
            harp.play_note(p, 0.48 + 0.03 * idx, 0.2)

    fork(harp_feathered_gliss)
    wait_for_children_to_finish()

    # Grand Climax Waves (38..44)
    wait_until(38.0)
    climax_arp = [
        50, 57, 62, 66, 69, 73, 76, 80,
        49, 57, 61, 66, 47, 54, 59, 66,
        43, 50, 55, 62, 45, 52, 57, 64,
    ]
    for idx, p in enumerate(climax_arp):
        harp.play_note(p, 0.78 if (idx % 4 == 0) else 0.62, 0.25)

    # --- SECTION IV: Decelerating Child-Clock Harmonic Cascade (44.2..48.6) ---
    wait_until(44.2)

    def harp_coda_cascade() -> None:
        set_rate(1.50)
        set_rate_target(0.72, Moment.at_beat(4.5))
        coda_notes = [50.0, 57.02, 62.0, 69.02, 74.0, 76.039, 81.02, 86.0, 93.02]
        for idx, p in enumerate(coda_notes):
            vol = max(0.14, 0.52 - 0.042 * idx)
            harp.play_note(p, vol, 0.5)

    fork(harp_coda_cascade)
    wait_for_children_to_finish()


def part_celesta(cel) -> None:
    # Section I: High pure spectral bells (11th & 15th & 16th partials)
    wait_until(1.8)
    cel.play_note(H[11], 0.44, 1.4)
    cel.play_note(H[15], 0.46, 1.4)
    cel.play_note(86.0, 0.52, 1.6)

    # Section II: Delicate Aksak upper prism accents on group heads (1.5 & 4.0 of each 5/4 bar)
    for bar_start, c1, c2 in [
        (8.0, [80, 86], [81, 85]),
        (13.0, [78, 83], [81, 86]),
        (18.0, [78, 86], [80, 85]),
        (23.0, [79, 86], [81, 88]),
    ]:
        wait_until(bar_start + 1.5)
        cel.play_chord(c1, 0.46, 1.0)
        wait_until(bar_start + 4.0)
        cel.play_chord(c2, 0.52, 1.0)

    # Section III: Sparkling climax bells
    wait_until(28.0)
    cel.play_chord([81, 86], 0.60, 2.0)
    cel.play_chord([84, 90], 0.62, 2.0)
    cel.play_chord([83, 88], 0.64, 2.0)
    cel.play_chord([85, 91], 0.68, 2.0)

    wait_until(38.0)
    for p, d, vol in [
        ([86, 93], 1.5, 0.74),
        (92, 0.5, 0.66),
        ([85, 90], 1.0, 0.70),
        ([86, 93], 1.0, 0.68),
        ([83, 90], 1.0, 0.64),
        ([81, 88], 1.0, 0.58),
    ]:
        if isinstance(p, list):
            cel.play_chord(p, vol, d)
        else:
            cel.play_note(p, vol, d)

    # Section IV: Final crystalline pure-harmonic prism drop
    wait_until(45.8)
    cel.play_note(H[11], 0.34, 1.2)
    cel.play_note(H[15], 0.28, 1.2)
    cel.play_note(86.0, 0.22, 1.4)


def part_piano(pno) -> None:
    # Section I: Deep fundamental D2+D3 resonance
    pno.play_chord([38, 50], 0.54, 4.5)
    wait_until(6.5)
    pno.play_chord([45, 57, 64], 0.58, 1.5)

    # Section II: Aksak downbeat bass + Ravel-like sparkling bell chords at +1.5 and +4.0
    bar_harmony = [
        (8.0, [38, 50], [69, 73, 76, 80], [66, 73, 78]),
        (13.0, [35, 47], [66, 69, 73, 76], [62, 69, 74]),
        (18.0, [31, 43], [66, 71, 74, 78], [67, 73, 78]),
        (23.0, [28, 40], [64, 67, 71, 74], [33, 45, 64, 71, 76]),
    ]
    for b_start, bass, ch1, ch2 in bar_harmony:
        wait_until(b_start)
        pno.play_chord(bass, 0.64, 1.5)
        pno.play_chord(ch1, 0.50, 1.5, "staccato")
        wait(1.0)
        pno.play_chord(ch2, 0.60, 1.0)

    # Section III: Dramatic harmonic pillars & Climax concert-grand resonance
    wait_until(28.0)
    pno.play_chord([34, 46, 58, 66, 69], 0.78, 2.0)
    pno.play_chord([46, 62, 66, 72, 76], 0.74, 2.0)
    pno.play_chord([36, 48, 60, 67, 71, 78], 0.82, 2.0)
    pno.play_chord([37, 49, 57, 67, 73, 79], 0.86, 2.0)

    # Launch Ramp octave bass crescendo
    wait_until(36.0)
    for i, p in enumerate([[33, 45], [35, 47], [37, 49], [33, 45]]):
        pno.play_chord(p, 0.68 + 0.07 * i, 0.5)

    # Grand Climax (38..44)
    wait_until(38.0)
    pno.play_chord([26, 38, 50, 66, 73, 76, 80], 0.90, 2.0)
    pno.play_chord([37, 49, 64, 69, 73, 78], 0.82, 1.0)
    pno.play_chord([35, 47, 62, 66, 73, 78], 0.82, 1.0)
    pno.play_chord([31, 43, 59, 66, 73, 78], 0.80, 1.0)
    pno.play_chord([33, 45, 62, 69, 74, 79], 0.78, 1.0)

    # Section IV: Warm deep D2+D3+A3 pedal resonance
    wait_until(44.0)
    pno.play_chord([38, 50, 57], 0.50, 4.8)


def part_timpani(timp) -> None:
    # Section I: Soft D2 fundamental & thrilling A2 crescendo roll into Section II
    timp.play_note(38, 0.44, 2.0)
    wait_until(6.0)
    play_timpani_roll(timp, 45, 2.0, 0.16, 0.80, subdiv=0.125)
    timp.play_note(50, 0.76, 1.0)

    # Section II: Bar 4 dominant preparation roll
    wait_until(26.0)
    play_timpani_roll(timp, 45, 2.0, 0.22, 0.82, subdiv=0.125)

    # Section III: Bb2 deceptive impact, C3 lift, & thundering Launch Ramp roll
    wait_until(28.0)
    timp.play_note(46, 0.82, 2.0)
    wait_until(32.0)
    timp.play_note(48, 0.84, 2.0)
    timp.play_note(49, 0.80, 2.0)

    wait_until(36.0)
    play_timpani_roll(timp, 45, 2.0, 0.28, 0.94, subdiv=0.125)

    # Grand Climax impacts (38..44)
    wait_until(38.0)
    timp.play_note(38, 0.94, 2.0)
    wait_until(42.0)
    timp.play_note(43, 0.78, 1.0)
    play_timpani_roll(timp, 45, 1.0, 0.48, 0.72, subdiv=0.125)

    # Section IV: Gentle D2 heartbeat settling to silence
    wait_until(44.0)
    timp.play_note(38, 0.52, 2.0)


def part_orch_perc(perc) -> None:
    """GS Orchestra Kit (bank=128, prog=48): 36=Gran Cassa, 54=Tambourine, 57=Piatti, 81=Open Triangle, 84=Bell Tree."""
    # Section I: Shimmering spectral awakening
    perc.play_chord([36, 81, 84], 0.36, 1.5)

    # Section II: Crisp triangle arrival at Beat 8, subtle tambourine/triangle dance in Bars 3-4
    wait_until(8.0)
    perc.play_note(81, 0.48, 1.0)

    for b_start in [18.0, 23.0]:
        wait_until(b_start)
        perc.play_note(81, 0.42, 1.5)
        perc.play_note(54, 0.36, 1.5)
        perc.play_note(54, 0.38, 1.0)
        perc.play_note(81, 0.44, 1.0)

    # Section III: Dramatic Gran Cassa + Triangle on Bb shift (28.0) & Grand Climax Piatti + Gran Cassa (38.0)
    wait_until(28.0)
    perc.play_chord([36, 81], 0.56, 2.0)
    wait_until(32.0)
    perc.play_note(54, 0.48, 1.0)

    wait_until(38.0)
    perc.play_note(36, 0.78, 1.0, blocking=False)
    perc.play_note(57, 0.54, 2.0)

    # Section IV: Final delicate Bell Tree + Open Triangle prism shimmer (at 44.0 so tail decays well before 30s)
    wait_until(44.0)
    perc.play_chord([81, 84], 0.30, 2.0)


# ---------------------------------------------------------------------------
# Master Session Assembly & Rendering
# ---------------------------------------------------------------------------

def build_and_render() -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    s = Session(tempo=80.0)
    s.fast_forward_to_beat(1000.0)

    vln = s.new_silent_part("Solo Violin")
    vc = s.new_silent_part("Solo Cello")
    fl = s.new_silent_part("Flute")
    hn1 = s.new_silent_part("Horn 1")
    hn2 = s.new_silent_part("Horn 2")
    str_hi = s.new_silent_part("Strings I")
    str_mid = s.new_silent_part("Strings II")
    str_lo = s.new_silent_part("Strings Bass")
    pizz = s.new_silent_part("Pizzicato")
    harp = s.new_silent_part("Harp")
    mar = s.new_silent_part("Marimba")
    cel = s.new_silent_part("Celesta")
    pno = s.new_silent_part("Piano")
    timp = s.new_silent_part("Timpani")
    perc = s.new_silent_part("Orch Perc")

    s.start_transcribing()

    # Sculpted continuous master tempo curve across all 4 sections (~26.1s score + ~1.4s tail = ~27.5s)
    s.set_tempo_targets(
        tempo_targets=[86.0, 140.0, 145.0, 150.0, 146.0, 104.0, 88.0, 66.0],
        whens=[Moment.at_beat(b) for b in [4.0, 8.0, 18.0, 28.0, 36.0, 38.0, 44.0, 50.0]],
        curve_shapes=[0.0, 0.8, 0.0, 0.3, 0.0, -0.6, 0.0, 0.4],
    )

    s.fork(part_solo_violin, args=(vln,))
    s.fork(part_solo_cello, args=(vc,))
    s.fork(part_flute, args=(fl,))
    s.fork(part_horns, args=(hn1, hn2))
    s.fork(part_divisi_strings, args=(str_hi, str_mid, str_lo))
    s.fork(part_clockwork_marimba, args=(mar,))
    s.fork(part_pizzicato, args=(pizz,))
    s.fork(part_harp, args=(harp,))
    s.fork(part_celesta, args=(cel,))
    s.fork(part_piano, args=(pno,))
    s.fork(part_timpani, args=(timp,))
    s.fork(part_orch_perc, args=(perc,))

    s.wait_for_children_to_finish()
    score_end_sec = s.time
    perf = s.stop_transcribing()

    print(f"Transcribed 50-beat SCAMP performance (score note-end = {score_end_sec:.3f}s)")

    presets = {
        "Solo Violin": "Violin",
        "Solo Cello": "Cello",
        "Flute": "Flute",
        "Horn 1": "French Horn",
        "Horn 2": "French Horn",
        "Strings I": "String Ensemble 1",
        "Strings II": "String Ensemble 1",
        "Strings Bass": "String Ensemble 1",
        "Pizzicato": "Pizzicato Strings",
        "Harp": "Orchestral Harp",
        "Marimba": "Marimba",
        "Celesta": "Celesta",
        "Piano": "Acoustic Grand",
        "Timpani": "Timpani",
        "Orch Perc": (128, 48),
    }

    pan = {
        "Solo Violin": -0.34,
        "Solo Cello": 0.36,
        "Flute": -0.48,
        "Horn 1": -0.26,
        "Horn 2": 0.44,
        "Strings I": -0.62,
        "Strings II": -0.16,
        "Strings Bass": 0.56,
        "Pizzicato": 0.52,
        "Harp": -0.72,
        "Marimba": 0.70,
        "Celesta": -0.76,
        "Piano": 0.12,
        "Timpani": -0.14,
        "Orch Perc": 0.06,
    }

    gain_db = {
        "Solo Violin": 2.1,
        "Solo Cello": 2.2,
        "Flute": 1.2,
        "Horn 1": 0.3,
        "Horn 2": 0.1,
        "Strings I": -2.6,
        "Strings II": -3.0,
        "Strings Bass": -2.6,
        "Pizzicato": 1.0,
        "Harp": 1.4,
        "Marimba": 0.9,
        "Celesta": 0.8,
        "Piano": -1.0,
        "Timpani": 0.7,
        "Orch Perc": -0.4,
    }

    info = render_performance(
        perf,
        str(MP3_PATH),
        midi_path=str(MID_PATH),
        presets=presets,
        pan=pan,
        gain_db=gain_db,
        pitch_bend_range=12,
    )
    return info


if __name__ == "__main__":
    result = build_and_render()
    print("Render Summary:", result)
