import numpy as np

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
