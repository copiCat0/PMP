"""Tasks package."""

from app.tasks.celery_app import celery_app
from app.tasks.separation import process_audio

__all__ = ["celery_app", "process_audio"]
