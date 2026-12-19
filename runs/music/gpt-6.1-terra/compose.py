import math, random
import musicpy as mp
from mido_fix import MidiFile, MidiTrack, Message, MetaMessage, bpm2tempo
random.seed(42)
out='/home/andrew/.t3/projects/the-dragon-test/runs/music/gpt-6.1-terra/'
# 104 bars, 120 bpm: 208 seconds. A cinematic nocturne in D minor.
bpm=120; ticks=480; mid=MidiFile(ticks_per_beat=ticks)
tracks=[]
def track(program, channel):
 t=MidiTrack(); mid.tracks.append(t); t.append(Message('program_change',channel=channel,program=program,time=0)); tracks.append((t,[])); return len(tracks)-1
def note(t, pitch, beat, dur, vel):
 if isinstance(pitch,str): pitch=mp.N(pitch).num
 events=tracks[t][1]; events.extend([(round(beat*ticks),1,pitch,vel),(round((beat+dur)*ticks),0,pitch,0)])
piano=track(0,0); strings=track(48,1); bass=track(32,2); bells=track(10,3); pad=track(89,4); drums=track(0,9)
mid.tracks[0].append(MetaMessage('set_tempo',tempo=bpm2tempo(bpm),time=0))
# A minor-key progression with a luminous relative-major turn.
chords=[[62,65,69],[58,62,65],[53,57,60],[60,64,67],[55,58,62],[58,62,65],[57,61,64],[57,61,64], [62,65,69],[58,62,65],[65,69,72],[60,64,67],[55,58,62],[58,62,65],[57,61,64],[62,65,69]]
roots=[38,34,41,36,31,34,33,33,38,34,41,36,31,34,33,38]
for bar in range(104):
 b=bar*4; c=chords[bar%16]; root=roots[bar%16]
 intensity=0 if bar<8 else 1 if bar<24 else 2 if bar<40 else 1 if bar<48 else 3 if bar<72 else 1 if bar<80 else 3 if bar<96 else 0
 # evolving piano ostinato
 pattern=[0,1,2,1,0,1,2,1]
 for k,idx in enumerate(pattern):
  p=c[idx]+(12 if k in (2,6) else 0)
  note(piano,p,b+k*.5,.42,48+intensity*4+(8 if k in (0,4) else 0)+random.randrange(-3,4))
 if bar>=8:
  for p in c: note(strings,p+12,b,3.8,31+intensity*5)
  note(pad,c[0],b,3.8,25+intensity*3)
  for k in ([0,2] if intensity<2 else [0,1.5,2,3.5]): note(bass,root+(7 if k==3.5 else 0),b+k,.8,62+intensity*3)
 if 16<=bar<96:
  # Repeated melodic motifs, with a responsive higher second phrase.
  scale=[0,2,3,5,7,8,10,12]; base=62
  motif=[7,5,3,2,3,5,7,10] if (bar//4)%2==0 else [12,10,8,7,5,3,2,3]
  for j in range(4):
   idx=(bar%4)*4+j; degree=motif[(idx//2)%8]; p=base+degree+(12 if bar>=80 and j==3 else 0)
   if (idx+bar)%5!=0: note(bells,p,b+j+(0.5 if j==2 else 0),.72,55+intensity*5)
 if intensity>=2:
  for k in range  (8): note(drums,42,b+k*.5,.08,35+random.randrange(12))
  for k in (0,2): note(drums,36,b+k,.12,70+intensity*3)
  for k in (1,3): note(drums,38,b+k,.12,55+intensity*3)
 if intensity>=3:
  for p in c: note(strings,p,b,3.7,39)
# Resolve with long, soft final chord.
for p in [50,57,62,65,69]: note(piano,p,408,6.8,48)
for t,events in tracks:
 last=0
 for at,on,p,v in sorted(events):
  t.append(Message('note_on' if on else 'note_off',channel=9 if t is tracks[drums][0] else tracks.index((t,events)),note=p,velocity=v,time=at-last)); last=at
 t.append(MetaMessage('end_of_track',time=0))
mid.save(out+'lanterns.mid')
