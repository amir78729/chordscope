"""Private listening evaluation for the separation prototype.

Commands:
    prepare   snapshot tracks and analysis, create an evaluation draft
    passages  freeze nine 20-second passages (one per song third)
    render    build anonymous, loudness-matched A/B clips and a local page
    report    validate saved scores, reveal identities, compute outcomes
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from app.storage import (
    evaluations_root,
    get_track,
    list_stem_sets,
    source_sha256,
    track_audio_path,
)

CLIP_SECONDS = 20.0
PASSAGE_THIRDS = ("early", "middle", "late")
TARGET_RATE = 44100
MAX_PAIR_LU = 0.5
TRUE_PEAK_CEILING_DB = -1.0
REQUIRED_TRACKS = 3
REQUIRED_PASSAGES = 9


class EvaluationError(Exception):
    """Raised for an invalid evaluation request or record."""


# ---------------------------------------------------------------- persistence


def evaluation_dir(evaluation_id: str) -> Path:
    if not evaluation_id or len(evaluation_id) > 64:
        raise EvaluationError("Invalid evaluation id")
    if not all(ch.isalnum() or ch == "-" for ch in evaluation_id):
        raise EvaluationError("Invalid evaluation id")
    return evaluations_root() / evaluation_id


def load_evaluation(evaluation_id: str) -> dict[str, Any]:
    path = evaluation_dir(evaluation_id) / "evaluation.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvaluationError(f"Evaluation {evaluation_id} not found") from exc


def save_evaluation(record: dict[str, Any]) -> None:
    directory = evaluation_dir(record["evaluation_id"])
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "evaluation.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2), encoding="utf-8")
    temporary.replace(target)


def _analysis_digest(track: dict[str, Any]) -> str:
    payload = json.dumps(track.get("analysis"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def _machine() -> dict[str, Any]:
    try:
        import psutil

        memory = psutil.virtual_memory().total
        cores = psutil.cpu_count(logical=True)
    except Exception:  # psutil is optional for this command
        memory = None
        cores = None
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": cores,
        "ram_bytes": memory,
    }


# ------------------------------------------------------------------- prepare


def prepare(track_ids: list[str]) -> dict[str, Any]:
    if len(track_ids) != REQUIRED_TRACKS or len(set(track_ids)) != REQUIRED_TRACKS:
        raise EvaluationError(f"Provide exactly {REQUIRED_TRACKS} distinct track ids")

    tracks = []
    for track_id in track_ids:
        track = get_track(track_id)
        if track is None:
            raise EvaluationError(f"Unknown track {track_id}")
        source = track_audio_path(track_id)
        if source is None or not source.is_file():
            raise EvaluationError(f"Missing audio for track {track_id}")
        tracks.append(
            {
                "track_id": track_id,
                "original_name": track["original_name"],
                "source_sha256": source_sha256(source),
                "analysis_digest": _analysis_digest(track),
                "analysis_snapshot": "recorded",
            }
        )

    evaluation_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        + "-"
        + hashlib.sha256("".join(track_ids).encode()).hexdigest()[:8]
    )
    record = {
        "evaluation_id": evaluation_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "prepared",
        "track_ids": track_ids,
        "tracks": tracks,
        "source_digests": {item["track_id"]: item["source_sha256"] for item in tracks},
        "analysis_digests": {item["track_id"]: item["analysis_digest"] for item in tracks},
        "set_identities": {},
        "machine": _machine(),
        "model_provenance": "htdemucs_6s-5c90dfd2 (local safetensors)",
        "license_references": "Demucs code MIT; upstream states weights license is unclear",
        "installation_metrics": {},
        "run_metrics": {},
        "failures": [],
        "passages": [],
        "offline_results": {},
        "synchronization_results": {},
        "recovery_results": {},
        "criterion_outcomes": {},
        "owner_decision": None,
    }
    save_evaluation(record)
    return record


# ------------------------------------------------------------------ passages


def set_passages(
    evaluation_id: str,
    track_id: str,
    starts: list[float],
    *,
    confirm_bass: bool,
) -> dict[str, Any]:
    if not confirm_bass:
        raise EvaluationError("Passage selection requires --confirm-bass")
    if len(starts) != 3:
        raise EvaluationError("Provide one start per song third")
    record = load_evaluation(evaluation_id)
    if record["status"] not in {"prepared", "scored-pending"} and record["passages"]:
        raise EvaluationError("Passages are already frozen for this evaluation")
    if track_id not in record["track_ids"]:
        raise EvaluationError("Track is not part of this evaluation")

    track = get_track(track_id)
    if track is None:
        raise EvaluationError(f"Unknown track {track_id}")
    duration = float(track["duration"])
    third_length = duration / 3.0

    for index, start in enumerate(starts):
        third_start = index * third_length
        third_end = (index + 1) * third_length
        if start < third_start or start + CLIP_SECONDS > third_end:
            raise EvaluationError(
                f"Passage {PASSAGE_THIRDS[index]} must start inside "
                f"{third_start:.1f}-{third_end - CLIP_SECONDS:.1f} s"
            )
        if abs(start - round(start, 3)) > 1e-9:
            raise EvaluationError("Passage starts must have at most millisecond precision")
        record["passages"].append(
            {
                "passage_id": f"{track_id}:{PASSAGE_THIRDS[index]}",
                "track_id": track_id,
                "third": PASSAGE_THIRDS[index],
                "start_seconds": float(start),
                "end_seconds": float(start + CLIP_SECONDS),
                "bass_confirmed": True,
                "source_sha256": record["source_digests"][track_id],
            }
        )

    if len(record["passages"]) == REQUIRED_PASSAGES:
        record["status"] = "passages-frozen"
        record["passages_frozen_at"] = datetime.now(timezone.utc).isoformat()
    save_evaluation(record)
    return record


def _require_full_passages(record: dict[str, Any]) -> None:
    expected = 3 * len(record["track_ids"])
    if len(record["passages"]) != expected:
        raise EvaluationError(
            f"Expected {expected} passages (three per track); found {len(record['passages'])}"
        )
    for track_id in record["track_ids"]:
        count = sum(1 for item in record["passages"] if item["track_id"] == track_id)
        if count != 3:
            raise EvaluationError(f"Track {track_id} must have exactly three passages")


# -------------------------------------------------------------------- render


_LOUDNESS_RE = re.compile(r"I:\s+(-?\d+(?:\.\d+)?)\s+LUFS")
_PEAK_RE = re.compile(r"Peak:\s+(-?\d+(?:\.\d+)?)\s+dBFS")


def measure_loudness(path: Path) -> tuple[float, float]:
    """Return (integrated LUFS, true peak dBFS) using FFmpeg's ebur128 filter."""

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise EvaluationError("FFmpeg is required to measure loudness")
    completed = subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    output = completed.stderr
    integrated = _LOUDNESS_RE.findall(output)
    peaks = _PEAK_RE.findall(output)
    if not integrated or not peaks:
        raise EvaluationError(f"Could not measure loudness for {path.name}")
    return float(integrated[-1]), float(peaks[-1])


def _load_clip(path: Path, start: float, seconds: float) -> np.ndarray:
    try:
        info = sf.info(path)
    except RuntimeError as exc:
        raise EvaluationError(f"Could not read {path}") from exc
    data, rate = sf.read(
        path,
        start=int(round(start * info.samplerate)),
        frames=int(round(seconds * info.samplerate)),
        dtype="float32",
        always_2d=True,
    )
    if rate != TARGET_RATE:
        raise EvaluationError("Expected 44.1 kHz audio for evaluation clips")
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    return data[:, :2]


def _write_clip(path: Path, data: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, data, TARGET_RATE, subtype="PCM_24")


def _method_set(track_id: str, method_id: str) -> dict[str, Any] | None:
    for item in list_stem_sets(track_id):
        verified = bool(item.get("provenance_verified", item.get("schema_version") == 2))
        if item.get("method_id") == method_id and verified:
            return item
    return None


def _source_for_method(track_id: str, method_id: str, stem_id: str) -> Path:
    from app.storage import stem_file_path

    path = stem_file_path(track_id, _method_set(track_id, method_id)["set_id"], stem_id)  # type: ignore[index]
    if path is None:
        raise EvaluationError(f"Missing {stem_id} for {method_id} on {track_id}")
    return path


def _resample(data: np.ndarray, rate: int) -> np.ndarray:
    if rate == TARGET_RATE:
        return data
    from math import gcd

    divisor = gcd(rate, TARGET_RATE)
    return resample_poly(data, TARGET_RATE // divisor, rate // divisor, axis=0)


def _extract(path: Path, start: float) -> np.ndarray:
    info = sf.info(path)
    frames = int(round(CLIP_SECONDS * info.samplerate))
    data, _ = sf.read(
        path,
        start=int(round(start * info.samplerate)),
        frames=frames,
        dtype="float32",
        always_2d=True,
    )
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    data = _resample(data[:, :2], info.samplerate)
    expected = int(CLIP_SECONDS * TARGET_RATE)
    if data.shape[0] < expected:
        data = np.pad(data, ((0, expected - data.shape[0]), (0, 0)))
    return data[:expected]


def render(evaluation_id: str) -> dict[str, Any]:
    record = load_evaluation(evaluation_id)
    if record["status"] not in {"passages-frozen", "rendering"}:
        raise EvaluationError("Freeze all nine passages before rendering")
    _require_full_passages(record)

    rng = random.Random(20261201)
    directory = evaluation_dir(evaluation_id)
    clips_dir = directory / "clips"
    if clips_dir.exists():
        shutil.rmtree(clips_dir)

    for track_id in record["track_ids"]:
        baseline = _method_set(track_id, "dsp")
        candidate = _method_set(track_id, "htdemucs")
        if baseline is None or candidate is None:
            raise EvaluationError(f"Both DSP and model sets are required for {track_id}")
        record["set_identities"][track_id] = {
            "dsp": baseline["set_id"],
            "htdemucs": candidate["set_id"],
        }

    # Balance A/B assignment 4/5 across the eighteen pairs.
    assignments = [0] * 9 + [1] * 9
    rng.shuffle(assignments)
    pair_index = 0

    for passage in record["passages"]:
        track_id = passage["track_id"]
        start = passage["start_seconds"]
        passage_id = passage["passage_id"]
        for stem_id in ("drums", "vocals"):
            baseline = _extract(_source_for_method(track_id, "dsp", stem_id), start)
            candidate = _extract(_source_for_method(track_id, "htdemucs", stem_id), start)

            baseline_lufs, baseline_peak = measure_loudness(_write_temp(directory, baseline))
            candidate_lufs, candidate_peak = measure_loudness(_write_temp(directory, candidate))
            target_lufs = min(baseline_lufs, candidate_lufs)
            gains = {
                "dsp": target_lufs - baseline_lufs,
                "htdemucs": target_lufs - candidate_lufs,
            }
            limits = {
                "dsp": TRUE_PEAK_CEILING_DB - baseline_peak,
                "htdemucs": TRUE_PEAK_CEILING_DB - candidate_peak,
            }
            for key in gains:
                gains[key] = min(gains[key], limits[key])
            shared_trim = min(gains.values())
            gains = {key: value - shared_trim for key, value in gains.items()}

            candidate_first = assignments[pair_index] == 1
            pair_index += 1
            mapping = {
                "A": "htdemucs" if candidate_first else "dsp",
                "B": "dsp" if candidate_first else "htdemucs",
            }
            sources = {"dsp": baseline, "htdemucs": candidate}
            for label, method in mapping.items():
                processed = sources[method] * (10 ** (gains[method] / 20.0))
                name = f"{passage_id.replace(':', '_')}_{stem_id}_{label}.wav"
                _write_clip(clips_dir / name, processed)
                record.setdefault("rendered_clips", {}).setdefault(passage_id, {}).setdefault(
                    stem_id, {}
                )[label] = name

            record.setdefault("passage_audio", {}).setdefault(passage_id, {}).setdefault(
                stem_id, {}
            ).update(
                {
                    "loudness": {
                        "dsp": baseline_lufs,
                        "htdemucs": candidate_lufs,
                        "target_lufs": target_lufs,
                    },
                    "peaks": {"dsp": baseline_peak, "htdemucs": candidate_peak},
                    "gains": gains,
                    "ordering": mapping,
                }
            )

    record["status"] = "rendered"
    record["rendered_at"] = datetime.now(timezone.utc).isoformat()
    save_evaluation(record)
    _write_page(directory, record)
    return record


def _write_temp(directory: Path, data: np.ndarray) -> Path:
    path = directory / "_measure.wav"
    sf.write(path, data, TARGET_RATE, subtype="FLOAT")
    return path


def _write_page(directory: Path, record: dict[str, Any]) -> None:
    rows = []
    for passage in record["passages"]:
        pid = passage["passage_id"]
        cells = []
        for stem_id in ("drums", "vocals"):
            for label in ("A", "B"):
                name = record["rendered_clips"][pid][stem_id][label]
                cells.append(
                    f"<div><strong>{stem_id} {label}</strong>"
                    f'<audio controls preload="none" src="clips/{name}"></audio></div>'
                )
        rows.append(
            f"<section><h3>{pid}</h3>"
            f"<p>{passage['start_seconds']:.1f}s – {passage['end_seconds']:.1f}s</p>"
            f"{''.join(cells)}</section>"
        )
    html = f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<title>ChordScope separation evaluation</title>
<style>body{{font:14px system-ui;margin:2rem;max-width:60rem}}
section{{border:1px solid #ddd;border-radius:8px;padding:1rem;margin:1rem 0}}
div{{display:inline-block;margin-right:1.5rem}}</style>
<h1>Separation evaluation</h1>
<p>Anonymous A/B listening. Identities stay hidden until scores are saved.
Rate each item 1–5: drum leakage, drum detail, drum artifacts, bass in vocals,
vocal artifacts.</p>
{"".join(rows)}
<p>Audio files live next to this page in <code>clips/</code>. This page makes no
network requests.</p>
</html>"""
    (directory / "compare.html").write_text(html, encoding="utf-8")


# -------------------------------------------------------------------- report


SCORE_KEYS = (
    "drum_leakage",
    "drum_detail",
    "drum_artifacts",
    "bass_in_vocals",
    "vocal_artifacts",
)


def _validate_scores(record: dict[str, Any], payload: dict[str, Any]) -> list[dict[str, Any]]:
    if payload.get("evaluation_id") != record["evaluation_id"]:
        raise EvaluationError("Scores belong to a different evaluation")
    expected = {
        (passage["passage_id"], label) for passage in record["passages"] for label in ("A", "B")
    }
    scores = payload.get("scores")
    if not isinstance(scores, list):
        raise EvaluationError("scores must be a list")
    seen = set()
    for entry in scores:
        key = (entry.get("passage_id"), entry.get("label"))
        if key not in expected:
            raise EvaluationError(f"Unexpected score entry {key}")
        if key in seen:
            raise EvaluationError(f"Duplicate score entry {key}")
        seen.add(key)
        for field in SCORE_KEYS:
            value = entry.get(field)
            if not isinstance(value, int) or not 1 <= value <= 5:
                raise EvaluationError(f"{field} for {key} must be an integer 1-5")
    missing = sorted(expected - seen)
    if missing:
        raise EvaluationError(
            f"Missing {len(missing)} score entries, e.g. {missing[0][0]} {missing[0][1]}"
        )
    return scores


def _score_by(scores: list[dict[str, Any]], passage_id: str, label: str) -> dict[str, Any]:
    for entry in scores:
        if entry["passage_id"] == passage_id and entry["label"] == label:
            return entry
    raise EvaluationError(f"Missing score for {passage_id} {label}")


def _passage_metrics(
    record: dict[str, Any], scores: list[dict[str, Any]], passage_id: str
) -> dict[str, dict[str, int]]:
    ordering = record["passage_audio"][passage_id]["drums"]["ordering"]
    by_method: dict[str, dict[str, int]] = {}
    for label, method in ordering.items():
        entry = _score_by(scores, passage_id, label)
        by_method[method] = {field: int(entry[field]) for field in SCORE_KEYS}
    for method in by_method:
        by_method[method]["artifacts_worst"] = min(
            by_method[method]["drum_artifacts"], by_method[method]["vocal_artifacts"]
        )
    return by_method


def report(evaluation_id: str, scores_path: Path) -> dict[str, Any]:
    record = load_evaluation(evaluation_id)
    if record["status"] not in {"rendered", "scored"}:
        raise EvaluationError("Render clips before reporting")
    _require_full_passages(record)

    payload = json.loads(scores_path.read_text(encoding="utf-8"))
    scores = _validate_scores(record, payload)

    # Persist scores first; identity reveal happens only after this point.
    record["scores"] = scores
    record["status"] = "scored"
    record["scored_at"] = datetime.now(timezone.utc).isoformat()
    save_evaluation(record)

    reported_track = record["track_ids"][0]
    per_passage = []
    for passage in record["passages"]:
        metrics = _passage_metrics(record, scores, passage["passage_id"])
        baseline = metrics["dsp"]
        candidate = metrics["htdemucs"]
        per_passage.append(
            {
                "passage_id": passage["passage_id"],
                "third": passage["third"],
                "is_reported_track": passage["track_id"] == reported_track,
                "drum_leakage_gain": candidate["drum_leakage"] - baseline["drum_leakage"],
                "bass_in_vocals": candidate["bass_in_vocals"],
                "bass_gain": candidate["bass_in_vocals"] - baseline["bass_in_vocals"],
                "drum_detail": candidate["drum_detail"],
                "detail_delta": candidate["drum_detail"] - baseline["drum_detail"],
                "artifacts_worst": candidate["artifacts_worst"],
                "artifacts_delta": candidate["artifacts_worst"] - baseline["artifacts_worst"],
                "metrics": metrics,
            }
        )

    def outcome(condition: bool, detail: str) -> dict[str, Any]:
        return {"result": "pass" if condition else "fail", "detail": detail}

    leak_ok = [item for item in per_passage if item["drum_leakage_gain"] >= 1]
    reported_leak_ok = [item for item in leak_ok if item["is_reported_track"]]
    bass_ok = [
        item for item in per_passage if item["bass_in_vocals"] >= 4 and item["bass_gain"] >= 0
    ]
    bass_improved = [
        item for item in per_passage if item["is_reported_track"] and item["bass_gain"] >= 1
    ]
    detail_ok = [
        item
        for item in per_passage
        if item["drum_detail"] >= 3
        and item["detail_delta"] >= -1
        and item["artifacts_worst"] >= 3
        and item["artifacts_delta"] >= -1
    ]

    record["criterion_outcomes"] = {
        "SC-002": outcome(
            len(leak_ok) >= 7 and len(reported_leak_ok) >= 2,
            f"{len(leak_ok)}/9 passages improved >=1 point; "
            f"{len(reported_leak_ok)}/3 on the reported track",
        ),
        "SC-003": outcome(
            len(bass_ok) >= 7 and len(bass_improved) >= 2,
            f"{len(bass_ok)}/9 passages >=4/5 and not worse; "
            f"{len(bass_improved)}/3 reported-track improvements",
        ),
        "SC-004": outcome(
            len(detail_ok) >= 7,
            f"{len(detail_ok)}/9 passages keep detail and artifacts "
            ">=3 and within one point of baseline",
        ),
    }
    for criterion in ("SC-001", "SC-005", "SC-006", "SC-007", "SC-008"):
        record["criterion_outcomes"].setdefault(
            criterion,
            {"result": "pending", "detail": "Objective evidence recorded separately"},
        )
    record["passage_outcomes"] = per_passage
    record["status"] = "reviewed"
    record["revealed_at"] = datetime.now(timezone.utc).isoformat()
    save_evaluation(record)

    lines = [f"# Evaluation {evaluation_id}", ""]
    for criterion, result in record["criterion_outcomes"].items():
        lines.append(f"- **{criterion}**: {result['result']} — {result['detail']}")
    (evaluation_dir(evaluation_id) / "report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return record


# ----------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="app.separation.evaluate")
    sub = parser.add_subparsers(dest="command", required=True)

    prepare_parser = sub.add_parser("prepare")
    prepare_parser.add_argument("--track-ids", nargs="+", required=True)

    passages_parser = sub.add_parser("passages")
    passages_parser.add_argument("--evaluation", required=True)
    passages_parser.add_argument("--track", required=True)
    passages_parser.add_argument("--starts", nargs=3, type=float, required=True)
    passages_parser.add_argument("--confirm-bass", action="store_true")

    render_parser = sub.add_parser("render")
    render_parser.add_argument("--evaluation", required=True)

    report_parser = sub.add_parser("report")
    report_parser.add_argument("--evaluation", required=True)
    report_parser.add_argument("--scores", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            record = prepare(args.track_ids)
            print(json.dumps({"evaluation_id": record["evaluation_id"]}))
        elif args.command == "passages":
            record = set_passages(
                args.evaluation, args.track, args.starts, confirm_bass=args.confirm_bass
            )
            print(json.dumps({"passages": len(record["passages"]), "status": record["status"]}))
        elif args.command == "render":
            record = render(args.evaluation)
            print(
                json.dumps(
                    {"status": record["status"], "clips": len(record.get("rendered_clips", {}))}
                )
            )
        else:
            record = report(args.evaluation, args.scores)
            print(json.dumps(record["criterion_outcomes"], indent=2))
    except EvaluationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
