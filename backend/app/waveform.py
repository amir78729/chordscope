"""Lightweight waveform peaks and loudness envelope for stored WAV layers."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

WAVEFORM_PEAKS = 480
LEVEL_RATE_HZ = 20.0


def waveform_payload(
    path: Path,
    *,
    peaks_count: int = WAVEFORM_PEAKS,
    level_rate: float = LEVEL_RATE_HZ,
) -> dict[str, Any]:
    info = sf.info(path)
    duration = info.frames / info.samplerate if info.samplerate else 0.0
    peaks = np.zeros(peaks_count, dtype=np.float32)
    level_count = max(1, int(math.ceil(duration * level_rate)))
    squared = np.zeros(level_count, dtype=np.float64)
    counts = np.zeros(level_count, dtype=np.float64)

    with sf.SoundFile(path) as handle:
        while True:
            block = handle.read(65536, dtype="float32", always_2d=True)
            if block.size == 0:
                break
            mono = block.mean(axis=1)
            start = handle.tell() - len(mono)
            times = (start + np.arange(len(mono), dtype=np.float64)) / info.samplerate
            if duration > 0:
                peak_bins = np.minimum(
                    (times / duration * peaks_count).astype(np.int64), peaks_count - 1
                )
                np.maximum.at(peaks, peak_bins, np.abs(mono))
            level_bins = np.minimum((times * level_rate).astype(np.int64), level_count - 1)
            squared += np.bincount(
                level_bins,
                weights=np.square(mono, dtype=np.float64),
                minlength=level_count,
            )
            counts += np.bincount(level_bins, minlength=level_count)

    peak_max = float(peaks.max()) or 1.0
    levels = np.sqrt(np.divide(squared, counts, out=np.zeros_like(squared), where=counts > 0))
    level_max = float(levels.max()) or 1.0
    return {
        "duration": round(duration, 3),
        "peaks": np.round(peaks / peak_max, 3).tolist(),
        "levels": np.round(levels / level_max, 3).tolist(),
        "level_rate": level_rate,
    }
