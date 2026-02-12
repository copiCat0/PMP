"""Audio processing utilities using ffmpeg and soundfile."""

import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def get_audio_duration(file_path: Path) -> float:
    """Get audio duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        str(file_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        return float(data["format"]["duration"])
    except (subprocess.CalledProcessError, KeyError, json.JSONDecodeError) as e:
        raise ValueError(f"Failed to get audio duration: {e}")


def validate_audio_file(
    file_path: Path,
    supported_formats: set[str],
    max_file_size_mb: int,
    max_duration_seconds: int,
) -> None:
    """Validate an audio file for processing."""
    if not file_path.exists():
        raise ValueError(f"File not found: {file_path}")

    if file_path.suffix.lower() not in supported_formats:
        raise ValueError(
            f"Unsupported format: {file_path.suffix}. "
            f"Supported: {', '.join(supported_formats)}"
        )

    file_size_mb = file_path.stat().st_size / (1024 * 1024)
    if file_size_mb > max_file_size_mb:
        raise ValueError(
            f"File too large: {file_size_mb:.1f}MB. Maximum: {max_file_size_mb}MB"
        )

    try:
        duration = get_audio_duration(file_path)
    except ValueError:
        raise ValueError(f"Invalid audio file: {file_path}")

    if duration > max_duration_seconds:
        raise ValueError(
            f"Audio too long: {duration:.1f}s. Maximum: {max_duration_seconds}s"
        )


def normalize_audio(
    input_path: Path,
    output_path: Path,
    sample_rate: int = 44100,
    channels: int = 2,
) -> None:
    """Normalize audio to standard format using ffmpeg (WAV, 16-bit)."""
    cmd = [
        "ffmpeg", "-y",
        "-i", str(input_path),
        "-ar", str(sample_rate),
        "-ac", str(channels),
        "-sample_fmt", "s16",
        "-f", "wav",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        raise ValueError(f"Failed to normalize audio: {e.stderr}")


def mix_stems(
    stem_paths: list[Path],
    output_path: Path,
    sample_rate: int = 44100,
) -> None:
    """Mix multiple audio stems into a single WAV file."""
    if not stem_paths:
        raise ValueError("No stems provided for mixing")

    audio_data = []
    for stem_path in stem_paths:
        data, sr = sf.read(stem_path)
        if sr != sample_rate:
            raise ValueError(f"Sample rate mismatch in {stem_path}: {sr} != {sample_rate}")
        audio_data.append(data)

    max_length = max(len(d) for d in audio_data)
    padded = []
    for d in audio_data:
        if len(d) < max_length:
            padding = np.zeros((max_length - len(d),) + d.shape[1:])
            d = np.concatenate([d, padding])
        padded.append(d)

    mixed = np.sum(padded, axis=0)
    max_val = np.max(np.abs(mixed))
    if max_val > 1.0:
        mixed = mixed / max_val

    sf.write(output_path, mixed, sample_rate)
