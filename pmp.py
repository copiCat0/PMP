#!/usr/bin/env python3
"""PMP — Production Music Platform CLI.

Usage:
    python pmp.py              Process all unprocessed songs in source/
    python pmp.py process FILE Process a specific file
    python pmp.py status       Show processing status
    python pmp.py --force      Re-process all songs (even already done)
"""

import argparse
import sys
from pathlib import Path

import config
from lib.separator import process_song


def get_output_name(filename: str) -> str:
    """Generate clean output directory name from filename."""
    return Path(filename).stem


def is_processed(song_name: str) -> bool:
    """Check if a song already has 8+ WAV files in its output dir."""
    output_dir = config.OUTPUT_DIR / song_name
    if not output_dir.exists():
        return False
    return len(list(output_dir.glob("*.wav"))) >= 8


def find_songs() -> list[Path]:
    """Find all supported audio files in source/."""
    songs = []
    for f in sorted(config.SOURCE_DIR.iterdir()):
        if f.is_file() and f.suffix.lower() in config.SUPPORTED_FORMATS:
            songs.append(f)
    return songs


def cmd_status() -> None:
    """Show processing status for all songs in source/."""
    songs = find_songs()
    if not songs:
        print("No audio files found in source/")
        return

    processed = 0
    pending = 0

    for song in songs:
        name = get_output_name(song.name)
        output_dir = config.OUTPUT_DIR / name
        wav_count = len(list(output_dir.glob("*.wav"))) if output_dir.exists() else 0
        done = wav_count >= 8
        status = f"done ({wav_count} files)" if done else f"pending ({wav_count} files)"
        print(f"  {'[OK]' if done else '[  ]'} {song.name}  — {status}")
        if done:
            processed += 1
        else:
            pending += 1

    print(f"\nTotal: {len(songs)} songs, {processed} processed, {pending} pending")


def cmd_process_all(force: bool = False) -> None:
    """Process all songs in source/."""
    songs = find_songs()
    if not songs:
        print("No audio files found in source/")
        return

    to_process = []
    for song in songs:
        name = get_output_name(song.name)
        if force or not is_processed(name):
            to_process.append(song)

    if not to_process:
        print("All songs already processed. Use --force to re-process.")
        return

    print(f"=== PMP: Processing {len(to_process)} of {len(songs)} songs ===\n")

    errors = []
    for i, song in enumerate(to_process, 1):
        name = get_output_name(song.name)
        print(f"[{i}/{len(to_process)}] {song.name}")
        try:
            output_dir = config.OUTPUT_DIR / name
            process_song(song, output_dir)
        except Exception as e:
            print(f"  ERROR: {e}")
            errors.append((song.name, str(e)))
        print()

    print("=== Done! ===")
    if errors:
        print(f"\n{len(errors)} failed:")
        for name, err in errors:
            print(f"  - {name}: {err}")


def cmd_process_file(file_path: str, force: bool = False) -> None:
    """Process a specific file."""
    path = Path(file_path)
    if not path.is_absolute():
        path = config.SOURCE_DIR / path

    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)

    if path.suffix.lower() not in config.SUPPORTED_FORMATS:
        print(f"Unsupported format: {path.suffix}")
        sys.exit(1)

    name = get_output_name(path.name)
    if not force and is_processed(name):
        print(f"Already processed: {name}. Use --force to re-process.")
        return

    print(f"=== PMP: Processing {path.name} ===\n")
    output_dir = config.OUTPUT_DIR / name
    process_song(path, output_dir)
    print("\n=== Done! ===")


def main():
    parser = argparse.ArgumentParser(
        description="PMP — Audio stem separation using Demucs",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Re-process even if outputs already exist",
    )

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Show processing status")

    p_process = sub.add_parser("process", help="Process a specific file")
    p_process.add_argument("file", help="Audio file path (absolute or relative to source/)")

    args = parser.parse_args()

    if args.command == "status":
        cmd_status()
    elif args.command == "process":
        cmd_process_file(args.file, force=args.force)
    else:
        cmd_process_all(force=args.force)


if __name__ == "__main__":
    main()
