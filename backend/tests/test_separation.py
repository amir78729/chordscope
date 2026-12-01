import numpy as np
import pytest

from app.analysis.separation import (
    SEPARATOR_VERSION,
    StemSeparationError,
    separate_stems,
)
from app.storage import stems_dir


def _stereo_fixture(seconds: float = 2.0, sample_rate: int = 22050) -> np.ndarray:
    time = np.arange(int(sample_rate * seconds)) / sample_rate
    rng = np.random.default_rng(7)
    centre = 0.3 * np.sin(2 * np.pi * 440 * time)
    wide = 0.15 * rng.normal(size=time.size)
    return np.stack([centre + wide, centre - wide]).astype(np.float32)


def test_stereo_split_covers_the_mix() -> None:
    samples = _stereo_fixture()
    stems = separate_stems(samples, 22050)

    assert set(stems) == {"vocals", "drums", "bass", "other"}
    assert all(stem.shape == samples.shape for stem in stems.values())
    assert all(np.all(np.isfinite(stem)) for stem in stems.values())

    mixed = sum(stems.values())
    assert np.max(np.abs(mixed - samples)) < 1e-5
    assert max(float(np.max(np.abs(stem))) for stem in stems.values()) <= 0.991


def test_bass_layer_keeps_low_frequency_energy() -> None:
    sample_rate = 22050
    time = np.arange(sample_rate * 2) / sample_rate
    low = np.stack([0.5 * np.sin(2 * np.pi * 60 * time)] * 2).astype(np.float32)

    stems = separate_stems(low, sample_rate)

    bass_energy = float(np.sqrt(np.mean(stems["bass"] ** 2)))
    vocal_energy = float(np.sqrt(np.mean(stems["vocals"] ** 2)))
    assert bass_energy > vocal_energy
    assert bass_energy > 0.05


def test_mono_source_has_no_stereo_residual() -> None:
    samples = _stereo_fixture().mean(axis=0)
    stems = separate_stems(samples, 22050)

    assert set(stems) == {"vocals", "drums", "bass"}
    assert all(stem.ndim == 1 for stem in stems.values())


def test_silence_stays_silent() -> None:
    stems = separate_stems(np.zeros((2, 22050), dtype=np.float32), 22050)
    assert all(np.all(stem == 0) for stem in stems.values())


def test_empty_audio_is_rejected() -> None:
    with pytest.raises(StemSeparationError):
        separate_stems(np.zeros((2, 0), dtype=np.float32), 22050)


def test_manifest_paths_reject_traversal(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    with pytest.raises(ValueError):
        stems_dir("../../etc/passwd")


def test_separator_version_is_explicit() -> None:
    assert SEPARATOR_VERSION
