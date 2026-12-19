"""Amber Refraction — A 28-second chamber electro-acoustic miniature for SCAMP.

Showcases SCAMP's continuous pitch envelopes (portamento glissandi, microtonal
inflections, expressive vibrato), continuous dynamic hairpins, nonlinear tempo
curves (accelerando into a polyrhythmic climax, then rubato ritardando),
and polyphonic multi-instrument counterpoint rendered via GeneralUser GS.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Sequence

from pydub import AudioSegment
from render_scamp import render_performance
from scamp import Envelope, Moment, Session, wait


OUT_DIR = Path("/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/gemini-4-hydrogen")
MP3_PATH = OUT_DIR / "amber_refraction.mp3"
MIDI_PATH = OUT_DIR / "amber_refraction.mid"


def make_vibrato_pitch_env(
    base_pitch: float,
    dur: float,
    *,
    scoop_cents: float = 0.0,
    scoop_frac: float = 0.14,
    vib_cents: float = 14.0,
    vib_rate_hz_beats: float = 2.5,
    end_shift_semitones: float = 0.0,
) -> Envelope:
    """Build a continuous pitch Envelope with optional initial scoop, vibrato, and end slide."""
    steps = max(12, int(dur * 16))
    times = [i * dur / steps for i in range(steps + 1)]
    levels = []
    scoop_semi = scoop_cents / 100.0
    vib_semi = vib_cents / 100.0

    for t in times:
        frac = t / dur if dur > 0 else 1.0
        # Smooth scoop-in over first scoop_frac
        if scoop_frac > 0 and frac < scoop_frac:
            s = math.sin((frac / scoop_frac) * (math.pi / 2))
            offset = scoop_semi * (1.0 - s)
        else:
            offset = 0.0

        # Vibrato swells in gradually after scoop
        vib_env = max(0.0, min(1.0, (frac - scoop_frac * 0.8) / 0.35))
        vib_env *= min(1.0, max(0.0, (1.0 - frac) / 0.15)) if end_shift_semitones != 0 else 1.0
        vib = vib_semi * vib_env * math.sin(2.0 * math.pi * vib_rate_hz_beats * t)

        # Optional expressive tail slide
        tail = 0.0
        if end_shift_semitones != 0.0 and frac > 0.72:
            tf = (frac - 0.72) / 0.28
            tail = end_shift_semitones * (tf * tf)

        levels.append(base_pitch + offset + vib + tail)

    durs = [times[i + 1] - times[i] for i in range(len(times) - 1)]
    return Envelope.from_levels_and_durations(levels, durs)


def make_gliss_env(
    start_pitch: float,
    end_pitch: float,
    dur: float,
    *,
    hold_start_frac: float = 0.15,
    hold_end_frac: float = 0.20,
    curve: float = 1.4,
) -> Envelope:
    """Build a smooth glissando pitch Envelope normalized exactly to `dur` beats."""
    t_hold1 = dur * hold_start_frac
    t_hold2 = dur * hold_end_frac
    t_glide = max(0.05, dur - t_hold1 - t_hold2)
    levels = [start_pitch, start_pitch, end_pitch, end_pitch]
    durs = [t_hold1, t_glide, t_hold2]
    curves = [0.0, curve, 0.0]
    return Envelope.from_levels_and_durations(levels, durs, curve_shapes=curves)


def make_hairpin(
    start_vol: float,
    peak_vol: float,
    end_vol: float,
    dur: float,
    peak_pos: float = 0.5,
) -> Envelope:
    """Create a smooth dynamic hairpin Envelope spanning exactly `dur` beats."""
    t1 = max(0.02, dur * peak_pos)
    t2 = max(0.02, dur - t1)
    return Envelope.from_levels_and_durations(
        [start_vol, peak_vol, end_vol],
        [t1, t2],
        curve_shapes=[1.2, -1.2],
    )


def compose() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Start at 92 BPM; fast-forward headlessly so transcription runs instantaneously.
    s = Session(tempo=92)
    s.fast_forward_to_beat(1000)

    # Define the 11-part chamber electro-acoustic ensemble
    violin = s.new_silent_part("Violin")
    viola = s.new_silent_part("Viola")
    cello = s.new_silent_part("Cello")
    harp = s.new_silent_part("Harp")
    marimba = s.new_silent_part("Marimba")
    pizz = s.new_silent_part("Pizz")
    vibes = s.new_silent_part("Vibes")
    glass_1 = s.new_silent_part("Glass 1")
    glass_2 = s.new_silent_part("Glass 2")
    glass_3 = s.new_silent_part("Glass 3")
    timpani = s.new_silent_part("Timpani")

    s.start_transcribing()

    # ------------------------------------------------------------------
    # CONDUCTOR: Tempo arc across 47 beats (~26.5 seconds musical time)
    # ------------------------------------------------------------------
    def conductor_voice() -> None:
        # Section I (0 -> 10): Gentle awakening, 92 -> 106 BPM
        s.set_tempo_target(106, Moment.after_beats(10), curve_shape=0.6)
        wait(10)
        # Section II (10 -> 26): Polyrhythmic momentum, 106 -> 128 BPM
        s.set_tempo_target(128, Moment.after_beats(16), curve_shape=1.0)
        wait(16)
        # Section III (26 -> 38): Radiant climax, 128 -> 116 BPM
        s.set_tempo_target(116, Moment.after_beats(12), curve_shape=-0.6)
        wait(12)
        # Section IV (38 -> 47): Expressive rubato dissolve, 116 -> 68 BPM
        s.set_tempo_target(68, Moment.after_beats(9), curve_shape=-1.8)
        wait(9)

    # ------------------------------------------------------------------
    # CELLO: Resonant anchor, rhythmic counterpoint, and Picardy warmth
    # ------------------------------------------------------------------
    def cello_voice() -> None:
        # 0..4: Low D2 swell sliding up to A2
        cello.play_note(38, make_hairpin(0.14, 0.62, 0.45, 4.0, 0.65), 4.0)
        # 4..10: Lyrical tenor opening (A2 -> F3 -> sigh to E3 -> D3)
        cello.play_note(make_gliss_env(45, 53, 2.5, hold_start_frac=0.35, hold_end_frac=0.35, curve=1.2),
                        make_hairpin(0.40, 0.66, 0.50, 2.5, 0.6), 2.5)
        cello.play_note(make_vibrato_pitch_env(52, 2.0, scoop_cents=35, vib_cents=12),
                        make_hairpin(0.48, 0.60, 0.35, 2.0, 0.4), 2.0)
        cello.play_note(50, make_hairpin(0.35, 0.52, 0.42, 1.5, 0.5), 1.5)

        # 10..26: Driving 3+3+2 rhythmic bassline across BbMaj7 -> C6 -> Am7 -> Gm9 -> A7sus4
        bars_ii = [
            # (pitches in 3+3+2 eighth pattern: 1.5, 1.5, 1.0 beats = 4 beats)
            [(46, 0.68, 1.5), (53, 0.56, 1.5), (46, 0.60, 1.0)],  # Bb2 - F3 - Bb2 (beats 10..14)
            [(48, 0.70, 1.5), (55, 0.58, 1.5), (45, 0.64, 1.0)],  # C3 - G3 - A2  (beats 14..18)
            [(43, 0.72, 1.5), (50, 0.62, 1.5), (46, 0.66, 1.0)],  # G2 - D3 - Bb2 (beats 18..22)
            [(45, 0.74, 1.0), (52, 0.68, 1.0), (55, 0.72, 1.0), (45, 0.78, 1.0)],  # A7sus4 push (22..26)
        ]
        for bar in bars_ii:
            for p, v, d in bar:
                props = {"articulation": "accent"} if d <= 1.0 else None
                cello.play_note(p, make_hairpin(v * 0.9, v, v * 0.72, d, 0.25), d,
                                properties=props)

        # 26..38: Climax contrary motion & deep double-stop
        cello.play_note(make_gliss_env(41, 48, 3.0, hold_start_frac=0.4, hold_end_frac=0.3),
                        make_hairpin(0.65, 0.84, 0.72, 3.0, 0.7), 3.0)  # F2 -> C3
        cello.play_note(52, make_hairpin(0.72, 0.85, 0.75, 2.0, 0.5), 2.0)  # E3
        cello.play_note(55, make_hairpin(0.74, 0.82, 0.68, 2.0, 0.4), 2.0)  # G3
        cello.play_note(make_vibrato_pitch_env(57, 2.5, scoop_cents=-40, vib_cents=16),
                        make_hairpin(0.68, 0.84, 0.62, 2.5, 0.5), 2.5)  # A3
        cello.play_note(make_gliss_env(45, 38, 2.5, hold_start_frac=0.25, hold_end_frac=0.35, curve=-1.2),
                        make_hairpin(0.65, 0.78, 0.68, 2.5, 0.5), 2.5)  # A2 -> D2

        # 38..47: Radiant Dmaj9 pedal resolution
        cello.play_note(38, make_hairpin(0.65, 0.72, 0.25, 5.0, 0.2), 5.0)
        cello.play_note(38, make_hairpin(0.32, 0.35, 0.03, 4.0, 0.15), 4.0)

    # ------------------------------------------------------------------
    # VIOLA: Warm inner-voice counterpoint & harmonic glue
    # ------------------------------------------------------------------
    def viola_voice() -> None:
        wait(10.0)
        # 10..26: Singing inner line bridging cello & violin
        viola.play_note(make_vibrato_pitch_env(62, 4.0, vib_cents=12),
                        make_hairpin(0.28, 0.56, 0.45, 4.0, 0.5), 4.0)   # D4
        viola.play_note(make_vibrato_pitch_env(64, 4.0, scoop_cents=-25, vib_cents=12),
                        make_hairpin(0.45, 0.60, 0.48, 4.0, 0.45), 4.0)  # E4
        viola.play_note(make_vibrato_pitch_env(65, 4.0, vib_cents=14),
                        make_hairpin(0.46, 0.62, 0.50, 4.0, 0.5), 4.0)   # F4
        viola.play_note(make_gliss_env(64, 67, 4.0, hold_start_frac=0.4, hold_end_frac=0.3),
                        make_hairpin(0.48, 0.66, 0.58, 4.0, 0.7), 4.0)   # E4 -> G4
        # 26..38: Climax inner harmonies (A4 -> G4 -> F4 -> E4)
        viola.play_note(make_vibrato_pitch_env(69, 3.0, vib_cents=14),
                        make_hairpin(0.58, 0.72, 0.60, 3.0, 0.4), 3.0)
        viola.play_note(make_vibrato_pitch_env(67, 3.0, vib_cents=14),
                        make_hairpin(0.60, 0.70, 0.58, 3.0, 0.4), 3.0)
        viola.play_note(make_vibrato_pitch_env(65, 3.0, vib_cents=14),
                        make_hairpin(0.58, 0.68, 0.54, 3.0, 0.4), 3.0)
        viola.play_note(make_gliss_env(64, 66, 3.0, hold_start_frac=0.45, hold_end_frac=0.3),
                        make_hairpin(0.54, 0.64, 0.48, 3.0, 0.6), 3.0)   # E4 -> F#4 arrival!
        # 38..47: Warm A3 fifth above cello D2
        viola.play_note(make_vibrato_pitch_env(57, 9.0, vib_cents=10),
                        make_hairpin(0.48, 0.52, 0.04, 9.0, 0.15), 9.0)

    # ------------------------------------------------------------------
    # HARP: Liquid arpeggios, sparkling Lydian sweeps, final rolled Dmaj9
    # ------------------------------------------------------------------
    def harp_voice() -> None:
        wait(2.0)
        # 2..10: D Dorian9 ripples
        intro_arp = [50, 57, 64, 65, 69, 72, 69, 64, 57, 50, 57, 64, 65, 69, 72, 74]
        for idx, p in enumerate(intro_arp):
            vel = 0.30 + 0.18 * math.sin(idx / len(intro_arp) * math.pi)
            harp.play_note(p, vel, 0.5)

        # 10..26: Interlocking harmonic arpeggio waves
        chords_ii = [
            [46, 53, 60, 62, 69, 72],  # BbMaj9(#11)
            [48, 55, 62, 64, 69, 74],  # C6/9
            [43, 50, 58, 60, 65, 69],  # Gm11
            [45, 52, 57, 62, 67, 72],  # A11
        ]
        for ch in chords_ii:
            pattern = [ch[0], ch[2], ch[3], ch[4], ch[5], ch[4], ch[3], ch[1],
                       ch[2], ch[4], ch[5], ch[3], ch[4], ch[2], ch[1], ch[0]]
            for step, p in enumerate(pattern):
                vel = 0.38 + 0.22 * (0.5 + 0.5 * math.sin(step * 0.7))
                harp.play_note(p, vel, 0.25)

        # 26..38: Sweeping 3-octave climax cascades (F Lydian -> G13 -> BbMaj9 -> A7sus4)
        sweeps = [
            ([53, 60, 64, 67, 69, 72, 76, 79, 81, 84, 81, 76], 3.0),
            ([55, 62, 65, 69, 71, 74, 77, 81, 83, 86, 81, 74], 3.0),
            ([46, 53, 60, 62, 65, 69, 74, 77, 81, 84, 77, 69], 3.0),
            ([45, 52, 57, 62, 67, 71, 74, 79, 83, 86, 79, 72], 3.0),
        ]
        for notes, bar_dur in sweeps:
            step_dur = bar_dur / len(notes)
            for i, p in enumerate(notes):
                vel = 0.48 + 0.26 * math.sin((i / (len(notes) - 1)) * math.pi)
                harp.play_note(p, vel, step_dur)

        # 38..47: Glassy Dmaj9 dissolution + final rolled chord
        outro_notes = [62, 69, 76, 78, 81, 86, 81, 78, 76, 69]
        for i, p in enumerate(outro_notes):
            harp.play_note(p, max(0.14, 0.48 - i * 0.032), 0.5)
        # Rolled Dmaj9 at beat 43..46
        final_roll = [50, 57, 64, 66, 69, 76]
        for i, p in enumerate(final_roll):
            harp.play_note(p, 0.34 - i * 0.02, 4.0 - i * 0.12 if i == len(final_roll) - 1 else 0.12)
            if i < len(final_roll) - 1:
                pass  # arpeggio roll timing handled by sequential short notes; wait at end

    # ------------------------------------------------------------------
    # VIOLIN: Expressive singing protagonist with microtones & glissandi
    # ------------------------------------------------------------------
    def violin_voice() -> None:
        wait(4.0)
        # 4..10: Tender entrance on A4, microtonal blue-inflection scoop to C5, sighing descent
        violin.play_note(
            make_vibrato_pitch_env(69, 2.0, scoop_cents=-35, vib_cents=16, end_shift_semitones=2.55),
            make_hairpin(0.18, 0.66, 0.58, 2.0, 0.7),
            2.0,
        )
        # C5 -> B4 -> A4 -> G4 -> microtonal F-half-flat sigh -> E4
        violin.play_note(
            make_vibrato_pitch_env(72, 1.5, scoop_cents=-45, vib_cents=18),
            make_hairpin(0.56, 0.70, 0.48, 1.5, 0.45),
            1.5,
        )
        violin.play_note(69, 0.46, 0.75)
        violin.play_note(67, 0.42, 0.75)
        violin.play_note(
            Envelope.from_levels_and_durations([65.0, 64.6, 64.0], [0.45, 0.55], curve_shapes=[-1, 1]),
            make_hairpin(0.45, 0.52, 0.32, 1.0, 0.3),
            1.0,
        )

        # 10..26: Ascending lyrical counterpoint with folk-chamber grace scoops
        phrase_ii = [
            # (pitch, dur, vol_peak, scoop_cents)
            (74, 1.5, 0.64, -40),   # D5
            (76, 1.0, 0.68, -25),   # E5
            (77, 1.5, 0.74, -35),   # F5
            (79, 1.5, 0.76, -30),   # G5
            (81, 1.5, 0.80, -45),   # A5
            (76, 1.0, 0.66, 0),     # E5
            (79, 1.5, 0.76, -35),   # G5
            (82, 1.5, 0.80, -30),   # Bb5
            (81, 1.0, 0.75, 0),     # A5
            (79, 1.0, 0.72, 0),     # G5
            (81, 1.5, 0.82, -50),   # A5
            (84, 1.5, 0.85, -35),   # C6
        ]
        for p, d, vp, sc in phrase_ii:
            violin.play_note(
                make_vibrato_pitch_env(p, d, scoop_cents=sc, vib_cents=16),
                make_hairpin(vp * 0.65, vp, vp * 0.75, d, 0.45),
                d,
            )

        # 26..38: Ecstatic climax! Full 12-semitone glissando A4/E5 -> E6, soaring cascade
        violin.play_note(
            make_gliss_env(76, 88, 2.5, hold_start_frac=0.12, hold_end_frac=0.35, curve=1.8),
            make_hairpin(0.62, 0.90, 0.82, 2.5, 0.75),
            2.5,
        )
        # Sustained radiant E6 with vibrato
        violin.play_note(
            make_vibrato_pitch_env(88, 2.0, vib_cents=20, vib_rate_hz_beats=3.0),
            make_hairpin(0.80, 0.88, 0.76, 2.0, 0.4),
            2.0,
        )
        # Passionate descent: D6 -> C6 -> Bb5 -> A5 -> G5
        descent = [(86, 1.5, 0.82), (84, 1.5, 0.78), (82, 1.5, 0.74), (81, 1.5, 0.70), (79, 1.5, 0.62)]
        for p, d, vp in descent:
            violin.play_note(
                make_vibrato_pitch_env(p, d, scoop_cents=-20, vib_cents=16),
                make_hairpin(vp * 0.85, vp, vp * 0.70, d, 0.35),
                d,
            )

        # 38..47: The Picardy Third! Microtonal slide from 77.45 -> 78.0 (F#5), floating to A5 -> F#5 fade
        violin.play_note(
            make_vibrato_pitch_env(78.0, 3.0, scoop_cents=-55, scoop_frac=0.22, vib_cents=14),
            make_hairpin(0.42, 0.68, 0.46, 3.0, 0.45),
            3.0,
        )
        violin.play_note(
            make_vibrato_pitch_env(81.0, 2.0, scoop_cents=-20, vib_cents=12),
            make_hairpin(0.44, 0.52, 0.28, 2.0, 0.3),
            2.0,
        )
        violin.play_note(
            make_vibrato_pitch_env(78.0, 4.0, vib_cents=10),
            make_hairpin(0.28, 0.32, 0.02, 4.0, 0.2),
            4.0,
        )

    # ------------------------------------------------------------------
    # MARIMBA: Wooden polyrhythmic 3+3+2 pulse (beats 8..36)
    # ------------------------------------------------------------------
    def marimba_voice() -> None:
        wait(8.0)
        # 8..10: Subtle two-bar fade-in on D4/A4/E5
        for i, p in enumerate([62, 69, 76, 69, 62, 69, 76, 69]):
            marimba.play_note(p, 0.22 + i * 0.03, 0.25)

        # 10..26: 4 bars of 3+3+2 accented marimba ostinato
        voicings = [
            [62, 69, 74, 77, 81],  # BbMaj9 / Dm
            [64, 67, 72, 76, 79],  # C6/9
            [62, 67, 70, 74, 77],  # Gm11
            [64, 69, 72, 76, 81],  # A11
        ]
        accent_pat = [0.68, 0.36, 0.42, 0.65, 0.38, 0.44, 0.62, 0.40]
        note_idx_pat = [0, 2, 1, 3, 2, 4, 1, 3]
        for bar_i, chord in enumerate(voicings):
            # 2 cycles of 8 sixteenth/eighth steps = 4 beats
            for rep in range(2):
                for step in range(8):
                    p = chord[note_idx_pat[(step + rep * 2) % len(note_idx_pat)]]
                    vel = accent_pat[step] * (0.85 + 0.15 * (bar_i / 3.0))
                    marimba.play_note(p, vel, 0.25, properties={"articulation": "staccato"})

        # 26..36: Bright rolling support through climax
        climax_chords = [
            [65, 69, 72, 76],  # Fmaj7
            [67, 71, 74, 79],  # G6
            [62, 69, 74, 77],  # Bbmaj7
            [64, 69, 74, 79],  # A11
        ]
        for idx_c, ch in enumerate(climax_chords):
            dur_bar = 2.5
            steps = 10
            for k in range(steps):
                p = ch[k % len(ch)]
                fade = 1.0 - max(0.0, (idx_c - 2) * 0.22 + (k / steps) * 0.15 if idx_c >= 2 else 0.0)
                marimba.play_note(p, 0.52 * fade, dur_bar / steps)

    # ------------------------------------------------------------------
    # PIZZICATO STRINGS: Crisp acoustic cross-rhythm groove (beats 10..28)
    # ------------------------------------------------------------------
    def pizz_voice() -> None:
        wait(10.0)
        bars = [
            [58, 65, 69, 65, 58, 69],  # Bb
            [60, 67, 72, 67, 60, 71],  # C
            [55, 62, 67, 62, 58, 65],  # Gm
            [57, 64, 69, 64, 57, 72],  # A7sus4
        ]
        durs = [0.75, 0.75, 0.5, 0.75, 0.75, 0.5]  # 3+3+2 feel over 4 beats
        for bar in bars:
            for p, d in zip(bar, durs):
                pizz.play_note(p, 0.58, d, properties={"articulation": "staccato"})
        # Final 2 beats launching into climax
        for p in [65, 69, 72, 76]:
            pizz.play_note(p, 0.65, 0.5)

    # ------------------------------------------------------------------
    # VIBRAPHONE: Shimmering harmonic echoes & final Dmaj9 bell chord
    # ------------------------------------------------------------------
    def vibes_voice() -> None:
        wait(6.0)
        vibes.play_chord([69, 72, 76], 0.42, 4.0)         # 6..10
        vibes.play_chord([67, 72, 76], 0.46, 4.0)         # 10..14
        vibes.play_chord([65, 70, 74], 0.48, 4.0)         # 14..18
        vibes.play_chord([64, 69, 74], 0.50, 4.0)         # 18..22
        vibes.play_chord([64, 69, 72, 76], 0.54, 4.0)     # 22..26
        vibes.play_chord([65, 69, 72, 76], 0.58, 4.0)     # 26..30
        vibes.play_chord([67, 71, 74, 79], 0.58, 4.0)     # 30..34
        vibes.play_chord([64, 69, 74, 79], 0.52, 4.0)     # 34..38
        # Beat 38..47: Glowing Dmaj9 shimmer
        vibes.play_chord([62, 66, 69, 76], 0.52, 9.0)

    # ------------------------------------------------------------------
    # BOWED GLASS (1, 2, 3): Ethereal stereo microtonal halo (beats 16..46)
    # ------------------------------------------------------------------
    def glass_1_voice() -> None:
        wait(16.0)
        glass_1.play_note(74, make_hairpin(0.05, 0.36, 0.30, 10.0, 0.7), 10.0)
        glass_1.play_note(76, make_hairpin(0.30, 0.48, 0.36, 12.0, 0.4), 12.0)
        glass_1.play_note(74, make_hairpin(0.36, 0.38, 0.02, 8.0, 0.15), 8.0)

    def glass_2_voice() -> None:
        wait(16.0)
        glass_2.play_note(81, make_hairpin(0.05, 0.34, 0.28, 10.0, 0.7), 10.0)
        glass_2.play_note(88, make_hairpin(0.28, 0.46, 0.34, 12.0, 0.4), 12.0)
        glass_2.play_note(78, make_hairpin(0.34, 0.36, 0.02, 8.0, 0.15), 8.0)

    def glass_3_voice() -> None:
        wait(16.0)
        # Detuned +8 cents on right channel for lush stereo acoustic beating
        glass_3.play_note(81.08, make_hairpin(0.04, 0.32, 0.26, 10.0, 0.7), 10.0)
        glass_3.play_note(88.08, make_hairpin(0.26, 0.44, 0.32, 12.0, 0.4), 12.0)
        glass_3.play_note(81.06, make_hairpin(0.32, 0.34, 0.02, 8.0, 0.15), 8.0)

    # ------------------------------------------------------------------
    # TIMPANI: Grounding accents + dramatic roll into climax
    # ------------------------------------------------------------------
    def timpani_voice() -> None:
        wait(14.0)
        timpani.play_note(36, 0.50, 2.0)  # C2
        wait(2.0)
        timpani.play_note(43, 0.55, 2.0)  # G2
        wait(2.0)
        timpani.play_note(45, 0.60, 2.0)  # A2
        # 24..26: Accelerating crescendo roll into beat 26
        roll_hits = 12
        for i in range(roll_hits):
            timpani.play_note(45, 0.25 + 0.52 * (i / (roll_hits - 1)), 2.0 / roll_hits)
        # Climax downbeat hits
        timpani.play_note(41, 0.76, 3.0)  # F2
        timpani.play_note(43, 0.72, 3.0)  # G2
        timpani.play_note(46, 0.74, 3.0)  # Bb2
        timpani.play_note(45, 0.70, 3.0)  # A2
        # Arrival on D2 at beat 38
        timpani.play_note(38, 0.62, 4.0)

    # Launch all voices in parallel
    s.fork(conductor_voice)
    s.fork(cello_voice)
    s.fork(viola_voice)
    s.fork(harp_voice)
    s.fork(violin_voice)
    s.fork(marimba_voice)
    s.fork(pizz_voice)
    s.fork(vibes_voice)
    s.fork(glass_1_voice)
    s.fork(glass_2_voice)
    s.fork(glass_3_voice)
    s.fork(timpani_voice)

    s.wait_for_children_to_finish()
    perf = s.stop_transcribing()

    print(f"Performance beat length: {perf.length():.2f} beats")

    info = render_performance(
        perf,
        str(MP3_PATH),
        midi_path=str(MIDI_PATH),
        presets={
            "Violin": "Violin",
            "Viola": "Viola",
            "Cello": "Cello",
            "Harp": "Orchestral Harp",
            "Marimba": "Marimba",
            "Pizz": "Pizzicato Strings",
            "Vibes": "Vibraphone",
            "Glass 1": "Bowed Glass",
            "Glass 2": "Bowed Glass",
            "Glass 3": "Bowed Glass",
            "Timpani": "Timpani",
        },
        pan={
            "Violin": 0.25,
            "Viola": -0.05,
            "Cello": -0.25,
            "Harp": -0.38,
            "Marimba": 0.48,
            "Pizz": -0.45,
            "Vibes": -0.55,
            "Glass 1": -0.45,
            "Glass 2": 0.0,
            "Glass 3": 0.45,
            "Timpani": 0.0,
        },
        gain_db={
            "Violin": 2.0,
            "Viola": -0.5,
            "Cello": 1.0,
            "Harp": 0.0,
            "Marimba": 0.0,
            "Pizz": 0.5,
            "Vibes": -1.5,
            "Glass 1": -6.5,
            "Glass 2": -7.0,
            "Glass 3": -6.5,
            "Timpani": -2.0,
        },
        pitch_bend_range=16,
        tail_sec=1.6,
    )
    print("Render info:", info)

    # Verify generated MP3 properties via pydub
    audio = AudioSegment.from_mp3(str(MP3_PATH))
    duration_s = len(audio) / 1000.0
    print(f"Verified MP3: duration={duration_s:.3f}s, channels={audio.channels}, "
          f"frame_rate={audio.frame_rate}Hz, max_dBFS={audio.max_dBFS:.2f}, dBFS={audio.dBFS:.2f}")


if __name__ == "__main__":
    compose()
