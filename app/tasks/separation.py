"""Audio separation task using Demucs."""

import subprocess
import traceback
from pathlib import Path

from celery import shared_task

import config
from app.models.job import Job, JobStatus
from app.utils.audio import normalize_audio, mix_stems, convert_to_mp3
from app.utils.file import (
    get_job_dir,
    get_input_path,
    get_normalized_path,
    get_output_dir,
    get_output_path,
)


@shared_task(bind=True)
def process_audio(self, job_id: str) -> dict:
    """Process audio file through Demucs separation pipeline.

    Pipeline:
    1. Preparing (10%): Normalize audio to 44.1kHz/16bit/stereo
    2. Processing (20-90%): Run Demucs 4-stem separation
    3. Generating (90-95%): Generate RM (remaining music) tracks
    4. Completed (100%): Create manifest of output files

    Args:
        job_id: The ID of the job to process

    Returns:
        Dict with status and list of output files
    """
    job = Job.get(job_id)
    if job is None:
        return {"status": "error", "error": "Job not found"}

    try:
        # 1. Preparing phase (10%)
        job.update_status(JobStatus.PREPARING, progress=5)
        input_path = find_input_file(job_id)
        normalized_path = get_normalized_path(job_id)

        normalize_audio(input_path, normalized_path)
        job.update_status(JobStatus.PREPARING, progress=10)

        # 2. Processing phase (20-90%)
        job.update_status(JobStatus.PROCESSING, progress=20)
        run_demucs(job_id, normalized_path, job)

        # 3. Generating phase (90-95%)
        job.update_status(JobStatus.GENERATING, progress=90)
        generate_rm_tracks(job_id)
        job.update_status(JobStatus.GENERATING, progress=95)

        # Convert all outputs to MP3
        convert_outputs_to_mp3(job_id)

        # 4. Completed phase (100%)
        output_files = collect_output_files(job_id)
        job.set_files(output_files)
        job.update_status(JobStatus.COMPLETED, progress=100)

        return {"status": "completed", "files": output_files}

    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
        job.set_error(error_msg)
        return {"status": "error", "error": str(e)}


def find_input_file(job_id: str) -> Path:
    """Find the input file for a job."""
    job_dir = get_job_dir(job_id)

    # Look for any input file
    for ext in config.SUPPORTED_FORMATS:
        input_path = job_dir / f"input{ext}"
        if input_path.exists():
            return input_path

    # Check for file without 'input' prefix
    for file_path in job_dir.iterdir():
        if file_path.suffix.lower() in config.SUPPORTED_FORMATS:
            return file_path

    raise FileNotFoundError(f"No input audio file found for job {job_id}")


def run_demucs(job_id: str, input_path: Path, job: Job) -> None:
    """Run Demucs audio separation.

    Args:
        job_id: The job ID
        input_path: Path to the normalized audio file
        job: Job object for progress updates
    """
    output_dir = get_output_dir(job_id)
    temp_dir = get_job_dir(job_id) / "demucs_temp"
    temp_dir.mkdir(exist_ok=True)

    cmd = [
        "python", "-m", "demucs",
        "--name", config.DEMUCS_MODEL,
        "--out", str(temp_dir),
        "--device", config.DEMUCS_DEVICE,
        "--two-stems=vocals" if config.DEMUCS_MODEL == "htdemucs" else "",
        str(input_path)
    ]

    # Remove empty strings from command
    cmd = [c for c in cmd if c]

    # Run Demucs with progress monitoring
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    # Monitor progress (Demucs outputs progress to stderr)
    progress_base = 20
    progress_range = 70  # 20% to 90%

    for line in iter(process.stdout.readline, ""):
        # Try to parse progress from Demucs output
        if "%" in line:
            try:
                # Demucs outputs lines like "100%|...| 123/123"
                percent_str = line.split("%")[0].strip().split()[-1]
                percent = int(percent_str)
                progress = progress_base + int(percent / 100 * progress_range)
                job.update_status(JobStatus.PROCESSING, progress=min(progress, 90))
            except (ValueError, IndexError):
                pass

    process.wait()

    if process.returncode != 0:
        raise RuntimeError(f"Demucs failed with return code {process.returncode}")

    # Move output files to the output directory
    # Demucs outputs to: temp_dir/htdemucs/normalized/*.wav
    demucs_output = temp_dir / config.DEMUCS_MODEL / "normalized"
    if not demucs_output.exists():
        # Try alternative path structure
        for subdir in temp_dir.rglob("*"):
            if subdir.is_dir() and any(subdir.glob("*.wav")):
                demucs_output = subdir
                break

    if demucs_output.exists():
        for stem_file in demucs_output.glob("*.wav"):
            stem_name = stem_file.stem.lower()
            # Normalize stem names
            if stem_name in config.STEM_NAMES:
                dest_path = output_dir / f"{stem_name}.wav"
                stem_file.rename(dest_path)


def generate_rm_tracks(job_id: str) -> None:
    """Generate RM (Remaining Music) tracks by mixing stems.

    RM tracks contain everything except one stem:
    - RM_vocals: drums + bass + other (karaoke/instrumental)
    - RM_drums: vocals + bass + other
    - RM_bass: vocals + drums + other
    - RM_other: vocals + drums + bass
    """
    output_dir = get_output_dir(job_id)

    for rm_name, stem_names in config.RM_TRACKS.items():
        stem_paths = []
        for stem_name in stem_names:
            stem_path = output_dir / f"{stem_name}.wav"
            if stem_path.exists():
                stem_paths.append(stem_path)

        if stem_paths:
            output_path = output_dir / f"{rm_name}.wav"
            mix_stems(stem_paths, output_path)


def convert_outputs_to_mp3(job_id: str) -> None:
    """Convert all WAV outputs to MP3 format."""
    output_dir = get_output_dir(job_id)

    for wav_file in list(output_dir.glob("*.wav")):
        mp3_file = wav_file.with_suffix(".mp3")
        convert_to_mp3(wav_file, mp3_file)
        # Optionally remove WAV to save space
        # wav_file.unlink()


def collect_output_files(job_id: str) -> list[str]:
    """Collect list of all output files (MP3 format)."""
    output_dir = get_output_dir(job_id)
    files = []

    # Prioritize MP3 files
    for mp3_file in sorted(output_dir.glob("*.mp3")):
        files.append(mp3_file.name)

    # Include WAV files if no MP3 available
    if not files:
        for wav_file in sorted(output_dir.glob("*.wav")):
            files.append(wav_file.name)

    return files
