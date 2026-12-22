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
