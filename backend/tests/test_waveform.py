import numpy as np
import soundfile as sf

from app.waveform import waveform_payload


def test_waveform_payload_returns_normalized_peaks_and_levels(tmp_path) -> None:
    sr = 8000
    time = np.arange(sr * 2) / sr
    audio = np.concatenate(
        [np.zeros(sr, dtype=np.float32), 0.5 * np.sin(2 * np.pi * 220 * time[:sr])]
    )
    path = tmp_path / "stem.wav"
    sf.write(path, audio, sr, subtype="PCM_16")

    payload = waveform_payload(path, peaks_count=20, level_rate=10)

    assert payload["duration"] == 2.0
    assert len(payload["peaks"]) == 20
    assert len(payload["levels"]) == 20
    assert max(payload["peaks"]) == 1.0
    assert max(payload["levels"]) == 1.0
    assert max(payload["levels"][:8]) < 0.2
    assert max(payload["levels"][12:]) > 0.8
