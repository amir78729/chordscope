import uuid

import pytest
from fastapi.testclient import TestClient

from app.storage import connect, get_track, save_track, track_audio_path


@pytest.fixture()
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    from app.main import app

    target = str(uuid.uuid4())
    save_track(
        {
            "id": target,
            "original_name": "Original.wav",
            "stored_name": f"{target}.wav",
            "mime_type": "audio/wav",
            "analysis": {"duration": 2, "bpm": 120, "musical_key": "Unknown"},
        }
    )
    track_audio_path(target).write_bytes(b"audio")
    return TestClient(app), target


def test_rename_is_saved_separately_and_cascades_on_delete(library):
    client, target = library
    path = track_audio_path(target)
    original = get_track(target)
    assert original["display_name"] == "Original.wav"
    response = client.put(f"/tracks/{target}/name", json={"display_name": "  My Song 🎵  "})
    assert response.status_code == 200
    assert response.json()["display_name"] == "My Song 🎵"
    fresh = TestClient(client.app)
    assert fresh.get(f"/tracks/{target}").json()["display_name"] == "My Song 🎵"
    assert fresh.get("/tracks").json()[0]["display_name"] == "My Song 🎵"
    assert get_track(target)["original_name"] == "Original.wav"
    assert get_track(target)["analysis"] == original["analysis"]
    assert track_audio_path(target) == path and path.read_bytes() == b"audio"
    assert client.delete(f"/tracks/{target}").status_code == 204
    with connect() as db:
        assert db.execute("SELECT * FROM track_names").fetchall() == []


@pytest.mark.parametrize("name", ["", "   ", "x" * 256, "hello\nworld", "bad\x00name", 123])
def test_invalid_name_does_not_change_track(library, name):
    client, target = library
    assert client.put(f"/tracks/{target}/name", json={"display_name": name}).status_code == 422
    assert get_track(target)["display_name"] == "Original.wav"


def test_missing_invalid_id_and_unexpected_fields(library):
    client, target = library
    assert (
        client.put(f"/tracks/{uuid.uuid4()}/name", json={"display_name": "Name"}).status_code == 404
    )
    assert client.put("/tracks/unsafe/name", json={"display_name": "Name"}).status_code == 422
    assert (
        client.put(
            f"/tracks/{target}/name", json={"display_name": "Name", "stored_name": "bad"}
        ).status_code
        == 422
    )
