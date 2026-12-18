import uuid

import pytest
from fastapi.testclient import TestClient

from app.storage import connect, get_track, save_track


@pytest.fixture()
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    from app.main import app

    def song():
        track_id = str(uuid.uuid4())
        save_track(
            {
                "id": track_id,
                "original_name": "song.wav",
                "stored_name": f"{track_id}.wav",
                "mime_type": "audio/wav",
                "analysis": {"duration": 120.5, "bpm": 120, "musical_key": "Unknown"},
            }
        )
        return track_id

    return TestClient(app), song


def test_point_and_range_crud_sorted_persistent_and_song_scoped(library):
    client, song = library
    target, other = song(), song()
    path = f"/tracks/{target}/bookmarks"
    assert client.get(path).json() == []
    later = client.post(
        path, json={"start": 80.125, "end": 100, "note": "  Practice this section\nSlowly  "}
    )
    assert later.status_code == 201
    section = later.json()
    assert section["note"] == "Practice this section\nSlowly"
    point = client.post(path, json={"start": 0, "end": None, "note": "Intro"}).json()
    assert point["end"] is None
    fresh = TestClient(client.app)
    assert fresh.get(path).json() == [point, section]
    assert fresh.get(f"/tracks/{other}/bookmarks").json() == []
    updated = fresh.put(
        f"{path}/{section['id']}", json={"start": 0.125, "end": None, "note": "Revised"}
    )
    assert updated.status_code == 200
    assert updated.json() == {"id": section["id"], "start": 0.125, "end": None, "note": "Revised"}
    assert fresh.delete(f"{path}/{point['id']}").status_code == 204
    assert len(fresh.get(path).json()) == 1
    assert fresh.delete(f"{path}/{point['id']}").status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"start": -1, "note": "Negative"},
        {"start": 121, "note": "Past end"},
        {"start": 0, "end": 121, "note": "Range past end"},
        {"start": 20, "end": 20, "note": "Empty range"},
        {"start": 20, "end": 10, "note": "Reversed"},
        {"start": "NaN", "note": "Invalid"},
        {"start": 0, "end": "Infinity", "note": "Invalid"},
        {"start": 0, "note": "   "},
        {"start": 0, "note": "x" * 4001},
        {"start": 0},
        {"start": 0, "note": "test", "extra": True},
    ],
)
def test_invalid_create_and_update_leave_existing_bookmark(library, body):
    client, song = library
    path = f"/tracks/{song()}/bookmarks"
    existing = client.post(path, json={"start": 10, "note": "Keep"}).json()
    assert client.post(path, json=body).status_code == 422
    assert client.put(f"{path}/{existing['id']}", json=body).status_code == 422
    assert client.get(path).json() == [existing]


def test_bookmark_ids_cannot_access_another_song_and_missing_resources(library):
    client, song = library
    target, other, missing = song(), song(), str(uuid.uuid4())
    data = {"start": 1, "note": "Private to this song"}
    bookmark = client.post(f"/tracks/{target}/bookmarks", json=data).json()
    for tid in (other, missing):
        path = f"/tracks/{tid}/bookmarks/{bookmark['id']}"
        assert client.put(path, json=data).status_code == 404
        assert client.delete(path).status_code == 404
    assert client.get(f"/tracks/{missing}/bookmarks").status_code == 404
    assert client.post(f"/tracks/{missing}/bookmarks", json=data).status_code == 404
    assert client.get("/tracks/unsafe/bookmarks").status_code == 422
    assert client.delete(f"/tracks/{target}/bookmarks/unsafe").status_code == 422
    assert client.get(f"/tracks/{target}/bookmarks").json() == [bookmark]


def test_endpoints_and_cascade_on_song_delete(library):
    client, song = library
    target, other = song(), song()
    for tid in (target, other):
        path = f"/tracks/{tid}/bookmarks"
        assert client.post(path, json={"start": 120.5, "note": "At end"}).status_code == 201
        assert (
            client.post(path, json={"start": 0, "end": 120.5, "note": "Whole song"}).status_code
            == 201
        )
    assert client.delete(f"/tracks/{target}").status_code == 204
    assert get_track(target) is None
    with connect() as db:
        assert (
            db.execute("SELECT COUNT(*) FROM bookmarks WHERE track_id = ?", (target,)).fetchone()[0]
            == 0
        )
    assert len(client.get(f"/tracks/{other}/bookmarks").json()) == 2


def test_notes_are_literal_text_and_existing_analysis_is_unchanged(library):
    client, song = library
    target = song()
    analysis = get_track(target)["analysis"]
    text = "<script>alert('hi')</script> 🎵\nO'Brien; DROP TABLE tracks;"
    response = client.post(f"/tracks/{target}/bookmarks", json={"start": 1, "note": text})
    assert response.status_code == 201
    assert response.json()["note"] == text
    assert get_track(target)["analysis"] == analysis
