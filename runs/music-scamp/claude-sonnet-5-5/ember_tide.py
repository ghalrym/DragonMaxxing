"""Ember Tide - a 14-bar D-minor-to-D-major cinematic burst, composed with SCAMP."""
from scamp import Session, Envelope, current_clock
from clockblocks import Moment
from render_scamp import render_performance

OUT = "/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/claude-sonnet-5-5/ember_tide"
wait = lambda b: current_clock().wait(b)

# chord -> (pitch classes, bass root midi)
CH = {"Dm": ([2, 5, 9], 38), "Bb": ([10, 2, 5], 34), "Gm": ([7, 10, 2], 43), "A": ([9, 1, 4, 7], 45),
      "C": ([0, 4, 7], 36), "D": ([2, 6, 9], 38)}
BARS = ["Dm", "Bb", "Dm", "Bb", "Gm", "A", "Dm", "Bb", "Gm", "A", "Bb", "C", "A", "D"]

MEL = {  # bar index (0-based) -> list of (pitch, beats)
    2: [(81, 1.5), (77, .5), (74, 1), (77, 1)],
    3: [(82, 1.5), (77, .5), (74, 2)],
    4: [(79, 1), (82, 1), (81, 1), (79, 1)],
    5: [(76, 1.5), (73, .5), (81, 2)],
    6: [(86, 1.5), (81, .5), (77, 1), (81, 1)],
    7: [(86, 1.5), (82, .5), (77, 1), (82, 1)],
    8: [(86, 1), (89, 1), (86, 1), (82, 1)],
    9: [(88, 1), (85, 1), (81, 1), (85, 1)],
    10: [(89, 2), (86, 2)],
    11: [(88, 2), (84, 1), (79, 1)],
    12: [(85, 1), (88, 1), (91, 1), (88, 1)],
    13: [(90, 4)],
}

def chord_tones(bar, lo, n=4):
    pcs = CH[BARS[bar]][0]
    notes = sorted(p for p in range(lo, lo + 30) if p % 12 in pcs)
    return notes[:n + 2]

def pad(part):
    for i, name in enumerate(BARS):
        notes = [p for p in chord_tones(i, 50, 6) if p < 72][:4]
        top = 0.75 if i >= 10 else 0.55
        low = 0.25 if i < 2 else 0.4
        part.play_note(notes, Envelope.from_levels([low, top, top * .8]), 4 if i < 13 else 6)

def piano(part):
    pattern = [0, 1, 2, 3, 2, 1, 2, 1]
    for i in range(len(BARS)):
        t = chord_tones(i, 57)
        for k, idx in enumerate(pattern):
            v = (0.35 if i < 2 else 0.5) + (0.1 if k % 4 == 0 else 0) + (0.1 if i >= 10 else 0)
            part.play_note(t[idx % len(t)] + (12 if i >= 10 and k % 2 else 0), v, 0.5)

def bass(part):
    wait(8)
    for i in range(2, len(BARS)):
        r = CH[BARS[i]][1]
        if i < 6:
            for p, l in [(r, 1.5), (r, .5), (r + 12, 1), (r, 1)]:
                part.play_note(p, 0.7, l * .9)
                wait(l * .1)
        else:
            for k in range(8):
                part.play_note(r + (12 if k % 4 == 3 else 0), 0.75 if k % 2 == 0 else 0.55, 0.45)
                wait(0.05)

def lead(part):
    wait(8)
    for i in range(2, len(BARS)):
        for j, (p, l) in enumerate(MEL[i]):
            last = j == len(MEL[i]) - 1
            if i == 5 and last:  # swooping glissando up to a held A
                part.play_note(Envelope.from_levels_and_durations([p - 7, p - 7, p], [.7, .3]), 0.8, l)
            elif i == 13:  # final held F#, vibrato swell
                part.play_note(Envelope.from_levels_and_durations([p - 2, p, p + .25, p - .25, p + .3, p], [.4, .8, .8, .8, .8]),
                               Envelope.from_levels([.5, 1, .6]), 6)
            elif last and i in (3, 11):
                part.play_note(Envelope.from_levels_and_durations([p, p, p - 3], [l * .7, l * .3]), 0.85, l)
            else:
                v = 0.7 + (0.15 if i >= 6 else 0) + (0.1 if i >= 10 else 0)
                part.play_note(p, min(v, 1.0), l * 0.95)
                wait(l * .05)

def harmony(part):
    wait(24)
    for i in range(6, 13):
        for p, l in MEL[i]:
            part.play_note(p - 12 if i < 10 else p - 4, 0.45 if i < 10 else 0.6, l * .95)
            wait(l * .05)

def choir(part):
    wait(40)
    for i in range(10, len(BARS)):
        notes = chord_tones(i, 62, 4)[:3]
        part.play_note(notes, Envelope.from_levels([.3, .85, .5]), 4 if i < 13 else 6)

def drums(part):
    K, S, H, OH, CR, TM = 36, 38, 42, 46, 49, 45
    wait(16)
    for i in range(4, len(BARS)):
        if i == 13:
            part.play_note(CR, 1.0, 0.01); part.play_note(K, 1.0, 0.01); wait(1)
            continue
        full = i >= 6
        for beat in range(4):
            if full and beat in (0, 2):
                part.play_note(K, 0.95, 0.01)
            if full and beat in (1, 3):
                part.play_note(S, 0.85, 0.01)
            if i == 9 and beat >= 2:
                for q in range(4): part.play_note(TM + 5 - q, 0.6 + .1 * q, 0.25)
                continue
            if i == 12:
                for q in range(4): part.play_note(S, 0.4 + 0.15 * beat + .03 * q, 0.25)
                continue
            if i == 10 and beat == 0: part.play_note(CR, 1.0, 0.01)
            part.play_note(H, 0.55 if beat % 2 == 0 else 0.4, 0.5)
            part.play_note(OH if not full else H, 0.35, 0.5)

s = Session(tempo=128)
s.fast_forward_to_beat(1000)
pad_p = s.new_silent_part("Strings")
pno = s.new_silent_part("Piano")
bas = s.new_silent_part("Bass")
ldp = s.new_silent_part("Violin")
har = s.new_silent_part("Flute")
cho = s.new_silent_part("Choir")
drm = s.new_silent_part("Drums")
s.start_transcribing()
for fn, p in [(pad, pad_p), (piano, pno), (bass, bas), (lead, ldp), (harmony, har), (choir, cho), (drums, drm)]:
    s.fork(fn, args=(p,))
s.wait(8)
s.set_tempo_target(156, Moment.after_beats(32), curve_shape=1)
s.wait(32)
s.set_tempo_target(146, Moment.after_beats(8), curve_shape=0)
s.wait(8)
s.set_tempo_target(92, Moment.after_beats(8), curve_shape=-2)
s.wait_for_children_to_finish()
perf = s.stop_transcribing()

info = render_performance(
    perf, OUT + ".mp3", midi_path=OUT + ".mid",
    presets={"Strings": 48, "Piano": 0, "Bass": 33, "Violin": 40, "Flute": 73, "Choir": 52, "Drums": (128, 0)},
    pan={"Strings": -0.4, "Piano": 0.3, "Bass": 0.0, "Violin": 0.1, "Flute": -0.2, "Choir": 0.5, "Drums": 0.0},
    gain_db={"Strings": -3, "Piano": -2, "Bass": 0, "Violin": 1, "Flute": -3, "Choir": -4, "Drums": -2},
    pitch_bend_range=2,
)
print(info)
