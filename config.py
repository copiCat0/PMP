"""Configuration settings for PMP."""

import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent.resolve()
SOURCE_DIR = BASE_DIR / "source"
OUTPUT_DIR = BASE_DIR / "outputs"

# Ensure directories exist
SOURCE_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Audio processing limits
MAX_FILE_SIZE_MB = int(os.getenv("PMP_MAX_FILE_SIZE_MB", "500"))
MAX_DURATION_SECONDS = int(os.getenv("PMP_MAX_DURATION_SECONDS", "1800"))  # 30 minutes
SUPPORTED_FORMATS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"}

# Audio normalization settings
SAMPLE_RATE = 44100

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
