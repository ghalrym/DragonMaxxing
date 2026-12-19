#!/usr/bin/env python3
"""Embers Between the Stars — an original MIDI composition built with musicpy.

96 BPM, 80 bars of 4/4, plus a one-bar prelude and a natural synth tail.
Every pitch and rhythm is composed explicitly; only the arpeggio voicings are
algorithmically revoiced. No samples, randomness, or external musical material.
"""
from pathlib import Path
from collections import defaultdict
import musicpy as mp

OUT = Path(__file__).resolve().parent
BPM = 96
BEAT = 60 / BPM
BAR = 4
PRELUDE = 1
TOTAL_BARS = 80

# General MIDI program numbers are one-based in musicpy.
INSTRUMENTS = {
    "piano": 1, "celesta": 9, "vibes": 12, "guitar": 25,
    "bass": 34, "synthbass": 39, "violin": 41, "timpani": 47,
    "strings": 49, "slowstrings": 50, "choir": 53, "trumpet": 57,
    "brass": 61, "oboe": 69, "flute": 74, "lead": 81, "pad": 89,
    "sparkle": 99, "drums": 1,
}

tracks = defaultdict(lambda: mp.chord([]))

def pitch(name):
    """Musicpy pitch name to MIDI integer (C4 is middle C)."""
    return mp.N(name).degree

def add(kind, name, start, duration, volume=90):
    """Place one note at a quarter-note offset; start includes the prelude."""
    tracks[kind].append(mp.N(name, duration=duration, volume=max(1, min(127, int(volume)))), interval=start)

def notes(kind, events, velocity=90):
    """Events: (absolute quarter offset, MIDI/name, duration[, velocity])."""
    for e in events:
        t, n, d = e[:3]
        v = e[3] if len(e) > 3 else velocity
        add(kind, n, t, d, v)

def at(bar, beat=0):
    return (bar + PRELUDE) * BAR + beat

def phrase(kind, start_bar, data, velocity=90):
    for x in data:
        b, n, d = x[:3]
        v = x[3] if len(x) == 4 else velocity
        add(kind, n, at(start_bar, b), d, v)

def drum(kind, midi, t, dur, vel):
    add(kind, pitch(midi), t, dur, vel)

def perc(midi, bar, beat, dur=0.15, vel=90):
    drum("drums", mp.N(midi) if isinstance(midi, str) else mp.note("C", 4).set_degree(midi), at(bar, beat), dur, vel)

# musicpy permits numeric MIDI pitches directly in a note name string via N(n).
def hit(midi, bar, beat, dur=0.15, vel=90, kind="drums"):
    n = mp.N('C4', duration=dur, volume=vel, channel=9)
    n.degree = midi
    tracks[kind].append(n, interval=at(bar, beat))

# Harmony: D minor, with modal mixture and a Picardy-third coda.
PROG = {
    "intro": [(0,2,"Dm9"),(2,2,"Bbmaj7"),(4,2,"Fadd9"),(6,2,"Csus2")],
    "a": [(0,1,"Dm9"),(1,1,"Bbmaj7"),(2,1,"Fadd9"),(3,1,"Csus2"),
          (4,1,"Dm9"),(5,1,"Bbmaj7"),(6,1,"Gm9"),(7,1,"A7sus")],
    "b": [(0,1,"Bbmaj7"),(1,1,"Fadd9"),(2,1,"Cadd9"),(3,1,"Csus2"),
          (4,1,"Gm9"),(5,1,"Bbmaj7"),(6,1,"Asus"),(7,1,"A7")],
    "void": [(0,2,"Dm9"),(2,2,"Bbmaj7"),(4,2,"Gm9"),(6,2,"Asus")],
    "build": [(0,1,"Dm9"),(1,1,"Bbmaj7"),(2,1,"Gm9"),(3,1,"A7"),
              (4,1,"Bbmaj7"),(5,1,"Cadd9"),(6,1,"Asus"),(7,1,"A7")],
    "zenith": [(0,1,"Dm9"),(1,1,"Bbmaj7"),(2,1,"Fadd9"),(3,1,"Cadd9"),
               (4,1,"Dm9"),(5,1,"Bbmaj7"),(6,1,"Gm9"),(7,1,"A7"),
               (8,1,"Bbmaj7"),(9,1,"Fadd9"),(10,1,"Cadd9"),(11,1,"A7"),
               (12,1,"Gm9"),(13,1,"Bbmaj7"),(14,1,"Asus"),(15,1,"A7")],
    "after": [(0,1,"Bbmaj7"),(1,1,"Fadd9"),(2,1,"Cadd9"),(3,1,"Dm9"),
              (4,1,"Gm9"),(5,1,"Bbmaj7"),(6,1,"Asus"),(7,1,"A7")],
    "coda": [(0,2,"Bbmaj7"),(2,2,"Fadd9"),(4,2,"Cadd9"),(6,2,"Dmajor")],
}
SECTION = {0:"intro",8:"a",16:"a",24:"b",32:"void",40:"build",48:"zenith",64:"after",72:"coda"}

def chords_for(section):
    return PROG[section]

# Voicings deliberately avoid parallel block-chord motion: smooth inner voices,
# open fifths in the bass, and ninths at the top of the piano/string textures.
VOICE = {
 "Dm9": {"bass":"D2", "pad":["D3","A3","C4","E4","F4"], "arp":["D3","A3","F4","A4","E5","C5","F4","E4"]},
 "Bbmaj7": {"bass":"Bb1", "pad":["Bb2","F3","A3","D4","F4"], "arp":["Bb2","F3","D4","F4","A4","C5","F4","A4"]},
 "Fadd9": {"bass":"F2", "pad":["F3","C4","G4","A4","C5"], "arp":["F3","C4","A4","C5","G5","E5","A4","G4"]},
 "Cadd9": {"bass":"C2", "pad":["C3","G3","D4","E4","G4"], "arp":["C3","G3","E4","G4","D5","B4","G4","D4"]},
 "Csus2": {"bass":"C2", "pad":["C3","G3","D4","E4","G4"], "arp":["C3","G3","D4","G4","E5","D5","G4","D4"]},
 "Gm9": {"bass":"G1", "pad":["G2","D3","F3","A3","Bb3"], "arp":["G2","D3","Bb3","D4","A4","F4","Bb3","A3"]},
 "Asus": {"bass":"A1", "pad":["A2","E3","A3","D4","E4"], "arp":["A2","E3","D4","E4","A4","G4","E4","D4"]},
 "A7sus": {"bass":"A1", "pad":["A2","E3","G3","D4","E4"], "arp":["A2","E3","G3","D4","E5","G4","D4","E4"]},
 "A7": {"bass":"A1", "pad":["A2","E3","G3","C#4","E4"], "arp":["A2","E3","G3","C#4","E5","G4","C#4","E4"]},
 "Dmajor": {"bass":"D2", "pad":["D3","A3","D4","F#4","A4"], "arp":["D3","A3","F#4","A4","E5","D5","A4","F#4"]},
}

def section_chords(bar):
    name = SECTION[bar]
    return name, chords_for(name)

def pad_section(bar, section, velocity=55):
    for off,length,h in chords_for(section):
        for j,n in enumerate(VOICE[h]["pad"]):
            add("strings", n, at(bar+off), length*4+0.04, velocity + (4-j))
        add("bass", VOICE[h]["bass"], at(bar+off), length*4-0.10, velocity+24)
        add("timpani", VOICE[h]["bass"], at(bar+off), 0.45, velocity+20)

# The arpeggio pattern breathes rather than using a rigid repeated octave shape.
def arpeggios(bar, section, kind="piano", velocity=65, half=False, bass_motion=False):
    for off,length,h in chords_for(section):
        a = VOICE[h]["arp"]
        steps = int(length * (4 if half else 8))
        for i in range(steps):
            idx = [0,2,1,3,4,2,5,3][i%8] if not half else [0,2,4,3][i%4]
            dur = (0.88 if half else 0.43)
            v = velocity + (5 if i%4==0 else 0) - (4 if i%2 else 0)
            add(kind, a[idx], at(bar+off)+i*(1 if half else .5), dur, v)
        if bass_motion:
            root = VOICE[h]["bass"]
            for b in range(int(length*4)):
                n = root if b%4 != 3 else a[0]
                add("bass", n, at(bar+off,b), .80, velocity+28+(5 if b==0 else 0))

def sustain_pad(bar, section, kind="pad", velocity=35):
    for off,length,h in chords_for(section):
        for n in VOICE[h]["pad"][1:]:
            add(kind,n,at(bar+off),length*4+.08,velocity)

def rhythm_guitar(bar, section, velocity=50):
    for off,length,h in chords_for(section):
        for b in range(int(length*4)):
            for j,n in enumerate(VOICE[h]["pad"][1:]):
                add("guitar",n,at(bar+off,b)+(j*.018),.42,velocity+(5 if b in (0,2) else 0))

# --- 0–20 s: prelude, a single signal in the dark ---------------------------
sustain_pad(0,"intro",velocity=27)
for off,length,h in chords_for("intro"):
    for j,n in enumerate(VOICE[h]["pad"]):
        add("slowstrings",n,at(0+off),length*4+.1,33+j)
    add("bass",VOICE[h]["bass"],at(0+off),length*4,46)

intro_melody = [(0.5,"A5",.7,66),(2,"F5",1.1,61),(4,"E5",.7,58),
                (8.5,"D6",1.1,70),(10.5,"C6",.8,64),(12,"A5",1.4,61),
                (16.5,"G5",.7,61),(18,"A5",1.0,65),(20,"D6",1.7,72),
                (24.5,"F6",1.2,75),(26,"E6",1.1,69),(28,"D6",2.4,66)]
phrase("celesta",0,intro_melody)
for b in range(8):
    h = next(h for o,l,h in chords_for("intro") if o<=b<o+l)
    arp=VOICE[h]["arp"]
    for i in range(4):
        add("piano",arp[[0,2,4,3][i]],at(b,i),.9,43+(i%2)*5)
    if b>=4:
        add("vibes",arp[4],at(b,3.5),.42,36)

# --- 20–40 s: theme I, a flute over a clockwork piano ----------------------
pad_section(8,"a",45); arpeggios(8,"a",velocity=60,bass_motion=True)
sustain_pad(8,"a",velocity=30)
mel_a = [
 (0,"A4",1.5,84),(1.5,"D5",.45,78),(2,"F5",1.8,87),
 (4,"F5",1.0,82),(5,"A5",.9,90),(6,"F5",.8,84),(7,"D5",.9,78),
 (8,"C5",1.4,81),(9.5,"G5",.45,80),(10,"A5",1.8,89),
 (12,"G5",1.0,82),(13,"E5",.9,76),(14,"D5",1.85,83),
 (16,"A4",1.45,82),(17.5,"D5",.45,79),(18,"F5",1.8,88),
 (20,"D6",1.0,92),(21,"C6",.9,89),(22,"A5",.8,85),(23,"F5",.9,80),
 (24,"D5",1.2,82),(25.5,"F5",.45,78),(26,"A5",1.0,89),(27,"G5",.8,82),
 (28,"E5",.7,78),(28.75,"G5",.65,80),(29.5,"C#5",.45,83),(30,"E5",1.9,89)
]
phrase("flute",8,mel_a)
# Rhythmic strings: offbeat answers, not a continuous pad.
for b in range(8,16):
    for o,l,h in chords_for("a"):
        if o==b-8:
            for beat in (1.5,3.0):
                for n in VOICE[h]["pad"][2:]: add("violin",n,at(b,beat),.36,48)

# --- 40–60 s: theme II, oboe and violin answer, first broad groove ---------
pad_section(16,"a",49); arpeggios(16,"a",velocity=65,bass_motion=True)
sustain_pad(16,"a",velocity=32); rhythm_guitar(16,"a",45)
phrase("oboe",16,[(t,n,d,v+3) for t,n,d,v in mel_a])
for t,n,d,v in mel_a[::2]:
    add("violin",mp.N(n).up(12).name,at(16,t),min(d,.6),max(35,v-30))
# Small celesta constellations around the cadence.
for i,n in enumerate(["A5","D6","E6","G6","E6","C#6"]):
    add("celesta",n,at(23,1+i*.45),.6,58+i*2)

# --- 60–80 s: voyage, harmony opens outward and the low end moves ----------
pad_section(24,"b",53); arpeggios(24,"b",velocity=68,bass_motion=True)
sustain_pad(24,"b",velocity=37); rhythm_guitar(24,"b",50)
mel_b = [
 (0,"D5",.9,86),(1,"F5",.9,88),(2,"A5",1.8,93),
 (4,"A5",.9,89),(5,"G5",.9,86),(6,"E5",1.7,84),
 (8,"G5",.9,86),(9,"E5",.9,83),(10,"D5",1.8,82),
 (12,"E5",.45,80),(12.5,"G5",.45,84),(13,"B5",.9,92),(14,"A5",1.8,89),
 (16,"F5",.9,85),(17,"D5",.9,81),(18,"Bb4",1.8,79),
 (20,"A4",.45,81),(20.5,"D5",.45,84),(21,"F5",.9,89),(22,"A5",1.8,94),
 (24,"G5",.9,85),(25,"D5",.9,82),(26,"E5",1.8,86),
 (28,"D5",.45,80),(28.5,"E5",.45,82),(29,"G5",.45,87),(29.5,"C#6",.45,93),(30,"E6",1.9,99)
]
phrase("violin",24,mel_b)
for b in range(24,32):
    h=chords_for("b")[b-24][2]
    add("brass",VOICE[h]["pad"][0],at(b,0),1.6,58)
    add("brass",VOICE[h]["pad"][2],at(b,0),1.6,52)

# --- 80–100 s: the void; pulse falls away, harmony hangs in suspension -----
sustain_pad(32,"void",kind="slowstrings",velocity=40)
arpeggios(32,"void",kind="vibes",velocity=46,half=True)
for off,length,h in chords_for("void"):
    add("bass",VOICE[h]["bass"],at(32+off),length*4,51)
    add("pad",VOICE[h]["pad"][0],at(32+off),length*4,34)
void_mel=[(0,"E6",2.5,64),(4,"D6",1.5,60),(6,"A5",3.4,58),
          (8,"C6",2.4,64),(11,"A5",1.5,57),(12,"F5",3.2,54),
          (16,"A5",2.4,60),(19,"F5",1.4,56),(20,"D5",3.3,52),
          (24,"G5",2.3,57),(27,"E5",1.4,55),(28,"D5",2.6,51),(31,"C#5",.8,62)]
phrase("celesta",32,void_mel)
# Sparse piano harmonic responses.
for b,n in [(33,"A4"),(35,"F4"),(37,"D4"),(39,"E4")]: add("piano",n,at(b,2),1.9,45)

# --- 100–120 s: ascent; a three-part rhythmic ostinato accelerates ---------
sustain_pad(40,"build",velocity=37)
for b in range(40,48):
    h=chords_for("build")[b-40][2]
    level=47+(b-40)*3
    arpeggios(b,"build",velocity=level,bass_motion=True)
    for n in VOICE[h]["pad"]:
        add("strings",n,at(b),3.9,level-3)
    # Snare rhythm steadily fills the remaining spaces.
    steps = [0,2] if b<42 else ([0,1.5,2,3.5] if b<44 else [i*.5 for i in range(8)])
    for t in steps: hit(38,b,t,.10,42+(b-40)*5)
    hit(36,b,0,.15,70+(b-40)*3)
    hit(36,b,2,.15,58+(b-40)*3)
    for t in range(4): hit(42,b,t,.08,45+(b-40)*3)
# Rising violin scale across the final two bars, landing on the downbeat.
ascent=["D5","E5","F5","G5","A5","Bb5","C6","D6","E6","F6","G6","A6","C#6","E6","G6","A6"]
for i,n in enumerate(ascent): add("violin",n,at(46,i*.25),.24,58+i*3)

# --- 120–160 s: zenith; full orchestra, syncopated bass and double-time hats
pad_section(48,"zenith",57); arpeggios(48,"zenith",velocity=72,bass_motion=True)
sustain_pad(48,"zenith",velocity=43); rhythm_guitar(48,"zenith",52)
# Brass chorale uses the main theme in a heroic lower register.
zenith_mel=[
 (0,"D5",1.4,104),(1.5,"F5",.45,98),(2,"A5",1.8,109),
 (4,"F5",.9,99),(5,"A5",.9,103),(6,"D6",1.8,113),
 (8,"C6",1.4,108),(9.5,"G5",.45,96),(10,"A5",1.8,106),
 (12,"G5",.9,99),(13,"E5",.9,96),(14,"D5",1.8,101),
 (16,"A5",1.4,104),(17.5,"D6",.45,106),(18,"F6",1.8,115),
 (20,"D6",.9,106),(21,"C6",.9,104),(22,"A5",1.8,106),
 (24,"D6",1.4,108),(25.5,"F6",.45,109),(26,"A6",1.8,119),
 (28,"G6",.9,111),(28.75,"E6",.65,103),(29.5,"C#6",.45,108),(30,"E6",1.9,115),
 (32,"F6",1.4,111),(33.5,"A6",.45,114),(34,"D6",1.8,110),
 (36,"C6",.9,104),(37,"A5",.9,101),(38,"G5",1.8,100),
 (40,"E6",1.4,108),(41.5,"D6",.45,105),(42,"C6",1.8,107),
 (44,"B5",.9,105),(45,"G5",.9,100),(46,"C#6",1.8,112),
 (48,"D6",1.4,109),(49.5,"F6",.45,110),(50,"A6",1.8,120),
 (52,"F6",.9,108),(53,"D6",.9,106),(54,"Bb5",1.8,105),
 (56,"A5",1.4,106),(57.5,"D6",.45,109),(58,"G6",1.8,116),
 (60,"E6",.9,109),(60.75,"G6",.65,111),(61.5,"C#6",.45,114),(62,"E6",1.9,118)
]
phrase("trumpet",48,zenith_mel)
# Violin descants on the second eight bars; contrary motion under the theme.
for b in range(56,64):
    h=next(h for o,l,h in chords_for("zenith") if o<=b-48<o+l)
    v=VOICE[h]["arp"]
    for i in range(8): add("violin",mp.N(v[[4,5,4,2,3,4,5,2][i]]).up(12).name,at(b,i*.5),.43,64+(i%4==0)*7)
# Independent trombone-like bass harmony and timpani cadences.
for off,length,h in chords_for("zenith"):
    for n in VOICE[h]["pad"][:3]: add("brass",n,at(48+off),1.8,62)
    add("timpani",VOICE[h]["bass"],at(48+off),.45,80)
    if off in (3,7,11,15): add("timpani","A1",at(48+off,3),.35,77)

# Groove used in themes and climax, with slightly different orchestration.
def groove(start, energy=1.0, double=False):
    for b in range(start,start+8):
        level=energy*(1+(b-start)*.025)
        kick = [(0,88),(1.75,67),(2.5,78)] if b%2==0 else [(0,88),(2,71),(3.25,63)]
        for t,v in kick: hit(36,b,t,.17,int(v*level))
        for t in (1,3): hit(38,b,t,.14,int(84*level))
        for i in range(16 if double else 8):
            t=i*(.25 if double else .5)
            v=(48 if i%2 else 64) * level
            hit(42,b,t,.07,int(v))
        if b%2: hit(46,b,3.75,.16,int(55*level))
        # A sub-bass pickup gives the orchestra a contemporary heartbeat.
        section = "zenith" if start == 56 else SECTION[start]
        h=next(h for o,l,h in chords_for(section) if o<=b-start<o+l)
        add("synthbass",mp.N(VOICE[h]["bass"]).down(12).name,at(b,0),1.6,int(65*level))
        add("synthbass",mp.N(VOICE[h]["bass"]).down(12).name,at(b,2.5),1.25,int(58*level))

groove(16,.77); groove(24,.89); groove(48,1.0,True); groove(56,1.03,True)
for b in (16,24,32,48,56): hit(49,b,0,.4,92 if b!=32 else 56)

# --- 160–180 s: afterglow; melody becomes a warm piano nocturne ------------
sustain_pad(64,"after",velocity=32)
for b in range(64,72):
    h=chords_for("after")[b-64][2]
    for n in VOICE[h]["pad"]: add("slowstrings",n,at(b),4.05,42)
    add("bass",VOICE[h]["bass"],at(b),3.8,58)
    for i in range(8):
        add("piano",VOICE[h]["arp"][[0,2,4,3,1,2,5,3][i]],at(b,i*.5),.46,52)
    hit(36,b,0,.15,59); hit(38,b,2,.12,51)
    for i in range(4): hit(42,b,i,.06,35)
phrase("flute",64,[(t,n,d,max(55,v-23)) for t,n,d,v in mel_b])
for i,n in enumerate(["D6","A5","F5","E5"]): add("celesta",n,at(70+i//2,(i%2)*2),1.8,52)

# --- 180–202.5 s: coda; memories of the opening, then D major ---------------
sustain_pad(72,"coda",velocity=30)
arpeggios(72,"coda",kind="piano",velocity=48,half=True)
for off,length,h in chords_for("coda"):
    for n in VOICE[h]["pad"]: add("slowstrings",n,at(72+off),length*4+.1,39)
    add("bass",VOICE[h]["bass"],at(72+off),length*4,45)
phrase("celesta",72,[(t,n,d,v-5) for t,n,d,v in intro_melody])
# A final, very soft flute counterline rises into the Picardy third.
phrase("flute",72,[(0,"A5",3.2,62),(4,"D6",3.2,64),(8,"A5",3.2,59),
                    (12,"G5",1.4,57),(13.5,"E5",1.4,55),(16,"G5",3.2,57),
                    (20,"A5",3.2,57),(24,"F#5",3.4,61),(28,"A5",3.5,54)])
hit(49,72,0,.4,62)
for n,d,v in [("D3",6,62),("A3",6,58),("D4",6,59),("F#4",6,56),("A4",6,52),("D6",6,44)]:
    add("piano",n,at(79),d,v)
add("celesta","D7",at(79,1),5.5,43)

# --- MIDI assembly ---------------------------------------------------------
# Spread the orchestra across the stereo field. Channel 10 is GM percussion.
config = {
 "piano":(0,50,108),"celesta":(1,82,101),"vibes":(2,38,96),
 "guitar":(3,76,99),"bass":(4,60,108),"synthbass":(5,57,108),
 "violin":(6,83,105),"timpani":(7,48,109),"strings":(8,61,104),
 "slowstrings":(10,52,103),"choir":(11,67,100),"trumpet":(12,67,112),
 "brass":(13,58,105),"oboe":(14,79,109),"flute":(15,88,112),
 "lead":(0,60,100),"pad":(1,46,96),"sparkle":(2,85,100),"drums":(9,64,110),
}
piece_tracks=[]
for kind in ["piano","celesta","vibes","guitar","strings","slowstrings","pad",
             "violin","flute","oboe","trumpet","brass","bass","synthbass",
             "timpani","drums"]:
    if not tracks[kind].notes: continue
    # Sort by start time. musicpy chords store start offsets in .interval.
    positions = sorted(tracks[kind].interval)
    order=sorted(range(len(tracks[kind].notes)),key=lambda i: tracks[kind].interval[i])
    # musicpy's interval list contains inter-onset gaps, not absolute offsets.
    gaps=[positions[i]-positions[i-1] if i else positions[0] for i in range(len(order))]
    c=mp.chord([tracks[kind].notes[i] for i in order],interval=gaps)
    channel,pan,vol=config[kind]
    # GeneralUser GS is a hot SoundFont with this many overlapping voices;
    # leave approximately 1 dB of true-peak headroom in the encoded master.
    vol = int(vol * 0.70)
    piece_tracks.append(mp.track(c,instrument=INSTRUMENTS[kind],start_time=0,
                                 channel=channel,track_name=kind.replace("slowstrings","slow strings"),
                                 pan=mp.pan(pan),volume=mp.volume(vol,mode="value")))

song=mp.build(piece_tracks,bpm=BPM,name="Embers Between the Stars")
mid=OUT/"embers_between_the_stars.mid"
# musicpy writes four units per quarter. Generate at 240 ppq, then label the
# same absolute ticks as 960 ppq (one musicpy quarter = one MIDI quarter).
import mido_fix as mido
mp.write(song,name=str(mid),ticks_per_beat=240)
midi_file = mido.MidiFile(str(mid))
midi_file.ticks_per_beat = 960
midi_file.save(str(mid))
print(f"Wrote {mid} | MIDI timeline: {midi_file.length:.3f} seconds")
print(f"Tracks: {len(piece_tracks)} | notes: {sum(len(t.content.notes) for t in piece_tracks)}")
print(f"Nominal score duration: {(TOTAL_BARS+PRELUDE)*4*BEAT:.3f} seconds plus release tail")
