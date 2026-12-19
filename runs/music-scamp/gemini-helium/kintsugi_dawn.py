"""Kintsugi Dawn — A 28-second cinematic chamber-orchestral piece in SCAMP.

Showcases SCAMP's expressive capabilities:
- Continuous Envelope dynamics (breathing swells inside single sustained notes)
- Microtonal pitch envelopes (vocal scoop-ins, portamento glides, delayed vibrato)
- Smooth multi-stage tempo curves (contemplative rubato -> soaring push -> ritardando)
- Interlocking polyphonic forks, cascading harp Lydian glissandi, and full stereo staging
- Harmonic journey: Dmaj9 -> F#m11 -> Gmaj9(#11) -> A13sus4 -> Bm9 -> Gmaj9 ->
  Em9 -> F#7(#9/b13)/A# -> [bVI Lydian bloom!] Bbmaj9(#11) -> C6/9 -> Dmaj9(#11)
"""

import math
import os
from scamp import Session, Envelope, wait, fork, current_clock
from clockblocks import Moment
from render_scamp import render_performance

OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/gemini-helium"
MP3_PATH = os.path.join(OUT_DIR, "kintsugi_dawn.mp3")
MID_PATH = os.path.join(OUT_DIR, "kintsugi_dawn.mid")

# ---------------------------------------------------------------------------
# Pitch / Envelope Helpers
# ---------------------------------------------------------------------------
def vibrato_env(
    base_pitch: float,
    dur: float,
    *,
    scoop: float = 0.0,
    scoop_frac: float = 0.14,
    vib_depth: float = 0.11,
    vib_rate_hz: float = 5.4,
    vib_delay_frac: float = 0.28,
    end_bend: float = 0.0,
    glide_from: float | None = None,
    glide_frac: float = 0.22,
    steps_per_beat: int = 12,
) -> Envelope:
    """Create a smooth expressive pitch Envelope with optional portamento,
    scoop-in, delayed vibrato, and subtle ending bend."""
    n = max(12, int(round(dur * steps_per_beat)))
    levels = []
    durs = []
    dt = dur / n
    for i in range(n + 1):
        u = i / n  # normalized time [0, 1]
        p = base_pitch

        if glide_from is not None and u < glide_frac:
            # Smooth ease-out cubic portamento from previous note
            t = u / glide_frac
            s = 1.0 - (1.0 - t) ** 3
            p = glide_from + (base_pitch - glide_from) * s
        elif scoop != 0.0 and u < scoop_frac:
            t = u / scoop_frac
            s = 1.0 - (1.0 - t) ** 2.5
            p = base_pitch + scoop * (1.0 - s)

        if u > vib_delay_frac and vib_depth > 0.0:
            ramp = min(1.0, (u - vib_delay_frac) / 0.25)
            # Fade vibrato slightly right at release
            tail_fade = min(1.0, (1.0 - u) / 0.12) if u > 0.88 else 1.0
            phase = 2.0 * math.pi * vib_rate_hz * (u * dur * 0.54)
            p += vib_depth * ramp * tail_fade * math.sin(phase)

        if end_bend != 0.0 and u > 0.78:
            t = (u - 0.78) / 0.22
            p += end_bend * (t ** 2)

        levels.append(p)
        if i < n:
            durs.append(dt)

    return Envelope(levels, durs)


def swell_env(peak: float, start: float = 0.05, end: float = 0.04, peak_pos: float = 0.62) -> Envelope:
    """Create a smooth dynamic swell Envelope."""
    return Envelope([start, peak * 0.72, peak, peak * 0.65, end],
                    [peak_pos * 0.6, peak_pos * 0.4, (1.0 - peak_pos) * 0.45, (1.0 - peak_pos) * 0.55])


def pad_env(v_start: float, v_mid: float, v_end: float, dur: float) -> Envelope:
    return Envelope([v_start, v_mid, v_end], [dur * 0.55, dur * 0.45])


def play_chord_pad(inst, pitches, dur, vol_env, props=None):
    """Play a sustained chord with a shared breathing dynamic Envelope
    (single-channel safe for GM MIDI export)."""
    inst.play_chord(pitches, vol_env, dur, properties=props)


def play_harp_gliss(harp, pitches, total_dur, vol_start=0.28, vol_end=0.68):
    """Rapid shimmering harp glissando spanning total_dur."""
    n = len(pitches)
    if n == 0:
        return
    step = total_dur / n
    for i, p in enumerate(pitches):
        u = i / max(1, n - 1)
        v = vol_start + (vol_end - vol_start) * (u ** 0.85)
        harp.play_note(p, v, max(0.9, step * 5.0), blocking=False)
        wait(step)


def play_piano_arp(piano, chord, bar_beats=4.0, step=0.5, vel_base=0.45, accent_first=0.10, sustain_mult=2.2):
    """Play a flowing, gently humanized piano arpeggio across a bar."""
    n = int(round(bar_beats / step))
    for i in range(n):
        p = chord[i % len(chord)]
        wave = 0.08 * math.sin(2.0 * math.pi * i / n)
        accent = accent_first if i == 0 else (0.04 if i == n // 2 else 0.0)
        v = max(0.12, min(0.95, vel_base + accent + wave))
        dur = step * sustain_mult if i < n - 1 else step * 1.4
        piano.play_note(p, v, dur, blocking=False)
        wait(step)


# ---------------------------------------------------------------------------
# Session Setup & Instruments
# ---------------------------------------------------------------------------
s = Session(tempo=81, default_soundfont=None)
s.fast_forward_to_beat(1000)

piano = s.new_silent_part("Grand Piano")
harp = s.new_silent_part("Harp")
celesta = s.new_silent_part("Celesta")
violin = s.new_silent_part("Solo Violin")
cello = s.new_silent_part("Cello")
flute = s.new_silent_part("Flute")
horn = s.new_silent_part("French Horn")
strings_low = s.new_silent_part("Strings Low")
strings_mid = s.new_silent_part("Strings Mid")
strings_high = s.new_silent_part("Strings High")
pizz = s.new_silent_part("Pizzicato")
bass = s.new_silent_part("Acoustic Bass")
choir_low = s.new_silent_part("Choir Low")
choir_high = s.new_silent_part("Choir High")
timpani = s.new_silent_part("Timpani")
drums = s.new_silent_part("Drums")

s.start_transcribing()


# ---------------------------------------------------------------------------
# Tempo Architecture (42.5 beats total -> ~25.5s notes + ~2.2s tail ≈ 27.7s)
# ---------------------------------------------------------------------------
def tempo_curve():
    # Bar 1-2: Contemplative opening with gentle forward breath
    s.set_tempo_target(87, Moment.after_beats(4.0), curve_shape=0.3)
    s.wait(4.0)
    s.set_tempo_target(92, Moment.after_beats(4.0), curve_shape=0.2)
    s.wait(4.0)
    # Bar 3-4: Bloom & eager anticipation
    s.set_tempo_target(99, Moment.after_beats(4.0), curve_shape=0.4)
    s.wait(4.0)
    s.set_tempo_target(107, Moment.after_beats(4.0), curve_shape=0.3)
    s.wait(4.0)
    # Bar 5-7: Flowing, passionate forward momentum
    s.set_tempo_target(111, Moment.after_beats(4.0), curve_shape=0.0)
    s.wait(4.0)
    s.set_tempo_target(114, Moment.after_beats(4.0), curve_shape=0.0)
    s.wait(4.0)
    s.set_tempo_target(116, Moment.after_beats(3.6), curve_shape=-0.3)
    s.wait(3.6)
    # Brief breath/tenuto right before the Bbmaj9(#11) sunrise climax!
    s.set_tempo_target(98, Moment.after_beats(0.4), curve_shape=0.5)
    s.wait(0.4)
    # Bar 8: Bbmaj9(#11) — Wide radiant climax opening!
    s.set_tempo_target(107, Moment.after_beats(1.0), curve_shape=-0.2)
    s.wait(1.0)
    s.set_tempo_target(98, Moment.after_beats(3.0), curve_shape=0.4)
    s.wait(3.0)
    # Bar 9: C6/9 — Majestic expansive rise
    s.set_tempo_target(85, Moment.after_beats(4.0), curve_shape=0.3)
    s.wait(4.0)
    # Bar 10: Dmaj9(#11) — Graceful exhale home
    s.set_tempo_target(68, Moment.after_beats(4.0), curve_shape=0.6)
    s.wait(4.0)


# ---------------------------------------------------------------------------
# Grand Piano — Crystalline Ostinato, Rich LH Voicings, Golden Resolution
# ---------------------------------------------------------------------------
def piano_part():
    # Bar 1: Dmaj9 (0-4) — whisper-fragile opening
    piano.play_note(38, 0.28, 3.8, blocking=False)  # D2 warm pedal
    play_piano_arp(piano, [69, 78, 76, 73, 74, 76, 69, 78], 4.0, 0.5, vel_base=0.32, accent_first=0.07)

    # Bar 2: F#m11/C# (4-8)
    piano.play_note(37, 0.32, 3.8, blocking=False)  # C#2
    play_piano_arp(piano, [69, 78, 76, 71, 73, 76, 69, 71], 4.0, 0.5, vel_base=0.37, accent_first=0.07)

    # Bar 3: Gmaj9(#11) (8-12) — C# sparkles against G!
    piano.play_note(43, 0.44, 3.8, blocking=False)
    piano.play_note(50, 0.34, 3.6, blocking=False)
    play_piano_arp(piano, [71, 78, 76, 73, 74, 69, 73, 78], 4.0, 0.5, vel_base=0.48, accent_first=0.09)

    # Bar 4: A13sus4 -> A9 (12-16)
    piano.play_note(45, 0.46, 2.0, blocking=False)
    piano.play_note(52, 0.36, 1.9, blocking=False)
    play_piano_arp(piano, [71, 79, 76, 74], 2.0, 0.5, vel_base=0.52, accent_first=0.08)
    piano.play_note(45, 0.52, 2.0, blocking=False)
    piano.play_note(55, 0.40, 1.9, blocking=False)
    play_piano_arp(piano, [73, 76, 81, 79], 2.0, 0.5, vel_base=0.58, accent_first=0.10)

    # Bar 5: Bm9 (16-20) — fuller momentum!
    for idx, lh in enumerate([47, 54, 57, 54]):
        piano.play_note(lh, 0.48 if idx == 0 else 0.36, 1.4, blocking=False)
        play_piano_arp(piano, [[69, 74], [73, 78], [76, 74], [73, 69]][idx], 1.0, 0.5, vel_base=0.56, accent_first=0.06)

    # Bar 6: Gmaj9 (20-24)
    for idx, lh in enumerate([43, 50, 54, 57]):
        piano.play_note(lh, 0.52 if idx == 0 else 0.40, 1.4, blocking=False)
        play_piano_arp(piano, [[71, 74], [78, 81], [76, 74], [71, 78]][idx], 1.0, 0.5, vel_base=0.60, accent_first=0.07)

    # Bar 7: Em9 -> F#7(#9/b13)/A# (24-28)
    piano.play_note(40, 0.56, 2.0, blocking=False)
    piano.play_note(47, 0.44, 1.9, blocking=False)
    play_piano_arp(piano, [67, 74, 78, 71], 2.0, 0.5, vel_base=0.62, accent_first=0.08)
    # Chromatic mediant pivot F#7(b13)/A# (bass A#1 = 34/46!)
    piano.play_note(46, 0.62, 2.0, blocking=False)
    piano.play_note(52, 0.48, 1.9, blocking=False)
    play_piano_arp(piano, [68, 74, 78, 76], 2.0, 0.5, vel_base=0.68, accent_first=0.10)

    # Bar 8: Bbmaj9(#11) (28-32) — Radiant Sunrise Climax!
    for p, v in [(34, 0.72), (46, 0.64), (53, 0.58), (58, 0.56), (62, 0.58)]:
        piano.play_note(p, v, 3.8, blocking=False)
    play_piano_arp(piano, [65, 69, 72, 74, 76, 74, 72, 69], 4.0, 0.5, vel_base=0.68, accent_first=0.12, sustain_mult=2.6)

    # Bar 9: C6/9 (32-36) — Majestic ascent!
    for p, v in [(36, 0.70), (48, 0.62), (55, 0.56), (57, 0.54), (62, 0.56)]:
        piano.play_note(p, v, 3.8, blocking=False)
    play_piano_arp(piano, [64, 67, 69, 74, 76, 74, 72, 69], 4.0, 0.5, vel_base=0.62, accent_first=0.10, sustain_mult=2.8)

    # Bar 10: Dmaj9(#11) (36-40) — Golden home cadence!
    for p, v in [(38, 0.62), (45, 0.52), (52, 0.48), (54, 0.46), (61, 0.46)]:
        piano.play_note(p, v, 5.2, blocking=False)
    # Slow luminous rolled shimmer across the top
    for i, p in enumerate([66, 68, 69, 73, 76, 78, 81]):
        piano.play_note(p, 0.44 - i * 0.032, 4.6 - i * 0.35, blocking=False)
        wait(0.32 if i < 5 else 0.45)
    # Final delicate bell tone
    wait(1.1)
    piano.play_note(86, 0.28, 2.0, blocking=False)  # D6
    piano.play_note(73, 0.20, 2.0, blocking=False)  # C#5
    current_clock().wait_for_children_to_finish()


# ---------------------------------------------------------------------------
# Harp — Delicate Accents & Sweeping Lydian Glissandi
# ---------------------------------------------------------------------------
def harp_part():
    # Bar 1-2: Sparse sparkling fifths/ninths
    wait(2.0)
    play_harp_gliss(harp, [62, 66, 69, 73, 76], 0.9, 0.22, 0.38)
    wait(4.25)
    # Sweep into Bar 3 Gmaj9(#11)! (beats 7.15 - 8.0)
    play_harp_gliss(harp, [55, 59, 62, 66, 69, 73, 74, 78, 81], 0.85, 0.26, 0.58)
    wait(3.25)
    # Gently echo Bar 4
    play_harp_gliss(harp, [64, 67, 69, 71, 74, 76, 79], 0.95, 0.28, 0.50)
    wait(2.9)
    # Sweep into Bar 5 Bm9! (beats 15.1 - 16.0)
    play_harp_gliss(harp, [59, 62, 66, 69, 73, 74, 78, 81, 86], 0.9, 0.30, 0.64)
    wait(3.2)
    # Bar 6 Gmaj9 mid-bar bloom
    play_harp_gliss(harp, [55, 62, 66, 69, 71, 74, 78], 0.75, 0.32, 0.56)
    wait(3.2)
    # Bar 7 tension build
    play_harp_gliss(harp, [52, 55, 59, 62, 66, 71, 74], 0.85, 0.30, 0.56)
    wait(3.05)
    # HUGE GOLDEN SUNRISE GLISSANDO into Bar 8 Bbmaj9(#11)! (beats 27.05 - 28.0)
    play_harp_gliss(harp, [46, 50, 53, 57, 58, 60, 62, 64, 65, 69, 72, 74, 76, 77, 81, 84], 0.95, 0.34, 0.78)
    wait(3.15)
    # Radiant sweep into Bar 9 C6/9! (beats 31.15 - 32.0)
    play_harp_gliss(harp, [48, 52, 55, 57, 60, 62, 64, 67, 69, 72, 74, 76, 79, 81], 0.85, 0.32, 0.70)
    wait(3.05)
    # Lush Lydian waterfall into Bar 10 Dmaj9(#11)! (beats 35.05 - 36.0)
    play_harp_gliss(harp, [50, 54, 57, 61, 62, 64, 66, 68, 69, 73, 76, 78, 80, 81, 85, 86], 0.95, 0.30, 0.62)
    # Final delicate coda shimmer (beat 39.2 - 41.2)
    wait(3.2)
    play_harp_gliss(harp, [62, 66, 69, 73, 76, 81, 85, 86], 1.7, 0.32, 0.14)
    current_clock().wait_for_children_to_finish()


# ---------------------------------------------------------------------------
# Celesta — Fragile Glass Raindrops (Intro + Peak Sparkle + Coda)
# ---------------------------------------------------------------------------
def celesta_part():
    # Bar 1-2 crystalline raindrops
    rain_intro = [
        (0.0, 81, 0.30, 1.4), (1.5, 85, 0.24, 1.2), (2.75, 88, 0.22, 1.4),
        (4.5, 81, 0.28, 1.2), (5.75, 83, 0.26, 1.2), (7.0, 85, 0.30, 1.4),
        (8.0, 85, 0.34, 1.5), (9.5, 90, 0.26, 1.5), (10.75, 88, 0.26, 1.4),
        (12.5, 86, 0.28, 1.2), (14.0, 85, 0.30, 1.3), (15.0, 88, 0.34, 1.5),
    ]
    t = 0.0
    for onset, pitch, vol, dur in rain_intro:
        wait(onset - t)
        t = onset
        celesta.play_note(pitch, vol, dur, blocking=False)

    # Bar 8-9 sparkle on summit
    peak_rain = [
        (28.0, 86, 0.44, 1.8), (28.5, 88, 0.36, 1.5), (29.5, 93, 0.38, 1.6),
        (30.5, 89, 0.34, 1.5), (32.0, 88, 0.40, 1.8), (33.5, 86, 0.34, 1.6),
        (35.0, 84, 0.30, 1.6),
        # Golden Coda chimes (Bar 10 + tail)
        (36.0, 85, 0.36, 2.5), (37.5, 81, 0.30, 2.4), (38.75, 80, 0.24, 2.4),
        (40.0, 85, 0.26, 1.5), (40.5, 86, 0.22, 1.4),
    ]
    for onset, pitch, vol, dur in peak_rain:
        wait(onset - t)
        t = onset
        celesta.play_note(pitch, vol, dur, blocking=False)
    current_clock().wait_for_children_to_finish()


# ---------------------------------------------------------------------------
# Cello — Warm Intimate Pedal, Expressive Microtonal Sighs, Counter-melody
# ---------------------------------------------------------------------------
def cello_part():
    # Bar 1: Deep D2 swell
    cello.play_note(
        vibrato_env(38, 3.85, vib_depth=0.06, vib_rate_hz=4.5, vib_delay_frac=0.45),
        swell_env(0.54, start=0.08, end=0.22, peak_pos=0.68),
        3.85,
    )
    wait(0.15)
    # Bar 2: Yearning sigh (microtonal slide into F#3 -> E3 -> A3)
    cello.play_note(
        vibrato_env(54, 1.85, scoop=-0.45, scoop_frac=0.18, vib_depth=0.12, vib_rate_hz=5.0),
        swell_env(0.62, start=0.20, end=0.38, peak_pos=0.55),
        1.85,
    )
    cello.play_note(
        vibrato_env(52, 0.95, glide_from=54, glide_frac=0.22, vib_depth=0.08),
        pad_env(0.52, 0.48, 0.42, 0.95),
        0.95,
    )
    cello.play_note(
        vibrato_env(57, 1.05, glide_from=52, glide_frac=0.20, vib_depth=0.10),
        pad_env(0.46, 0.56, 0.48, 1.05),
        1.05,
    )
    wait(0.15)
    # Bar 3: Gmaj9(#11) — Cello reaches lovingly up to B3 -> C#4!
    cello.play_note(
        vibrato_env(59, 1.9, scoop=-0.25, vib_depth=0.12),
        swell_env(0.66, start=0.36, end=0.48, peak_pos=0.6),
        1.9,
    )
    cello.play_note(
        vibrato_env(61, 2.0, glide_from=59, glide_frac=0.18, vib_depth=0.14),
        swell_env(0.72, start=0.46, end=0.52, peak_pos=0.65),
        2.0,
    )
    wait(0.1)
    # Bar 4: Build -> hands spotlight to Violin!
    cello.play_note(
        vibrato_env(62, 1.95, glide_from=61, glide_frac=0.20, vib_depth=0.12),
        swell_env(0.74, start=0.50, end=0.58, peak_pos=0.65),
        1.95,
    )
    cello.play_note(
        vibrato_env(64, 2.05, glide_from=62, glide_frac=0.22, vib_depth=0.15),
        swell_env(0.78, start=0.56, end=0.46, peak_pos=0.72),
        2.05,
    )

    # Bar 5-7: Warm singing counter-melody beneath Violin
    counter = [
        (59, 1.95, 57, 0.62, 0.56),   # B3 (Bm9)
        (57, 1.05, 59, 0.58, 0.52),   # A3
        (54, 1.0,  57, 0.56, 0.50),   # F#3
        (55, 1.95, 54, 0.66, 0.58),   # G3 (Gmaj9)
        (57, 1.0,  55, 0.64, 0.58),   # A3
        (59, 1.05, 57, 0.68, 0.60),   # B3
        (55, 1.95, 59, 0.68, 0.62),   # G3 (Em9)
        (58, 1.95, 55, 0.78, 0.70),   # A#3 (F#7/A# dramatic lift!)
    ]
    for pitch, dur, gfrom, v1, v2 in counter:
        cello.play_note(
            vibrato_env(pitch, dur, glide_from=gfrom, glide_frac=0.20, vib_depth=0.11),
            pad_env(v1 * 0.85, v1, v2, dur),
            dur,
        )
    # Bar 8: Bbmaj9(#11) — Rich passionate baritone foundation (F3 -> A3)
    cello.play_note(
        vibrato_env(53, 2.0, glide_from=58, glide_frac=0.18, vib_depth=0.13),
        swell_env(0.84, start=0.68, end=0.74, peak_pos=0.48),
        2.0,
    )
    cello.play_note(
        vibrato_env(57, 2.0, glide_from=53, glide_frac=0.20, vib_depth=0.13),
        pad_env(0.76, 0.82, 0.72, 2.0),
        2.0,
    )
    # Bar 9: C6/9 (G3 -> E3)
    cello.play_note(
        vibrato_env(55, 2.0, glide_from=57, glide_frac=0.20, vib_depth=0.11),
        pad_env(0.74, 0.68, 0.58, 2.0),
        2.0,
    )
    cello.play_note(
        vibrato_env(52, 2.0, glide_from=55, glide_frac=0.22, vib_depth=0.10),
        pad_env(0.60, 0.54, 0.42, 2.0),
        2.0,
    )
    # Bar 10: Home resolution to warm D3 fading to silence
    cello.play_note(
        vibrato_env(50, 5.2, glide_from=52, glide_frac=0.12, vib_depth=0.09, vib_rate_hz=4.4),
        swell_env(0.56, start=0.44, end=0.02, peak_pos=0.22),
        5.2,
    )


# ---------------------------------------------------------------------------
# Solo Violin — Signature Soaring Melody with Vocal Slides & Vibrato
# ---------------------------------------------------------------------------
def violin_part():
    # Wait through intimate Intro (bars 1-4)
    wait(15.75)
    # Gentle pickup sigh leading into Bar 5!
    violin.play_note(
        vibrato_env(64, 0.25, scoop=-0.3, vib_depth=0.0),
        pad_env(0.28, 0.48, 0.56, 0.25),
        0.25,
    )

    # Bar 5 (Bm9, 16-20): Memorable soaring leap F#4 -> D5 -> C#5 -> A4 -> B4
    melody = [
        # (pitch, dur, glide_from, scoop, vib_depth, v_start, v_peak, v_end)
        (66, 0.75, 64,   0.0,  0.10, 0.55, 0.68, 0.64),  # F#4
        (74, 1.25, 66,   0.0,  0.16, 0.68, 0.80, 0.72),  # D5 (gliding 6th leap!)
        (73, 0.50, 74,   0.0,  0.08, 0.68, 0.70, 0.62),  # C#5
        (69, 0.50, 73,   0.0,  0.06, 0.60, 0.62, 0.58),  # A4
        (71, 1.00, 69,   0.0,  0.14, 0.62, 0.74, 0.68),  # B4

        # Bar 6 (Gmaj9, 20-24): Reach higher! F#5 -> E5 -> D5 -> A5!
        (78, 1.25, 71,   0.0,  0.17, 0.72, 0.84, 0.76),  # F#5 (soaring 5th leap!)
        (76, 0.50, 78,   0.0,  0.08, 0.72, 0.74, 0.66),  # E5
        (74, 0.50, 76,   0.0,  0.06, 0.64, 0.66, 0.64),  # D5
        (81, 1.75, 74,   0.0,  0.18, 0.70, 0.88, 0.78),  # A5 (radiant peak!)

        # Bar 7 (Em9 -> F#7b13/A#, 24-28): Rising chromatic tension!
        (79, 1.00, 81,   0.0,  0.14, 0.74, 0.80, 0.74),  # G5
        (78, 0.50, 79,   0.0,  0.08, 0.72, 0.74, 0.70),  # F#5
        (76, 0.50, 78,   0.0,  0.06, 0.70, 0.72, 0.74),  # E5
        (78, 0.50, 76,   0.0,  0.08, 0.74, 0.78, 0.78),  # F#5
        (80, 0.50, 78,   0.0,  0.10, 0.78, 0.84, 0.84),  # G#5 (twist!)
        (81, 1.00, 80,   0.0,  0.16, 0.84, 0.92, 0.88),  # A5 (leading suspension into Bbmaj9!)

        # Bar 8 (Bbmaj9#11, 28-32): BREATHTAKING SUNRISE BLOOM!
        (81, 1.25, None, 0.0,  0.20, 0.88, 0.95, 0.88),  # A5 held common-tone blossom!
        (84, 0.75, 81,   0.0,  0.16, 0.86, 0.94, 0.90),  # C6
        (86, 1.25, 84,   0.0,  0.20, 0.90, 0.96, 0.86),  # D6 (SUMMIT OF THE PIECE!)
        (84, 0.75, 86,   0.0,  0.15, 0.84, 0.86, 0.78),  # C6

        # Bar 9 (C6/9, 32-36): Majestic suspended ascent!
        (86, 1.25, 84,   0.0,  0.18, 0.82, 0.88, 0.78),  # D6 (9th of C!)
        (84, 0.75, 86,   0.0,  0.12, 0.76, 0.78, 0.70),  # C6
        (81, 1.00, 84,   0.0,  0.14, 0.70, 0.74, 0.68),  # A5
        (83, 1.00, 81,   0.0,  0.16, 0.70, 0.78, 0.72),  # B5 (maj7 glow leaning into C#6!)

        # Bar 10 (Dmaj9, 36-41.2): Tender film-score resolution!
        (85, 1.50, 83,   0.0,  0.16, 0.74, 0.78, 0.62),  # C#6 (half-step sigh up to heaven!)
        (83, 0.50, 85,   0.0,  0.08, 0.60, 0.56, 0.50),  # B5
        (81, 3.20, 83,   0.0,  0.13, 0.54, 0.52, 0.02),  # A5 floating fade to silence!
    ]

    for pitch, dur, gfrom, scoop, vdepth, vs, vp, ve in melody:
        p_env = vibrato_env(
            pitch, dur,
            glide_from=gfrom,
            glide_frac=0.19 if gfrom is not None else 0.0,
            scoop=scoop,
            vib_depth=vdepth,
            vib_rate_hz=5.6 if pitch >= 78 else 5.1,
            vib_delay_frac=0.22 if dur >= 1.0 else 0.35,
        )
        vol_env = swell_env(vp, start=vs, end=ve, peak_pos=0.45 if dur < 1.5 else 0.38)
        violin.play_note(p_env, vol_env, dur)


# ---------------------------------------------------------------------------
# Flute — Airy Lydian Echoes & Climax Harmony
# ---------------------------------------------------------------------------
def flute_part():
    # Bar 3: Gentle echo over Gmaj9(#11) (beats 8-12)
    wait(8.5)
    for pitch, dur, v in [(78, 1.0, 0.44), (76, 0.5, 0.38), (73, 1.0, 0.40), (74, 1.0, 0.44)]:
        flute.play_note(vibrato_env(pitch, dur, vib_depth=0.09, vib_rate_hz=5.2), swell_env(v, 0.14, 0.16), dur)
    # Bar 4: Soaring ascending run propelling into Bar 5! (beats 12-16)
    wait(1.0)
    run = [(69, 0.5, 0.42), (71, 0.5, 0.46), (73, 0.5, 0.50), (74, 0.5, 0.54), (76, 0.5, 0.58), (78, 0.5, 0.62)]
    for pitch, dur, v in run:
        flute.play_note(pitch, v, dur)

    # Bar 5-6: Gentle answering counter-harmony in gaps
    wait(2.0)
    flute.play_note(vibrato_env(78, 1.0, vib_depth=0.10), swell_env(0.46, 0.18, 0.16), 1.0)
    flute.play_note(vibrato_env(76, 1.0, glide_from=78, glide_frac=0.18, vib_depth=0.08), pad_env(0.44, 0.40, 0.28, 1.0), 1.0)
    wait(2.0)
    flute.play_note(vibrato_env(83, 1.0, vib_depth=0.11), swell_env(0.50, 0.22, 0.18), 1.0)
    flute.play_note(vibrato_env(81, 1.0, glide_from=83, glide_frac=0.18, vib_depth=0.10), pad_env(0.48, 0.46, 0.34, 1.0), 1.0)

    # Bar 7: Climb to climax (beats 24-28)
    for pitch, dur, v in [(74, 1.0, 0.50), (76, 1.0, 0.56), (74, 1.0, 0.60), (76, 1.0, 0.66)]:
        flute.play_note(vibrato_env(pitch, dur, vib_depth=0.11), swell_env(v, v * 0.6, v * 0.8), dur)

    # Bar 8: Bbmaj9(#11) — Ethereal luminous harmony beneath Violin! (28-32)
    for pitch, dur, v in [(77, 1.25, 0.72), (79, 0.75, 0.74), (81, 1.25, 0.78), (79, 0.75, 0.70)]:
        flute.play_note(vibrato_env(pitch, dur, vib_depth=0.13), swell_env(v, v * 0.7, v * 0.65), dur)

    # Bar 9: C6/9 (32-36)
    for pitch, dur, v in [(79, 1.25, 0.68), (76, 0.75, 0.60), (74, 1.0, 0.54), (76, 1.0, 0.56)]:
        flute.play_note(vibrato_env(pitch, dur, vib_depth=0.11), swell_env(v, v * 0.7, v * 0.6), dur)

    # Bar 10: Breathless fading resolution (36-41)
    flute.play_note(vibrato_env(78, 2.0, vib_depth=0.10), swell_env(0.50, 0.36, 0.24, 0.35), 2.0)
    flute.play_note(vibrato_env(76, 2.8, glide_from=78, glide_frac=0.16, vib_depth=0.08), swell_env(0.32, 0.26, 0.02, 0.25), 2.8)


# ---------------------------------------------------------------------------
# French Horn — Golden Noble Warmth (Enters Bar 4 -> Heroic Climax!)
# ---------------------------------------------------------------------------
def horn_part():
    wait(12.0)
    # Bar 4: Soft noble swell into theme
    horn.play_note(52, swell_env(0.46, 0.08, 0.34, 0.7), 2.0)  # E3
    horn.play_note(55, swell_env(0.54, 0.32, 0.42, 0.7), 2.0)  # G3

    # Bar 5-7: Warm harmonic backbone
    horn_notes = [
        (59, 4.0, 0.48, 0.42),  # B3 (Bm9)
        (55, 4.0, 0.52, 0.48),  # G3 (Gmaj9)
        (55, 2.0, 0.56, 0.54),  # G3 (Em9)
        (58, 2.0, 0.68, 0.66),  # A#3 (F#7/A# -> Bb common tone!)
    ]
    for p, d, vp, ve in horn_notes:
        horn.play_note(p, swell_env(vp, vp * 0.68, ve, 0.62), d)

    # Bar 8: Bbmaj9(#11) — HEROIC GLOW!
    horn.play_note(65, swell_env(0.74, 0.48, 0.60, 0.45), 2.5)  # F4
    horn.play_note(64, swell_env(0.66, 0.55, 0.48, 0.45), 1.5)  # E4 (#11 shimmer!)

    # Bar 9: C6/9 — Expansive ascent!
    horn.play_note(67, swell_env(0.68, 0.46, 0.48, 0.45), 2.5)  # G4
    horn.play_note(64, swell_env(0.56, 0.46, 0.36, 0.45), 1.5)  # E4

    # Bar 10: Dmaj9 — Sunset golden cadence!
    horn.play_note(62, swell_env(0.50, 0.38, 0.02, 0.25), 5.0)  # D4


# ---------------------------------------------------------------------------
# String Ensemble — 3 Independent Wide-Panned Voices with Breathing Envelopes
# ---------------------------------------------------------------------------
def _play_voice_track(inst, events):
    """Play a monophonic sequence of (pitch, dur, vol_env) or (None, dur, None) rests."""
    for pitch, dur, env in events:
        if pitch is None:
            wait(dur)
        else:
            inst.play_note(pitch, env, dur)


def strings_low_part():
    _play_voice_track(strings_low, [
        (None, 1.0, None),
        (54, 3.0, swell_env(0.30, 0.02, 0.22, 0.72)),   # F#3 (Dmaj9)
        (52, 4.0, swell_env(0.38, 0.20, 0.30, 0.62)),   # E3  (F#m11)
        (55, 4.0, swell_env(0.48, 0.28, 0.40, 0.65)),   # G3  (Gmaj9#11)
        (55, 2.0, pad_env(0.40, 0.50, 0.54, 2.0)),      # G3  (A13sus4)
        (55, 2.0, pad_env(0.54, 0.62, 0.50, 2.0)),      # G3  (A9)
        (54, 4.0, swell_env(0.58, 0.42, 0.50, 0.55)),   # F#3 (Bm9)
        (55, 4.0, swell_env(0.64, 0.48, 0.54, 0.55)),   # G3  (Gmaj9)
        (55, 2.0, pad_env(0.54, 0.62, 0.64, 2.0)),      # G3  (Em9)
        (56, 2.0, pad_env(0.64, 0.74, 0.72, 2.0)),      # G#3 (F#7/A#)
        (53, 4.0, swell_env(0.76, 0.62, 0.64, 0.36)),   # F3  (Bbmaj9#11)
        (55, 4.0, swell_env(0.68, 0.60, 0.46, 0.38)),   # G3  (C6/9)
        (54, 5.2, swell_env(0.52, 0.44, 0.02, 0.22)),   # F#3 (Dmaj9#11)
    ])


def strings_mid_part():
    _play_voice_track(strings_mid, [
        (None, 1.0, None),
        (61, 3.0, swell_env(0.26, 0.02, 0.18, 0.72)),   # C#4
        (59, 4.0, swell_env(0.34, 0.18, 0.26, 0.62)),   # B3
        (61, 4.0, swell_env(0.44, 0.26, 0.36, 0.65)),   # C#4 (#11!)
        (62, 2.0, pad_env(0.36, 0.46, 0.50, 2.0)),      # D4
        (61, 2.0, pad_env(0.50, 0.58, 0.46, 2.0)),      # C#4
        (61, 4.0, swell_env(0.54, 0.38, 0.46, 0.55)),   # C#4
        (62, 4.0, swell_env(0.60, 0.44, 0.50, 0.55)),   # D4
        (62, 2.0, pad_env(0.50, 0.58, 0.60, 2.0)),      # D4
        (62, 2.0, pad_env(0.60, 0.70, 0.68, 2.0)),      # D4
        (62, 4.0, swell_env(0.74, 0.60, 0.62, 0.36)),   # D4  (Bbmaj9)
        (64, 4.0, swell_env(0.66, 0.58, 0.44, 0.38)),   # E4  (C6/9)
        (61, 5.2, swell_env(0.50, 0.42, 0.02, 0.22)),   # C#4 (Dmaj9)
    ])


def strings_high_part():
    _play_voice_track(strings_high, [
        (None, 1.0, None),
        (64, 3.0, swell_env(0.24, 0.02, 0.18, 0.72)),   # E4
        (66, 4.0, swell_env(0.32, 0.16, 0.26, 0.62)),   # F#4
        (66, 4.0, swell_env(0.42, 0.24, 0.34, 0.65)),   # F#4
        (69, 4.0, swell_env(0.52, 0.34, 0.44, 0.62)),   # A4
        (69, 4.0, swell_env(0.56, 0.40, 0.48, 0.55)),   # A4
        (66, 4.0, swell_env(0.60, 0.44, 0.50, 0.55)),   # F#4
        (66, 4.0, swell_env(0.68, 0.50, 0.64, 0.70)),   # F#4 -> common tone sigh!
        (64, 4.0, swell_env(0.74, 0.60, 0.62, 0.36)),   # E4 (#11 shimmer on Bbmaj9!)
        (69, 4.0, swell_env(0.64, 0.56, 0.42, 0.38)),   # A4 (C6/9)
        (68, 5.2, swell_env(0.48, 0.40, 0.02, 0.22)),   # G#4 (Dmaj9#11 halo!)
    ])


# ---------------------------------------------------------------------------
# Choir Aahs — 2 Ethereal Voices Saved Strictly for the Sunrise Climax!
# ---------------------------------------------------------------------------
def choir_low_part():
    _play_voice_track(choir_low, [
        (None, 26.5, None),
        (58, 1.5, swell_env(0.42, 0.04, 0.42, 0.90)),   # A#3
        (58, 4.0, swell_env(0.62, 0.44, 0.52, 0.35)),   # Bb3 (Bbmaj9)
        (60, 4.0, swell_env(0.56, 0.46, 0.34, 0.35)),   # C4  (C6/9)
        (62, 5.0, swell_env(0.42, 0.34, 0.02, 0.22)),   # D4  (Dmaj9)
    ])


def choir_high_part():
    _play_voice_track(choir_high, [
        (None, 26.5, None),
        (66, 1.5, swell_env(0.40, 0.04, 0.40, 0.90)),   # F#4
        (69, 4.0, swell_env(0.64, 0.46, 0.54, 0.35)),   # A4  (maj7 shimmer!)
        (67, 4.0, swell_env(0.58, 0.48, 0.34, 0.35)),   # G4  (C6/9)
        (69, 5.0, swell_env(0.44, 0.36, 0.02, 0.22)),   # A4  (Dmaj9)
    ])


# ---------------------------------------------------------------------------
# Pizzicato Strings — Interlocking 3-3-2 Buoyant Pulse
# ---------------------------------------------------------------------------
def pizz_part():
    wait(8.0)
    pattern = [0.0, 0.75, 1.5, 2.0, 2.75, 3.5]
    bars = [
        ([55, 62, 66, 61, 62, 66], 0.42),  # Bar 3 Gmaj9#11
        ([57, 64, 67, 62, 64, 69], 0.48),  # Bar 4 A13sus4 -> A9
        ([59, 66, 69, 62, 66, 73], 0.56),  # Bar 5 Bm9
        ([55, 62, 66, 69, 62, 66], 0.60),  # Bar 6 Gmaj9
        ([52, 59, 62, 58, 62, 66], 0.64),  # Bar 7 Em9 -> F#7/A#
        ([58, 65, 69, 62, 65, 72], 0.62),  # Bar 8 Bbmaj9#11
        ([60, 67, 69, 64, 67, 74], 0.48),  # Bar 9 C6/9 (gently thinning out)
    ]
    for bar_idx, (notes, vel) in enumerate(bars):
        t = 0.0
        for i, onset in enumerate(pattern):
            wait(onset - t)
            t = onset
            accent = 0.08 if i in (0, 3) else 0.0
            pizz.play_note(notes[i], vel + accent, 0.32, properties="articulation: staccato", blocking=False)
        wait(4.0 - t)
    current_clock().wait_for_children_to_finish()


# ---------------------------------------------------------------------------
# Acoustic Bass — Warm Grounded Foundation
# ---------------------------------------------------------------------------
def bass_part():
    wait(8.0)
    lines = [
        # (pitch, dur, vel)
        (43, 2.0, 0.54), (43, 1.0, 0.42), (38, 1.0, 0.46),  # Bar 3 G
        (45, 2.0, 0.56), (45, 1.0, 0.48), (40, 1.0, 0.52),  # Bar 4 A
        (47, 1.5, 0.64), (42, 0.5, 0.48), (47, 1.5, 0.56), (45, 0.5, 0.48),  # Bar 5 Bm
        (43, 1.5, 0.66), (38, 0.5, 0.50), (43, 1.5, 0.58), (42, 0.5, 0.52),  # Bar 6 G
        (40, 1.5, 0.68), (43, 0.5, 0.54), (46, 2.0, 0.72),  # Bar 7 Em -> A#!
        (46, 2.5, 0.78), (41, 1.5, 0.62),                   # Bar 8 Bb
        (48, 2.5, 0.72), (43, 1.5, 0.56),                   # Bar 9 C
        (38, 5.2, 0.62),                                    # Bar 10 D home!
    ]
    for p, d, v in lines:
        bass.play_note(p, swell_env(v, v * 0.85, v * 0.55 if d < 4 else 0.02, 0.15), d)


# ---------------------------------------------------------------------------
# Timpani — Dramatic Swells & Resonant Bass Punctuation
# ---------------------------------------------------------------------------
def timpani_part():
    # Soft roll building into Bar 5 (beats 14.5 - 16.0)
    wait(14.5)
    for i in range(6):
        timpani.play_note(45, 0.16 + i * 0.06, 0.35, blocking=False)
        wait(0.25)
    # Bar 5 arrival
    timpani.play_note(47, 0.52, 1.6, blocking=False)
    wait(4.0)
    # Bar 6 arrival
    timpani.play_note(43, 0.56, 1.6, blocking=False)
    wait(4.0)
    # Bar 7: Em then HUGE crescendo roll into Bar 8 Bbmaj9(#11)!
    timpani.play_note(40, 0.54, 1.4, blocking=False)
    wait(2.0)
    for i in range(10):
        timpani.play_note(46, 0.22 + i * 0.065, 0.32, blocking=False)
        wait(0.20)
    # Bar 8: Bb1 resonant sunrise strike!
    timpani.play_note(34, 0.82, 2.8, blocking=False)
    wait(4.0)
    # Bar 9: C2 majestic strike
    timpani.play_note(36, 0.72, 2.6, blocking=False)
    wait(4.0)
    # Bar 10: D2 warm home resolution heartbeat!
    timpani.play_note(38, 0.62, 3.6, blocking=False)
    current_clock().wait_for_children_to_finish()


# ---------------------------------------------------------------------------
# Drums (GM Kit 128, 0) — Tasteful Cinematic Pulse & Suspended Cymbal Shimmer
# ---------------------------------------------------------------------------
KICK = 36
RIM = 37
SNARE = 38
HH_CLOSED = 42
HH_OPEN = 46
TOM_LOW = 45
CRASH = 49
RIDE = 51
TAMB = 54

def drums_part():
    # Bar 3: Whisper-light shaker/closed-hat pulse enters (beats 8-12)
    wait(8.0)
    for i in range(16):
        accent = 0.08 if i % 4 == 0 else (0.04 if i % 2 == 0 else 0.0)
        drums.play_note(HH_CLOSED, 0.14 + accent + i * 0.005, 0.12, blocking=False)
        wait(0.25)

    # Bar 4: Build with gentle kick & ride shimmer (beats 12-16)
    for i in range(16):
        accent = 0.08 if i % 4 == 0 else 0.0
        drums.play_note(HH_CLOSED, 0.20 + accent + i * 0.007, 0.12, blocking=False)
        if i in (0, 6, 10, 14):
            drums.play_note(KICK, 0.34 + i * 0.01, 0.25, blocking=False)
        if i in (4, 12):
            drums.play_note(RIM, 0.28 + i * 0.008, 0.2, blocking=False)
        wait(0.25)

    # Bars 5-7: Flowing cinematic groove! (beats 16-28)
    for bar in range(3):
        v_boost = bar * 0.05
        for i in range(16):
            accent = 0.09 if i % 4 == 0 else (0.04 if i % 2 == 0 else 0.0)
            drums.play_note(HH_CLOSED, 0.26 + v_boost + accent, 0.12, blocking=False)
            if i % 4 == 2:
                drums.play_note(TAMB, 0.18 + v_boost, 0.15, blocking=False)
            if i in (0, 6, 10):
                drums.play_note(KICK, 0.44 + v_boost, 0.28, blocking=False)
            if i in (4, 12) and not (bar == 2 and i >= 12):
                drums.play_note(RIM, 0.36 + v_boost, 0.22, blocking=False)
            # Exciting pickup tom fill leading to the climax!
            if bar == 2 and i >= 10:
                drums.play_note(SNARE if i % 2 == 0 else TOM_LOW, 0.28 + (i - 10) * 0.06, 0.22, blocking=False)
            wait(0.25)

    # Bar 8: Bbmaj9(#11) — BRIGHT SUNRISE CRASH + open heroic feel! (beats 28-32)
    drums.play_note(CRASH, 0.62, 2.8, blocking=False)
    for i in range(8):
        if i in (0, 3, 5):
            drums.play_note(KICK, 0.66 if i == 0 else 0.50, 0.30, blocking=False)
        drums.play_note(RIDE, 0.34 if i % 2 == 0 else 0.24, 0.42, blocking=False)
        if i in (2, 6):
            drums.play_note(RIM, 0.34, 0.22, blocking=False)
        wait(0.5)

    # Bar 9: C6/9 — Spacious glowing ride shimmer (beats 32-36)
    drums.play_note(KICK, 0.50, 0.35, blocking=False)
    for i in range(8):
        drums.play_note(RIDE, 0.28 - i * 0.015, 0.42, blocking=False)
        if i == 3:
            drums.play_note(KICK, 0.38, 0.30, blocking=False)
        wait(0.5)

    # Bar 10: Soft farewell ride shimmer (beat 36)
    drums.play_note(RIDE, 0.28, 2.2, blocking=False)
    current_clock().wait_for_children_to_finish()


# ---------------------------------------------------------------------------
# Fork Everything & Render!
# ---------------------------------------------------------------------------
s.fork(piano_part)
s.fork(harp_part)
s.fork(celesta_part)
s.fork(violin_part)
s.fork(cello_part)
s.fork(flute_part)
s.fork(horn_part)
s.fork(strings_low_part)
s.fork(strings_mid_part)
s.fork(strings_high_part)
s.fork(choir_low_part)
s.fork(choir_high_part)
s.fork(pizz_part)
s.fork(bass_part)
s.fork(timpani_part)
s.fork(drums_part)

tempo_curve()
s.wait_for_children_to_finish()
perf = s.stop_transcribing()


def _trim_same_pitch_overlaps(performance, gap_beats=0.02):
    """Ensure same-pitch notes within a part release slightly before re-attacking,
    preventing single-channel GM MIDI collisions while keeping full polyphony."""
    for part in performance.parts:
        by_pitch = {}
        for note in part.get_note_iterator():
            p = note.pitch
            if isinstance(p, (int, float)):
                by_pitch.setdefault(int(round(p)), []).append(note)
        for notes in by_pitch.values():
            notes.sort(key=lambda n: n.start_beat)
            for a, b in zip(notes, notes[1:]):
                if a.end_beat > b.start_beat - gap_beats:
                    a.length = max(0.02, (b.start_beat - gap_beats) - a.start_beat)


_trim_same_pitch_overlaps(perf)
print(f"Transcribed performance: {perf.end_beat:.2f} beats, {len(perf.parts)} parts")

info = render_performance(
    perf,
    MP3_PATH,
    midi_path=MID_PATH,
    presets={
        "Grand Piano": 0,          # Acoustic Grand Piano
        "Harp": 46,                # Orchestral Harp
        "Celesta": 8,              # Celesta
        "Solo Violin": 40,         # Violin
        "Cello": 42,               # Cello
        "Flute": 73,               # Flute
        "French Horn": 60,         # French Horn
        "Strings Low": 48,         # String Ensemble 1
        "Strings Mid": 48,         # String Ensemble 1
        "Strings High": 49,        # Slow Strings (String Ensemble 2)
        "Pizzicato": 45,           # Pizzicato Strings
        "Acoustic Bass": 32,       # Acoustic Bass
        "Choir Low": 52,           # Choir Aahs
        "Choir High": 52,          # Choir Aahs
        "Timpani": 47,             # Timpani
        "Drums": (128, 0),         # Standard Drum Kit
    },
    pan={
        "Grand Piano": -0.22,
        "Harp": 0.62,
        "Celesta": -0.58,
        "Solo Violin": -0.34,
        "Cello": 0.36,
        "Flute": -0.54,
        "French Horn": 0.50,
        "Strings Low": -0.68,
        "Strings Mid": 0.0,
        "Strings High": 0.68,
        "Pizzicato": 0.34,
        "Acoustic Bass": 0.0,
        "Choir Low": -0.52,
        "Choir High": 0.52,
        "Timpani": -0.30,
        "Drums": 0.0,
    },
    gain_db={
        "Grand Piano": 0.2,
        "Harp": 1.6,
        "Celesta": 0.4,
        "Solo Violin": 2.8,
        "Cello": 0.8,
        "Flute": 0.8,
        "French Horn": -2.4,
        "Strings Low": -4.6,
        "Strings Mid": -5.0,
        "Strings High": -1.2,
        "Pizzicato": -0.8,
        "Acoustic Bass": 1.2,
        "Choir Low": -5.2,
        "Choir High": -3.2,
        "Timpani": -1.4,
        "Drums": -2.8,
    },
    pitch_bend_range=12,
)
print("Render info:", info)
