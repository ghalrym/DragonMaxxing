"""After the Last Star — deterministic musicpy composition, 112 BPM, 96 bars."""
import os, random
os.environ['SDL_AUDIODRIVER']='dummy'
import musicpy as mp
from pathlib import Path
OUT=Path('/home/andrew/.t3/projects/the-dragon-test/runs/music/gpt-6.1-sol')
rng=random.Random(610)
bpm=112
tracks=[]; instruments=[]; channels=[]; names=[]
def track(events, program, channel, name):
    events.sort(key=lambda x:x[0])
    notes=[]; intervals=[]
    for i,(t,p,d,v) in enumerate(events):
        n=mp.degree_to_note(p); n.duration=d/4; n.volume=v
        notes.append(n); intervals.append((events[i+1][0]-t)/4 if i+1<len(events) else d/4)
    tracks.append(mp.chord(notes,interval=intervals)); instruments.append(program); channels.append(channel); names.append(name)
    return events[0][0]/4
starts=[]
# D minor, Bb, F, C; occasional suspended and major-six colors.
chords=[[50,57,62,65,69],[46,53,58,62,65],[41,53,57,60,65],[48,55,60,64,67], [43,55,58,62,69],[46,53,57,62,65],[45,52,57,61,67],[45,52,57,61,64]]
pad=[]; arp=[]; bass=[]; lead=[]; drums=[]; bells=[]; strings=[]
for bar in range(96):
    t=bar*4
    section=bar//16
    ci=(bar//2)%4 if section not in (3,5) else (bar//2)%8
    c=chords[ci]
    fade=min(1,(96-bar)/8)
    for p in c[1:]: pad.append((t,p,7.8 if bar%2==0 else 3.85,int((38 if section==0 else 47)*fade))) if bar%2==0 else None
    if bar>=8 and bar<92:
        for step in range(8):
            p=c[[1,2,3,2,4,3,2,3][step]]+12
            arp.append((t+step*.5,p,.34,int((48+step%3*5)*fade)))
    if bar>=16 and not 48<=bar<56:
        for off,d in [(0,1.4),(1.5,.4),(2, .85),(3,.7)]: bass.append((t+off,c[0]-12,d,int(82*fade)))
    if bar>=16 and bar<92 and not 48<=bar<56:
        for off in [0,2,2.75] if section>=4 else [0,2]: drums.append((t+off,36,.15,int(94*fade)))
        for off in [1,3]:
            drums.extend([(t+off,38,.15,int(78*fade)),(t+off,39,.12,int(45*fade))])
        for k in range(8): drums.append((t+k*.5,42 if k%4!=3 else 46,.12,int((42+k%2*17)*fade)))
        if bar%8==7:
            for k in range(4): drums.append((t+3+k*.25,38,.1,45+k*9))
        if bar%16==0: drums.append((t,49,1,67))
    if 32<=bar<48 or 64<=bar<92:
        motif=[[0,2,4,3,2,1],[2,3,4,6,4,2],[4,3,2,1,0,2],[2,1,0,-1,0,1]][bar%4]
        scale=[62,64,65,67,69,70,72,74,76,77,79,81]
        for j,(off,d) in enumerate([(0,.7),(.75,.65),(1.5,.85),(2.5,.4),(3,.4),(3.5,.4)]):
            ix=motif[j]+(3 if bar>=80 else 0)
            lead.append((t+off,scale[ix]+12,d,int((78 if j==0 else 70)*fade)))
    if 48<=bar<64 or bar<16 or bar>=92:
        for k in range(2): bells.append((t+k*2,c[2+k]+12,1.8,int(64*fade)))
    if bar>=56 and bar%2==0:
        for p in c[1:4]: strings.append((t,p+12,7.7,int(49*fade)))
for ev,pr,ch,n in [(pad,90,0,'Velvet horizon'),(arp,11,1,'Orbit arpeggio'),(bass,34,2,'Pulse bass'),(lead,81,3,'After the last star'),(drums,1,9,'Drums'),(bells,9,4,'Distant lights'),(strings,49,5,'Final ascent')]: starts.append(track(ev,pr,ch,n))
piece=mp.piece(tracks,instruments=instruments,bpm=bpm,start_times=starts,channels=channels,track_names=names)
mp.write(piece,name=str(OUT/'after_the_last_star.mid'))
