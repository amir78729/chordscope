"""Isolated worker entrypoint for an explicitly installed local model."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf

from app.separation.assets import verify_asset
from app.separation.model import ACTIVE_STEM_RMS_RATIO, HEADROOM, load_model, separate
from app.separation.protocol import emit_event, is_valid_stem_id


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


def write_layers(
    source: Path,
    output: Path,
    infer: Callable[[np.ndarray], dict[str, np.ndarray]],
    progress: Callable[[float], None],
) -> tuple[list[dict[str, str]], float]:
    """Stream 30 s chunks with 1 s context; peak and RMS use bounded blocks too.

    Float WAV intermediates preserve headroom until the shared gain is known.
    Context is cropped, retaining exactly one output frame per input frame.
    """
    output.mkdir(exist_ok=True)
    writers: dict[str, sf.SoundFile] = {}
    peaks: dict[str, float] = {}
    squares: dict[str, float] = {}
    try:
        with sf.SoundFile(source) as handle:
            sr, frames = handle.samplerate, handle.frames
            if sr != 44100 or frames == 0 or frames > 1800 * sr:
                raise ValueError(
                    "Layer separation requires nonempty 44.1 kHz audio up to 30 minutes."
                )
            chunk, context = 30 * sr, sr
            for start in range(0, frames, chunk):
                end = min(start + chunk, frames)
                left, right = max(0, start - context), min(frames, end + context)
                handle.seek(left)
                block = handle.read(right - left, dtype="float32", always_2d=True)
                stereo = block[:, :2].T if block.shape[1] >= 2 else np.repeat(block.T, 2, axis=0)
                if not np.all(np.isfinite(stereo)):
                    raise ValueError("Audio contains invalid samples.")
                layers = infer(stereo)
                if not layers or (writers and layers.keys() != writers.keys()):
                    raise ValueError("The model returned inconsistent layers.")
                for name, samples in layers.items():
                    if not is_valid_stem_id(name) or samples.shape != stereo.shape:
                        raise ValueError("The model returned an invalid layer.")
                    cropped = samples[:, start - left : end - left]
                    if not np.all(np.isfinite(cropped)):
                        raise ValueError("The model returned invalid samples.")
                    if name not in writers:
                        writers[name] = sf.SoundFile(
                            output / f"{name}.float.wav",
                            mode="w",
                            samplerate=sr,
                            channels=2,
                            subtype="FLOAT",
                        )
                        peaks[name], squares[name] = 0.0, 0.0
                    writers[name].write(cropped.T)
                    peaks[name] = max(peaks[name], float(np.max(np.abs(cropped))))
                    squares[name] += float(np.sum(np.square(cropped, dtype=np.float64)))
                progress(end / frames)
    finally:
        for writer in writers.values():
            writer.close()

    loudest = max(squares.values())
    peak = max(peaks.values())
    gain = HEADROOM / peak if peak > HEADROOM else 1.0
    entries = []
    for name in writers:
        intermediate = output / f"{name}.float.wav"
        if squares[name] >= loudest * ACTIVE_STEM_RMS_RATIO**2:
            with (
                sf.SoundFile(intermediate) as reader,
                sf.SoundFile(
                    output / f"{name}.wav",
                    mode="w",
                    samplerate=sr,
                    channels=2,
                    subtype="PCM_24",
                ) as writer,
            ):
                for block in reader.blocks(blocksize=65536, dtype="float32", always_2d=True):
                    writer.write(block * gain)
            entries.append(
                {"id": name, "label": name.replace("_", " ").title(), "file": f"{name}.wav"}
            )
        intermediate.unlink()
    return entries, gain


def run(request_path: Path) -> int:
    request = json.loads(request_path.read_text())
    run_id = str(request["run_id"])
    _event(event="stage", run_id=run_id, stage="decoding", progress=None)
    source = Path(request["source"])
    asset = verify_asset(request_path.parents[2] / "models")
    if asset is None:
        raise RuntimeError("Verified model asset is missing.")
    _event(event="stage", run_id=run_id, stage="separating", progress=None)
    model = load_model(str(asset))
    output = request_path.parent / "output"
    entries, gain = write_layers(
        source,
        output,
        lambda audio: separate(audio, model),
        lambda value: _event(event="progress", run_id=run_id, stage="separating", progress=value),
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
