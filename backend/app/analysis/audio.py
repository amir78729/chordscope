from __future__ import annotations

from pathlib import Path

import librosa
import numpy as np


class AudioAnalysisError(Exception):
    pass


def detect_timing(y: np.ndarray, sr: int) -> dict:
    """Estimate a constant tempo and an anchor beat in seconds, without HTTP/storage."""
    if y.size == 0 or float(np.sqrt(np.mean(np.square(y)))) < 1e-5:
        return {"bpm": 0.0, "beat_offset": None}
    hop_length = 512
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop_length)
    bpm = float(np.asarray(tempo).reshape(-1)[0]) if np.size(tempo) else 0.0
    anchor = (
        float(librosa.frames_to_time(beats[0], sr=sr, hop_length=hop_length))
        if len(beats)
        else None
    )
    return {"bpm": round(bpm, 1), "beat_offset": anchor}


def analyze_timing(path: Path) -> dict:
    try:
        y, sr = librosa.load(path, sr=22050, mono=True)
    except Exception as exc:
        raise AudioAnalysisError("Could not decode audio for beat alignment.") from exc
    return detect_timing(y, sr)


def analyze_audio(path: Path) -> dict:
    try:
        y, sr = librosa.load(path, sr=22050, mono=True)
    except Exception as exc:  # librosa raises different decoder errors by format/backend
        raise AudioAnalysisError(
            "Could not decode this audio file. "
            "Check that FFmpeg is installed and the file is valid."
        ) from exc
    if y.size == 0:
        raise AudioAnalysisError("The uploaded audio file is empty.")

    duration = float(librosa.get_duration(y=y, sr=sr))
    rms = float(np.sqrt(np.mean(np.square(y))))
    if rms < 1e-5:
        return {
            "duration": round(duration, 3),
            "bpm": 0.0,
            "beat_offset": None,
            "musical_key": "Unknown",
            "chords": [],
            "progression": [],
        }
    timing = detect_timing(y, sr)
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    profile = np.mean(chroma, axis=1)
    major_profile = np.array(
        [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
    )
    minor_profile = np.array(
        [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
    )
    key_scores: list[tuple[float, str]] = []
    names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    for root in range(12):
        key_scores.append(
            (
                float(np.corrcoef(profile, np.roll(major_profile, root))[0, 1]),
                f"{names[root]} major",
            )
        )
        key_scores.append(
            (
                float(np.corrcoef(profile, np.roll(minor_profile, root))[0, 1]),
                f"{names[root]} minor",
            )
        )
    key = max(key_scores, key=lambda item: item[0])[1]
    return {
        "duration": round(duration, 3),
        **timing,
        "musical_key": key,
        # Retain empty fields for compatibility with existing analysis readers.
        "chords": [],
        "progression": [],
    }
