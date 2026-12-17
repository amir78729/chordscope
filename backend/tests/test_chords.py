import numpy as np

from app.analysis.chords import CHORD_TYPES, LABELS, TEMPLATES, _smooth_labels, estimate_chords


def test_templates_cover_all_roots_and_qualities() -> None:
    assert len(LABELS) == 12 * len(CHORD_TYPES)
    assert TEMPLATES.shape == (len(LABELS), 12)
    assert np.allclose(np.linalg.norm(TEMPLATES, axis=1), 1.0)


def test_short_label_runs_are_smoothed() -> None:
    labels = np.array(["C", "C", "G", "C", "C", "C", "Am", "Am", "Am"])
    result = _smooth_labels(labels, min_frames=2)
    assert result.tolist() == ["C", "C", "C", "C", "C", "C", "Am", "Am", "Am"]


def _tone(frequencies: tuple[float, ...], seconds: float, sr: int = 22050) -> np.ndarray:
    time = np.arange(int(sr * seconds)) / sr
    return sum(0.2 * np.sin(2 * np.pi * hz * time) for hz in frequencies).astype(np.float32)


def test_chord_changes_are_detected_with_contiguous_segments() -> None:
    sr = 22050
    c_major = _tone((261.63, 329.63, 392.0), 0.7, sr)
    g_major = _tone((392.0, 493.88, 587.33), 0.7, sr)
    segments = estimate_chords(np.r_[c_major, g_major], sr)
    chords = [segment.chord for segment in segments]
    assert "C" in chords and "G" in chords
    assert segments[0].start == 0.0
    assert all(left.end == right.start for left, right in zip(segments, segments[1:], strict=False))


def test_silent_gap_stays_no_chord_between_chords() -> None:
    sr = 22050
    c_major = _tone((261.63, 329.63, 392.0), 1.0, sr)
    a_minor = _tone((220.0, 261.63, 329.63), 1.0, sr)
    audio = np.r_[c_major, np.zeros(sr * 2, dtype=np.float32), a_minor]
    segments = estimate_chords(audio, sr)
    assert segments[0].chord == "C"
    assert segments[-1].chord == "Am"
    assert any(segment.chord == "N.C." and 1.0 < segment.start < 3.0 for segment in segments)
    assert all(left.end == right.start for left, right in zip(segments, segments[1:], strict=False))


def test_bass_inversion_uses_chord_tone_evidence() -> None:
    sr = 22050
    # E2 bass under a C major triad.
    c_over_e = _tone((82.41, 164.81, 261.63, 329.63, 392.0), 1.0, sr)
    segments = estimate_chords(c_over_e, sr)
    assert segments[0].chord == "C/E"
