# PMP Architecture Simplification

## Goal

Remove unused Celery/Redis/MCP layers. Restructure around actual usage: CLI that processes source/ files to outputs/.

## Current State

- `app/` contains MCP server, Celery tasks, Redis job model — never used
- Actual processing done via direct Demucs CLI / batch script
- Redis not installed, no venv, dependencies in conda base

## Target Structure

```
PMP/
├── pmp.py              # CLI entry point (argparse)
├── config.py           # Settings (paths, Demucs options)
├── requirements.txt    # Minimal deps
├── source/             # Input audio files
├── outputs/            # {song_name}/ with 8 WAV files each
└── lib/
    ├── separator.py    # Demucs separation + MR track generation
    └── audio.py        # ffmpeg normalize, soundfile mix
```

## CLI Interface

```bash
python pmp.py                     # Process all unprocessed songs in source/
python pmp.py process "song.mp3"  # Process specific file
python pmp.py status              # Show processed/pending songs
python pmp.py --force             # Re-process even if outputs exist
```

## Processing Pipeline (per song)

1. **Normalize** — ffmpeg to 44.1kHz/16bit/stereo WAV
2. **Separate** — Demucs htdemucs model → vocals, drums, bass, other
3. **Generate MR** — numpy mix remaining stems for each removal track
4. **Cleanup** — Remove temp files (_normalized.wav, _demucs_temp/)

## Completion Detection

File-based: if `outputs/{song_stem}/` has 8+ WAV files → considered done.

## Error Handling

- Failed song → skip, continue to next
- Print error to terminal
- Summary at end: X succeeded, Y failed (list failures)

## Files to Delete

- `app/` (entire directory)
- `run.py`
- `batch_process.py`

## Dependencies (after cleanup)

```
demucs>=4.0.0
torchcodec
numpy>=1.24.0
scipy>=1.10.0
soundfile>=0.12.0
```

Removed: celery, redis, mcp, pydub, python-dotenv

## Migration Steps

1. Create `lib/` with separator.py and audio.py
2. Write `pmp.py` CLI entry point
3. Simplify `config.py`
4. Update `requirements.txt`
5. Delete `app/`, `run.py`, `batch_process.py`
6. Update README.md
