"""Compose and write The City Below the Rain with MusicPy."""
from pathlib import Path
from random import Random

import musicpy as mp

BPM = 108
rng = Random(207)
sections = [
    ("glass", 8), ("street", 16), ("lift", 8), ("skyline", 16),
    ("underpass", 8), ("street", 8), ("lift", 8), ("skyline", 16), ("dawn", 8),
]
# Bass, piano voicing and scale tones are MIDI pitches.
harmony = {
    "Dm": (38, [53, 57, 60, 64, 69]),
    "Bb": (34, [53, 57, 60, 62, 65]),
    "F": (41, [53, 55, 57, 60, 64]),
    "C": (36, [52, 55, 57, 60, 67]),
    "Gm": (43, [53, 55, 58, 62, 69]),
    "A": (33, [52, 55, 58, 61, 69]),
}
progressions = {
    "glass": ["Dm", "Bb", "F", "C"],
    "street": ["Dm", "Bb", "F", "C", "Dm", "Bb", "Gm", "A"],
    "lift": ["Gm", "Bb", "Dm", "C", "Gm", "Bb", "A", "A"],
    "skyline": ["Bb", "F", "C", "Dm", "Bb", "F", "Gm", "A"],
    "underpass": ["Dm", "Dm", "Bb", "Bb", "Gm", "Gm", "A", "A"],
    "dawn": ["Bb", "F", "Gm", "A", "Dm", "Bb", "Dm", "Dm"],
}
hooks = [
    [(0, 77, .68), (.75, 76, .22), (1, 74, .8), (2, 72, .41), (2.5, 74, 1.2)],
    [(0, 69, .69), (.75, 72, .65), (1.5, 76, 1.45), (3.25, 74, .4)],
    [(0, 72, .65), (.75, 74, .22), (1, 76, 1.25), (2.5, 79, .65), (3.25, 76, .5)],
    [(0, 77, 1.35), (1.5, 76, .4), (2, 74, 1.65)],
    [(0, 81, .68), (.75, 79, .22), (1, 77, .8), (2, 76, .4), (2.5, 74, 1.3)],
    [(0, 72, .65), (.75, 69, .5), (1.5, 72, 1.3), (3, 76, .7)],
    [(0, 77, 1.3), (1.5, 74, .42), (2, 70, .62), (2.75, 69, .85)],
    [(0, 73, .75), (1, 76, .75), (2, 81, 1.45)],
]
instruments = {
    "Felt keys": (1, 0), "Glass": (12, 1), "Cello": (43, 2),
    "Electric bass": (34, 3), "Strings": (49, 4), "Horn": (61, 5),
    "Kit": (1, 9),
}
events = {name: [] for name in instruments}


def put(track, beat, pitch, length, velocity):
    events[track].append((beat, pitch, length, velocity))


bar = 0
for section_number, (section, count) in enumerate(sections):
    for index in range(count):
        beat = bar * 4
        chord_name = progressions[section][index % len(progressions[section])]
        root, tones = harmony[chord_name]
        chorus = section == "skyline"
        pulse = section in {"street", "lift", "skyline"}
        peak = section_number == 7
        last = bar == 95

        if last:
            for pitch in (38, 50, 57, 62, 64, 65):
                put("Felt keys", beat, pitch, 3.15, 49)
        else:
            pattern = (0, 2, 4, 1, 3, 4, 2, 1) if pulse else (0, 2, 3, 4)
            for step, voice in enumerate(pattern):
                offset = step * (0.5 if pulse else 0.75)
                pitch = tones[voice] + (12 if voice == 4 and step % 2 else 0)
                put("Felt keys", beat + offset + (0.018 if step % 2 else 0),
                    pitch, .47 if pulse else 1.05,
                    (61 if pulse else 48) + rng.randint(-6, 6) - step)
            if not pulse or chorus:
                put("Felt keys", beat, root + 12, 2.5, 51 if chorus else 43)

        if section != "street" or index >= 4:
            for voice in (0, 2, 3):
                put("Strings", beat + voice * .025, tones[voice], 3.86 if not last else 3,
                    (63 if chorus else 42) + (5 if peak else 0))
        if pulse:
            bass_pattern = [(0, 0, 1.2), (1.5, 12, .38), (2, 0, .7), (3.25, 0, .5)]
            if section == "lift":
                bass_pattern = [(0, 0, 1.65), (2, 0, 1.65)]
            for offset, octave, length in bass_pattern:
                put("Electric bass", beat + offset, root + octave, length, 84 if chorus else 74)
            for offset in ([0, 1.5, 2.5, 3.25] if chorus else [0, 2.5]):
                put("Kit", beat + offset, 36, .14, 94 if chorus else 82)
            for offset in (1, 3):
                put("Kit", beat + offset + .015, 38 if chorus else 37, .18, 90 if chorus else 73)
            for step in range(8):
                put("Kit", beat + step / 2 + (.027 if step % 2 else 0),
                    46 if chorus and step == 7 else 42, .15, (57 if step % 2 else 47) + rng.randint(-5, 5))
            if index % 8 == 7:
                for offset, pitch in [(3.25, 47), (3.5, 45), (3.75, 41)]:
                    put("Kit", beat + offset, pitch, .12, 70)
            if chorus and index % 8 == 0:
                put("Kit", beat, 49, .4, 77)

        if chorus:
            for offset, pitch, length in hooks[index % 8]:
                if index >= 8 and index % 8 == 7:
                    pitch = pitch if offset < 2 else 85
                put("Horn", beat + offset, pitch, length, 86 if peak else 79)
                if peak or index >= 8:
                    put("Glass", beat + offset + .02, pitch + 12, length * .64, 58)
            put("Cello", beat + .5, tones[1] - 12, 1.3, 70)
            put("Cello", beat + 2, tones[3] - 12, 1.7, 65)
        elif section == "lift":
            put("Cello", beat, tones[2] - 12, 3.7, 66 + index * 2)
            put("Horn", beat + 2.5, tones[4] + 12, 1.25, 52 + index * 3)
        elif section == "underpass":
            for offset, voice, length in [(0, 3, 1.05), (1.25, 2, .55), (2, 0, 1.65)]:
                put("Cello", beat + offset, tones[voice] - 12, length, 75)
        elif not last and (index % 2 == 0 or pulse):
            for offset, voice in [(0.75, 4), (1.5, 3), (2.0, 2), (3.0, 3)]:
                put("Glass", beat + offset, tones[voice] + 12, .53, 62 if pulse else 53)
        bar += 1

tracks = []
for name, (program, channel) in instruments.items():
    notes = []
    intervals = []
    ordered = sorted(events[name])
    for index, (beat, pitch, duration, velocity) in enumerate(ordered):
        next_beat = ordered[index + 1][0] if index + 1 < len(ordered) else beat
        notes.append(mp.note("C C# D D# E F F# G G# A A# B".split()[pitch % 12], pitch // 12 - 1,
                             duration / 4, velocity, channel=channel))
        intervals.append((next_beat - beat) / 4)
    tracks.append(mp.track(mp.chord(notes, interval=intervals), instrument=program,
                           start_time=ordered[0][0] / 4, channel=channel, track_name=name))

mp.write(mp.piece([track.content for track in tracks], bpm=BPM, instruments=[track.instrument for track in tracks], start_times=[track.start_time for track in tracks], channels=[track.channel for track in tracks], track_names=list(instruments), name="The City Below the Rain"),
         name=str(Path(__file__).with_name("the-city-below-the-rain.mid")))
