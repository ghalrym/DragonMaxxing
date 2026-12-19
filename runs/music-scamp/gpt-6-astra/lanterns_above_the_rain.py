"""Lanterns Above the Rain — an original 12-bar SCAMP miniature.

Run using the supplied .venv-scamp/bin/python. All outputs stay beside this file.
The score is in 3/4: E minor opens into Dorian light, then resolves to E major.
"""
from pathlib import Path
import json
import numpy as np
from pydub import AudioSegment
from scamp import Session, Envelope, wait
from clockblocks import Moment
from render_scamp import render_performance

OUT = Path(__file__).resolve().parent
s = Session(tempo=96)
s.fast_forward_to_beat(1000)
names = ["Rain Harp", "Cello", "Pizzicato", "Silver Flute", "Soaring Violin", "Lantern Bells", "Timpani"]
parts = {name: s.new_silent_part(name) for name in names}

# Deliberately voiced arpeggios: E9, Cmaj7, G6, D/F#, Am9, Cmaj7,
# E Dorian, Bsus/B, Cmaj9, Amaj9, B7, Emaj(add9).
arp = [
    [52, 59, 66, 67, 71, 78], [48, 55, 59, 64, 67, 74],
    [43, 55, 62, 64, 67, 71], [42, 57, 62, 66, 69, 76],
    [45, 57, 60, 64, 67, 71], [48, 55, 59, 64, 67, 76],
    [52, 59, 62, 66, 69, 73], [47, 54, 59, 64, 66, 75],
    [48, 55, 59, 64, 67, 74], [45, 57, 61, 64, 68, 71],
    [47, 54, 57, 63, 66, 75], [40, 52, 59, 64, 68, 78],
]
bass = [40, 36, 43, 42, 45, 36, 40, 35, 36, 33, 35, 40]

def env(levels, lengths):
    return Envelope.from_levels_and_durations(levels, lengths)

def conductor():
    s.set_tempo_target(101, Moment.after_beats(12))
    wait(12)
    s.set_tempo_target(112, Moment.after_beats(12))
    wait(12)
    s.set_tempo_target(104, Moment.after_beats(6))
    wait(6)
    s.set_tempo_target(76, Moment.after_beats(6))
    wait(6)

def harp():
    p = parts["Rain Harp"]
    for bar, chord in enumerate(arp):
        strength = .39 + .012 * min(bar, 8)
        if bar == 11:
            # A final broad rolled chord, with room for its decay.
            for i, pitch in enumerate([52, 59, 64, 68, 71, 78, 83]):
                p.play_note(pitch, .43 - i * .022, 2.8 - i * .08, blocking=False)
                wait(.08)
            wait(2.44)
        else:
            order = [0, 2, 3, 4, 5, 3] if bar % 2 == 0 else [0, 2, 4, 5, 3, 4]
            for i, index in enumerate(order):
                p.play_note(chord[index], strength * [1.0, .75, .86, .73, .94, .70][i], .83, blocking=False)
                wait(.5)

def cello():
    p = parts["Cello"]
    for bar, root in enumerate(bass):
        v = .39 if bar < 4 else .46
        if bar == 11:
            p.play_note(root, env([.40, .48, .02], [.6, 2.4]), 3)
        else:
            p.play_note(root, env([.15, v, .30], [.35, 2.35]), 2.7)
            wait(.3)

def pizzicato():
    p = parts["Pizzicato"]
    for bar, chord in enumerate(arp):
        if bar in [0, 11]:
            wait(3)
            continue
        wait(.75)
        p.play_chord([chord[2], chord[3]], .30, .22)
        wait(.53)
        p.play_note(chord[1] + 12, .25, .22)
        wait(.53)
        p.play_chord([chord[2], chord[4]], .34, .22)
        wait(.53)

flute_lines = [
    [(None, .5), (71, .5), (78, .75), (76, .25), (74, .5), (71, .5)],
    [(67, .5), (71, .5), (74, 1.5), (76, .5)],
    [(74, .5), (71, .5), (69, .5), (67, .5), (64, 1)],
    [(66, .5), (69, .5), (74, 1.5), (None, .5)],
    [(None, 3)], [(None, 3)], [(None, 3)], [(None, 3)],
    [(79, 1), (78, .5), (76, .5), (74, 1)],
    [(76, .75), (80, .25), (83, 1), (80, .5), (76, .5)],
    [(78, .5), (75, .5), (73, .5), (69, .5), (66, .5), (63, .5)],
    [(68, 2.7), (None, .3)],
]

def flute():
    p = parts["Silver Flute"]
    for bar, line in enumerate(flute_lines):
        for pitch, dur in line:
            if pitch is None:
                wait(dur)
            else:
                level = .57 if bar < 4 else .50
                p.play_note(pitch, env([level*.6, level, level*.65], [dur*.2, dur*.8]), dur*.92)
                wait(dur*.08)

violin_lines = [
    [(76, 1), (79, .5), (83, 1), (81, .5)],
    [(79, .75), (78, .25), (76, .5), (74, .5), (71, 1)],
    [(73, .5), (76, .5), (78, .5), (81, .5), (85, 1)],
    [(83, 1.5), (82, .5), (78, .5), (75, .5)],
    [(76, 3)], [(80, 1.5), (76, 1.5)],
    [(75, 1), (69, .5), (66, .5), (63, 1)],
    [(64, 3)],
]

def violin():
    p = parts["Soaring Violin"]
    wait(12)
    for bar, line in enumerate(violin_lines, 4):
        for pitch, dur in line:
            v = .58 if bar < 8 else .36
            if bar == 11:
                p.play_note(pitch, env([.25, .43, .015], [.7, 2.3]), dur)
            else:
                # Brief portamento into the top of each long phrase.
                bend = env([pitch-.20, pitch, pitch+.035, pitch], [.10, dur*.45, dur*.55-.10]) if dur >= 1 else pitch
                p.play_note(bend, env([v*.65, v, v*.7], [dur*.3, dur*.7]), dur)

def bells():
    p = parts["Lantern Bells"]
    events = [(2, 90), (5, 86), (11, 81), (17, 88), (20, 85), (23, 87), (24, 91), (28, 92), (33.18, 90), (33.5, 95)]
    now = 0
    for onset, pitch in events:
        wait(onset-now)
        p.play_note(pitch, .27 if onset < 24 else .33, 1.7, blocking=False)
        now = onset
    wait(36-now)

def timpani():
    p = parts["Timpani"]
    wait(11.5)
    p.play_note(47, .23, .5)
    p.play_note(45, .35, 1)
    wait(10.5)
    p.play_note(47, .24, .25)
    p.play_note(47, .31, .25)
    p.play_note(36, .43, 1)
    wait(8)
    p.play_note(40, .31, 1)

s.start_transcribing()
for voice in [harp, cello, pizzicato, flute, violin, bells, timpani]:
    s.fork(voice)
conductor()
s.wait_for_children_to_finish()
perf = s.stop_transcribing()
info = render_performance(
    perf, str(OUT / "lanterns_above_the_rain.mp3"),
    midi_path=str(OUT / "lanterns_above_the_rain.mid"),
    presets={"Rain Harp": 46, "Cello": 42, "Pizzicato": 45,
             "Silver Flute": 73, "Soaring Violin": 40, "Lantern Bells": 8, "Timpani": 47},
    pan={"Rain Harp": -.40, "Cello": .15, "Pizzicato": .40,
         "Silver Flute": -.17, "Soaring Violin": .22, "Lantern Bells": .52, "Timpani": -.08},
    gain_db={"Rain Harp": 3, "Cello": 2, "Pizzicato": -1,
             "Silver Flute": 6, "Soaring Violin": 4, "Lantern Bells": -1, "Timpani": -3},
    pitch_bend_range=2, tail_sec=1.8,
)
audio = AudioSegment.from_mp3(OUT / "lanterns_above_the_rain.mp3")
samples = np.array(audio.get_array_of_samples(), dtype=np.float64) / (1 << (8*audio.sample_width-1))
duration = audio.frame_count() / audio.frame_rate
report = {"title": "Lanterns Above the Rain", "duration_seconds": duration,
          "sample_rate": audio.frame_rate, "channels": audio.channels,
          "peak_dbfs": float(20*np.log10(np.max(np.abs(samples)))),
          "rms_dbfs": float(20*np.log10(np.sqrt(np.mean(samples*samples)))),
          "clipped_samples": int(np.sum(np.abs(samples) >= 1)),
          "renderer": info}
assert 20 <= duration <= 30, report
assert audio.channels == 2 and audio.frame_rate == 44100, report
assert report["clipped_samples"] == 0 and report["rms_dbfs"] > -40, report
(OUT / "audio_report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
print(json.dumps(report, indent=2, default=str))
