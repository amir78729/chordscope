import threading
import uuid

import librosa
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import timing
from app.analysis.audio import detect_timing
from app.storage import connect, get_track, save_track, track_audio_path


@pytest.fixture()
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(timing, "_active", None)
    monkeypatch.setattr(timing, "_errors", {})
    from app.main import app

    def song(legacy=False):
        track_id = str(uuid.uuid4())
        analysis = {"duration": 20, "bpm": 120.5, "musical_key": "C major", "chords": []}
        if not legacy:
            analysis["beat_offset"] = 0.23
        save_track(
            {
                "id": track_id,
                "original_name": "Song.wav",
                "stored_name": f"{track_id}.wav",
                "mime_type": "audio/wav",
                "analysis": analysis,
            }
        )
        return track_id

    return TestClient(app), song


def test_edits_persist_separately_and_reset_preserves_analysis(library):
    client, song = library
    target = song()
    original = get_track(target)["analysis"]
    response = client.put(
        f"/tracks/{target}/timing", json={"bpm_override": 98.25, "offset_ms": -125.5}
    )
    assert response.status_code == 200
    fresh = TestClient(client.app)
    result = fresh.get(f"/tracks/{target}").json()
    assert result["bpm"] == 98.25
    assert result["detected_bpm"] == 120.5
    assert result["timing"]["offset_ms"] == -125.5
    assert result["analysis"] == original
    assert fresh.get("/tracks").json()[0]["bpm"] == 98.25
    reset = fresh.put(f"/tracks/{target}/timing", json={"bpm_override": None, "offset_ms": 0})
    assert reset.json()["bpm"] == 120.5
    assert reset.json()["timing"]["detected_beat_offset"] == 0.23


@pytest.mark.parametrize(
    "body",
    [
        {"bpm_override": 0, "offset_ms": 0},
        {"bpm_override": -20, "offset_ms": 0},
        {"bpm_override": "NaN", "offset_ms": 0},
        {"bpm_override": 120, "offset_ms": "Infinity"},
        {"bpm_override": 120},
        {"bpm_override": 120, "offset_ms": 0, "unknown": True},
    ],
)
def test_timing_validation_keeps_previous_settings(library, body):
    client, song = library
    target = song()
    assert client.put(f"/tracks/{target}/timing", json=body).status_code == 422
    assert get_track(target)["bpm"] == 120.5


def test_missing_and_invalid_ids(library):
    client, _ = library
    missing = str(uuid.uuid4())
    assert (
        client.put(
            f"/tracks/{missing}/timing", json={"bpm_override": None, "offset_ms": 0}
        ).status_code
        == 404
    )
    assert client.get(f"/tracks/{missing}/timing/detection").status_code == 404
    assert client.post(f"/tracks/{missing}/timing/detection").status_code == 404
    assert client.get("/tracks/unsafe/timing/detection").status_code == 422


def test_detection_backfill_keeps_edits_and_is_idempotent(library, monkeypatch):
    client, song = library
    target = song(legacy=True)
    started, release = threading.Event(), threading.Event()
    track_audio_path(target).write_bytes(b"audio")

    def detect(_):
        started.set()
        assert release.wait(5)
        return {"bpm": 119, "beat_offset": 0.42}

    monkeypatch.setattr(timing, "analyze_timing", detect)
    real_thread = threading.Thread
    threads = []

    def capture_thread(*args, **kwargs):
        worker = real_thread(*args, **kwargs)
        threads.append(worker)
        return worker

    monkeypatch.setattr(timing.threading, "Thread", capture_thread)
    try:
        assert client.post(f"/tracks/{target}/timing/detection").status_code == 202
        assert started.wait(5)
        assert client.post(f"/tracks/{target}/timing/detection").json()["status"] == "processing"
        assert client.post(f"/tracks/{song(legacy=True)}/timing/detection").status_code == 409
        client.put(f"/tracks/{target}/timing", json={"bpm_override": 100, "offset_ms": 200})
    finally:
        release.set()
        for worker in threads:
            worker.join(5)
    state = client.get(f"/tracks/{target}/timing/detection").json()
    assert state["status"] == "ready"
    assert state["track"]["bpm"] == 100
    assert state["track"]["detected_bpm"] == 120.5
    assert state["track"]["timing"]["detected_beat_offset"] == 0.42
    assert state["track"]["timing"]["offset_ms"] == 200
    assert client.post(f"/tracks/{target}/timing/detection").json()["status"] == "ready"
    assert len(threads) == 1


def test_failed_detection_can_retry_and_deleted_song_is_not_recreated(library, monkeypatch):
    client, song = library
    target = song(legacy=True)
    track_audio_path(target).write_bytes(b"audio")

    def fail(_):
        raise ValueError("decode failed")

    monkeypatch.setattr(timing, "analyze_timing", fail)
    timing._detect(target)
    assert client.get(f"/tracks/{target}/timing/detection").json()["status"] == "failed"
    monkeypatch.setattr(timing, "analyze_timing", lambda _: {"beat_offset": None})
    timing._detect(target)
    assert get_track(target)["timing"]["detection_complete"]
    # Cascading removal of settings, and a late worker result cannot recreate a song.
    client.put(f"/tracks/{target}/timing", json={"bpm_override": 100, "offset_ms": 50})
    assert client.delete(f"/tracks/{target}").status_code == 204
    from app.storage import save_detected_alignment

    save_detected_alignment(target, 0.4)
    assert get_track(target) is None
    with connect() as db:
        assert db.execute("SELECT * FROM track_timing").fetchall() == []


def test_signed_offset_cors(library):
    client, _ = library
    response = client.options(
        "/tracks/id/timing",
        headers={
            "Origin": "http://localhost:9441",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200


def test_synthetic_clicks_detect_tempo_and_phase():
    sr = 22050
    audio = librosa.clicks(times=np.arange(0.25, 12, 0.5), sr=sr, length=sr * 12)
    result = detect_timing(audio, sr)
    assert abs(result["bpm"] - 120) < 3
    assert result["beat_offset"] is not None
    error = (result["beat_offset"] - 0.25 + 0.25) % 0.5 - 0.25
    assert abs(error) < 0.05


def test_silence_has_no_detected_alignment():
    assert detect_timing(np.zeros(22050), 22050) == {"bpm": 0, "beat_offset": None}
