"""Exercise the actual desktop subprocess contract without a GUI or user data."""

import json
import math
import os
import queue
import socket
import struct
import subprocess
import sys
import threading
import wave
from pathlib import Path
from urllib.request import urlopen

import httpx
import pytest


@pytest.mark.parametrize("close_before_ready", [False, True])
def test_desktop_pipe_owns_api(tmp_path: Path, close_before_ready: bool) -> None:
    process = subprocess.Popen(
        [os.environ["CHORDSCOPE_DESKTOP_EXECUTABLE"]]
        if os.environ.get("CHORDSCOPE_DESKTOP_EXECUTABLE")
        else [sys.executable, "-m", "app.desktop"],
        cwd=Path(__file__).parents[1],
        env={**os.environ, "CHORDSCOPE_DATA_DIR": str(tmp_path)},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdin is not None
    assert process.stdout is not None
    lines: queue.Queue[str] = queue.Queue()

    def read_output() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            lines.put(line)

    threading.Thread(target=read_output, daemon=True).start()
    try:
        if close_before_ready:
            process.stdin.close()
            assert process.wait(timeout=15) == 0
            return
        ready = json.loads(lines.get(timeout=30))
        port = ready["port"]
        assert 0 < port < 65536
        with urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as response:
            assert json.load(response) == {"status": "ok"}
        with urlopen(f"http://127.0.0.1:{port}/tracks", timeout=3) as response:
            assert json.load(response) == []
        # Exercise packaged lazy DSP imports and decoder libraries, not just HTTP.
        source = tmp_path / "tone.wav"
        with wave.open(str(source), "wb") as audio:
            audio.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
            audio.writeframes(
                b"".join(
                    struct.pack("<h", int(10000 * math.sin(2 * math.pi * 220 * i / 22050)))
                    for i in range(22050 * 3)
                )
            )
        with source.open("rb") as audio:
            response = httpx.post(
                f"http://127.0.0.1:{port}/tracks",
                files={"file": (source.name, audio, "audio/wav")},
                timeout=120,
            )
        assert response.status_code == 200, response.text
        assert response.json()["analysis"]["duration"] > 0
        process.stdin.close()
        assert process.wait(timeout=15) == 0
        with socket.socket() as connection:
            assert connection.connect_ex(("127.0.0.1", port)) != 0
        assert (tmp_path / "chordscope.sqlite3").is_file()
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)
        process.stdout.close()
        assert process.stderr is not None
        process.stderr.close()
