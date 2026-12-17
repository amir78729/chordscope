from pathlib import Path

from app.storage import stem_file_path, stem_set_manifest, write_stem_set


def test_dynamic_model_layers_round_trip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    set_id = "a" * 64
    files = {}
    stems = []
    for stem_id in ("drums", "guitar", "piano"):
        path = tmp_path / f"{stem_id}.wav"
        path.write_bytes(b"RIFF")
        files[stem_id] = path
        stems.append({"id": stem_id, "label": stem_id.title(), "file": f"{stem_id}.wav", "url": ""})
    manifest = {
        "schema_version": 2,
        "set_id": set_id,
        "track_id": "00000000-0000-0000-0000-000000000001",
        "method_id": "htdemucs",
        "stems": stems,
    }

    write_stem_set("00000000-0000-0000-0000-000000000001", set_id, manifest, files)
    loaded = stem_set_manifest("00000000-0000-0000-0000-000000000001", set_id)

    assert loaded is not None
    assert [entry["id"] for entry in loaded["stems"]] == ["drums", "guitar", "piano"]
    assert stem_file_path("00000000-0000-0000-0000-000000000001", set_id, "piano") is not None
    assert stem_file_path("00000000-0000-0000-0000-000000000001", set_id, "../guitar") is None
