"""PMP — Production Music Platform Web Server.

Usage:
    python server.py          Start web server on http://localhost:3000
"""

from __future__ import annotations

import io
import shutil
import threading
import zipfile
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file, abort

import config
from lib.naming import sanitize_output_name
from lib.separator import process_song

app = Flask(__name__)

# --- Processing state ---

_lock = threading.Lock()
_semaphore = threading.Semaphore(1)
# song_name -> {"status": "queued"|"processing"|"error", "error"?: str}
_processing: dict[str, dict] = {}


def _get_song_status(song_name: str) -> dict:
    """Determine song status from memory state + filesystem."""
    with _lock:
        if song_name in _processing:
            return dict(_processing[song_name])

    output_dir = config.OUTPUT_DIR / song_name
    if not output_dir.exists():
        return {"status": "pending"}

    stems_dir = output_dir / "stems"
    stem_count = len(list(stems_dir.glob("*.wav"))) if stems_dir.exists() else 0
    mr_count = len(list(output_dir.glob("no-*.wav")))

    if stem_count >= 4 and mr_count >= 4:
        return {"status": "done"}
    return {"status": "pending"}


def _process_worker(song_name: str, source_path: Path, force: bool = False) -> None:
    """Background worker: acquire semaphore, run demucs, update state."""
    with _lock:
        _processing[song_name] = {"status": "queued"}

    _semaphore.acquire()
    try:
        with _lock:
            # Check if cancelled (song deleted while queued)
            if song_name not in _processing:
                return
            _processing[song_name] = {"status": "processing"}

        output_dir = config.OUTPUT_DIR / song_name
        if force and output_dir.exists():
            shutil.rmtree(output_dir)

        process_song(source_path, output_dir)

        with _lock:
            del _processing[song_name]
    except Exception as e:
        with _lock:
            _processing[song_name] = {"status": "error", "error": str(e)}
    finally:
        _semaphore.release()


def _safe_name(name: str) -> str:
    """Validate a song name to prevent path traversal."""
    resolved = (config.OUTPUT_DIR / name).resolve()
    if not str(resolved).startswith(str(config.OUTPUT_DIR.resolve())):
        abort(400, "Invalid song name")
    if "/" in name or "\\" in name or name.startswith("."):
        abort(400, "Invalid song name")
    return name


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


def _find_source_file(song_name: str) -> Path | None:
    """Find the source file that maps to a given output name."""
    for f in config.SOURCE_DIR.iterdir():
        if f.is_file() and f.suffix.lower() in config.SUPPORTED_FORMATS:
            if sanitize_output_name(f.name) == song_name:
                return f
    return None


# --- Routes ---


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/songs")
def api_songs():
    songs = []
    seen_names: set[str] = set()

    # Songs from source/
    if config.SOURCE_DIR.exists():
        for f in sorted(config.SOURCE_DIR.iterdir()):
            if f.is_file() and f.suffix.lower() in config.SUPPORTED_FORMATS:
                name = sanitize_output_name(f.name)
                seen_names.add(name)
                status_info = _get_song_status(name)
                output_dir = config.OUTPUT_DIR / name

                song_data = {
                    "name": name,
                    "source_file": f.name,
                    "source_size": f.stat().st_size,
                    "source_size_fmt": _format_size(f.stat().st_size),
                    "status": status_info["status"],
                }

                if status_info.get("error"):
                    song_data["error"] = status_info["error"]

                if status_info["status"] == "done":
                    song_data["output_size"] = _dir_size(output_dir)
                    song_data["output_size_fmt"] = _format_size(
                        song_data["output_size"]
                    )
                    # List available files
                    files = []
                    stems_dir = output_dir / "stems"
                    if stems_dir.exists():
                        for stem in sorted(stems_dir.glob("*.wav")):
                            files.append({
                                "path": f"stems/{stem.name}",
                                "name": stem.stem,
                                "type": "stem",
                                "size": stem.stat().st_size,
                                "size_fmt": _format_size(stem.stat().st_size),
                            })
                    for mr in sorted(output_dir.glob("no-*.wav")):
                        files.append({
                            "path": mr.name,
                            "name": mr.stem,
                            "type": "mr",
                            "size": mr.stat().st_size,
                            "size_fmt": _format_size(mr.stat().st_size),
                        })
                    song_data["files"] = files

                songs.append(song_data)

    return jsonify({"songs": songs})


@app.route("/api/upload", methods=["POST"])
def api_upload():
    if "files" not in request.files:
        return jsonify({"error": "No files provided"}), 400

    uploaded = []
    errors = []

    for f in request.files.getlist("files"):
        if not f.filename:
            continue
        ext = Path(f.filename).suffix.lower()
        if ext not in config.SUPPORTED_FORMATS:
            errors.append(f"{f.filename}: unsupported format ({ext})")
            continue

        dest = config.SOURCE_DIR / f.filename
        if dest.exists():
            errors.append(f"{f.filename}: already exists")
            continue

        f.save(str(dest))
        uploaded.append(f.filename)

    return jsonify({"uploaded": uploaded, "errors": errors})


@app.route("/api/process/<name>", methods=["POST"])
def api_process(name: str):
    name = _safe_name(name)
    force = request.json.get("force", False) if request.is_json else False

    status = _get_song_status(name)
    if status["status"] in ("queued", "processing"):
        return jsonify({"error": "Already processing"}), 409

    source = _find_source_file(name)
    if source is None:
        return jsonify({"error": "Source file not found"}), 404

    if status["status"] == "done" and not force:
        return jsonify({"error": "Already processed. Use force=true to reprocess."}), 409

    # Clear error state if retrying
    with _lock:
        _processing.pop(name, None)

    t = threading.Thread(target=_process_worker, args=(name, source, force), daemon=True)
    t.start()

    return jsonify({"status": "queued", "name": name})


@app.route("/api/process-all", methods=["POST"])
def api_process_all():
    force = request.json.get("force", False) if request.is_json else False
    queued = []

    if config.SOURCE_DIR.exists():
        for f in sorted(config.SOURCE_DIR.iterdir()):
            if f.is_file() and f.suffix.lower() in config.SUPPORTED_FORMATS:
                name = sanitize_output_name(f.name)
                status = _get_song_status(name)

                if status["status"] in ("queued", "processing"):
                    continue
                if status["status"] == "done" and not force:
                    continue

                with _lock:
                    _processing.pop(name, None)

                t = threading.Thread(
                    target=_process_worker, args=(name, f, force), daemon=True
                )
                t.start()
                queued.append(name)

    return jsonify({"queued": queued})


@app.route("/api/download/<name>/<path:filepath>")
def api_download(name: str, filepath: str):
    name = _safe_name(name)
    output_dir = config.OUTPUT_DIR / name

    file_path = (output_dir / filepath).resolve()
    if not str(file_path).startswith(str(output_dir.resolve())):
        abort(400, "Invalid file path")

    if not file_path.exists() or not file_path.is_file():
        abort(404)

    return send_file(file_path, as_attachment=True)


@app.route("/api/download-zip/<name>")
def api_download_zip(name: str):
    name = _safe_name(name)
    output_dir = config.OUTPUT_DIR / name

    if not output_dir.exists():
        abort(404)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(output_dir.rglob("*")):
            if f.is_file():
                arcname = f"{name}/{f.relative_to(output_dir)}"
                zf.write(f, arcname)
    buf.seek(0)

    return send_file(
        buf,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"{name}.zip",
    )


@app.route("/api/songs/<name>", methods=["DELETE"])
def api_delete(name: str):
    name = _safe_name(name)
    output_dir = config.OUTPUT_DIR / name

    if not output_dir.exists():
        return jsonify({"error": "Not found"}), 404

    # Cancel if queued
    with _lock:
        _processing.pop(name, None)

    size = _dir_size(output_dir)
    shutil.rmtree(output_dir)

    return jsonify({"deleted": name, "freed": _format_size(size)})


if __name__ == "__main__":
    print("PMP Web UI: http://localhost:3002")
    app.run(host="127.0.0.1", port=3002, debug=False)
