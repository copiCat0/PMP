#!/usr/bin/env python3
"""PMP — Production Music Platform CLI.

Usage:
    python pmp.py              Process all unprocessed songs in source/
    python pmp.py process FILE Process a specific file
    python pmp.py status       Show processing status
    python pmp.py clean [SONG] Delete output folder(s)
    python pmp.py export [SONG] Create ZIP archive(s)
    python pmp.py tab SONG     Transcribe bass stem to TAB
    python pmp.py --force      Re-process all songs (even already done)
"""

from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path

import config
from lib.naming import sanitize_output_name
from lib.separator import process_song


def get_output_name(filename: str) -> str:
    """Generate clean output directory name from filename."""
    return sanitize_output_name(filename)


def is_processed(song_name: str) -> bool:
    """Check if a song has stems/ (4 files) + no-*.wav (4 files)."""
    output_dir = config.OUTPUT_DIR / song_name
    if not output_dir.exists():
        return False
    stems_dir = output_dir / "stems"
    stem_count = len(list(stems_dir.glob("*.wav"))) if stems_dir.exists() else 0
    mr_count = len(list(output_dir.glob("no-*.wav")))
    return stem_count >= 4 and mr_count >= 4


def find_songs() -> list[Path]:
    """Find all supported audio files in source/."""
    songs = []
    for f in sorted(config.SOURCE_DIR.iterdir()):
        if f.is_file() and f.suffix.lower() in config.SUPPORTED_FORMATS:
            songs.append(f)
    return songs


def find_output_dirs() -> list[Path]:
    """Find all output directories."""
    if not config.OUTPUT_DIR.exists():
        return []
    return sorted(
        d for d in config.OUTPUT_DIR.iterdir()
        if d.is_dir() and not d.name.startswith(".")
    )


def _format_size(size_bytes: int) -> str:
    """Format byte size to human-readable string."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 ** 3:
        return f"{size_bytes / 1024 ** 2:.1f} MB"
    else:
        return f"{size_bytes / 1024 ** 3:.2f} GB"


def _dir_size(path: Path) -> int:
    """Calculate total size of a directory recursively."""
    total = 0
    for f in path.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total


# --- Commands ---


def cmd_status() -> None:
    """Show processing status for all songs in source/."""
    songs = find_songs()
    if not songs:
        print("No audio files found in source/")
        return

    # Map output names to source files, cache sizes
    source_output_names = set()
    dir_sizes: dict[str, int] = {}
    processed = 0
    pending = 0

    for song in songs:
        name = get_output_name(song.name)
        source_output_names.add(name)
        output_dir = config.OUTPUT_DIR / name
        done = is_processed(name)

        if done:
            size = _dir_size(output_dir)
            dir_sizes[name] = size
            status = f"done ({_format_size(size)})"
            processed += 1
        else:
            if output_dir.exists():
                dir_sizes[name] = _dir_size(output_dir)
            stems_dir = output_dir / "stems"
            stem_count = len(list(stems_dir.glob("*.wav"))) if stems_dir.exists() else 0
            mr_count = len(list(output_dir.glob("no-*.wav"))) if output_dir.exists() else 0
            status = f"pending (stems: {stem_count}/4, mr: {mr_count}/4)"
            pending += 1

        mark = "[OK]" if done else "[  ]"
        print(f"  {mark} {song.name} → {name}/  — {status}")

    # Detect legacy/orphan output folders
    all_outputs = find_output_dirs()
    legacy = [d for d in all_outputs if d.name not in source_output_names]
    if legacy:
        print(f"\n  Legacy/orphan outputs ({len(legacy)}):")
        for d in legacy:
            size = _dir_size(d)
            dir_sizes[d.name] = size
            wav_count = len(list(d.rglob("*.wav")))
            print(f"    [?] {d.name}/  — {wav_count} wav, {_format_size(size)}")

    # Summary (use cached sizes)
    total_size = sum(dir_sizes.get(d.name, 0) for d in all_outputs)
    print(f"\nTotal: {len(songs)} songs, {processed} processed, {pending} pending")
    print(f"Disk usage: {_format_size(total_size)} in {config.OUTPUT_DIR}/")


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
        print(f"[{i}/{len(to_process)}] {song.name} → {name}/")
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

    print(f"=== PMP: Processing {path.name} → {name}/ ===\n")
    output_dir = config.OUTPUT_DIR / name
    process_song(path, output_dir)
    print("\n=== Done! ===")


def cmd_clean(song: str | None, include_zip: bool = False) -> None:
    """Delete output folder(s)."""
    if song:
        # Clean specific song
        output_dir = config.OUTPUT_DIR / song
        if not output_dir.exists():
            print(f"Output not found: {song}")
            sys.exit(1)
        size = _dir_size(output_dir)
        shutil.rmtree(output_dir)
        print(f"Deleted: {output_dir}/ ({_format_size(size)})")

        if include_zip:
            zip_path = config.OUTPUT_DIR / f"{song}.zip"
            if zip_path.exists():
                zip_size = zip_path.stat().st_size
                zip_path.unlink()
                print(f"Deleted: {zip_path} ({_format_size(zip_size)})")
    else:
        # Clean all — confirm first
        outputs = find_output_dirs()
        if not outputs:
            print("No outputs to clean.")
            return

        total_size = sum(_dir_size(d) for d in outputs)
        print(f"This will delete {len(outputs)} output folders ({_format_size(total_size)}).")
        confirm = input("Are you sure? [y/N] ").strip().lower()
        if confirm != "y":
            print("Cancelled.")
            return

        for d in outputs:
            shutil.rmtree(d)
        print(f"Deleted {len(outputs)} output folders.")

        if include_zip:
            zips = list(config.OUTPUT_DIR.glob("*.zip"))
            for z in zips:
                z.unlink()
            if zips:
                print(f"Deleted {len(zips)} ZIP files.")


def cmd_export(song: str | None, output_path: str | None) -> None:
    """Create ZIP archive(s) from output folder(s)."""
    if song:
        _export_song(song, output_path)
    else:
        # Export all processed songs
        outputs = find_output_dirs()
        if not outputs:
            print("No outputs to export.")
            return

        exported = 0
        for d in outputs:
            if is_processed(d.name):
                _export_song(d.name, output_path)
                exported += 1

        if exported == 0:
            print("No fully processed songs to export.")
        else:
            print(f"\nExported {exported} songs.")


def cmd_tab(song: str, force: bool = False, polyphonic: bool = False) -> None:
    """Transcribe stems/bass.wav to bass TAB."""
    output_dir = config.OUTPUT_DIR / song
    bass_wav = output_dir / "stems" / "bass.wav"
    if not bass_wav.exists():
        print(f"Bass stem not found: {bass_wav}")
        print(f"Run 'python pmp.py process' first to generate stems.")
        sys.exit(1)

    tab_path = output_dir / "bass.tab.txt"
    midi_path = output_dir / "bass.mid"
    notes_path = output_dir / "bass.notes.txt"

    if not force and tab_path.exists():
        print(f"Already transcribed: {tab_path}. Use --force to re-run.")
        return

    print(f"=== PMP: Transcribing {song}/stems/bass.wav ===\n")
    print("  Loading basic-pitch model and running inference...", flush=True)
    from lib.transcribe import collapse_to_monophonic, transcribe
    from lib.tab import assign_positions, render_note_list, render_tab

    raw_notes = transcribe(bass_wav, midi_out=midi_path)
    print(f"  Detected {len(raw_notes)} raw notes", flush=True)

    if polyphonic:
        notes = raw_notes
    else:
        notes = collapse_to_monophonic(raw_notes)
        print(f"  Collapsed to monophonic: {len(notes)} notes "
              f"(removed {len(raw_notes) - len(notes)} simultaneous/harmonic)", flush=True)

    if not notes:
        print("  No notes detected.")
        return

    positions = assign_positions(notes)
    in_range = sum(1 for p in positions if p is not None)
    out_of_range = len(positions) - in_range
    print(f"  Mapped to fretboard: {in_range} notes ({out_of_range} out of range)", flush=True)

    tab_text = render_tab(notes, positions)
    note_table = render_note_list(notes, positions)

    tab_path.write_text(tab_text, encoding="utf-8")
    notes_path.write_text(note_table, encoding="utf-8")

    print(f"\n  bass.mid          ({midi_path.stat().st_size:,} bytes)")
    print(f"  bass.tab.txt      ({tab_path.stat().st_size:,} bytes)")
    print(f"  bass.notes.txt    ({notes_path.stat().st_size:,} bytes)")
    print("\n=== Done! ===")


def _export_song(song_name: str, output_path: str | None) -> None:
    """Create ZIP archive for a single song."""
    output_dir = config.OUTPUT_DIR / song_name
    if not output_dir.exists():
        print(f"Output not found: {song_name}")
        sys.exit(1)

    if output_path:
        dest_dir = Path(output_path)
        dest_dir.mkdir(parents=True, exist_ok=True)
        zip_path = dest_dir / f"{song_name}.zip"
    else:
        zip_path = config.OUTPUT_DIR / f"{song_name}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in sorted(output_dir.rglob("*")):
            if file.is_file():
                arcname = f"{song_name}/{file.relative_to(output_dir)}"
                zf.write(file, arcname)

    size = zip_path.stat().st_size
    print(f"  {song_name}.zip ({_format_size(size)})")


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

    p_clean = sub.add_parser("clean", help="Delete output folder(s)")
    p_clean.add_argument("song", nargs="?", help="Song output name (omit for all)")
    p_clean.add_argument("--zip", action="store_true", help="Also delete ZIP files")

    p_export = sub.add_parser("export", help="Create ZIP archive(s)")
    p_export.add_argument("song", nargs="?", help="Song output name (omit for all)")
    p_export.add_argument("-o", "--output", help="Output directory for ZIP file(s)")

    p_tab = sub.add_parser("tab", help="Transcribe bass stem to TAB")
    p_tab.add_argument("song", help="Song output name (folder under outputs/)")
    p_tab.add_argument(
        "--polyphonic", action="store_true",
        help="Keep all detected notes (default: collapse simultaneous notes for cleaner bass line)",
    )

    args = parser.parse_args()

    if args.command == "status":
        cmd_status()
    elif args.command == "process":
        cmd_process_file(args.file, force=args.force)
    elif args.command == "clean":
        cmd_clean(args.song, include_zip=args.zip)
    elif args.command == "export":
        cmd_export(args.song, output_path=args.output)
    elif args.command == "tab":
        cmd_tab(args.song, force=args.force, polyphonic=args.polyphonic)
    else:
        cmd_process_all(force=args.force)


if __name__ == "__main__":
    main()
