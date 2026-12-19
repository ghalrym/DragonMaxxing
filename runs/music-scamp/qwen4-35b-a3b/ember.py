#!/usr/bin/env python3
"""
EMBER — a short orchestral tone-poem (~25s) composed with SCAMP.

Narrative arc: a smoldering low drone kindles into a yearning violin melody,
accelerates into a blazing full-ensemble climax, then ritards back to embers.

SCAMP strengths exploited:
  * tempo curve  — accelerando 72->116 BPM into the climax, ritardando 116->60 out
  * volume envelopes — continuous swells/crescendos/decrescendos on every voice
  * pitch envelopes  — expressive microtonal bends + a soaring glissando sweep
  * polyphonic forks — seven independent concurrent voices
  * headless fast-forward transcription -> per-part TinySoundFont render

Timing model: note beats are relative to beat 0 (transcription origin), and the
tempo curve is therefore also expressed relative to beat 0. All notes are played
blocking and intra-part note spans never overlap (render_scamp exports each part
to a single MIDI channel, max_channels=1).
"""
import sys, os
sys.path.insert(0, "/home/andrew/.t3/projects/the-dragon-test/.venv-scamp")

from scamp import *
from clockblocks.moment import Moment
from expenvelope import Envelope
from render_scamp import render_performance

OUT = "/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/qwen4-35b-a3b"
MP3 = os.path.join(OUT, "ember.mp3")
MIDI = os.path.join(OUT, "ember.mid")

# ---------------------------------------------------------------- session/tempo
s = Session(tempo=72)
s.fast_forward_to_beat(1000)          # headless fast-forward mode
# Tempo arc RELATIVE to beat 0 (the piece's real start in transcription coords):
#   beats 0-22  : accelerando 72 -> 116 BPM  (kindling -> blaze)
#   beats 22-34 : ritardando  116 -> 60 BPM  (blaze -> embers)
s.set_tempo_targets([116, 60], [Moment.at_beat(22), Moment.at_beat(34)])

# ---------------------------------------------------------------- instruments
bass   = s.new_part("Contrabass")
cello  = s.new_part("Cello")
viola  = s.new_part("Viola")
violin = s.new_part("Violin")
harp   = s.new_part("Orchestral Harp")
horn   = s.new_part("French Horn")
timps  = s.new_part("Timpani")

s.start_transcribing()

# ---------------------------------------------------------------- helpers
def swell(length, lo, hi, peak_frac=0.65, curve=1.5):
    """Volume envelope: rise lo->hi (late curve = natural swell), then ease off."""
    return Envelope.from_levels_and_durations(
        (lo, hi, hi * 0.72),
        (length * peak_frac, length * (1 - peak_frac)),
        curve_shapes=(curve, -0.5),
    )

def fade(length, hi, lo=0.06):
    """Volume envelope: decaying tail from hi down to lo."""
    return Envelope.from_levels_and_durations((hi, lo), (length,), curve_shapes=(-0.8,))

def bend(p0, p1, length, curve=0.0):
    """Pitch envelope gliding p0->p1 (microtonal allowed) over `length` beats."""
    return Envelope.from_levels_and_durations((p0, p1), (length,), curve_shapes=(curve,))

# ---------------------------------------------------------------- BASS (drone)
def bass_line():
    clk = current_clock()
    clk.wait_until(0);  bass.play_note(38, swell(9, 0.10, 0.34), 9.0)          # D2 smolder
    clk.wait_until(9);  bass.play_note(45, swell(6, 0.20, 0.45), 6.0)          # A2 lift
    clk.wait_until(16); bass.play_note(38, swell(7, 0.35, 0.80, curve=2.0), 7.0)  # D2 surge
    clk.wait_until(23); bass.play_note(33, swell(5, 0.80, 0.55), 5.0)          # A1 blaze root
    clk.wait_until(28); bass.play_note(38, fade(6.0, 0.50), 6.0)               # fade to embers
s.fork(bass_line, name="bass")

# ---------------------------------------------------------------- CELLO (melodic bass)
def cello_line():
    clk = current_clock()
    clk.wait_until(1);  cello.play_note(50, swell(4, 0.16, 0.34), 4.0)         # D3
    clk.wait_until(5);  cello.play_note(53, swell(4, 0.20, 0.40), 4.0)         # F3
    clk.wait_until(9);  cello.play_note(50, swell(4, 0.30, 0.55), 4.0)         # D3
    clk.wait_until(13); cello.play_note(57, swell(3, 0.40, 0.65), 3.0)         # A3
    clk.wait_until(16); cello.play_note(55, swell(4, 0.50, 0.80, curve=2.0), 4.0)  # G3 surge
    clk.wait_until(21); cello.play_note(57, swell(3, 0.85, 0.95, curve=2.5), 3.0)  # A3 blaze
    clk.wait_until(25); cello.play_note(50, swell(4, 0.70, 0.40), 4.0)         # D3 settle
    clk.wait_until(30); cello.play_note(38, fade(5.0, 0.35), 5.0)              # final fade
s.fork(cello_line, name="cello")

# ---------------------------------------------------------------- VIOLA (inner harmony)
def viola_line():
    clk = current_clock()
    clk.wait_until(8);  viola.play_note(57, swell(6, 0.18, 0.42), 6.0)         # A3 pad
    clk.wait_until(14); viola.play_note(58, swell(6, 0.30, 0.55), 6.0)         # Bb3
    clk.wait_until(20); viola.play_note(61, swell(4, 0.55, 0.85, curve=2.0), 4.0)  # C#4 brightness
    clk.wait_until(24); viola.play_note(57, swell(5, 0.60, 0.35), 5.0)         # A3
    clk.wait_until(29); viola.play_note(50, fade(5.0, 0.30), 5.0)
s.fork(viola_line, name="viola")

# ---------------------------------------------------------------- VIOLIN (hero melody)
def violin_line():
    clk = current_clock()
    # yearning rising phrase (enters as the fire catches)
    clk.wait_until(8);    violin.play_note(62, swell(2, 0.30, 0.55), 2.0)      # D4
    clk.wait_until(10);   violin.play_note(65, swell(2, 0.35, 0.60), 2.0)      # F4
    clk.wait_until(12);   violin.play_note(69, swell(2, 0.45, 0.70), 2.0)      # A4
    clk.wait_until(14);   violin.play_note(bend(70, 70.35, 1.5), swell(1.5, 0.55, 0.75), 1.5)  # Bb4 lift
    clk.wait_until(15.5); violin.play_note(69, swell(1.5, 0.60, 0.70), 1.5)    # A4
    clk.wait_until(17);   violin.play_note(67, swell(1.0, 0.55, 0.65), 1.0)    # G4
    clk.wait_until(18);   violin.play_note(65, swell(2.0, 0.50, 0.72), 2.0)    # F4
    # blaze: soaring glissando sweep D5->A5 then high sustain
    clk.wait_until(20);   violin.play_note(bend(74, 81, 2.0, curve=1.2), swell(2.0, 0.80, 1.0, curve=2.5), 2.0)  # gliss D5->A5
    clk.wait_until(22);   violin.play_note(81, swell(2.0, 1.0, 0.90, curve=2.0), 2.0)   # A5 blaze
    clk.wait_until(24);   violin.play_note(bend(77, 76.6, 2.0), swell(2.0, 0.85, 0.60), 2.0)  # F5 ache
    # settle: final soaring note, microtonal bend, fading
    clk.wait_until(27);   violin.play_note(bend(74, 74.2, 5.0, curve=0.6),
                                           Envelope.from_levels_and_durations((0.70, 0.30, 0.05), (2.4, 2.6), curve_shapes=(1.0, -0.9)), 5.0)  # D5 fade
s.fork(violin_line, name="violin")

# ---------------------------------------------------------------- HARP (arpeggios)
def harp_line():
    clk = current_clock()
    chords = [
        (0,  8,  [50, 53, 57, 62]),   # Dm
        (8,  14, [58, 62, 65, 70]),   # Bb
        (14, 20, [55, 58, 62, 67]),   # Gm
        (20, 26, [57, 61, 64, 69]),   # A (dominant)
        (26, 34, [50, 53, 57, 62]),   # Dm return
    ]
    for (start, end, notes) in chords:
        step = 0.5 if start >= 8 else 1.0     # eighths once the fire is going
        seq = notes + notes[-2:0:-1]          # up then down
        b = start
        i = 0
        while b < end - 0.01:
            dur = min(step * 0.9, end - b)    # <= step so notes never overlap
            vol = 0.16 + 0.30 * min(1.0, b / 22.0)   # grows with the accelerando
            if b >= 26:
                vol *= max(0.2, 1.0 - (b - 26) / 8.0)  # fade in the outro
            clk.wait_until(b)
            harp.play_note(seq[i % len(seq)], vol, dur)
            b += step
            i += 1
s.fork(harp_line, name="harp")

# ---------------------------------------------------------------- HORN (warm support)
def horn_line():
    clk = current_clock()
    clk.wait_until(12); horn.play_note(50, swell(6, 0.20, 0.45), 6.0)          # D3
    clk.wait_until(18); horn.play_note(57, swell(3, 0.40, 0.65), 3.0)          # A3
    clk.wait_until(21); horn.play_note(62, swell(3, 0.70, 0.95, curve=2.5), 3.0)  # D4 blaze
    clk.wait_until(25); horn.play_note(57, swell(4, 0.60, 0.35), 4.0)          # A3
    clk.wait_until(29); horn.play_note(50, fade(5.0, 0.30), 5.0)
s.fork(horn_line, name="horn")

# ---------------------------------------------------------------- TIMPANI (blaze hits)
def timpani_line():
    clk = current_clock()
    for (beat, pitch, vol) in [(20, 38, 0.9), (21, 38, 0.85), (22, 45, 0.95),
                                (23, 38, 0.9), (24, 45, 0.8), (25, 38, 0.7)]:
        clk.wait_until(beat)
        timps.play_note(pitch, vol, 0.9)
s.fork(timpani_line, name="timpani")

s.wait_for_children_to_finish()
perf = s.stop_transcribing()

# ---------------------------------------------------------------- render
presets = {
    "Contrabass": (0, 43), "Cello": (0, 42), "Viola": (0, 41), "Violin": (0, 40),
    "Orchestral Harp": (0, 46), "French Horn": (0, 60), "Timpani": (0, 47),
}
pan = {"Contrabass": -0.2, "Cello": -0.35, "Viola": 0.3, "Violin": 0.15,
       "Orchestral Harp": -0.5, "French Horn": 0.45, "Timpani": 0.0}
gain_db = {"Contrabass": 1.0, "Cello": 0.5, "Viola": -1.0, "Violin": 1.5,
           "Orchestral Harp": -1.5, "French Horn": 0.0, "Timpani": 2.0}

info = render_performance(perf, MP3, midi_path=MIDI, presets=presets, pan=pan,
                          gain_db=gain_db, pitch_bend_range=12)
print("TITLE: Ember")
print("DURATION:", round(info["duration"], 3))
print("PEAK_dBFS:", round(info["peak_dbfs"], 2))
print("RMS_dBFS:", round(info["rms_dbfs"], 2))
print("MP3:", MP3)
print("MIDI:", MIDI)