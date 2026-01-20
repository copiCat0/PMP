"""Job model for Redis-based state management."""

import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Optional

import config
from app import get_redis


class JobStatus(str, Enum):
    """Job status enumeration."""
    PENDING = "pending"
    PREPARING = "preparing"
    PROCESSING = "processing"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Job:
    """Job model representing an audio separation task."""

    id: str
    original_filename: str
    status: JobStatus = JobStatus.PENDING
    progress: int = 0
    files: list[str] = field(default_factory=list)
    error: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    @classmethod
    def create(cls, original_filename: str) -> "Job":
        """Create a new job with a unique ID."""
        job_id = str(uuid.uuid4())
        job = cls(id=job_id, original_filename=original_filename)
        job.save()

        # Add to job list
        redis_client = get_redis()
        redis_client.lpush(config.REDIS_JOB_LIST_KEY, job_id)
        # Trim list to max size
        redis_client.ltrim(config.REDIS_JOB_LIST_KEY, 0, config.MAX_JOBS_IN_LIST - 1)

        return job

    @classmethod
    def get(cls, job_id: str) -> Optional["Job"]:
        """Get a job by ID from Redis."""
        redis_client = get_redis()
        key = f"{config.REDIS_JOB_PREFIX}{job_id}"
        data = redis_client.get(key)

        if data is None:
            return None

        job_dict = json.loads(data)
        job_dict["status"] = JobStatus(job_dict["status"])
        return cls(**job_dict)

    @classmethod
    def list_all(cls, limit: int = 50) -> list["Job"]:
        """List all jobs, ordered by most recent first."""
        redis_client = get_redis()
        job_ids = redis_client.lrange(config.REDIS_JOB_LIST_KEY, 0, limit - 1)

        jobs = []
        for job_id in job_ids:
            job = cls.get(job_id)
            if job:
                jobs.append(job)

        return jobs

    def save(self) -> None:
        """Save job to Redis."""
        self.updated_at = datetime.utcnow().isoformat()

        redis_client = get_redis()
        key = f"{config.REDIS_JOB_PREFIX}{self.id}"

        data = asdict(self)
        data["status"] = self.status.value

        redis_client.setex(key, config.REDIS_JOB_TTL, json.dumps(data))

    def update_status(self, status: JobStatus, progress: int = None) -> None:
        """Update job status and optionally progress."""
        self.status = status
        if progress is not None:
            self.progress = progress
        self.save()

    def set_error(self, error: str) -> None:
        """Set job error and mark as failed."""
        self.error = error
        self.status = JobStatus.FAILED
        self.save()

    def add_file(self, filename: str) -> None:
        """Add an output file to the job."""
        if filename not in self.files:
            self.files.append(filename)
            self.save()

    def set_files(self, files: list[str]) -> None:
        """Set all output files for the job."""
        self.files = files
        self.save()

    def to_dict(self) -> dict:
        """Convert job to dictionary for API responses."""
        return {
            "id": self.id,
            "original_filename": self.original_filename,
            "status": self.status.value,
            "progress": self.progress,
            "files": self.files,
            "error": self.error,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
