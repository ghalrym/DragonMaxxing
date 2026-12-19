"""Ember Over Glass — a cinematic synthwave piece composed with musicpy.

Structure (104 BPM, 4/4, 90 bars):
  Intro (8) -> Verse (16) -> Pre-chorus (8) -> Chorus (16) -> Breakdown (8)
  -> Bridge (8) -> Final chorus, up a whole step to E minor (16) -> Outro (8) -> Final chord (2)
"""
import os
import random

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import musicpy as mp
import mido_fix as mido

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
MID_PATH = os.path.join(OUT_DIR, "ember_over_glass.mid")
BPM = 104
random.seed(1729)

# ---------------------------------------------------------------- harmony
SECTIONS = []  # (name, start_bar, chords, transpose)


def section(name, start, chords, tr=0):
    SECTIONS.append((name, start, chords, tr))


section("intro", 0, ["Dm", "Bb", "F", "C"] * 2)
section("verse", 8, ["Dm", "Bb", "F", "C"] * 4)
section("pre", 24, ["Gm", "Bb", "F", "C", "Gm", "Bb", "Asus4", "A"])
section("chorus", 32, ["Bb", "F", "C", "Dm", "Bb", "F", "C", "A", "Bb", "F", "C", "Dm", "Bb", "F", "C", "Dm"])
section("breakdown", 48, ["Dm", "Bbmaj7", "Gm7", "A", "Dm", "Bbmaj7", "Gm7", "A"])
section("bridge", 56, ["Gm", "Eb", "Bb", "F", "Gm", "Eb", "C", "D"])
section("final", 64, ["C", "G", "D", "Em", "C", "G", "D", "B", "C", "G", "D", "Em", "C", "G", "D", "Em"])
section("outro", 80, ["Em", "C", "G", "D", "Em", "C", "Bsus4", "B"])
section("end", 88, ["Em", "Em"])

BAR = 4  # beats per bar


def chord_pcs(name):
    """Pitch classes from musicpy's chord engine, root first."""
    return [n.degree % 12 for n in mp.C(name, 4)]


def bass_root(name):
    return 36 + chord_pcs(name)[0]


_prev_voicing = [62, 65, 69]


def voice_lead(name, lo=53, hi=76):
    """Pick the close-position voicing nearest the previous one (smooth pad movement)."""
    global _prev_voicing
    pcs = chord_pcs(name)
    best, best_cost = None, 1e9
    for rot in range(len(pcs)):
        order = pcs[rot:] + pcs[:rot]
        for base in range(lo, lo + 12):
            if base % 12 != order[0]:
                continue
            v = [base]
            for pc in order[1:]:
                p = v[-1] + 1
                while p % 12 != pc:
                    p += 1
                v.append(p)
            if v[-1] > hi:
                continue
            centre = sum(v) / len(v)
            pc_ = sum(_prev_voicing) / len(_prev_voicing)
            cost = abs(centre - pc_) + 0.3 * abs(v[-1] - _prev_voicing[-1])
            if cost < best_cost:
                best, best_cost = v, cost
    _prev_voicing = best
    return best


TIMELINE = []  # (bar, chordname, section, bar_in_section, voicing)
for name, start, chords, _ in SECTIONS:
    for i, c in enumerate(chords):
        TIMELINE.append((start + i, c, name, i, voice_lead(c)))
TOTAL_BARS = TIMELINE[-1][0] + 1

# ---------------------------------------------------------------- event store
TRACKS = {}


def add(track, beat, pitch, dur, vel):
    vel = max(1, min(127, int(vel + random.randint(-5, 5))))
    TRACKS.setdefault(track, []).append((beat, int(pitch), dur, vel))


def parse_melody(s):
    out = []
    for tok in s.split():
        n, d = tok.split(":")
        out.append((None if n == "r" else mp.to_note(n).degree, float(d)))
    return out


def place_melody(track, bar, text, vel, tr=0, legato=0.95, octave_double=None):
    beat = bar * BAR
    for p, d in parse_melody(text):
        if p is not None:
            accent = 8 if beat % 1 == 0 else 0
            add(track, beat, p + tr, d * legato, vel + accent)
            if octave_double is not None:
                add(track, beat, p + tr + octave_double, d * legato, vel - 22)
        beat += d
    return beat


# ---------------------------------------------------------------- melodies
VERSE_A = ("A4:1 D5:.5 E5:.5 F5:1 E5:1 | D5:2 r:1 F4:.5 A4:.5 | C5:1 A4:.5 C5:.5 F5:1 E5:.5 D5:.5 | E5:2 r:1 C5:.5 D5:.5 |"
           " F5:1 E5:.5 D5:.5 A4:1 D5:1 | F5:1.5 G5:.5 F5:1 D5:1 | C5:1 D5:.5 C5:.5 A4:1 F4:1 | G4:3 r:1")
VERSE_B = VERSE_A.rsplit("|", 1)[0] + "| G4:1 A4:.5 C5:.5 E5:2"
PRE = ("D5:1 D5:.5 D5:.5 Bb4:1 D5:1 | F5:2 D5:2 | C5:1 C5:.5 C5:.5 A4:1 C5:1 | E5:2 G5:2 |"
       " Bb5:1 A5:.5 G5:.5 F5:1 D5:1 | F5:2 G5:1 F5:1 | E5:2 D5:2 | C#5:1.5 D5:.5 E5:2")
CHORUS_A = ("F5:1.5 E5:.5 D5:1 D5:.5 F5:.5 | C5:2 r:.5 A4:.5 C5:.5 F5:.5 | G5:1.5 F5:.5 E5:1 C5:1 | D5:3 A4:.5 C5:.5 |"
            " D5:1.5 F5:.5 Bb5:1.5 A5:.5 | A5:1 G5:.5 F5:.5 C5:2 | E5:1 F5:.5 G5:.5 E5:1 C5:1 | C#5:2 E5:1 A5:1")
CHORUS_B = ("F5:1.5 E5:.5 D5:1 D5:.5 F5:.5 | C5:2 r:.5 A4:.5 C5:.5 F5:.5 | G5:1.5 F5:.5 E5:1 C5:1 | D5:3 A4:.5 C5:.5 |"
            " F5:1.5 A5:.5 D6:1.5 C6:.5 | C6:1 Bb5:.5 A5:.5 F5:2 | E5:1 F5:.5 G5:.5 A5:1 E5:1 | D5:4")
BREAKDOWN = ("D5:1 F5:1 A5:1.5 G5:.5 | F5:2 D5:1 C5:.5 D5:.5 | Bb4:1 D5:1 G5:1.5 F5:.5 | E5:3 C#5:1 |"
             " D5:1 F5:1 A5:1 D6:1 | C6:1.5 A5:.5 F5:2 | G5:1 F5:.5 E5:.5 D5:1 Bb4:1 | C#5:2 E5:1 A4:1")
BRIDGE = ("G5:2 A5:1 Bb5:1 | G5:3 Eb5:1 | F5:2 D5:1 F5:1 | A5:2 C6:2 |"
          " Bb5:2 A5:1 G5:1 | G5:2 Bb5:2 | C6:3 G5:1 | F#5:2 A5:1 D6:1")
MOTIF = ("F5:.75 A5:.75 D6:1 E6:.5 D6:1 | D6:1.5 C6:.5 Bb5:1 F5:1 | A5:.75 C6:.75 F6:1 E6:.5 C6:1 | E6:1.5 D6:.5 C6:1 G5:1 |"
         " F5:.75 A5:.75 D6:1 E6:.5 D6:1 | D6:1.5 C6:.5 Bb5:1 F5:1 | A5:.75 C6:.75 F6:1 E6:.5 C6:1 | E6:1.5 D6:.5 C6:1 G5:1")


def clean(s):
    return s.replace("|", " ")


# Lead lines
place_melody("lead_sq", 8, clean(VERSE_A), 82)
place_melody("lead_sq", 16, clean(VERSE_B), 88)
place_melody("lead_sq", 24, clean(PRE), 92)
place_melody("lead_saw", 32, clean(CHORUS_A), 100, octave_double=-12)
place_melody("lead_saw", 40, clean(CHORUS_B), 104, octave_double=-12)
place_melody("piano", 48, clean(BREAKDOWN), 84, legato=1.0)
place_melody("lead_saw", 56, clean(BRIDGE), 96, octave_double=-12)
place_melody("brass", 56, clean(BRIDGE), 70, tr=-12)
place_melody("lead_saw", 64, clean(CHORUS_A), 108, tr=2, octave_double=-12)
place_melody("lead_saw", 72, clean(CHORUS_B), 112, tr=2, octave_double=-12)
place_melody("strings_hi", 64, clean(CHORUS_A), 72, tr=2 + 12)
place_melody("strings_hi", 72, clean(CHORUS_B), 76, tr=2 + 12)
place_melody("celesta", 0, clean(MOTIF), 78)
place_melody("celesta", 80, clean(MOTIF), 74, tr=2)
place_melody("celesta", 88, "G6:4", 70)
place_melody("celesta", 88, "B6:4", 60)

# ---------------------------------------------------------------- accompaniment
for bar, ch, sec, i, v in TIMELINE:
    b0 = bar * BAR
    root = bass_root(ch)
    last_bar = bar == TOTAL_BARS - 1

    # Pad: everywhere, dynamics follow the song's arc
    pad_vel = {"intro": 52 + i * 3, "verse": 58, "pre": 64, "chorus": 70, "breakdown": 60,
               "bridge": 70, "final": 76, "outro": 62, "end": 66}[sec]
    for p in v:
        add("pad", b0, p, 4, pad_vel)
    if sec != "end" or i == 0:
        add("pad", b0, root + 12, 4, pad_vel - 10)

    # Arpeggiator: 16ths across voicing + octave
    if (sec == "intro" and i >= 4) or sec in ("verse", "pre", "chorus", "bridge", "final") or (sec == "outro" and i < 4):
        tones = [p + 12 for p in v] + [v[0] + 24]
        pattern = [0, 1, 2, 3, 2, 1, 3, 2] * 2
        base_vel = {"intro": 34 + (i - 4) * 6, "verse": 50, "pre": 56, "chorus": 62, "bridge": 58, "final": 66, "outro": 46}[sec]
        for s in range(16):
            idx = pattern[s] % len(tones)
            add("arp", b0 + s * 0.25, tones[idx], 0.22, base_vel + (12 if s % 4 == 0 else 0))

    # Bass
    if sec == "verse" and i < 8:
        add("bass", b0, root, 1.9, 92)
        add("bass", b0 + 2, root, 1.4, 82)
        add("bass", b0 + 3.5, root + 12 if i % 4 == 3 else root, 0.45, 78)
    elif sec in ("verse", "pre"):
        for e in range(8):
            add("bass", b0 + e * 0.5, root, 0.42, 96 if e % 2 == 0 else 80)
    elif sec in ("chorus", "final"):
        for e in range(8):
            p = root if e % 2 == 0 else root + 12
            add("bass", b0 + e * 0.5, p, 0.42, 104 if e % 2 == 0 else 86)
    elif sec in ("breakdown", "outro"):
        add("bass", b0, root, 3.9, 84)
    elif sec == "bridge":
        for q in range(4):
            add("bass", b0 + q, root, 0.9, 100 if q == 0 else 86)
    elif sec == "end" and i == 0:
        add("bass", b0, root, 8, 100)
        add("bass", b0, root - 12, 8, 80)

    # Strings: sustained harmony from the chorus onward
    if sec in ("chorus", "breakdown", "bridge", "final", "pre") or (sec == "end" and i == 0):
        sv = {"pre": 50 + i * 4, "chorus": 70, "breakdown": 62, "bridge": 76, "final": 80, "end": 80}[sec]
        dur = 8 if sec == "end" else 4
        for p in v:
            add("strings", b0, p - 12, dur, sv)
        add("strings", b0, root + 12, dur, sv)

    # Choir in the final chorus and ending
    if sec in ("final", "outro") or (sec == "end" and i == 0):
        dur = 8 if sec == "end" else 4
        for p in v:
            add("choir", b0, p, dur, 64 if sec != "outro" else 52)

    # Breakdown piano left hand
    if sec == "breakdown":
        lh = [root + 12, v[0] - 12 + 12, v[1], v[2]]
        lh = [root + 12, root + 19, root + 24, v[1]]
        for e, p in enumerate(lh * 2):
            add("piano", b0 + e * 0.5, p, 0.9, 58 if e % 4 == 0 else 48)

    # Brass stabs in the final chorus
    if sec == "final":
        for off, d in ((0, 0.9), (1.5, 0.4), (2.5, 1.2)):
            for p in v:
                add("brass", b0 + off, p, d, 72)

    # Timpani
    if sec == "bridge":
        add("timpani", b0, root, 2, 96)
        if i == 7:
            for s in range(16):
                add("timpani", b0 + s * 0.25, root, 0.25, 60 + s * 4)
    if sec == "end" and i == 0:
        add("timpani", b0, root, 4, 110)

# ---------------------------------------------------------------- drums (GM ch.10)
KICK, SNARE, CLAP, HAT, OHAT, CRASH, RIDE = 36, 38, 39, 42, 46, 49, 51
TOM_L, TOM_M, TOM_H, FLOOR = 45, 47, 50, 41


def fill(b0, strength=1.0):
    toms = [TOM_H, TOM_H, TOM_M, TOM_M, TOM_L, TOM_L, FLOOR, FLOOR]
    for s, t in enumerate(toms):
        add("drums", b0 + 2 + s * 0.25, t, 0.25, int((80 + s * 5) * strength))


for bar, ch, sec, i, v in TIMELINE:
    b0 = bar * BAR
    if sec == "intro" and i >= 4:
        for e in range(8):
            add("drums", b0 + e * 0.5, HAT, 0.25, 30 + (i - 4) * 8 + (8 if e % 2 else 0))
        if i == 7:
            for s in range(8):
                add("drums", b0 + 2 + s * 0.25, SNARE, 0.25, 40 + s * 7)
    elif sec == "verse":
        add("drums", b0, KICK, 0.5, 100)
        add("drums", b0 + 1.5, KICK, 0.5, 78)
        add("drums", b0 + 2.5, KICK, 0.5, 90)
        add("drums", b0 + 1, SNARE, 0.5, 86)
        add("drums", b0 + 3, SNARE, 0.5, 90)
        for e in range(8):
            add("drums", b0 + e * 0.5, HAT, 0.25, 62 if e % 2 == 0 else 46)
        if i == 0:
            add("drums", b0, CRASH, 2, 92)
        if i in (7, 15):
            fill(b0, 0.9 if i == 7 else 1.0)
        elif i >= 8 and i % 4 == 3:
            add("drums", b0 + 3.75, SNARE, 0.25, 60)
    elif sec == "pre":
        for q in range(4):
            add("drums", b0 + q, KICK, 0.5, 102)
            add("drums", b0 + q + 0.5, OHAT if i < 6 else HAT, 0.25, 60)
        if i < 6:
            add("drums", b0 + 1, SNARE, 0.5, 92)
            add("drums", b0 + 3, SNARE, 0.5, 96)
        else:
            step = 0.5 if i == 6 else 0.25
            n = int(4 / step)
            for s in range(n):
                base = 60 if i == 6 else 76
                add("drums", b0 + s * step, SNARE, step, base + s * (2 if i == 6 else 3))
        if i == 0:
            add("drums", b0, CRASH, 2, 90)
    elif sec in ("chorus", "final"):
        boost = 6 if sec == "final" else 0
        for q in range(4):
            add("drums", b0 + q, KICK, 0.5, 110 + boost)
            add("drums", b0 + q + 0.5, OHAT, 0.25, 68 + boost)
        add("drums", b0 + 1, SNARE, 0.5, 104 + boost)
        add("drums", b0 + 1, CLAP, 0.5, 86 + boost)
        add("drums", b0 + 3, SNARE, 0.5, 108 + boost)
        add("drums", b0 + 3, CLAP, 0.5, 90 + boost)
        for s in range(16):
            if s % 2 == 1:
                add("drums", b0 + s * 0.25, HAT, 0.2, 40 + (s % 4) * 4)
        if i % 4 == 0:
            add("drums", b0, CRASH, 3, 104 + boost)
        if i in (7, 15):
            fill(b0, 1.1)
        if sec == "final" and i % 2 == 1:
            add("drums", b0 + 3.75, KICK, 0.25, 84)
    elif sec == "breakdown" and i >= 4:
        for q in range(4):
            add("drums", b0 + q, RIDE, 1, 54 + (i - 4) * 4)
        add("drums", b0, KICK, 0.5, 74)
        add("drums", b0 + 2.5, KICK, 0.5, 64)
        if i == 7:
            for s in range(8):
                add("drums", b0 + 2 + s * 0.25, FLOOR, 0.25, 60 + s * 6)
    elif sec == "bridge":
        add("drums", b0, KICK, 0.5, 108)
        add("drums", b0 + 2, KICK, 0.5, 100)
        for e, t in enumerate([FLOOR, TOM_L, FLOOR, TOM_L, FLOOR, TOM_M, FLOOR, TOM_L]):
            add("drums", b0 + e * 0.5, t, 0.4, 70 + (12 if e % 2 == 0 else 0))
        add("drums", b0 + 3, SNARE, 0.5, 94)
        if i == 0 or i == 4:
            add("drums", b0, CRASH, 3, 98)
        if i == 7:
            for s in range(16):
                add("drums", b0 + s * 0.25, SNARE, 0.25, 64 + s * 3)
    elif sec == "outro":
        if i < 4:
            add("drums", b0, KICK, 0.5, 92)
            add("drums", b0 + 2, SNARE, 0.5, 82)
            for q in range(4):
                add("drums", b0 + q, HAT, 0.3, 54)
            if i == 0:
                add("drums", b0, CRASH, 3, 96)
        else:
            for q in range(4):
                add("drums", b0 + q, RIDE, 1, 50 - (i - 4) * 5)
    elif sec == "end" and i == 0:
        add("drums", b0, CRASH, 6, 108)
        add("drums", b0, KICK, 1, 112)

# ---------------------------------------------------------------- build musicpy piece
# name: (GM program 1-based, channel, volume CC7, pan CC10, reverb CC91)
LAYOUT = {
    "pad":        (90, 0, 82, 64, 90),   # Warm Pad
    "arp":        (82, 1, 70, 40, 70),   # Saw Lead used as arpeggiator
    "bass":       (39, 2, 104, 64, 20),  # Synth Bass 1
    "lead_sq":    (81, 3, 96, 70, 80),   # Square Lead
    "lead_saw":   (82, 4, 100, 62, 85),  # Saw Lead
    "strings":    (49, 5, 86, 84, 100),  # String Ensemble 1
    "strings_hi": (49, 12, 80, 44, 100),
    "piano":      (1, 6, 96, 60, 90),    # Grand Piano
    "celesta":    (9, 7, 88, 90, 110),   # Celesta
    "choir":      (53, 8, 80, 52, 110),  # Choir Aahs
    "drums":      (1, 9, 104, 64, 50),
    "brass":      (62, 10, 78, 76, 80),  # Brass Section
    "timpani":    (48, 11, 98, 58, 90),  # Timpani
}

tracks, insts, starts, chans, names = [], [], [], [], []
for name, (prog, chan, *_rest) in LAYOUT.items():
    ev = sorted(TRACKS[name], key=lambda e: (e[0], e[1]))
    notes, durs, ivs = [], [], []
    for k, (beat, pitch, dur, vel) in enumerate(ev):
        notes.append(mp.degree_to_note(pitch, duration=dur / 4, volume=vel))
        durs.append(dur / 4)
        nxt = ev[k + 1][0] if k + 1 < len(ev) else beat + dur
        ivs.append((nxt - beat) / 4)
    tracks.append(mp.chord(notes, duration=durs, interval=ivs))
    insts.append(prog)
    starts.append(ev[0][0] / 4)
    chans.append(chan)
    names.append(name)

song = mp.piece(tracks=tracks, instruments=insts, bpm=BPM, start_times=starts,
                track_names=names, channels=chans, name="Ember Over Glass")
mp.write(song, bpm=BPM, name=MID_PATH)

# ---------------------------------------------------------------- mix: per-channel CCs
mid = mido.MidiFile(MID_PATH)
layout_by_chan = {v[1]: v for v in LAYOUT.values()}
for tr in mid.tracks:
    chan = next((m.channel for m in tr if m.type == "note_on"), None)
    if chan is None:
        continue
    _, _, vol, pan, rev = layout_by_chan[chan]
    ccs = [mido.Message("control_change", channel=chan, control=c, value=val, time=0)
           for c, val in ((7, vol), (10, pan), (91, rev), (93, 30 if chan in (0, 1, 4) else 0))]
    insert_at = next(i for i, m in enumerate(tr) if not m.is_meta and m.type in ("note_on", "program_change"))
    if tr[insert_at].type == "program_change":
        insert_at += 1
    first_delta = tr[insert_at].time
    ccs[0].time = first_delta
    tr[insert_at].time = 0
    for j, m in enumerate(ccs):
        tr.insert(insert_at + j, m)
mid.save(MID_PATH)
print(f"wrote {MID_PATH}: {TOTAL_BARS} bars @ {BPM} BPM = {TOTAL_BARS * 4 * 60 / BPM:.1f}s")
