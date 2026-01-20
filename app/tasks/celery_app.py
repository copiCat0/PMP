"""Celery application configuration."""

from celery import Celery

import config

celery_app = Celery(
    "pmp",
    broker=config.CELERY_BROKER_URL,
    backend=config.CELERY_RESULT_BACKEND,
    include=["app.tasks.separation"]
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",

    # Timezone
    timezone="UTC",
    enable_utc=True,

    # Task result settings
    task_track_started=True,
    result_expires=60 * 60 * 24 * 7,  # 7 days

    # Worker settings
    worker_prefetch_multiplier=1,  # One task at a time (Demucs is resource-intensive)
    task_acks_late=True,

    # Task time limits
    task_soft_time_limit=60 * 30,  # 30 minutes soft limit
    task_time_limit=60 * 35,  # 35 minutes hard limit
)
