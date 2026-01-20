"""MCP tools for audio separation."""

import base64
from pathlib import Path
from typing import Any

from app.models.job import Job, JobStatus
from app.tasks.separation import process_audio
from app.utils.audio import validate_audio_file, AudioValidationError
from app.utils.file import (
    copy_input_file,
    get_file_content,
    create_zip,
    get_job_dir,
    list_output_files,
)


def submit_audio_job(file_path: str) -> dict[str, Any]:
    """Submit an audio file for separation processing.

    Args:
        file_path: Absolute path to the audio file

    Returns:
        Dict containing:
        - job_id: Unique identifier for the job
        - status: Initial status ('pending')
        - message: Description of what will happen
    """
    path = Path(file_path)

    # Validate the file
    try:
        validate_audio_file(path)
    except AudioValidationError as e:
        return {
            "error": str(e),
            "status": "failed"
        }

    # Create job
    job = Job.create(original_filename=path.name)

    # Copy file to job directory
    try:
        copy_input_file(path, job.id)
    except Exception as e:
        job.set_error(f"Failed to copy input file: {e}")
        return {
            "error": str(e),
            "status": "failed",
            "job_id": job.id
        }

    # Queue the processing task
    process_audio.delay(job.id)

    return {
        "job_id": job.id,
        "status": "pending",
        "message": f"Audio separation job created for '{path.name}'. "
                   f"Use get_job_status to monitor progress."
    }


def get_job_status(job_id: str) -> dict[str, Any]:
    """Get the current status of a separation job.

    Args:
        job_id: The job ID returned from submit_audio_job

    Returns:
        Dict containing:
        - status: Current status (pending, preparing, processing, generating, completed, failed)
        - progress: Progress percentage (0-100)
        - files: List of output files (when completed)
        - error: Error message (if failed)
    """
    job = Job.get(job_id)

    if job is None:
        return {
            "error": f"Job not found: {job_id}",
            "status": "not_found"
        }

    result = {
        "job_id": job.id,
        "status": job.status.value,
        "progress": job.progress,
        "original_filename": job.original_filename,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }

    if job.status == JobStatus.COMPLETED:
        result["files"] = job.files
        result["message"] = (
            f"Separation complete. {len(job.files)} files available. "
            f"Use download_file or download_zip to retrieve results."
        )
    elif job.status == JobStatus.FAILED:
        result["error"] = job.error
    else:
        status_messages = {
            JobStatus.PENDING: "Job queued, waiting for worker",
            JobStatus.PREPARING: "Normalizing audio file",
            JobStatus.PROCESSING: "Running Demucs separation",
            JobStatus.GENERATING: "Generating RM tracks",
        }
        result["message"] = status_messages.get(job.status, "Processing")

    return result


def download_file(job_id: str, filename: str) -> dict[str, Any]:
    """Download a specific output file from a completed job.

    Args:
        job_id: The job ID
        filename: Name of the file to download (e.g., 'vocals.mp3')

    Returns:
        Dict containing:
        - filename: The requested filename
        - content: Base64-encoded file content
        - size_bytes: File size in bytes
    """
    job = Job.get(job_id)

    if job is None:
        return {"error": f"Job not found: {job_id}"}

    if job.status != JobStatus.COMPLETED:
        return {
            "error": f"Job not completed. Current status: {job.status.value}",
            "status": job.status.value
        }

    if filename not in job.files:
        return {
            "error": f"File not found: {filename}",
            "available_files": job.files
        }

    content = get_file_content(job_id, filename)
    if content is None:
        return {"error": f"Failed to read file: {filename}"}

    return {
        "filename": filename,
        "content": base64.b64encode(content).decode("utf-8"),
        "size_bytes": len(content),
        "encoding": "base64"
    }


def download_zip(job_id: str) -> dict[str, Any]:
    """Download all output files as a ZIP archive.

    Args:
        job_id: The job ID

    Returns:
        Dict containing:
        - filename: Name of the ZIP file
        - content: Base64-encoded ZIP content
        - size_bytes: ZIP file size in bytes
        - files: List of files included in the ZIP
    """
    job = Job.get(job_id)

    if job is None:
        return {"error": f"Job not found: {job_id}"}

    if job.status != JobStatus.COMPLETED:
        return {
            "error": f"Job not completed. Current status: {job.status.value}",
            "status": job.status.value
        }

    zip_path = create_zip(job_id)
    if zip_path is None:
        return {"error": "No output files available"}

    content = zip_path.read_bytes()
    zip_filename = f"{job.original_filename.rsplit('.', 1)[0]}_separated.zip"

    return {
        "filename": zip_filename,
        "content": base64.b64encode(content).decode("utf-8"),
        "size_bytes": len(content),
        "encoding": "base64",
        "files": job.files
    }


def list_jobs(limit: int = 20) -> dict[str, Any]:
    """List recent audio separation jobs.

    Args:
        limit: Maximum number of jobs to return (default: 20)

    Returns:
        Dict containing:
        - jobs: List of job summaries
        - total: Number of jobs returned
    """
    jobs = Job.list_all(limit=limit)

    job_summaries = []
    for job in jobs:
        summary = {
            "job_id": job.id,
            "original_filename": job.original_filename,
            "status": job.status.value,
            "progress": job.progress,
            "created_at": job.created_at,
        }
        if job.status == JobStatus.COMPLETED:
            summary["files_count"] = len(job.files)
        elif job.status == JobStatus.FAILED:
            # Truncate error for summary
            summary["error"] = (job.error or "")[:100]
        job_summaries.append(summary)

    return {
        "jobs": job_summaries,
        "total": len(job_summaries)
    }


# Tool definitions for MCP registration
TOOL_DEFINITIONS = [
    {
        "name": "submit_audio_job",
        "description": "Submit an audio file for Demucs-based stem separation. "
                       "Separates audio into vocals, drums, bass, and other stems, "
                       "plus generates RM (remaining music) tracks for each stem.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the audio file to process. "
                                   "Supported formats: MP3, WAV, FLAC, OGG, M4A, AAC"
                }
            },
            "required": ["file_path"]
        }
    },
    {
        "name": "get_job_status",
        "description": "Get the current status and progress of an audio separation job.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {
                    "type": "string",
                    "description": "The job ID returned from submit_audio_job"
                }
            },
            "required": ["job_id"]
        }
    },
    {
        "name": "download_file",
        "description": "Download a specific output file from a completed job. "
                       "Returns base64-encoded content.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {
                    "type": "string",
                    "description": "The job ID"
                },
                "filename": {
                    "type": "string",
                    "description": "Name of the file to download (e.g., 'vocals.mp3', 'RM_vocals.mp3')"
                }
            },
            "required": ["job_id", "filename"]
        }
    },
    {
        "name": "download_zip",
        "description": "Download all output files from a completed job as a ZIP archive. "
                       "Returns base64-encoded ZIP content.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {
                    "type": "string",
                    "description": "The job ID"
                }
            },
            "required": ["job_id"]
        }
    },
    {
        "name": "list_jobs",
        "description": "List recent audio separation jobs with their status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of jobs to return (default: 20)",
                    "default": 20
                }
            },
            "required": []
        }
    }
]


# Function dispatch table
TOOL_HANDLERS = {
    "submit_audio_job": submit_audio_job,
    "get_job_status": get_job_status,
    "download_file": download_file,
    "download_zip": download_zip,
    "list_jobs": list_jobs,
}
