"""Background layer-separation jobs and their cached results."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Any

import soundfile as sf

from app.analysis.separation import (
    SEPARATOR_VERSION,
    STEM_LABELS,
    StemSeparationError,
    load_for_separation,
    separate_stems,
)
from app.storage import (
    get_track,
    remove_stem_files,
    save_stem_manifest,
    stem_manifest,
    stems_dir,
    track_audio_path,
)

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_jobs: dict[str, dict[str, Any]] = {}


def stem_state(track_id: str) -> dict[str, Any]:
    """Return the public separation state for a track."""

    with _lock:
        job = _jobs.get(track_id)
        processing = bool(job and job["status"] == "processing")
        progress = float(job.get("progress", 0.0)) if job else 0.0
        failure = str(job["error"]) if job and job["status"] == "failed" else None

    if processing:
        return _state("processing", progress=progress)

    manifest = stem_manifest(track_id)
    if manifest:
        return _state(
            "ready",
            progress=1.0,
            stems=list(manifest.get("stems", [])),
            separator_version=manifest.get("separator_version"),
            sample_rate=manifest.get("sample_rate"),
            created_at=manifest.get("created_at"),
        )

    if failure is not None:
        return _state("failed", error=failure)
    return _state("idle")


def start_separation(track_id: str) -> dict[str, Any] | None:
    """Start separation in a background thread. ``None`` means unknown track."""

    track = get_track(track_id)
    if track is None:
        return None

    state = stem_state(track_id)
    if state["status"] in {"processing", "ready"}:
        return state

    with _lock:
        existing = _jobs.get(track_id)
        if existing and existing["status"] == "processing":
            return _state("processing", progress=float(existing.get("progress", 0.0)))
        _jobs[track_id] = {"status": "processing", "progress": 0.01, "error": None}

    thread = threading.Thread(
        target=_run,
        args=(track_id,),
        name=f"stem-separation-{track_id[:8]}",
        daemon=True,
    )
    thread.start()
    return stem_state(track_id)


def _run(track_id: str) -> None:
    try:
        source = track_audio_path(track_id)
        if source is None or not source.is_file():
            raise StemSeparationError("The original audio file is missing.")

        audio, sample_rate = load_for_separation(source)
        _set_progress(track_id, 0.1)

        stems = separate_stems(
            audio,
            sample_rate,
            progress=lambda value: _set_progress(track_id, 0.1 + 0.75 * value),
        )

        target = stems_dir(track_id)
        remove_stem_files(track_id)
        target.mkdir(parents=True, exist_ok=True)

        entries: list[dict[str, Any]] = []
        for index, (stem_id, samples) in enumerate(stems.items()):
            filename = f"{stem_id}.wav"
            data = samples.T if samples.ndim == 2 else samples
            sf.write(target / filename, data, sample_rate, subtype="PCM_16")
            entries.append(
                {
                    "id": stem_id,
                    "label": STEM_LABELS.get(stem_id, stem_id.title()),
                    "file": filename,
                    "url": f"/stems/{track_id}/{filename}",
                }
            )
            _set_progress(track_id, 0.85 + 0.15 * (index + 1) / len(stems))

        save_stem_manifest(
            track_id,
            {
                "track_id": track_id,
                "separator_version": SEPARATOR_VERSION,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "sample_rate": sample_rate,
                "channels": int(audio.shape[0]),
                "stems": entries,
            },
        )
        with _lock:
            _jobs[track_id] = {"status": "ready", "progress": 1.0, "error": None}
    except StemSeparationError as exc:
        _fail(track_id, str(exc))
    except Exception:
        logger.exception("Layer separation failed for track %s", track_id)
        _fail(track_id, "Layer separation failed unexpectedly. See the local backend log.")


def _fail(track_id: str, message: str) -> None:
    remove_stem_files(track_id)
    with _lock:
        _jobs[track_id] = {"status": "failed", "progress": 0.0, "error": message}


def _set_progress(track_id: str, value: float) -> None:
    with _lock:
        job = _jobs.get(track_id)
        if job and job["status"] == "processing":
            job["progress"] = max(0.0, min(0.99, value))


def _state(
    status: str,
    *,
    progress: float = 0.0,
    stems: list[dict[str, Any]] | None = None,
    error: str | None = None,
    separator_version: str | None = None,
    sample_rate: int | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    return {
        "status": status,
        "progress": round(progress, 3),
        "stems": stems or [],
        "error": error,
        "separator_version": separator_version,
        "sample_rate": sample_rate,
        "created_at": created_at,
    }
