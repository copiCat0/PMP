"""Note transcription using Spotify's basic-pitch (polyphonic AMT).

Wraps basic_pitch.inference.predict and exposes a simple Note list. Bass-range
defaults restrict frequency to ~E1..G4 to suppress harmonics and out-of-range
predictions.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple, Optional


class Note(NamedTuple):
    start: float       # seconds
    end: float         # seconds
    pitch: int         # MIDI note number
    amplitude: float   # 0..1

    @property
    def duration(self) -> float:
        return self.end - self.start


# Bass range (4-string standard tuning, 0-24 frets):
# Low: E1 = 41.20 Hz, High at 24th fret on G string: G4 = 392.00 Hz
BASS_MIN_HZ = 40.0
BASS_MAX_HZ = 400.0
BASS_MIN_NOTE_MS = 80.0  # filter very short artifacts

# Notes whose start times fall within this window are treated as one event.
SIMULTANEOUS_WINDOW_MS = 50.0


def transcribe(
    wav_path: Path,
    midi_out: Optional[Path] = None,
    *,
    min_hz: float = BASS_MIN_HZ,
    max_hz: float = BASS_MAX_HZ,
    min_note_ms: float = BASS_MIN_NOTE_MS,
    onset_threshold: float = 0.5,
    frame_threshold: float = 0.3,
) -> list[Note]:
    """Run basic-pitch on a wav file and return notes sorted by start time.

    If midi_out is given, write the predicted MIDI alongside.
    """
    # Imported lazily — basic_pitch loads tensorflow/coreml, ~2-3s overhead.
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import predict

    _model_output, midi_data, note_events = predict(
        str(wav_path),
        model_or_model_path=ICASSP_2022_MODEL_PATH,
        onset_threshold=onset_threshold,
        frame_threshold=frame_threshold,
        minimum_note_length=min_note_ms,
        minimum_frequency=min_hz,
        maximum_frequency=max_hz,
        multiple_pitch_bends=False,
        melodia_trick=True,
    )

    notes = [
        Note(start=float(ev[0]), end=float(ev[1]), pitch=int(ev[2]), amplitude=float(ev[3]))
        for ev in note_events
    ]
    notes.sort(key=lambda n: (n.start, n.pitch))

    if midi_out is not None:
        midi_out.parent.mkdir(parents=True, exist_ok=True)
        midi_data.write(str(midi_out))

    return notes


def collapse_to_monophonic(
    notes: list[Note],
    window_ms: float = SIMULTANEOUS_WINDOW_MS,
) -> list[Note]:
    """Bass is mostly monophonic — when notes start within `window_ms` of each
    other, keep only the lowest-pitched (the fundamental). This removes
    basic-pitch's common artifact of detecting octave harmonics as separate notes.
    """
    if not notes:
        return []
    window = window_ms / 1000.0
    sorted_notes = sorted(notes, key=lambda n: (n.start, n.pitch))
    out: list[Note] = []
    i = 0
    while i < len(sorted_notes):
        group_start = sorted_notes[i].start
        j = i
        while j < len(sorted_notes) and sorted_notes[j].start - group_start <= window:
            j += 1
        group = sorted_notes[i:j]
        out.append(min(group, key=lambda n: n.pitch))
        i = j
    return out
