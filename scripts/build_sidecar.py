"""Build the API for this machine's Rust target; run with the backend venv Python."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    rust = subprocess.check_output(["rustc", "-vV"], text=True)
    target = next(
        line.removeprefix("host: ")
        for line in rust.splitlines()
        if line.startswith("host: ")
    )
    suffix = ".exe" if sys.platform == "win32" else ""
    data_separator = ";" if sys.platform == "win32" else ":"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--name",
            "chordscope-api",
            "--distpath",
            str(root / "dist"),
            "--workpath",
            str(root / "build" / "sidecar"),
            "--specpath",
            str(root / "build"),
            "--paths",
            str(root / "backend"),
            "--collect-all",
            "librosa",
            "--collect-all",
            "soxr",
            "--collect-submodules",
            "uvicorn",
            "--collect-submodules",
            "app",
            # The separately installed model Python needs the app's worker sources.
            "--add-data",
            f"{root / 'backend' / 'app'}{data_separator}app",
            str(root / "backend" / "desktop_entry.py"),
        ],
        cwd=root,
        check=True,
    )
    destination = root / "src-tauri" / "binaries" / f"chordscope-api-{target}{suffix}"
    destination.parent.mkdir(exist_ok=True)
    shutil.copy2(root / "dist" / f"chordscope-api{suffix}", destination)
    checksum = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix(destination.suffix + ".sha256").write_text(
        f"{checksum}  {destination.name}\n", encoding="utf-8"
    )
    print(f"Built {destination.name}")


if __name__ == "__main__":
    main()
