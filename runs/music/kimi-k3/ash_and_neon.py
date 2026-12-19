#!/usr/bin/env python3
"""
"Ash & Neon" — a ~3:15 cinematic darksynth / post-rock hybrid in G minor,
composed and arranged with musicpy.

Structure (130 BPM, 4/4):
  Intro      (8 bars)   : slow attack, EP arps + atmosphere pad, pulse bass
  Verse      (8 bars)   : + tight drums, motif A (rhodes)
  Pre-chorus (4 bars)   : harmonic lift (Gm -> Bb -> C -> Eb), open hats
  Chorus     (8 bars)   : full band, lead motif B
  Verse 2    (8 bars)   : motif A reharmonized, answering muted trumpet
  Pre 2      (4 bars)   : rising, crash at end
  Chorus 2   (8 bars)   : motif B an octave up, octave lead
  Post-chorus(4 bars)   : half-tempo cinematic break (F, Ebmaj7(no3), Cm9, Gm add9)
  Guitar     (8 bars)   : slow pitch-bend lead over the band
  Bridge     (8 bars)   : stripped EP + trumpet counter-line, drums return halfway
  Build      (4 bars)   : 16th-note snare crescendo, tempo pushes 130 -> 138
  Final      (12 bars)  : everything, lead +8va + octave layer, ritardando outro
  Coda       (2 bars)   : Gm add9 unison hit, ring-out
"""
import random
import os

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from musicpy import *

random.seed(42)

# ---------------------------------------------------------------- constants
BPM = 112
SB = 60.0 / BPM            # seconds per beat (musicpy duration unit = 1 bar = 4 beats)
S8 = 1 / 8                 # 8th-note grid, in bars
V = 1 / 32                 # 32nd-note value, in bars
ED6 = 1 / 16 * 1.5         # dotted-16th value

CH = dict(ep=0, pad=1, bass=2, strings=3, gtr=4, lead=5, drums=9, brass=6)

def I(name):
    return database.INSTRUMENTS[name]

INST = dict(
    ep=I('Electric Piano 1'),
    pad=I('FX 4 (atmosphere)'),
    bass=I('Electric Bass (finger)'),
    strings=I('String Ensemble 1'),
    gtr=I('Overdriven Guitar'),
    lead=I('Distortion Guitar'),
    brass=I('Muted Trumpet'),
)

# ------------------------------------------------------------ note helpers
def hn(p, d, v, ch, swing=False):
    """Humanized note: pitch string, duration (bars), velocity, channel."""
    dur = d * random.uniform(0.90, 1.0)
    vol = max(1, min(127, int(v * random.uniform(0.94, 1.06))))
    return to_note(p, duration=dur, volume=vol, channel=ch)

def H(p, d, v, ch, swing=False):
    """Drum note (deterministic duration, jittered velocity)."""
    return to_note(p, duration=d, volume=max(1, min(127, int(v * random.uniform(0.94, 1.06)))), channel=ch)

def gh(p, d, v, ch):
    """Chord note with slightly shortened gate (avoid mud)."""
    return hn(p, d * 0.97, v, ch)

# ------------------------------------------------------------ harmonic bed
# progression (semitone offsets from G) with a voicing per song section
_PROG = [0, -2, 3, -4]                      # Gm  Eb  Bb  F
_PROG_PRE = [0, -2, 5, 3]                  # Gm  Eb  C   Bb
_PROG_BREAK = [5, 3, -4, 0]                # F   Eb  Cm  Gm
_PROG_BRIDGE = [0, 5, -2, 3]               # Gm  C   Eb  Bb
_PROG_OUT = [0, 5, 3, -2]                  # Gm  C   Bb  Eb

_VOIC = {
    'intro':  [[0, 7, 10, 15], [0, 7, 12, 15], [0, 7, 10, 14], [0, 7, 12, 16]],
    'verse':  [[0, 7, 10, 15], [0, 7, 12, 15], [0, 7, 10, 14], [0, 7, 12, 16]],
    'pre':    [[0, 7, 10, 14], [0, 7, 12, 15], [0, 4, 7, 12],  [0, 5, 9, 14]],
    'chorus': [[0, 7, 10, 14], [0, 7, 12, 15], [0, 7, 10, 14], [0, 7, 12, 16]],
    'break':  [[0, 5, 9, 14],  [0, 7, 11, 14], [0, 7, 10, 14], [0, 7, 10, 14]],
    'bridge': [[0, 7, 10, 14], [0, 4, 7, 12],  [0, 7, 12, 15], [0, 5, 9, 14]],
    'out':    [[0, 7, 10, 14], [0, 4, 7, 12],  [0, 5, 9, 14],  [0, 7, 12, 15]],
    'final':  [[0, 7, 10, 14], [0, 4, 7, 12],  [0, 5, 9, 14],  [0, 7, 12, 15]],
}

def _pitch(root_deg, off):
    d = root_deg + off
    return database.standard_reverse[d % 12] + str(d // 12 - 1)

def chords_for(prog, kind, ch, vol, dur=1.0):
    """One chord per bar (mid-high voicing)."""
    out = []
    for i, root in enumerate(prog):
        rd = database.standard['G'] + 12 * 5 + root      # around G4 register base
        vo = _VOIC[kind][i % 4]
        out.append(norm(chord([gh(_pitch(rd, o), dur, vol, ch) for o in vo]), 1.0))
    return sq(out)

def lowchords(prog, kind, ch, vol, dur=1.0):
    """One chord per bar (low voicing for EP/guitar power stabs)."""
    out = []
    for i, root in enumerate(prog):
        rd = database.standard['G'] + 12 * 3 + root      # G3-ish register base
        vo = _VOIC[kind][i % 4]
        out.append(norm(chord([gh(_pitch(rd, o), dur, vol, ch) for o in vo]), 1.0))
    return sq(out)

def padchords(prog, kind, ch, vol):
    """Whole-bar lush pad chords in a mid register."""
    out = []
    for i, root in enumerate(prog):
        rd = database.standard['G'] + 12 * 4 + root      # G4-ish register base
        vo = _VOIC[kind][i % 4]
        out.append(norm(chord([gh(_pitch(rd, o), 0.97, vol, ch) for o in vo]), 1.0))
    return sq(out)

def rep(ch, n):
    return concat([ch] * n, mode='+')

def norm(c, bars):
    """Force a chord's span (sum of intervals) to exactly `bars` bars.

    Simultaneous whole-bar chords have all-zero intervals (span 0); timed
    patterns may over/undershoot.  We stretch the final interval so the
    section lands on its bar boundary; notes already on the grid are untouched.
    """
    cur = sum(c.interval)
    diff = bars - cur
    if abs(diff) < 1e-9:
        return c
    if c.interval:
        c.interval[-1] = c.interval[-1] + diff
    else:
        c.interval = [bars]
    return c


def sq(chs):
    """True sequential append of a list of chords (pure interval concat)."""
    out = chs[0]
    for c in chs[1:]:
        out = out.add(c, mode='tail')
    return out

def cat(*chs):
    """Sequential join (appends each chord after the running total span)."""
    return sq(list(chs))

# ------------------------------------------------------------- generators
def ep_arp(prog, kind, vol=64):
    """16th-note arpeggio through each chord's voicing (4 notes x 4)."""
    bars = []
    for i, root in enumerate(prog):
        rd = database.standard['G'] + 12 * 5 + root
        seq = _VOIC[kind][i % 4] * 4
        bars.append(norm(chord([hn(_pitch(rd, o), ED6 if j % 4 == 0 else 1 / 16, vol, CH['ep'])
                                for j, o in enumerate(seq)],
                               interval=[ED6] + [1 / 16] * 15), 1.0))
    return sq(bars)

def bass_line(prog, style, vol=100):
    """Bass patterns, one bar per chord."""
    bars = []
    for root in prog:
        d3 = database.standard['G'] + 12 * 2 + root      # around G2
        p5 = _pitch(d3, 7)
        p8 = _pitch(d3, 12)
        r = _pitch(d3, 0)
        if style == 'pulse':       # straight 8ths, root
            seq = chord([H(r, V, vol, CH['bass'])] * 8, interval=[V] * 8)
        elif style == 'verse':     # r . r r . . r5 r
            seq = [H(r, ED6, vol, CH['bass']), H(r, V, vol - 6, CH['bass']),
                   H(r, V, vol, CH['bass']), H(p5, V, vol - 8, CH['bass']),
                   H(r, V, vol, CH['bass'])]
            seq = chord(seq, interval=[ED6, V * 2, V * 3, V, V])
        elif style == 'chorus':    # driving 8ths root root root5 root8 ...
            seq = chord([H(r, V, vol, CH['bass']), H(r, V, vol - 8, CH['bass']),
                         H(p5, V, vol - 4, CH['bass']), H(r, V, vol - 8, CH['bass']),
                         H(p8, V, vol - 2, CH['bass']), H(r, V, vol - 8, CH['bass']),
                         H(p5, V, vol - 4, CH['bass']), H(r, V, vol - 10, CH['bass'])],
                        interval=[V] * 8)
        else:                      # 'half': dotted-half + quarter pickup
            seq = chord([H(r, 3 / 4, vol, CH['bass']), H(p5, 1 / 4, vol - 6, CH['bass'])],
                        interval=[3 / 4, 1 / 4])
        bars.append(norm(seq, 1.0))
    return sq(bars)

def strings_hold(prog, kind, vol=62):
    """Half-note string chords (high register)."""
    out = []
    for i, root in enumerate(prog):
        rd = database.standard['G'] + 12 * 5 + root
        vo = _VOIC[kind][i % 4]
        half = chord([gh(_pitch(rd, o), 0.48, vol, CH['strings']) for o in vo])
        out.append(norm(cat(half, half), 1.0))
    return sq(out)

def gtr_power(prog, style, vol=90):
    """Overdriven guitar: whole-note walls or 8th-note power-chord stabs."""
    bars = []
    for i, root in enumerate(prog):
        rd = database.standard['G'] + 12 * 3 + root      # G3 register
        tones = [0, 7, 12, 15] if style != 'sus' else [0, 7, 12, 17]
        if style in ('wall', 'sus'):
            bars.append(norm(chord([gh(_pitch(rd, o), 0.96, vol, CH['gtr']) for o in tones]), 1.0))
        elif style == 'stab':      # . x . x . x x .  8th stabs on offbeats
            notes, ivs = [], []
            for pos, vv in [(S8, vol), (3 * S8, vol - 4), (5 * S8, vol), (6 * S8, vol - 2)]:
                notes += [gh(_pitch(rd, o), V * 0.95, vv, CH['gtr']) for o in tones]
                ivs += [pos] * len(tones)
            bars.append(norm(chord(notes, interval=ivs), 1.0))
        else:                      # 'choke': two hard hits per bar
            notes, ivs = [], []
            for pos, vv in [(0, vol), (6 * S8, vol - 6)]:
                notes += [gh(_pitch(rd, o), S8, vv, CH['gtr']) for o in tones]
                ivs += [pos] * len(tones)
            bars.append(norm(chord(notes, interval=ivs), 1.0))
    return sq(bars)

# ------------------------------------------------------------------ drums
def _dr(n, v, d=V):
    return H(n, d, v, CH['drums'])

def place(notes_list, positions):
    """One chord from a flat note list at grid positions (interval[i]=positions[i])."""
    return chord(notes_list, interval=list(positions))

def drum_intro(bars=4):
    """Hats only + kick pickup, building."""
    out = []
    for b in range(bars):
        vol = 40 + b * 8
        bar = norm(chord([_dr('A#2', vol)] * 8, interval=[V] * 8), 1.0)
        if b == bars - 1:
            bar = bar | place([_dr('B0', 96), _dr('B0', 90)], [6 * S8, 7 * S8])
            bar = norm(bar, 1.0)
        out.append(bar)
    return sq(out)

def drum_verse(nbars=8):
    """Pop groove: K on 1 & the and-of-2, S on 2 & 4, ghost kicks, hats 8ths."""
    out = []
    for b in range(nbars):
        bar = chord([_dr('A#2', 52)] * 8, interval=[V] * 8)
        hits = [_dr('B0', 100), _dr('D2', 88), _dr('B0', 78), _dr('B0', 96), _dr('D2', 90)]
        bar |= place(hits, [0, 2 * S8, 3 * S8, 4 * S8, 6 * S8])
        out.append(norm(bar, 1.0))
    return sq(out)

def drum_pre(nbars=4, crash_end=False):
    """Verse groove with open hats on offbeats."""
    out = []
    for b in range(nbars):
        bar = chord([_dr('A#2', 56), _dr('C#3', 64), _dr('A#2', 58), _dr('C#3', 66),
                     _dr('A#2', 56), _dr('C#3', 64), _dr('A#2', 58), _dr('C#3', 68)],
                    interval=[V] * 8)
        hits = [_dr('B0', 102), _dr('D2', 90), _dr('B0', 80), _dr('B0', 98), _dr('D2', 92)]
        bar |= place(hits, [0, 2 * S8, 3 * S8, 4 * S8, 6 * S8])
        out.append(norm(bar, 1.0))
    if crash_end:
        out[-1] |= place([_dr('A2', 104, S8)], [4 * S8])
    return sq(out)

def drum_chorus(nbars=8):
    """Big chorus: kick 4-floor w/ syncopation, snare 2&4, open offbeat hats."""
    out = []
    for b in range(nbars):
        hats = [_dr('A#2', 62), _dr('C#3', 72), _dr('A#2', 64), _dr('C#3', 74),
                _dr('A#2', 62), _dr('C#3', 72), _dr('A#2', 66), _dr('C#3', 76)]
        bar = chord(hats, interval=[V] * 8)
        hits = [_dr('C#2', 106), _dr('B0', 104), _dr('D2', 98), _dr('B0', 92),
                _dr('B0', 102), _dr('B0', 84), _dr('D2', 100), _dr('B0', 88)]
        bar |= place(hits, [0, 0, 2 * S8, 3 * S8, 4 * S8, 5 * S8, 6 * S8, 7 * S8])
        if b == nbars - 1:         # turn-around fill
            fill = [_dr('D2', 92), _dr('D2', 84), _dr('A#2', 80), _dr('F2', 96)]
            bar |= place(fill, [4 * S8, 5 * S8, 6 * S8, 7 * S8])
        out.append(norm(bar, 1.0))
    return sq(out)

def drum_break(nbars=4):
    """Half-tempo break: toms, kick, hats; last bar fills into the solo."""
    out = []
    for b in range(nbars):
        if b < 3:
            bar = chord([_dr('B0', 100), _dr('A#2', 46), _dr('D2', 70), _dr('A#2', 44),
                         _dr('B0', 88), _dr('A#2', 46), _dr('F2', 74), _dr('A#2', 48)],
                        interval=[2 * V] * 8)
            out.append(norm(bar, 1.0))
        else:
            seq = [_dr('D2', 88), _dr('A#2', 82), _dr('F2', 90), _dr('D2', 96),
                   _dr('B0', 100), _dr('B0', 92)]
            bar = place(seq, [0, S8, 2 * S8, 3 * S8, 5 * S8, 6 * S8])
            out.append(norm(bar, 1.0))
    return sq(out)

def drum_solo(nbars=8):
    """Ride-pattern groove under the guitar lead."""
    out = []
    for b in range(nbars):
        ride = [_dr('C#3', 66) if i % 2 else _dr('F#2', 60) for i in range(8)]
        bar = chord(ride, interval=[V] * 8)
        hits = [_dr('B0', 104), _dr('D2', 96), _dr('B0', 90), _dr('B0', 100), _dr('D2', 98)]
        bar |= place(hits, [0, 2 * S8, 3 * S8, 4 * S8, 6 * S8])
        if b == nbars - 1:
            bar |= place([_dr('D2', 92), _dr('A#2', 86), _dr('F2', 94)], [4 * S8, 5 * S8, 6 * S8])
        out.append(norm(bar, 1.0))
    return sq(out)

def drum_bridge(nbars=4):
    """Sparse re-entry after the stripped half."""
    out = []
    for b in range(nbars):
        bar = chord([_dr('A#2', 50)] * 8, interval=[V] * 8)
        bar |= place([_dr('B0', 96), _dr('D2', 82), _dr('B0', 92)], [0, 4 * S8, 6 * S8])
        out.append(norm(bar, 1.0))
    return sq(out)

def drum_build(nbars=4):
    """16th-note snare crescendo with kick quarters."""
    out = []
    for b in range(nbars):
        sn = [_dr('D2', 52 + b * 10 + (i % 4) * 3) for i in range(16)]
        bar = chord(sn, interval=[V / 2] * 16)
        bar |= chord([_dr('B0', 100)] * 4, interval=[S8 * 2] * 4)
        out.append(norm(bar, 1.0))
    return sq(out)

def drum_outro(nbars=4):
    """Chorus groove stripped down across 4 bars."""
    out = []
    for b in range(nbars):
        bar = chord([_dr('A#2', 58 - b * 6)] * 8, interval=[V] * 8)
        bar |= place([_dr('B0', 100 - b * 8), _dr('D2', 90 - b * 10)], [0, 4 * S8])
        out.append(norm(bar, 1.0))
    return sq(out)

# ----------------------------------------------------------------- melody
def motif_a(ch, vol=80, oct=0):
    """Verse motif over the Gm/Eb/Bb/F cycle (4 bars)."""
    M = [('D5', ED6, 88), ('C5', V, 70), ('A#4', ED6, 84), ('A4', V / 2, 66), ('G4', 3 / 4, 78),
         ('A#4', ED6, 82), ('C5', V, 74), ('D5', 3 / 4, 88),
         ('F5', ED6, 92), ('D5', V, 74), ('C5', ED6, 80), ('A#4', V / 2, 68), ('A4', 3 / 4, 76),
         ('G4', 1.0, 84)]
    c = chord([hn(p, d, v, ch) for p, d, v in M],
              interval=[ED6, V, ED6, V / 2, 3 / 4, ED6, V, 3 / 4,
                        ED6, V, ED6, V / 2, 3 / 4, 1.0])
    c.interval[-1] += 4.0 - sum(c.interval)     # final held note rings to the 4-bar mark
    return c

def answer_trumpet(ch):
    """Muted-trumpet answers in verse 2 gaps."""
    seg1 = chord([hn('G4', ED6, 66, ch), hn('A4', V, 62, ch), hn('A#4', 1 / 4, 70, ch)],
                 interval=[ED6, V, 1 / 4])
    seg2 = chord([hn('D5', ED6, 68, ch), hn('C5', V, 62, ch), hn('A#4', S8, 66, ch), hn('A4', 1 / 4, 60, ch)],
                 interval=[ED6, V, S8, 1 / 4])
    ans = seg1 | 3.25                      # answer 1, then rest into bar 8
    ans = cat(ans, seg2)                   # answer 2 (starts at bar 8)
    return ans | 4.0                       # leading rest: enters at bar 4 of the verse

def motif_b(ch, vol=92, oct=0):
    """Chorus motif — the hook (3 bars)."""
    M = [('G5', S8, 96), ('A5', S8, 90), ('A#5', ED6, 98), ('A5', V, 82), ('G5', 1 / 4, 92),
         ('F5', S8, 88), ('G5', S8, 90), ('D5', 3 / 4, 96),
         ('D5', S8, 84), ('F5', S8, 86), ('G5', ED6, 94), ('F5', V, 80), ('D5', 1 / 4, 88),
         ('C5', S8, 82), ('D5', S8, 86), ('A#4', 3 / 4, 92)]
    c = chord([hn(p, d, v, ch) + 12 * oct for p, d, v in M],
              interval=[S8, S8, ED6, V, 1 / 4, S8, S8, 3 / 4,
                        S8, S8, ED6, V, 1 / 4, S8, S8, 3 / 4])
    c.interval[-1] += 3.0 - sum(c.interval)     # final held note rings to the 3-bar mark
    return c

def chorus_tail(ch, vol=90):
    """Final bar of each chorus: descent into the turnaround (1 bar)."""
    M = [('G5', S8, vol), ('F5', S8, vol - 6), ('D5', S8, vol - 2), ('F5', S8, vol - 8),
         ('C5', 1 / 2, vol - 4)]
    return chord([hn(p, d, v, ch) for p, d, v in M],
                 interval=[S8, S8, S8, S8, 1 / 2])

def gtr_solo(ch, start_bar):
    """Distortion lead with slow pitch bends. start_bar kept for reference; bends are section-relative."""
    start_bar = 0.0
    seg1 = chord([hn('G5', 3 / 4, 96, ch), hn('A#5', 1 / 4, 92, ch)],
                 interval=[3 / 4, 1 / 4])
    seg2 = chord([hn('D6', 1 / 2, 100, ch), hn('C6', 1 / 4, 92, ch), hn('A#5', 1 / 4, 90, ch)],
                 interval=[1 / 2, 1 / 4, 1 / 4])
    seg3 = chord([hn('G5', 3 / 4, 96, ch), hn('F5', 1 / 4, 88, ch)],
                 interval=[3 / 4, 1 / 4])
    seg4 = chord([hn('D5', 1.0, 94, ch)], interval=[1.0])
    seg5 = chord([hn('A#4', ED6, 90, ch), hn('C5', V, 84, ch), hn('D5', S8, 88, ch),
                  hn('F5', S8, 90, ch), hn('G5', 1 / 4, 96, ch)],
                 interval=[ED6, V, S8, S8, 1 / 4])
    seg6 = chord([hn('A5', 1 / 2, 96, ch), hn('G5', 1 / 4, 88, ch), hn('F5', 1 / 4, 86, ch)],
                 interval=[1 / 2, 1 / 4, 1 / 4])
    seg7 = chord([hn('G5', 1.0, 92, ch)], interval=[1.0])
    seg8 = chord([hn('G5', S8, 84, ch), hn('A5', S8, 86, ch), hn('A#5', S8, 92, ch),
                  hn('C6', S8, 88, ch), hn('D6', 1 / 2, 98, ch)],
                 interval=[S8, S8, S8, S8, 1 / 2])
    solo = sq([seg1, seg2, seg3, seg4, seg5, seg6, seg7, seg8])
    solo.interval[-1] += 8.0 - sum(solo.interval)   # let the final note ring to the section end
    # slow expressive bends (in bars, relative to piece start)
    solo.pitch_bends = [
        pitch_bend(0, start_bar + 0.0, mode='cents'),
        pitch_bend(150, start_bar + 0.5, mode='cents'),
        pitch_bend(0, start_bar + 0.9, mode='cents'),
        pitch_bend(0, start_bar + 1.0, mode='cents'),
        pitch_bend(-120, start_bar + 1.5, mode='cents'),
        pitch_bend(0, start_bar + 1.9, mode='cents'),
        pitch_bend(0, start_bar + 6.0, mode='cents'),
        pitch_bend(180, start_bar + 6.5, mode='cents'),
        pitch_bend(0, start_bar + 6.9, mode='cents'),
    ]
    return solo

def bridge_trumpet(ch):
    """Counter-line through the stripped bridge."""
    M = [('D5', S8, 72), ('C5', S8, 66), ('A#4', S8, 70), ('G4', 1 / 2, 64),
         ('F4', S8, 66), ('G4', S8, 68), ('A4', 1 / 4, 70), ('C5', 3 / 4, 72),
         ('A#4', ED6, 74), ('A4', V, 66), ('G4', S8, 68), ('F4', 5 / 8, 70),
         ('G4', 1.0, 74)]
    return chord([hn(p, d, v, ch) for p, d, v in M],
                 interval=[S8, S8, S8, 1 / 2, S8, S8, 1 / 4, 3 / 4,
                           ED6, V, S8, 5 / 8, 1.0])

def final_melody(ch, vol=98):
    """Final chorus: motif B octave-up + tail, then a descending outro."""
    body = sq([motif_b(ch, vol, oct=1), chorus_tail(ch, vol - 4) + 12,
               motif_b(ch, vol - 4, oct=1), chorus_tail(ch, vol - 8) + 12])
    outro = chord(
        [hn('A#5', S8, 92, ch), hn('A5', S8, 86, ch), hn('G5', S8, 90, ch), hn('F5', S8, 84, ch),
         hn('D5', 3 / 4, 88, ch), hn('G5', 1.0, 84, ch), hn('G4', 1.25, 72, ch)],
        interval=[S8, S8, S8, S8, 3 / 4, 1.0, 1.25])
    outro.interval[-1] += 12.0 - (sum(body.interval) + sum(outro.interval))  # ring to the end
    return sq([body, outro])

# ================================================================ ASSEMBLY
def build_song():
    T = []   # (chord, instrument, start_bar, track_name)

    # ---- Intro (8 bars) : pad swells, EP arps, pulse bass, hats ----
    T += [(cat(padchords(_PROG, 'intro', CH['pad'], 58), padchords(_PROG, 'intro', CH['pad'], 64)), INST['pad'], 0, 'Atmosphere Pad')]
    T += [(cat(ep_arp(_PROG, 'intro', 58), ep_arp(_PROG, 'intro', 64)), INST['ep'], 0, 'Rhodes EP')]
    T += [(cat(bass_line(_PROG, 'pulse', 96), bass_line(_PROG, 'pulse', 100)), INST['bass'], 0, 'Finger Bass')]
    T += [(cat(drum_intro(4), drum_verse(4)), 1, 0, 'Drums')]

    # ---- Verse 1 (8) : motif A on EP, strings in ----
    T += [(motif_a(CH['ep'], 80), INST['ep'], 8, 'Rhodes EP')]
    T += [(cat(strings_hold(_PROG, 'verse', 58), strings_hold(_PROG, 'verse', 62)), INST['strings'], 8, 'String Ensemble')]
    T += [(cat(bass_line(_PROG, 'verse', 98), bass_line(_PROG, 'chorus', 100)), INST['bass'], 8, 'Finger Bass')]
    T += [(drum_verse(8), 1, 8, 'Drums')]
    T += [(cat(gtr_power(_PROG, 'stab', 82), gtr_power(_PROG, 'stab', 86)), INST['gtr'], 8, 'Overdriven Guitar')]

    # ---- Pre-chorus 1 (4) ----
    T += [(padchords(_PROG_PRE, 'pre', CH['pad'], 62), INST['pad'], 16, 'Atmosphere Pad')]
    T += [(strings_hold(_PROG_PRE, 'pre', 64), INST['strings'], 16, 'String Ensemble')]
    T += [(bass_line(_PROG_PRE, 'chorus', 102), INST['bass'], 16, 'Finger Bass')]
    T += [(drum_pre(4, crash_end=True), 1, 16, 'Drums')]
    T += [(gtr_power(_PROG_PRE, 'stab', 88), INST['gtr'], 16, 'Overdriven Guitar')]
    T += [(ep_arp(_PROG_PRE, 'pre', 62), INST['ep'], 16, 'Rhodes EP')]

    # ---- Chorus 1 (8) ----
    T += [(cat(motif_b(CH['lead'], 90), chorus_tail(CH['lead'], 88)), INST['lead'], 20, 'Distortion Lead')]
    T += [(cat(gtr_power(_PROG, 'wall', 92), gtr_power(_PROG, 'wall', 94)), INST['gtr'], 20, 'Overdriven Guitar')]
    T += [(cat(bass_line(_PROG, 'chorus', 104), bass_line(_PROG, 'chorus', 104)), INST['bass'], 20, 'Finger Bass')]
    T += [(cat(strings_hold(_PROG, 'chorus', 66), strings_hold(_PROG, 'chorus', 68)), INST['strings'], 20, 'String Ensemble')]
    T += [(drum_chorus(8), 1, 20, 'Drums')]
    T += [(cat(padchords(_PROG, 'chorus', CH['pad'], 60), padchords(_PROG, 'chorus', CH['pad'], 62)), INST['pad'], 20, 'Atmosphere Pad')]

    # ---- Verse 2 (8) : motif A + muted trumpet answers ----
    T += [(motif_a(CH['ep'], 82), INST['ep'], 28, 'Rhodes EP')]
    T += [(answer_trumpet(CH['brass']), INST['brass'], 28, 'Muted Trumpet')]
    T += [(cat(strings_hold(_PROG, 'verse', 62), strings_hold(_PROG_PRE, 'pre', 64)), INST['strings'], 28, 'String Ensemble')]
    T += [(cat(bass_line(_PROG, 'verse', 100), bass_line(_PROG_PRE, 'chorus', 102)), INST['bass'], 28, 'Finger Bass')]
    T += [(drum_verse(8), 1, 28, 'Drums')]
    T += [(cat(gtr_power(_PROG, 'stab', 86), gtr_power(_PROG_PRE, 'stab', 88)), INST['gtr'], 28, 'Overdriven Guitar')]
    T += [(cat(padchords(_PROG, 'verse', CH['pad'], 58), padchords(_PROG_PRE, 'pre', CH['pad'], 60)), INST['pad'], 28, 'Atmosphere Pad')]

    # ---- Pre-chorus 2 (4) ----
    T += [(padchords(_PROG_PRE, 'pre', CH['pad'], 64), INST['pad'], 36, 'Atmosphere Pad')]
    T += [(strings_hold(_PROG_PRE, 'pre', 66), INST['strings'], 36, 'String Ensemble')]
    T += [(bass_line(_PROG_PRE, 'chorus', 104), INST['bass'], 36, 'Finger Bass')]
    T += [(drum_pre(4, crash_end=True), 1, 36, 'Drums')]
    T += [(gtr_power(_PROG_PRE, 'stab', 90), INST['gtr'], 36, 'Overdriven Guitar')]
    T += [(ep_arp(_PROG_PRE, 'pre', 64), INST['ep'], 36, 'Rhodes EP')]

    # ---- Chorus 2 (8) : motif B an octave up ----
    T += [(cat(motif_b(CH['lead'], 92, oct=1), chorus_tail(CH['lead'], 90) + 12), INST['lead'], 40, 'Distortion Lead')]
    T += [(cat(gtr_power(_PROG, 'wall', 94), gtr_power(_PROG, 'wall', 96)), INST['gtr'], 40, 'Overdriven Guitar')]
    T += [(cat(bass_line(_PROG, 'chorus', 106), bass_line(_PROG, 'chorus', 106)), INST['bass'], 40, 'Finger Bass')]
    T += [(cat(strings_hold(_PROG, 'chorus', 68), strings_hold(_PROG, 'chorus', 70)), INST['strings'], 40, 'String Ensemble')]
    T += [(drum_chorus(8), 1, 40, 'Drums')]
    T += [(cat(padchords(_PROG, 'chorus', CH['pad'], 62), padchords(_PROG, 'chorus', CH['pad'], 64)), INST['pad'], 40, 'Atmosphere Pad')]

    # ---- Post-chorus break (4) : half-tempo, cinematic ----
    T += [(padchords(_PROG_BREAK, 'break', CH['pad'], 66), INST['pad'], 48, 'Atmosphere Pad')]
    T += [(strings_hold(_PROG_BREAK, 'break', 66), INST['strings'], 48, 'String Ensemble')]
    T += [(bass_line(_PROG_BREAK, 'half', 100), INST['bass'], 48, 'Finger Bass')]
    T += [(drum_break(4), 1, 48, 'Drums')]
    T += [(gtr_power(_PROG_BREAK, 'sus', 88), INST['gtr'], 48, 'Overdriven Guitar')]
    T += [(ep_arp(_PROG_BREAK, 'break', 60), INST['ep'], 48, 'Rhodes EP')]

    # ---- Guitar solo (8) over the break cycle ----
    T += [(gtr_solo(CH['lead'], 52), INST['lead'], 52, 'Distortion Lead')]
    T += [(cat(gtr_power(_PROG_BREAK, 'wall', 92), gtr_power(_PROG_BREAK, 'wall', 92)), INST['gtr'], 52, 'Overdriven Guitar')]
    T += [(cat(bass_line(_PROG_BREAK, 'chorus', 102), bass_line(_PROG_BREAK, 'chorus', 102)), INST['bass'], 52, 'Finger Bass')]
    T += [(drum_solo(8), 1, 52, 'Drums')]
    T += [(cat(strings_hold(_PROG_BREAK, 'break', 64), strings_hold(_PROG_BREAK, 'break', 66)), INST['strings'], 52, 'String Ensemble')]
    T += [(cat(padchords(_PROG_BREAK, 'break', CH['pad'], 62), padchords(_PROG_BREAK, 'break', CH['pad'], 62)), INST['pad'], 52, 'Atmosphere Pad')]

    # ---- Bridge (8) : stripped EP + trumpet counter-line, drums return halfway ----
    T += [(cat(ep_arp(_PROG_BRIDGE, 'bridge', 66), ep_arp(_PROG_BRIDGE, 'bridge', 70)), INST['ep'], 60, 'Rhodes EP')]
    T += [(bridge_trumpet(CH['brass']), INST['brass'], 62, 'Muted Trumpet')]
    T += [(cat(padchords(_PROG_BRIDGE, 'bridge', CH['pad'], 60), padchords(_PROG_BRIDGE, 'bridge', CH['pad'], 64)), INST['pad'], 60, 'Atmosphere Pad')]
    T += [(cat(bass_line(_PROG_BRIDGE, 'half', 98), bass_line(_PROG_BRIDGE, 'chorus', 102)), INST['bass'], 60, 'Finger Bass')]
    T += [(drum_bridge(4), 1, 64, 'Drums')]
    T += [(cat(strings_hold(_PROG_BRIDGE, 'bridge', 60), strings_hold(_PROG_BRIDGE, 'bridge', 64)), INST['strings'], 60, 'String Ensemble')]

    # ---- Build (4) : snare crescendo, tempo push 130 -> 138 ----
    T += [(drum_build(4), 1, 68, 'Drums')]
    T += [(strings_hold(_PROG_PRE, 'pre', 68), INST['strings'], 68, 'String Ensemble')]
    T += [(padchords(_PROG_PRE, 'pre', CH['pad'], 66), INST['pad'], 68, 'Atmosphere Pad')]
    T += [(bass_line(_PROG_PRE, 'chorus', 106), INST['bass'], 68, 'Finger Bass')]
    T += [(gtr_power(_PROG_PRE, 'choke', 92), INST['gtr'], 68, 'Overdriven Guitar')]

    # ---- Final chorus (12) : everything, then ritardando outro ----
    T += [(final_melody(CH['lead'], 98), INST['lead'], 72, 'Distortion Lead')]
    T += [(cat(gtr_power(_PROG_OUT, 'wall', 96), gtr_power(_PROG_OUT, 'wall', 96), gtr_power(_PROG_OUT, 'wall', 90)), INST['gtr'], 72, 'Overdriven Guitar')]
    T += [(cat(bass_line(_PROG_OUT, 'chorus', 108), bass_line(_PROG_OUT, 'chorus', 108), bass_line(_PROG_OUT, 'pulse', 100)), INST['bass'], 72, 'Finger Bass')]
    T += [(cat(strings_hold(_PROG_OUT, 'final', 72), strings_hold(_PROG_OUT, 'final', 72), strings_hold(_PROG_OUT, 'final', 66)), INST['strings'], 72, 'String Ensemble')]
    T += [(cat(drum_chorus(8), drum_outro(4)), 1, 72, 'Drums')]
    T += [(cat(padchords(_PROG_OUT, 'final', CH['pad'], 66), padchords(_PROG_OUT, 'final', CH['pad'], 66), padchords(_PROG_OUT, 'final', CH['pad'], 60)), INST['pad'], 72, 'Atmosphere Pad')]
    T += [(cat(ep_arp(_PROG_OUT, 'final', 66), ep_arp(_PROG_OUT, 'final', 66), ep_arp(_PROG_OUT, 'final', 60)), INST['ep'], 72, 'Rhodes EP')]

    # ---- Coda (2) : Gm add9 hit, ring out ----
    coda_ep = chord([gh(p, 1.9, v, CH['ep']) for p, v in
                     [('G3', 92), ('D4', 90), ('A#4', 90), ('A4', 88)]])
    coda_gtr = chord([gh(p, 1.9, v, CH['gtr']) for p, v in
                      [('G2', 98), ('G3', 94), ('D4', 90), ('A#4', 88)]])
    coda_str = chord([gh(p, 1.9, v, CH['strings']) for p, v in
                      [('G4', 88), ('D5', 86), ('A#5', 84)]])
    coda_lead = chord([gh('G5', 1.9, 92, CH['lead'])])
    coda_bass = chord([gh('G1', 1.9, 102, CH['bass']), gh('G2', 1.9, 98, CH['bass'])])
    coda_drum = chord([_dr('C#2', 106, 1.9), _dr('B0', 102, 1.9)])
    T += [(coda_ep, INST['ep'], 84, 'Rhodes EP'), (coda_gtr, INST['gtr'], 84, 'Overdriven Guitar'),
          (coda_str, INST['strings'], 84, 'String Ensemble'), (coda_lead, INST['lead'], 84, 'Distortion Lead'),
          (coda_bass, INST['bass'], 84, 'Finger Bass'), (coda_drum, 1, 84, 'Drums')]

    # (tempo map is applied later via direct MIDI post-processing — musicpy
    #  would otherwise drop or misplace tempo events inside a multi-track piece)

    # stereo placement + channel levels as explicit CC events; each CC goes on
    # the track index of the first track whose notes use that channel
    def _track_of(channel):
        for i, t in enumerate(T):
            if t[0].notes and t[0].notes[0].channel == channel:
                return i
        return 0
    cc_events = [
        event('control_change', track=_track_of(CH['ep']), start_time=0, control=10, value=56, channel=CH['ep']),
        event('control_change', track=_track_of(CH['pad']), start_time=0, control=10, value=64, channel=CH['pad']),
        event('control_change', track=_track_of(CH['bass']), start_time=0, control=10, value=64, channel=CH['bass']),
        event('control_change', track=_track_of(CH['strings']), start_time=0, control=10, value=60, channel=CH['strings']),
        event('control_change', track=_track_of(CH['gtr']), start_time=0, control=10, value=50, channel=CH['gtr']),
        event('control_change', track=_track_of(CH['lead']), start_time=0, control=10, value=78, channel=CH['lead']),
        event('control_change', track=_track_of(CH['brass']), start_time=0, control=10, value=88, channel=CH['brass']),
        event('control_change', track=_track_of(CH['ep']), start_time=0, control=7, value=100, channel=CH['ep']),
        event('control_change', track=_track_of(CH['pad']), start_time=0, control=7, value=88, channel=CH['pad']),
        event('control_change', track=_track_of(CH['bass']), start_time=0, control=7, value=108, channel=CH['bass']),
        event('control_change', track=_track_of(CH['strings']), start_time=0, control=7, value=92, channel=CH['strings']),
        event('control_change', track=_track_of(CH['gtr']), start_time=0, control=7, value=96, channel=CH['gtr']),
        event('control_change', track=_track_of(CH['lead']), start_time=0, control=7, value=100, channel=CH['lead']),
        event('control_change', track=_track_of(CH['brass']), start_time=0, control=7, value=88, channel=CH['brass']),
        event('control_change', track=_track_of(CH['drums']), start_time=0, control=7, value=96, channel=CH['drums']),
    ]
    song = P(tracks=[t[0] for t in T],
             instruments=[t[1] for t in T],
             bpm=BPM,
             start_times=[t[2] for t in T],
             channels=[t[0].notes[0].channel for t in T],
             track_names=[t[3] for t in T],
             other_messages=cc_events)
    write(song, name='ash_and_neon.mid')
    _post_process('ash_and_neon.mid')
    return song


def _post_process(path):
    """Direct mido pass on the written file:
    1. tempo map at true bar positions (build pushes 130->138, rit. into the coda)
    2. velocity ramp across the last 12 bars (final chorus -> ritardando outro)
    3. re-trigger the coda's final held notes with fresh, stronger velocities
    """
    from musicpy import mido
    TPB = 960
    BAR = TPB * 4
    m = mido.MidiFile(path)

    tempo_map = [(0, BPM), (68, 132), (70, 135), (71, 138),
                 (72, 134), (80, 128), (82, 120), (83, 104), (84, 88)]

    def vel_scale(tick):
        bar = tick / BAR
        if bar < 80: return 1.0                       # up through the final chorus
        if bar < 82: return 0.86                      # first ritardando bars
        if bar < 84: return 0.72                      # deeper ritardando
        return 1.05                                   # coda hit: last statement

    # pass 1: rebuild each track as absolute-timed events, scaling velocities
    abs_tracks = []        # per track: list of (abs_tick, order, msg)
    note_ons = []          # (abs_tick, track_idx, channel, note, vel)
    for ti, tr in enumerate(m.tracks):
        abs_tick = 0
        evts = []
        for order, msg in enumerate(tr):
            abs_tick += msg.time
            if msg.type == 'set_tempo':
                continue                                   # we rewrite the tempo map
            if msg.type == 'note_on' and msg.velocity > 0:
                nv = max(1, min(127, int(round(msg.velocity * vel_scale(abs_tick)))))
                msg = msg.copy(velocity=nv)
                note_ons.append((abs_tick, ti, msg.channel, msg.note, nv))
            evts.append((abs_tick, order, msg.copy(time=0)))
        abs_tracks.append(evts)

    # tempo events at absolute bar ticks on track 0
    for bar, bpm in tempo_map:
        abs_tracks[0].append((int(bar * BAR), 10**6,
                              mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(bpm), time=0)))

    # pass 2: sort by absolute tick (stable on original order) and emit deltas
    fixed = []
    for evts in abs_tracks:
        evts.sort(key=lambda e: (e[0], e[1]))
        out = mido.MidiTrack()
        prev = 0
        for tick, _, msg in evts:
            d = int(tick) - prev
            prev = int(tick)
            out.append(msg.copy(time=d))
        fixed.append(out)
    m.tracks = fixed
    m.save(path)


if __name__ == '__main__':
    total_bars = 86
    print(f"total bars: {total_bars}  (~{total_bars * 4 * 60 / BPM:.1f}s at {BPM} BPM before tempo map)")
    build_song()
    print("wrote ash_and_neon.mid")
