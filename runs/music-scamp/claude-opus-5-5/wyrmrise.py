"""
WYRMRISE — a ~25-second orchestral trailer miniature composed in SCAMP.

Form (beats):
   0– 8  Awakening: string pad crescendo, shimmering harp, a microtonal solo
         violin (live vibrato + glissando) and a timpani roll.
   8–16  Theme I: horns state the dragon motif over a 16th-note cello ostinato.
  16–24  Theme II: trumpets + horns in octaves, choir, taiko-like toms, and a
         growling quarter-tone trombone wobble on the dominant.
  24–32  Ascent: accelerando 96 -> 116 bpm, brass crescendo, cymbal swell,
         snare build, harmonic-minor harp sweep, a 17-semitone trombone rip
         and a 13-semitone violin glissando that launch into...
  32–36  Triumph: D major (Picardy) arrival with a ritardando to 84 bpm,
         a breath of silence, then a final tutti stinger.
"""
import math

from scamp import Session, Envelope, Moment, wait
from render_scamp import render_performance

OUT = "/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/claude-opus-5-5"
NAME = "wyrmrise"

# ----------------------------------------------------------------- helpers
_STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def n(name):
    """'C#4' -> 61, 'Bb1' -> 34"""
    i, acc = 1, 0
    while name[i] in "#b":
        acc += 1 if name[i] == "#" else -1
        i += 1
    return 12 * (int(name[i:]) + 1) + _STEPS[name[0]] + acc


def ch(*names):
    return [n(x) for x in names]


def env(levels, durs, shapes=None):
    return Envelope.from_levels_and_durations(levels, durs, curve_shapes=shapes)


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def pitch_curve(length, base_fn, depth_fn, rate=0.19, step=0.03):
    """Sample a continuous pitch function (glissandi + microtonal vibrato)."""
    k = max(2, int(round(length / step)))
    dt = length / k
    levels = []
    for i in range(k + 1):
        t = i * dt
        levels.append(base_fn(t) + depth_fn(t) * math.sin(2 * math.pi * t / rate))
    return Envelope.from_levels_and_durations(levels, [dt] * k)


def roll(part, pitches, vol, length, gap=0.035, props=None):
    """Harp-style rolled chord; total duration == length."""
    for i, p in enumerate(pitches):
        part.play_note(p, vol, length - i * gap, props, blocking=False)
        wait(gap)
    wait(length - gap * len(pitches))


class Section:
    """A group of monophonic voice-parts sharing one instrument.  Each chord tone
    lives on its own part, so every voice carries its own continuous volume /
    pitch envelope without MIDI channel collisions.  Successive chords alternate
    between two banks of voices so the release tail of one enveloped chord never
    collides with the attack of the next."""

    def __init__(self, session, name, voices, banks=2):
        self.name, self.voices, self.banks, self._k = name, voices, banks, 0
        self.parts = [session.new_silent_part(f"{name} {b + 1}.{i + 1}")
                      for b in range(banks) for i in range(voices)]

    def names(self):
        return [p.name for p in self.parts]

    def _bank(self):
        b = self._k % self.banks
        self._k += 1
        return self.parts[b * self.voices:(b + 1) * self.voices]

    def play_note(self, pitch, volume, length, properties=None, blocking=True):
        self.play_chord([pitch], volume, length, properties, blocking)

    def play_chord(self, pitches, volume, length, properties=None, blocking=True):
        bank = self._bank()
        assert len(pitches) <= len(bank), (self.name, pitches)
        for prt, p in zip(bank, pitches):
            prt.play_note(p, volume, length, properties, blocking=False)
        if blocking:
            wait(length)


# ----------------------------------------------------------------- session
s = Session(tempo=96)
s.fast_forward_to_beat(1000)

violin = s.new_silent_part("Solo Violin")
strings = Section(s, "Strings", 6)
cellos = Section(s, "Cellos", 2)
horns = Section(s, "Horns", 3)
trumpets = Section(s, "Trumpets", 2)
trombones = Section(s, "Trombones", 3)
choir = Section(s, "Choir", 4)
harp = s.new_silent_part("Harp")
timp = s.new_silent_part("Timpani")
drums = s.new_silent_part("Drums")

# Harmony: i  VI  III  VII | i  VI  iv  V | VI  VII  Vsus  V | I (Picardy)
PHRASE1 = ["Dm", "Bb", "F", "C"]
PHRASE2 = ["Dm", "Bb", "Gm", "A"]
CLIMAX = ["Bb", "C", "Asus", "A"]

PAD = {
    "Dm": ch("D3", "A3", "D4", "F4"),
    "Bb": ch("Bb2", "F3", "Bb3", "D4"),
    "F": ch("F3", "A3", "C4", "F4"),
    "C": ch("C3", "G3", "C4", "E4"),
    "Gm": ch("G2", "D3", "G3", "Bb3", "D4"),
    "A": ch("A2", "E3", "A3", "C#4", "E4"),
    "Asus": ch("A2", "E3", "A3", "D4", "E4"),
}


# ----------------------------------------------------------------- parts
def part_violin():
    wait(2)
    # A4 emerging from nothing, vibrato blooming in
    violin.play_note(pitch_curve(2, lambda t: n("A4"), lambda t: 0.13 * smooth(t / 1.2)),
                     env([0.05, 0.6], [2], [1.5]), 2)
    # expressive portamento A4 -> D5
    violin.play_note(pitch_curve(2, lambda t: n("A4") + 5 * smooth(t / 0.35),
                                 lambda t: 0.15 * smooth((t - 0.35) / 0.6)),
                     env([0.6, 0.75, 0.6], [1, 1]), 2)
    violin.play_note(pitch_curve(1, lambda t: n("F5"), lambda t: 0.15), 0.72, 1)
    violin.play_note(pitch_curve(0.5, lambda t: n("E5"), lambda t: 0.1), 0.65, 0.5)
    violin.play_note(n("C#5"), 0.62, 0.5)
    violin.play_note(pitch_curve(1.5, lambda t: n("D5"), lambda t: 0.14),
                     env([0.6, 0.0], [1.5]), 1.5)
    wait(24 - 9.5)
    # Ascent: soaring line above the brass
    violin.play_note(pitch_curve(2, lambda t: n("F5"), lambda t: 0.15), env([0.55, 0.7], [2]), 2)
    violin.play_note(pitch_curve(2, lambda t: n("G5"), lambda t: 0.15), env([0.6, 0.75], [2]), 2)
    violin.play_note(pitch_curve(2, lambda t: n("A5"), lambda t: 0.16), env([0.65, 0.85], [2]), 2)

    # one note: C#5 ... rocket glissando up 13 semitones ... D6 with vibrato
    def base(t):
        if t < 1:
            return n("C#5")
        x = min(1.0, t - 1)
        return n("C#5") + 13 * (x ** 2.2)
    violin.play_note(pitch_curve(5.5, base, lambda t: 0.08 if t < 1 else (0.0 if t < 2 else 0.17)),
                     env([0.7, 1.0, 0.8, 1.0], [2, 1.5, 2]), 5.5)
    wait(0.5)
    violin.play_note(n("D6"), env([1.0, 0.0], [2.6], [-1.5]), 2.6, "accent")


def part_strings():
    strings.play_chord(PAD["Dm"], env([0.08, 0.38, 0.7], [5, 3], [1.5, 0.5]), 8)
    for c in PHRASE1:
        strings.play_chord(PAD[c], 0.5, 2, "tenuto")
    for i, c in enumerate(PHRASE2):
        strings.play_chord(PAD[c], 0.55 + 0.04 * i, 2, "tenuto")
    for i, c in enumerate(CLIMAX):
        strings.play_chord([p + 12 for p in PAD[c][1:]] + PAD[c][:1],
                           env([0.6 + 0.08 * i, 0.68 + 0.08 * i], [2]), 2)
    strings.play_chord(ch("D3", "A3", "D4", "F#4", "A4", "D5"),
                       env([1.0, 0.65, 1.0], [1.2, 2.3], [-1, 2]), 3.5)
    wait(0.5)
    strings.play_chord(ch("D2", "D3", "A3", "D4", "F#4", "D5"), env([1.0, 0.0], [3.2], [-2]), 3.2, "accent")


def part_cellos():
    wait(8)
    roots = ["D2", "Bb1", "F2", "C2", "D2", "Bb1", "G1", "A1", "Bb1", "C2", "A1", "A1"]
    pat = [0, 0, 12, 0, 7, 0, 12, 7]
    total = len(roots) * len(pat)
    k = 0
    for r in roots:
        R = n(r)
        for j, iv in enumerate(pat):
            g = k / total
            v = 0.5 + 0.38 * g + (0.12 if j in (0, 4) else 0.0)
            cellos.play_note(R + iv, min(v, 1.0), 0.25, "accent" if j == 0 else "staccato")
            k += 1
    # Triumph: driving D tremolo with a swell
    for i in range(14):
        x = i / 13
        v = 0.9 - 0.35 * math.sin(math.pi * min(1, x * 1.6)) if x < 0.6 else 0.6 + 0.4 * (x - 0.6) / 0.4
        cellos.play_note(n("D2") + (12 if i % 2 else 0), v, 0.25)
    wait(0.5)
    cellos.play_chord(ch("D2", "D3"), env([1.0, 0.0], [3.0], [-2]), 3.0, "accent")


def part_horns():
    wait(8)
    theme1 = [("D4", 1), ("A4", 1), ("Bb4", 0.75), ("A4", 0.25), ("F4", 1),
              ("A4", 1), ("C5", 1), ("G4", 2)]
    for i, (p, d) in enumerate(theme1):
        horns.play_note(n(p), 0.7 + (0.08 if d >= 1 else 0), d, "accent" if i in (0, 5) else None)
    theme2 = [("D4", 1), ("A3", 0.5), ("D4", 0.5), ("F4", 1.5), ("E4", 0.25), ("D4", 0.25),
              ("D4", 1), ("G4", 1), ("E4", 1.5), ("C#4", 0.5)]
    for p, d in theme2:
        horns.play_note(n(p), 0.8, d)
    counter = [("F4", 1), ("Bb4", 1), ("G4", 1), ("C5", 1)]
    for p, d in counter:
        horns.play_note(n(p), 0.82, d, "accent")
    horns.play_note(n("D5"), env([0.8, 0.9], [2]), 2)
    horns.play_note(n("C#5"), env([0.85, 1.0], [2]), 2)
    horns.play_chord(ch("D4", "F#4", "A4"), env([0.95, 0.65, 1.0], [1.2, 2.3]), 3.5)
    wait(0.5)
    horns.play_chord(ch("D4", "A4", "D5"), env([1.0, 0.0], [2.8], [-2]), 2.8, "marcato")


def part_trumpets():
    wait(16)
    theme2 = [("D5", 1), ("A4", 0.5), ("D5", 0.5), ("F5", 1.5), ("E5", 0.25), ("D5", 0.25),
              ("D5", 1), ("G5", 1), ("E5", 1.5), ("C#5", 0.5)]
    for i, (p, d) in enumerate(theme2):
        trumpets.play_note(n(p), 0.72 + 0.02 * i, d, "accent" if d >= 1 else None)
    for p, d in [("D5", 0.5), ("F5", 0.5), ("Bb5", 1), ("E5", 0.5), ("G5", 0.5), ("C6", 1)]:
        trumpets.play_note(n(p), 0.85, d, "accent" if d == 1 else None)
    trumpets.play_note(n("A5"), env([0.5, 1.0], [4], [2.5]), 4)
    # Triumph fanfare
    for p, d in [("D5", 0.5), ("F#5", 0.5), ("A5", 0.5)]:
        trumpets.play_note(n(p), 0.95, d, "accent")
    trumpets.play_note(n("D6"), env([0.95, 0.7, 1.0], [0.8, 1.2]), 2)
    wait(0.5)
    trumpets.play_chord(ch("D5", "A5"), env([1.0, 0.0], [2.6], [-2]), 2.6, "marcato")


def part_trombones():
    wait(16)
    for r in [("D2", "A2"), ("Bb1", "F2"), ("G1", "D2")]:
        trombones.play_chord(ch(*r), 0.62, 2)
    # Dragon growl: quarter-tone wobble on the dominant
    for prt, p in zip(trombones._bank(), ch("A1", "A2")):
        prt.play_note(env([p, p - 0.45, p, p - 0.45, p], [0.5, 0.5, 0.5, 0.5]),
                      env([0.5, 0.95], [2], [2]), 2, blocking=False)
    wait(2)
    trombones.play_chord(ch("Bb1", "F2"), 0.8, 2, "accent")
    trombones.play_chord(ch("C2", "G2"), 0.85, 2, "accent")
    trombones.play_chord(ch("A1", "E2"), env([0.75, 0.9], [3]), 3)
    # 17-semitone rip: A1/E2 -> D3/A3
    for prt, p in zip(trombones._bank(), ch("A1", "E2")):
        prt.play_note(env([p, p + 17], [1], [3]), env([0.7, 1.0], [1]), 1, blocking=False)
    wait(1)
    trombones.play_chord(ch("D2", "A2", "D3"), env([1.0, 0.6, 1.0], [1.2, 2.3]), 3.5)
    wait(0.5)
    trombones.play_chord(ch("D2", "D3"), env([1.0, 0.0], [2.8], [-2]), 2.8, "marcato")


def part_choir():
    wait(16)
    voices2 = {"Dm": ch("D4", "F4", "A4"), "Bb": ch("D4", "F4", "Bb4"),
               "Gm": ch("D4", "G4", "Bb4"), "A": ch("C#4", "E4", "A4")}
    for i, c in enumerate(PHRASE2):
        choir.play_chord(voices2[c], env([0.3 + 0.05 * i, 0.4 + 0.05 * i], [2]), 2)
    voicesC = {"Bb": ch("D4", "F4", "Bb4", "D5"), "C": ch("E4", "G4", "C5", "E5"),
               "Asus": ch("A3", "D4", "E4", "A4"), "A": ch("A3", "C#4", "E4", "A4")}
    for i, c in enumerate(CLIMAX):
        choir.play_chord(voicesC[c], env([0.5 + 0.1 * i, 0.6 + 0.1 * i], [2]), 2)
    choir.play_chord(ch("D4", "F#4", "A4", "D5"), env([0.9, 0.65, 1.0], [1.2, 2.3]), 3.5)
    wait(0.5)
    choir.play_chord(ch("D4", "A4", "D5"), env([0.9, 0.0], [3.0], [-1.5]), 3.0)


def part_harp():
    wait(1)
    arp = ch("D3", "A3", "E4", "F4", "A4", "D5", "E5", "A5")
    seq, i, d = [], 0, 1
    for _ in range(28):
        seq.append(arp[i])
        if not 0 <= i + d < len(arp):
            d = -d
        i += d
    for k, p in enumerate(seq):
        harp.play_note(p, 0.3 + 0.3 * k / 27, 0.45, blocking=False)
        wait(0.25)
    # Theme I: broken chords in 8ths
    broken = {"Dm": ch("D4", "A4", "F5", "A4"), "Bb": ch("Bb3", "F4", "D5", "F4"),
              "F": ch("F4", "C5", "A5", "C5"), "C": ch("C4", "G4", "E5", "G4")}
    for c in PHRASE1[:-1]:
        for p in broken[c]:
            harp.play_note(p, 0.5, 0.5, blocking=False)
            wait(0.5)
    for p in broken["C"][:2]:
        harp.play_note(p, 0.5, 0.5, blocking=False)
        wait(0.5)
    wait(0.5)
    for p in ch("C4", "E4", "G4", "C5", "E5", "G5", "C6", "E6"):  # sweep
        harp.play_note(p, 0.6, 0.8, blocking=False)
        wait(0.0625)
    # Theme II: rolled chords, then a harmonic-minor run
    rolled = {"Dm": ch("D3", "A3", "D4", "F4", "A4"), "Bb": ch("Bb2", "F3", "Bb3", "D4", "F4"),
              "Gm": ch("G2", "D3", "G3", "Bb3", "D4"), "A": ch("A2", "E3", "A3", "C#4", "E4")}
    for c in PHRASE2[:-1]:
        roll(harp, rolled[c], 0.65, 2)
    roll(harp, rolled["A"], 0.65, 1.5)
    for p in ch("A4", "Bb4", "C#5", "D5", "E5", "F5", "G5", "A5"):
        harp.play_note(p, 0.7, 0.8, blocking=False)
        wait(0.0625)
    # Ascent: rising 16th arpeggios
    arps = {"Bb": ch("Bb3", "D4", "F4", "Bb4", "D5", "F5", "Bb5", "D6"),
            "C": ch("C4", "E4", "G4", "C5", "E5", "G5", "C6", "E6"),
            "Asus": ch("A3", "D4", "E4", "A4", "D5", "E5", "A5", "D6")}
    for i, c in enumerate(["Bb", "C", "Asus"]):
        for p in arps[c]:
            harp.play_note(p, 0.6 + 0.05 * i, 0.6, blocking=False)
            wait(0.25)
    # final launch: two-octave harmonic-minor sweep in 32nds
    scale = ch("A3", "Bb3", "C#4", "D4", "E4", "F4", "G4", "A4",
               "Bb4", "C#5", "D5", "E5", "F5", "G5", "A5", "C#6")
    for k, p in enumerate(scale):
        harp.play_note(p, 0.6 + 0.3 * k / 15, 0.5, blocking=False)
        wait(0.125)
    roll(harp, ch("D2", "A2", "D3", "F#3", "A3", "D4", "F#4", "A4", "D5"), 0.9, 3.5, gap=0.03)
    wait(0.5)
    roll(harp, ch("D2", "D3", "A3", "D4"), 1.0, 3.0, gap=0.02)


def part_timpani():
    timp.play_note(n("D2"), 0.4, 1)
    wait(3)
    for i in range(32):  # roll on A1 crescendo
        timp.play_note(n("A1"), 0.15 + 0.65 * (i / 31) ** 1.6, 0.125)
    roots1 = ["D2", "Bb1", "F2", "C2"]
    for r in roots1:
        timp.play_note(n(r), 0.85, 1.5, "accent")
        timp.play_note(n(r), 0.5, 0.5)
    roots2 = ["D2", "Bb1", "G1", "A1"]
    for r in roots2:
        for d, v in [(0.75, 0.95), (0.25, 0.55), (0.5, 0.75), (0.5, 0.6)]:
            timp.play_note(n(r), v, d)
    for r in ["Bb1", "Bb1", "C2", "C2", "A1", "A1"]:
        for k in range(2):
            timp.play_note(n(r), 0.9 if k == 0 else 0.6, 0.5)
    for i in range(16):
        timp.play_note(n("A1"), 0.5 + 0.5 * (i / 15) ** 1.5, 0.125)
    timp.play_note(n("D2"), 1.0, 0.5, "accent")
    for i in range(24):
        x = i / 23
        timp.play_note(n("D2"), 0.45 - 0.15 * math.sin(math.pi * x) + 0.5 * x ** 3, 0.125)
    wait(0.5)
    timp.play_note(n("D2"), 1.0, 3.0, "accent")


def part_drums():
    BD, SN, T1, T2, T3, CR, CR2, RIDE = 36, 38, 41, 43, 45, 49, 57, 51
    wait(8)
    drums.play_note(BD, 0.8, 0.1, blocking=False)
    drums.play_note(CR, 0.55, 2.0, blocking=False)
    wait(8)
    drums.play_note(CR, 0.65, 0.1, blocking=False)
    for _ in range(4):  # taiko-ish toms
        for drum, v, d in [(T1, 0.85, 0.75), (T2, 0.5, 0.25), (T1, 0.7, 0.5), (T3, 0.55, 0.25), (T2, 0.6, 0.25)]:
            drums.play_note(drum, v, d)
            if drum == T1 and v > 0.8:
                drums.play_note(BD, 0.75, 0.1, blocking=False)
    drums.play_note(CR, 0.75, 0.1, blocking=False)
    for beat in range(4):  # 24-28 driving
        drums.play_note(BD, 0.85, 0.1, blocking=False)
        drums.play_note(SN if beat % 2 else T1, 0.7, 0.5)
        drums.play_note(T2, 0.5, 0.5)
    # 28-32 suspended-cymbal swell + snare build
    for i in range(32):
        x = i / 31
        drums.play_note(RIDE, 0.12 + 0.45 * x ** 2, 0.1, blocking=False)
        if i >= 16:
            drums.play_note(SN, 0.35 + 0.6 * ((i - 16) / 15) ** 1.4, 0.1, blocking=False)
        elif i % 4 == 0:
            drums.play_note(BD, 0.7, 0.1, blocking=False)
        wait(0.125)
    drums.play_note(BD, 1.0, 0.1, blocking=False)
    drums.play_note(CR, 0.9, 0.1, blocking=False)
    drums.play_note(CR2, 0.85, 3.0)
    for v in (0.6, 0.75, 0.9):  # triplet pickup
        drums.play_note(SN, v, 1 / 6)
    wait(0.5)
    drums.play_note(BD, 1.0, 0.1, blocking=False)
    drums.play_note(CR, 1.0, 0.1, blocking=False)
    drums.play_note(CR2, 0.95, 3.0)


# ----------------------------------------------------------------- perform
s.start_transcribing()
for fn in (part_violin, part_strings, part_cellos, part_horns, part_trumpets,
           part_trombones, part_choir, part_harp, part_timpani, part_drums):
    s.fork(fn)

# conductor: tempo curve
s.wait(24)
s.set_tempo_target(116, Moment.after_beats(8), curve_shape=0.5)   # accelerando into the ascent
s.wait(8)
s.set_tempo_target(84, Moment.after_beats(4), curve_shape=-0.5)   # broadening triumph
s.wait_for_children_to_finish()
perf = s.stop_transcribing()

SECTIONS = {
    # name: (instrument, GM preset, pan centre, pan spread, gain dB)
    "Strings": (strings, 48, -0.15, 0.5, -3.0),
    "Cellos": (cellos, 42, 0.4, 0.1, 0.0),
    "Horns": (horns, 60, -0.3, 0.15, -1.0),
    "Trumpets": (trumpets, 56, 0.2, 0.1, -1.5),
    "Trombones": (trombones, 57, 0.45, 0.1, -2.5),
    "Choir": (choir, 52, 0.0, 0.4, -6.0),
}
presets = {"Solo Violin": 40, "Harp": 46, "Timpani": 47, "Drums": (128, 0)}
pan = {"Solo Violin": -0.35, "Harp": -0.55, "Timpani": 0.1, "Drums": 0.0}
gain_db = {"Solo Violin": 1.5, "Harp": -1.5, "Timpani": 0.0, "Drums": -2.0}
for sec, prog, centre, spread, gain in SECTIONS.values():
    names = sec.names()
    for i, nm in enumerate(names):
        presets[nm] = prog
        offset = 0.0 if len(names) == 1 else spread * (i / (len(names) - 1) - 0.5)
        pan[nm] = max(-1.0, min(1.0, centre + offset))
        gain_db[nm] = gain

info = render_performance(
    perf,
    f"{OUT}/{NAME}.mp3",
    midi_path=f"{OUT}/{NAME}.mid",
    presets=presets,
    pan=pan,
    gain_db=gain_db,
    pitch_bend_range=24,
)
print(info)
