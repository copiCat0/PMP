# Bass TAB Transcription MVP

## Goal

Demucs로 분리된 bass stem에서 자동으로 베이스 TAB 악보(PDF)를 생성한다.

## Pipeline

```
outputs/{song}/stems/bass.wav
  -> Step 1: basic-pitch (Audio -> MIDI)
  -> Step 2: madmom (Beat/Tempo detection)
  -> Step 3: MIDI -> Bass TAB (fret assignment + rhythm quantization)
  -> Step 4: music21 -> MusicXML
  -> Step 5: MuseScore CLI -> PDF
```

## Output Structure

```
outputs/{song}/
  stems/
    bass.wav, vocals.wav, drums.wav, other.wav
  no-vocals.wav, ...
  tabs/
    bass-tab.musicxml
    bass-tab.pdf
```

## Code Structure

New file: `lib/transcriber.py`

```python
def transcribe_bass(audio_path: Path, output_dir: Path) -> Path:
    """Bass WAV -> PDF TAB. Returns PDF path."""
    midi_data = _audio_to_midi(audio_path)       # basic-pitch
    tempo, beats = _detect_beats(audio_path)      # madmom
    score = _midi_to_bass_tab(midi_data, tempo, beats)  # music21
    xml_path = output_dir / "bass-tab.musicxml"
    score.write("musicxml", xml_path)
    pdf_path = output_dir / "bass-tab.pdf"
    _render_pdf(xml_path, pdf_path)               # MuseScore CLI
    return pdf_path
```

## Fret Assignment Algorithm

4-string bass standard tuning (E1-A1-D2-G2):
- String 4 (E1, MIDI 28): frets 0-24
- String 3 (A1, MIDI 33): frets 0-24
- String 2 (D2, MIDI 38): frets 0-24
- String 1 (G2, MIDI 43): frets 0-24

Algorithm:
1. For each note, compute all valid (string, fret) candidates
2. Dynamic programming: minimize hand movement (fret distance) across note sequence
3. Preferences: open strings, avoid jumps > 5 frets, prefer same-string sequences

## Rhythm Quantization

- madmom detects BPM + beat positions
- Snap note onsets to nearest 16th-note grid
- Merge notes shorter than 32nd note
- Handle tempo changes with per-section BPM

## Integration

### CLI
```bash
python pmp.py transcribe {song_name}
```

### Web API
```
POST /api/transcribe/<name>     # Start transcription
GET  /api/download/<name>/tabs/bass-tab.pdf  # Download (existing route)
```

## Dependencies

```
basic-pitch>=0.3.0
madmom>=0.16.1
music21>=9.1.0
pretty-midi>=0.2.10
```

External: `brew install --cask musescore`

## MVP Scope

Supported:
- 4-string bass, standard tuning (EADG)
- Note pitch + duration
- PDF output via MuseScore

Not supported (future):
- Playing techniques (slap, pull-off, hammer-on)
- Non-standard tunings
- Guitar TAB, drum notation, vocal melody (later phases)
- Guitar Pro format output

## Error Handling

- No notes detected -> return error, not empty score
- MuseScore not installed -> generate MusicXML only, warn user
- Only works on processed songs (requires stems/bass.wav)

## Validation

```bash
# 1. Install dependencies
pip install basic-pitch madmom music21 pretty-midi
brew install --cask musescore

# 2. Test CLI
python pmp.py transcribe akfg-re-re

# 3. Check output
open outputs/akfg-re-re/tabs/bass-tab.pdf
```
