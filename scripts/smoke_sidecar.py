"""Start a packaged desktop API and verify its readiness protocol and health."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path


def check_import(opener: urllib.request.OpenerDirector, port: int, temporary: Path) -> None:
    """Import a generated MP3 the way the desktop UI does, without relying on FFmpeg."""
    import numpy as np
    import soundfile as sf

    sample_rate = 44100
    seconds = np.arange(20 * sample_rate) / sample_rate
    tone = 0.2 * np.sin(2 * np.pi * 220 * seconds) * (np.sin(2 * np.pi * 2 * seconds) > 0)
    song = temporary / "smoke.mp3"
    sf.write(song, tone.astype(np.float32), sample_rate, format="MP3")

    boundary = "chordscope-smoke"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"smoke.mp3\"\r\n"
        "Content-Type: audio/mpeg\r\n\r\n"
    ).encode() + song.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/tracks",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    started = time.monotonic()
    with opener.open(request, timeout=300) as response:
        track = json.load(response)
    print(f"MP3 import analyzed in {time.monotonic() - started:.1f}s: bpm={track['bpm']}")


def main() -> None:
    executable = Path(sys.argv[1]).resolve()
    if not executable.is_file():
        raise SystemExit(f"Missing packaged API: {executable}")

    with tempfile.TemporaryDirectory() as temporary:
        environment = dict(os.environ, CHORDSCOPE_DATA_DIR=str(Path(temporary) / "data"))
        error_file = Path(temporary) / "stderr.txt"
        local_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        lines: queue.Queue[str] = queue.Queue()
        with error_file.open("w+", encoding="utf-8") as errors:
            process = subprocess.Popen(
                [str(executable)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=errors,
                env=environment,
            )
            assert process.stdout is not None

            def read_output() -> None:
                for line in process.stdout:
                    lines.put(line)

            threading.Thread(target=read_output, daemon=True).start()
            try:
                deadline = time.monotonic() + 65
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError(f"Packaged API exited with {process.returncode}")
                    try:
                        line = lines.get(timeout=1)
                    except queue.Empty:
                        continue
                    try:
                        port = json.loads(line)["port"]
                    except (ValueError, KeyError, TypeError):
                        print(f"API stdout: {line.strip()}")
                        continue
                    with local_opener.open(f"http://127.0.0.1:{port}/health", timeout=5) as response:
                        if response.status != 200 or json.load(response) != {"status": "ok"}:
                            raise RuntimeError("Packaged API health check failed")
                    print(f"Packaged API ready on port {port}; /health passed")
                    check_import(local_opener, port, Path(temporary))
                    assert process.stdin is not None
                    process.stdin.close()
                    try:
                        process.wait(timeout=15)
                    except subprocess.TimeoutExpired as exc:
                        raise RuntimeError("Packaged API ignored its closed stdin pipe") from exc
                    print("Packaged API exited after its stdin pipe closed")
                    return
                raise TimeoutError("Packaged API did not become ready in 65 seconds")
            except Exception:
                errors.flush()
                print(error_file.read_text(encoding="utf-8", errors="replace"), file=sys.stderr)
                raise
            finally:
                assert process.stdin is not None
                process.stdin.close()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
