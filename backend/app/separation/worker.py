"""Isolated worker entrypoint for an explicitly installed local model."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import soundfile as sf

from app.separation.assets import verify_asset
from app.separation.model import active_stems, separate, shared_headroom_gain
from app.separation.protocol import emit_event


def _event(**values: object) -> None:
    print(emit_event({"v": 1, **values}), flush=True)


def probe(data_root: Path) -> int:
    asset = verify_asset(data_root / "models")
    if asset is None:
        _event(
            event="error",
            run_id="probe",
            code="model_missing",
            message="Verified model asset is missing.",
        )
        return 1
    _event(event="complete", run_id="probe", manifest=str(asset))
    return 0


def run(request_path: Path) -> int:
    request = json.loads(request_path.read_text())
    run_id = str(request["run_id"])
    _event(event="stage", run_id=run_id, stage="decoding", progress=None)
    source = Path(request["source"])
    audio, sample_rate = sf.read(source, always_2d=True, dtype="float32")
    if sample_rate != 44100:
        raise RuntimeError("Worker inputs must be decoded at 44100 Hz by the service adapter.")
    stereo = audio[:, :2].T if audio.shape[1] >= 2 else np.repeat(audio.T, 2, axis=0)
    asset = verify_asset(request_path.parents[2] / "models")
    if asset is None:
        raise RuntimeError("Verified model asset is missing.")
    _event(event="stage", run_id=run_id, stage="separating", progress=None)
    stems = separate(stereo, str(asset))
    gain = shared_headroom_gain(stems)
    if gain != 1.0:
        stems = {name: samples * gain for name, samples in stems.items()}
    stems = active_stems(stems)
    output = request_path.parent / "output"
    output.mkdir(exist_ok=True)
    entries = []
    for stem_id, samples in stems.items():
        filename = f"{stem_id}.wav"
        sf.write(output / filename, samples.T, 44100, subtype="PCM_24")
        entries.append(
            {
                "id": stem_id,
                "label": stem_id.replace("_", " ").title(),
                "file": filename,
            }
        )
    (output / "manifest.json").write_text(
        json.dumps({"stems": entries, "shared_gain": gain, "sample_rate": 44100})
    )
    _event(event="complete", run_id=run_id, manifest="output/manifest.json")
    return 0


def main() -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["probe", "run"])
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--request", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "probe" and args.data_root:
            code = probe(args.data_root)
        elif args.request:
            code = run(args.request)
        else:
            raise RuntimeError("The worker command requires its input path.")
    except Exception as exc:
        _event(event="error", run_id="unknown", code="worker_failed", message=str(exc)[:500])
        code = 1
    raise SystemExit(code)


if __name__ == "__main__":
    main()
