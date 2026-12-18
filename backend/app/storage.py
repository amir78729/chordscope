from __future__ import annotations

import json
import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from app.separation.protocol import is_valid_stem_id


def data_root() -> Path:
    override = os.environ.get("CHORDSCOPE_DATA_DIR")
    if override:
        root = Path(override).expanduser()
    elif os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "ChordScope"
    elif __import__("sys").platform == "darwin":
        root = Path.home() / "Library/Application Support/ChordScope"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "chordscope"
    root.mkdir(parents=True, exist_ok=True)
    (root / "audio").mkdir(exist_ok=True)
    (root / "exports").mkdir(exist_ok=True)
    (root / "stems").mkdir(exist_ok=True)
    return root


def stems_root() -> Path:
    root = data_root() / "stems"
    root.mkdir(exist_ok=True)
    return root


def stems_dir(track_id: str) -> Path:
    """Return the stem directory for a track, rejecting unsafe IDs."""

    try:
        canonical = str(uuid.UUID(track_id))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("Invalid track id") from exc
    if canonical != track_id:
        raise ValueError("Invalid track id")
    return stems_root() / track_id


def separation_jobs_root() -> Path:
    root = data_root() / "separation-jobs"
    root.mkdir(exist_ok=True)
    return root


def evaluations_root() -> Path:
    root = data_root() / "evaluations"
    root.mkdir(exist_ok=True)
    return root


def model_root() -> Path:
    root = data_root() / "models"
    root.mkdir(exist_ok=True)
    return root


def source_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_identity(identity: dict[str, Any]) -> str:
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return sha256(encoded.encode()).hexdigest()


def stem_set_dir(track_id: str, set_id: str) -> Path:
    if len(set_id) != 64 or any(char not in "0123456789abcdef" for char in set_id):
        raise ValueError("Invalid stem set id")
    return stems_dir(track_id) / "sets" / set_id


def write_stem_set(
    track_id: str, set_id: str, manifest: dict[str, Any], files: dict[str, Path]
) -> Path:
    """Atomically publish a fully validated v2 set without touching older sets."""

    required = {entry.get("id") for entry in manifest.get("stems", [])}
    if (
        required != set(files)
        or not required
        or not all(is_valid_stem_id(stem_id) for stem_id in required)
    ):
        raise ValueError("Stem manifest and files do not match")
    target = stem_set_dir(track_id, set_id)
    if target.is_dir():
        return target
    staging = separation_jobs_root() / f"publish-{uuid.uuid4()}"
    staging.mkdir(parents=True)
    try:
        for stem_id, source in files.items():
            if not source.is_file():
                raise ValueError("Stem output is missing")
            destination = staging / f"{stem_id}.wav"
            shutil.copyfile(source, destination)
            if destination.stat().st_size == 0:
                raise ValueError("Stem output is empty")
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        target.parent.mkdir(parents=True, exist_ok=True)
        staging.replace(target)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return target


def stem_set_manifest(track_id: str, set_id: str) -> dict[str, Any] | None:
    path = stem_set_dir(track_id, set_id) / "manifest.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
        return None
    if manifest.get("set_id") != set_id or manifest.get("track_id") != track_id:
        return None
    stems = manifest.get("stems")
    if not isinstance(stems, list) or not stems:
        return None
    seen: set[str] = set()
    for entry in stems:
        if not isinstance(entry, dict):
            return None
        stem_id = entry.get("id")
        filename = entry.get("file")
        if not is_valid_stem_id(stem_id) or stem_id in seen or filename != f"{stem_id}.wav":
            return None
        seen.add(stem_id)
        if not (path.parent / filename).is_file():
            return None
    return manifest


def list_stem_sets(track_id: str) -> list[dict[str, Any]]:
    directory = stems_dir(track_id) / "sets"
    found: list[dict[str, Any]] = []
    if directory.is_dir():
        for child in directory.iterdir():
            if child.is_dir() and (manifest := stem_set_manifest(track_id, child.name)):
                found.append(manifest)
    legacy = stem_manifest(track_id)
    if legacy:
        found.append(
            {
                "set_id": "legacy-dsp",
                "track_id": track_id,
                "method_id": "dsp",
                "label": "Legacy DSP estimate",
                "separator_version": legacy.get("separator_version", "legacy"),
                "created_at": legacy.get("created_at"),
                "sample_rate": legacy.get("sample_rate"),
                "channels": legacy.get("channels"),
                "frames": None,
                "provenance_verified": False,
                "stems": legacy.get("stems", []),
                "metrics": None,
            }
        )
    return sorted(found, key=lambda item: item.get("created_at") or "", reverse=True)


def stem_file_path(track_id: str, set_id: str | None, stem_id: str) -> Path | None:
    if not is_valid_stem_id(stem_id):
        return None
    if set_id is None:
        candidate = stems_dir(track_id) / f"{stem_id}.wav"
        return candidate if candidate.is_file() else None
    manifest = stem_set_manifest(track_id, set_id)
    if manifest is None or stem_id not in {entry["id"] for entry in manifest["stems"]}:
        return None
    candidate = stem_set_dir(track_id, set_id) / f"{stem_id}.wav"
    return candidate if candidate.is_file() else None


def stem_manifest(track_id: str) -> dict[str, Any] | None:
    path = stems_dir(track_id) / "manifest.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, OSError):
        return None


def save_stem_manifest(track_id: str, manifest: dict[str, Any]) -> None:
    directory = stems_dir(track_id)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "manifest.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    temporary.replace(target)


def remove_stem_files(track_id: str) -> None:
    shutil.rmtree(stems_dir(track_id), ignore_errors=True)


def track_audio_path(track_id: str) -> Path | None:
    with connect() as db:
        row = db.execute("SELECT stored_name FROM tracks WHERE id = ?", (track_id,)).fetchone()
    if row is None:
        return None
    return data_root() / "audio" / Path(row["stored_name"]).name


def run_journal_path(run_id: str) -> Path:
    return separation_jobs_root() / run_id / "state.json"


def write_run_journal(run_id: str, payload: dict[str, Any]) -> None:
    path = run_journal_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {**payload, "run_id": run_id, "updated_at": datetime.now(timezone.utc).isoformat()}
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(path)


def read_run_journal(run_id: str) -> dict[str, Any] | None:
    try:
        return json.loads(run_journal_path(run_id).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def prune_run_staging(run_id: str) -> None:
    """Remove only the transient artifacts of one run, never published sets."""

    directory = separation_jobs_root() / run_id
    if not directory.is_dir():
        return
    for transient in ("output", "model-input.wav"):
        target = directory / transient
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        elif target.is_file():
            target.unlink(missing_ok=True)


def reconcile_interrupted_runs() -> list[str]:
    """Mark abandoned processing journals interrupted and clear their staging."""

    interrupted: list[str] = []
    root = separation_jobs_root()
    for child in root.iterdir() if root.is_dir() else []:
        if not child.is_dir():
            continue
        journal = read_run_journal(child.name)
        if journal is None:
            # Directory without a journal cannot be resumed; drop its staging only.
            prune_run_staging(child.name)
            continue
        if journal.get("status") != "processing":
            continue
        prune_run_staging(child.name)
        write_run_journal(
            child.name,
            {
                **journal,
                "status": "failed",
                "stage": None,
                "progress": None,
                "error_code": "interrupted",
                "error": "The app stopped while this layer set was processing.",
                "finished_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        interrupted.append(child.name)
    return interrupted


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(data_root() / "chordscope.sqlite3")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("""CREATE TABLE IF NOT EXISTS tracks (
        id TEXT PRIMARY KEY,
        original_name TEXT NOT NULL,
        stored_name TEXT NOT NULL,
        mime_type TEXT NOT NULL,
        duration REAL NOT NULL,
        bpm REAL NOT NULL,
        musical_key TEXT NOT NULL,
        analysis_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS track_timing (
        track_id TEXT PRIMARY KEY REFERENCES tracks(id) ON DELETE CASCADE,
        bpm_override REAL,
        offset_ms REAL NOT NULL DEFAULT 0
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS bookmarks (
        id TEXT PRIMARY KEY,
        track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
        start REAL NOT NULL CHECK (start >= 0),
        end REAL CHECK (end > start),
        note TEXT NOT NULL CHECK (length(trim(note)) BETWEEN 1 AND 4000)
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS bookmarks_track_start ON bookmarks(track_id, start)")
    db.execute("""CREATE TABLE IF NOT EXISTS track_names (
        track_id TEXT PRIMARY KEY REFERENCES tracks(id) ON DELETE CASCADE,
        display_name TEXT NOT NULL
    )""")
    db.commit()
    return db


def save_track(track: dict[str, Any]) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO tracks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                track["id"],
                track["original_name"],
                track["stored_name"],
                track["mime_type"],
                track["analysis"]["duration"],
                track["analysis"]["bpm"],
                track["analysis"]["musical_key"],
                json.dumps(track["analysis"]),
                datetime.now(timezone.utc).isoformat(),
            ),
        )


def list_tracks() -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute("""SELECT tracks.*, bpm_override, offset_ms, display_name FROM tracks
            LEFT JOIN track_timing ON tracks.id = track_timing.track_id
            LEFT JOIN track_names ON tracks.id = track_names.track_id
            ORDER BY created_at DESC""").fetchall()
    return [_row_to_track(row, include_analysis=False) for row in rows]


def get_track(track_id: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute(
            """SELECT tracks.*, bpm_override, offset_ms, display_name FROM tracks
            LEFT JOIN track_timing ON tracks.id = track_timing.track_id
            LEFT JOIN track_names ON tracks.id = track_names.track_id
            WHERE tracks.id = ?""",
            (track_id,),
        ).fetchone()
    return _row_to_track(row, include_analysis=True) if row else None


def save_timing(track_id: str, bpm_override: float | None, offset_ms: float) -> bool:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM tracks WHERE id = ?", (track_id,)).fetchone() is None:
            return False
        db.execute(
            """INSERT INTO track_timing (track_id, bpm_override, offset_ms) VALUES (?, ?, ?)
            ON CONFLICT(track_id) DO UPDATE SET
            bpm_override = excluded.bpm_override, offset_ms = excluded.offset_ms""",
            (track_id, bpm_override, offset_ms),
        )
    return True


def rename_track(track_id: str, display_name: str) -> bool:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM tracks WHERE id = ?", (track_id,)).fetchone() is None:
            return False
        db.execute(
            """INSERT INTO track_names (track_id, display_name) VALUES (?, ?)
            ON CONFLICT(track_id) DO UPDATE SET display_name = excluded.display_name""",
            (track_id, display_name),
        )
    return True


def save_detected_alignment(track_id: str, beat_offset: float | None) -> None:
    # Read/modify/write under one transaction; never overwrite user timing edits.
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT analysis_json FROM tracks WHERE id = ?", (track_id,)).fetchone()
        if row is None:
            return  # Song deleted while detection was running.
        analysis = json.loads(row["analysis_json"])
        analysis["beat_offset"] = beat_offset
        db.execute(
            "UPDATE tracks SET analysis_json = ? WHERE id = ?", (json.dumps(analysis), track_id)
        )


def list_bookmarks(track_id: str) -> list[dict[str, Any]] | None:
    with connect() as db:
        if db.execute("SELECT 1 FROM tracks WHERE id = ?", (track_id,)).fetchone() is None:
            return None
        rows = db.execute(
            "SELECT id, start, end, note FROM bookmarks WHERE track_id = ? ORDER BY start, id",
            (track_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_bookmark(
    track_id: str,
    start: float,
    end: float | None,
    note: str,
    bookmark_id: str | None = None,
) -> dict[str, Any] | None:
    """Validate song-relative bounds and ownership under the same write transaction."""
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        track = db.execute("SELECT duration FROM tracks WHERE id = ?", (track_id,)).fetchone()
        if track is None:
            return None
        if start > track["duration"] or (end is not None and end > track["duration"]):
            raise ValueError("Bookmark times must be within the song's duration.")
        if bookmark_id is None:
            bookmark_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO bookmarks (id, track_id, start, end, note) VALUES (?, ?, ?, ?, ?)",
                (bookmark_id, track_id, start, end, note),
            )
        else:
            updated = db.execute(
                "UPDATE bookmarks SET start = ?, end = ?, note = ? WHERE id = ? AND track_id = ?",
                (start, end, note, bookmark_id, track_id),
            )
            if updated.rowcount == 0:
                return None
    return {"id": bookmark_id, "start": start, "end": end, "note": note}


def delete_bookmark(track_id: str, bookmark_id: str) -> bool:
    with connect() as db:
        result = db.execute(
            "DELETE FROM bookmarks WHERE id = ? AND track_id = ?", (bookmark_id, track_id)
        )
    return result.rowcount > 0


def delete_track(track_id: str) -> bool:
    """Delete managed files before metadata so a failed cleanup can be retried.

    The caller must exclude concurrent separation for this track. A filesystem
    error leaves the library record in place, though some files may be removed.
    Missing files are harmless on retry. External originals/exports are untouched.
    """
    directory = stems_dir(track_id)  # Validate the ID before using it as a path.
    root = data_root().resolve()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT stored_name FROM tracks WHERE id = ?", (track_id,)).fetchone()
        if row is None:
            return False
        stored_name = row["stored_name"]
        if Path(stored_name).name != stored_name or Path(stored_name).stem != track_id:
            raise ValueError("Invalid stored audio filename")
        audio = root / "audio" / stored_name
        paths = [directory, audio]
        for job in separation_jobs_root().iterdir():
            if job.is_dir() and not job.is_symlink():
                journal = read_run_journal(job.name)
                if journal and journal.get("track_id") == track_id:
                    paths.insert(0, job)
        # Refuse symlinks escaping the data root, including parent directories.
        if any(not path.resolve().is_relative_to(root) for path in paths):
            raise ValueError("Track files must be inside the application data directory")
        for path in paths:
            if path.is_symlink():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        db.execute("DELETE FROM tracks WHERE id = ?", (track_id,))
    return True


def _row_to_track(row: sqlite3.Row, include_analysis: bool) -> dict[str, Any]:
    analysis = json.loads(row["analysis_json"])
    result = {
        "id": row["id"],
        "original_name": row["original_name"],
        "display_name": row["display_name"] or row["original_name"],
        "duration": row["duration"],
        "bpm": row["bpm_override"] if row["bpm_override"] is not None else row["bpm"],
        "detected_bpm": row["bpm"],
        "timing": {
            "bpm_override": row["bpm_override"],
            "offset_ms": row["offset_ms"] or 0.0,
            "detected_beat_offset": analysis.get("beat_offset"),
            "detection_complete": "beat_offset" in analysis,
        },
        "musical_key": row["musical_key"],
        "created_at": row["created_at"],
        "audio_url": f"/audio/{row['stored_name']}",
        "cover_url": f"/tracks/{row['id']}/cover",
    }
    if include_analysis:
        result["analysis"] = analysis
    return result
