"""Pure local HTDemucs array inference; optional packages import only at runtime."""

from __future__ import annotations

import numpy as np

HEADROOM = 0.99


def shared_headroom_gain(stems: dict[str, np.ndarray]) -> float:
    """Return one gain for the whole set so no stem clips after quantization."""

    peak = max(
        float(np.max(np.abs(samples))) if samples.size else 0.0 for samples in stems.values()
    )
    return HEADROOM / peak if peak > HEADROOM else 1.0


def load_model(asset_path: str):
    from demucs.hf import load_safetensors_model

    return load_safetensors_model(asset_path).eval()


def separate(audio: np.ndarray, model) -> dict[str, np.ndarray]:
    import torch
    from demucs.apply import apply_model

    if audio.ndim != 2 or audio.shape[0] != 2:
        raise ValueError("Model inference expects stereo audio")
    if not np.any(audio):
        return {name: np.zeros_like(audio) for name in model.sources}
    mean = float(audio.mean())
    std = float(audio.std())
    normalized = (audio - mean) / std if std > 1e-8 else audio - mean
    tensor = torch.from_numpy(normalized.astype(np.float32))[None]
    with torch.inference_mode():
        output = apply_model(model, tensor, shifts=0, split=True, overlap=0.25, device="cpu")
    result = output[0].cpu().numpy() * (std if std > 1e-8 else 1.0) + mean
    return {name: result[index] for index, name in enumerate(model.sources)}


ACTIVE_STEM_RMS_RATIO = 0.01


def active_stems(stems: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Keep only model layers with audible content for this track."""
    if not stems:
        return {}
    levels = {
        name: float(np.sqrt(np.mean(np.square(samples, dtype=np.float64)))) if samples.size else 0.0
        for name, samples in stems.items()
    }
    loudest = max(levels.values())
    if loudest <= 0:
        return stems
    return {
        name: samples
        for name, samples in stems.items()
        if levels[name] >= loudest * ACTIVE_STEM_RMS_RATIO
    }
