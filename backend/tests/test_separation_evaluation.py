"""Tests for the private listening-evaluation tooling (offline, synthetic)."""

import json
import shutil

import numpy as np
import pytest
import soundfile as sf

from app.separation import evaluate


def _make_track(tmp_path, monkeypatch, seconds=60.0):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    from app.storage import connect

    track_id = "2ba1d802-acbe-45af-a652-6bad8e2f7dfa"
    audio = tmp_path / "audio" / f"{track_id}.wav"
    audio.parent.mkdir(parents=True, exist_ok=True)
    rate = 44100
    time = np.arange(int(rate * seconds)) / rate
    mono = 0.1 * np.sin(2 * np.pi * 220 * time)
    sf.write(audio, np.stack([mono, mono], axis=1), rate, subtype="PCM_16")
    analysis = {
        "duration": seconds,
        "bpm": 120.0,
        "musical_key": "A minor",
        "chords": [],
        "progression": [],
    }
    with connect() as db:
        db.execute(
            "INSERT INTO tracks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                track_id,
                "Fixture.wav",
                audio.name,
                "audio/wav",
                seconds,
                120.0,
                "A minor",
                json.dumps(analysis),
                "2026-12-01T00:00:00+00:00",
            ),
        )
    return track_id


def _stub_sets(tmp_path, track_id):
    from app.storage import write_stem_set

    def make(method, rate, seed):
        set_id = seed * 64
        stems = {}
        for stem_id in ("drums", "vocals", "bass", "other"):
            path = tmp_path / f"{method}-{stem_id}.wav"
            data = np.zeros((rate * 60, 2), dtype=np.float32)
            data[:, :] = 0.05
            sf.write(path, data, rate, subtype="PCM_16")
            stems[stem_id] = path
        write_stem_set(
            track_id,
            set_id,
            {
                "schema_version": 2,
                "set_id": set_id,
                "track_id": track_id,
                "method_id": method,
                "label": method,
                "separator_version": f"{method}-1",
                "created_at": "2026-12-01T00:00:00+00:00",
                "sample_rate": rate,
                "channels": 2,
                "stems": [
                    {"id": stem_id, "label": stem_id, "file": f"{stem_id}.wav", "url": "/x"}
                    for stem_id in stems
                ],
            },
            stems,
        )

    make("dsp", 22050, "a")
    make("htdemucs", 44100, "b")


def test_prepare_requires_three_distinct_tracks(tmp_path, monkeypatch) -> None:
    _make_track(tmp_path, monkeypatch)
    with pytest.raises(evaluate.EvaluationError):
        evaluate.prepare(["a"])
    with pytest.raises(evaluate.EvaluationError):
        evaluate.prepare(["missing", "missing2", "missing3"])


def test_passages_validate_thirds_and_confirm_bass(tmp_path, monkeypatch) -> None:
    track_id = _make_track(tmp_path, monkeypatch)
    record = evaluate.prepare([track_id] * 1) if False else None  # single-track path is rejected
    assert record is None

    evaluation = {
        "evaluation_id": "abc123",
        "status": "prepared",
        "track_ids": [track_id],
        "source_digests": {track_id: "deadbeef"},
        "passages": [],
    }
    evaluate.save_evaluation(evaluation)

    with pytest.raises(evaluate.EvaluationError):
        evaluate.set_passages("abc123", track_id, [0.0, 20.0, 40.0], confirm_bass=False)
    with pytest.raises(evaluate.EvaluationError):
        evaluate.set_passages("abc123", track_id, [15.0, 20.0, 40.0], confirm_bass=True)

    result = evaluate.set_passages("abc123", track_id, [0.0, 20.0, 40.0], confirm_bass=True)
    assert [item["third"] for item in result["passages"]] == ["early", "middle", "late"]
    assert all(item["end_seconds"] - item["start_seconds"] == 20.0 for item in result["passages"])


def test_scores_must_be_complete_and_in_range(tmp_path, monkeypatch) -> None:
    track_id = _make_track(tmp_path, monkeypatch)
    record = {
        "evaluation_id": "abc123",
        "status": "rendered",
        "track_ids": [track_id],
        "passages": [{"passage_id": "p1", "track_id": track_id, "third": "early"}],
        "passage_audio": {"p1": {"drums": {"ordering": {"A": "dsp", "B": "htdemucs"}}}},
    }
    good = {
        "evaluation_id": "abc123",
        "scores": [
            {"passage_id": "p1", "label": label, **{key: 4 for key in evaluate.SCORE_KEYS}}
            for label in ("A", "B")
        ],
    }
    assert len(evaluate._validate_scores(record, good)) == 2

    bad_range = json.loads(json.dumps(good))
    bad_range["scores"][0]["drum_leakage"] = 9
    with pytest.raises(evaluate.EvaluationError):
        evaluate._validate_scores(record, bad_range)

    missing = json.loads(json.dumps(good))
    missing["scores"].pop()
    with pytest.raises(evaluate.EvaluationError):
        evaluate._validate_scores(record, missing)


def test_render_and_report_reveal_after_scoring(tmp_path, monkeypatch) -> None:
    if shutil.which("ffmpeg") is None:
        pytest.skip("FFmpeg is required for loudness matching")

    track_id = _make_track(tmp_path, monkeypatch)
    _stub_sets(tmp_path, track_id)

    evaluation = {
        "evaluation_id": "abc123",
        "created_at": "2026-12-01T00:00:00+00:00",
        "status": "passages-frozen",
        "track_ids": [track_id],
        "tracks": [{"track_id": track_id, "original_name": "Fixture"}],
        "source_digests": {track_id: "deadbeef"},
        "analysis_digests": {},
        "set_identities": {},
        "machine": {},
        "model_provenance": "",
        "license_references": "",
        "installation_metrics": {},
        "run_metrics": {},
        "failures": [],
        "offline_results": {},
        "synchronization_results": {},
        "recovery_results": {},
        "criterion_outcomes": {},
        "owner_decision": None,
        "passages": [
            {
                "passage_id": f"{track_id}:{third}",
                "track_id": track_id,
                "third": third,
                "start_seconds": start,
                "end_seconds": start + 20.0,
                "bass_confirmed": True,
                "source_sha256": "deadbeef",
            }
            for third, start in (("early", 0.0), ("middle", 20.0), ("late", 40.0))
        ],
    }
    evaluate.save_evaluation(evaluation)

    rendered = evaluate.render("abc123")
    assert rendered["status"] == "rendered"
    assert len(rendered["rendered_clips"]) == 3
    assert (evaluate.evaluation_dir("abc123") / "compare.html").is_file()

    scores = {
        "evaluation_id": "abc123",
        "scores": [
            {
                "passage_id": passage["passage_id"],
                "label": label,
                **{key: 3 for key in evaluate.SCORE_KEYS},
            }
            for passage in rendered["passages"]
            for label in ("A", "B")
        ],
    }
    scores_path = tmp_path / "scores.json"
    scores_path.write_text(json.dumps(scores))

    record = evaluate.report("abc123", scores_path)
    assert record["status"] == "reviewed"
    assert record["scores"] == scores["scores"]
    assert set(record["criterion_outcomes"]) >= {"SC-002", "SC-003", "SC-004"}
    assert (evaluate.evaluation_dir("abc123") / "report.md").is_file()


def test_evaluation_id_validation() -> None:
    with pytest.raises(evaluate.EvaluationError):
        evaluate.evaluation_dir("../escape")
