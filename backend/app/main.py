from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.analysis.audio import AudioAnalysisError, analyze_audio
from app.stems import start_separation, stem_state
from app.storage import data_root, get_track, list_tracks, save_track, stems_root

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a"}
MAX_UPLOAD_BYTES = 500 * 1024 * 1024

app = FastAPI(title="ChordScope API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "tauri://localhost", "http://tauri.localhost"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.mount("/audio", StaticFiles(directory=data_root() / "audio"), name="audio")
app.mount("/stems", StaticFiles(directory=stems_root()), name="stems")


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


@app.get("/tracks/{track_id}/stems")
def track_stems(track_id: str) -> dict:
    if get_track(track_id) is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return stem_state(track_id)


@app.post("/tracks/{track_id}/stems")
def separate_track(track_id: str) -> dict:
    state = start_separation(track_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return state


@app.post("/tracks")
async def upload_track(file: UploadFile = File(...)) -> dict:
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
        record = {
            "id": track_id, "original_name": original_name, "stored_name": stored_name,
            "mime_type": file.content_type or "application/octet-stream", "analysis": analysis,
        }
        save_track(record)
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
