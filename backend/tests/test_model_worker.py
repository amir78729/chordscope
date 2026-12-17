"""Fast tests for model-worker helpers; real inference is opt-in via `-m model`."""

import numpy as np
import pytest

from app.separation.assets import ASSET_BYTES, ASSET_NAME, ASSET_SHA256, MODEL_ID, verify_asset
from app.separation.model import HEADROOM, active_stems, shared_headroom_gain
from app.separation.protocol import ProtocolError, decode_event, managed_path


def test_shared_gain_prevents_quantization_clipping() -> None:
    stems = {
        "drums": np.array([1.4, -1.2], dtype=np.float32),
        "bass": np.array([0.2, -0.1], dtype=np.float32),
    }
    gain = shared_headroom_gain(stems)
    scaled = {name: samples * gain for name, samples in stems.items()}

    assert gain < 1.0
    assert max(float(np.max(np.abs(samples))) for samples in scaled.values()) <= HEADROOM + 1e-6


def test_shared_gain_is_one_when_set_already_fits() -> None:
    stems = {"drums": np.array([0.3, -0.2], dtype=np.float32)}
    assert shared_headroom_gain(stems) == 1.0


def test_shared_gain_handles_empty_and_silent_sets() -> None:
    assert shared_headroom_gain({"drums": np.zeros(0, dtype=np.float32)}) == 1.0
    assert shared_headroom_gain({"drums": np.zeros(8, dtype=np.float32)}) == 1.0


def test_unverified_or_missing_asset_is_rejected(tmp_path) -> None:
    assert verify_asset(tmp_path / "models") is None

    directory = tmp_path / "models" / MODEL_ID
    directory.mkdir(parents=True)
    (directory / ASSET_NAME).write_bytes(b"not the pinned weights")
    assert ASSET_BYTES > 0 and len(ASSET_SHA256) == 64
    assert verify_asset(tmp_path / "models") is None


def test_protocol_rejects_oversized_and_malformed_events() -> None:
    with pytest.raises(ProtocolError):
        decode_event(b'{"v":1,"event":"stage","run_id":"r","stage":"bogus"}')
    with pytest.raises(ProtocolError):
        decode_event(b"not json")
    with pytest.raises(ProtocolError):
        decode_event(b"x" * (64 * 1024 + 1))


def test_protocol_accepts_valid_event() -> None:
    event = decode_event(b'{"v":1,"event":"progress","run_id":"r","progress":0.5}')
    assert event["progress"] == 0.5


def test_managed_path_rejects_traversal(tmp_path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    assert managed_path(str(root / "job"), root) == (root / "job").resolve()
    with pytest.raises(ProtocolError):
        managed_path(str(tmp_path / "outside"), root)


def test_active_stems_keeps_only_audible_layers() -> None:
    stems = {
        "drums": np.full(100, 0.1, dtype=np.float32),
        "guitar": np.full(100, 0.04, dtype=np.float32),
        "piano": np.full(100, 0.0001, dtype=np.float32),
        "other": np.zeros(100, dtype=np.float32),
    }
    assert set(active_stems(stems)) == {"drums", "guitar"}
