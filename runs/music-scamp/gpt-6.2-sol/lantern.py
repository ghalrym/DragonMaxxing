"""Lantern Over Black Water — a miniature for chamber ensemble."""
from pathlib import Path

from scamp import Envelope, Session, wait
from clockblocks import Moment
from render_scamp import render_performance

session = Session(tempo=82)
session.fast_forward_to_beat(1000)
cello = session.new_silent_part("Cello")
violin = session.new_silent_part("Violin")
harp = session.new_silent_part("Harp")
piano = session.new_silent_part("Piano")

# D minor, with a borrowed B natural that brightens the middle phrase.
harmony = [
    (38, 45, 50, 53, 57, 64),
    (34, 46, 53, 57, 60, 64),
    (41, 48, 53, 55, 57, 65),
    (36, 43, 52, 55, 59, 62),
    (43, 50, 53, 57, 62, 64),
    (34, 46, 53, 57, 60, 65),
    (37, 45, 52, 55, 58, 64),
    (38, 45, 50, 53, 57, 64),
]


def line(part, notes):
    for pitch, beats, volume in notes:
        if pitch is None:
            wait(beats)
        else:
            part.play_note(pitch, volume, beats)


def lead():
    # Short gestures give way to a sustained pitch that settles from below.
    bloom = Envelope([0.30, 0.65, 0.38], [0.35, 0.65])
    reach = Envelope([80.78, 81, 81.06, 81], [0.18, 0.44, 0.38])
    line(violin, [
        (None, 2, 0), (69, 0.5, 0.46), (72, 0.5, 0.51), (76, 1, bloom),
        (77, 1.5, bloom), (76, 0.5, 0.45), (72, 1, 0.46), (69, 1, 0.36),
        (67, 0.75, 0.43), (69, 0.25, 0.45), (72, 1, 0.55), (79, 2, bloom),
        (76, 1, 0.54), (74, 0.5, 0.48), (71, 0.5, 0.46), (72, 1.5, 0.51), (None, 0.5, 0),
        (74, 0.5, 0.52), (76, 0.5, 0.55), (77, 1, 0.61), (reach, 2, bloom),
        (84, 1.5, bloom), (81, 0.5, 0.57), (77, 1, 0.51), (76, 1, 0.48),
        (76, 1, 0.51), (73, 0.5, 0.48), (70, 0.5, 0.47), (69, 1.5, bloom), (None, 0.5, 0),
        (69, 0.5, 0.40), (72, 0.5, 0.45), (74, 3, Envelope([0.33, 0.50, 0.11], [0.25, 0.75])),
    ])


def bass():
    for bar, (root, fifth, *_) in enumerate(harmony):
        line(cello, [
            (root + 12, 2.5, Envelope([0.25, 0.46, 0.29], [0.42, 0.58])),
            (fifth + 12, 1.5, 0.32),
        ] if bar < 7 else [(root + 12, 4, Envelope([0.38, 0.49, 0.10], [0.30, 0.70]))])


def arpeggios():
    for bar, chord in enumerate(harmony):
        for index, (tone, interval) in enumerate(zip(
            (0, 2, 3, 4, 5, 4, 2), (0.5, 0.5, 0.5, 0.25, 0.75, 0.5, 1)
        )):
            pitch = chord[tone] + (12 if tone in (4, 5) else 0)
            volume = (0.47, 0.32, 0.36, 0.29, 0.43, 0.31, 0.29)[index]
            if bar == 7 and index > 4:
                wait(interval)
                continue
            harp.play_note(pitch, volume, 0.84, blocking=False)
            wait(interval)


def piano_echo():
    for bar, chord in enumerate(harmony):
        piano.play_chord([chord[0], chord[1], chord[3]], 0.29, 2.7, blocking=False)
        wait(2.5)
        if bar in (0, 2, 3, 4, 5):
            piano.play_chord([chord[4] + 12, chord[5] + 12], 0.23, 1.2, blocking=False)
        wait(1.5)


def tempo():
    wait(12)
    session.set_tempo_target(92, Moment.after_beats(8))
    wait(12)
    session.set_tempo_target(73, Moment.after_beats(8))


session.start_transcribing()
for voice in (lead, bass, arpeggios, piano_echo):
    session.fork(voice)
tempo()
session.wait_for_children_to_finish()
performance = session.stop_transcribing()

directory = Path(__file__).resolve().parent
render_performance(
    performance,
    str(directory / "lantern.mp3"),
    midi_path=str(directory / "lantern.mid"),
    presets={"Harp": 46, "Piano": 0},
    pan={"Violin": -0.22, "Cello": 0.18, "Harp": 0.41, "Piano": -0.36},
    gain_db={"Violin": -1, "Cello": -2, "Piano": -5},
)
