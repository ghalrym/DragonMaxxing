"""
EMBER TIDE  -  cinematic synth-orchestral anthem, A minor -> B minor, 108 BPM
Built with musicpy.  Run:  SDL_AUDIODRIVER=dummy python ember_tide.py

Structure (88 bars):
  Intro 8 | Verse 16 | Pre-chorus 8 | Chorus 16 | Breakdown 8 | Build 8 |
  Final chorus (key lift +2) 16 | Outro 8
"""
import os
import random

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import musicpy as mp

HERE = os.path.dirname(os.path.abspath(__file__))
BPM = 108
BAR = 4.0  # beats per bar
rng = random.Random(7)

# ----------------------------------------------------------------- helpers
NOTE_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def P(name):
    """'A4' / 'F#3' / 'Bb5' -> midi (C4 = 60)."""
    pc = NOTE_PC[name[0]]
    i = 1
    while name[i] in "#b":
        pc += 1 if name[i] == "#" else -1
        i += 1
    return pc + 12 * (int(name[i:]) + 1)


QUAL = {
    "m": [0, 3, 7],
    "M": [0, 4, 7],
    "m7": [0, 3, 7, 10],
    "M7": [0, 4, 7, 11],
    "7": [0, 4, 7, 10],
    "sus": [0, 5, 7],
    "m9": [0, 3, 7, 14],
    "add9": [0, 4, 7, 14],
}
ROOT_PC = {"A": 9, "F": 5, "C": 0, "G": 7, "D": 2, "E": 4, "Bb": 10, "B": 11}


class Trk:
    """Collects beat-based events and turns them into one musicpy chord."""

    def __init__(self, name, gm, channel, pan=50, vol=100, human=True):
        self.name, self.gm, self.channel = name, gm, channel
        self.pan, self.vol, self.human = pan, vol, human
        self.ev = []

    def add(self, pitch, start, dur, vel):
        if pitch is None or dur <= 0:
            return
        if self.human and self.channel != 9:
            start = max(0.0, start + rng.uniform(-0.012, 0.012))
            vel = vel + rng.randint(-5, 5)
        elif self.human:
            vel = vel + rng.randint(-4, 4)
        vel = max(1, min(127, int(vel)))
        self.ev.append((start, pitch, dur, vel))

    def chord(self):
        ev = sorted(self.ev, key=lambda e: (e[0], e[1]))
        notes = [mp.degree_to_note(e[1], e[2] / 4.0, e[3]) for e in ev]
        iv = [(ev[i + 1][0] - ev[i][0]) / 4.0 for i in range(len(ev) - 1)] + [0.25]
        iv = [max(0.0, x) for x in iv]
        return mp.chord(notes, interval=iv)


def bar_beat(bar, beat=0.0):
    return bar * BAR + beat


def chord_pitches(root, qual, shift=0):
    base = ROOT_PC[root] + shift
    return base, [base + i for i in QUAL[qual]]


def voicing(pcs, prev_c, lo=52, hi=76):
    """Pick the inversion/octave of a chord whose centroid is closest to prev."""
    best, bestd = None, 1e9
    n = len(pcs)
    for inv in range(n):
        rot = pcs[inv:] + [p + 12 for p in pcs[:inv]]
        for octv in range(-24, 36, 12):
            v = [r + octv for r in rot]
            v = [x for x in v]
            # bring first note into range [lo, lo+12)
            shift = 0
            while v[0] + shift < lo:
                shift += 12
            while v[0] + shift >= lo + 12:
                shift -= 12
            v = sorted(x + shift for x in v)
            if max(v) > hi:
                continue
            cen = sum(v) / len(v)
            d = abs(cen - prev_c)
            if d < bestd:
                best, bestd = v, d
    return best or [p + 60 for p in pcs]


# ------------------------------------------------------------ song layout
# (name, start_bar, bars, shift)
SECTIONS = {
    "intro": (0, 8, 0),
    "verse": (8, 16, 0),
    "pre": (24, 8, 0),
    "chorus1": (32, 16, 0),
    "break": (48, 8, 0),
    "build": (56, 8, 0),
    "final": (64, 16, 2),
    "outro": (80, 8, 2),
}
TOTAL_BARS = 88

PROG = {
    "intro": [("A", "m9"), ("F", "M7"), ("C", "add9"), ("G", "sus")] * 2,
    "verse": [("A", "m7"), ("F", "M7"), ("C", "M"), ("G", "M")] * 3
    + [("A", "m7"), ("F", "M7"), ("G", "M"), ("E", "7")],
    "pre": [("D", "m"), ("A", "m"), ("F", "M"), ("G", "M"),
            ("D", "m"), ("A", "m"), ("Bb", "M"), ("G", "M")],
    "chorus1": [("F", "M"), ("C", "M"), ("G", "M"), ("A", "m"),
                ("F", "M"), ("C", "M"), ("G", "M"), ("E", "M"),
                ("F", "M"), ("C", "M"), ("G", "M"), ("A", "m"),
                ("F", "M"), ("G", "M"), ("A", "m"), ("E", "M")],
    "break": [("D", "m"), ("A", "m"), ("Bb", "M"), ("E", "7"),
              ("D", "m"), ("A", "m"), ("Bb", "M"), ("E", "7")],
    "build": [("D", "m"), ("D", "m"), ("Bb", "M"), ("Bb", "M"),
              ("F", "M"), ("G", "M"), ("E", "7"), ("E", "7")],
    "outro": [("A", "m9"), ("F", "M7"), ("C", "add9"), ("G", "sus"),
              ("A", "m9"), ("F", "M7"), ("G", "sus"), ("A", "m9")],
}
PROG["final"] = PROG["chorus1"]

# melodies: (midi in A minor, start_beat_in_bar, dur_beats), listed per bar
VERSE_A = [
    [("A4", 0, 1), ("C5", 1, 1), ("E5", 2, 2)],
    [("D5", 0, 1.5), ("C5", 1.5, .5), ("A4", 2, 2)],
    [("G4", 0, 1), ("C5", 1, 1), ("E5", 2, 1), ("D5", 3, 1)],
    [("D5", 0, 3), ("B4", 3, 1)],
]
VERSE_B = [
    [("A4", 0, 1), ("C5", 1, 1), ("E5", 2, 1), ("A5", 3, 1)],
    [("C6", 0, 1.5), ("A5", 1.5, .5), ("F5", 2, 2)],
    [("E5", 0, 1), ("G5", 1, 1), ("E5", 2, 1), ("D5", 3, 1)],
    [("B4", 0, 2), ("D5", 2, 2)],
]
PRE_MEL = [
    [("D5", 0, 1.5), ("F5", 1.5, .5), ("A5", 2, 2)],
    [("C6", 0, 2), ("B5", 2, 1), ("A5", 3, 1)],
    [("A5", 0, 1.5), ("G5", 1.5, .5), ("F5", 2, 2)],
    [("G5", 0, 2), ("B5", 2, 2)],
    [("F5", 0, 1), ("A5", 1, 1), ("D6", 2, 2)],
    [("C6", 0, 1.5), ("B5", 1.5, .5), ("A5", 2, 2)],
    [("Bb5", 0, 1), ("D6", 1, 1), ("F6", 2, 2)],
    [("D6", 0, 3)],
]
CHORUS_A = [
    [("A5", 0, 1.5), ("C6", 1.5, .5), ("A5", 2, 1), ("F5", 3, 1)],
    [("G5", 0, 1), ("E5", 1, 1), ("G5", 2, 2)],
    [("B5", 0, 1.5), ("A5", 1.5, .5), ("G5", 2, 1), ("D5", 3, 1)],
    [("E5", 0, 1), ("A5", 1, 1), ("C6", 2, 2)],
    [("C6", 0, 1.5), ("A5", 1.5, .5), ("F5", 2, 1), ("A5", 3, 1)],
    [("G5", 0, 1.5), ("E5", 1.5, .5), ("G5", 2, 1), ("C6", 3, 1)],
    [("D6", 0, 2), ("B5", 2, 1), ("G5", 3, 1)],
    [("G#5", 0, 1.5), ("B5", 1.5, .5), ("E6", 2, 2)],
]
CHORUS_B = CHORUS_A[:4] + [
    [("C6", 0, 2), ("A5", 2, 1), ("C6", 3, 1)],
    [("D6", 0, 2), ("B5", 2, 1), ("D6", 3, 1)],
    [("E6", 0, 3), ("C6", 3, 1)],
    [("B5", 0, 1.5), ("G#5", 1.5, .5), ("E5", 2, 2)],
]
# bars 12..15 of chorus use F G Am E  (chorus1 prog), so melody above matches
CHORUS_MEL = CHORUS_A + CHORUS_B

BREAK_MEL = [
    [("A5", 0, 3), ("G5", 3, 1)],
    [("E5", 0, 1), ("A5", 1, 1), ("C6", 2, 2)],
    [("D6", 0, 2), ("C6", 2, 1), ("Bb5", 3, 1)],
    [("G#5", 0, 2), ("B5", 2, 2)],
    [("D6", 0, 2), ("C6", 2, 1), ("A5", 3, 1)],
    [("E6", 0, 2), ("C6", 2, 2)],
    [("F6", 0, 1.5), ("D6", 1.5, .5), ("Bb5", 2, 2)],
    [("B5", 0, 1), ("G#5", 1, 1), ("E5", 2, 2)],
]

# --------------------------------------------------------------- tracks
T = {}
T["harp"] = Trk("Harp", 47, 0, pan=38, vol=78)
T["music"] = Trk("Music Box", 11, 1, pan=62, vol=70)
T["ep"] = Trk("Electric Piano", 5, 2, pan=30, vol=80)
T["ep2"] = T["ep"]  # pulse arps share the electric piano track
T["piano"] = Trk("Grand Piano", 1, 3, pan=50, vol=92)
T["strings"] = Trk("Strings", 49, 4, pan=50, vol=82)
T["pad"] = Trk("Warm Pad", 90, 5, pan=50, vol=64)
T["bass"] = Trk("Synth Bass", 39, 6, pan=50, vol=100)
T["cello"] = Trk("Cello", 43, 7, pan=44, vol=88)
T["timp"] = Trk("Timpani", 48, 8, pan=50, vol=96)
T["drums"] = Trk("Drums", 1, 9, pan=50, vol=100)
T["flute"] = Trk("Flute", 74, 10, pan=56, vol=96)
T["lead"] = Trk("Saw Lead", 82, 11, pan=50, vol=92)
T["violin"] = Trk("Violin", 41, 12, pan=40, vol=74)
T["horn"] = Trk("French Horn", 61, 13, pan=60, vol=86)
T["brass"] = Trk("Synth Brass", 63, 14, pan=54, vol=70)
T["choir"] = Trk("Choir", 53, 15, pan=50, vol=74)

# ------------------------------------------------------------- compose
def section_chords(sec):
    start, nbars, shift = SECTIONS[sec]
    prog = PROG[sec]
    out = []
    prev = 64
    for i in range(nbars):
        r, q = prog[i % len(prog)]
        base, pcs = chord_pitches(r, q, shift)
        v = voicing(pcs, prev)
        prev = sum(v) / len(v)
        out.append((start + i, base, pcs, v))
    return out


def put_melody(trk, mel, start_bar, shift, vel, octave=0, gate=0.92, bar_offset=0):
    for i, bar in enumerate(mel):
        for nm, b, d in bar:
            trk.add(P(nm) + shift + octave, bar_beat(start_bar + i + bar_offset, b),
                    d * gate, vel)


def bass_note(base, octv=2):
    # root in E2..D#3 range
    p = base % 12 + 12 * (octv + 1)
    while p < 33:
        p += 12
    while p > 44:
        p -= 12
    return p


def arp(trk, bar, pcs, base, vel, steps=8, pattern=None, low=57, octave=0):
    r = base % 12 + 60
    while r > low + 10:
        r -= 12
    while r < low - 1:
        r += 12
    tones = [pcs[0], pcs[1], pcs[2], pcs[0] + 12]
    tones = [(t - pcs[0]) + r for t in tones]
    if len(pcs) > 3 and pcs[3] - pcs[0] < 12:
        tones[2] = (pcs[3] - pcs[0]) + r  # color tone replaces the fifth in the middle
        tones.insert(2, (pcs[2] - pcs[0]) + r)
        tones = tones[:4] if False else tones
    pat = pattern or [0, 1, 2, 3, 2, 1, 2, 3]
    unit = 4.0 / steps
    for i in range(steps):
        t = tones[pat[i % len(pat)] % len(tones)] + octave
        accent = 8 if i % (steps // 4) == 0 else 0
        trk.add(t, bar_beat(bar, i * unit), unit * 0.95, vel + accent)


# ----- drums
KICK, SIDE, SNARE, CLAP, HAT, OHAT, CRASH, RIDE, TAMB = 36, 37, 38, 39, 42, 46, 49, 51, 54
TOM_HI, TOM_MID, TOM_LO, TOM_FLO = 50, 48, 45, 41


def d16(bar, slot, pitch, vel, dur=0.2):
    T["drums"].add(pitch, bar_beat(bar, slot * 0.25), dur, vel)


def drums_verse(bar, light):
    for s in range(0, 16, 2):
        d16(bar, s, HAT, 52 if s % 4 else 66)
    if light:
        d16(bar, 4, SIDE, 70)
        d16(bar, 12, SIDE, 70)
        d16(bar, 0, KICK, 82)
        d16(bar, 10, KICK, 66)
    else:
        for s in (0, 7, 10):
            d16(bar, s, KICK, 98 if s == 0 else 82)
        d16(bar, 4, SNARE, 100)
        d16(bar, 12, SNARE, 104)
        d16(bar, 15, SNARE, 40)


def drums_chorus(bar, final=False, crash=False):
    for s in (0, 4, 8, 12):
        d16(bar, s, KICK, 112)
    if final:
        d16(bar, 7, KICK, 78)
        d16(bar, 15, KICK, 72)
    d16(bar, 4, SNARE, 112)
    d16(bar, 12, SNARE, 116)
    d16(bar, 4, CLAP, 80)
    d16(bar, 12, CLAP, 84)
    for s in range(16):
        base = 56 if s % 2 else 70
        if s % 4 == 2:
            d16(bar, s, OHAT, 78, 0.35)
        else:
            d16(bar, s, HAT, base)
    for s in range(0, 16, 2):
        d16(bar, s, TAMB, 52)
    if crash:
        d16(bar, 0, CRASH, 118, 2.0)


def fill(bar, kind="tom"):
    seq = [(8, SNARE, 90), (10, SNARE, 96), (12, TOM_HI, 104), (13, TOM_HI, 100),
           (14, TOM_MID, 108), (15, TOM_LO, 112)]
    if kind == "big":
        seq = [(8, SNARE, 96), (9, SNARE, 90), (10, TOM_HI, 104), (11, TOM_HI, 100),
               (12, TOM_MID, 108), (13, TOM_MID, 104), (14, TOM_LO, 114), (15, TOM_FLO, 118)]
    for s, p, v in seq:
        d16(bar, s, p, v, 0.3)


def snare_build(bar, density, v0, v1):
    # density: 8 (eighths) or 16 (sixteenths)
    step = 16 // density
    for s in range(0, 16, step):
        v = v0 + (v1 - v0) * s / 16.0
        d16(bar, s, SNARE, v, 0.15)


# ============ INTRO (bars 0-7) ============
for bar, base, pcs, v in section_chords("intro"):
    sb = bar
    # warm pad swell + strings enter bar 4
    for p in v:
        T["pad"].add(p, bar_beat(sb), 4.0, 38 + (sb * 3))
        if sb >= 4:
            T["strings"].add(p, bar_beat(sb), 3.95, 46 + (sb - 4) * 6)
    # harp arpeggio rising through the intro
    steps = 8 if sb < 4 else 16
    arp(T["harp"], sb, pcs, base, 52 + sb * 3, steps=steps, pattern=[0, 1, 2, 3, 2, 1, 2, 1] if steps == 8 else [0, 1, 2, 3, 2, 3, 1, 2])
    T["cello"].add(bass_note(base, 2), bar_beat(sb), 3.9, 58 + sb * 3) if sb >= 2 else None
    if sb >= 6:
        T["timp"].add(bass_note(base, 2) + 12, bar_beat(sb), 1.5, 66)
    if sb >= 4:
        for s in range(0, 16, 2):
            d16(sb, s, HAT, 28 + (sb - 4) * 6 + (10 if s % 4 == 0 else 0))
# foreshadow melody on music box (bars 4-7 : verse phrase A, octave up)
put_melody(T["music"], VERSE_A, 4, 12, 62)
# lone piano drop at the very first bar (low root + 5th)
T["piano"].add(P("A2"), 0, 4.0, 60)
T["piano"].add(P("E3"), 0.5, 3.5, 54)
T["piano"].add(P("A3"), 1.0, 3.0, 50)
# bar 7 swell fill
for s in range(8, 16):
    d16(7, s, SNARE, 40 + (s - 8) * 6, 0.1)
d16(7, 15, TOM_LO, 96, 0.3)

# ============ VERSE (bars 8-23) ============
for bar, base, pcs, v in section_chords("verse"):
    i = bar - 8
    d16_light = i < 4
    drums_verse(bar, d16_light)
    # bass: groove
    b = bass_note(base, 2)
    T["bass"].add(b, bar_beat(bar, 0), 1.4, 98)
    T["bass"].add(b, bar_beat(bar, 1.5), 0.45, 80)
    T["bass"].add(b + 12, bar_beat(bar, 2), 0.45, 76)
    T["bass"].add(b, bar_beat(bar, 2.5), 0.9, 90)
    T["bass"].add(b + 7, bar_beat(bar, 3.5), 0.45, 80)
    # electric piano arps (8ths)
    arp(T["ep"], bar, pcs, base, 54 + (6 if i >= 8 else 0), steps=8,
        pattern=[0, 2, 1, 3, 2, 1, 3, 2])
    # cello roots / strings in second half
    T["cello"].add(b + 12, bar_beat(bar), 3.9, 60)
    if i >= 8:
        for p in v:
            T["strings"].add(p, bar_beat(bar), 3.9, 64)
    else:
        for p in v[:3]:
            T["pad"].add(p, bar_beat(bar), 3.95, 46)
# verse melody: flute first 8 bars, EP+flute second 8
put_melody(T["flute"], VERSE_A, 8, 0, 82)
put_melody(T["flute"], VERSE_B, 12, 0, 86)
put_melody(T["flute"], VERSE_A, 16, 12, 78)
put_melody(T["flute"], VERSE_B, 20, 12, 82)
put_melody(T["violin"], VERSE_A, 16, 0, 70)
put_melody(T["violin"], VERSE_B[:3] + [[("B4", 0, 2), ("E5", 2, 2)]], 20, 0, 74)
# a few light glock sparkles on verse bar 7 of each phrase
for bar in (11, 15, 19, 23):
    for k, nm in enumerate(["E6", "G6", "A6", "C7"]):
        T["music"].add(P(nm), bar_beat(bar, 2.0 + k * 0.5), 0.5, 50)
# closing fill
fill(23)

# ============ PRE-CHORUS (bars 24-31) ============
for bar, base, pcs, v in section_chords("pre"):
    i = bar - 24
    b = bass_note(base, 2)
    for k in range(8):
        T["bass"].add(b if k % 2 == 0 else b + 12, bar_beat(bar, k * 0.5), 0.45, 88 + k)
    for p in v:
        T["strings"].add(p, bar_beat(bar), 3.9, 70 + i * 3)
        T["pad"].add(p, bar_beat(bar), 3.9, 50)
    arp(T["ep"], bar, pcs, base, 64, steps=16, pattern=[0, 1, 2, 3, 2, 3, 1, 2])
    # drums escalate
    for s in range(0, 16, 2):
        d16(bar, s, HAT, 60 + i * 2)
    for s in (0, 4, 8, 12):
        d16(bar, s, KICK, 100)
    if i < 4:
        d16(bar, 4, SNARE, 96)
        d16(bar, 12, SNARE, 100)
    elif i < 6:
        snare_build(bar, 8, 70, 100)
    elif i == 6:
        snare_build(bar, 16, 70, 110)
    else:
        snare_build(bar, 16, 90, 127)
    if i >= 4:
        T["timp"].add(base % 12 + 36 if base % 12 + 36 < 50 else base % 12 + 24, bar_beat(bar), 3.0, 70 + i * 4)
        T["timp"].add(base % 12 + 36 if base % 12 + 36 < 50 else base % 12 + 24, bar_beat(bar, 2), 1.5, 62 + i * 4)
put_melody(T["flute"], PRE_MEL, 24, 0, 90)
put_melody(T["violin"], PRE_MEL, 24, -12, 66)
# choir enters on last 2 bars
for bar, base, pcs, v in section_chords("pre")[6:]:
    for p in v:
        T["choir"].add(p + 0, bar_beat(bar), 3.9, 54)
# crash into chorus on the beat 1 (handled in chorus)

# ============ CHORUS 1 (bars 32-47) ============
def chorus(sec, final=False):
    start, nbars, shift = SECTIONS[sec]
    for bar, base, pcs, v in section_chords(sec):
        i = bar - start
        b = bass_note(base, 2)
        # driving bass 8ths
        offs = [0, 0, 12, 0, 0, 12, 0, 7] if not final else [0, 12, 0, 12, 0, 12, 7, 12]
        for k, o in enumerate(offs):
            T["bass"].add(b + o, bar_beat(bar, k * 0.5), 0.46, 104 if k == 0 else 84 + (k % 2) * 8)
        # strings + pad + horn
        for p in v:
            T["strings"].add(p, bar_beat(bar), 3.95, 84 if final else 76)
            T["choir"].add(p + 12 if final else p, bar_beat(bar), 3.9, 68 if final else 52)
        for p in v[:2]:
            T["pad"].add(p - 12, bar_beat(bar), 3.95, 56)
        T["horn"].add(b + 24, bar_beat(bar), 3.85, 78 if final else 64)
        T["cello"].add(b + 12, bar_beat(bar), 3.9, 78)
        # 16th arp (pulse)
        arp(T["ep2"], bar, pcs, base, 50 if not final else 58, steps=16,
            pattern=[0, 1, 2, 3, 2, 1, 2, 3], octave=12)
        # piano off-beat chord stabs (8th syncopation)
        for s in (0, 3, 6):  # in 8th units *0.5 => beats 0, 1.5, 3
            for p in [x for x in v if x >= 58][:3]:
                T["piano"].add(p, bar_beat(bar, s * 0.5), 0.7, 66 if s == 0 else 56)
        # drums
        drums_chorus(bar, final, crash=(i % 8 == 0) or (final and i % 4 == 0))
        if i % 8 == 7:
            fill(bar, "big" if (i == 15) else "tom")
        # timpani doubling kick on bar downbeat
        if final or i % 4 == 0:
            T["timp"].add(b if b < 45 else b - 12, bar_beat(bar), 1.0, 90)
        if final:
            # brass stabs on 1 and the & of 2
            for p in v[:3]:
                T["brass"].add(p, bar_beat(bar, 0), 0.9, 76)
                T["brass"].add(p, bar_beat(bar, 1.5), 0.45, 66)
    shift_ = shift
    # lead + doublings
    put_melody(T["lead"], CHORUS_MEL, start, shift_, 104 if final else 94, octave=0)
    put_melody(T["violin"], CHORUS_MEL, start, shift_, 78 if final else 62, octave=12)
    if final:
        put_melody(T["horn"], CHORUS_MEL, start, shift_, 84, octave=-12)
        put_melody(T["flute"], CHORUS_MEL, start, shift_, 80, octave=12)
    else:
        put_melody(T["flute"], CHORUS_MEL[:8], start, shift_, 70, octave=0)


chorus("chorus1")

# ============ BREAKDOWN (bars 48-55) ============
for bar, base, pcs, v in section_chords("break"):
    i = bar - 48
    b = bass_note(base, 2)
    T["cello"].add(b + 12, bar_beat(bar), 3.9, 66 + (i % 4) * 3)
    T["cello"].add(b + 19, bar_beat(bar, 2.0), 1.9, 52)
    for p in v:
        T["strings"].add(p, bar_beat(bar), 3.95, 40 + (i // 4) * 10)
        T["pad"].add(p, bar_beat(bar), 3.95, 40)
    # piano broken chords 8ths
    arp(T["piano"], bar, pcs, base, 56 + (i // 4) * 6, steps=8,
        pattern=[0, 2, 1, 3, 1, 2, 1, 3], low=55)
    if i == 0:
        T["drums"].add(CRASH, bar_beat(bar), 3.0, 60)
    if i >= 4:
        T["timp"].add(b if b < 45 else b - 12, bar_beat(bar), 1.5, 56 + (i - 4) * 6)
        for s in (0, 8):
            d16(bar, s, SIDE, 56, 0.1)
    if i >= 6:
        for s in range(0, 16, 2):
            d16(bar, s, HAT, 34 + (i - 6) * 8)
# breakdown melody: music box 4 bars? -> glock + piano melody + violin
put_melody(T["music"], BREAK_MEL[:4], 48, 0, 64, octave=0)
put_melody(T["music"], BREAK_MEL[4:], 52, 0, 70, octave=0, bar_offset=0)
put_melody(T["piano"], BREAK_MEL, 48, -12, 74)
put_melody(T["violin"], BREAK_MEL[4:], 52, -12, 72)

# ============ BUILD (bars 56-63) ============
for bar, base, pcs, v in section_chords("build"):
    i = bar - 56
    b = bass_note(base, 2)
    for p in v:
        T["strings"].add(p, bar_beat(bar), 3.95, 56 + i * 7)
        T["choir"].add(p, bar_beat(bar), 3.95, 40 + i * 6)
        T["brass"].add(p, bar_beat(bar), 3.9, 40 + i * 5)
    steps = 8 if i < 4 else 16
    for k in range(steps):
        unit = 4.0 / steps
        T["bass"].add(b if k % 2 == 0 else b + 12, bar_beat(bar, k * unit), unit * 0.9, 74 + i * 4)
    arp(T["ep"], bar, pcs, base, 60 + i * 3, steps=16, pattern=[0, 1, 2, 3, 2, 3, 1, 2])
    # drums: four-on-floor, snare roll rising in density
    for s in (0, 4, 8, 12):
        d16(bar, s, KICK, 96 + i * 2)
    for s in range(0, 16, 2):
        d16(bar, s, HAT, 66)
    if i < 2:
        d16(bar, 4, SNARE, 100)
        d16(bar, 12, SNARE, 104)
    elif i < 4:
        snare_build(bar, 8, 70, 100)
    elif i < 7:
        snare_build(bar, 16, 70 + (i - 4) * 10, 100 + (i - 4) * 8)
    if i in (0, 4):
        d16(bar, 0, CRASH, 100, 2.0)
    T["timp"].add(b if b < 45 else b - 12, bar_beat(bar), 3.0, 72 + i * 4)
    if i >= 4:
        T["timp"].add(b if b < 45 else b - 12, bar_beat(bar, 2), 1.5, 70 + i * 4)
# build melody: soaring violin/flute line
BUILD_MEL = [
    [("D5", 0, 2), ("F5", 2, 2)],
    [("A5", 0, 4)],
    [("D5", 0, 2), ("F5", 2, 2)],
    [("Bb5", 0, 4)],
    [("C6", 0, 1.5), ("A5", 1.5, .5), ("F5", 2, 2)],
    [("D6", 0, 1.5), ("B5", 1.5, .5), ("G5", 2, 2)],
    [("E6", 0, 1), ("B5", 1, 1), ("G#5", 2, 1), ("B5", 3, 1)],
    [("E6", 0, 2)],
]
put_melody(T["violin"], BUILD_MEL, 56, 0, 80)
put_melody(T["flute"], BUILD_MEL, 56, 12, 70)
# bar 63: dramatic silence on beat 4: clean stop. Cut last snare roll 16ths after slot 13
T["drums"].ev = [e for e in T["drums"].ev
                 if not (bar_beat(63, 3.5) <= e[0] < bar_beat(64, 0))]
d16(63, 12, SNARE, 118, 0.15)
d16(63, 13, SNARE, 122, 0.15)
d16(63, 14, TOM_LO, 120, 0.3)
# last beat of bar 63: everything stops except a reversed-style swell
T["strings"].ev = [e for e in T["strings"].ev
                   if not (e[0] < bar_beat(64) and e[0] + e[2] > bar_beat(63, 3.5) and e[0] >= bar_beat(63))]
for p in section_chords("build")[-1][3]:
    T["strings"].add(p, bar_beat(63), 3.35, 112)

# ============ FINAL CHORUS (bars 64-79, key +2) ============
chorus("final", final=True)
# extra: tambourine/ride lift and a counter-melody on the high strings in bars 72-79
for bar in range(72, 80):
    for s in range(0, 16, 2):
        d16(bar, s, RIDE, 60, 0.3)

# ============ OUTRO (bars 80-87, key +2) ============
for bar, base, pcs, v in section_chords("outro"):
    i = bar - 80
    for p in v:
        T["pad"].add(p, bar_beat(bar), 3.95, 50 - i * 3)
        T["strings"].add(p, bar_beat(bar), 3.95, max(24, 62 - i * 5))
        if i <= 5:
            T["choir"].add(p + 12, bar_beat(bar), 3.9, max(22, 56 - i * 6))
    arp(T["harp"], bar, pcs, base, max(28, 66 - i * 5), steps=8 if i < 4 else 4,
        pattern=[0, 1, 2, 3, 2, 1, 2, 1])
    T["cello"].add(bass_note(base, 2) + 12, bar_beat(bar), 3.9, max(30, 66 - i * 4))
    if i < 4:
        for s in range(0, 16, 4):
            d16(bar, s, HAT, 44 - i * 6)
        if i == 0:
            d16(bar, 0, CRASH, 100, 3.5)
            d16(bar, 0, KICK, 96)
# music-box returns with verse phrase A (one octave up, key +2), then B ending
put_melody(T["music"], VERSE_A, 80, 2, 62, octave=12)
put_melody(T["music"], VERSE_B[:2] + [[("E5", 0, 1), ("F#5", 1, 1), ("B5" if False else "D6", 2, 2)]], 84, 2, 56, octave=0)
put_melody(T["flute"], VERSE_A, 80, 2, 60, octave=12)
# final cadence: Bm add9 held across bar 87 with a last harp glissando
final_pcs = [P("B2"), P("F#3"), P("B3"), P("D4"), P("F#4"), P("C#5"), P("B5")]
for k, p in enumerate(final_pcs):
    T["harp"].add(p, bar_beat(87, k * 0.18), 3.6 - k * 0.18, 60 - k * 2)
T["strings"].ev = [e for e in T["strings"].ev if e[0] < bar_beat(87)]
for p in [P("B2"), P("F#3"), P("B3"), P("D4"), P("F#4")]:
    T["strings"].add(p, bar_beat(87), 3.9, 28)
    T["pad"].add(p, bar_beat(87), 3.9, 30)
for p in [P("B1"), P("B2")]:
    T["cello"].add(p, bar_beat(87), 3.9, 40)
T["music"].add(P("F#6"), bar_beat(87, 1.0), 3.0, 40)
T["music"].add(P("B6"), bar_beat(87, 2.0), 2.0, 34)

# --------------------------------------------------------------- export
order = ["harp", "music", "ep", "piano", "strings", "pad", "bass", "cello",
         "flute", "lead", "violin", "horn", "brass", "choir", "timp", "drums"]
order = [k for k in order if T[k].ev]
chords = [T[k].chord() for k in order]
instruments = [T[k].gm for k in order]
channels = [T[k].channel for k in order]
names = [T[k].name for k in order]
pans = [[mp.pan(T[k].pan)] for k in order]
vols = [[mp.volume(T[k].vol)] for k in order]

song = mp.piece(chords, instruments=instruments, bpm=BPM,
                start_times=[0] * len(chords), track_names=names,
                channels=channels, name="Ember Tide", pan=pans, volume=vols)
out = os.path.join(HERE, "ember_tide.mid")
mp.write(song, bpm=BPM, name=out)
print("wrote", out, "tracks:", len(chords))
print("expected length (s): %.1f" % (TOTAL_BARS * 4 * 60.0 / BPM))
