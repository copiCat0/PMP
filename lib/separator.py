"""Audio separation pipeline using Demucs."""

import shutil
import subprocess
import sys
from pathlib import Path

import config
from lib.audio import normalize_audio, mix_stems


def process_song(input_path: Path, output_dir: Path) -> list[str]:
    """Process a single song through the full separation pipeline.

    Pipeline: normalize → demucs → move stems → generate MR → cleanup

    Returns list of generated filenames.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Normalize
    normalized = output_dir / "_normalized.wav"
    print("  Normalizing...", flush=True)
    normalize_audio(input_path, normalized, sample_rate=config.SAMPLE_RATE)

    try:
        # 2. Demucs separation
        _run_demucs(normalized, output_dir)
        _move_stems(output_dir)

        # 3. Generate MR tracks
        _generate_mr_tracks(output_dir)
    finally:
        # Cleanup temp files
        normalized.unlink(missing_ok=True)

    files = sorted(f.name for f in output_dir.glob("*.wav"))
    print(f"  Done! {len(files)} files generated", flush=True)
    return files


def _run_demucs(input_path: Path, output_dir: Path) -> None:
    """Run Demucs separation."""
    cmd = [
        sys.executable, "-m", "demucs",
        "--name", config.DEMUCS_MODEL,
        "--out", str(output_dir / "_demucs_temp"),
        str(input_path),
    ]
    print("  Running Demucs...", flush=True)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Demucs failed: {result.stderr}")


def _move_stems(output_dir: Path) -> None:
    """Move Demucs output stems to the output directory and clean up."""
    temp_dir = output_dir / "_demucs_temp"

    for model_dir in temp_dir.iterdir():
        if model_dir.is_dir():
            for song_dir in model_dir.iterdir():
                if song_dir.is_dir():
                    for wav in song_dir.glob("*.wav"):
                        stem_name = wav.stem.lower()
                        if stem_name in config.STEM_NAMES:
                            dest = output_dir / f"{stem_name}.wav"
                            wav.rename(dest)
                            print(f"    {stem_name}.wav", flush=True)

    shutil.rmtree(temp_dir, ignore_errors=True)


def _generate_mr_tracks(output_dir: Path) -> None:
    """Generate MR (Remaining Music) tracks by mixing stems."""
    print("  Generating MR tracks...", flush=True)

    for mr_name, stem_names in config.RM_TRACKS.items():
        stem_paths = [output_dir / f"{s}.wav" for s in stem_names]
        existing = [p for p in stem_paths if p.exists()]
        if not existing:
            continue

        output_path = output_dir / f"{mr_name}.wav"
        mix_stems(existing, output_path, sample_rate=config.SAMPLE_RATE)
        print(f"    {mr_name}.wav", flush=True)
