import time
from urllib.parse import unquote

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("CHORDSCOPE_MODEL_PYTHON", raising=False)
    from app.main import app

    return TestClient(app)


def _write_song(path, seconds: float = 2.0) -> None:
    sample_rate = 22050
    time_axis = np.arange(int(sample_rate * seconds)) / sample_rate
    rng = np.random.default_rng(3)
    centre = 0.3 * np.sin(2 * np.pi * 220 * time_axis)
    wide = 0.1 * rng.normal(size=time_axis.size)
    audio = np.stack([centre + wide, centre - wide]).T.astype(np.float32)
    sf.write(path, audio, sample_rate, subtype="PCM_16")


def _upload(client: TestClient, path) -> dict:
    with path.open("rb") as handle:
        response = client.post("/tracks", files={"file": (path.name, handle, "audio/wav")})
    assert response.status_code == 200, response.text
    return response.json()


def _wait_for_completion(client: TestClient, track_id: str, seconds: float = 60.0) -> dict:
    deadline = time.monotonic() + seconds
    state = client.get(f"/tracks/{track_id}/stems").json()
    while state["status"] in {"queued", "processing"} and time.monotonic() < deadline:
        time.sleep(0.1)
        state = client.get(f"/tracks/{track_id}/stems").json()
    return state


def test_separation_reports_progress_and_caches_stems(client, tmp_path) -> None:
    song = tmp_path / "song.wav"
    _write_song(song)
    track = _upload(client, song)

    initial = client.get(f"/tracks/{track['id']}/stems").json()
    assert initial["status"] in {"queued", "processing", "ready"}

    started = client.post(f"/tracks/{track['id']}/stems").json()
    assert started["status"] in {"queued", "processing", "ready"}

    state = _wait_for_completion(client, track["id"])
    assert state["status"] == "ready", state
    assert state["progress"] == 1.0
    assert {stem["id"] for stem in state["stems"]} == {"vocals", "drums", "bass", "other"}
    assert state["separator_version"]
    assert state["sample_rate"] == 22050

    stem_dir = tmp_path / "stems" / track["id"] / "sets" / state["set_id"]
    for stem in state["stems"]:
        stored = stem_dir / stem["file"]
        assert stored.is_file()
        assert stored.stat().st_size > 0
        assert stem["url"] == f"/stems/{track['id']}/sets/{state['set_id']}/{stem['file']}"

    cached = client.get(f"/tracks/{track['id']}/stems").json()
    assert cached["status"] == "ready"
    assert cached["stems"] == state["stems"]


def test_layer_download_is_lossless_attachment(client, tmp_path) -> None:
    song = tmp_path / "My Song.wav"
    _write_song(song)
    track = _upload(client, song)
    client.post(f"/tracks/{track['id']}/stems")
    state = _wait_for_completion(client, track["id"])
    assert state["status"] == "ready"

    for stem in state["stems"]:
        streamed = client.get(stem["url"])
        assert streamed.status_code == 200
        assert "content-disposition" not in streamed.headers
        assert streamed.headers["content-type"].startswith("audio/wav")

        downloaded = client.get(f"{stem['url']}?download=1")
        assert downloaded.status_code == 200
        assert downloaded.headers["content-type"].startswith("audio/wav")
        disposition = unquote(downloaded.headers["content-disposition"])
        assert disposition.startswith("attachment")
        assert f"My Song - {stem['label']}.wav" in disposition
        # The byte-identical WAV is served, not a transcoded copy.
        assert downloaded.content == streamed.content


def test_ready_manifest_survives_job_state_reset(client, tmp_path) -> None:
    song = tmp_path / "song.wav"
    _write_song(song)
    track = _upload(client, song)
    client.post(f"/tracks/{track['id']}/stems")
    assert _wait_for_completion(client, track["id"])["status"] == "ready"

    from app import stems as stems_module

    stems_module._jobs.clear()
    restored = client.get(f"/tracks/{track['id']}/stems").json()
    assert restored["status"] == "ready"
    assert len(restored["stems"]) == 4


def test_unknown_track_returns_404(client) -> None:
    assert client.get("/tracks/missing/stems").status_code == 404
    assert client.post("/tracks/missing/stems").status_code == 404
