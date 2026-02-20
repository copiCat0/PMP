"""Filename sanitization utilities for output directory naming."""

import re
import unicodedata
from pathlib import Path


def sanitize_output_name(filename: str) -> str:
    """Generate a clean output directory name from a source filename.

    Rules applied in order:
    1. Remove file extension
    2. Remove download-site tags like _(mp3.pm), [mp3.pm], (musicsite)
    3. Remove leading track numbers like "02. " or "13 - "
    4. Remove bracket pairs 「」【】〔〕
    5. Replace parentheses () with their content kept
    6. Replace spaces and underscores with hyphens
    7. Remove non-alphanumeric chars except hyphens and CJK/Kana
    8. Collapse consecutive hyphens, strip leading/trailing hyphens
    9. Unicode NFC normalization

    Korean/Japanese/Chinese characters are preserved.
    """
    name = Path(filename).stem

    # Remove download-site tags: _(mp3.pm), _(site.com), [mp3.pm] etc.
    name = re.sub(r'[\s_]*[_\-]?\((?:mp3\.pm|flac\.pm|[a-z0-9]+\.[a-z]{2,4})\)', '', name, flags=re.IGNORECASE)
    name = re.sub(r'[\s_]*\[(?:mp3\.pm|flac\.pm|[a-z0-9]+\.[a-z]{2,4})\]', '', name, flags=re.IGNORECASE)

    # Remove leading track numbers: "02. ", "02 - ", "13. ", "2 "
    name = re.sub(r'^\d{1,3}[\.\s\-]+\s*', '', name)

    # Remove Japanese-style brackets but keep content
    name = re.sub(r'[「」【】〔〕『』]', '', name)

    # Replace parentheses with hyphens (keeps content, adds separation)
    name = re.sub(r'[()]', '-', name)

    # Replace spaces and underscores with hyphens
    name = re.sub(r'[\s_]+', '-', name)

    # Keep: alphanumeric, hyphens, CJK Unified Ideographs, Hiragana, Katakana, Hangul
    name = re.sub(
        r'[^\w\-\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]',
        '',
        name,
    )

    # Collapse consecutive hyphens
    name = re.sub(r'-{2,}', '-', name)

    # Strip leading/trailing hyphens
    name = name.strip('-')

    # Unicode NFC normalization
    name = unicodedata.normalize('NFC', name)

    return name if name else 'untitled'


def resolve_collision(name: str, existing: set[str]) -> str:
    """Add numeric suffix if name collides with existing names.

    Returns name with -2, -3, etc. suffix if needed.
    """
    if name not in existing:
        return name

    counter = 2
    while f"{name}-{counter}" in existing:
        counter += 1
    return f"{name}-{counter}"
