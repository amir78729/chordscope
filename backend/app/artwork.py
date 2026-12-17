"""Read embedded cover art locally without changing audio or storing extra files."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def embedded_cover(source: Path) -> bytes | None:
    """Return a bounded PNG thumbnail of the first attached picture, if readable."""
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        return None
    try:
        probe = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-select_streams",
                "v",
                "-show_entries",
                "stream=index:stream_disposition",
                "-of",
                "json",
                str(source),
            ],
            capture_output=True,
            timeout=5,
            check=False,
        )
        if probe.returncode:
            return None
        streams = json.loads(probe.stdout).get("streams", [])
        picture = next(
            (
                stream["index"]
                for stream in streams
                if stream.get("disposition", {}).get("attached_pic")
            ),
            None,
        )
        if picture is None:
            return None
        result = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(source),
                "-map",
                f"0:{int(picture)}",
                "-frames:v",
                "1",
                "-vf",
                "scale=256:256:force_original_aspect_ratio=decrease",
                "-threads",
                "1",
                "-f",
                "image2pipe",
                "-c:v",
                "png",
                "pipe:1",
            ],
            capture_output=True,
            timeout=10,
            check=False,
        )
        if result.returncode == 0 and result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
            return result.stdout
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        pass
    return None
