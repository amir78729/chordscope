from __future__ import annotations

import json
import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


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


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(data_root() / "chordscope.sqlite3")
    db.row_factory = sqlite3.Row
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
        rows = db.execute("SELECT * FROM tracks ORDER BY created_at DESC").fetchall()
    return [_row_to_track(row, include_analysis=False) for row in rows]


def get_track(track_id: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM tracks WHERE id = ?", (track_id,)).fetchone()
    return _row_to_track(row, include_analysis=True) if row else None


def _row_to_track(row: sqlite3.Row, include_analysis: bool) -> dict[str, Any]:
    result = {
        "id": row["id"],
        "original_name": row["original_name"],
        "duration": row["duration"],
        "bpm": row["bpm"],
        "musical_key": row["musical_key"],
        "created_at": row["created_at"],
        "audio_url": f"/audio/{row['stored_name']}",
    }
    if include_analysis:
        result["analysis"] = json.loads(row["analysis_json"])
    return result
