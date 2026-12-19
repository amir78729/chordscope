import threading
import uuid

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app import stems
from app.storage import get_track, save_track, track_audio_path


@pytest.fixture()
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("CHORDSCOPE_MODEL_PYTHON", raising=False)
    monkeypatch.setattr(stems, "_jobs", {})
    monkeypatch.setattr(stems, "_active", None)
    monkeypatch.setattr(stems, "_stopping", False)
    from app.main import app

    return TestClient(app)


def song():
    track_id = str(uuid.uuid4())
    save_track(
        {
            "id": track_id,
            "original_name": "song.wav",
            "stored_name": f"{track_id}.wav",
            "mime_type": "audio/wav",
            "analysis": {"duration": 2, "bpm": 120, "musical_key": "Unknown"},
        }
    )
    track_audio_path(track_id).write_bytes(b"audio")
    return track_id


def upload(client):
    return client.post("/tracks", files={"file": ("song.wav", b"audio", "audio/wav")})


def test_import_queues_layers_without_manual_request(library, monkeypatch):
    from app import main

    monkeypatch.setattr(
        main, "analyze_audio", lambda _: {"duration": 1800, "bpm": 120, "musical_key": "Unknown"}
    )
    calls = []
    monkeypatch.setattr(main, "start_separation", lambda tid, method: calls.append((tid, method)))
    response = upload(library)
    assert response.status_code == 200
    assert calls == [(response.json()["id"], "dsp")]


def test_bundled_layers_work_without_model_and_long_import_is_rejected(library, monkeypatch):
    from app import main

    calls = []
    monkeypatch.setattr(main, "start_separation", lambda tid, method: calls.append((tid, method)))
    monkeypatch.setattr(
        main, "analyze_audio", lambda _: {"duration": 601, "bpm": 120, "musical_key": "Unknown"}
    )
    response = upload(library)
    target = response.json()["id"]
    assert get_track(target) is not None
    assert library.get(f"/tracks/{target}/stems?method=dsp").json()["status"] in {
        "idle",
        "processing",
        "ready",
    }
    assert calls == [(target, "dsp")]
    monkeypatch.setattr(main, "analyze_audio", lambda _: {"duration": 1800.1})
    response = upload(library)
    assert response.status_code == 422
    assert "30 minutes" in response.json()["detail"]
    assert len(library.get("/tracks").json()) == 1


def test_queue_runs_once_in_order_and_can_delete_waiting_song(library, monkeypatch):
    monkeypatch.setattr(stems, "_candidate_available", lambda: True)
    first, second, removed = song(), song(), song()
    entered, release, completed = threading.Event(), threading.Event(), threading.Event()
    seen = []
    workers = []
    real_thread = threading.Thread

    def capture(*args, **kwargs):
        worker = real_thread(*args, **kwargs)
        workers.append(worker)
        return worker

    monkeypatch.setattr(stems.threading, "Thread", capture)

    def run(tid, source, run_id):
        seen.append(tid)
        if tid == first:
            entered.set()
            assert release.wait(5)
        stems._fail(tid, "htdemucs", "Test failure retained for retry", "worker_failed")
        if tid == second:
            completed.set()

    monkeypatch.setattr(stems, "_run_candidate", run)
    try:
        assert stems.start_separation(first, "htdemucs")["status"] == "processing"
        assert entered.wait(5)
        assert stems.start_separation(second, "htdemucs")["status"] == "queued"
        assert stems.start_separation(second, "htdemucs")["status"] == "queued"
        assert stems.start_separation(removed, "htdemucs")["status"] == "queued"
        assert stems.delete_song(removed)
    finally:
        release.set()
        assert completed.wait(5)
        for worker in workers:
            worker.join(5)
    assert seen == [first, second]
    assert get_track(first) is not None
    assert stems.stem_state(first, "htdemucs")["status"] == "failed"


def test_waiting_jobs_survive_shutdown_and_startup(library, monkeypatch):
    from app.storage import write_run_journal

    target = song()
    run_id = str(uuid.uuid4())
    write_run_journal(run_id, {"track_id": target, "method_id": "htdemucs", "status": "queued"})
    monkeypatch.setattr(stems, "_active", ("other", "htdemucs"))
    stems.shutdown_active()
    monkeypatch.setattr(stems, "_start_next_locked", lambda: None)
    stems.reconcile_on_startup()
    assert stems._jobs[(target, "htdemucs")]["status"] == "queued"
    assert not stems._stopping


def test_streamed_layers_keep_frames_and_shared_gain_across_chunk_boundary(tmp_path):
    from app.separation.worker import write_layers

    source = tmp_path / "source.wav"
    sr = 44100
    audio = np.full((sr * 31 + 17, 2), 0.25, dtype=np.float32)
    sf.write(source, audio, sr, subtype="FLOAT")
    sizes, progress = [], []

    def infer(block):
        sizes.append(block.shape[1])
        return {"drums": block * 8, "bass": block, "piano": block * 0.0001}

    output = tmp_path / "output"
    entries, gain = write_layers(source, output, infer, progress.append)
    assert max(sizes) <= 32 * sr
    assert len(sizes) == 2
    assert progress[-1] == 1
    assert {entry["id"] for entry in entries} == {"drums", "bass"}
    assert not list(output.glob("*.float.wav"))
    for name, scale in [("drums", 8), ("bass", 1)]:
        samples, rate = sf.read(output / f"{name}.wav", dtype="float32", always_2d=True)
        assert rate == sr and samples.shape == audio.shape
        np.testing.assert_allclose(samples, audio * scale * gain, atol=2e-7)


def test_30_minute_stream_is_bounded_and_accepts_limit(tmp_path, monkeypatch):
    """Use a virtual 30-minute input to exercise every chunk without large artifacts."""
    from app.separation import worker

    sr, frames = 44100, 1800 * 44100
    sizes = []

    class VirtualFile:
        samplerate = sr

        def __init__(self, *args, **kwargs):
            self.frames = frames

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def seek(self, _):
            pass

        def read(self, count, **kwargs):
            sizes.append(count)
            return np.zeros((count, 2), dtype=np.float32)

        def write(self, _):
            pass

        def close(self):
            pass

        def blocks(self, **kwargs):
            return iter(())

    monkeypatch.setattr(worker.sf, "SoundFile", VirtualFile)
    monkeypatch.setattr(worker.Path, "unlink", lambda _: None)
    progress = []
    entries, gain = worker.write_layers(
        tmp_path / "source", tmp_path / "output", lambda block: {"drums": block}, progress.append
    )
    assert len(sizes) == 60 and max(sizes) <= 32 * sr
    assert progress[-1] == 1 and gain == 1
    assert entries[0]["id"] == "drums"


def test_cached_layers_do_not_start_another_worker(library, monkeypatch, tmp_path):
    from app.storage import write_stem_set

    target = song()
    sid = "d" * 64
    write_stem_set(
        target,
        sid,
        {
            "track_id": target,
            "set_id": sid,
            "method_id": "htdemucs",
            "separator_version": stems.MODEL_SEPARATOR_VERSION,
            "stems": [{"id": "drums", "file": "drums.wav", "url": "/drums.wav"}],
        },
        {"drums": track_audio_path(target)},
    )

    def unexpected(*args, **kwargs):
        raise AssertionError("Cached layers must not run again")

    monkeypatch.setattr(stems.threading, "Thread", unexpected)
    assert stems.start_separation(target, "htdemucs")["status"] == "ready"
    assert stems._active is None


def test_model_resource_checks_precede_inference(library, monkeypatch, tmp_path):
    from types import SimpleNamespace

    from app.analysis.separation import StemSeparationError

    target = song()
    monkeypatch.setenv("CHORDSCOPE_MODEL_PYTHON", "/unused/python")
    source = track_audio_path(target)
    monkeypatch.setattr(stems, "_decode_for_model", lambda *args: (source, 1801 * 44100))
    with pytest.raises(StemSeparationError, match="30 minutes"):
        stems._run_candidate(target, source, str(uuid.uuid4()))
    monkeypatch.setattr(stems, "_decode_for_model", lambda *args: (source, 1800 * 44100))
    monkeypatch.setattr(stems.shutil, "disk_usage", lambda _: SimpleNamespace(free=0))
    with pytest.raises(StemSeparationError, match="disk space"):
        stems._run_candidate(target, source, str(uuid.uuid4()))
