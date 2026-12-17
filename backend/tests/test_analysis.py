import numpy as np
import soundfile as sf

from app.analysis.audio import analyze_audio
from app.analysis.chords import estimate_chords


def test_synthetic_c_major_is_detected() -> None:
    sr = 22050
    time = np.arange(sr * 3) / sr
    audio = sum(0.25 * np.sin(2 * np.pi * hz * time) for hz in (261.63, 329.63, 392.0))
    segments = estimate_chords(audio.astype(np.float32), sr)
    assert segments
    assert segments[0].chord.startswith("C")


def test_silence_is_not_forced_into_a_chord() -> None:
    segments = estimate_chords(np.zeros(22050 * 2, dtype=np.float32), 22050)
    assert segments
    assert all(segment.chord == "N.C." for segment in segments)


def test_import_analysis_skips_chord_detection(tmp_path, monkeypatch) -> None:
    from app.analysis import chords

    def unexpected(*args, **kwargs):
        raise AssertionError("Chord detection is disabled for imports")

    monkeypatch.setattr(chords, "estimate_chords", unexpected)
    sr = 22050
    time = np.arange(sr * 3) / sr
    audio = sum(0.25 * np.sin(2 * np.pi * hz * time) for hz in (261.63, 329.63, 392.0))
    path = tmp_path / "song.wav"
    sf.write(path, audio, sr)
    result = analyze_audio(path)
    assert result["duration"] == 3.0
    assert np.isfinite(result["bpm"])
    assert result["musical_key"] != "Unknown"
    assert result["chords"] == []
    assert result["progression"] == []
