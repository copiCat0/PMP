"""Bass guitar fretboard mapping and ASCII TAB rendering.

Standard 4-string bass tuning (low to high): E1, A1, D2, G2.
TAB display order (top to bottom): G (high), D, A, E (low).
"""

from __future__ import annotations

from typing import NamedTuple, Optional

from lib.transcribe import Note


# Display order: top of TAB is high string (G), bottom is low (E).
STRING_NAMES = ["G", "D", "A", "E"]
OPEN_MIDI = [43, 38, 33, 28]  # G2, D2, A1, E1 — index aligned with STRING_NAMES
NUM_FRETS = 24
PITCH_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


class TabPosition(NamedTuple):
    string: int  # index into STRING_NAMES (0=G top, 3=E bottom)
    fret: int    # 0..NUM_FRETS


def midi_to_name(midi: int) -> str:
    """MIDI number → e.g. 'E1', 'C#2'. Uses scientific pitch notation (C4 = 60)."""
    return f"{PITCH_NAMES[midi % 12]}{midi // 12 - 1}"


def positions_for(midi: int) -> list[TabPosition]:
    """All playable (string, fret) pairs for a given MIDI note on a 4-string bass."""
    out = []
    for s, open_pitch in enumerate(OPEN_MIDI):
        fret = midi - open_pitch
        if 0 <= fret <= NUM_FRETS:
            out.append(TabPosition(string=s, fret=fret))
    return out


def best_position(midi: int, prev: Optional[TabPosition]) -> Optional[TabPosition]:
    """Pick the most natural fingering for a note.

    First note: prefer lowest fret, then thicker (lower-pitched) string for fuller tone.
    Subsequent notes: minimize hand movement, then prefer same string, then lower fret.
    """
    options = positions_for(midi)
    if not options:
        return None

    if prev is None:
        # (fret asc, string desc) → low fret, thicker string
        return min(options, key=lambda p: (p.fret, -p.string))

    return min(
        options,
        key=lambda p: (
            abs(p.fret - prev.fret),
            0 if p.string == prev.string else 1,
            p.fret,
        ),
    )


def assign_positions(notes: list[Note]) -> list[Optional[TabPosition]]:
    """Assign a TAB position to each note in time order, threading prev-position context."""
    positions: list[Optional[TabPosition]] = []
    prev: Optional[TabPosition] = None
    for n in notes:
        pos = best_position(n.pitch, prev)
        positions.append(pos)
        if pos is not None:
            prev = pos
    return positions


def render_tab(
    notes: list[Note],
    positions: list[Optional[TabPosition]],
    *,
    cols_per_line: int = 32,
) -> str:
    """Render notes + assigned positions as multi-line ASCII bass TAB.

    Columns are notes (chronological), not beats — timing is implicit. Out-of-range
    notes (pos is None) are skipped.
    """
    cols: list[list[str]] = []
    for n, pos in zip(notes, positions):
        if pos is None:
            continue
        cells = ["-"] * 4
        cells[pos.string] = str(pos.fret)
        cols.append(cells)

    if not cols:
        return "(no playable notes)"

    out: list[str] = []
    for chunk_start in range(0, len(cols), cols_per_line):
        chunk = cols[chunk_start : chunk_start + cols_per_line]
        widths = [max(len(cell) for cell in col) for col in chunk]

        for row, name in enumerate(STRING_NAMES):
            parts = [f"{name}|"]
            for col, w in zip(chunk, widths):
                cell = col[row]
                parts.append(cell + "-" * (w - len(cell)))
                parts.append("-")
            parts.append("|")
            out.append("".join(parts))
        out.append("")  # blank line between systems

    return "\n".join(out).rstrip() + "\n"


def render_note_list(
    notes: list[Note],
    positions: list[Optional[TabPosition]],
) -> str:
    """Tabular note list: time, pitch name, MIDI, string, fret, duration."""
    header = f"{'time':>8s}  {'note':>5s}  {'midi':>4s}  {'str':>3s}  {'fret':>4s}  {'dur':>5s}"
    lines = [header, "-" * len(header)]
    for n, pos in zip(notes, positions):
        if pos is None:
            lines.append(
                f"{n.start:8.3f}  {midi_to_name(n.pitch):>5s}  {n.pitch:4d}  "
                f"{'-':>3s}  {'-':>4s}  {n.duration:5.3f}  (out of range)"
            )
        else:
            lines.append(
                f"{n.start:8.3f}  {midi_to_name(n.pitch):>5s}  {n.pitch:4d}  "
                f"{STRING_NAMES[pos.string]:>3s}  {pos.fret:4d}  {n.duration:5.3f}"
            )
    return "\n".join(lines) + "\n"
