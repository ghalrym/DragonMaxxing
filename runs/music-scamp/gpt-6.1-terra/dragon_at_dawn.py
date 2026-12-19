from scamp import Session, Envelope, wait
from render_scamp import render_performance

OUT = '/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/gpt-6.1-terra/dragon_at_dawn'
s = Session(tempo=120)
s.fast_forward_to_beat(1000)
violin = s.new_silent_part('Violin')
cello = s.new_silent_part('Cello')
harp = s.new_silent_part('Harp')
horn = s.new_silent_part('French Horn')
flute = s.new_silent_part('Flute')
s.start_transcribing()

# Twelve bars: a question in D minor, a flight through F major, and a luminous return.
chords = [
    [50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64], [45, 52, 57, 61],
    [50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64], [48, 55, 60, 64],
    [46, 53, 58, 62], [43, 50, 55, 58], [45, 52, 57, 61], [50, 57, 62, 65],
]
melody = [
    [(69,1),(72,.5),(74,1.5),(77,1)],
    [(74,1),(72,.5),(70,.5),(69,1),(65,1)],
    [(67,.5),(69,.5),(72,1),(76,1),(74,1)],
    [(73,1.5),(69,.5),(64,1),(69,1)],
    [(74,1),(77,.5),(81,1.5),(79,1)],
    [(77,1),(74,.5),(72,.5),(70,1),(74,1)],
    [(76,.5),(77,.5),(79,1),(76,1),(72,1)],
    [(79,1.5),(77,.5),(76,1),(72,1)],
    [(74,1),(77,.5),(82,1.5),(81,1)],
    [(79,1),(77,.5),(74,.5),(70,1),(67,1)],
    [(69,.5),(73,.5),(76,1),(81,1),(79,1)],
    [(77,.5),(74,.5),(72,.5),(69,.5),(74,2)],
]

def lead():
    for bar, notes in enumerate(melody):
        for pitch, dur in notes:
            violin.play_note(pitch, Envelope.from_levels([.37, .54 if bar >= 4 else .46, .33]), dur)

def arpeggios():
    pattern = [0,1,2,3,2,1,2,1]
    for bar, chord in enumerate(chords):
        for i, index in enumerate(pattern):
            harp.play_note(chord[index] + 12, .28 + (.07 if i in (0,4) else 0), .5)

def bass():
    for bar, chord in enumerate(chords):
        root = chord[0] - 12
        cello.play_note(root, Envelope.from_levels([.27,.39,.27]), 2)
        cello.play_note(root + 7, .31, 1)
        cello.play_note(root + 12, .29, 1)

def horns():
    for bar, chord in enumerate(chords):
        if bar < 2:
            wait(4)
        else:
            horn.play_chord([chord[1], chord[2], chord[3]],  .19, 4)

def high_counterpoint():
    wait(16)
    for bar in range(4, 12):
        chord = chords[bar]
        wait(2)
        flute.play_note(chord[3]+12, .23, 1)
        flute.play_note(chord[2]+12, .20, 1)

for fn in (lead, arpeggios, bass, horns, high_counterpoint):
    s.fork(fn)
s.wait_for_children_to_finish()
perf = s.stop_transcribing()
info = render_performance(perf, OUT + '.mp3', midi_path=OUT + '.mid',
    pan={'Violin': -.25, 'Cello': -.35, 'Harp': .45, 'French Horn': .22, 'Flute': .35},
    gain_db={'Violin': -2, 'Cello': -2, 'Harp': -3, 'French Horn': -3, 'Flute': -3})
print(info)
