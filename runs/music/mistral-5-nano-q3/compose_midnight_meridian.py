"""Midnight Meridian — an original 84-bar synth-pop composition.

Uses musicpy's note/chord/piece API to build a General MIDI arrangement.
Durations in the composition helpers are quarter-note beats; musicpy's
MIDI writer expresses them in whole-note units, so the conversion is / 4.
"""
from pathlib import Path
from musicpy import note, chord, piece, write

OUT_DIR = Path('/home/andrew/.t3/projects/the-dragon-test/runs/music/mistral-5-nano-q3')
OUT_DIR.mkdir(parents=True, exist_ok=True)
MIDI_PATH = OUT_DIR / 'midnight_meridian.mid'
BPM = 92
TOTAL_BARS = 84

# MIDI pitch-class names and octave calculation (MIDI 60 = C4).
PITCH_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def pitch_name(midi):
    return PITCH_NAMES[midi % 12], midi // 12 - 1


def make_chord(events):
    """Turn (start_beat, duration_beats, midi, velocity) events into a chord."""
    events = sorted(events, key=lambda e: (round(e[0], 6), e[2]))
    if not events:
        return chord([])
    notes = []
    intervals = []
    for i, (start, duration, midi, velocity) in enumerate(events):
        name, octave = pitch_name(midi)
        notes.append(note(name, octave, duration=max(0.04, duration) / 4,
                          volume=max(1, min(127, int(velocity)))))
        if i + 1 < len(events):
            intervals.append((events[i + 1][0] - start) / 4)
        else:
            intervals.append(0)
    return chord(notes, interval=intervals, start_time=events[0][0] / 4)


def add(events, start, duration, midi, velocity):
    events.append((start, duration, midi, velocity))


# Voicings are deliberately kept in a comfortable mid-register for GeneralUser GS.
CHORDS = {
    'Dm9':    {'pad': [50, 53, 57, 60, 64], 'bass': 38},
    'Bbmaj7': {'pad': [46, 50, 53, 57],     'bass': 34},
    'Fadd9':  {'pad': [53, 57, 60, 67],     'bass': 41},
    'Cadd9':  {'pad': [48, 52, 55, 62],     'bass': 36},
    'Gm7':    {'pad': [55, 58, 62, 65],     'bass': 43},
    'A7':     {'pad': [57, 61, 64, 67],     'bass': 45},
}
VERSE_PROGRESSION = ['Dm9', 'Bbmaj7', 'Fadd9', 'Cadd9']
CHORUS_PROGRESSION = ['Bbmaj7', 'Fadd9', 'Gm7', 'Cadd9']
PRE_PROGRESSION = ['Gm7', 'A7', 'Dm9', 'Bbmaj7']
BRIDGE_PROGRESSION = ['Dm9', 'Bbmaj7', 'Gm7', 'A7']


def chord_for_bar(bar, section):
    if section in ('verse', 'verse2', 'outro'):
        return VERSE_PROGRESSION[bar % 4]
    if section in ('chorus', 'chorus2', 'final'):
        return CHORUS_PROGRESSION[bar % 4]
    if section == 'pre':
        return PRE_PROGRESSION[bar % 4]
    if section == 'bridge':
        return BRIDGE_PROGRESSION[bar % 4]
    return VERSE_PROGRESSION[bar % 4]


def section_for_bar(bar):
    if bar < 8:
        return 'intro'
    if bar < 24:
        return 'verse'
    if bar < 32:
        return 'pre'
    if bar < 48:
        return 'chorus'
    if bar < 56:
        return 'verse2'
    if bar < 64:
        return 'chorus2'
    if bar < 72:
        return 'bridge'
    if bar < 80:
        return 'final'
    return 'outro'


# Each track is a list of absolute events, measured in quarter-note beats.
pad_events = []
strings_events = []
bass_events = []
arp_events = []
lead_events = []
counter_events = []
bell_events = []
kick_events = []
snare_events = []
hat_events = []

for bar in range(TOTAL_BARS):
    section = section_for_bar(bar)
    chord_name = chord_for_bar(bar, section)
    info = CHORDS[chord_name]
    start = bar * 4

    # Sustained pad: the harmonic bed for the entire song.
    pad_velocity = {
        'intro': 34, 'verse': 40, 'pre': 44, 'chorus': 50,
        'verse2': 38, 'chorus2': 52, 'bridge': 36, 'final': 56,
        'outro': 30,
    }[section]
    if section == 'outro':
        pad_velocity -= (bar - 80) * 5
    for j, midi in enumerate(info['pad']):
        add(pad_events, start, 3.92, midi, pad_velocity - j * 2)

    # String ensemble enters in choruses and the final chorus.
    if section in ('chorus', 'chorus2', 'final'):
        string_velocity = 42 if section != 'final' else 48
        for j, midi in enumerate(info['pad']):
            add(strings_events, start, 3.85, midi + 12, string_velocity - j * 2)

    # Bass enters after the intro, with a half-time bridge and a short outro.
    if section not in ('intro',) or bar >= 4:
        if section != 'outro' or bar < 82:
            root = info['bass']
            if section == 'bridge':
                bass_pattern = [(0, 1.8), (2, 1.8)]
            elif section in ('chorus', 'chorus2', 'final'):
                bass_pattern = [(0, 0.42), (0.75, 0.32), (1.5, 0.42),
                                (2, 0.42), (2.75, 0.32), (3.5, 0.42)]
            else:
                bass_pattern = [(0, 0.75), (1.5, 0.42), (2, 0.75), (3.5, 0.42)]
            for offset, duration in bass_pattern:
                add(bass_events, start + offset, duration, root, 88)
                # A quiet octave-up reinforcement gives the bass presence.
                add(bass_events, start + offset, duration, root + 12, 48)

    # Sixteenth-note arpeggio, with a more open texture in the bridge/outro.
    if section != 'outro' or bar < 82:
        if section == 'intro' and bar < 4:
            pass
        else:
            arp_voicing = [m + 12 for m in info['pad']]
            pattern = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 2, 1, 0, 1, 2, 3]
            if len(arp_voicing) == 4:
                pattern = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 2, 1, 0, 1, 2, 3]
            step_duration = 0.25 if section not in ('bridge', 'outro') else 0.5
            steps = 16 if step_duration == 0.25 else 8
            for k in range(steps):
                idx = pattern[k % len(pattern)] % len(arp_voicing)
                midi = arp_voicing[idx]
                if k % 4 == 3:
                    midi += 12
                velocity = 42 if section not in ('chorus', 'chorus2', 'final') else 50
                if section == 'bridge':
                    velocity = 34
                if section == 'outro':
                    velocity = 28 - (bar - 80) * 4
                add(arp_events, start + k * step_duration, step_duration * 0.82,
                    midi, velocity)

    # Drums: a restrained intro, full groove in verses/choruses, half-time bridge.
    if section != 'intro' or bar >= 4:
        if section != 'outro' or bar < 82:
            if section == 'bridge':
                kick_beats = [0, 2.5]
                snare_beats = [2]
                hat_step = 0.5
            elif section in ('chorus', 'chorus2', 'final'):
                kick_beats = [0, 1.5, 2, 3.5]
                snare_beats = [1, 3]
                hat_step = 0.25
            else:
                kick_beats = [0, 2]
                snare_beats = [1, 3]
                hat_step = 0.5
            for beat in kick_beats:
                add(kick_events, start + beat, 0.12, 36, 104)
            for beat in snare_beats:
                add(snare_events, start + beat, 0.16, 38, 92)
                add(snare_events, start + beat, 0.16, 40, 72)
            hat_count = int(4 / hat_step)
            for k in range(hat_count):
                beat = k * hat_step
                velocity = 48 if k % 2 == 0 else 34
                if section in ('chorus', 'chorus2', 'final'):
                    velocity += 8
                add(hat_events, start + beat, 0.09, 42, velocity)
            if section in ('chorus', 'chorus2', 'final'):
                for beat in [0.5, 1.5, 2.5, 3.5]:
                    add(hat_events, start + beat, 0.18, 46, 42)

# Main verse motif: spacious, syncopated, and repeated with small variations.
def add_verse_motif(events, first_bar, phrases, velocity=72):
    for phrase in range(phrases):
        base = (first_bar + phrase * 4) * 4
        phrase_notes = [
            # bar 0: Dm9
            [(0, 1.0, 74), (1, 0.5, 77), (1.5, 0.5, 76),
             (2, 1.0, 72), (3, 1.0, 69)],
            # bar 1: Bbmaj7
            [(0, 1.0, 70), (1, 0.5, 74), (1.5, 0.5, 77),
             (2, 1.0, 74), (3, 1.0, 72)],
            # bar 2: Fadd9
            [(0, 1.0, 69), (1, 0.5, 72), (1.5, 0.5, 77),
             (2, 1.0, 79), (3, 1.0, 77)],
            # bar 3: Cadd9
            [(0, 1.0, 76), (1, 0.5, 79), (1.5, 0.5, 76),
             (2, 1.0, 74), (3, 1.0, 72)],
        ]
        for local_bar, notes in enumerate(phrase_notes):
            for offset, duration, midi in notes:
                if phrase % 2 and local_bar == 3 and offset == 3:
                    midi += 2
                add(events, base + local_bar * 4 + offset, duration, midi,
                    velocity + (phrase % 2) * 4)


add_verse_motif(lead_events, 8, 4, 72)
add_verse_motif(lead_events, 48, 2, 68)

# The chorus hook is the song's memorable four-bar signature.
def add_chorus_hook(events, first_bar, phrases, velocity=88, octave_double=False):
    for phrase in range(phrases):
        base = (first_bar + phrase * 4) * 4
        hook = [
            [(0, .5, 69), (.5, .5, 74), (1, 1, 77), (2, .5, 76),
             (2.5, .5, 74), (3, 1, 72)],
            [(0, .5, 69), (.5, .5, 72), (1, 1.5, 77), (2.5, .5, 79),
             (3, 1, 81)],
            [(0, .5, 70), (.5, .5, 74), (1, 1, 79), (2, .5, 77),
             (2.5, .5, 74), (3, 1, 70)],
            [(0, .5, 72), (.5, .5, 76), (1, 1.5, 79), (2.5, .5, 76),
             (3, 1, 74)],
        ]
        for local_bar, notes in enumerate(hook):
            for offset, duration, midi in notes:
                # The last phrase lifts the final note for a satisfying turnaround.
                if phrase == phrases - 1 and local_bar == 3 and offset == 3:
                    midi = 76
                add(events, base + local_bar * 4 + offset, duration, midi, velocity)
                if octave_double:
                    add(events, base + local_bar * 4 + offset, duration, midi + 12,
                        velocity - 28)


add_chorus_hook(lead_events, 32, 4, 88)
add_chorus_hook(lead_events, 56, 2, 90)
add_chorus_hook(lead_events, 72, 2, 96, octave_double=True)

# Pre-chorus: an ascending sequence and a rising rhythmic tension.
for bar in range(24, 32):
    section = 'pre'
    chord_name = chord_for_bar(bar, section)
    info = CHORDS[chord_name]
    start = bar * 4
    tones = [m + 12 for m in info['pad']]
    for k in range(8):
        midi = tones[k % len(tones)] + (12 if k >= 4 else 0)
        add(lead_events, start + k * 0.5, 0.42, midi, 66 + (bar - 24) * 2)
    if bar >= 28:
        for k in range(8):
            add(snare_events, start + k * 0.5, 0.1, 38, 48 + (bar - 28) * 10)

# A counter-melody answers the lead in the big choruses.
def add_counter_melody(events, first_bar, phrases, velocity=58):
    for phrase in range(phrases):
        base = (first_bar + phrase * 4) * 4
        for local_bar in range(4):
            chord_name = CHORUS_PROGRESSION[local_bar]
            tones = [m + 12 for m in CHORDS[chord_name]['pad']]
            for k in range(4):
                midi = tones[(k + local_bar) % len(tones)]
                add(events, base + local_bar * 4 + k, 0.75, midi, velocity)


add_counter_melody(counter_events, 32, 4, 54)
add_counter_melody(counter_events, 56, 2, 58)
add_counter_melody(counter_events, 72, 2, 64)

# Celesta/bell motif frames the intro, bridge, and outro.
for bar in list(range(0, 8)) + list(range(64, 72)) + list(range(80, 84)):
    section = section_for_bar(bar)
    chord_name = chord_for_bar(bar, section)
    tones = [m + 24 for m in CHORDS[chord_name]['pad']]
    start = bar * 4
    if section == 'intro':
        pattern = [(0, 1.5, 0), (2, 1.0, 2), (3, 0.75, 1)]
    elif section == 'bridge':
        pattern = [(0, 1.0, 0), (1.5, 0.75, 2), (3, 1.0, 1)]
    else:
        pattern = [(0, 1.5, 0), (2, 1.0, 1), (3, 0.75, 2)]
    for offset, duration, idx in pattern:
        midi = tones[idx % len(tones)]
        velocity = 42 if section != 'outro' else 34 - (bar - 80) * 5
        add(bell_events, start + offset, duration, midi, velocity)

# A few high sparkle notes in the final chorus make the climax feel expansive.
for bar in range(72, 80):
    chord_name = CHORUS_PROGRESSION[bar % 4]
    tones = [m + 24 for m in CHORDS[chord_name]['pad']]
    for k in range(4):
        add(bell_events, bar * 4 + k, 0.35, tones[k % len(tones)], 38)

# Build the piece. Instruments are 1-based GM program numbers in musicpy.
tracks = [
    make_chord(pad_events),
    make_chord(strings_events),
    make_chord(bass_events),
    make_chord(arp_events),
    make_chord(lead_events),
    make_chord(counter_events),
    make_chord(bell_events),
    make_chord(kick_events),
    make_chord(snare_events),
    make_chord(hat_events),
]
instruments = [91, 49, 33, 82, 81, 73, 9, 1, 1, 1]
channels = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
names = ['Warm polysynth pad', 'String ensemble', 'Synth bass', 'Saw arpeggio',
         'Square lead', 'Flute counter-melody', 'Celesta sparkle', 'Kick',
         'Snare', 'Hi-hats']

song = piece(tracks=tracks, instruments=instruments, bpm=BPM,
             channels=channels, track_names=names, name='Midnight Meridian')
write(song, name=str(MIDI_PATH))
print(f'Wrote {MIDI_PATH}')
print(f'Expected musical duration: {TOTAL_BARS * 4 * 60 / BPM:.3f} seconds at {BPM} BPM')
print(f'Tracks: {len(tracks)}; notes: {sum(len(t.notes) for t in tracks)}')
