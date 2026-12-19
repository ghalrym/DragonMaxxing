#!/usr/bin/env python3
"""Lanterns on the Blackwater.

A nocturnal chamber-soul song in D Dorian. One piano motif is reharmonized,
sung by alto sax, then opened up by flute. The bridge steps into Bb.
The last chord slows down, like a lantern set on the water.

90 BPM, 82 bars. A small ritard on the final chord.
"""

import os

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from musicpy import (
    N,
    chord,
    degree_to_note,
    event,
    pan,
    piece,
    pitch_bend,
    tempo,
    volume,
    write,
)

BPM = 90
BARS = 82
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
MID_PATH = os.path.join(OUT_DIR, "lanterns.mid")

# GM percussion
KICK, SIDE, SNARE, CLAP = 36, 37, 38, 39
HAT, TAMB, CRASH, TRI = 42, 54, 49, 81
TOM_L, TOM_M, TOM_H, TOM_F = 45, 47, 48, 50
CONGA_H, CONGA_L = 62, 64


def section(bar):
    if bar < 4:
        return "intro_solo"
    if bar < 8:
        return "intro_band"
    if bar < 24:
        return "verse"
    if bar < 32:
        return "pre"
    if bar < 48:
        return "chorus"
    if bar < 56:
        return "verse2"
    if bar < 64:
        return "bridge"
    if bar < 68:
        return "break"
    if bar < 76:
        return "final"
    if bar < 79:
        return "coda"
    return "end"


CHART = (
    ["Dm9", "Dm9", "Bbmaj7", "Bbmaj7", "Gm9", "Gm9", "A7sus", "A7sus"]
    + ["Dm9", "Dm9", "Bbmaj7", "A7sus", "Gm9", "C9", "Fmaj9", "A7"]
    + ["Dm9", "Bbmaj7", "Gm9", "A7sus", "Dm9", "Ebmaj7", "Fmaj9", "A7sus"]
    + ["Gm9", "A7", "Bbmaj7", "C9", "Dm9", "Bbmaj7", "Cmaj7", "A7sus"]
    + ["Fmaj9", "Dm9", "Bbmaj7", "C9", "Fmaj9", "Gm9", "A7sus", "Dm9"]
    + ["Fmaj9", "Dm9", "Bbmaj7", "C9", "Am7", "Gm9", "A7", "Dm9"]
    + ["Dm9", "Dm9", "Bbmaj7", "A7sus", "Gm9", "C9", "Fmaj9", "A7sus"]
    + ["Ebmaj9", "Bbmaj7", "Cm9", "F7sus", "Gm9", "Ebmaj9", "F9", "Bbmaj7"]
    + ["Cm9", "F7", "Bbmaj7", "A7sus"]
    + ["Fmaj9", "Dm9", "Bbmaj7", "C9", "Fmaj9", "Gm9", "A7", "Dm9"]
    + ["Bbmaj7", "Gm9", "A7sus", "Dm9", "Dm9", "Dm9"]
)
assert len(CHART) == BARS

# Pitch classes. Root is index 0.
PCS = {
    "Dm9": [2, 5, 9, 0, 4],
    "Bbmaj7": [10, 2, 5, 9],
    "Gm9": [7, 10, 2, 5, 9],
    "A7sus": [9, 2, 4, 7],
    "A7": [9, 1, 4, 7],
    "C9": [0, 4, 7, 10, 2],
    "Fmaj9": [5, 9, 0, 4, 7],
    "Ebmaj7": [3, 7, 10, 2],
    "Ebmaj9": [3, 7, 10, 2, 5],
    "Cmaj7": [0, 4, 7, 11],
    "Am7": [9, 0, 4, 7],
    "Cm9": [0, 3, 7, 10, 2],
    "F7sus": [5, 10, 0, 3],
    "F7": [5, 9, 0, 3],
    "F9": [5, 9, 0, 3, 7],
}

# Rootless keyboard voicings, kept in one register so the band doesn't jump.
VOX = {
    "Dm9": ["F3", "A3", "C4", "E4"],
    "Bbmaj7": ["F3", "A3", "Bb3", "D4"],
    "Gm9": ["Bb3", "D4", "F4", "A4"],
    "A7sus": ["G3", "A3", "D4", "E4"],
    "A7": ["G3", "A3", "C#4", "E4"],
    "C9": ["E3", "Bb3", "D4", "G4"],
    "Fmaj9": ["E3", "A3", "C4", "G4"],
    "Ebmaj7": ["G3", "Bb3", "D4", "F4"],
    "Ebmaj9": ["G3", "Bb3", "D4", "F4"],
    "Cmaj7": ["E3", "G3", "B3", "D4"],
    "Am7": ["G3", "A3", "C4", "E4"],
    "Cm9": ["Eb3", "G3", "Bb3", "D4"],
    "F7sus": ["Eb3", "F3", "Bb3", "C4"],
    "F7": ["A3", "C4", "Eb4", "F4"],
    "F9": ["A3", "C4", "Eb4", "G4"],
}
VOX_MIDI = {k: [N(n).degree for n in v] for k, v in VOX.items()}


def near(pc, center):
    pc = pc % 12
    base = (int(center) // 12) * 12 + pc
    return min((base - 12, base, base + 12), key=lambda m: abs(m - center))


def voice_lead(prev, symbol, lo, hi, count):
    pcs = PCS[symbol]
    root = pcs[0]
    colors = [p for p in pcs if p != root] or pcs
    if prev is None:
        cursor = lo + 2
        chosen = []
        for i in range(count):
            pc = colors[i % len(colors)]
            m = near(pc, cursor)
            while m < lo:
                m += 12
            while m > hi:
                m -= 12
            if m % 12 != pc:
                m = near(pc, (lo + hi) // 2)
            chosen.append(m)
            cursor = m + 3
        return sorted(chosen)
    result = []
    used = set()
    pool = colors if len(colors) >= 3 else pcs
    for p in prev:
        best, score = None, 10**9
        for pc in pool:
            m = near(pc, p)
            if m < lo or m > hi:
                continue
            dist = abs(m - p) + (12 if m in used else 0)
            if dist < score:
                best, score = m, dist
        if best is None:
            best = min(hi, max(lo, p))
        used.add(best)
        result.append(best)
    return result


def parse_bar(bar, pattern, vel=90, legato=0.06):
    beat = 0.0
    events = []
    for tok in pattern.split():
        parts = tok.split(":")
        name, dur = parts[0], float(parts[1])
        v = int(parts[2]) if len(parts) > 2 else vel
        if dur >= 1.25:
            v += 5
        elif dur <= 0.3:
            v -= 4
        if name != "R":
            events.append((bar * 4 + beat, N(name).degree, dur + legato, v))
        beat += dur
    if abs(beat - 4.0) > 0.02:
        raise ValueError(f"bar {bar} sums to {beat}: {pattern}")
    return events


def phrase(start, lines, vel, legato=0.06):
    events = []
    for i, line in enumerate(lines):
        events.extend(parse_bar(start + i, line, vel=vel, legato=legato))
    return events


def hit(events, bar, beat, pitch, dur, vel, swing=0.0):
    if beat < -0.2 or vel <= 0 or dur <= 0:
        return
    frac = beat % 1
    if swing and abs(frac - 0.5) < 0.07:
        beat += swing
    start = bar * 4 + beat
    if start < 0:
        return
    events.append((start, int(pitch), dur, int(max(1, min(127, round(vel))))))


def events_to_chord(events):
    items = []
    for start, pitch, dur, vel in events:
        dur = float(dur)
        vel = int(max(1, min(127, round(vel))))
        if dur < 0.03:
            continue
        items.append((float(start), int(pitch), dur, vel))
    items.sort(key=lambda e: (e[0], e[1]))
    last = {}
    for i, (start, pitch, dur, vel) in enumerate(items):
        if pitch in last:
            j = last[pitch]
            ps, pp, pd, pv = items[j]
            if ps + pd > start + 0.004:
                items[j] = (ps, pp, max(0.03, start - ps - 0.008), pv)
        last[pitch] = i
    items = [e for e in items if e[2] >= 0.03]
    items.sort(key=lambda e: (e[0], e[1]))
    if not items:
        raise ValueError("track has no notes")
    notes = []
    intervals = []
    for i, (start, pitch, dur, vel) in enumerate(items):
        notes.append(degree_to_note(pitch, duration=dur / 4.0, volume=vel))
        if i + 1 < len(items):
            intervals.append(max(0.0, items[i + 1][0] - start) / 4.0)
        else:
            intervals.append(dur / 4.0)
    ch = chord(notes, interval=intervals)
    ch.start_time = items[0][0] / 4.0
    ch._end_beat = items[-1][0] + items[-1][2]
    return ch


def build_piano():
    ev = []
    # Solo intro. Left hand only while the piano is alone.
    ev.append((0.0, N("D3").degree, 7.4, 62))
    ev.append((0.22, N("A3").degree, 7.1, 54))
    ev.append((0.45, N("C4").degree, 6.7, 48))
    ev.append((8.0, N("Bb3").degree, 7.4, 60))
    ev.append((8.22, N("F3").degree, 7.0, 52))
    ev.append((8.45, N("A3").degree, 6.6, 48))
    ev += phrase(0, [
        "D5:1 F5:0.5 E5:0.5 C5:0.5 D5:1.5",
        "A4:0.75 R:0.25 C5:0.5 D5:0.5 F5:1.25 E5:0.75",
        "F5:1 D5:0.5 C5:0.5 Bb4:1 A4:1",
        "D5:1 C5:0.5 Bb4:0.5 A4:1.5 G4:0.5",
    ], vel=80, legato=0.2)
    # Motif returns as the band enters, then hands the note to the sax.
    ev += phrase(4, [
        "D5:1 F5:0.5 E5:0.5 C5:0.5 D5:1.5",
        "A4:0.75 R:0.25 C5:0.5 D5:0.5 F5:1.25 E5:0.75",
        "E5:0.75 G5:0.25 E5:1 D5:0.5 E5:1.5",
        "G4:1 A4:0.5 B4:0.5 A4:1 G4:0.75 R:0.25",
    ], vel=72, legato=0.12)
    # Offbeat stabs under the choruses. Short, lower register, out of the flute's way.
    for bar in list(range(32, 48)) + list(range(68, 76)):
        notes = VOX_MIDI[CHART[bar]]
        for beat, vel in ((0.5, 50), (2.5, 44)):
            for n in notes:
                hit(ev, bar, beat, n, 0.18, vel, swing=0.04)
    # Breakdown: the piano is alone again for a moment.
    ev += phrase(64, [
        "Eb4:0.5 G4:0.5 Bb4:0.5 C5:0.5 Eb5:0.5 C5:0.5 Bb4:0.5 G4:0.5",
        "A4:0.5 C5:0.5 Eb5:0.5 F5:0.5 A5:0.5 F5:0.5 Eb5:0.5 C5:0.5",
    ], vel=64, legato=0.08)
    for n, vel in zip(VOX_MIDI["Bbmaj7"], (58, 54, 52, 50)):
        ev.append((66 * 4, n, 3.6, vel))
    ev += parse_bar(67, "E4:1 G4:0.5 A4:0.5 D5:2", vel=70, legato=0.05)
    # Coda: the motif, back on the piano, then the lantern chord.
    ev += phrase(76, [
        "D5:1 F5:0.5 E5:0.5 C5:0.5 D5:1.5",
        "A4:0.75 R:0.25 C5:0.5 D5:0.5 F5:1.25 E5:0.75",
        "E5:1 G4:0.5 A4:0.5 D5:1.5 R:0.5",
    ], vel=84, legato=0.16)
    roll = [N(n).degree for n in ("D3", "F3", "A3", "C4", "E4", "G4")]
    for i, n in enumerate(roll):
        ev.append((79 * 4 + i * 0.18, n, 12 - i * 0.18, 66 + (i % 3)))
    return ev


def build_rhodes():
    ev = []
    for bar in range(4, 79):
        sec = section(bar)
        if sec == "break" and bar < 66:
            continue
        if sec == "break":
            vel, dur, push = 46, 3.4, 0.0
        elif sec == "coda":
            vel, dur, push = 48, 3.6, 0.0
        elif sec == "verse2":
            vel, dur, push = 78, 1.7, 0.06
        elif sec in ("chorus", "final"):
            vel, dur, push = 92, 1.55, 0.07
        elif sec == "pre":
            vel, dur, push = 84 + (bar - 24), 1.6, 0.06
        elif sec == "bridge":
            vel, dur, push = 80, 2.2, 0.04
        else:
            vel, dur, push = 86, 1.7, 0.06
        notes = VOX_MIDI[CHART[bar]]
        # Odd bars drop the bottom note so the comp breathes.
        if bar % 2 == 1 and len(notes) > 2 and sec not in ("coda", "break"):
            notes = notes[1:]
        for n in notes:
            hit(ev, bar, 0.0 - push, n, dur, vel)
        if sec in ("verse", "chorus", "final", "pre", "verse2"):
            for n in notes[-2:]:
                hit(ev, bar, 2.5, n + 12, 0.5, max(1, vel - 30), swing=0.05)
    # Final chord, one long voicing through the ritard.
    for n in VOX_MIDI["Dm9"]:
        ev.append((79 * 4, n, 12.0, 74))
    return ev


def build_bass():
    ev = []
    bends = []
    slides = {32, 56, 68}

    def root_midi(symbol, center=40):
        return near(PCS[symbol][0], center)

    def fifth_midi(symbol, center=40):
        return near((PCS[symbol][0] + 7) % 12, center)

    def third_midi(symbol, center=43):
        root = PCS[symbol][0]
        for delta in (4, 3):
            pc = (root + delta) % 12
            if pc in PCS[symbol]:
                return near(pc, center)
        return near((root + 3) % 12, center)

    for bar in range(4, BARS):
        if bar in (5, 7, 80, 81):
            continue
        sec = section(bar)
        symbol = CHART[bar]
        nxt = CHART[bar + 1] if bar + 1 < BARS else symbol
        root = root_midi(symbol)
        fifth = fifth_midi(symbol, center=root + 7 if (root + 7) - root <= 7 else root - 5)
        # Keep the fifth near the root, within a sixth above or a third below.
        fifth = min((fifth, fifth + 12, fifth - 12), key=lambda m: abs((m - root) - 7) if 3 <= (m - root) <= 9 else abs(m - root) + 6)
        third = third_midi(symbol, center=root + 3)
        approach = root_midi(nxt) - 1
        if approach < 34:
            approach += 12
        sliding_next = (bar + 1) in slides
        if bar in slides:
            target = root
            ev.append((bar * 4 - 0.34, target, 1.2, 90))
            bends.append(pitch_bend(-2, start_time=bar - 0.34 / 4, mode="semitones"))
            bends.append(pitch_bend(0, start_time=float(bar), mode="semitones"))
        if sec == "end" or bar == 79:
            ev.append((79 * 4, root_midi("Dm9"), 12.0, 100))
            break
        if sec == "intro_band":
            ev.append((bar * 4, root, 7.6, 70))
            continue
        if sec == "coda":
            hit(ev, bar, 0, root, 3.5, 72)
            continue
        if sec == "break":
            hit(ev, bar, 0, root, 2.7 if bar == 67 else 3.4, 80)
            continue
        if sec == "bridge":
            if bar not in slides:
                hit(ev, bar, 0, root, 1.6, 84)
            hit(ev, bar, 2.0, fifth, 0.85, 72)
            if not sliding_next:
                hit(ev, bar, 3.25, approach, 0.6, 76)
            continue
        if sec in ("chorus", "final"):
            pop = 12 if bar % 4 == 2 else 0
            if bar not in slides:
                hit(ev, bar, 0.0, root, 0.62, 88)
            hit(ev, bar, 1.5, third, 0.38, 74)
            hit(ev, bar, 2.25, root + pop, 0.34, 80)
            hit(ev, bar, 3.0, fifth, 0.32, 70)
            if not sliding_next:
                hit(ev, bar, 3.5, approach, 0.4, 78)
            continue
        # Verse, pre, verse 2.
        vel = 84 if sec != "pre" else 86 + (bar - 24) // 2
        if bar not in slides:
            hit(ev, bar, 0.0, root, 0.95, vel)
        hit(ev, bar, 1.5, fifth, 0.38, vel - 12)
        hit(ev, bar, 2.5, third if bar % 2 else root + 12, 0.34, vel - 8)
        if not sliding_next:
            hit(ev, bar, 3.5, approach, 0.38, vel - 6)
    return ev, bends


def build_guitar():
    ev = []
    for bar in list(range(16, 48)) + list(range(68, 76)):
        notes = VOX_MIDI[CHART[bar]]
        order = [notes[0], notes[-1], notes[len(notes) // 2]]
        for beat, n, vel in zip((0.0, 1.5, 2.75), order, (54, 46, 50)):
            hit(ev, bar, beat, n, 0.7, vel, swing=0.05)
    return ev


def build_strings():
    low, high = [], []
    state = [60, 64, 67, 72]
    for bar in range(BARS):
        state = voice_lead(state, CHART[bar], lo=57, hi=79, count=4)
        sec = section(bar)
        if sec == "end":
            if bar == 79:
                for n in state[:2]:
                    low.append((79 * 4, n, 12.0, 72))
                for n in state[2:]:
                    high.append((79 * 4, n, 12.0, 66))
            continue
        if sec in ("intro_solo", "coda"):
            continue
        if sec == "break" and bar < 66:
            continue
        base = {
            "intro_band": 40,
            "verse": 48,
            "pre": 46 + (bar - 24) * 3,
            "chorus": 62,
            "verse2": 38,
            "bridge": 58,
            "break": 42,
            "final": 68,
        }.get(sec, 0)
        if base <= 0:
            continue
        dur = 3.7 if sec != "bridge" else 3.9
        for n in state[:2]:
            low.append((bar * 4, n, dur, base))
        high_ok = sec in ("pre", "chorus", "bridge", "final")
        if high_ok:
            for n in state[2:]:
                # A soft re-bow on beat 2 in the choruses, top voice only.
                high.append((bar * 4, n, dur, base - 4))
    return low, high


def build_flute():
    ev = []
    ev += phrase(16, [
        "R:0.5 A5:0.5 C6:0.5 D6:1.5 C6:0.5 A5:0.5",
        "F5:1 A5:0.5 G5:0.5 F5:2",
        "D5:0.5 G5:1 F5:0.5 D5:2",
        "E5:0.5 G5:0.5 A5:2 G5:1",
    ], vel=78, legato=0.08)
    ev += phrase(24, [
        "D5:0.5 F5:0.5 G5:1 A5:0.5 G5:0.5 F5:1",
        "E5:1 G5:0.5 A5:0.5 B5:1 A5:1",
        "D5:0.5 F5:0.5 Bb5:1.5 A5:0.5 G5:1",
        "G5:0.5 A5:0.5 C6:1.5 Bb5:0.5 G5:1",
        "A5:2 F5:0.5 A5:0.5 D6:1:102",
        "Bb5:1 A5:0.5 G5:0.5 F5:2",
        "E5:0.5 G5:0.5 C6:1.5 B5:0.5 G5:1",
        "A5:0.5 G5:0.5 E5:0.5 D5:0.5 C5:0.5 D5:1.5",
    ], vel=88, legato=0.07)
    hook = [
        "D5:0.75 F5:0.5 E5:0.5 C5:0.25 D5:1 F5:1",
        "A5:0.75 G5:0.25 F5:0.75 E5:0.25 D5:2",
        "D5:0.5 F5:0.5 Bb5:1 A5:0.5 G5:0.5 F5:1",
        "E5:0.5 G5:0.5 E5:0.5 D5:0.5 C5:2",
        "D5:0.5 F5:0.5 A5:1 G5:0.5 F5:0.5 E5:1",
        "G5:0.75 A5:0.25 Bb5:1.5 A5:0.5 G5:1",
        "E5:0.5 G5:0.5 A5:1 G5:0.5 E5:0.5 D5:1",
        "D5:2 C5:0.5 D5:0.5 F5:1",
    ]
    ev += phrase(32, hook, vel=94, legato=0.06)
    ev += phrase(40, [
        "D5:0.5 F5:0.5 A5:0.5 F5:0.5 E5:0.5 D5:0.5 F5:1",
        "A5:1 G5:0.5 E5:0.5 D5:2",
        "F5:0.5 G5:0.5 Bb5:1.5 A5:0.5 F5:1",
        "G5:0.5 E5:0.5 D5:0.5 C5:0.5 D5:2",
        "E5:0.5 A5:1 C6:0.5 A5:0.5 G5:0.5 E5:1",
        "D5:0.5 G5:0.5 Bb5:1 A5:0.5 G5:0.5 D5:1",
        "E5:0.5 G5:0.5 A5:1 G5:0.5 E5:0.5 C#5:1",
        "D5:4",
    ], vel=96, legato=0.06)
    # Flute joins the horn halfway through the bridge, a third above the line.
    ev += phrase(60, [
        "F5:1.5 G5:0.5 F5:0.5 Eb5:0.5 D5:1",
        "Bb4:0.5 D5:0.5 G5:2 F5:1",
        "F5:1 A5:1 F5:2",
        "D5:4",
    ], vel=74, legato=0.08)
    ev += phrase(68, hook[:4], vel=100, legato=0.06)
    ev += phrase(72, [
        "C5:0.5 D5:0.5 F5:1 A5:0.5 C6:0.5 A5:1",
        "Bb5:1 D6:1.5:108 C6:0.5 Bb5:1",
        "A5:0.5 G5:0.5 E5:1 G5:0.5 A5:0.5 C6:1",
        "D6:2:104 A5:0.5 F5:0.5 D5:1",
    ], vel=100, legato=0.06)
    ev += parse_bar(78, "R:2 A5:0.5 F5:0.5 D5:1", vel=70, legato=0.1)
    ev.append((79 * 4, N("D5").degree, 12.0, 78))
    return ev


def build_sax():
    ev = []
    ev += phrase(8, [
        "A4:1 C5:0.5 D5:0.5 F5:1 E5:1",
        "D5:1 C5:0.5 Bb4:0.5 A4:2",
        "Bb4:1 D5:0.5 C5:0.5 Bb4:1 A4:1",
        "E4:1 G4:0.5 A4:0.5 G4:2",
        "Bb4:1.5 A4:0.5 G4:0.5 A4:0.5 Bb4:1",
        "C5:1 Bb4:0.5 A4:0.5 G4:0.5 A4:1.5",
        "A4:0.75 C5:0.5 E5:1 C5:0.5 A4:1.25",
        "G4:0.5 A4:0.5 C#5:1 E5:0.5 D5:0.5 C#5:0.75 R:0.25",
    ], vel=92, legato=0.07)
    ev += phrase(20, [
        "D5:1 F5:0.5 A5:0.5 G5:1 F5:1",
        "G5:1.5 F5:0.5 Eb5:2",
        "F5:0.5 A5:0.5 C6:1.5 A5:0.5 F5:1",
        "E5:0.5 G5:0.5 A5:1 G5:0.5 E5:1 R:0.5",
    ], vel=90, legato=0.07)
    ev += phrase(48, [
        "F4:1.5 A4:0.5 D5:2",
        "R:0.5 C5:0.5 D5:0.5 E5:0.5 F5:1 E5:1",
        "D5:1 Bb4:1 A4:2",
        "G4:0.5 A4:1.5 E4:2",
        "Bb4:1 D5:0.5 C5:0.5 Bb4:2",
        "A4:0.5 C5:0.5 E5:1 D5:0.5 C5:1.5",
        "A4:2 C5:0.5 A4:1.5",
        "E4:1 G4:0.5 A4:0.5 R:0.5 G4:0.5 A4:1",
    ], vel=86, legato=0.08)
    return ev


def double_below(events, bar_from, bar_to, semis=-12, scale=0.92):
    out = []
    for start, pitch, dur, vel in events:
        bar = start / 4.0
        if bar_from <= bar < bar_to:
            out.append((start + 0.02, pitch + semis, dur, max(1, min(127, vel * scale))))
    return out


def build_vibes():
    ev = phrase(48, [
        "R:2 A5:2",
        "E5:1.5 R:2.5",
        "R:2 F5:2",
        "D5:2 R:2",
        "R:0.5 A5:1.5 G5:2",
        "G5:2 E5:2",
        "R:1 E5:3",
        "R:4",
    ], vel=70, legato=0.12)
    # A quiet chord under the breakdown, above the piano arpeggio.
    for bar, symbol in ((64, "Cm9"), (65, "F7")):
        for n in VOX_MIDI[symbol][-2:]:
            ev.append((bar * 4 + 0.5, n + 12, 2.4, 42))
    return ev


def build_horn():
    ev = []
    # Chorus counter-line, under the flute, not doubling it.
    ev += phrase(32, [
        "C4:2 E4:2",
        "F4:1.5 E4:0.5 D4:2",
        "D4:2 F4:2",
        "E4:1.5 D4:0.5 Bb3:2",
        "C4:2 A3:1 C4:1",
        "D4:2 Bb3:2",
        "E4:2 G4:2",
        "F4:4",
    ], vel=64, legato=0.1)
    ev += phrase(56, [
        "Bb4:1.5 C5:0.5 Eb5:2",
        "D5:1 C5:0.5 Bb4:0.5 A4:2",
        "G4:0.5 Bb4:0.5 C5:1 Eb5:0.5 D5:0.5 C5:1",
        "A4:1 C5:1 Bb4:2",
        "D5:1.5 Eb5:0.5 D5:0.5 C5:0.5 Bb4:1",
        "G4:0.5 Bb4:0.5 Eb5:2 D5:1",
        "C5:0.5 D5:0.5 F5:1 Eb5:0.5 D5:0.5 C5:1",
        "Bb4:4",
    ], vel=94, legato=0.08)
    ev += phrase(68, [
        "A4:2 G4:2",
        "F4:2 E4:2",
        "D4:2 F4:2",
        "E4:4",
        "F4:2 A4:2",
        "Bb4:2 A4:2",
        "G4:2 E4:2",
        "D4:4",
    ], vel=76, legato=0.1)
    return ev


def build_drums():
    ev = []
    swing = 0.055

    def kicks(bar, places, vel):
        for b, v in places:
            hit(ev, bar, b, KICK, 0.18, vel * v, swing=swing)

    for bar in range(4, 79):
        sec = section(bar)
        if sec == "end":
            continue
        grow = 1.0
        if sec == "pre":
            grow = 0.85 + (bar - 24) * 0.035
        if sec == "intro_band":
            for i in range(8):
                hit(ev, bar, i * 0.5, TAMB, 0.16, 70 if i % 2 else 52, swing=swing)
            if bar >= 6:
                hit(ev, bar, 1, SIDE, 0.16, 58)
                hit(ev, bar, 3, SIDE, 0.16, 52)
            continue
        if sec == "coda":
            if bar == 76:
                hit(ev, bar, 0, KICK, 0.16, 70)
                hit(ev, bar, 1, SIDE, 0.14, 48)
                hit(ev, bar, 3, SIDE, 0.14, 44)
            if bar < 78:
                for i in (0, 2, 4, 6):
                    hit(ev, bar, i * 0.5, TAMB, 0.14, 60, swing=swing)
            continue
        if sec == "break":
            hit(ev, bar, 0, KICK, 0.16, 64)
            hit(ev, bar, 2, TAMB, 0.14, 70)
            if bar == 67:
                for b, note, vel in (
                    (2.0, TOM_L, 78),
                    (2.5, TOM_M, 88),
                    (3.0, TOM_H, 98),
                    (3.5, TOM_F, 112),
                ):
                    hit(ev, bar, b, note, 0.22, vel, swing=swing)
            continue
        if sec == "bridge":
            hit(ev, bar, 0, KICK, 0.22, 90)
            hit(ev, bar, 2.0, SNARE, 0.2, 96)
            hit(ev, bar, 2.0, KICK, 0.14, 60)
            for b in (0.0, 1.5, 3.5):
                hit(ev, bar, b, TAMB, 0.16, 88, swing=swing)
            hit(ev, bar, 0.0, CONGA_L, 0.2, 48)
            hit(ev, bar, 1.5, CONGA_H, 0.16, 42, swing=swing)
            hit(ev, bar, 3.0, CONGA_L, 0.16, 40)
            continue

        chorus_like = sec in ("chorus", "final")
        if chorus_like:
            kicks(bar, ((0.0, 1.0), (1.5, 0.72), (2.5, 0.8)), 100 if sec == "final" else 94)
            hit(ev, bar, 1.0, SNARE, 0.2, 118 if sec == "final" else 108)
            hit(ev, bar, 3.0, SNARE, 0.2, 108 if sec == "final" else 100)
            hit(ev, bar, 1.0, CLAP, 0.18, 90)
            hit(ev, bar, 3.0, CLAP, 0.18, 78)
            hit(ev, bar, 0.75, SNARE, 0.08, 40, swing=swing)
            hit(ev, bar, 2.75, SNARE, 0.08, 36, swing=swing)
            if bar in (32, 40, 68):
                hit(ev, bar, 0.0, CRASH, 1.6, 88)
        else:
            if bar % 2 == 0:
                kicks(bar, ((0.0, 1.0), (2.5, 0.7)), 90 * grow)
            else:
                kicks(bar, ((0.0, 1.0), (1.5, 0.62), (3.5, 0.5)), 88 * grow)
            stick = SNARE if sec == "pre" else SIDE
            hit(ev, bar, 1.0, stick, 0.16, 80 * grow)
            hit(ev, bar, 3.0, stick, 0.16, 72 * grow)
            hit(ev, bar, 0.75, SIDE, 0.08, 36, swing=swing)
            hit(ev, bar, 2.75, SIDE, 0.08, 32, swing=swing)
        for i in range(8):
            accent = 108 if i % 2 else 78
            if i in (2, 6):
                accent = 120
            hit(ev, bar, i * 0.5, TAMB, 0.14, accent * (1.05 if chorus_like else 0.9), swing=swing)
            if i % 2 == 1:
                hit(ev, bar, i * 0.5, HAT, 0.1, 127, swing=swing)
        if bar in (15, 23, 39, 47, 55, 75):
            hit(ev, bar, 3.5, TRI, 0.7, 78, swing=swing)
        if bar == 31:
            for i, b in enumerate((2.0, 2.5, 3.0, 3.25, 3.5, 3.75)):
                hit(ev, bar, b, SNARE, 0.12, 70 + i * 8)
        if bar == 47:
            hit(ev, bar, 3.0, SNARE, 0.12, 80)
            hit(ev, bar, 3.5, SNARE, 0.12, 96, swing=swing)
    hit(ev, 79, 0.0, TRI, 1.2, 60)
    softened = []
    for start, pitch, dur, vel in ev:
        if pitch == KICK:
            vel = vel * 0.78
        softened.append((start, pitch, dur, vel))
    return softened


def build_harp():
    ev = []
    for bar in (4, 32, 40, 68):
        pcs = PCS[CHART[bar]]
        m = near(pcs[0], 50)
        for i in range(8):
            pc = pcs[i % len(pcs)]
            cand = m + ((pc - m) % 12)
            if cand < m:
                cand += 12
            if cand > 76:
                cand -= 12
            ev.append((bar * 4 + i * 0.5, cand, 0.85, 50 if i < 6 else 42))
            m = min(cand + 3, 74)
    return ev


def build_celesta():
    ev = []
    for bar, vel in ((4, 52), (32, 56), (68, 60)):
        ev += [
            (bar * 4 + 0.0, N("D6").degree, 0.7, vel),
            (bar * 4 + 0.75, N("A5").degree, 0.55, vel - 6),
            (bar * 4 + 1.4, N("F5").degree, 1.4, vel - 8),
        ]
    # Slower, during the ritard.
    ev += [
        (80 * 4 + 0.0, N("D6").degree, 1.4, 46),
        (80 * 4 + 1.6, N("A5").degree, 1.2, 40),
        (81 * 4 + 0.2, N("F5").degree, 2.2, 38),
        (81 * 4 + 2.4, N("D6").degree, 1.5, 34),
    ]
    return ev


def build_pad():
    ev = []
    state = [52, 59]
    for bar in range(0, 79):
        sec = section(bar)
        vel = {
            "intro_solo": 0,
            "intro_band": 50,
            "verse": 54,
            "pre": 60,
            "chorus": 58,
            "verse2": 0,
            "bridge": 66,
            "break": 0,
            "final": 62,
            "coda": 44,
            "end": 0,
        }[sec]
        pcs = PCS[CHART[bar]]
        root = pcs[0]
        colors = [p for p in pcs if p != root] or pcs
        # Keep the pad in one warm octave. Chasing the previous note
        # ratchets upward across a long form.
        parked = []
        for i in range(2):
            m = near(colors[i % len(colors)], 56 if i == 0 else 63)
            if m < 50:
                m += 12
            if m > 67:
                m -= 12
            parked.append(m)
        state = parked
        if vel <= 0:
            continue
        already = (
            bar > 0
            and bar % 2 == 1
            and CHART[bar] == CHART[bar - 1]
            and section(bar - 1) == sec
        )
        if already:
            continue
        holds_next = (
            bar + 1 < 79
            and bar % 2 == 0
            and CHART[bar + 1] == CHART[bar]
            and section(bar + 1) == sec
        )
        dur = 7.5 if holds_next else 3.55
        for n in state:
            ev.append((bar * 4, n, dur, vel))
    for n in (N("D3").degree, N("A3").degree, N("F3").degree):
        ev.append((79 * 4, n, 12.0, 64))
    return ev


def cc(track, channel, control, value, start=0.0):
    return event(
        "control_change",
        track=track,
        start_time=start,
        channel=channel,
        control=control,
        value=int(value),
    )


def main():
    piano = build_piano()
    rhodes = build_rhodes()
    bass_ev, bends = build_bass()
    guitar = build_guitar()
    low, high = build_strings()
    flute = build_flute()
    sax = build_sax()
    sax += double_below(flute, 40, 48, scale=0.9)
    sax += double_below(flute, 68, 76, scale=0.95)
    vibes = build_vibes()
    horn = build_horn()
    drums = build_drums()
    harp = build_harp()
    celesta = build_celesta()
    pad = build_pad()

    parts = [
        ("Piano", piano, "Acoustic Grand Piano", 0, 46, 98),
        ("Rhodes", rhodes, "Electric Piano 1", 1, 60, 108),
        ("Bass", bass_ev, "Fretless Bass", 2, 50, 54),
        ("Guitar", guitar, "Acoustic Guitar (nylon)", 3, 84, 84),
        ("Strings low", low, "String Ensemble 1", 4, 28, 100),
        ("Strings high", high, "String Ensemble 1", 5, 78, 114),
        ("Flute", flute, "Flute", 6, 32, 116),
        ("Sax", sax, "Alto Sax", 7, 70, 118),
        ("Vibes", vibes, "Vibraphone", 8, 24, 100),
        ("Horn", horn, "French Horn", 10, 58, 112),
        ("Drums", drums, 1, 9, 50, 104),
        ("Harp", harp, "Orchestral Harp", 11, 20, 80),
        ("Celesta", celesta, "Celesta", 12, 80, 72),
        ("Pad", pad, "Pad 2 (warm)", 13, 50, 74),
    ]

    tracks = []
    messages = []
    reverb = {
        "Piano": 56, "Rhodes": 70, "Bass": 18, "Guitar": 60,
        "Strings low": 90, "Strings high": 90, "Flute": 72, "Sax": 58,
        "Vibes": 68, "Horn": 70, "Drums": 28, "Harp": 64,
        "Celesta": 60, "Pad": 100,
    }
    for index, (name, events, inst, channel, _pan, _vol) in enumerate(parts):
        ch = events_to_chord(events)
        if name == "Bass":
            ch.pitch_bends = bends
        if name == "Piano":
            ch.tempos = [
                tempo(84, start_time=79),
                tempo(72, start_time=80),
                tempo(60, start_time=81),
            ]
        tracks.append(ch)
        messages.append(cc(index, channel, 91, reverb[name]))
        print(f"{name:14} notes={len(ch.notes):4}  end_beat={ch._end_beat:7.2f}")

    song = piece(
        tracks=tracks,
        instruments=[inst for _n, _e, inst, _c, _p, _v in parts],
        bpm=BPM,
        channels=[channel for _n, _e, _i, channel, _p, _v in parts],
        track_names=[name for name, *_ in parts],
        pan=[[pan(p)] for _n, _e, _i, _c, p, _v in parts],
        volume=[[volume(v, mode="value")] for _n, _e, _i, _c, _p, v in parts],
        other_messages=messages,
        name="Lanterns on the Blackwater",
    )
    write(song, name=MID_PATH, bpm=BPM)
    print("wrote", MID_PATH)


if __name__ == "__main__":
    main()
