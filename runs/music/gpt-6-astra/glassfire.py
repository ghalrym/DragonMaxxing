"""Glassfire — an original 96-bar cinematic synth-pop instrumental.
Run with SDL_AUDIODRIVER=dummy and the supplied musicpy interpreter.
"""
from pathlib import Path
import random
import musicpy as mp
random.seed(27)
OUT=Path(__file__).resolve().parent
BPM=112
tracks={k:[] for k in ['Horizon','Pulse','Low tide','Glass melody','Answer','Strings','Drums']}
def add(track,beat,pitch,length,vel):
    tracks[track].append((beat,pitch,length,max(1,min(127,vel))))
def chord(bar, pitches, intensity):
    for p in pitches:add('Horizon',bar*4,p,3.85,intensity)
# E minor, Cmaj7, G, D with a contrasting bridge.
progression=[(40,[52,59,64,67]),(36,[52,55,59,62]),(43,[50,55,59,66]),(38,[54,57,62,64])]
melodies=[[(0,76,0.75),(1,79,.5),(1.75,78,.75),(3,74,.75)],[(0,76,1.25),(1.5,71,.5),(2.25,74,.5),(3,76,.75)],[(0,79,.75),(1,83,.5),(1.75,81,.75),(3,79,.75)],[(0,78,1),(1.5,74,.5),(2.25,71,.75),(3.25,74,.5)],[(0,76,.5),(.75,79,.5),(1.5,83,1),(3,81,.75)],[(0,79,1.25),(1.5,76,.5),(2.25,74,.5),(3,71,.75)],[(0,74,.75),(1,79,.5),(1.75,78,.5),(2.5,76,.5),(3.25,74,.5)],[(0,71,2.5),(3,74,.75)]]
for bar in range(96):
    root,voicing=progression[(bar//2)%4]
    if 48<=bar<64:
        root,voicing=[(33,[52,57,60,64]),(36,[52,55,59,64]),(40,[52,59,64,67]),(35,[51,57,59,66])][(bar//2)%4]
    chorus=32<=bar<48 or 72<=bar<88
    quiet=bar<8 or 48<=bar<56 or bar>=88
    fade=1 if bar<88 else max(.15,(96-bar)/8)
    chord(bar,voicing,int((49 if quiet else 61)*fade))
    if bar>=4:
        pattern=[0,2,1,3,2,1,3,1]
        for n,idx in enumerate(pattern):
            if quiet and n%2:continue
            add('Pulse',bar*4+n*.5,voicing[idx]+12,.32,int((57+(n%3)*5)*fade))
    if 8<=bar<92:
        for offset,dur,p in [(0,.85,root),(1.5,.4,root),(2,.85,root),(3.5,.4,root+12)]:
            add('Low tide',bar*4+offset,p,dur,int((85 if chorus else 73)*fade))
    lead=16<=bar<48 or 56<=bar<88 or bar>=92
    if lead:
        motif=melodies[bar%8]
        for off,p,d in motif:
            if 56<=bar<64:p-=12
            if bar>=92:p-=12
            add('Glass melody',bar*4+off,p,d,int((94 if chorus else 79)*fade))
            # A quiet eighth-note echo is written as musical countertexture.
            if bar<88:add('Answer',bar*4+off+.75,p,.3,30 if chorus else 23)
        if chorus and bar%2:
            for off,p,d in [(2,voicing[2]+12,.4),(2.75,voicing[3]+12,.4),(3.5,voicing[1]+24,.4)]:
                add('Answer',bar*4+off,p,d,56)
    if chorus or 64<=bar<72:
        for p in voicing:add('Strings',bar*4,p+12,3.9,52 if chorus else 39)
    if 8<=bar<88 and not 48<=bar<56:
        energy=1 if chorus else .83
        for off in ([0,1.5,2,2.75,3.5] if chorus else [0,2,3.5]):add('Drums',bar*4+off,36,.12,int(105*energy))
        for off in [1,3]:
            add('Drums',bar*4+off,38,.15,int(100*energy))
            if chorus:add('Drums',bar*4+off,39,.12,66)
        for n in range(8):add('Drums',bar*4+n*.5,42 if n!=7 else 46,.12,random.randint(45,65))
        if chorus:
            for n in [3,7,11,15]:add('Drums',bar*4+n*.25,42,.08,38)
        if bar%8==7:
            for n,p in enumerate([38,38,45,47]):add('Drums',bar*4+3+n*.25,p,.12,70+n*5)
    if bar in [8,16,32,48,64,72,88]:add('Drums',bar*4,49,2,78)
# Resolve with a spacious E minor ninth, leaving a natural tail.
for p in [40,52,59,66,67]:add('Horizon',380,p,3.5,45)
parts=[]; starts=[]; instruments=[90,11,34,81,10,49,1]; channels=[0,1,2,3,4,5,9]
for name,events in tracks.items():
    events.sort(key=lambda x:x[0]); starts.append(events[0][0]/4)
    notes=[]; intervals=[]
    for i,(beat,pitch,length,vel) in enumerate(events):
        names=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
        notes.append(mp.note(names[pitch%12],pitch//12-1,duration=length/4,volume=vel))
        intervals.append((events[i+1][0]-beat)/4 if i+1<len(events) else length/4)
    parts.append(mp.chord(notes,interval=intervals))
piece=mp.piece(parts,instruments=instruments,bpm=BPM,start_times=starts,track_names=list(tracks),channels=channels,name='Glassfire')
mp.write(piece,name=str(OUT/'glassfire.mid'))
print(OUT/'glassfire.mid')
