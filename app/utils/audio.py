"""Audio processing utilities using ffmpeg and soundfile."""

import json
import subprocess
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf

import config


class AudioValidationError(Exception):
    """Exception raised for audio validation errors."""
    pass


def get_audio_duration(file_path: Path) -> float:
    """Get audio duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        str(file_path)
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        return float(data["format"]["duration"])
    except (subprocess.CalledProcessError, KeyError, json.JSONDecodeError) as e:
        raise AudioValidationError(f"Failed to get audio duration: {e}")


def get_audio_info(file_path: Path) -> dict:
    """Get audio file information using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(file_path)
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return json.loads(result.stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError) as e:
        raise AudioValidationError(f"Failed to get audio info: {e}")


def validate_audio_file(file_path: Path) -> None:
    """Validate an audio file for processing.

    Checks:
    - File exists
    - File extension is supported
    - File size is within limits
    - Duration is within limits
    - File is a valid audio file
    """
    if not file_path.exists():
        raise AudioValidationError(f"File not found: {file_path}")

    # Check extension
    if file_path.suffix.lower() not in config.SUPPORTED_FORMATS:
        raise AudioValidationError(
            f"Unsupported format: {file_path.suffix}. "
            f"Supported: {', '.join(config.SUPPORTED_FORMATS)}"
        )

    # Check file size
    file_size_mb = file_path.stat().st_size / (1024 * 1024)
    if file_size_mb > config.MAX_FILE_SIZE_MB:
        raise AudioValidationError(
            f"File too large: {file_size_mb:.1f}MB. "
            f"Maximum: {config.MAX_FILE_SIZE_MB}MB"
        )

    # Check if it's a valid audio file and get duration
    try:
        duration = get_audio_duration(file_path)
    except AudioValidationError:
        raise AudioValidationError(f"Invalid audio file: {file_path}")

    if duration > config.MAX_DURATION_SECONDS:
        raise AudioValidationError(
            f"Audio too long: {duration:.1f}s. "
            f"Maximum: {config.MAX_DURATION_SECONDS}s"
        )


def normalize_audio(input_path: Path, output_path: Path) -> None:
    """Normalize audio to standard format using ffmpeg.

    Converts to: 44.1kHz, 16-bit, stereo WAV
    """
    cmd = [
        "ffmpeg",
        "-y",  # Overwrite output
        "-i", str(input_path),
        "-ar", str(config.SAMPLE_RATE),
        "-ac", str(config.CHANNELS),
        "-sample_fmt", "s16",  # 16-bit
        "-f", "wav",
        str(output_path)
    ]

    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        raise AudioValidationError(f"Failed to normalize audio: {e.stderr}")


def mix_stems(
    stem_paths: list[Path],
    output_path: Path,
    sample_rate: int = config.SAMPLE_RATE
) -> None:
    """Mix multiple audio stems into a single file.

    Args:
        stem_paths: List of paths to stem WAV files
        output_path: Path for the mixed output
        sample_rate: Sample rate for the output
    """
    if not stem_paths:
        raise ValueError("No stems provided for mixing")

    # Read all stems
    audio_data = []
    for stem_path in stem_paths:
        data, sr = sf.read(stem_path)
        if sr != sample_rate:
            raise ValueError(f"Sample rate mismatch in {stem_path}: {sr} != {sample_rate}")
        audio_data.append(data)

    # Ensure all stems have the same length
    max_length = max(len(data) for data in audio_data)
    padded_data = []
    for data in audio_data:
        if len(data) < max_length:
            # Pad with zeros
            padding = np.zeros((max_length - len(data),) + data.shape[1:])
            data = np.concatenate([data, padding])
        padded_data.append(data)

    # Mix (sum) all stems
    mixed = np.sum(padded_data, axis=0)

    # Normalize to prevent clipping
    max_val = np.max(np.abs(mixed))
    if max_val > 1.0:
        mixed = mixed / max_val

    # Write output
    sf.write(output_path, mixed, sample_rate)


def convert_to_mp3(input_path: Path, output_path: Path, bitrate: str = "320k") -> None:
    """Convert audio file to MP3 format."""
    cmd = [
        "ffmpeg",
        "-y",
        "-i", str(input_path),
        "-codec:a", "libmp3lame",
        "-b:a", bitrate,
        str(output_path)
    ]

    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        raise AudioValidationError(f"Failed to convert to MP3: {e.stderr}")
