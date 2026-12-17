"""Chroma-template chord estimation. Results are hypotheses, not guaranteed transcriptions."""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import butter, sosfiltfilt

PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# Semitone intervals relative to the chord root. More complex templates are penalized
# during ranking so a noisy frame does not prefer a 13th chord over a simpler triad.
CHORD_TYPES: dict[str, tuple[tuple[int, ...], float]] = {
    # (semitone intervals from root, ranking penalty)
    "": ((0, 4, 7), 0.0),
    "m": ((0, 3, 7), 0.0),
    "dim": ((0, 3, 6), 0.06),
    "aug": ((0, 4, 8), 0.08),
    "sus2": ((0, 2, 7), 0.16),
    "sus4": ((0, 5, 7), 0.16),
    "6": ((0, 4, 7, 9), 0.10),
    "m6": ((0, 3, 7, 9), 0.10),
    "7": ((0, 4, 7, 10), 0.055),
    "maj7": ((0, 4, 7, 11), 0.05),
    "m7": ((0, 3, 7, 10), 0.05),
    "mMaj7": ((0, 3, 7, 11), 0.14),
    "m7b5": ((0, 3, 6, 10), 0.10),
    "dim7": ((0, 3, 6, 9), 0.12),
    "7sus4": ((0, 5, 7, 10), 0.18),
    "add9": ((0, 2, 4, 7), 0.20),
    "9": ((0, 2, 4, 7, 10), 0.20),
    "maj9": ((0, 2, 4, 7, 11), 0.20),
    "m9": ((0, 2, 3, 7, 10), 0.20),
    "11": ((0, 2, 4, 5, 7, 10), 0.26),
    "13": ((0, 2, 4, 7, 9, 10), 0.26),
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
    """Replace very short chord runs with a neighboring run, preserving N.C."""
    result = labels.copy()
    if len(result) < 3:
        return result
    changed = True
    while changed:
        changed = False
        starts = np.r_[0, np.flatnonzero(result[1:] != result[:-1]) + 1]
        ends = np.r_[starts[1:], len(result)]
        for idx, (start, end) in enumerate(zip(starts, ends, strict=True)):
            if end - start >= min_frames or result[start] == "N.C.":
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


def _normalize_columns(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=0, keepdims=True)
    return np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 1e-8)


def _viterbi_path(scores: np.ndarray, switch_penalty: float) -> np.ndarray:
    """Choose a stable label path with a one-time cost for chord changes."""
    state_count, frame_count = scores.shape
    if frame_count == 0:
        return np.zeros(0, dtype=np.int32)
    totals = scores[:, 0].astype(np.float64).copy()
    back = np.empty((state_count, frame_count), dtype=np.int32)
    back[:, 0] = np.arange(state_count)
    indices = np.arange(state_count)
    for frame in range(1, frame_count):
        best_previous = int(np.argmax(totals))
        switch_value = totals[best_previous] - switch_penalty
        stay_value = totals
        choose_switch = switch_value > stay_value
        totals = scores[:, frame] + np.where(choose_switch, switch_value, stay_value)
        back[:, frame] = np.where(choose_switch, best_previous, indices)
    path = np.empty(frame_count, dtype=np.int32)
    path[-1] = int(np.argmax(totals))
    for frame in range(frame_count - 1, 0, -1):
        path[frame - 1] = back[path[frame], frame]
    return path


def _label_root_and_suffix(label: str) -> tuple[int, str]:
    if label[:2] in PITCH_NAMES:
        return PITCH_NAMES.index(label[:2]), label[2:]
    return PITCH_NAMES.index(label[0]), label[1:]


def _extract_chroma(
    y: np.ndarray, sr: int, hop_length: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    harmonic, _ = librosa.effects.hpss(y)
    chroma = librosa.feature.chroma_cqt(y=harmonic, sr=sr, hop_length=hop_length, norm=2)
    chroma = np.maximum(chroma - 0.15 * np.median(chroma, axis=0, keepdims=True), 0.0)
    chroma = _normalize_columns(chroma)
    chroma = median_filter(chroma, size=(1, 3), mode="nearest")
    chroma = _normalize_columns(chroma)

    filter_order = butter(4, 180, btype="lowpass", fs=sr, output="sos")
    bass = sosfiltfilt(filter_order, harmonic) if len(harmonic) > 16 else harmonic
    n_fft = min(4096, max(512, 1 << int(np.floor(np.log2(max(len(bass), 512))))))
    bass_chroma = librosa.feature.chroma_stft(y=bass, sr=sr, hop_length=hop_length, n_fft=n_fft)
    bass_chroma = bass_chroma / (np.max(bass_chroma, axis=0, keepdims=True) + 1e-8)
    bass_chroma = median_filter(bass_chroma, size=(1, 3), mode="nearest")

    frame_count = min(chroma.shape[1], bass_chroma.shape[1])
    frame_length = min(n_fft, max(512, len(y)))
    full_rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0][
        :frame_count
    ]
    bass_rms = librosa.feature.rms(y=bass, frame_length=frame_length, hop_length=hop_length)[0][
        :frame_count
    ]
    bass_present = bass_rms > np.maximum(1e-4, 0.02 * full_rms)
    bass_chroma = bass_chroma[:, :frame_count]
    bass_chroma[:, ~bass_present] = 0.0
    return chroma[:, :frame_count], bass_chroma, full_rms


def estimate_chords(y: np.ndarray, sr: int, hop_length: int = 2048) -> list[ChordSegment]:
    """Estimate chord labels over time using harmonic chroma and bass evidence."""
    if len(y) == 0:
        return [ChordSegment(start=0.0, end=0.0, chord="N.C.", confidence=0.0)]
    chroma, bass_chroma, frame_rms = _extract_chroma(y, sr, hop_length)
    frame_count = chroma.shape[1]
    if frame_count == 0:
        return [ChordSegment(start=0.0, end=round(len(y) / sr, 3), chord="N.C.", confidence=0.0)]

    scores = TEMPLATES @ chroma - COMPLEXITY_PENALTIES[:, None]
    root_indices = np.repeat(np.arange(12), len(CHORD_TYPES))
    scores = scores + 0.08 * bass_chroma[root_indices, :]
    silent = frame_rms < max(1e-4, 0.015 * np.percentile(frame_rms, 95))

    no_chord_score = np.full(frame_count, 0.34, dtype=np.float32)
    combined_scores = np.vstack([scores, no_chord_score[None, :]])
    combined_scores[:, silent] = -1e6
    combined_scores[-1, silent] = 0.0
    path = _viterbi_path(combined_scores, switch_penalty=0.30)
    all_labels = np.concatenate(
        [np.asarray(LABELS, dtype=object), np.asarray(["N.C."], dtype=object)]
    )
    labels = all_labels[path].copy()
    labels[silent] = "N.C."

    seconds_per_frame = hop_length / sr
    duration = len(y) / sr
    starts = np.r_[0, np.flatnonzero(labels[1:] != labels[:-1]) + 1]
    ends = np.r_[starts[1:], len(labels)]
    segments: list[ChordSegment] = []
    for start, end in zip(starts, ends, strict=True):
        start_time = min(round(start * seconds_per_frame, 3), round(duration, 3))
        end_time = min(round(end * seconds_per_frame, 3), round(duration, 3))
        if end_time <= start_time:
            end_time = start_time
        label = str(labels[start])
        if label == "N.C.":
            segments.append(
                ChordSegment(start=start_time, end=end_time, chord=label, confidence=0.0)
            )
            continue
        root_pc, suffix = _label_root_and_suffix(label)
        bass_slice = np.mean(bass_chroma[:, start:end], axis=1)
        bass_pc = int(np.argmax(bass_slice))
        confidence = float(np.mean(np.max(scores[:, start:end], axis=0)))
        intervals = CHORD_TYPES.get(suffix, ((0,), 0.0))[0]
        chord_pcs = {(root_pc + interval) % 12 for interval in intervals}
        bass_is_clear = (
            bass_slice[bass_pc] - np.partition(bass_slice, -2)[-2] > 0.25
            and np.mean(np.any(bass_chroma[:, start:end] > 0, axis=0)) > 0.5
        )
        if bass_is_clear and bass_pc != root_pc and bass_pc in chord_pcs:
            label = f"{label}/{PITCH_NAMES[bass_pc]}"
            confidence *= 0.92
        segments.append(
            ChordSegment(
                start=start_time,
                end=end_time,
                chord=label,
                confidence=round(float(np.clip(confidence, 0.0, 1.0)), 3),
            )
        )
    return segments
