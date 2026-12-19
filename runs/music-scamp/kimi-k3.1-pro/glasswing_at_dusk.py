"""Glasswing at Dusk — a 26-second SCAMP miniature for violin and glass ensemble."""
from scamp import Session
from clockblocks import current_clock, Moment
from render_scamp import render_performance
from pathlib import Path

OUT = Path(__file__).resolve().parent
s = Session(tempo=100)
s.fast_forward_to_beat(1000)

violin = s.new_silent_part("Violin")
piano = s.new_silent_part("Piano")
marimba = s.new_silent_part("Marimba")
harp = s.new_silent_part("Harp")
cello = s.new_silent_part("Cello")
flute = s.new_silent_part("Flute")

# Eight bars, with a small accelerando for the central flight and a broad final ritardando.
def tempo_arch():
    # Absolute master-clock beats keep the curve independent of the child forks.
    s.set_tempo_target(150, Moment.after_beats(8), curve_shape=0.7)
    s.set_tempo_target(150, Moment.after_beats(12))
    s.set_tempo_target(116, Moment.after_beats(20), curve_shape=-0.5)
    s.set_tempo_target(76, Moment.after_beats(32), curve_shape=-1.2)

# Main melody: D minor with a raised fourth (G#), like light catching a wing.
# The 29.5-beat melody ends with an octave glissando into the resonant tail.
def violin_line():
    violin.play_note(69, 0.36, 1.0, {
        "volume": "0.15/0.48/0.34", "articulation": "tenuto", "vibrato": "0.2/0.65/0.3"})
    violin.play_note(72, 0.46, 0.5, {"articulation": "tenuto"})
    violin.play_note(74, 0.55, 1.5, {
        "volume": "0.35/0.65/0.45", "vibrato": "0.1/0.55/0.25"})
    violin.play_note(76, 0.52, 1.0, {"articulation": "staccato"})
    violin.play_note(77, 0.60, 1.0, {"pitch": "0/0.18/0"})
    violin.play_note(76, 0.57, 0.5)
    violin.play_note(74, 0.54, 0.5)
    violin.play_note(73, 0.61, 1.0, {"articulation": "tenuto"})
    violin.play_note(68, 0.63, 1.0, {"pitch": "0/0.35/0", "volume": "0.3/0.7/0.5"})
    violin.play_note(69, 0.60, 1.0, {"vibrato": "0.15/0.6/0.2"})

    # Flight: a curling, asymmetrical ascent; the quarter-tone inflection is intentional.
    for p, d, v in [
        (74, .5, .52), (77, .5, .58), (81, .5, .64), (80, .5, .60),
        (79, .5, .63), (81, .5, .68), (84, 1.0, .74),
        (85, .5, .70), (84, .5, .66), (81, .5, .69), (80, .5, .72),
        (79, .5, .72), (80.5, .5, .76), (81, .5, .80),
    ]:
        violin.play_note(p, v, d, {"articulation": "legato", "vibrato": "0.1/0.35/0.2"})
    violin.play_note(86, .82, 1.0, {"pitch": "0/0.25/0", "volume": "0.45/0.9/0.7"})
    violin.play_note(85, .75, .5)
    violin.play_note(81, .70, .5)
    violin.play_note(80, .74, 1.0)
    violin.play_note(77, .68, .5)
    violin.play_note(76, .64, .5)
    violin.play_note(74, .66, 1.0, {"volume": "0.7/0.5/0.3", "vibrato": "0.2/0.7/0.3"})

    # Answer and final fall: harmonic glint, then an octave slide into silence.
    violin.play_note(77, .48, 1.0, {"articulation": "tenuto"})
    violin.play_note(76, .45, .5)
    violin.play_note(73, .50, .5)
    violin.play_note(69, .52, 1.0, {"volume": "0.5/0.42/0.25", "vibrato": "0.15/0.55/0.25"})
    violin.play_note(81, .43, 1.0, {"volume": "0.12/0.48/0.35", "articulation": "harmonic"})
    violin.play_note(74, .38, 4.0, {
        "pitch": "0/0/0.4/12", "pitch_envelope_loop": False,
        "volume": "0.12/0.45/0.28/0.0", "vibrato": "0.0/0.35/0.1"})

# Accompaniment functions for Glasswing at Dusk. Notes are forked at absolute beats.
def at_beat(beat, fn, *args):
    def event():
        current_clock().wait_until(beat)
        fn(*args)
    s.fork(event)

def piano_part():
    chords = [
        (0, [50,57,62,65], 4,.24), (4,[46,53,60,64],4,.23),
        (8,[43,50,57,61],4,.26), (12,[45,52,61,64],4,.27),
        (16,[50,57,62,65,69],2,.31), (18,[46,53,60,65,69],2,.33),
        (20,[43,50,56,62,65],2,.36), (22,[45,52,59,64,68],2,.38),
        (24,[50,57,62,65,69,74],2,.42), (26,[46,53,60,65,72],2,.35),
        (28,[38,45,50,57,62,65,69],6,.30),
    ]
    def note(p, v, d):
        piano.play_note(p, v, d, {"volume":"0.08/1/0.65/0.35", "articulation":"legato"})
    for onset, notes, dur, vel in chords:
        for i, p in enumerate(notes):
            at_beat(onset + i * .045, note, p, vel - i * .008, dur - i * .015)
    current_clock().wait_until(34)

def marimba_part():
    def note(p, v, d):
        marimba.play_note(p, v, d, {"articulation":"staccato", "volume":"1/0.7/0.1"})
    patterns = [([62,65,69,72,69,65],4), ([58,60,64,69,64,60],8), ([57,61,64,68,64,61],12)]
    for notes, start in patterns:
        for i in range(8):
            at_beat(start + i * .5, note, notes[i % len(notes)], .20 + .035 * (i in (0,4)), .45)
    flight = [62,69,74,77,76,72,69,65,64,68,73,76,74,69,65,62]
    for i, p in enumerate(flight):
        at_beat(16 + i * .5, note, p, .25 + i * .004, .45)
    for i, p in enumerate([57,62,65,69,74,77,81]):
        at_beat(24 + i * .25, note, p, .22, .35)
    for i, (p, v) in enumerate([(69,.19),(74,.17),(81,.13)]):
        at_beat(26 + i * .5, note, p, v, 2.5)
    current_clock().wait_until(29)

def harp_part():
    def note(p, v, d):
        harp.play_note(p, v, d, {"volume":"1/0.5/0"})
    for i, p in enumerate([81,84,88,85]):
        at_beat(8 + i * .5, note, p, .18, 1.2)
    for i, p in enumerate([69,73,76,80,81,85,88,92]):
        at_beat(15 + i * .25, note, p, .18 + i * .008, 1.4)
    for i, p in enumerate([69,74,77,81]):
        at_beat(22 + i * .5, note, p, .16, 2.0)
    for i, p in enumerate([62,69,74,77,81,86]):
        at_beat(27 + i * .125, note, p, .13, 2.5)
    current_clock().wait_until(30)

def cello_part():
    for p, v, d in [(38,.26,4),(34,.25,4),(31,.29,4),(33,.30,4),
                    (38,.34,2),(34,.34,2),(31,.36,2),(33,.36,2),
                    (38,.40,2),(34,.32,2)]:
        cello.play_note(p, v, d, {"volume":"0.1/0.6/0.3"})
    cello.play_note(26, .29, 6, {"volume":"0.08/0.6/0.25/0", "articulation":"tenuto"})

def flute_part():
    current_clock().wait_until(12)
    for p, d in [(69,1),(72,.5),(74,1),(77,.5),(76,1),(73,1),(74,1)]:
        flute.play_note(p, .19, d, {"volume":"0.1/0.8/0.3", "vibrato":"0.05/0.3/0.1"})
    current_clock().wait_until(28)
    flute.play_note(74, .16, 4, {"volume":"0.05/0.4/0.12/0", "vibrato":"0.05/0.25/0.1"})

tempo_arch()
s.start_transcribing()
s.fork(violin_line)
s.fork(piano_part)
s.fork(marimba_part)
s.fork(harp_part)
s.fork(cello_part)
s.fork(flute_part)
s.wait_for_children_to_finish()
perf = s.stop_transcribing()
info = render_performance(
    perf,
    str(OUT / "glasswing_at_dusk.mp3"),
    midi_path=str(OUT / "glasswing_at_dusk.mid"),
    presets={
        "Violin": "Violin", "Piano": "Acoustic Grand Piano",
        "Marimba": "Marimba", "Harp": "Orchestral Harp",
        "Cello": "Cello", "Flute": "Flute",
    },
    pan={"Violin": .12, "Piano": -.18, "Marimba": .28, "Harp": -.38, "Cello": -.08, "Flute": .38},
    gain_db={"Violin": 1.5, "Piano": -2, "Marimba": -1, "Harp": -1, "Cello": -1, "Flute": -2},
    pitch_bend_range=12,
)
print(info)
