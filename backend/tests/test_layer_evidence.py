import json
import uuid
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from app import stems
from app.analysis.layer_evidence import (
    EVIDENCE_SAMPLE_RATE,
    MAX_CONFIDENCE,
    layer_evidence,
    retained_layers,
    spectrum,
)
from app.storage import save_track, stem_set_manifest, track_audio_path

SR = EVIDENCE_SAMPLE_RATE


def tone(hz: float, amplitude: float = 0.3, seconds: float = 2.0) -> np.ndarray:
    time = np.arange(int(SR * seconds)) / SR
    return (amplitude * np.sin(2 * np.pi * hz * time)).astype(np.float32)


def test_in_band_layers_score_high_and_bleed_is_omitted() -> None:
    evidence = layer_evidence(
        {
            "bass": spectrum(tone(60)),
            "vocals": spectrum(tone(440)),
            # A piano output whose energy is all above the piano range is bleed.
            "piano": spectrum(tone(5400)),
        }
    )
    assert evidence["bass"]["band_fit"] > 0.95
    assert evidence["vocals"]["confidence"] > 0.8
    assert evidence["piano"]["band_fit"] < 0.35
    assert set(retained_layers(evidence)) == {"bass", "vocals"}
    assert all(0 <= values["confidence"] <= MAX_CONFIDENCE for values in evidence.values())


def test_quiet_layer_has_lower_confidence_and_silence_is_dropped() -> None:
    evidence = layer_evidence(
        {
            "vocals": spectrum(tone(440, 0.5)),
            "guitar": spectrum(tone(330, 0.005)),
            "drums": spectrum(np.zeros(SR, dtype=np.float32)),
        }
    )
    assert evidence["guitar"]["confidence"] < evidence["vocals"]["confidence"]
    assert evidence["drums"]["confidence"] == 0
    assert "drums" not in retained_layers(evidence)


def test_never_returns_empty_set_for_nonempty_input() -> None:
    evidence = layer_evidence({"bass": spectrum(tone(3000))})
    assert retained_layers(evidence) == ["bass"]
    assert retained_layers({}) == []


def test_short_and_invalid_samples_are_finite() -> None:
    samples = np.array([np.nan, 0.1, np.inf], dtype=np.float32)
    values = layer_evidence({"other": spectrum(samples)})["other"]
    assert all(np.isfinite(value) for value in values.values())


@pytest.fixture()
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(stems, "_jobs", {})
    monkeypatch.setattr(stems, "_active", None)
    monkeypatch.setattr(stems, "_asset_cache", None)
    return tmp_path


def song() -> str:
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


def test_model_job_publishes_confidence_and_omits_unsupported_layers(library, monkeypatch):
    target = song()
    source = track_audio_path(target)
    python = library / "python"
    python.write_text("")
    monkeypatch.setenv("CHORDSCOPE_MODEL_PYTHON", str(python))
    monkeypatch.setattr(stems, "_decode_for_model", lambda *args: (source, 2 * 44100))
    layers = {"bass": 60.0, "vocals": 440.0, "piano": 4800.0}

    def fake_worker(argv, **kwargs):
        output = next((library / "separation-jobs").glob("*/request.json")).parent / "output"
        output.mkdir()
        time = np.arange(2 * 44100) / 44100
        for name, hz in layers.items():
            audio = 0.3 * np.sin(2 * np.pi * hz * time)
            sf.write(output / f"{name}.wav", np.stack([audio, audio]).T, 44100, subtype="PCM_24")
        entries = [{"id": name, "label": name, "file": f"{name}.wav"} for name in layers]
        (output / "manifest.json").write_text(json.dumps({"stems": entries, "shared_gain": 1.0}))
        return SimpleNamespace(
            returncode=0,
            completed=True,
            elapsed_seconds=1.0,
            observed_peak_rss_bytes=1,
            sampling_interval_ms=50,
        )

    monkeypatch.setattr(stems, "run_worker", fake_worker)
    run_id = str(uuid.uuid4())
    stems._jobs[(target, "htdemucs")] = {"status": "processing", "run_id": run_id}
    stems._run_candidate(target, source, run_id)

    state = stems.stem_state(target, "htdemucs")
    assert state["status"] == "ready"
    published = {entry["id"]: entry for entry in state["stems"]}
    assert set(published) == {"bass", "vocals"}
    assert all(0 < entry["confidence"] <= MAX_CONFIDENCE for entry in published.values())
    manifest = stem_set_manifest(target, state["set_id"])
    assert manifest is not None and manifest["separator_version"] == stems.MODEL_SEPARATOR_VERSION


def test_ai_method_is_unavailable_without_verified_weights(library, monkeypatch):
    python = library / "python"
    python.write_text("")
    monkeypatch.setenv("CHORDSCOPE_MODEL_PYTHON", str(python))
    target = song()
    methods = {item["id"]: item for item in stems.separation_methods()["methods"]}
    assert methods["htdemucs"]["availability"] == "unavailable"
    assert methods["dsp"]["availability"] == "available"
    state = stems.start_separation(target, "htdemucs")
    assert state["status"] == "unavailable"
    assert "DSP layers remain available" in state["error"]
