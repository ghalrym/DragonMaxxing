"""Emberflight — an original miniature composed and performed with SCAMP."""
from scamp import Session, Envelope, wait
from clockblocks import Moment
from render_scamp import render_performance
from pathlib import Path
import json

ROOT = Path('/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/gpt-6.1-sol')
s = Session(tempo=136)
s.fast_forward_to_beat(1000)
lead = s.new_silent_part('Ember Violin')
arp = s.new_silent_part('Glass Harp')
strings = s.new_silent_part('Velvet Strings')
bass = s.new_silent_part('Cello Heart')
bell = s.new_silent_part('Starlight')
# A minor, Fmaj7, C/E, E; the second phrase opens toward Dorian light.
chords = [[45,52,57,60,64],[41,48,53,57,64],[40,48,52,55,60],[40,47,52,56,62],
          [45,52,57,60,64],[43,50,55,59,62],[38,50,57,60,65],[40,47,52,56,62],
          [41,48,53,57,64],[43,50,55,59,62],[45,52,57,60,64],[45,52,57,59,64]]
melody = [
 [(76,.75),(79,.25),(81,1),(83,.5),(84,.5),(83,1)],
 [(81,1.5),(76,.5),(77,.75),(79,.25),(76,1)],
 [(79,.5),(76,.5),(74,.5),(72,.5),(76,1),(79,1)],
 [(80,1.5),(76,.5),(74,.5),(71,.5),(68,1)],
 [(69,.5),(72,.5),(76,.5),(79,.5),(81,1.5),(83,.5)],
 [(86,1),(83,.5),(81,.5),(79,1),(74,1)],
 [(81,.75),(84,.25),(86,1),(89,.5),(88,.5),(84,1)],
 [(83,.5),(80,.5),(76,1),(74,.5),(71,.5),(68,1)],
 [(81,1),(84,.5),(88,.5),(89,1),(88,.5),(84,.5)],
 [(86,.75),(83,.25),(79,1),(81,.5),(83,.5),(86,1)],
 [(88,1.5),(84,.5),(83,.5),(81,.5),(76,1)],
 [(81,4)] ]

def violin():
    for bar, notes in enumerate(melody):
        for n,d in notes:
            vol = .72 if bar < 4 else (.85 if bar < 8 else .96)
            if bar == 11:
                lead.play_note(Envelope.from_levels_and_durations([81,81.10,81], [1,2]), Envelope.from_levels_and_durations([.72,.86,.05],[.7,3.3]),4)
            else:
                lead.play_note(n, Envelope.from_levels_and_durations([vol*.72,vol,vol*.65],[d*.22,d*.78]),d)

def harp():
    for i,c in enumerate(chords):
        if i == 11:
            for n in [57,64,69,71,76,81]: arp.play_note(n,.45,.125)
            wait(3.25)
        else:
            pattern = [c[1]+12,c[2]+12,c[3]+12,c[4]+12,c[2]+12,c[3]+12,c[4]+12,c[3]+12]
            for j,n in enumerate(pattern): arp.play_note(n,.36 + .09*(j%4==0),.5)

def bed():
    for i,c in enumerate(chords):
        strings.play_chord([c[2],c[3],c[4]],Envelope.from_levels_and_durations([.12,.38 if i<8 else .48,.15],[1.5,2.5]),4)

def heartbeat():
    for i,c in enumerate(chords):
        if i==11: bass.play_note(c[0],.6,4)
        else:
            bass.play_note(c[0],.68,1.5)
            bass.play_note(c[0]+12,.38,.5)
            bass.play_note(c[0]+7,.52,1)
            bass.play_note(c[0]+12,.4,1)

def sparkle():
    for i in range(12):
        if i in [0,4,8]:
            bell.play_note([88,91,93][i//4],.34,1)
            wait(3)
        elif i==11: bell.play_chord([88,95],Envelope.from_levels_and_durations([.35,.02],[4]),4)
        else: wait(4)

def conducting():
    wait(32)
    s.set_tempo_target(148,Moment.after_beats(4))
    wait(8)
    s.set_tempo_target(112,Moment.after_beats(8))

s.start_transcribing()
for fn in [violin,harp,bed,heartbeat,sparkle,conducting]: s.fork(fn)
s.wait_for_children_to_finish()
perf=s.stop_transcribing()
info=render_performance(perf,str(ROOT/'emberflight.mp3'),
 presets={'Ember Violin':'Violin','Glass Harp':'Orchestral Harp','Velvet Strings':'String Ensemble 1','Cello Heart':'Cello','Starlight':'Celesta'},
 pan={'Ember Violin':-.12,'Glass Harp':.48,'Velvet Strings':-.35,'Cello Heart':.08,'Starlight':-.55},
 gain_db={'Ember Violin':-2,'Glass Harp':-5,'Velvet Strings':-7,'Cello Heart':-4,'Starlight':-9},pitch_bend_range=2)
print(info)
from pydub import AudioSegment
import numpy as np
x=AudioSegment.from_mp3(ROOT/'emberflight.mp3')
a=np.array(x.get_array_of_samples(),dtype=float)/(2**(8*x.sample_width-1))
report={'duration_seconds':len(x)/1000,'channels':x.channels,'sample_rate':x.frame_rate,'peak':float(np.max(np.abs(a))),'rms':float(np.sqrt(np.mean(a*a))),'rms_dbfs':x.dBFS}
assert report['duration_seconds']<=30
assert report['peak']<1
assert report['rms']>.005
(ROOT/'audio_check.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
# Preserve independent expressive channels in the standard MIDI export.
perf.export_to_midi_file(str(ROOT/'emberflight.mid'),max_channels=16,pitch_bend_range=2)
import mido
mf=mido.MidiFile(ROOT/'emberflight.mid')
programs=[40,46,48,42,8]
musical=[t for t in mf.tracks if any(m.type=='note_on' for m in t)]
available=iter([c for c in range(16) if c != 9])
for track,program in zip(musical,programs):
    channels=sorted(set(m.channel for m in track if hasattr(m,'channel')))
    mapping={c:next(available) for c in channels}
    for message in track:
        if hasattr(message,'channel'): message.channel=mapping[message.channel]
    for channel in mapping.values():
        track.insert(0,mido.Message('program_change',channel=channel,program=program,time=0))
mf.save(ROOT/'emberflight.mid')
