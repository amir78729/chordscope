import numpy as np

from app.analysis.chords import CHORD_TYPES, LABELS, TEMPLATES, _smooth_labels


def test_templates_cover_all_roots_and_qualities() -> None:
    assert len(LABELS) == 12 * len(CHORD_TYPES)
    assert TEMPLATES.shape == (len(LABELS), 12)
    assert np.allclose(np.linalg.norm(TEMPLATES, axis=1), 1.0)


def test_short_label_runs_are_smoothed() -> None:
    labels = np.array(["C", "C", "G", "C", "C", "C", "Am", "Am", "Am"])
    result = _smooth_labels(labels, min_frames=2)
    assert result.tolist() == ["C", "C", "C", "C", "C", "C", "Am", "Am", "Am"]
