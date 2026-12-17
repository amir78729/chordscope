"""Deterministic, model-free layer separation.

The goal is an approximate four-layer split that is useful for listening and
practice, not studio-grade stem extraction:

* ``drums``  - percussive component from harmonic/percussive separation (HPSS).
* ``bass``   - low-passed harmonic component.
* ``vocals`` - center-panned harmonic content above the bass register.
* ``other``  - the residual, which carries wide/ambient harmonic content.

The stems are constructed so that, after a single shared gain, they sum back to
the decoded mix. That keeps the layer view honest: unmuting every layer cannot
invent or drop material beyond HPSS filtering artifacts.

Stereo extraction relies on the mid/side representation, so mono sources only
produce drums, bass, and vocals. This module never performs I/O beyond decoding
the source; file writing belongs to the service layer.
"""

from __future__ import annotations

from collections.abc import Callable

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

STEM_SAMPLE_RATE = 22050
MAX_SEPARATION_SECONDS = 600.0
SEPARATOR_VERSION = "dsp-hpss-center-1"

BASS_CUTOFF_HZ = 180.0
VOCAL_HIGHPASS_HZ = 120.0
HPSS_KERNEL_SIZE = 31
HPSS_MARGIN = 1.0

STEM_LABELS: dict[str, str] = {
    "vocals": "Vocals",
    "drums": "Drums",
    "bass": "Bass",
    "other": "Other",
    "guitar": "Guitar",
    "piano": "Piano",
}

ProgressCallback = Callable[[float], None]


class StemSeparationError(Exception):
    """Raised when a track cannot be decoded or separated."""


def load_for_separation(path) -> tuple[np.ndarray, int]:
    """Decode a file to float32 audio shaped ``(channels, samples)``."""

    try:
        audio, sample_rate = librosa.load(path, sr=STEM_SAMPLE_RATE, mono=False)
    except Exception as exc:  # librosa surfaces different decoder errors per backend
        raise StemSeparationError(
            "Could not decode this audio file for layer separation. Check that FFmpeg "
            "is installed and the file is valid."
        ) from exc

    if audio.size == 0:
        raise StemSeparationError("The audio file is empty.")

    if audio.ndim == 1:
        audio = audio[np.newaxis, :]
    if audio.shape[0] > 2:
        audio = audio[:2]

    duration = audio.shape[-1] / sample_rate
    if duration > MAX_SEPARATION_SECONDS:
        raise StemSeparationError(
            f"Layer separation supports tracks up to {int(MAX_SEPARATION_SECONDS // 60)} "
            "minutes. This file is longer."
        )

    audio = np.ascontiguousarray(audio, dtype=np.float32)
    if not np.all(np.isfinite(audio)):
        raise StemSeparationError("The audio contains invalid samples and cannot be separated.")
    return audio, int(sample_rate)


def separate_stems(
    audio: np.ndarray,
    sample_rate: int,
    progress: ProgressCallback | None = None,
) -> dict[str, np.ndarray]:
    """Separate ``audio`` into estimated layers.

    ``audio`` may be shaped ``(samples,)`` or ``(channels, samples)``. Returned
    arrays follow the same channel layout and all have the same length.
    """

    mono = audio.ndim == 1
    channels = audio[np.newaxis, :] if mono else np.asarray(audio)
    if channels.ndim != 2 or channels.shape[0] not in (1, 2):
        raise StemSeparationError("Layer separation expects one or two audio channels.")
    if channels.shape[1] == 0:
        raise StemSeparationError("The audio file is empty.")

    stereo = channels.shape[0] == 2
    _report(progress, 0.05)

    if stereo:
        left = channels[0]
        right = channels[1]
        mid = 0.5 * (left + right)
        side = 0.5 * (left - right)
        harmonic_mid = _harmonic(mid)
        _report(progress, 0.45)
        harmonic_side = _harmonic(side)
        _report(progress, 0.65)
        harmonic_l = harmonic_mid + harmonic_side
        harmonic_r = harmonic_mid - harmonic_side
        harmonic = np.stack([harmonic_l, harmonic_r])
    else:
        harmonic = np.stack([_harmonic(channels[0])])
        _report(progress, 0.65)

    # Percussive energy is everything HPSS did not classify as harmonic. Using
    # the time-domain residual keeps drums + harmonic exactly equal to the mix.
    drums = channels - harmonic

    bass = np.stack([_lowpass(channel, sample_rate) for channel in harmonic])
    _report(progress, 0.75)

    harmonic_mid = np.mean(harmonic, axis=0)
    bass_mid = np.mean(bass, axis=0)
    vocal_center = _highpass(harmonic_mid - bass_mid, sample_rate)
    vocals = np.stack([vocal_center] * harmonic.shape[0])
    _report(progress, 0.85)

    stems: dict[str, np.ndarray] = {"vocals": vocals, "drums": drums, "bass": bass}
    if stereo:
        # Residual after removing drums, bass, and the centered vocal estimate.
        stems["other"] = harmonic - bass - vocals

    stems = _scale_to_headroom(stems)
    _report(progress, 0.95)

    if mono:
        stems = {name: value[0] for name, value in stems.items()}
    return stems


def _harmonic(signal: np.ndarray) -> np.ndarray:
    if not np.any(signal):
        return np.zeros_like(signal, dtype=np.float32)
    harmonic, _ = librosa.effects.hpss(
        signal,
        kernel_size=HPSS_KERNEL_SIZE,
        margin=(HPSS_MARGIN, HPSS_MARGIN),
    )
    return np.asarray(harmonic, dtype=np.float32)


def _lowpass(signal: np.ndarray, sample_rate: int) -> np.ndarray:
    return _filter(signal, sample_rate, BASS_CUTOFF_HZ, "lowpass")


def _highpass(signal: np.ndarray, sample_rate: int) -> np.ndarray:
    return _filter(signal, sample_rate, VOCAL_HIGHPASS_HZ, "highpass")


def _filter(signal: np.ndarray, sample_rate: int, cutoff_hz: float, kind: str) -> np.ndarray:
    if signal.size < 32:
        return signal.astype(np.float32, copy=True)
    sos = butter(4, cutoff_hz / (sample_rate / 2), btype=kind, output="sos")
    padlen = min(1024, signal.size - 1)
    filtered = sosfiltfilt(sos, signal.astype(np.float64), padlen=padlen)
    return filtered.astype(np.float32)


def _scale_to_headroom(stems: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    peak = max(float(np.max(np.abs(stem))) if stem.size else 0.0 for stem in stems.values())
    gain = 0.99 / peak if peak > 0.99 else 1.0
    return {
        name: np.ascontiguousarray(stem * gain, dtype=np.float32) for name, stem in stems.items()
    }


def _report(progress: ProgressCallback | None, value: float) -> None:
    if progress is not None:
        progress(max(0.0, min(1.0, value)))
