"""Glasswing — a 29-second miniature for violin, flute and glass.

All musical material is generated with SCAMP in a headless fast-forward session.
The piece is through-composed in ten 4/4 bars: a music-box call wakes a harp,
a modal violin melody gathers a dancing pizzicato pulse, and a ritardando
returns the opening call as a distant, luminous memory.
"""

from pathlib import Path
import re

import numpy as np
from pydub import AudioSegment
from scamp import Envelope, Moment, Session, wait
from render_scamp import render_performance

OUT = Path("/home/andrew/.t3/projects/the-dragon-test/runs/music-scamp/ergo-1.0")
TITLE = "glasswing"
END_BEAT = 40.0

# ---------------------------------------------------------------------------
# Pitch and envelope helpers
# ---------------------------------------------------------------------------

_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def n(name):
    """MIDI note number from a name such as D5, Bb2, or F#4."""
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d+)", name)
    if not m:
        raise ValueError(name)
    letter, accidental, octave = m.groups()
    pc = _PC[letter.upper()] + (1 if accidental == "#" else -1 if accidental == "b" else 0)
    return 12 * (int(octave) + 1) + pc


def adsr(volume, duration, attack=0.08, release=0.24, sustain=0.84, curve=2.0):
    """A soft-edged, breath-like volume envelope whose segments sum to duration."""
    a = min(attack, duration * 0.28)
    r = min(release, duration * 0.38)
    middle = max(0.001, duration - a - r)
    return Envelope(
        [0.001, volume, volume * sustain, 0.001],
        [a, middle, r],
        curve_shapes=[-curve, 0, curve],
    )


def glass_envelope(volume, duration):
    """Quick bloom followed by the natural-looking decay of a struck/plucked note."""
    a = min(0.025, duration * 0.1)
    bloom = max(0.01, duration * 0.22)
    tail = max(0.01, duration - a - bloom)
    return Envelope(
        [0.001, volume, volume * 0.48, 0.001],
        [a, bloom, tail],
        curve_shapes=[-3, 1.5, 2.5],
    )


def voice_pitch(pitch, duration, scoop=False, vibrato_depth=0.045):
    """A sung pitch: tiny optional scoop, delayed vibrato, and a settled release."""
    if duration < 0.62:
        if scoop:
            return Envelope(
                [pitch - 0.10, pitch, pitch],
                [duration * 0.24, duration * 0.76],
                curve_shapes=[-2, 0],
            )
        return pitch

    times = [0.0]
    levels = [pitch - 0.10 if scoop else pitch]

    settle = min(0.18, duration * 0.22)
    times.append(settle)
    levels.append(pitch)

    if duration >= 0.9:
        vib_start = min(0.42, duration * 0.35)
        if vib_start > settle + 0.04:
            times.append(vib_start)
            levels.append(pitch)
        step = 0
        while vib_start + (step + 1) * 0.29 < duration - 0.20:
            times.append(vib_start + (step + 1) * 0.29)
            decay = max(0.45, 1.0 - step * 0.055)
            direction = 1 if step % 2 == 0 else -1
            levels.append(pitch + direction * vibrato_depth * decay)
            step += 1

    times.append(duration)
    levels.append(pitch)
    durations = np.diff(times).tolist()
    return Envelope(levels, durations)


def glide_pitch(start, end, duration, hold=0.58):
    """Hold, then make a smooth, timed glissando to the next structural pitch."""
    h = max(0.05, min(hold * duration, duration - 0.10))
    return Envelope(
        [start, start, end, end],
        [0.04, max(0.01, h - 0.04), duration - h],
        curve_shapes=[0, -1.5, 0],
    )


def add_voice(events, start, duration, pitch, volume, *, scoop=False,
              glide_to=None, vibrato_depth=0.045, final=False):
    if isinstance(pitch, str):
        pitch = n(pitch)
    if glide_to is not None:
        if isinstance(glide_to, str):
            glide_to = n(glide_to)
        pitch_obj = glide_pitch(pitch, glide_to, duration)
    else:
        pitch_obj = voice_pitch(pitch, duration, scoop=scoop,
                                vibrato_depth=vibrato_depth)
    if final:
        # One long bow, opening out and then disappearing into the room.
        remaining = duration - 0.14
        volume_obj = Envelope(
            [0.001, volume, volume * 0.92, volume * 0.63, 0.001],
            [0.14, remaining * 0.30, remaining * 0.40,
             remaining - remaining * 0.30 - remaining * 0.40],
            curve_shapes=[-2, 0.5, 1, 2],
        )
    else:
        volume_obj = adsr(volume, duration,
                          attack=min(0.16, 0.06 + duration * 0.025),
                          release=min(0.36, 0.12 + duration * 0.06),
                          sustain=0.86)
    events.append((start, duration, pitch_obj, volume_obj, None))


def add_plain(events, start, duration, pitch, volume, *, glass=False,
              attack=0.04, release=0.18, sustain=0.80, continuous=False):
    if isinstance(pitch, str):
        pitch = n(pitch)
    # Accompaniment voices are often polyphonic on one MIDI channel. Their
    # note-by-note velocities sculpt the phrase without channel-wide CC curves
    # colliding. The two solo voices carry the continuous envelopes instead.
    if continuous:
        volume_obj = glass_envelope(volume, duration) if glass else adsr(
            volume, duration, attack=attack, release=release, sustain=sustain
        )
    else:
        volume_obj = volume
    events.append((start, duration, pitch, volume_obj, None))


# ---------------------------------------------------------------------------
# The score
# ---------------------------------------------------------------------------

celesta = []
harp = []
violin = []
flute = []
cello = []
pizzicato = []
timpani = []

# Harp voicings: open fifths below, chordal color above. One per bar until
# the cadenza in bar 9.
harp_bars = [
    ["D3", "A3", "D4", "F4", "E4", "A4"],       # Dm(add9)
    ["Bb2", "F3", "Bb3", "D4", "A4", "D5"],     # Bbmaj7
    ["A2", "C3", "F3", "A3", "C4", "E4"],       # F/A
    ["C3", "G3", "D4", "G4", "C5", "D5"],       # Csus2
    ["G2", "D3", "F3", "A3", "Bb3", "D4"],      # Gm9
    ["A2", "E3", "G3", "Bb3", "C#4", "E4"],     # A7(b9)
    ["D3", "A3", "D4", "F4", "A4", "E5"],       # Dm
    ["Bb2", "F3", "A3", "D4", "E4", "A4"],      # Bbmaj7(#11)
]
patterns = [
    [0, 2, 3, 4, 5, 4, 2, 3],
    [0, 1, 2, 3, 4, 5, 4, 2],
    [0, 2, 3, 5, 4, 3, 1, 2],
    [0, 1, 3, 4, 5, 3, 2, 4],
]

for bar, voicing in enumerate(harp_bars):
    base = bar * 4.0
    if bar == 0:
        # Let the first low string ring before the music box sets it in motion.
        add_plain(harp, 0.0, 3.8, voicing[0], 0.27, glass=True)
        indices = [1, 2, 3, 4, 5, 4, 3, 4]
        starts = [0.5 + i * 0.5 for i in range(8)]
    else:
        indices = patterns[bar % len(patterns)]
        starts = [base + i * 0.5 for i in range(8)]
    for j, (idx, start) in enumerate(zip(indices, starts)):
        if bar == 0:
            start = start
        accent = 0.31 if j in (0, 4) else 0.245
        if bar >= 4:
            accent += 0.025
        dur = 1.15 if idx == 0 else (0.92 if j % 2 == 0 else 0.72)
        add_plain(harp, start, dur, voicing[idx], accent, glass=True)

    # A quick upper-neighbor sparkle at the end of the two dancing bars.
    if bar in (4, 6):
        add_plain(harp, base + 3.75, 0.42, voicing[-1], 0.22, glass=True)

# Bar 9: Gm6 brightens, then an accelerating A7 arpeggio climbs into the cadence.
for start, pitch, vol in [
    (32.0, "G2", 0.28), (32.5, "Bb2", 0.24), (33.0, "D3", 0.26),
    (33.5, "E3", 0.25), (34.0, "A2", 0.30),
]:
    # E3 is re-struck at 34.25, so leave the earlier string before the beat.
    dur = 0.65 if start == 33.5 else 0.9
    add_plain(harp, start, dur, pitch, vol, glass=True)
run = ["E3", "G3", "C#4", "E4", "G4", "C#5", "E5"]
for i, pitch in enumerate(run):
    add_plain(harp, 34.25 + i * 0.25, 0.62, pitch, 0.23 + i * 0.012, glass=True)

# The final sonority is a gently rolled chord, not a simultaneous block.
final_harp = ["D3", "A3", "D4", "F4", "E4", "A4", "D5"]
for i, pitch in enumerate(final_harp):
    add_plain(harp, 36.0 + i * 0.065, 4.0 - i * 0.065, pitch,
              0.29 - i * 0.009, glass=True)

# Celesta: the four-note "glasswing" call, recalled in each new harmony.
celesta_score = [
    (0.00, "D6", 1.35, 0.41), (1.50, "A6", 0.48, 0.32),
    (2.00, "E6", 0.92, 0.34), (3.00, "F6", 0.46, 0.31),
    (3.50, "E6", 0.48, 0.27),
    (8.50, "A6", 0.70, 0.24), (10.00, "E6", 0.82, 0.25),
    (11.50, "F6", 0.45, 0.23),
    (12.00, "G6", 1.15, 0.29), (13.50, "E6", 0.48, 0.24),
    (14.50, "D6", 0.90, 0.27), (15.50, "G6", 0.46, 0.25),
    (19.50, "A6", 0.46, 0.25),
    (23.50, "C#6", 0.46, 0.25),
    (24.50, "A6", 0.72, 0.29), (26.00, "E6", 0.72, 0.25),
    (27.00, "F6", 0.90, 0.25),
    (28.00, "D6", 1.20, 0.32), (29.50, "F6", 0.46, 0.28),
    (30.00, "A6", 0.90, 0.32), (31.00, "G6", 0.92, 0.27),
    (32.00, "Bb6", 0.90, 0.28), (33.00, "A6", 0.90, 0.26),
    (34.00, "E6", 0.72, 0.25), (35.00, "C#6", 0.90, 0.27),
    (36.06, "D6", 2.10, 0.35), (36.13, "A6", 2.00, 0.28),
    (37.75, "E7", 1.30, 0.20), (38.50, "D7", 1.45, 0.16),
]
for start, pitch, dur, vol in celesta_score:
    add_plain(celesta, start, dur, pitch, vol, glass=True)

# Violin: a vocal melody with phrase peaks on D6, then an intimate resolution.
melody = [
    # bar, beat offset, duration, pitch, volume, scoop
    (1, 0.00, 1.42, "D5", 0.47, False),
    (1, 1.50, 0.46, "F5", 0.43, False),
    (1, 2.00, 0.94, "G5", 0.51, True),
    (1, 3.00, 0.46, "F5", 0.43, False),
    (1, 3.50, 0.46, "E5", 0.42, False),
    (2, 0.00, 1.42, "D5", 0.48, False),
    (2, 1.50, 0.46, "C5", 0.42, False),
    (2, 2.00, 0.94, "A4", 0.45, True),
    (2, 3.00, 0.46, "C5", 0.42, False),
    (2, 3.50, 0.46, "E5", 0.45, False),
    (3, 0.00, 1.18, "G5", 0.55, True),
    (3, 1.25, 0.70, "E5", 0.47, False),
    (3, 2.00, 0.94, "D5", 0.49, False),
    (3, 3.00, 0.94, "C5", 0.45, False),
    (4, 0.00, 0.94, "D5", 0.53, True),
    (4, 1.00, 0.46, "Bb4", 0.45, False),
    (4, 1.50, 0.46, "C5", 0.46, False),
    (4, 2.00, 0.94, "D5", 0.54, False),
    (4, 3.00, 0.94, "F5", 0.55, False),
    (5, 0.00, 0.46, "E5", 0.50, False),
    (5, 0.50, 0.46, "F5", 0.52, False),
    (5, 1.00, 0.46, "E5", 0.50, False),
    (5, 1.50, 0.46, "C#5", 0.50, False),
    (5, 2.00, 1.42, "E5", 0.58, True),
    (5, 3.50, 0.46, "G5", 0.53, False),
    (6, 0.00, 1.42, "A5", 0.66, True),
    (6, 1.50, 0.46, "G5", 0.55, False),
    (6, 2.00, 0.94, "F5", 0.59, False),
    (6, 3.00, 0.94, "E5", 0.55, False),
    (7, 0.00, 1.42, "D6", 0.72, True),
    (7, 1.50, 0.46, "C6", 0.59, False),
    (7, 2.00, 0.94, "A5", 0.62, False),
    (7, 3.00, 0.94, "G5", 0.56, False),
    (8, 0.00, 0.94, "F5", 0.55, False),
    (8, 1.00, 0.94, "E5", 0.53, False),
    (8, 2.00, 0.94, "G5", 0.55, True),
]
for bar, offset, dur, pitch, vol, scoop in melody:
    add_voice(violin, bar * 4.0 + offset, dur, pitch, vol, scoop=scoop)
# The leading tone leans into the last note; the last note is a full four beats.
add_voice(violin, 35.0, 1.0, "C#5", 0.48, glide_to="D5")
add_voice(violin, 36.0, 4.0, "D5", 0.51, final=True)

# Flute: answers rather than doubles, then floats a descant above the climax.
flute_score = [
    (18.00, 0.90, "Bb5", 0.28), (19.00, 0.92, "A5", 0.29),
    (20.00, 0.90, "A5", 0.30), (21.00, 0.94, "C#6", 0.32),
    (22.00, 1.40, "D6", 0.34),
    (23.50, 0.46, "E6", 0.31),
    (24.00, 1.40, "F6", 0.37),
    (25.50, 0.46, "E6", 0.32),
    (26.00, 0.94, "D6", 0.34),
    (27.00, 0.94, "C6", 0.31),
    (28.00, 0.94, "D6", 0.34),
    (29.00, 0.94, "F6", 0.37),
    (30.00, 0.94, "E6", 0.34),
    (31.00, 0.94, "D6", 0.32),
    (32.00, 0.94, "D6", 0.31),
    (33.00, 0.94, "Bb5", 0.29),
    (34.00, 0.94, "C#6", 0.32),
    (35.00, 0.94, "E6", 0.33),
]
for start, dur, pitch, vol in flute_score:
    add_voice(flute, start, dur, pitch, vol, vibrato_depth=0.06)
add_voice(flute, 36.0, 4.0, "A5", 0.29, final=True)

# Cello: open-string pedals bloom into an elastic bass line.
pedals = [
    (0.0, "D2", "A2"), (4.0, "Bb1", "F2"), (8.0, "A1", "C2"),
    (12.0, "C2", "G2"),
]
for bar, (start, root, fifth) in enumerate(pedals):
    add_plain(cello, start, 4.0, root, 0.34 + bar * 0.012,
              attack=0.24, release=0.55, sustain=0.76)
    add_plain(cello, start + 0.8, 3.2, fifth, 0.25 + bar * 0.01,
              attack=0.25, release=0.50, sustain=0.72)

bass_line = [
    (16.00, 1.38, "G1", 0.39), (17.50, 0.46, "D2", 0.31),
    (18.00, 0.94, "G2", 0.34), (19.00, 0.46, "F2", 0.30),
    (19.50, 0.46, "G2", 0.30),
    (20.00, 1.38, "A1", 0.40), (21.50, 0.46, "E2", 0.32),
    (22.00, 0.94, "A2", 0.35), (23.00, 0.46, "G2", 0.30),
    (23.50, 0.46, "C#3", 0.32),
    (24.00, 1.38, "D2", 0.43), (25.50, 0.46, "A2", 0.34),
    (26.00, 0.94, "D3", 0.38), (27.00, 0.46, "C3", 0.32),
    (27.50, 0.46, "C3", 0.31),
    (28.00, 1.38, "Bb1", 0.40), (29.50, 0.46, "F2", 0.32),
    (30.00, 0.94, "Bb2", 0.35), (31.00, 0.46, "A2", 0.31),
    (31.50, 0.46, "G2", 0.30),
    (32.00, 1.90, "G1", 0.36), (34.00, 1.90, "A1", 0.39),
]
for start, dur, pitch, vol in bass_line:
    add_plain(cello, start, dur, pitch, vol, attack=0.055,
              release=min(0.24, dur * 0.3), sustain=0.78)
for pitch, vol in [("D2", 0.39), ("A2", 0.29), ("D3", 0.22)]:
    add_plain(cello, 36.0, 4.0, pitch, vol, attack=0.16,
              release=1.15, sustain=0.72)

# Pizzicato: syncopated off-beats, a little drier and farther back than the harp.
pizz_chords = [
    ["G3", "Bb3", "D4", "F4"],
    ["A3", "C#4", "E4", "G4"],
    ["D4", "F4", "A4", "E5"],
    ["Bb3", "D4", "F4", "A4"],
]
for bar, chord in enumerate(pizz_chords):
    base = 16.0 + bar * 4.0
    for j in range(4):
        add_plain(pizzicato, base + 0.5 + j, 0.34, chord[j], 0.25 + 0.015 * (j == 2),
                  glass=True)
    add_plain(pizzicato, base + 3.75, 0.24, chord[(bar + 2) % 4], 0.20, glass=True)
    # Avoid re-striking the same pizzicato pitch before its previous note-off.
    if bar == 1:
        pizzicato[-2] = (pizzicato[-2][0], 0.20, *pizzicato[-2][2:])
add_plain(pizzicato, 32.5, 0.34, "Bb3", 0.22, glass=True)
add_plain(pizzicato, 33.5, 0.34, "E4", 0.21, glass=True)

# Timpani: distant, sparing fundamentals; they mark form rather than keep time.
for start, dur, pitch, vol in [
    (0.0, 2.8, "D2", 0.24),
    (16.0, 2.2, "G1", 0.25),
    (20.0, 2.0, "A1", 0.29),
    (24.0, 2.3, "D2", 0.34),
    (26.0, 1.3, "A1", 0.20),
    (28.0, 2.0, "Bb1", 0.25),
    (30.0, 1.2, "F2", 0.18),
    (34.0, 1.9, "A1", 0.32),
    (36.0, 3.8, "D2", 0.37),
]:
    # The Timpani preset already supplies a long natural decay.
    add_plain(timpani, start, dur, pitch, vol, attack=0.012,
              release=min(0.8, dur * 0.45), sustain=0.38)


# ---------------------------------------------------------------------------
# Headless SCAMP performance and rendering
# ---------------------------------------------------------------------------

def perform_events(part, events):
    """Schedule one part on the current forked clock, allowing full polyphony."""
    now = 0.0
    for start, duration, pitch, volume, properties in sorted(events, key=lambda e: e[0]):
        if start < now - 1e-7:
            raise RuntimeError(f"Event scheduling went backwards for {part.name}")
        if start > now:
            wait(start - now)
            now = start
        part.play_note(pitch, volume, duration, properties=properties, blocking=False)
    if now < END_BEAT:
        wait(END_BEAT - now)


def build_performance():
    s = Session(tempo=88)
    s.fast_forward_to_beat(1000)

    # Broad rubato: almost imperceptible at first, then a long sunset ritardando.
    s.set_tempo_target(108, Moment.at_beat(16), truncate=False)
    s.set_tempo_target(96, Moment.at_beat(28), truncate=False)
    s.set_tempo_target(60, Moment.at_beat(38), truncate=False)

    parts = {
        "Celesta": s.new_silent_part("Celesta"),
        "Harp": s.new_silent_part("Harp"),
        "Violin": s.new_silent_part("Violin"),
        "Flute": s.new_silent_part("Flute"),
        "Cello": s.new_silent_part("Cello"),
        "Pizzicato": s.new_silent_part("Pizzicato"),
        "Timpani": s.new_silent_part("Timpani"),
    }
    scores = {
        "Celesta": celesta,
        "Harp": harp,
        "Violin": violin,
        "Flute": flute,
        "Cello": cello,
        "Pizzicato": pizzicato,
        "Timpani": timpani,
    }

    s.start_transcribing()
    for name, part in parts.items():
        s.fork(perform_events, args=(part, scores[name]), name=name)
    s.wait_for_children_to_finish()
    return s.stop_transcribing()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    perf = build_performance()
    mp3_path = OUT / f"{TITLE}.mp3"
    midi_path = OUT / f"{TITLE}.mid"

    info = render_performance(
        perf,
        str(mp3_path),
        midi_path=str(midi_path),
        presets={
            "Celesta": "Celesta",
            "Harp": "Harp",
            "Violin": "Violin",
            "Flute": "Flute",
            "Cello": "Cello",
            "Pizzicato": "Pizzicato Strings",
            "Timpani": "Timpani",
        },
        pan={
            "Celesta": 0.38,
            "Harp": -0.38,
            "Violin": -0.12,
            "Flute": 0.30,
            "Cello": -0.22,
            "Pizzicato": 0.20,
            "Timpani": -0.05,
        },
        gain_db={
            "Celesta": 2.0,
            "Harp": 0.0,
            "Violin": 2.5,
            "Flute": 1.0,
            "Cello": 1.0,
            "Pizzicato": -1.0,
            "Timpani": -2.0,
        },
        pitch_bend_range=12,
        tail_sec=1.8,
    )

    audio = AudioSegment.from_file(mp3_path)
    samples = np.asarray(audio.get_array_of_samples(), dtype=np.float64)
    if audio.channels > 1:
        samples = samples.reshape((-1, audio.channels))
    peak = float(np.max(np.abs(samples))) / (2 ** (8 * audio.sample_width - 1))
    rms = float(np.sqrt(np.mean(samples ** 2))) / (2 ** (8 * audio.sample_width - 1))
    duration = len(audio) / 1000.0

    print("\nRENDER INFO:", info)
    print(f"MP3 duration: {duration:.6f} s")
    print(f"Decoded peak: {peak:.6f} ({20 * np.log10(max(peak, 1e-12)):.2f} dBFS)")
    print(f"Decoded RMS:  {rms:.6f} ({20 * np.log10(max(rms, 1e-12)):.2f} dBFS)")
    print(f"MIDI bytes:   {midi_path.stat().st_size}")
    print(f"MP3 bytes:    {mp3_path.stat().st_size}")

    assert duration <= 30.0, f"Too long: {duration:.3f} s"
    assert peak < 0.99, f"Possible clipping: peak={peak:.4f}"
    assert rms > 0.005, f"Output is too quiet: RMS={rms:.6f}"


if __name__ == "__main__":
    main()