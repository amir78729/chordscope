"""Supervise the isolated model worker: memory sampling, watchdogs, clean teardown."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import psutil

from app.separation.protocol import ProtocolError, decode_event

SAMPLING_INTERVAL_SECONDS = 0.05
MAX_LOG_BYTES = 64 * 1024
_RUNNING: set[subprocess.Popen] = set()
_RUNNING_LOCK = threading.Lock()


def terminate_all() -> int:
    """Terminate every supervised worker; used on application shutdown."""

    with _RUNNING_LOCK:
        processes = list(_RUNNING)
    for process in processes:
        try:
            handle = psutil.Process(process.pid)
            for child in handle.children(recursive=True):
                child.terminate()
            handle.terminate()
        except psutil.Error:
            continue
    return len(processes)


@dataclass
class WorkerResult:
    returncode: int
    events: list[dict] = field(default_factory=list)
    elapsed_seconds: float = 0.0
    observed_peak_rss_bytes: int = 0
    sampling_interval_ms: int = int(SAMPLING_INTERVAL_SECONDS * 1000)
    stderr_tail: str = ""
    timed_out: bool = False
    memory_exceeded: bool = False

    @property
    def completed(self) -> bool:
        return any(event.get("event") == "complete" for event in self.events)


class WorkerTerminated(Exception):
    """Raised when supervision stops a worker for a resource or timeout limit."""

    def __init__(self, result: WorkerResult, code: str) -> None:
        super().__init__(code)
        self.result = result
        self.code = code


def _tree_rss(process: psutil.Process) -> int:
    try:
        total = process.memory_info().rss
    except psutil.Error:
        return 0
    for child in process.children(recursive=True):
        try:
            total += child.memory_info().rss
        except psutil.Error:
            continue
    return total


def run_worker(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout_seconds: float,
    max_rss_bytes: int | None = None,
    on_event: Callable[[dict], None] | None = None,
) -> WorkerResult:
    """Run a worker to completion, sampling process-tree memory every 50 ms.

    The parent keeps the child's stdin open for the whole run; closing it signals
    parent loss to the worker's EOF watchdog.
    """

    started = time.monotonic()
    process = subprocess.Popen(
        list(argv),
        cwd=str(cwd),
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    events: list[dict] = []
    stderr_chunks: list[str] = []
    stop = threading.Event()
    with _RUNNING_LOCK:
        _RUNNING.add(process)
    try:
        return _supervise(
            process,
            started=started,
            events=events,
            stderr_chunks=stderr_chunks,
            stop=stop,
            on_event=on_event,
            timeout_seconds=timeout_seconds,
            max_rss_bytes=max_rss_bytes,
        )
    finally:
        with _RUNNING_LOCK:
            _RUNNING.discard(process)


def _supervise(
    process: subprocess.Popen,
    *,
    started: float,
    events: list[dict],
    stderr_chunks: list[str],
    stop: threading.Event,
    on_event: Callable[[dict], None] | None,
    timeout_seconds: float,
    max_rss_bytes: int | None,
) -> WorkerResult:
    peak_rss = 0
    timeout_hit = False
    memory_hit = False

    def read_stdout() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            try:
                event = decode_event(line.strip().encode())
            except ProtocolError:
                continue
            events.append(event)
            if on_event is not None:
                on_event(event)

    def read_stderr() -> None:
        assert process.stderr is not None
        total = 0
        for line in process.stderr:
            if total < MAX_LOG_BYTES:
                stderr_chunks.append(line)
                total += len(line)

    def sample_memory() -> None:
        nonlocal peak_rss, memory_hit
        try:
            handle = psutil.Process(process.pid)
        except psutil.Error:
            return
        while True:
            rss = _tree_rss(handle)
            peak_rss = max(peak_rss, rss)
            if max_rss_bytes is not None and rss > max_rss_bytes:
                memory_hit = True
                _terminate(handle)
                return
            if stop.wait(SAMPLING_INTERVAL_SECONDS):
                return

    def _terminate(handle: psutil.Process) -> None:
        for child in handle.children(recursive=True):
            try:
                child.terminate()
            except psutil.Error:
                continue
        try:
            handle.terminate()
        except psutil.Error:
            pass

    stdout_thread = threading.Thread(target=read_stdout, daemon=True)
    stderr_thread = threading.Thread(target=read_stderr, daemon=True)
    monitor = threading.Thread(target=sample_memory, daemon=True)
    try:
        peak_rss = _tree_rss(psutil.Process(process.pid))
    except psutil.Error:
        peak_rss = 0
    stdout_thread.start()
    stderr_thread.start()
    monitor.start()

    deadline = started + timeout_seconds
    while process.poll() is None:
        if time.monotonic() > deadline:
            timeout_hit = True
            try:
                handle = psutil.Process(process.pid)
                _terminate(handle)
            except psutil.Error:
                pass
            break
        time.sleep(SAMPLING_INTERVAL_SECONDS)

    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)

    stop.set()
    monitor.join(timeout=2)
    if process.stdin is not None:
        try:
            process.stdin.close()
        except OSError:
            pass
    stdout_thread.join(timeout=2)
    stderr_thread.join(timeout=2)

    result = WorkerResult(
        returncode=process.returncode if process.returncode is not None else -1,
        events=events,
        elapsed_seconds=round(time.monotonic() - started, 3),
        observed_peak_rss_bytes=peak_rss,
        stderr_tail="".join(stderr_chunks)[-4000:],
        timed_out=timeout_hit,
        memory_exceeded=memory_hit,
    )
    if memory_hit:
        raise WorkerTerminated(result, "out_of_memory")
    if timeout_hit:
        raise WorkerTerminated(result, "worker_timeout")
    return result


def probe_worker(python: Path, backend_root: Path, env: dict[str, str]) -> bool:
    """Cheap metadata check that the worker interpreter and module are importable."""

    if not python.is_file():
        return False
    try:
        completed = subprocess.run(
            [str(python), "-c", "import demucs, torch"],  # noqa: S603 - fixed argv
            cwd=str(backend_root),
            env=env,
            capture_output=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0


def sanitized_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", ""),
        "HF_HUB_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "PYTHONUNBUFFERED": "1",
        "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS", "4"),
        "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS", "4"),
        "TOKENIZERS_PARALLELISM": "false",
    }
    if extra:
        env.update(extra)
    return env


def load_worker_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
