import shutil
import subprocess
import uuid

import pytest
from fastapi.testclient import TestClient

from app.artwork import embedded_cover
from app.storage import data_root, save_track


def run_ffmpeg(*args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)],
        check=True,
        capture_output=True,
        timeout=15,
    )


@pytest.fixture()
def covered_audio(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg/FFprobe are required for artwork integration tests")
    picture = tmp_path / "cover.png"
    run_ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=64x64", "-frames:v", "1", picture)

    def create(extension):
        path = tmp_path / f"song{extension}"
        run_ffmpeg(
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=0.3",
            "-i",
            picture,
            "-map",
            "0:a",
            "-map",
            "1:v",
            "-c:v",
            "copy",
            "-disposition:v",
            "attached_pic",
            path,
        )
        return path

    return create


@pytest.mark.parametrize("extension", [".mp3", ".m4a", ".flac"])
def test_extracts_embedded_art_without_changing_audio(covered_audio, extension):
    path = covered_audio(extension)
    original = path.read_bytes()
    cover = embedded_cover(path)
    assert cover is not None
    assert cover.startswith(b"\x89PNG\r\n\x1a\n")
    # PNG IHDR width and height: the served image is bounded to 256 px.
    assert int.from_bytes(cover[16:20], "big") == 256
    assert int.from_bytes(cover[20:24], "big") == 256
    assert path.read_bytes() == original


def test_missing_corrupt_art_and_unavailable_ffmpeg_fall_back(tmp_path, monkeypatch):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is required for this fixture")
    plain = tmp_path / "plain.wav"
    run_ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=0.1", plain)
    assert embedded_cover(plain) is None
    corrupt = tmp_path / "bad.mp3"
    corrupt.write_bytes(b"not audio")
    assert embedded_cover(corrupt) is None
    monkeypatch.setattr("app.artwork.shutil.which", lambda _: None)
    assert embedded_cover(plain) is None


def test_cover_api_supports_existing_tracks_and_deletion(covered_audio, tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path / "data"))
    from app.main import app

    track_id = str(uuid.uuid4())
    source = data_root() / "audio" / f"{track_id}.mp3"
    shutil.copyfile(covered_audio(".mp3"), source)
    save_track(
        {
            "id": track_id,
            "original_name": "song.mp3",
            "stored_name": source.name,
            "mime_type": "audio/mpeg",
            "analysis": {"duration": 0.3, "bpm": 120, "musical_key": "A minor"},
        }
    )
    client = TestClient(app)
    track = client.get(f"/tracks/{track_id}").json()
    assert track["cover_url"] == f"/tracks/{track_id}/cover"
    assert client.get("/tracks").json()[0]["cover_url"] == track["cover_url"]
    response = client.get(track["cover_url"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert client.delete(f"/tracks/{track_id}").status_code == 204
    assert client.get(track["cover_url"]).status_code == 404
    assert client.get("/tracks/not-a-uuid/cover").status_code == 422


def test_cover_api_missing_art_and_extraction_timeout(tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    from app.main import app

    track_id = str(uuid.uuid4())
    source = data_root() / "audio" / f"{track_id}.wav"
    source.write_bytes(b"no artwork")
    save_track(
        {
            "id": track_id,
            "original_name": "plain.wav",
            "stored_name": source.name,
            "mime_type": "audio/wav",
            "analysis": {"duration": 1, "bpm": 0, "musical_key": "Unknown"},
        }
    )
    client = TestClient(app)
    monkeypatch.setattr("app.artwork.shutil.which", lambda name: name)

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("ffprobe", 5)

    monkeypatch.setattr("app.artwork.subprocess.run", timeout)
    assert client.get(f"/tracks/{track_id}/cover").status_code == 404
    assert client.get(f"/tracks/{uuid.uuid4()}/cover").status_code == 404
