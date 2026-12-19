from pathlib import Path
from scamp import Session, Envelope, wait, Moment
from render_scamp import render_performance

out = Path(__file__).resolve().parent
s = Session(tempo=87)
s.fast_forward_to_beat(1000)
names = ['Trumpet', 'Vibes', 'Bass', 'Kit']
horn, vibes, bass, kit = [s.new_silent_part(n) for n in names]
# Six bars of nocturnal flugelhorn-like calls, then a two-bar reply and cadence.
chords = [(50, 57, 60, 64, 65), (46, 53, 57, 60, 64),
          (43, 53, 57, 58, 62), (45, 55, 58, 61, 65),
          (50, 57, 60, 64, 65), (41, 55, 57, 60, 64),
          (46, 53, 57, 60, 64), (50, 57, 62, 64, 65)]
def melody():
    phrases = [
        [(.5,69,.65),(1.5,72,.3),(2,74,1.45)],
        [(.25,77,.7),(1.25,76,.4),(2,72,1.3)],
        [(.5,69,.45),(1,70,.4),(1.75,74,.7),(3,77,.6)],
        [(0,76,1.2),(1.5,73,.7),(2.75,69,.65)],
        [(.5,74,.65),(1.5,77,.3),(2,81,1.55)],
        [(.25,79,.75),(1.25,76,.55),(2,72,.55),(3,69,.5)],
        [(0,70,1.25),(1.5,72,.45),(2.25,76,.65),(3.25,73,.5)],
        [(0,74,3.25)]]
    for phrase in phrases:
        cursor = 0
        for onset, pitch, length in phrase:
            wait(onset-cursor)
            line = Envelope.from_levels_and_durations([pitch-.32,pitch,pitch,pitch-.08],[.1,.75,.15])
            breath = Envelope.from_levels_and_durations([.49,.83,.62,.35],[.18,.59,.23])
            horn.play_note(line,breath,length,blocking=False)
            cursor = onset
        wait(4-cursor)

def comp():
    for i, (_, *voicing) in enumerate(chords):
        vibes.play_chord(voicing,.46,1.4,blocking=False)
        wait(1.75)
        for j in (1, 3, 2):
            vibes.play_note(voicing[j]+12,.45 if j==3 else .32,.9,blocking=False)
            wait(.25)
        wait(1.5)

def low():
    for i,(root,*_) in enumerate(chords):
        bass.play_note(root-12,.82,1.25)
        wait(.25)
        bass.play_note(root-5,.63,.5)
        bass.play_note(root,.7,1)
        if i < 7:
            wait(.5)
            bass.play_note(chords[i+1][0]-13,.58,.5)
        else:
            bass.play_note(root-12,.65,1)

def drums():
    for bar in range(8):
        for tick in range(8):
            if tick in (0,5):
                kit.play_note(36,.66,.12,blocking=False)
            if tick in (2,6):
                kit.play_note(37,.66,.1,blocking=False)
            kit.play_note(51 if bar>=4 else 42,.44 if tick%2==0 else .26,.15,blocking=False)
            wait(.56 if tick%2==0 else .44)

def pace():
    wait(16)
    s.set_tempo_target(94,Moment.after_beats(4))
    wait(12)
    s.set_tempo_target(72,Moment.after_beats(4))

s.start_transcribing()
for voice in (melody,comp,low,drums):
    s.fork(voice)
pace()
s.wait_for_children_to_finish()
perf = s.stop_transcribing()
render_performance(perf,str(out/'blue_hour.mp3'),midi_path=str(out/'blue_hour.mid'),
                   presets=dict(zip(names,[59,11,32,(128,0)])),
                   pan=dict(zip(names,[-.16,.32,0,-.15])))
