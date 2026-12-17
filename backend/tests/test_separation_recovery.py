"""Recovery, journal, and supervision tests using fake workers only."""

import json
import sys
import textwrap
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app.separation.supervision import WorkerTerminated, run_worker, sanitized_env
from app.storage import (
    prune_run_staging,
    read_run_journal,
    reconcile_interrupted_runs,
    run_journal_path,
    write_run_journal,
    write_stem_set,
)


def _fake_worker(tmp_path: Path, body: str) -> Path:
    script = tmp_path / "fake_worker.py"
    script.write_text(textwrap.dedent(body))
    return script


def _run(script: Path, *, timeout: float = 30.0, max_rss: int | None = None):
    return run_worker(
        [sys.executable, str(script)],
        cwd=script.parent,
        env=sanitized_env(),
        timeout_seconds=timeout,
        max_rss_bytes=max_rss,
    )


def test_journal_roundtrip_and_atomic_write(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    write_run_journal("run-1", {"status": "processing", "stage": "decoding"})

    journal = read_run_journal("run-1")
    assert journal is not None
    assert journal["status"] == "processing"
    assert journal["run_id"] == "run-1"
    assert journal["updated_at"]
    assert not run_journal_path("run-1").with_suffix(".json.tmp").exists()


def test_reconcile_marks_interrupted_and_drops_only_staging(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    write_run_journal("abandoned", {"status": "processing", "stage": "separating"})
    staging = tmp_path / "separation-jobs" / "abandoned" / "output"
    staging.mkdir(parents=True)
    (staging / "drums.wav").write_bytes(b"partial")

    completed_dir = tmp_path / "separation-jobs" / "done"
    completed_dir.mkdir(parents=True)
    (completed_dir / "kept.txt").write_text("keep")
    write_run_journal("done", {"status": "ready"})

    interrupted = reconcile_interrupted_runs()

    assert interrupted == ["abandoned"]
    assert not staging.exists()
    assert (completed_dir / "kept.txt").exists()
    journal = read_run_journal("abandoned")
    assert journal is not None
    assert journal["status"] == "failed"
    assert journal["error_code"] == "interrupted"
    assert journal["finished_at"]


def test_prune_run_staging_ignores_completed_sets(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CHORDSCOPE_DATA_DIR", str(tmp_path))
    track_id = "2ba1d802-acbe-45af-a652-6bad8e2f7dfa"
    set_id = "a" * 64
    stem = tmp_path / "stem.wav"
    sf.write(stem, np.zeros((100, 2), dtype=np.float32), 44100)
    write_stem_set(
        track_id,
        set_id,
        {
            "schema_version": 2,
            "set_id": set_id,
            "track_id": track_id,
            "stems": [{"id": "drums", "label": "Drums", "file": "drums.wav", "url": "/x"}],
        },
        {"drums": stem},
    )

    write_run_journal("some-run", {"status": "processing"})
    (tmp_path / "separation-jobs" / "some-run" / "output").mkdir(parents=True)
    prune_run_staging("some-run")

    published = tmp_path / "stems" / track_id / "sets" / set_id / "drums.wav"
    assert published.is_file()


def test_supervision_accepts_completed_worker(tmp_path) -> None:
    script = _fake_worker(
        tmp_path,
        """
        import json
        print(json.dumps({"v": 1, "event": "stage", "run_id": "r", "stage": "decoding"}))
        print(json.dumps({"v": 1, "event": "complete", "run_id": "r", "manifest": "m"}))
        """,
    )
    result = _run(script)

    assert result.returncode == 0
    assert result.completed
    assert [event["event"] for event in result.events] == ["stage", "complete"]
    assert result.observed_peak_rss_bytes > 0
    assert result.sampling_interval_ms == 50


def test_supervision_reports_missing_completion(tmp_path) -> None:
    script = _fake_worker(tmp_path, "print('noise')\n")
    result = _run(script)
    assert result.returncode == 0
    assert not result.completed


def test_supervision_times_out_and_terminates(tmp_path) -> None:
    script = _fake_worker(tmp_path, "import time\ntime.sleep(30)\n")
    started = time.monotonic()
    with pytest.raises(WorkerTerminated) as excinfo:
        _run(script, timeout=1.0)

    assert excinfo.value.code == "worker_timeout"
    assert excinfo.value.result.timed_out
    assert time.monotonic() - started < 20


def test_supervision_enforces_memory_limit(tmp_path) -> None:
    script = _fake_worker(
        tmp_path,
        """
        import time
        ballast = bytearray(200 * 1024 * 1024)
        time.sleep(10)
        """,
    )
    with pytest.raises(WorkerTerminated) as excinfo:
        _run(script, max_rss=64 * 1024 * 1024)

    assert excinfo.value.code == "out_of_memory"
    assert excinfo.value.result.memory_exceeded


def test_worker_manifest_is_json(tmp_path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"stems": [], "shared_gain": 0.99}))
    assert json.loads(manifest.read_text())["shared_gain"] == 0.99
