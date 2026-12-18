"""One background alignment backfill at a time for songs imported before beat anchors."""

from __future__ import annotations

import logging
import threading

from app.analysis.audio import analyze_timing
from app.storage import get_track, save_detected_alignment, track_audio_path

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_active: str | None = None
_errors: dict[str, str] = {}


def timing_state(track_id: str) -> dict | None:
    track = get_track(track_id)
    if track is None:
        return None
    with _lock:
        status = (
            "ready"
            if track["timing"]["detection_complete"]
            else (
                "processing" if _active == track_id else "failed" if track_id in _errors else "idle"
            )
        )
        return {"status": status, "error": _errors.get(track_id), "track": track}


def start_detection(track_id: str) -> dict | None:
    global _active
    track = get_track(track_id)
    if track is None:
        return None
    with _lock:
        # A previous attempt may have completed between the read and admission.
        track = get_track(track_id)
        if track is None:
            return None
        if not track["timing"]["detection_complete"] and _active != track_id:
            if _active is not None:
                raise RuntimeError("Another song is detecting beat alignment. Try again shortly.")
            _active = track_id
            _errors.pop(track_id, None)
            threading.Thread(target=_detect, args=(track_id,), daemon=True).start()
    return timing_state(track_id)


def _detect(track_id: str) -> None:
    global _active
    try:
        source = track_audio_path(track_id)
        if source is None:
            return
        result = analyze_timing(source)
        save_detected_alignment(track_id, result["beat_offset"])
        with _lock:
            _errors.pop(track_id, None)
    except Exception:
        logger.exception("Beat alignment failed for %s", track_id)
        with _lock:
            _errors[track_id] = "Could not detect beat alignment. You can retry."
    finally:
        with _lock:
            _active = None
