import threading
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import stems
from app.storage import (
    data_root,
    get_track,
    save_track,
    stems_dir,
    track_audio_path,
    write_run_journal,
)


@pytest.fixture()
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(stems, "_jobs", {})
    monkeypatch.setattr(stems, "_active", None)
    from app.main import app

    def song() -> str:
        track_id = str(uuid.uuid4())
        save_track({
            "id": track_id,
            "original_name": "My Song.wav",
            "stored_name": f"{track_id}.wav",
            "mime_type": "audio/wav",
            "analysis": {
                "duration": 2.0, "bpm": 120.0, "musical_key": "C major",
                "chords": [], "progression": [],
            },
        })
        track_audio_path(track_id).write_bytes(b"imported audio")
        directory = stems_dir(track_id)
        directory.mkdir()
        (directory / "bass.wav").write_bytes(b"legacy stem")
        retained = directory / "sets" / ("a" * 64)
        retained.mkdir(parents=True)
        (retained / "guitar.wav").write_bytes(b"model stem")
        write_run_journal(track_id, {"track_id": track_id, "status": "ready"})
        (data_root() / "separation-jobs" / track_id / "model-input.wav").write_bytes(b"staging")
        return track_id

    return TestClient(app), song


def test_delete_removes_only_selected_song_and_is_persistent(library, tmp_path):
    client, song = library
    target, other = song(), song()
    original = tmp_path / "source.wav"
    original.write_bytes(b"external original")
    download = data_root() / "exports" / "saved.wav"
    download.write_bytes(b"download")
    source = track_audio_path(target)
    stems._jobs[(target, "dsp")] = {"status": "ready"}

    response = client.delete(f"/tracks/{target}")
    assert response.status_code == 204, response.text
    assert response.content == b""
    assert client.get(f"/tracks/{target}").status_code == 404
    assert [track["id"] for track in client.get("/tracks").json()] == [other]
    assert not source.exists()
    assert not stems_dir(target).exists()
    assert not (data_root() / "separation-jobs" / target).exists()
    assert not any(key[0] == target for key in stems._jobs)
    assert original.read_bytes() == b"external original"
    assert download.read_bytes() == b"download"
    assert track_audio_path(other).read_bytes() == b"imported audio"
    assert (stems_dir(other) / "bass.wav").read_bytes() == b"legacy stem"
    assert (data_root() / "separation-jobs" / other).exists()
    # New client and database connection still see the removal.
    assert TestClient(client.app).get(f"/tracks/{target}").status_code == 404
    assert client.delete(f"/tracks/{target}").status_code == 404
    assert client.post(f"/tracks/{target}/stems").status_code == 404


def test_missing_files_do_not_block_deletion(library):
    client, song = library
    target = song()
    track_audio_path(target).unlink()
    assert client.delete(f"/tracks/{target}").status_code == 204


@pytest.mark.parametrize("method", ["dsp", "htdemucs"])
def test_processing_song_cannot_be_deleted(library, monkeypatch, method):
    client, song = library
    target = song()
    monkeypatch.setattr(stems, "_active", (target, method))
    stems._jobs[(target, method)] = {"status": "processing"}
    response = client.delete(f"/tracks/{target}")
    assert response.status_code == 409
    assert get_track(target) is not None
    assert track_audio_path(target).is_file()
    assert stems_dir(target).is_dir()


def test_other_song_processing_does_not_block_deletion(library, monkeypatch):
    client, song = library
    target, other = song(), song()
    monkeypatch.setattr(stems, "_active", (other, "dsp"))
    assert client.delete(f"/tracks/{target}").status_code == 204
    assert get_track(other) is not None


def test_file_cleanup_failure_keeps_record_and_allows_retry(library, monkeypatch):
    client, song = library
    target = song()
    unlink = Path.unlink

    def fail_audio(path, *args, **kwargs):
        if path.name == f"{target}.wav":
            raise PermissionError("File in use")
        return unlink(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail_audio)
        response = client.delete(f"/tracks/{target}")
    assert response.status_code == 500
    assert "try deleting again" in response.json()["detail"]
    assert get_track(target) is not None
    assert track_audio_path(target).is_file()
    assert client.delete(f"/tracks/{target}").status_code == 204


def test_unsafe_id_and_audio_symlink_cannot_delete_external_file(library, tmp_path):
    client, song = library
    assert client.delete("/tracks/not-a-uuid").status_code == 422
    assert client.delete(f"/tracks/{uuid.uuid4()}").status_code == 404
    target = song()
    source = track_audio_path(target)
    outside = tmp_path / "keep.wav"
    outside.write_bytes(b"keep")
    source.unlink()
    source.symlink_to(outside)
    assert client.delete(f"/tracks/{target}").status_code == 500
    assert outside.read_bytes() == b"keep"
    assert get_track(target) is not None


def test_delete_and_separation_admission_are_serialized(library, monkeypatch):
    _, song = library
    target = song()
    entered, release = threading.Event(), threading.Event()
    original = stems.delete_track
    results = {}

    def held_delete(track_id):
        entered.set()
        assert release.wait(5)
        return original(track_id)

    monkeypatch.setattr(stems, "delete_track", held_delete)
    deletion = threading.Thread(target=lambda: results.update(deleted=stems.delete_song(target)))
    admission = threading.Thread(
        target=lambda: results.update(started=stems.start_separation(target))
    )
    deletion.start()
    try:
        assert entered.wait(5)
        admission.start()
    finally:
        release.set()
        deletion.join(5)
        if admission.ident is not None:
            admission.join(5)
    assert results == {"deleted": True, "started": None}
    assert stems._active is None


def test_delete_allowed_by_cors(library):
    client, _ = library
    response = client.options("/tracks/any", headers={
        "Origin": "http://127.0.0.1:9441",
        "Access-Control-Request-Method": "DELETE",
    })
    assert response.status_code == 200
    assert "DELETE" in response.headers["access-control-allow-methods"]
