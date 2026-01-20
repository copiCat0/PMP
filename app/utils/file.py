"""File management utilities."""

import shutil
import zipfile
from pathlib import Path
from typing import Optional

import config


def get_job_dir(job_id: str) -> Path:
    """Get the directory for a job's files."""
    job_dir = config.JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_dir


def get_input_path(job_id: str, original_filename: Optional[str] = None) -> Path:
    """Get the path for a job's input file."""
    job_dir = get_job_dir(job_id)
    if original_filename:
        # Keep original extension
        suffix = Path(original_filename).suffix
        return job_dir / f"input{suffix}"
    return job_dir / "input.wav"


def get_normalized_path(job_id: str) -> Path:
    """Get the path for the normalized input file."""
    return get_job_dir(job_id) / "normalized.wav"


def get_output_dir(job_id: str) -> Path:
    """Get the output directory for separated stems."""
    output_dir = get_job_dir(job_id) / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def get_output_path(job_id: str, filename: str) -> Path:
    """Get the path for a specific output file."""
    return get_output_dir(job_id) / filename


def copy_input_file(source_path: Path, job_id: str) -> Path:
    """Copy input file to job directory.

    Args:
        source_path: Path to the source audio file
        job_id: ID of the job

    Returns:
        Path to the copied file in the job directory
    """
    dest_path = get_input_path(job_id, source_path.name)
    shutil.copy2(source_path, dest_path)
    return dest_path


def list_output_files(job_id: str) -> list[str]:
    """List all output files for a job."""
    output_dir = get_output_dir(job_id)
    if not output_dir.exists():
        return []

    return [f.name for f in output_dir.iterdir() if f.is_file()]


def get_file_content(job_id: str, filename: str) -> Optional[bytes]:
    """Get the content of an output file."""
    file_path = get_output_path(job_id, filename)
    if not file_path.exists():
        return None
    return file_path.read_bytes()


def create_zip(job_id: str) -> Optional[Path]:
    """Create a ZIP archive of all output files.

    Returns:
        Path to the created ZIP file, or None if no output files exist
    """
    output_dir = get_output_dir(job_id)
    if not output_dir.exists():
        return None

    files = list(output_dir.iterdir())
    if not files:
        return None

    zip_path = get_job_dir(job_id) / "output.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in files:
            if file_path.is_file():
                zf.write(file_path, file_path.name)

    return zip_path


def cleanup_job(job_id: str) -> None:
    """Remove all files for a job."""
    job_dir = get_job_dir(job_id)
    if job_dir.exists():
        shutil.rmtree(job_dir)


def get_job_size(job_id: str) -> int:
    """Get total size of all files for a job in bytes."""
    job_dir = get_job_dir(job_id)
    if not job_dir.exists():
        return 0

    total_size = 0
    for file_path in job_dir.rglob("*"):
        if file_path.is_file():
            total_size += file_path.stat().st_size

    return total_size
