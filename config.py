"""Configuration settings for PMP MCP Server."""

import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent.resolve()
DATA_DIR = Path(os.getenv("PMP_DATA_DIR", BASE_DIR / "data"))
JOBS_DIR = DATA_DIR / "jobs"
TEMP_DIR = DATA_DIR / "temp"

# Ensure directories exist
JOBS_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Redis configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_JOB_PREFIX = "pmp:job:"
REDIS_JOB_LIST_KEY = "pmp:jobs"
REDIS_JOB_TTL = 60 * 60 * 24 * 7  # 7 days

# Celery configuration
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", REDIS_URL)

# Audio processing limits
MAX_FILE_SIZE_MB = int(os.getenv("PMP_MAX_FILE_SIZE_MB", "500"))
MAX_DURATION_SECONDS = int(os.getenv("PMP_MAX_DURATION_SECONDS", "1800"))  # 30 minutes
SUPPORTED_FORMATS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"}

# Audio normalization settings
SAMPLE_RATE = 44100
BIT_DEPTH = 16
CHANNELS = 2

# Demucs settings
DEMUCS_MODEL = os.getenv("DEMUCS_MODEL", "htdemucs")
DEMUCS_DEVICE = os.getenv("DEMUCS_DEVICE", "cpu")  # or "cuda"

# Output stems
STEM_NAMES = ["vocals", "drums", "bass", "other"]

# RM (Remaining Music) tracks configuration
RM_TRACKS = {
    "MR_vocals": ["drums", "bass", "other"],      # Everything except vocals
    "MR_drums": ["vocals", "bass", "other"],       # Everything except drums
    "MR_bass": ["vocals", "drums", "other"],       # Everything except bass
    "MR_other": ["vocals", "drums", "bass"],       # Everything except other
}

# Job list settings
MAX_JOBS_IN_LIST = 100
