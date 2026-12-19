"""
Lanterns on the Glass Sea
A cinematic synth-pop anthem composed with musicpy.

Form (84 bars @ 96 BPM, 4/4, ~3:30):
  Intro 4 | Verse 12 | Chorus 12 | Verse 12 | Chorus 12 (brass + strings)
  | Breakdown 8 (celesta) | Final Chorus 12 (up a whole step, choir)
  | Outro 12 (ring-out on D)

Every voice is a musicpy chord (one note stream per track); the events are
generated from seeded, chord-aware melodic lines so the output is reproducible.
"""
import random

from musicpy import *

OUT_DIR = "/home/andrew/.t3/projects/the-dragon-test/runs/music/claude-haiku-5-5"
MID_PATH = OUT_DIR + "/lanterns_on_the_glass_sea.mid"
BPM = 96

# ---------------------------------------------------------------- helpers
LETTERS = {
    0: ("C", None), 1: ("C", "#"), 2: ("D", None), 3: ("D", "#"), 4: ("E", None),
    5: ("F", None), 6: ("F", "#"), 7: ("G", None), 8: ("G", "#"), 9: ("A", None),
    10: ("A", "#"), 11: ("B", None),
}
ROOTS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
C_MAJOR = [0, 2, 4, 5, 7, 9, 11]

# General MIDI (0-based program) -> musicpy instrument (1-based)
GM = {"pad": 89, "bass": 38, "arp": 11, "lead": 81, "strings": 48,
      "brass": 62, "choir": 52, "celesta": 8}

# Voice -> (MIDI channel, GM program). Drums live on channel 9.
VOICES = {
    "lead": (0, GM["lead"]),
    "strings": (1, GM["strings"]),
    "pad": (2, GM["pad"]),
    "arp": (3, GM["arp"]),
    "bass": (4, GM["bass"]),
    "brass": (5, GM["brass"]),
    "choir": (6, GM["choir"]),
    "celesta": (7, GM["celesta"]),
    "drums": (9, 0),
}

BASE_VEL = {"pad": 46, "bass": 92, "arp": 62, "lead": 100, "strings": 70,
            "brass": 84, "choir": 58, "celesta": 92}

KICK, SNARE, CLAP, HAT, OHAT, RIM = 36, 38, 39, 42, 46, 37
CRASH, RIDE, TOM_LO, TOM_MID = 49, 51, 45, 47


def clamp(v, lo=1, hi=127):
    return max(lo, min(hi, int(round(v))))


MASTER = 0.68  # master velocity scale: keeps the summed mix under full scale


def mk_note(m, dur_beats, vel):
    letter, acc = LETTERS[m % 12]
    kwargs = {"duration": dur_beats / 4.0, "volume": clamp(vel * MASTER)}
    if acc:
        kwargs["accidental"] = acc
    return note(letter, m // 12 - 1, **kwargs)


def build_voice(events):
    """events: (start_beat, midi, dur_beats, vel) -> one musicpy chord.

    musicpy stores durations in whole notes and `interval` as the gap (in
    whole notes) from each note's onset to the next note's onset.
    """
    ev = sorted(events, key=lambda e: (e[0], e[1]))
    notes, durs, ints = [], [], []
    for i, (start, m, dur, vel) in enumerate(ev):
        notes.append(mk_note(m, dur, vel))
        durs.append(dur / 4.0)
        ints.append((ev[i + 1][0] - start) / 4.0 if i + 1 < len(ev) else 0)
    return chord(notes, duration=durs, interval=ints)


def in_range(pc, lo):
    """The unique pitch with pitch class `pc` in [lo, lo+11]."""
    return lo + ((pc - lo) % 12)


def gen_line(seed, chords, start, lo, hi, center, templates, vel, scale):
    """Chord-aware melodic line. chords: list of (pcs, beats).

    Each 8-beat block is built from several random rhythm/pitch candidates;
    the smoothest candidate (stepwise motion, chord tones on strong beats,
    chord tone on the phrase end) wins.
    """
    rng = random.Random(seed)
    events, prev, pos = [], None, start
    for pcs, beats in chords:
        for _ in range(int(beats // 8)):
            best, best_cost = None, 1e9
            for _cand in range(16):
                tmpl = rng.choice(templates)
                seq, cost, s, p = [], 0.0, 0.0, prev
                for d in tmpl:
                    strong = (s % 2 == 0)
                    cands = [m for m in range(lo, hi + 1)
                             if (m % 12 in pcs) or (m % 12 in scale)]
                    scored = []
                    for m in cands:
                        c = 0.04 * abs(m - center)
                        if p is not None:
                            jump = abs(m - p)
                            c += 0.6 * jump + (4 if jump > 7 else 0)
                        if m % 12 in pcs:
                            c -= 1.2 if strong else 0.2
                        else:
                            c += 1.5 if strong else 0.6
                        if s + d >= 8 and m % 12 not in pcs:
                            c += 2.0
                        scored.append((c, m))
                    scored.sort()
                    if rng.random() < 0.6:
                        c, m = scored[0]
                    else:
                        c, m = rng.choice(scored[:3])
                    cost += c
                    v = vel + (8 if strong else 0) + rng.randint(-5, 5)
                    seq.append((start + (pos - start) + s, m, d, v))
                    p, s = m, s + d
                if cost < best_cost:
                    best, best_cost = seq, cost
            events += best
            prev = best[-1][1]
            pos += 8
    return events


# ---------------------------------------------------------------- drums
def drum_hits(kind, i, n, mood):
    """Hits for bar i (0-based) of an n-bar section: (slot16, pitch, velocity)."""
    last = (i == n - 1)
    h = []
    if kind == "intro":
        h += [(s, HAT, 40 + 6 * i) for s in range(0, 16, 2)]
        if i >= 2:
            h += [(0, KICK, 70), (8, KICK, 70)]
        if i == 0:
            h.append((0, CRASH, 90))
    elif kind == "verse":
        h += [(0, KICK, 88), (10, KICK, 72), (4, SNARE, 92), (12, SNARE, 92)]
        h += [(s, HAT, 72 if s % 4 == 0 else 58) for s in range(0, 16, 2)]
        if last:
            h += [(s, SNARE, 70 + 6 * (s - 8)) for s in range(8, 16)]
            h.append((12, TOM_MID, 95))
    elif kind == "chorus":
        if i == 0:
            h.append((0, CRASH, 122))
        h += [(s, KICK, 108 if s == 0 else 100) for s in (0, 4, 8, 12)]
        h += [(4, SNARE, 112), (12, SNARE, 112), (4, CLAP, 80), (12, CLAP, 80)]
        h += [(s, HAT, 78) for s in range(0, 16, 2)]
        h += [(s, OHAT, 84) for s in range(2, 16, 4)]
        if last:
            h += [(14, SNARE, 96), (15, SNARE, 104)]
    elif kind == "break":
        h += [(s, RIDE, 70) for s in range(0, 16, 4)]
        h += [(4, RIM, 62), (12, RIM, 62)]
        if i % 2 == 1:
            h.append((8, KICK, 52))
    elif kind == "final":
        if i == 0:
            h.append((0, CRASH, 127))
        h += [(s, KICK, 118 if s == 0 else 112) for s in (0, 4, 8, 12)]
        h += [(4, SNARE, 124), (12, SNARE, 124), (4, CLAP, 92), (12, CLAP, 92)]
        h += [(s, HAT, 66 if s % 2 == 0 else 92) for s in range(16)]
        h += [(s, OHAT, 96) for s in range(2, 16, 4)]
        if last:
            h += [(8, TOM_LO, 100), (10, TOM_MID, 102), (12, TOM_LO, 106),
                  (13, TOM_MID, 108), (14, TOM_LO, 112), (15, SNARE, 127)]
    elif kind == "outro":
        if i == 0:
            h.append((0, CRASH, 110))
        h += [(0, KICK, 96), (8, KICK, 90)]
        h += [(s, RIDE, 72) for s in range(0, 16, 4)]
        fade = 1.0 - i / float(n)
        h = [(s, p, v * fade) for (s, p, v) in h]
    return [(s, p, clamp(v * mood)) for (s, p, v) in h]


# ---------------------------------------------------------------- form
PROG_INTRO = [("Am", 8), ("F", 8)]
PROG_VERSE = [("Am", 8), ("F", 8), ("C", 8), ("G", 8), ("Am", 8), ("G", 8)]
PROG_CHORUS = [("F", 8), ("G", 8), ("Am", 8), ("F", 8), ("C", 8), ("G", 8)]
PROG_BREAK = [("Am", 8), ("Dm", 8), ("E", 8), ("Am", 8)]
PROG_OUTRO = [("C", 8), ("Am", 8), ("F", 8), ("G", 8), ("C", 16)]

T_VERSE = [[2, 1, 1, 2, 2], [1.5, 0.5, 1, 1, 2, 2], [1, 1, 2, 2, 2], [2, 2, 2, 2], [4, 2, 2]]
T_CHORUS = [[1, 1, 2, 1, 1, 2], [0.5, 0.5, 1, 2, 1, 1, 2], [2, 1, 1, 2, 2], [3, 1, 2, 2], [2, 2, 1, 1, 2]]
T_BREAK = [[4, 2, 2], [2, 2, 4], [3, 1, 2, 2]]
T_COUNTER = [[4, 4], [2, 2, 4], [4, 2, 2], [2, 2, 2, 2]]

SECTIONS = [
    dict(name="Intro", kind="intro", prog=PROG_INTRO, t=0, mood=0.55),
    dict(name="Verse 1", kind="verse", prog=PROG_VERSE, t=0, mood=0.80, seed=11),
    dict(name="Chorus 1", kind="chorus", prog=PROG_CHORUS, t=0, mood=0.95, seed=21),
    dict(name="Verse 2", kind="verse", prog=PROG_VERSE, t=0, mood=0.90, seed=11, strings=True),
    dict(name="Chorus 2", kind="chorus", prog=PROG_CHORUS, t=0, mood=1.05, seed=21,
         strings=True, brass=True),
    dict(name="Breakdown", kind="break", prog=PROG_BREAK, t=0, mood=0.60, seed=31),
    dict(name="Final Chorus", kind="final", prog=PROG_CHORUS, t=2, mood=1.10, seed=41,
         strings=True, brass=True, choir=True),
    dict(name="Outro", kind="outro", prog=PROG_OUTRO, t=2, mood=0.85, seed=51, choir=True),
]


def render_section(sec, start, V):
    kind, t, mood = sec["kind"], sec["t"], sec["mood"]
    scale = [(x + t) % 12 for x in C_MAJOR]
    pos = start
    chords = []  # (root, pcs, beats, onset)
    for sym, beats in sec["prog"]:
        root = (ROOTS[sym[0]] + t) % 12
        minor = sym.endswith("m")
        pcs = [root, (root + (3 if minor else 4)) % 12, (root + 7) % 12]
        chords.append((root, pcs, beats, pos))
        pos += beats
    end = pos

    # Pads (always) and choir doubling the pads in the big sections.
    for root, pcs, beats, p0 in chords:
        r, th, fi = pcs[0], pcs[1], pcs[2]
        vox = [in_range(r, 48), in_range(th, 52), in_range(fi, 55)]
        for m in vox:
            V["pad"].append((p0, m, beats - 0.25, BASE_VEL["pad"] * mood))
        if sec.get("choir"):
            cvox = [in_range(r, 60), in_range(th, 64), in_range(fi, 67), in_range(r, 72)]
            for m in cvox:
                V["choir"].append((p0, m, beats - 0.25, BASE_VEL["choir"] * mood))

    # Bass patterns in bar units.
    for root, pcs, beats, p0 in chords:
        r = in_range(root, 36)
        f = in_range(pcs[2], 36)
        for bar in range(beats // 4):
            b0 = p0 + bar * 4
            if kind in ("chorus", "final"):
                pat = [r, r + 12, r, f, r, r + 12, r, f]
                for k, m in enumerate(pat):
                    V["bass"].append((b0 + k * 0.5, m, 0.5, BASE_VEL["bass"] * mood))
            elif kind in ("verse", "intro"):
                pat = [r, r, f, r]
                for k, m in enumerate(pat):
                    V["bass"].append((b0 + k, m, 0.9, BASE_VEL["bass"] * mood))
            else:  # breakdown / outro: long root notes
                V["bass"].append((b0, r, 1.9, BASE_VEL["bass"] * mood))
                V["bass"].append((b0 + 2, f, 1.9, BASE_VEL["bass"] * mood))

    # Arpeggio (not in the breakdown).
    if kind != "break":
        order = [0, 1, 2, 3, 2, 1, 2, 3]
        for root, pcs, beats, p0 in chords:
            tones = [in_range(root, 60), in_range(pcs[1], 60),
                     in_range(pcs[2], 60), in_range(root, 72)]
            for k in range(beats * 2):  # eighth notes
                m = tones[order[k % 8]]
                accent = 12 if k % 2 == 0 else 0
                V["arp"].append((p0 + k * 0.5, m, 0.5, BASE_VEL["arp"] * mood + accent))

    # Brass stabs on the offbeats of every bar (big sections).
    if sec.get("brass"):
        for root, pcs, beats, p0 in chords:
            vox = [in_range(pcs[0], 60), in_range(pcs[1], 60), in_range(pcs[2], 60)]
            for bar in range(beats // 4):
                for off in (1.5, 3.5):
                    for m in vox:
                        V["brass"].append((p0 + bar * 4 + off, m, 0.5,
                                           BASE_VEL["brass"] * mood))

    # Counter-line on strings.
    if sec.get("strings"):
        line = [(pcs, beats) for root, pcs, beats, p0 in chords]
        V["strings"] += gen_line(sec["seed"] * 7 + 1, line, start, 60, 76, 68,
                                 T_COUNTER, BASE_VEL["strings"] * mood, scale)

    # Lead / melody.
    if kind == "verse":
        line = [(pcs, beats) for root, pcs, beats, p0 in chords]
        V["lead"] += gen_line(sec["seed"], line, start, 67, 81, 74, T_VERSE,
                              BASE_VEL["lead"] * mood, scale)
    elif kind in ("chorus", "final", "outro"):
        line = [(pcs, beats) for root, pcs, beats, p0 in chords]
        lo, hi, centre = (69, 86, 77)
        V["lead"] += gen_line(sec["seed"], line, start, lo, hi, centre, T_CHORUS,
                              BASE_VEL["lead"] * mood, scale)
    elif kind == "break":
        line = [(pcs, beats) for root, pcs, beats, p0 in chords]
        V["celesta"] += gen_line(sec["seed"], line, start, 72, 96, 84, T_BREAK,
                                 BASE_VEL["celesta"] * mood, scale)

    # Drums.
    n_bars = int((end - start) // 4)
    for bar in range(n_bars):
        b0 = start + bar * 4
        for slot, pitch, vel in drum_hits(kind, bar, n_bars, mood):
            V["drums"].append((b0 + slot * 0.25, pitch, 0.25, vel))
    return end


def main():
    V = {k: [] for k in VOICES}
    cursor = 0.0
    for sec in SECTIONS:
        cursor = render_section(sec, cursor, V)
    total_beats = cursor

    tracks, instruments, channels, names = [], [], [], []
    for name, (channel, program) in VOICES.items():
        if not V[name]:
            continue
        tracks.append(build_voice(V[name]))
        instruments.append(program + 1)
        channels.append(channel)
        names.append(name)

    p = P(tracks=tracks, instruments=instruments, bpm=BPM,
          channels=channels, track_names=names)
    write(p, bpm=BPM, name=MID_PATH)

    seconds = total_beats * 60.0 / BPM
    print(f"bars={total_beats / 4:.0f} beats={total_beats:.0f} "
          f"expected_seconds={seconds:.1f}")
    for name in names:
        print(f"  {name:8s} events={len(V[name])}")
    print("wrote", MID_PATH)


if __name__ == "__main__":
    main()
