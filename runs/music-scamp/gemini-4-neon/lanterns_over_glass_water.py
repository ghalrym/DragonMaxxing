"""
Lanterns Over Glass Water
=========================
A ~28-second chamber-cinematic miniature in Db Major / Db Lydian for Solo Violin,
Solo Cello, French Horn, 4-desk Stereo String Section, Pizzicato Strings, Piano,
Orchestral Harp, Celesta, Timpani, and delicate Percussion.

Showcases SCAMP's expressive capabilities:
- Continuous pitch envelopes for lyrical portamento slides and refined delayed vibrato
- Continuous volume envelopes (messa di voce swells and tapered phrasing) on solo
  strings, French horn, and each independent orchestral string desk
- Smooth tempo rubato curves via `set_tempo_target`
- Polyphonic concurrent forks with pedaled piano resonance, sweeping harp glissandi,
  and 4-against-3 pizzicato cross-rhythms
"""

import math
import os
from scamp import Session, Envelope, wait, fork, current_clock
from clockblocks import Moment
from render_scamp import render_performance

OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/gemini-4-neon"
MP3_PATH = os.path.join(OUT_DIR, "lanterns_over_glass_water.mp3")
MID_PATH = os.path.join(OUT_DIR, "lanterns_over_glass_water.mid")


def make_vibrato_pitch_env(
    target_pitch: float,
    dur: float,
    from_pitch: float | None = None,
    slide_dur: float = 0.0,
    vib_depth: float = 0.055,
    vib_rate_beats: float = 2.15,
    vib_delay: float = 0.28,
    end_bend: float = 0.0,
) -> Envelope | float:
    """
    Build a refined continuous SCAMP pitch Envelope matching exact duration `dur` (beats):
    - Optional smooth S-curve portamento slide from `from_pitch` over `slide_dur`
    - Pure intonation settle, then delicate delayed sine vibrato (±5-7 cents)
    - Optional subtle expressive inflection toward the tail
    """
    if dur <= 0.30 and from_pitch is None and abs(end_bend) < 1e-4:
        return target_pitch

    step = 0.04  # 25 points per beat -> silky smooth continuous pitch curves
    n_steps = max(4, int(round(dur / step)))
    dt = dur / n_steps

    levels = []
    durations = []
    actual_slide = min(slide_dur, dur * 0.38) if from_pitch is not None else 0.0

    for i in range(n_steps + 1):
        t = i * dt
        if from_pitch is not None and actual_slide > 1e-4 and t < actual_slide:
            u = t / actual_slide
            s_curve = u * u * (3.0 - 2.0 * u)
            p = from_pitch + (target_pitch - from_pitch) * s_curve
        else:
            p = target_pitch

        if vib_depth > 0 and dur >= 0.55 and t > max(actual_slide, vib_delay):
            vib_t = t - max(actual_slide, vib_delay)
            ramp_in = min(1.0, vib_t / 0.42)
            ramp_out = min(1.0, max(0.0, (dur - t) / 0.22))
            amp = vib_depth * ramp_in * ramp_out
            p += amp * math.sin(2.0 * math.pi * vib_rate_beats * vib_t)

        if abs(end_bend) > 1e-4 and t > dur * 0.68:
            u = (t - dur * 0.68) / (dur * 0.32)
            p += end_bend * (u * u)

        levels.append(p)
        if i < n_steps:
            durations.append(dt)

    return Envelope.from_levels_and_durations(levels, durations)


def make_swell_vol_env(
    start_vol: float,
    peak_vol: float,
    end_vol: float,
    dur: float,
    peak_pos: float = 0.48,
) -> Envelope:
    """Smooth dynamic phrasing envelope (attack -> swell -> taper) over `dur` beats."""
    t1 = max(0.03, dur * peak_pos)
    t2 = max(0.03, dur - t1)
    scale = dur / (t1 + t2)
    return Envelope.from_levels_and_durations(
        [start_vol, peak_vol, end_vol],
        [t1 * scale, t2 * scale],
        curve_shapes=[-1.2, 1.2],
    )


def play_pedaled_note(part, pitch: float, vol: float, sustain_dur: float):
    """Fire a non-blocking ringing note (simulating sustain pedal / harp resonance)."""
    part.play_note(pitch, vol, sustain_dur, blocking=False)


def play_rolled_chord(
    part,
    pitches: list[float],
    vols: list[float] | float,
    sustain_dur: float,
    spread: float,
):
    """Play an expressive rolled chord asynchronously without clipping child notes."""
    def _roll():
        n = len(pitches)
        for idx, pitch in enumerate(pitches):
            v = vols[idx] if isinstance(vols, list) else vols
            rem = max(0.25, sustain_dur - idx * spread)
            part.play_note(pitch, v, rem, blocking=False)
            if idx < n - 1 and spread > 0:
                wait(spread)
        current_clock().wait_for_children_to_finish()
    fork(_roll)


def compose():
    # Base tempo in 3/4: 16 bars = 48 beats (~26.7s musical length + 1.6s tail -> ~28.3s)
    s = Session(tempo=106)
    s.fast_forward_to_beat(1000)

    # Declare 13 parts (all fit cleanly inside 16 GM MIDI channels)
    piano = s.new_silent_part("Piano")
    harp = s.new_silent_part("Harp")
    cello = s.new_silent_part("Solo Cello")
    violin = s.new_silent_part("Solo Violin")
    str_low = s.new_silent_part("Strings Bass")
    str_ten = s.new_silent_part("Strings Tenor")
    str_alt = s.new_silent_part("Strings Alto")
    str_sop = s.new_silent_part("Strings Soprano")
    pizz = s.new_silent_part("Pizzicato Strings")
    horn = s.new_silent_part("French Horn")
    celesta = s.new_silent_part("Celesta")
    timpani = s.new_silent_part("Timpani")
    perc = s.new_silent_part("Percussion")

    s.start_transcribing()

    # ------------------------------------------------------------------
    # 1. PIANO: Rippling barcarolle arpeggios & resonant rolled voicings
    # ------------------------------------------------------------------
    def piano_part():
        bar_patterns = [
            # Bar 1: Dbmaj9 (warm, crystalline opening water ripples)
            ([37, 44, 51, 53, 60, 56], 0.54),
            # Bar 2: Bbm9
            ([34, 41, 48, 49, 56, 53], 0.52),
            # Bar 3: Gbmaj9#11
            ([30, 37, 42, 46, 48, 53], 0.54),
            # Bar 4: Ab13sus4 -> Ab7(add13)
            ([32, 39, 42, 46, 49, 48], 0.56),
            # Bar 5: Dbmaj9 (brighter, lifted)
            ([37, 44, 51, 53, 60, 63], 0.58),
            # Bar 6: Fm9 (luminous G natural 9th!)
            ([41, 48, 55, 56, 63, 60], 0.60),
            # Bar 7: Gbmaj9#11
            ([42, 49, 54, 58, 60, 65], 0.64),
            # Bar 8: Ebm9 (1.5b) -> Ab13sus4 (1.5b)
            ([39, 46, 54, 44, 51, 60], 0.66),
        ]

        for bar_idx, (notes, base_v) in enumerate(bar_patterns):
            shape = [1.06, 0.78, 0.86, 0.94, 0.88, 0.76]
            for i, pitch in enumerate(notes):
                if bar_idx == 7:
                    seg_pos = i % 3
                    rem = max(0.35, 1.44 - seg_pos * 0.5)
                else:
                    rem = max(0.40, 2.92 - i * 0.5)
                play_pedaled_note(piano, pitch, base_v * shape[i], rem)
                if i == 0 and bar_idx in (4, 5, 6):
                    play_pedaled_note(piano, pitch - 12, base_v * 0.82, 2.90)
                if bar_idx == 0 and i == 4:
                    play_pedaled_note(piano, 72, 0.34, 0.92)
                wait(0.5)

        # Bars 9-12: Climax! Full rolled bass + cascading arpeggios
        climax_bars = [
            ([34, 41, 46], [49, 56, 60, 65, 68, 60], 0.74),  # Bar 9: Bbm9
            None,                                             # Bar 10: Abm9 -> Db13
            ([30, 37, 42], [46, 53, 56, 60, 65, 68], 0.76),  # Bar 11: Gbmaj9#11
            ([30, 37, 42], [45, 49, 53, 57, 61, 53], 0.64),  # Bar 12: Gbm(maj7)
        ]

        for b_idx, data in enumerate(climax_bars):
            if b_idx == 1:
                play_rolled_chord(piano, [32, 39, 44], [0.70, 0.60, 0.62], 1.44, 0.025)
                for idx, (p, v) in enumerate([(47, 0.60), (51, 0.64), (54, 0.62)]):
                    play_pedaled_note(piano, p, v, max(0.35, 1.44 - idx * 0.5))
                    wait(0.5)
                play_rolled_chord(piano, [37, 44, 47], [0.70, 0.62, 0.60], 1.44, 0.025)
                for idx, (p, v) in enumerate([(51, 0.62), (53, 0.66), (58, 0.64)]):
                    play_pedaled_note(piano, p, v, max(0.35, 1.44 - idx * 0.5))
                    wait(0.5)
            else:
                bass, arp, bv = data
                play_rolled_chord(piano, bass, [bv, bv * 0.85, bv * 0.88], 2.90, 0.025)
                shape = [0.82, 0.88, 0.94, 1.0, 0.90, 0.76]
                for i, p in enumerate(arp):
                    rem = max(0.40, 2.92 - i * 0.5)
                    if i == 5 and p in arp[:5]:
                        rem = 0.42
                    elif i < 5 and p == arp[5]:
                        rem = min(rem, (5 - i) * 0.5 - 0.05)
                    play_pedaled_note(piano, p, bv * shape[i], rem)
                    wait(0.5)

        # Bar 13: Dbmaj9/F
        play_rolled_chord(piano, [29, 41, 48], [0.52, 0.46, 0.44], 2.90, 0.03)
        arp13 = [51, 56, 60, 61, 63, 60]
        for i, p in enumerate(arp13):
            rem = max(0.40, 2.92 - i * 0.5)
            if i == 2:
                rem = 1.45
            play_pedaled_note(piano, p, 0.44 * (1.0 - 0.05 * i), rem)
            wait(0.5)

        # Bar 14: Ebm11 (1.5b) -> Ab13sus4 (1.5b)
        play_rolled_chord(piano, [39, 46], [0.46, 0.42], 1.44, 0.03)
        for idx, (p, v) in enumerate([(49, 0.42), (54, 0.44), (56, 0.40)]):
            play_pedaled_note(piano, p, v, max(0.35, 1.44 - idx * 0.5))
            wait(0.5)
        play_rolled_chord(piano, [32, 39], [0.44, 0.40], 1.44, 0.03)
        for idx, (p, v) in enumerate([(46, 0.40), (49, 0.42), (53, 0.38)]):
            play_pedaled_note(piano, p, v, max(0.35, 1.44 - idx * 0.5))
            wait(0.5)

        # Bars 15-16 (beats 42-47.4): Final spacious rolled Dbmaj9 chord
        play_rolled_chord(
            piano,
            [25, 37, 44, 51, 53, 60, 63, 68],
            [0.50, 0.48, 0.44, 0.42, 0.44, 0.42, 0.40, 0.38],
            5.4,
            0.06,
        )
        current_clock().wait_for_children_to_finish()

    # ------------------------------------------------------------------
    # 2. SOLO CELLO: Soulful opening melody, warm counter-melody, deep anchor
    # ------------------------------------------------------------------
    def cello_part():
        def sing(pitch, dur, v_start, v_peak, v_end, prev=None, slide=0.0, vib=0.05, bend=0.0):
            pe = make_vibrato_pitch_env(
                pitch, dur, from_pitch=prev, slide_dur=slide,
                vib_depth=vib, vib_rate_beats=2.0, vib_delay=0.28, end_bend=bend,
            )
            ve = make_swell_vol_env(v_start, v_peak, v_end, dur, peak_pos=0.45)
            cello.play_note(pe, ve, dur)

        wait(0.5)
        sing(53, 0.5, 0.34, 0.48, 0.44, vib=0.0)
        sing(56, 1.0, 0.46, 0.62, 0.56, prev=53.8, slide=0.14, vib=0.045)
        sing(60, 1.0, 0.54, 0.68, 0.60, prev=57.2, slide=0.16, vib=0.05)

        # Bar 2 (Bbm9)
        sing(61, 1.5, 0.60, 0.72, 0.58, prev=60.2, slide=0.10, vib=0.055)
        sing(60, 0.5, 0.54, 0.56, 0.48, vib=0.0)
        sing(56, 1.0, 0.50, 0.58, 0.44, vib=0.04)

        # Bar 3 (Gbmaj9#11)
        sing(58, 1.0, 0.48, 0.64, 0.60, prev=56.5, slide=0.14, vib=0.045)
        sing(60, 1.0, 0.58, 0.70, 0.66, vib=0.05)
        sing(63, 1.0, 0.64, 0.76, 0.68, prev=61.0, slide=0.15, vib=0.06)

        # Bar 4 (Ab13sus4 -> Ab7)
        sing(61, 1.5, 0.64, 0.70, 0.56, vib=0.055)
        sing(60, 1.5, 0.54, 0.58, 0.38, prev=60.8, slide=0.12, vib=0.045)

        # Bars 5-8: Lyrical bass/tenor counter-melody beneath Solo Violin
        sing(49, 2.0, 0.46, 0.60, 0.50, vib=0.04)
        sing(51, 1.0, 0.50, 0.58, 0.54, vib=0.035)

        sing(53, 1.5, 0.54, 0.66, 0.60, vib=0.045)
        sing(55, 0.5, 0.58, 0.62, 0.60, vib=0.0)
        sing(56, 1.0, 0.60, 0.68, 0.58, vib=0.045)

        sing(58, 1.5, 0.58, 0.70, 0.62, vib=0.05)
        sing(56, 0.5, 0.58, 0.60, 0.56, vib=0.0)
        sing(53, 1.0, 0.56, 0.62, 0.56, vib=0.04)

        sing(54, 1.5, 0.58, 0.70, 0.66, vib=0.045)
        sing(56, 0.75, 0.66, 0.74, 0.72, vib=0.035)
        sing(60, 0.75, 0.72, 0.80, 0.78, prev=57.2, slide=0.14, vib=0.045)

        # Bars 9-12: Passionate tenor counterpoint in climax
        sing(61, 1.5, 0.74, 0.84, 0.74, vib=0.055)
        sing(60, 0.5, 0.70, 0.72, 0.68, vib=0.0)
        sing(58, 1.0, 0.68, 0.74, 0.66, vib=0.05)

        sing(59, 1.5, 0.66, 0.76, 0.68, vib=0.055)
        sing(58, 1.5, 0.66, 0.76, 0.70, vib=0.05)

        sing(56, 1.0, 0.68, 0.78, 0.74, vib=0.05)
        sing(58, 1.0, 0.72, 0.82, 0.78, vib=0.055)
        sing(60, 1.0, 0.76, 0.84, 0.76, prev=58.5, slide=0.12, vib=0.055)

        # Bar 12: Gbm(maj7) poignant sigh
        sing(61, 1.5, 0.72, 0.76, 0.58, vib=0.055)
        sing(57, 1.5, 0.58, 0.64, 0.44, prev=59.8, slide=0.18, vib=0.05)

        # Bars 13-16: Duet with Violin settling to calm water
        sing(56, 2.0, 0.48, 0.58, 0.46, prev=56.8, slide=0.14, vib=0.045)
        sing(54, 0.5, 0.44, 0.46, 0.42, vib=0.0)
        sing(53, 0.5, 0.42, 0.46, 0.42, vib=0.0)

        sing(54, 1.5, 0.44, 0.52, 0.44, vib=0.04)
        sing(53, 1.0, 0.42, 0.46, 0.40, vib=0.04)
        sing(51, 0.5, 0.38, 0.40, 0.36, vib=0.0)

        # Bar 15-16: Deep warm resolution Db3 fading seamlessly to silence
        sing(49, 5.2, 0.40, 0.50, 0.04, prev=50.5, slide=0.22, vib=0.04)

    # ------------------------------------------------------------------
    # 3. SOLO VIOLIN: Soaring singing lead (enters Bar 5, peaks Bar 11)
    # ------------------------------------------------------------------
    def violin_part():
        def sing(pitch, dur, v_start, v_peak, v_end, prev=None, slide=0.0, vib=0.06, bend=0.0):
            pe = make_vibrato_pitch_env(
                pitch, dur, from_pitch=prev, slide_dur=slide,
                vib_depth=vib, vib_rate_beats=2.2, vib_delay=0.26, end_bend=bend,
            )
            ve = make_swell_vol_env(v_start, v_peak, v_end, dur, peak_pos=0.46)
            violin.play_note(pe, ve, dur)

        wait(12.0)

        # Bar 5 (Dbmaj9): Radiant entrance with tender portamento leap up a sixth!
        sing(68, 0.5, 0.38, 0.54, 0.52, vib=0.0)
        sing(77, 1.5, 0.54, 0.76, 0.66, prev=71.0, slide=0.20, vib=0.06)
        sing(75, 0.5, 0.60, 0.62, 0.56, vib=0.0)
        sing(72, 0.5, 0.54, 0.58, 0.52, vib=0.0)

        # Bar 6 (Fm9): Luminous G5 (9th of Fm9!)
        sing(75, 1.0, 0.56, 0.68, 0.62, vib=0.05)
        sing(79, 1.0, 0.64, 0.78, 0.68, prev=76.0, slide=0.14, vib=0.06)
        sing(75, 0.5, 0.60, 0.62, 0.56, vib=0.0)
        sing(72, 0.5, 0.54, 0.56, 0.50, vib=0.0)

        # Bar 7 (Gbmaj9#11): Climbing into light
        sing(73, 0.5, 0.54, 0.60, 0.58, vib=0.0)
        sing(77, 1.0, 0.60, 0.74, 0.70, prev=74.2, slide=0.14, vib=0.055)
        sing(80, 1.0, 0.68, 0.80, 0.76, prev=77.8, slide=0.14, vib=0.06)
        sing(82, 0.5, 0.74, 0.80, 0.76, vib=0.0)

        # Bar 8 (Ebm9 -> Ab13sus4): Buoyant anticipation before climax
        sing(80, 0.5, 0.72, 0.74, 0.68, vib=0.0)
        sing(78, 1.0, 0.66, 0.74, 0.68, vib=0.055)
        sing(77, 0.5, 0.66, 0.72, 0.70, vib=0.0)
        sing(80, 1.0, 0.70, 0.86, 0.84, prev=77.8, slide=0.14, vib=0.06)

        # Bar 9 (Bbm9 — CLIMAX ARRIVAL!): Soaring portamento to luminous C6!
        sing(84.0, 1.5, 0.78, 0.90, 0.80, prev=80.6, slide=0.22, vib=0.065)
        sing(82, 0.5, 0.76, 0.78, 0.72, vib=0.0)
        sing(80, 0.5, 0.72, 0.74, 0.68, vib=0.0)
        sing(77, 0.5, 0.66, 0.70, 0.66, vib=0.0)

        # Bar 10 (Abm9 -> Db13): Soulful modal mixture
        sing(78, 1.5, 0.68, 0.80, 0.70, vib=0.06)
        sing(77, 0.5, 0.66, 0.70, 0.68, vib=0.0)
        sing(80, 0.5, 0.70, 0.76, 0.74, vib=0.0)
        sing(82, 0.5, 0.74, 0.82, 0.80, vib=0.0)

        # Bar 11 (Gbmaj9#11 — RADIANT APEX!): C6 -> ecstatic Db6 peak!
        sing(84.0, 1.0, 0.78, 0.88, 0.84, vib=0.065)
        sing(85.0, 1.0, 0.82, 0.92, 0.84, prev=84.1, slide=0.12, vib=0.07)
        sing(82, 0.5, 0.76, 0.78, 0.72, vib=0.0)
        sing(80, 0.5, 0.72, 0.74, 0.68, vib=0.0)

        # Bar 12 (Gbm(maj7) — POIGNANT TURN): Pure A5 melting smoothly down to Ab5 -> F5
        sing(81.0, 1.5, 0.70, 0.76, 0.56, prev=80.2, slide=0.16, vib=0.055, bend=-0.08)
        sing(80.0, 0.75, 0.56, 0.58, 0.48, prev=80.8, slide=0.14, vib=0.04)
        sing(77.0, 0.75, 0.50, 0.54, 0.42, prev=79.4, slide=0.18, vib=0.04)

        # Bar 13 (Dbmaj9/F): Tender exhale
        sing(75, 1.5, 0.46, 0.58, 0.48, prev=76.4, slide=0.14, vib=0.05)
        sing(73, 0.5, 0.44, 0.46, 0.42, vib=0.0)
        sing(72, 1.0, 0.42, 0.48, 0.38, vib=0.045)

        # Bar 14 (Ebm11 -> Ab13sus4): Soft hopeful lift
        sing(70, 1.5, 0.40, 0.50, 0.44, vib=0.045)
        sing(72, 0.75, 0.44, 0.50, 0.48, vib=0.035)
        sing(75, 0.75, 0.46, 0.54, 0.50, prev=72.6, slide=0.14, vib=0.045)

        # Bars 15-16 (Dbmaj9): Peaceful resolution settling onto Db5
        sing(77, 1.5, 0.48, 0.56, 0.44, prev=75.5, slide=0.16, vib=0.05)
        sing(75, 0.75, 0.42, 0.44, 0.36, vib=0.035)
        sing(73, 3.15, 0.36, 0.44, 0.04, prev=74.6, slide=0.22, vib=0.045)

    # ------------------------------------------------------------------
    # 4. 4-DESK STEREO STRING SECTION: Independent continuous swells!
    # ------------------------------------------------------------------
    string_progression = [
        ([42, 54, 60, 65], 0.14, 0.36, 0.26, 3.0, 0.55),  # Bar 3: Gbmaj9#11
        ([44, 54, 61, 65], 0.24, 0.40, 0.30, 3.0, 0.52),  # Bar 4: Ab13sus4
        ([49, 56, 60, 63], 0.26, 0.46, 0.36, 3.0, 0.50),  # Bar 5: Dbmaj9
        ([48, 56, 60, 67], 0.32, 0.50, 0.40, 3.0, 0.50),  # Bar 6: Fm9
        ([46, 54, 60, 65], 0.36, 0.56, 0.46, 3.0, 0.50),  # Bar 7: Gbmaj9#11
        ([46, 54, 61, 65], 0.42, 0.64, 0.58, 3.0, 0.80),  # Bar 8: Ebm9 -> Ab13sus4
        ([46, 56, 65, 73], 0.54, 0.78, 0.64, 3.0, 0.48),  # Bar 9: Bbm9
        ([47, 54, 59, 68], 0.56, 0.70, 0.60, 1.5, 0.50),  # Bar 10a: Abm9
        ([47, 53, 58, 68], 0.58, 0.74, 0.66, 1.5, 0.50),  # Bar 10b: Db13
        ([42, 54, 60, 70], 0.62, 0.82, 0.68, 3.0, 0.48),  # Bar 11: Gbmaj9#11
        ([42, 53, 57, 69], 0.62, 0.66, 0.34, 3.0, 0.25),  # Bar 12: Gbm(maj7)
        ([41, 51, 56, 65], 0.34, 0.44, 0.28, 3.0, 0.48),  # Bar 13: Dbmaj9/F
        ([46, 54, 56, 61], 0.28, 0.36, 0.24, 1.5, 0.50),  # Bar 14a: Ebm11
        ([44, 54, 58, 61], 0.26, 0.34, 0.22, 1.5, 0.50),  # Bar 14b: Ab13sus4
        ([37, 49, 60, 68], 0.24, 0.42, 0.02, 5.4, 0.32),  # Bars 15-16: Final serene Dbmaj9
    ]

    def make_string_desk(part, voice_idx: int, weight: float, micro_detune: float):
        def _desk():
            wait(6.0)
            for pitches, vs, vp, ve, dur, pk in string_progression:
                pitch = pitches[voice_idx] + micro_detune
                v_env = make_swell_vol_env(vs * weight, vp * weight, ve * weight, dur, peak_pos=pk)
                part.play_note(pitch, v_env, dur)
        return _desk

    # ------------------------------------------------------------------
    # 5. FRENCH HORN: Golden noble counter-line in the climax (Bars 9-13)
    # ------------------------------------------------------------------
    def horn_part():
        def blow(pitch, dur, v_start, v_peak, v_end, prev=None, slide=0.0):
            pe = make_vibrato_pitch_env(
                pitch, dur, from_pitch=prev, slide_dur=slide,
                vib_depth=0.03, vib_rate_beats=1.9, vib_delay=0.40,
            )
            ve = make_swell_vol_env(v_start, v_peak, v_end, dur, peak_pos=0.45)
            horn.play_note(pe, ve, dur)

        wait(24.0)
        blow(65, 1.5, 0.50, 0.74, 0.66)
        blow(68, 1.5, 0.64, 0.80, 0.70, prev=66.5, slide=0.10)
        blow(70, 1.5, 0.68, 0.82, 0.70)
        blow(68, 1.5, 0.66, 0.76, 0.64)
        blow(65, 1.0, 0.62, 0.76, 0.72)
        blow(68, 1.0, 0.70, 0.82, 0.76)
        blow(70, 1.0, 0.74, 0.86, 0.74)
        blow(69, 1.5, 0.68, 0.72, 0.50)
        blow(65, 1.5, 0.50, 0.54, 0.38)
        blow(63, 1.5, 0.38, 0.44, 0.30)
        blow(61, 1.5, 0.30, 0.34, 0.08)

    # ------------------------------------------------------------------
    # 6. ORCHESTRAL HARP: Sweeping glissandi & shimmering water ripples
    # ------------------------------------------------------------------
    def harp_part():
        def gliss(scale_notes, total_dur, v_start, v_end, ring=1.8):
            step = total_dur / len(scale_notes)
            for i, p in enumerate(scale_notes):
                u = i / max(1, len(scale_notes) - 1)
                v = v_start + (v_end - v_start) * u
                play_pedaled_note(harp, p, v, ring)
                wait(step)

        wait(4.5)
        gliss([53, 56, 60, 61, 65], 1.0, 0.38, 0.50, ring=1.6)
        wait(5.0)  # beat 10.5 (mid Bar 4)

        # Bar 4: Iridescent upward glissando into Bar 5!
        gliss(
            [44, 46, 49, 51, 53, 56, 58, 60, 61, 63, 65, 68, 70, 72, 73, 75, 77, 80],
            1.5, 0.42, 0.72, ring=1.9,
        )

        wait(4.5)  # beat 16.5
        gliss([60, 63, 67, 68, 72], 1.0, 0.44, 0.56, ring=1.6)
        wait(5.0)  # beat 22.5 (mid Bar 8)

        # Bar 8: Sweeping crescendo glissando launching Bar 9 Climax!
        gliss(
            [44, 46, 49, 51, 54, 56, 58, 60, 61, 63, 65, 68, 70, 72, 73, 75, 77, 80, 82, 84],
            1.5, 0.48, 0.86, ring=2.0,
        )

        wait(4.5)  # beat 28.5 (Db13)
        gliss([53, 58, 61, 63, 65, 70], 1.2, 0.52, 0.68, ring=1.7)
        wait(4.8)  # beat 34.5 (mid Bar 12, Gbm(maj7))

        # Bar 12: Tender downward Gbm(maj7) cascade melting into Bar 13!
        gliss([73, 69, 65, 61, 57, 53, 49, 45], 1.5, 0.62, 0.38, ring=1.9)

        wait(6.25)  # beat 42.25 (Bar 15)

        # Bar 15: Slow, crystalline rising Dbmaj9 arpeggio
        gliss([49, 56, 63, 65, 72, 75, 80, 84, 85], 2.5, 0.48, 0.32, ring=2.5)
        current_clock().wait_for_children_to_finish()

    # ------------------------------------------------------------------
    # 7. PIZZICATO STRINGS: Buoyant 4-against-3 cross-rhythm pulse (Bars 5-13)
    # ------------------------------------------------------------------
    def pizz_part():
        wait(12.0)
        pizz_bars = [
            ([49, 56, 53, 60], 0.54),  # Bar 5: Dbmaj9
            ([53, 60, 56, 63], 0.56),  # Bar 6: Fm9
            ([54, 58, 60, 65], 0.60),  # Bar 7: Gbmaj9#11
            ([51, 58, 56, 60], 0.64),  # Bar 8: Ebm9 -> Ab13sus4
            ([46, 56, 60, 65], 0.70),  # Bar 9: Bbm9
            ([47, 54, 53, 58], 0.68),  # Bar 10: Abm9 -> Db13
            ([54, 58, 60, 65], 0.72),  # Bar 11: Gbmaj9#11
            ([54, 57, 61, 57], 0.50),  # Bar 12: Gbm(maj7)
        ]
        for pitches, base_v in pizz_bars:
            weights = [1.0, 0.74, 0.88, 0.78]
            for p, w in zip(pitches, weights):
                pizz.play_note(p, base_v * w, 0.25)
                wait(0.50)

        pizz.play_note(53, 0.40, 0.25)
        wait(1.25)
        pizz.play_note(56, 0.30, 0.25)

    # ------------------------------------------------------------------
    # 8. CELESTA: Jewel-like lantern glints & drifting final echo
    # ------------------------------------------------------------------
    def celesta_part():
        wait(2.0)  # Bar 1 beat 2.0
        play_pedaled_note(celesta, 84, 0.44, 1.5)
        wait(0.5)
        play_pedaled_note(celesta, 87, 0.40, 1.7)

        wait(5.5)  # Bar 3 beat 2.0
        play_pedaled_note(celesta, 89, 0.44, 1.4)
        wait(0.5)
        play_pedaled_note(celesta, 84, 0.40, 1.7)

        wait(5.75)  # Bar 5 beat 2.25
        play_pedaled_note(celesta, 92, 0.48, 1.5)
        wait(0.5)
        play_pedaled_note(celesta, 89, 0.44, 1.6)

        wait(9.25)  # Bar 9 beat 0.0
        play_pedaled_note(celesta, 84, 0.60, 1.8)
        wait(0.5)
        play_pedaled_note(celesta, 89, 0.56, 2.0)

        wait(6.5)  # Bar 11 beat 1.0: Crystalline descending cascade over brightest apex!
        for p, v in [(85, 0.64), (84, 0.58), (80, 0.54), (77, 0.50), (75, 0.46), (73, 0.42)]:
            play_pedaled_note(celesta, p, v, 1.7)
            wait(0.30)

        # Bar 15-16 (beats 44.5-47.2): Haunting final drifting lantern echo (Ab6 -> G6 -> F6 -> Db6)
        wait(11.7)
        play_pedaled_note(celesta, 92, 0.44, 1.6)
        wait(0.62)
        play_pedaled_note(celesta, 91, 0.40, 1.5)  # Delicate Lydian G6 lantern glint!
        wait(0.62)
        play_pedaled_note(celesta, 89, 0.38, 1.6)
        wait(0.72)
        play_pedaled_note(celesta, 85, 0.36, 1.8)  # Resting Db6
        current_clock().wait_for_children_to_finish()

    # ------------------------------------------------------------------
    # 9. TIMPANI & DELICATE PERCUSSION
    # ------------------------------------------------------------------
    def timpani_part():
        wait(22.0)
        n_hits = 16
        hit_dur = 2.0 / n_hits
        for i in range(n_hits):
            u = i / (n_hits - 1)
            v = 0.20 + 0.58 * (u ** 1.6)
            timpani.play_note(44, v, hit_dur * 0.92)
            wait(hit_dur * 0.08)
        play_pedaled_note(timpani, 46, 0.76, 2.4)
        wait(6.0)
        play_pedaled_note(timpani, 42, 0.66, 2.4)
        wait(12.0)
        play_pedaled_note(timpani, 37, 0.50, 3.2)
        current_clock().wait_for_children_to_finish()

    def perc_part():
        wait(12.0)
        play_pedaled_note(perc, 81, 0.38, 1.5)

        shaker_shape = [0.36, 0.18, 0.26, 0.20, 0.30, 0.18]
        for i in range(24):
            cresc = 0.85 + 0.45 * (i / 23.0)
            play_pedaled_note(perc, 82, shaker_shape[i % 6] * cresc, 0.2)
            wait(0.5)

        play_pedaled_note(perc, 51, 0.50, 2.4)
        play_pedaled_note(perc, 81, 0.46, 1.8)

        for i in range(18):
            if i == 12:
                play_pedaled_note(perc, 51, 0.46, 2.4)
                play_pedaled_note(perc, 81, 0.44, 1.8)
            play_pedaled_note(perc, 82, shaker_shape[i % 6] * 1.15, 0.2)
            wait(0.5)

        wait(9.0)
        play_pedaled_note(perc, 81, 0.32, 2.2)
        current_clock().wait_for_children_to_finish()

    # Fork all musical voices concurrently
    s.fork(piano_part)
    s.fork(cello_part)
    s.fork(violin_part)
    s.fork(make_string_desk(str_low, 0, 1.00, -0.015))
    s.fork(make_string_desk(str_ten, 1, 0.86, +0.015))
    s.fork(make_string_desk(str_alt, 2, 0.86, -0.015))
    s.fork(make_string_desk(str_sop, 3, 0.94, +0.02))
    s.fork(horn_part)
    s.fork(harp_part)
    s.fork(pizz_part)
    s.fork(celesta_part)
    s.fork(timpani_part)
    s.fork(perc_part)

    # Main Session clock drives smooth tempo rubato across the full 16-bar arc
    s.set_tempo_target(111, Moment.after_beats(6.0), curve_shape=0.5)
    s.wait(6.0)
    s.set_tempo_target(115, Moment.after_beats(6.0), curve_shape=0.3)
    s.wait(6.0)
    s.set_tempo_target(121, Moment.after_beats(12.0), curve_shape=0.6)
    s.wait(12.0)
    s.set_tempo_target(124, Moment.after_beats(6.0), curve_shape=0.4)
    s.wait(6.0)
    s.set_tempo_target(118, Moment.after_beats(3.0), curve_shape=-0.4)
    s.wait(3.0)
    s.set_tempo_target(102, Moment.after_beats(3.0), curve_shape=-1.0)
    s.wait(3.0)
    s.set_tempo_target(86, Moment.after_beats(9.0), curve_shape=-0.5)
    s.wait(9.0)
    s.set_tempo_target(70, Moment.after_beats(3.0), curve_shape=-1.2)
    s.wait(3.0)

    s.wait_for_children_to_finish()
    perf = s.stop_transcribing()
    return perf


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    perf = compose()
    info = render_performance(
        perf,
        MP3_PATH,
        midi_path=MID_PATH,
        presets={
            "Piano": 0,              # Acoustic Grand Piano
            "Harp": 46,              # Orchestral Harp
            "Solo Cello": 42,        # Cello
            "Solo Violin": 40,       # Violin
            "Strings Bass": 48,      # String Ensemble 1
            "Strings Tenor": 48,     # String Ensemble 1
            "Strings Alto": 48,      # String Ensemble 1
            "Strings Soprano": 48,   # String Ensemble 1
            "Pizzicato Strings": 45, # Pizzicato Strings
            "French Horn": 60,       # French Horn
            "Celesta": 8,            # Celesta
            "Timpani": 47,           # Timpani
            "Percussion": (128, 0),  # Standard Drum Kit
        },
        pan={
            "Piano": -0.34,
            "Harp": 0.58,
            "Solo Cello": 0.30,
            "Solo Violin": -0.24,
            "Strings Bass": 0.56,
            "Strings Tenor": 0.22,
            "Strings Alto": -0.22,
            "Strings Soprano": -0.58,
            "Pizzicato Strings": -0.62,
            "French Horn": 0.44,
            "Celesta": 0.68,
            "Timpani": -0.10,
            "Percussion": 0.14,
        },
        gain_db={
            "Piano": -0.5,
            "Harp": -0.8,
            "Solo Cello": 0.8,
            "Solo Violin": 0.4,
            "Strings Bass": -9.5,
            "Strings Tenor": -10.2,
            "Strings Alto": -10.2,
            "Strings Soprano": -9.5,
            "Pizzicato Strings": -1.6,
            "French Horn": -2.2,
            "Celesta": -1.4,
            "Timpani": -2.8,
            "Percussion": -6.8,
        },
        pitch_bend_range=12,
        tail_sec=1.5,
    )
    print("Render info:", info)


if __name__ == "__main__":
    main()
