"""Background separation jobs, retained layer sets, and local worker supervision."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import soundfile as sf

from app.analysis.layer_evidence import retained_layers, score_layer_files
from app.analysis.separation import (
    SEPARATOR_VERSION,
    STEM_LABELS,
    StemSeparationError,
    load_for_separation,
    separate_stems,
)
from app.schemas import validate_method
from app.separation.assets import ASSET_NAME, MODEL_IDENTITY, asset_dir, verify_asset
from app.separation.protocol import is_valid_stem_id
from app.separation.supervision import (
    WorkerTerminated,
    run_worker,
    sanitized_env,
    terminate_all,
)
from app.storage import (
    canonical_identity,
    delete_track,
    get_track,
    list_stem_sets,
    prune_run_staging,
    read_run_journal,
    reconcile_interrupted_runs,
    separation_jobs_root,
    source_sha256,
    track_audio_path,
    write_run_journal,
    write_stem_set,
)

logger = logging.getLogger(__name__)

MAX_SEPARATION_SECONDS = 600
MAX_MODEL_SECONDS = 1800
MAX_WORKER_RSS_BYTES = 6 * 1024**3
MODEL_SEPARATOR_VERSION = "htdemucs6s-evidence-2"
MODEL_LABEL = "AI layers (local HTDemucs)"
MODEL_UNAVAILABLE = (
    "The local AI model is not installed. Install the HTDemucs worker and its verified "
    "weights to use AI layers; DSP layers remain available."
)
_lock = threading.Lock()
_asset_cache: tuple[tuple[int, int], bool] | None = None
_jobs: dict[tuple[str, str], dict[str, Any]] = {}
_active: tuple[str, str] | None = None
_stopping = False


def separation_methods() -> dict[str, Any]:
    """Report method capabilities without importing a model or downloading assets."""

    available = _candidate_available()
    return {
        "methods": [
            {
                "id": "dsp",
                "label": "DSP estimate",
                "availability": "available",
                "reason": None,
                "separator_version": SEPARATOR_VERSION,
                "sample_rate": 22050,
                "max_duration_seconds": MAX_SEPARATION_SECONDS,
                "settings": {"sample_rate": 22050},
            },
            {
                "id": "htdemucs",
                "label": MODEL_LABEL,
                "availability": "available" if available else "unavailable",
                "reason": None
                if available
                else {"code": "worker_missing", "message": MODEL_UNAVAILABLE},
                "separator_version": MODEL_SEPARATOR_VERSION,
                "sample_rate": 44100,
                "max_duration_seconds": MAX_MODEL_SECONDS,
                "settings": {"sample_rate": 44100, "device": "cpu"},
            },
        ],
        "active_run": _active_summary(),
    }


def stem_state(track_id: str, method_id: str = "dsp") -> dict[str, Any]:
    """Return selected method state without hiding retained results on failure."""

    validate_method(method_id)
    sets = [_public_set(item) for item in list_stem_sets(track_id)]
    with _lock:
        job = _jobs.get((track_id, method_id))
        if job and job["status"] in {"processing", "queued"}:
            return _state(
                job["status"],
                method_id=method_id,
                progress=job.get("progress"),
                stage=job.get("stage"),
                run_id=job["run_id"],
                available_sets=sets,
            )
        if job and job["status"] == "failed":
            return _state(
                "failed",
                method_id=method_id,
                error=job["error"],
                error_code=job.get("error_code", "worker_failed"),
                run_id=job["run_id"],
                available_sets=sets,
            )

    current_version = MODEL_SEPARATOR_VERSION if method_id == "htdemucs" else SEPARATOR_VERSION
    selected = next(
        (
            item
            for item in sets
            if item["method_id"] == method_id and item.get("separator_version") == current_version
        ),
        None,
    )
    if selected:
        return _state(
            "ready",
            method_id=method_id,
            progress=1.0,
            stems=selected["stems"],
            separator_version=selected["separator_version"],
            sample_rate=selected["sample_rate"],
            created_at=selected["created_at"],
            set_id=selected["set_id"],
            provenance_verified=selected["provenance_verified"],
            available_sets=sets,
        )
    if method_id == "htdemucs" and not _candidate_available():
        return _state(
            "unavailable",
            method_id=method_id,
            error=MODEL_UNAVAILABLE,
            error_code="worker_missing",
            available_sets=sets,
        )
    return _state("idle", method_id=method_id, available_sets=sets)


def start_separation(track_id: str, method_id: str = "dsp") -> dict[str, Any] | None:
    """Admit one global job or return a state describing an existing result."""

    try:
        validate_method(method_id)
    except ValueError:
        raise
    source = track_audio_path(track_id)
    if source is None or not source.is_file():
        return None
    current = stem_state(track_id, method_id)
    if current["status"] == "ready":
        return current
    if method_id == "htdemucs" and not _candidate_available():
        return stem_state(track_id, method_id)

    key = (track_id, method_id)
    with _lock:
        # Deletion uses this same lock; do not admit work using a stale path.
        source = track_audio_path(track_id)
        if source is None or not source.is_file():
            return None
        existing = _jobs.get(key)
        if _stopping:
            return _state("failed", method_id=method_id, error="The app is shutting down.")
        if not existing or existing["status"] not in {"processing", "queued"}:
            run_id = str(uuid.uuid4())
            _jobs.pop(key, None)  # Retries join the end of the FIFO queue.
            _jobs[key] = {
                "status": "queued",
                "run_id": run_id,
                "progress": None,
                "stage": None,
                "error": None,
            }
            _journal(track_id, method_id, run_id, status="queued")
        _start_next_locked()
    return stem_state(track_id, method_id)


def _start_next_locked() -> None:
    """Called with the admission/deletion lock; one worker owns the queue at a time."""
    global _active
    if _active is not None or _stopping:
        return
    for (track_id, method_id), job in _jobs.items():
        if job["status"] != "queued":
            continue
        _active = (track_id, method_id)
        job.update(status="processing", stage="validating")
        _journal(track_id, method_id, job["run_id"], status="processing", stage="validating")
        threading.Thread(
            target=_run,
            args=(track_id, method_id, job["run_id"]),
            name=f"stem-separation-{track_id[:8]}",
            daemon=True,
        ).start()
        return


class TrackBusyError(Exception):
    """A song cannot be removed while its separation worker owns the files."""


def delete_song(track_id: str) -> bool:
    """Serialize deletion with separation admission and discard stale job state."""
    with _lock:
        if (_active is not None and _active[0] == track_id) or any(
            key[0] == track_id and job.get("status") == "processing" for key, job in _jobs.items()
        ):
            raise TrackBusyError(
                "This song is being separated. Delete it after separation finishes."
            )
        deleted = delete_track(track_id)
        for key in [key for key in _jobs if key[0] == track_id]:
            del _jobs[key]
        return deleted


def _run(track_id: str, method_id: str, run_id: str) -> None:
    try:
        source = track_audio_path(track_id)
        if source is None or not source.is_file():
            raise StemSeparationError("The original audio file is missing.")
        if method_id == "dsp":
            _run_dsp(track_id, source, run_id)
        else:
            _run_candidate(track_id, source, run_id)
    except StemSeparationError as exc:
        _fail(track_id, method_id, str(exc), "decode_failed")
    except Exception:
        logger.exception("Layer separation failed for track %s", track_id)
        _fail(
            track_id,
            method_id,
            "Layer separation failed unexpectedly. See the local backend log.",
            "worker_failed",
        )
    finally:
        with _lock:
            global _active
            if _active == (track_id, method_id):
                _active = None
            _start_next_locked()


def _run_dsp(track_id: str, source: Path, run_id: str) -> None:
    _set_job(track_id, "dsp", stage="decoding", progress=0.05)
    before_hash = source_sha256(source)
    audio, sample_rate = load_for_separation(source)
    _set_job(track_id, "dsp", stage="separating", progress=0.15)
    stems = separate_stems(
        audio,
        sample_rate,
        progress=lambda value: _set_job(
            track_id, "dsp", stage="separating", progress=0.15 + 0.6 * value
        ),
    )
    _set_job(track_id, "dsp", stage="writing", progress=0.78)
    identity = {
        "source_sha256": before_hash,
        "method_id": "dsp",
        "separator_version": SEPARATOR_VERSION,
        "settings": {"sample_rate": sample_rate},
        "runtime_fingerprint": "dsp",
    }
    set_id = canonical_identity(identity)
    staging = separation_jobs_root() / run_id / "output"
    staging.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    for stem_id, samples in stems.items():
        filename = f"{stem_id}.wav"
        output = staging / filename
        sf.write(output, samples.T if samples.ndim == 2 else samples, sample_rate, subtype="PCM_16")
        entries.append(
            {
                "id": stem_id,
                "label": STEM_LABELS.get(stem_id, stem_id.title()),
                "file": filename,
                "url": f"/stems/{track_id}/sets/{set_id}/{filename}",
            }
        )
    if source_sha256(source) != before_hash:
        raise StemSeparationError("The source audio changed while separation was running.")
    manifest = {
        "schema_version": 2,
        "set_id": set_id,
        "track_id": track_id,
        "method_id": "dsp",
        "label": "DSP estimate",
        "source_sha256": before_hash,
        "separator_version": SEPARATOR_VERSION,
        "settings": identity["settings"],
        "runtime_fingerprint": "dsp",
        "model_identity": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sample_rate": sample_rate,
        "channels": int(audio.shape[0]),
        "frames": int(audio.shape[-1]),
        "source_duration_seconds": audio.shape[-1] / sample_rate,
        "shared_gain": 1.0,
        "stems": entries,
        "metrics": {
            "elapsed_seconds": None,
            "observed_peak_rss_bytes": None,
            "sampling_interval_ms": None,
            "output_bytes": sum(path.stat().st_size for path in staging.glob("*.wav")),
        },
    }
    _set_job(track_id, "dsp", stage="verifying", progress=0.95)
    write_stem_set(
        track_id,
        set_id,
        manifest,
        {entry["id"]: staging / entry["file"] for entry in entries},
    )
    shutil.rmtree(staging.parent, ignore_errors=True)
    with _lock:
        _jobs[(track_id, "dsp")] = {
            "status": "ready",
            "run_id": run_id,
            "progress": 1.0,
            "stage": None,
        }
    _journal(track_id, "dsp", run_id, status="ready", progress=1.0)


def _run_candidate(track_id: str, source: Path, run_id: str) -> None:
    """Run the isolated worker once installed; worker module owns model imports."""

    track = get_track(track_id)
    if track and track["duration"] > MAX_MODEL_SECONDS:
        raise StemSeparationError("Layer separation supports songs up to 30 minutes.")
    before_hash = source_sha256(source)
    python = Path(os.environ["CHORDSCOPE_MODEL_PYTHON"])
    request = separation_jobs_root() / run_id / "request.json"
    request.parent.mkdir(parents=True, exist_ok=True)
    _set_job(track_id, "htdemucs", stage="decoding", progress=0.05)
    model_source, frames = _decode_for_model(source, request.parent)
    if frames > MAX_MODEL_SECONDS * 44100:
        raise StemSeparationError("Layer separation supports songs up to 30 minutes.")
    # Raw float intermediates + PCM output + atomic publication copy, with margin.
    required_bytes = frames * 2 * 6 * (4 + 3 + 3) + 256 * 1024**2
    if shutil.disk_usage(request.parent).free < required_bytes:
        raise StemSeparationError("Not enough free disk space to generate this song's layers.")
    _set_job(track_id, "htdemucs", stage="separating", progress=None)
    request.write_text(
        json.dumps(
            {"v": 1, "run_id": run_id, "track_id": track_id, "source": str(model_source)},
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    try:
        result = run_worker(
            [str(python), "-m", "app.separation.worker", "run", "--request", str(request)],
            cwd=Path(__file__).parents[1],
            env=sanitized_env(),
            timeout_seconds=max(120.0, frames / 44100 * 10),
            max_rss_bytes=MAX_WORKER_RSS_BYTES,
            on_event=lambda event: _handle_worker_event(track_id, event),
        )
    except WorkerTerminated as exc:
        if exc.code == "out_of_memory":
            raise StemSeparationError(
                "Layer separation exceeded the memory limit for this machine."
            ) from exc
        raise StemSeparationError("Layer separation took too long and was stopped.") from exc
    if result.returncode != 0:
        raise StemSeparationError(
            "The local model worker failed. Check its setup and local assets."
        )
    if not result.completed:
        raise StemSeparationError("The local model worker did not report a completed run.")
    worker_manifest = request.parent / "output" / "manifest.json"
    if not worker_manifest.is_file() or source_sha256(source) != before_hash:
        raise StemSeparationError("The local model worker did not publish a validated result.")
    output = json.loads(worker_manifest.read_text())
    entries = []
    seen_stems: set[str] = set()
    for entry in output.get("stems", []):
        if not isinstance(entry, dict):
            raise StemSeparationError("The local model worker produced invalid layers.")
        stem_id = entry.get("id")
        if not is_valid_stem_id(stem_id) or stem_id in seen_stems:
            raise StemSeparationError("The local model worker produced invalid layers.")
        seen_stems.add(stem_id)
        filename = f"{stem_id}.wav"
        stem_path = request.parent / "output" / filename
        if not stem_path.is_file():
            raise StemSeparationError("The local model worker output is incomplete.")
        entries.append(
            {
                "id": stem_id,
                "label": STEM_LABELS.get(stem_id, stem_id.replace("_", " ").title()),
                "file": filename,
                "url": "",
                "bytes": stem_path.stat().st_size,
                "sha256": source_sha256(stem_path),
                "frames": int(sf.info(stem_path).frames),
            }
        )
    if not entries:
        raise StemSeparationError("The local model worker did not produce any layers.")
    _set_job(track_id, "htdemucs", stage="verifying", progress=0.9)
    entries = _apply_frequency_evidence(entries, request.parent / "output")
    identity = {
        "source_sha256": before_hash,
        "method_id": "htdemucs",
        "separator_version": MODEL_SEPARATOR_VERSION,
        "settings": {
            "sample_rate": 44100,
            "device": "cpu",
            "shifts": 0,
            "overlap": 0.25,
            "chunk_seconds": 30,
            "context_seconds": 1,
        },
        "runtime_fingerprint": str(python),
    }
    set_id = canonical_identity(identity)
    for entry in entries:
        entry["url"] = f"/stems/{track_id}/sets/{set_id}/{entry['file']}"
    _set_job(track_id, "htdemucs", stage="verifying", progress=0.95)
    manifest = {
        "schema_version": 2,
        "set_id": set_id,
        "track_id": track_id,
        "method_id": "htdemucs",
        "label": MODEL_LABEL,
        "source_sha256": before_hash,
        "separator_version": MODEL_SEPARATOR_VERSION,
        "settings": identity["settings"],
        "runtime_fingerprint": identity["runtime_fingerprint"],
        "model_identity": MODEL_IDENTITY,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sample_rate": 44100,
        "channels": 2,
        "frames": frames,
        "source_duration_seconds": frames / 44100,
        "shared_gain": float(output.get("shared_gain", 1.0)),
        "stems": entries,
        "metrics": {
            "elapsed_seconds": result.elapsed_seconds,
            "observed_peak_rss_bytes": result.observed_peak_rss_bytes or None,
            "sampling_interval_ms": result.sampling_interval_ms,
            "output_bytes": sum(
                (request.parent / "output" / entry["file"]).stat().st_size for entry in entries
            ),
        },
    }
    write_stem_set(
        track_id,
        set_id,
        manifest,
        {entry["id"]: request.parent / "output" / entry["file"] for entry in entries},
    )
    shutil.rmtree(request.parent, ignore_errors=True)
    with _lock:
        _jobs[(track_id, "htdemucs")] = {
            "status": "ready",
            "run_id": run_id,
            "progress": 1.0,
            "stage": None,
        }
    _journal(track_id, "htdemucs", run_id, status="ready", progress=1.0)


def _decode_for_model(source: Path, job_dir: Path) -> tuple[Path, int]:
    """Decode any readable source to 44.1 kHz stereo WAV for the worker.

    FFmpeg handles M4A/AAC and resampling; without it, only sources already at
    44.1 kHz with one or two channels can be used directly.
    """

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        target = job_dir / "model-input.wav"
        completed = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-y",
                "-v",
                "error",
                "-i",
                str(source),
                "-ar",
                "44100",
                "-ac",
                "2",
                "-t",
                str(MAX_MODEL_SECONDS + 1),
                "-c:a",
                "pcm_s16le",
                str(target),
            ],
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        if completed.returncode != 0 or not target.is_file():
            raise StemSeparationError(
                "Could not decode this audio file for local model separation."
            )
        return target, int(sf.info(target).frames)

    try:
        info = sf.info(source)
    except RuntimeError as exc:
        raise StemSeparationError(
            "Could not decode this audio file for local model separation."
        ) from exc
    if info.samplerate != 44100 or info.channels not in (1, 2):
        raise StemSeparationError(
            "This source needs FFmpeg to resample or downmix for local model separation."
        )
    return source, int(info.frames)


def _apply_frequency_evidence(entries: list[dict[str, Any]], output: Path) -> list[dict[str, Any]]:
    """Drop layers whose energy lies outside their instrument range; attach confidence."""

    try:
        evidence = score_layer_files({entry["id"]: output / entry["file"] for entry in entries})
    except Exception as exc:  # librosa surfaces different decoder errors per backend
        raise StemSeparationError("Could not analyze the frequencies of the AI layers.") from exc
    kept = set(retained_layers(evidence))
    return [{**entry, **evidence[entry["id"]]} for entry in entries if entry["id"] in kept]


def _candidate_available() -> bool:
    """The AI method needs the isolated worker interpreter and verified local weights."""

    configured = os.environ.get("CHORDSCOPE_MODEL_PYTHON")
    return bool(configured and Path(configured).expanduser().is_file()) and _asset_verified()


def _asset_verified() -> bool:
    """Hash the weights once per file version; state is polled frequently."""

    global _asset_cache
    try:
        stat = (asset_dir() / ASSET_NAME).stat()
    except OSError:
        return False
    key = (stat.st_size, stat.st_mtime_ns)
    if _asset_cache is None or _asset_cache[0] != key:
        _asset_cache = (key, verify_asset() is not None)
    return _asset_cache[1]


def _set_job(track_id: str, method_id: str, *, stage: str, progress: float | None) -> None:
    with _lock:
        job = _jobs.get((track_id, method_id))
        if job and job["status"] == "processing":
            job["stage"] = stage
            job["progress"] = None if progress is None else max(0.0, min(0.99, progress))
            run_id = job.get("run_id")
        else:
            return
    _journal(track_id, method_id, run_id, status="processing", stage=stage, progress=progress)


def _handle_worker_event(track_id: str, event: dict[str, Any]) -> None:
    stage = event.get("stage")
    if event.get("event") in {"stage", "progress"} and stage:
        _set_job(track_id, "htdemucs", stage=stage, progress=event.get("progress"))


def _journal(
    track_id: str,
    method_id: str,
    run_id: str | None,
    *,
    status: str,
    stage: str | None = None,
    progress: float | None = None,
    error: str | None = None,
    error_code: str | None = None,
) -> None:
    if not run_id:
        return
    try:
        now = datetime.now(timezone.utc).isoformat()
        write_run_journal(
            run_id,
            {
                "track_id": track_id,
                "method_id": method_id,
                "status": status,
                "stage": stage,
                "progress": progress,
                "error": error,
                "error_code": error_code,
                "started_at": now if status == "processing" and stage == "validating" else None,
                "finished_at": now if status in {"ready", "failed"} else None,
            },
        )
    except OSError:
        logger.warning("Could not write separation journal for run %s", run_id)


def _fail(track_id: str, method_id: str, message: str, error_code: str) -> None:
    with _lock:
        existing = _jobs.get((track_id, method_id), {})
        _jobs[(track_id, method_id)] = {
            "status": "failed",
            "run_id": existing.get("run_id"),
            "progress": None,
            "stage": None,
            "error": message,
            "error_code": error_code,
        }
        run_id = existing.get("run_id")
    prune_run_staging(run_id) if run_id else None
    _journal(track_id, method_id, run_id, status="failed", error=message, error_code=error_code)


def reconcile_on_startup() -> list[str]:
    """Clear staging and mark runs abandoned by a previous process."""

    global _stopping
    _stopping = False
    try:
        interrupted = reconcile_interrupted_runs()
    except OSError:
        logger.exception("Could not reconcile separation journals")
        return []
    for run_id in interrupted:
        logger.info("Marked interrupted separation run %s", run_id)
    with _lock:
        journals = sorted(
            separation_jobs_root().glob("*/state.json"), key=lambda p: p.stat().st_mtime
        )
        for path in journals:
            journal = read_run_journal(path.parent.name)
            if not journal or journal.get("status") not in {"queued", "failed", "ready"}:
                continue
            track_id, method_id = journal.get("track_id"), journal.get("method_id")
            if not track_id or method_id not in {"dsp", "htdemucs"} or not get_track(track_id):
                continue
            if journal["status"] == "ready":
                _jobs.pop((track_id, method_id), None)
                continue
            _jobs[(track_id, method_id)] = {
                "status": journal["status"],
                "run_id": path.parent.name,
                "progress": None,
                "stage": None,
                "error": journal.get("error"),
                "error_code": journal.get("error_code"),
            }
        _start_next_locked()
    return interrupted


def shutdown_active() -> None:
    """Stop supervised workers so no inference outlives the API process."""

    global _active, _stopping
    with _lock:
        _stopping = True
    terminate_all()
    with _lock:
        active = _active
        jobs = [(key, job) for key, job in _jobs.items() if job.get("status") == "processing"]
        for key, job in jobs:
            _jobs[key] = {
                "status": "failed",
                "run_id": job.get("run_id"),
                "progress": None,
                "stage": None,
                "error": "The app stopped while this layer set was processing.",
                "error_code": "interrupted",
            }
        _active = None
    for (track_id, method_id), job in jobs:
        _journal(
            track_id,
            method_id,
            job.get("run_id"),
            status="failed",
            error="The app stopped while this layer set was processing.",
            error_code="interrupted",
        )
    if active is not None:
        logger.info("Stopped active separation for %s", active)


def _active_summary() -> dict[str, str] | None:
    with _lock:
        if _active is None:
            return None
        track_id, method_id = _active
        job = _jobs.get(_active, {})
        return {"run_id": str(job.get("run_id", "")), "track_id": track_id, "method_id": method_id}


def _public_set(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "set_id": manifest["set_id"],
        "method_id": manifest["method_id"],
        "label": manifest.get("label", "DSP estimate"),
        "separator_version": manifest.get("separator_version", "unknown"),
        "created_at": manifest.get("created_at"),
        "sample_rate": manifest.get("sample_rate"),
        "channels": manifest.get("channels"),
        "frames": manifest.get("frames"),
        "provenance_verified": bool(
            manifest.get("provenance_verified", manifest.get("schema_version") == 2)
        ),
        "stems": manifest.get("stems", []),
        "metrics": manifest.get("metrics"),
    }


def _state(status: str, *, method_id: str, **values: Any) -> dict[str, Any]:
    return {
        "status": status,
        "progress": values.get("progress", 0.0 if status == "ready" else None),
        "stage": values.get("stage"),
        "stems": values.get("stems", []),
        "error": values.get("error"),
        "error_code": values.get("error_code"),
        "separator_version": values.get("separator_version"),
        "sample_rate": values.get("sample_rate"),
        "created_at": values.get("created_at"),
        "method_id": method_id,
        "run_id": values.get("run_id"),
        "set_id": values.get("set_id"),
        "provenance_verified": values.get("provenance_verified", False),
        "available_sets": values.get("available_sets", []),
        "active_run": values.get("active_run"),
    }
