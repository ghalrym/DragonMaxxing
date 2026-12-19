"""Pelagic Radio — 88 bars, Rhodes quintet with a string section."""
from pathlib import Path
import random
import musicpy as mp
import mido_fix as midi

rng = random.Random(291)
song = midi.MidiFile(ticks_per_beat=480)
events = [[] for _ in range(10)]
# Root and close-position upper voices, spelled as concert pitches.
changes = [
 ("D3","F4 A4 C5 E5"), ("G2","F4 A4 B4 D5"),
 ("C3","E4 G4 B4 D5"), ("A2","E4 G4 Bb4 C#5"),
 ("F2","E4 G4 A4 C5"), ("E2","D4 G4 B4 E5"),
 ("Bb2","D4 F4 A4 C5"), ("A2","C#4 G4 A4 E5")]
def pitch(name):
    return mp.N(name).degree
def play(channel, beat, key, duration, velocity):
    start = round(beat*480)
    end = start + round(duration*480)
    events[channel].extend([(start,1,key,velocity+rng.randint(-2,2)),(end,0,key,0)])

for bar in range(88):
    b = bar*4
    bridge = 48 <= bar < 64
    crest = 24 <= bar < 40 or 64 <= bar < 80
    quiet = bar < 8 or bar >= 80
    idx = ([4,5,6,7,4,2,1,7] if bridge else [0,1,2,3,4,5,6,7])[bar%8]
    if bar >= 84: idx = [6,7,0,0][bar-84]
    root, names = changes[idx]
    r = pitch(root)-12
    v = [pitch(n) for n in names.split()]
    # Slightly rolled voicings keep the Rhodes behind the soloist.
    for at,length in ([(0,3.8)] if quiet or bridge else [(0,1.35),(1.75,.58),(3.5,.39)]):
        for j,k in enumerate(v):
            play(0,b+at+j*.016,k-12,length,61 if quiet else 68)
    if bar >= 4:
        for at,k,d in ([(0,r,3.7)] if quiet or bridge else [(0,r,1.15),(1.5,r+12,.38),(2.25,r+7,.66),(3.55,r+12,.36)]):
            play(1,b+at,k,d,80)
    motif = [[(0,2,.65),(.75,3,.22),(1.5,1,1.3),(3.25,0,.58)],
             [(.5,1,.72),(1.5,2,1.8)],[(0,3,1.35),(1.75,2,.45),(2.5,0,1.3)],
             [(.25,1,.43),(1,0,2.55)]][bar%4]
    if bar%8 >=4: motif = [(t,3-j,d) for t,j,d in motif]
    if bridge: motif=[(.5,0,1.4),(2.5,2,1.25)]
    if bar>=86: motif=[(0,1 if bar==86 else 3,3.7)]
    for t,j,d in motif:
        play(2 if quiet or bridge else 3,b+t,v[j]+(12 if crest and j==0 else 0),d,76 if quiet else 85)
    if crest or bridge:
        for k in (v[0]-12,v[2]):
            play(4,b+.08,k,3.78,47 if bridge else 54)
    if crest or 40<=bar<48:
        for j in range(4):
            play(5,b+j+.52,v[(j+bar)%4],.27,59)
    if not quiet:
        for j in range(8 if not bridge else 4):
            play(9,b+j*(1 if bridge else .5)+(.035 if j%2 else 0),51 if crest else 42,.1,54 if j%2 else 67)
        for t in ([0] if bridge else [0,1.5,2.75]):
            play(9,b+t,36,.15,88)
        for t in ([2] if bridge else [1.025,3.025]):
            play(9,b+t,37 if bridge else 38,.15,81)
        if bar%8==7:
            for j,k in enumerate([38,48,45,41]):
                play(9,b+3.25+j*.18,k,.12,65+5*j)
        if bar in (24,64): play(9,b,49,1,83)

for ch,program,pan in [(0,4,47),(1,33,64),(2,11,76),(3,66,65),(4,49,82),(5,26,34),(9,0,64)]:
    tr = song.add_track()
    if ch==0: tr.append(midi.MetaMessage('set_tempo',tempo=midi.bpm2tempo(104)))
    tr.append(midi.Message('program_change',channel=ch,program=program))
    tr.append(midi.Message('control_change',channel=ch,control=10,value=pan))
    last=0
    for tick,on,key,vel in sorted(events[ch]):
        tr.append(midi.Message('note_on' if on else 'note_off',channel=ch,note=key,velocity=vel,time=tick-last))
        last=tick
song.save(Path(__file__).with_suffix('.mid'))
