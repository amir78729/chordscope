"""Frequency evidence for model-separated instrument layers.

The local model proposes layers; this module checks each one against the
frequency range where that instrument normally carries its energy and against
its loudness relative to the other layers. The resulting confidence is a
heuristic in ``[0, 0.95]``, not a calibrated probability.
"""

from __future__ import annotations

from pathlib import Path

import librosa
import numpy as np

EVIDENCE_SAMPLE_RATE = 11025
N_FFT = 2048
HOP_LENGTH = 2048
# Layers quieter than this relative to the loudest layer get zero presence.
PRESENCE_FLOOR_DB = -40.0
# Below this in-band energy fraction, a layer is mostly bleed from other parts.
MIN_BAND_FIT = 0.35
MAX_CONFIDENCE = 0.95

# Expected energy range per HTDemucs source, in Hz. Drums and "other" are
# broadband, so their confidence rests mainly on presence.
INSTRUMENT_BANDS: dict[str, tuple[float, float]] = {
    "bass": (30.0, 300.0),
    "vocals": (150.0, 5000.0),
    "guitar": (80.0, 5000.0),
    "piano": (27.0, 4200.0),
    "drums": (30.0, EVIDENCE_SAMPLE_RATE / 2),
    "other": (30.0, EVIDENCE_SAMPLE_RATE / 2),
}


def spectrum(samples: np.ndarray) -> tuple[np.ndarray, float]:
    """Return the summed power spectrum and RMS level of a mono signal."""

    signal = np.nan_to_num(np.asarray(samples, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    rms = float(np.sqrt(np.mean(np.square(signal, dtype=np.float64)))) if signal.size else 0.0
    if signal.size < N_FFT:
        signal = np.pad(signal, (0, N_FFT - signal.size))
    stft = librosa.stft(signal, n_fft=N_FFT, hop_length=HOP_LENGTH)
    return np.sum(np.abs(stft) ** 2, axis=1), rms


def band_fit(power: np.ndarray, stem_id: str, sample_rate: int = EVIDENCE_SAMPLE_RATE) -> float:
    """Fraction of a layer's spectral energy inside its instrument's expected band."""

    total = float(power.sum())
    if total <= 0 or not np.isfinite(total):
        return 0.0
    frequencies = librosa.fft_frequencies(sr=sample_rate, n_fft=N_FFT)
    low, high = INSTRUMENT_BANDS.get(stem_id, (30.0, sample_rate / 2))
    in_band = float(power[(frequencies >= low) & (frequencies <= high)].sum())
    return max(0.0, min(1.0, in_band / total))


def presence(rms: float, loudest_rms: float) -> float:
    """Map loudness relative to the loudest layer to ``[0, 1]`` (0 dB → 1, floor → 0)."""

    if rms <= 0 or loudest_rms <= 0:
        return 0.0
    relative_db = 20.0 * np.log10(rms / loudest_rms)
    return float(np.clip(1.0 - relative_db / PRESENCE_FLOOR_DB, 0.0, 1.0))


def layer_evidence(
    measurements: dict[str, tuple[np.ndarray, float]], sample_rate: int = EVIDENCE_SAMPLE_RATE
) -> dict[str, dict[str, float]]:
    """Combine per-layer spectra and levels into presence, band fit, and confidence."""

    loudest = max((rms for _, rms in measurements.values()), default=0.0)
    result: dict[str, dict[str, float]] = {}
    for stem_id, (power, rms) in measurements.items():
        fit = band_fit(power, stem_id, sample_rate)
        level = presence(rms, loudest)
        result[stem_id] = {
            "presence": round(level, 3),
            "band_fit": round(fit, 3),
            "confidence": round(min(MAX_CONFIDENCE, level * fit), 2),
        }
    return result


def retained_layers(evidence: dict[str, dict[str, float]]) -> list[str]:
    """Keep layers with in-band evidence; never return an empty set for a nonempty input."""

    kept = [
        stem_id
        for stem_id, values in evidence.items()
        if values["band_fit"] >= MIN_BAND_FIT and values["presence"] > 0
    ]
    if kept or not evidence:
        return kept
    return [max(evidence, key=lambda stem_id: evidence[stem_id]["confidence"])]


def score_layer_files(files: dict[str, Path]) -> dict[str, dict[str, float]]:
    """Score layer WAVs one at a time at a reduced mono rate to bound memory."""

    measurements = {
        stem_id: spectrum(librosa.load(path, sr=EVIDENCE_SAMPLE_RATE, mono=True)[0])
        for stem_id, path in files.items()
    }
    return layer_evidence(measurements)
