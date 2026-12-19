#!/usr/bin/env python3
"""Dragon's Breath — a dark, dramatic SCAMP piece.

Structure (beats, tempo curve 80 -> 130 BPM):
  Beat 0-2:   Drone enters (low D, slow crescendo), sparse kick
  Beat 2:     Lead enters (violin melody, quiet)
  Beat 8:     Pad enters (atmospheric)
  Beat 12:    Tempo accelerates to 130
  Beat 14:    Lead glissando up
  Beat 16:    Climax — big chord, drums intensify
  Beat 20:    Final hit, fade out
  Beat 24:    End
"""
import sys
from pathlib import Path

from scamp import Session, Envelope
from clockblocks.moment import Moment

OUT_DIR = Path(__file__).parent
MP3_PATH = OUT_DIR / "dragons_breath.mp3"
MIDI_PATH = OUT_DIR / "dragons_breath.mid"

# ---------------------------------------------------------------------------
# Composition
# ---------------------------------------------------------------------------

def drone_part(drone, s):
    """Low D drone with slow crescendo."""
    drone.play_note(38, Envelope.from_list([[0.15, 0.35, 0.55], 20.0]), 20.0)

def lead_part(lead, s):
    """Violin melody with glissandi and microtones."""
    # Beat 2: D4 (62), 2 beats
    lead.play_note(62, 0.4, 2.0)
    # Beat 4: F4 (65), 1 beat
    lead.play_note(65, 0.45, 1.0)
    # Beat 5: E4 (64), 1 beat
    lead.play_note(64, 0.4, 1.0)
    # Beat 6: D4 (62), 2 beats
    lead.play_note(62, 0.45, 2.0)
    # Beat 8: A4 (69), 1 beat
    lead.play_note(69, 0.5, 1.0)
    # Beat 9: G4 (67), 1 beat
    lead.play_note(67, 0.45, 1.0)
    # Beat 10: F4 (65), 2 beats
    lead.play_note(65, 0.5, 2.0)
    # Beat 12: D4 (62), 1 beat
    lead.play_note(62, 0.55, 1.0)
    # Beat 13: glissando D4 -> A4 (pitch envelope), 2 beats
    lead.play_note(Envelope.from_list([[62, 69], 2.0]), 0.6, 2.0)
    # Beat 15: A4 (69), 1 beat
    lead.play_note(69, 0.6, 1.0)
    # Beat 16: D5 (74), 2 beats (climax)
    lead.play_note(74, 0.7, 2.0)
    # Beat 18: fade out
    lead.play_note(74, Envelope.from_list([[0.7, 0.0], 2.0]), 2.0)

def drums_part(drums, s):
    """Kick/snare pattern."""
    # Kick on beats 0, 4, 8, 12, 16, 20
    for beat in [0, 4, 8, 12, 16, 20]:
        drums.play_note(36, 0.8, 0.5)  # kick
        s.clock.wait_for_beats(4)
    # Snare on beats 4, 12, 20
    for beat in [4, 12, 20]:
        drums.play_note(38, 0.6, 0.5)  # snare
        s.clock.wait_for_beats(8)
    # Hi-hat on every beat
    for beat in range(0, 22, 1):
        drums.play_note(42, 0.3, 0.25)  # hi-hat
        s.clock.wait_for_beats(1)

def pad_part(pad, s):
    """Atmospheric pad with slow crescendo."""
    # D minor chord: D3 (50), F3 (53), A3 (57), D4 (62)
    pad.play_chord([50, 53, 57, 62], Envelope.from_list([[0.1, 0.3, 0.4], 20.0]), 20.0)

def main():
    s = Session(tempo=80)
    s.fast_forward_to_beat(1000)

    # Create silent parts
    drone = s.new_silent_part("Drone")
    lead = s.new_silent_part("Lead")
    drums = s.new_silent_part("Drums")
    pad = s.new_silent_part("Pad")

    # Start transcribing
    s.start_transcribing()

    # Tempo curve: 80 -> 130 by beat 12
    s.set_tempo_target(130, Moment.at_beat(12), curve_shape=2.0)

    # Fork each part
    s.fork(drone_part, args=(drone, s), name="Drone")
    s.fork(lead_part, args=(lead, s), name="Lead")
    s.fork(drums_part, args=(drums, s), name="Drums")
    s.fork(pad_part, args=(pad, s), name="Pad")

    # Wait for children to finish
    s.wait_for_children_to_finish()

    # Stop transcribing and get performance
    perf = s.stop_transcribing()

    # Render
    from render_scamp import render_performance
    info = render_performance(
        perf,
        str(MP3_PATH),
        midi_path=str(MIDI_PATH),
        presets={
            "Drone": "Cello",
            "Lead": "Violin",
            "Drums": (128, 0),
            "Pad": "Synth Pad",
        },
        pan={
            "Drone": 0.0,
            "Lead": 0.0,
            "Drums": 0.0,
            "Pad": 0.0,
        },
        gain_db={
            "Drone": -3.0,
            "Lead": 0.0,
            "Drums": -6.0,
            "Pad": -6.0,
        },
        pitch_bend_range=12,
    )

    print("Render info:", info)

if __name__ == "__main__":
    main()
