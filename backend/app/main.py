from __future__ import annotations

import asyncio
import logging
import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.schemas import Bookmark, BookmarkInput, TimingUpdate, TrackNameUpdate
from app.storage import (
    data_root,
    delete_bookmark,
    get_track,
    list_bookmarks,
    list_stem_sets,
    list_tracks,
    rename_track,
    save_bookmark,
    save_track,
    stem_file_path,
    track_audio_path,
)

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a"}
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_MODEL_SECONDS = 30 * 60


class AudioAnalysisError(Exception):
    """Raised when an uploaded audio file cannot be analyzed."""


def analyze_audio(path: Path) -> dict:
    """Load the analysis stack only when an audio import needs it."""

    from app.analysis.audio import AudioAnalysisError as AnalysisError
    from app.analysis.audio import analyze_audio as run_analysis

    try:
        return run_analysis(path)
    except AnalysisError as exc:
        raise AudioAnalysisError(str(exc)) from exc


def start_separation(track_id: str, method: str) -> dict | None:
    """Load separation dependencies only when a separation job is requested."""

    from app.stems import start_separation as queue_separation

    return queue_separation(track_id, method)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async def reconcile() -> None:
        def run() -> None:
            from app.stems import reconcile_on_startup

            for run_id in reconcile_on_startup():
                logger.info("Reconciled interrupted separation run %s", run_id)

        await asyncio.to_thread(run)

    reconciliation = asyncio.create_task(reconcile())
    try:
        yield
    finally:
        reconciliation.cancel()
        from app.stems import shutdown_active

        shutdown_active()


app = FastAPI(title="ChordScope API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:9441",
        "http://127.0.0.1:9441",
        "tauri://localhost",
        "http://tauri.localhost",
        "https://tauri.localhost",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)
app.mount("/audio", StaticFiles(directory=data_root() / "audio"), name="audio")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tracks")
def tracks() -> list[dict]:
    return list_tracks()


@app.get("/tracks/{track_id}")
def track_detail(track_id: str) -> dict:
    track = get_track(track_id)
    if track is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return track


@app.delete("/tracks/{track_id}", status_code=204)
def remove_track(track_id: uuid.UUID) -> Response:
    from app.stems import TrackBusyError, delete_song

    try:
        deleted = delete_song(str(track_id))
    except TrackBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (OSError, ValueError):
        logger.exception("Could not remove track %s", track_id)
        raise HTTPException(
            status_code=500,
            detail=(
                "Could not remove all song files. Some files may already be removed. "
                "The library entry was kept; try deleting again."
            ),
        ) from None
    if not deleted:
        raise HTTPException(status_code=404, detail="Track not found")
    return Response(status_code=204)


@app.put("/tracks/{track_id}/timing")
def update_timing(track_id: uuid.UUID, update: TimingUpdate) -> dict:
    from app.storage import save_timing

    if not save_timing(str(track_id), update.bpm_override, update.offset_ms):
        raise HTTPException(status_code=404, detail="Track not found")
    return track_detail(str(track_id))


@app.put("/tracks/{track_id}/name")
def update_track_name(track_id: uuid.UUID, payload: TrackNameUpdate) -> dict:
    if not rename_track(str(track_id), payload.display_name):
        raise HTTPException(status_code=404, detail="Track not found")
    return track_detail(str(track_id))


@app.get("/tracks/{track_id}/bookmarks", response_model=list[Bookmark])
def bookmarks(track_id: uuid.UUID) -> list[dict]:
    result = list_bookmarks(str(track_id))
    if result is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return result


def _save_bookmark(track_id: str, payload: BookmarkInput, bookmark_id: str | None = None) -> dict:
    try:
        result = save_bookmark(track_id, payload.start, payload.end, payload.note, bookmark_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Song or bookmark not found")
    return result


@app.post("/tracks/{track_id}/bookmarks", response_model=Bookmark, status_code=201)
def create_bookmark(track_id: uuid.UUID, payload: BookmarkInput) -> dict:
    return _save_bookmark(str(track_id), payload)


@app.put("/tracks/{track_id}/bookmarks/{bookmark_id}", response_model=Bookmark)
def update_bookmark(track_id: uuid.UUID, bookmark_id: uuid.UUID, payload: BookmarkInput) -> dict:
    return _save_bookmark(str(track_id), payload, str(bookmark_id))


@app.delete("/tracks/{track_id}/bookmarks/{bookmark_id}", status_code=204)
def remove_bookmark(track_id: uuid.UUID, bookmark_id: uuid.UUID) -> Response:
    if not delete_bookmark(str(track_id), str(bookmark_id)):
        raise HTTPException(status_code=404, detail="Bookmark not found")
    return Response(status_code=204)


@app.get("/tracks/{track_id}/timing/detection")
def alignment_state(track_id: uuid.UUID) -> dict:
    from app.timing import timing_state

    state = timing_state(str(track_id))
    if state is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return state


@app.post("/tracks/{track_id}/timing/detection", status_code=202)
def detect_alignment(track_id: uuid.UUID) -> dict:
    from app.timing import start_detection

    try:
        state = start_detection(str(track_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if state is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return state


@app.get("/tracks/{track_id}/cover")
def track_cover(track_id: uuid.UUID) -> Response:
    from app.artwork import embedded_cover

    source = track_audio_path(str(track_id))
    if source is None or not source.is_file():
        raise HTTPException(status_code=404, detail="Cover not found")
    if not source.resolve().is_relative_to((data_root() / "audio").resolve()):
        raise HTTPException(status_code=404, detail="Cover not found")
    cover = embedded_cover(source)
    if cover is None:
        raise HTTPException(status_code=404, detail="Cover not found")
    return Response(
        content=cover,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/separation-methods")
def methods() -> dict:
    from app.stems import separation_methods

    return separation_methods()


@app.get("/tracks/{track_id}/stems")
def track_stems(track_id: str, method: str = Query("dsp")) -> dict:
    from app.stems import stem_state

    if get_track(track_id) is None:
        raise HTTPException(status_code=404, detail="Track not found")
    try:
        return stem_state(track_id, method)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/tracks/{track_id}/stems", status_code=202)
def separate_track(track_id: str, method: str = Query("dsp")) -> dict:
    from app.stems import start_separation

    try:
        state = start_separation(track_id, method)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if state is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return state


@app.get("/tracks/{track_id}/stem-sets")
def track_stem_sets(track_id: str) -> dict:
    if get_track(track_id) is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return {"sets": list_stem_sets(track_id)}


@app.get("/stems/{track_id}/{stem_id}.wav")
def legacy_stem_file(track_id: str, stem_id: str, download: bool = Query(False)) -> FileResponse:
    path = stem_file_path(track_id, None, stem_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Stem not found")
    return _stem_response(path, track_id, stem_id, download)


@app.get("/stems/{track_id}/sets/{set_id}/{stem_id}.wav")
def stem_set_file(
    track_id: str, set_id: str, stem_id: str, download: bool = Query(False)
) -> FileResponse:
    path = stem_file_path(track_id, set_id, stem_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Stem not found")
    return _stem_response(path, track_id, stem_id, download)


@app.get("/stems/{track_id}/sets/{set_id}/{stem_id}/waveform")
def stem_set_waveform(track_id: str, set_id: str, stem_id: str) -> dict:
    from app.waveform import waveform_payload

    path = stem_file_path(track_id, set_id, stem_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Stem not found")
    try:
        return waveform_payload(path)
    except (OSError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail="Could not read stem waveform") from exc


_UNSAFE_FILENAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


def _stem_response(path: Path, track_id: str, stem_id: str, download: bool) -> FileResponse:
    """Serve the stored WAV as-is; downloads are lossless and never re-encoded."""

    if not download:
        return FileResponse(path, media_type="audio/wav")
    track = get_track(track_id)
    base = Path(track["original_name"]).stem if track else track_id
    clean = _UNSAFE_FILENAME.sub("_", base).strip(" .")[:80] or "track"
    from app.analysis.separation import STEM_LABELS

    label = STEM_LABELS.get(stem_id, stem_id.title())
    return FileResponse(
        path,
        media_type="audio/wav",
        filename=f"{clean} - {label}.wav",
        content_disposition_type="attachment",
    )


@app.post("/tracks")
# FastAPI requires File() as the OpenAPI request marker.
async def upload_track(file: UploadFile = File(...)) -> dict:  # noqa: B008
    original_name = Path(file.filename or "upload").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Supported formats: MP3, WAV, FLAC, M4A")

    track_id = str(uuid.uuid4())
    stored_name = f"{track_id}{extension}"
    destination = data_root() / "audio" / stored_name
    size = 0
    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="File exceeds the 500 MB limit")
                output.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="The uploaded file is empty")
        analysis = analyze_audio(destination)
        if analysis["duration"] > MAX_MODEL_SECONDS:
            raise HTTPException(status_code=422, detail="Songs must be 30 minutes or shorter.")
        record = {
            "id": track_id,
            "original_name": original_name,
            "stored_name": stored_name,
            "mime_type": file.content_type or "application/octet-stream",
            "analysis": analysis,
        }
        save_track(record)
        # The bundled DSP separator works on a clean install. The optional local
        # model remains available through the separation API when configured.
        try:
            start_separation(track_id, "dsp")
        except Exception:
            logger.exception("Could not queue layers for imported song %s", track_id)
        result = get_track(track_id)
        assert result is not None
        return result
    except HTTPException:
        destination.unlink(missing_ok=True)
        raise
    except AudioAnalysisError as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
