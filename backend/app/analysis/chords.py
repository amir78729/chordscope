"""Chroma-template chord estimation. Results are hypotheses, not guaranteed transcriptions."""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# Semitone intervals relative to the chord root. More complex templates are penalized
# during ranking so a noisy frame does not prefer a 13th chord over a simpler triad.
CHORD_TYPES: dict[str, tuple[tuple[int, ...], float]] = {
    "": ((0, 4, 7), 0.00),
    "m": ((0, 3, 7), 0.00),
    "dim": ((0, 3, 6), 0.03),
    "aug": ((0, 4, 8), 0.03),
    "sus2": ((0, 2, 7), 0.02),
    "sus4": ((0, 5, 7), 0.02),
    "6": ((0, 4, 7, 9), 0.045),
    "m6": ((0, 3, 7, 9), 0.045),
    "7": ((0, 4, 7, 10), 0.035),
    "maj7": ((0, 4, 7, 11), 0.035),
    "m7": ((0, 3, 7, 10), 0.035),
    "mMaj7": ((0, 3, 7, 11), 0.05),
    "m7b5": ((0, 3, 6, 10), 0.045),
    "dim7": ((0, 3, 6, 9), 0.045),
    "7sus4": ((0, 5, 7, 10), 0.05),
    "add9": ((0, 2, 4, 7), 0.05),
    "9": ((0, 2, 4, 7, 10), 0.07),
    "maj9": ((0, 2, 4, 7, 11), 0.07),
    "m9": ((0, 2, 3, 7, 10), 0.07),
    "11": ((0, 2, 4, 5, 7, 10), 0.10),
    "13": ((0, 2, 4, 7, 9, 10), 0.11),
}


@dataclass(frozen=True)
class ChordSegment:
    start: float
    end: float
    chord: str
    confidence: float


def _template(intervals: tuple[int, ...]) -> np.ndarray:
    values = np.zeros(12, dtype=np.float32)
    values[list(intervals)] = 1.0
    return values / np.linalg.norm(values)


def _build_templates() -> tuple[list[str], np.ndarray, np.ndarray]:
    labels: list[str] = []
    templates: list[np.ndarray] = []
    penalties: list[float] = []
    for root, root_name in enumerate(PITCH_NAMES):
        for suffix, (intervals, penalty) in CHORD_TYPES.items():
            labels.append(f"{root_name}{suffix}")
            templates.append(np.roll(_template(intervals), root))
            penalties.append(penalty)
    return labels, np.stack(templates), np.asarray(penalties, dtype=np.float32)


LABELS, TEMPLATES, COMPLEXITY_PENALTIES = _build_templates()


def _smooth_labels(labels: np.ndarray, min_frames: int = 3) -> np.ndarray:
    """Replace very short runs with the stronger neighboring run."""
    result = labels.copy()
    if len(result) < 3:
        return result
    changed = True
    while changed:
        changed = False
        starts = np.r_[0, np.flatnonzero(result[1:] != result[:-1]) + 1]
        ends = np.r_[starts[1:], len(result)]
        for idx, (start, end) in enumerate(zip(starts, ends, strict=True)):
            if end - start >= min_frames:
                continue
            if idx > 0:
                replacement = result[starts[idx - 1]]
            elif idx + 1 < len(starts):
                replacement = result[starts[idx + 1]]
            else:
                continue
            result[start:end] = replacement
            changed = True
            break
    return result


def estimate_chords(y: np.ndarray, sr: int, hop_length: int = 4096) -> list[ChordSegment]:
    """Estimate chord labels over time using CQT chroma and bass pitch-class evidence."""
    if y.size == 0:
        return []
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop_length)
    chroma = chroma / (np.linalg.norm(chroma, axis=0, keepdims=True) + 1e-8)

    # A separate low-frequency view helps distinguish root position from inversions.
    harmonic, _ = librosa.effects.hpss(y)
    lowpass = butter(4, 180, btype="lowpass", fs=sr, output="sos")
    bass = sosfiltfilt(lowpass, harmonic) if len(harmonic) > 64 else harmonic
    bass_chroma = librosa.feature.chroma_stft(y=bass, sr=sr, hop_length=hop_length)
    bass_chroma = bass_chroma / (np.max(bass_chroma, axis=0, keepdims=True) + 1e-8)

    frame_count = min(chroma.shape[1], bass_chroma.shape[1])
    chroma = chroma[:, :frame_count]
    bass_chroma = bass_chroma[:, :frame_count]
    scores = TEMPLATES @ chroma
    scores -= COMPLEXITY_PENALTIES[:, None]
    best = np.argmax(scores, axis=0)
    labels = np.asarray(LABELS, dtype=object)[best]
    frame_rms = librosa.feature.rms(y=y, frame_length=4096, hop_length=hop_length)[0][:frame_count]
    strongest = np.max(scores, axis=0)
    labels[(frame_rms < 1e-4) | (strongest < 0.30)] = "N.C."
    labels = _smooth_labels(labels, min_frames=3)

    seconds_per_frame = hop_length / sr
    segments: list[ChordSegment] = []
    starts = np.r_[0, np.flatnonzero(labels[1:] != labels[:-1]) + 1]
    ends = np.r_[starts[1:], len(labels)]
    for start, end in zip(starts, ends, strict=True):
        if (end - start) * seconds_per_frame < 0.45:
            continue
        label = str(labels[start])
        # Keep root parsing reliable for labels such as Cmaj7 and F#m7.
        if label == "N.C.":
            segments.append(ChordSegment(start=round(start * seconds_per_frame, 3), end=round(end * seconds_per_frame, 3), chord=label, confidence=0.0))
            continue
        root_pc = PITCH_NAMES.index(label[:2]) if label[:2] in PITCH_NAMES else PITCH_NAMES.index(label[0])
        bass_slice = np.mean(bass_chroma[:, start:end], axis=1)
        bass_pc = int(np.argmax(bass_slice))
        confidence = float(np.mean(np.max(scores[:, start:end], axis=0)))
        if bass_slice[bass_pc] > 0.18 and bass_pc != root_pc:
            bass_name = PITCH_NAMES[bass_pc]
            label = f"{label}/{bass_name}"
            confidence *= 0.92
        segments.append(
            ChordSegment(
                start=round(start * seconds_per_frame, 3),
                end=round(end * seconds_per_frame, 3),
                chord=label,
                confidence=round(float(np.clip(confidence, 0.0, 1.0)), 3),
            )
        )
    return segments
