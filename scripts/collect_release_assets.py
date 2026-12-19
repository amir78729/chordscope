"""Collect installable Tauri bundles and checksums for a GitHub release."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path


INSTALLER_SUFFIXES = {".dmg", ".exe", ".msi", ".appimage", ".deb", ".rpm"}


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    bundle_dir = root / "src-tauri" / "target" / "release" / "bundle"
    output_dir = root / "release-assets"
    prefix = os.environ.get("RELEASE_PREFIX", "ChordScope")

    if not bundle_dir.is_dir():
        raise SystemExit(f"Tauri bundle directory is missing: {bundle_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    assets: list[Path] = []
    for path in bundle_dir.rglob("*"):
        if path.is_file() and path.suffix.lower() in INSTALLER_SUFFIXES:
            destination = output_dir / f"{prefix}-{path.name}"
            shutil.copy2(path, destination)
            assets.append(destination)

    for app in bundle_dir.rglob("*.app"):
        if not app.is_dir():
            continue
        destination = output_dir / f"{prefix}-{app.stem}.app.zip"
        subprocess.run(
            [
                "ditto",
                "-c",
                "-k",
                "--sequesterRsrc",
                "--keepParent",
                str(app),
                str(destination),
            ],
            check=True,
        )
        assets.append(destination)

    if not assets:
        raise SystemExit(f"No installable bundles found under {bundle_dir}")

    checksums = output_dir / f"{prefix}-SHA256SUMS.txt"
    checksums.write_text(
        "".join(
            f"{hashlib.sha256(asset.read_bytes()).hexdigest()}  {asset.name}\n"
            for asset in sorted(assets)
        ),
        encoding="utf-8",
    )
    print(f"Collected {len(assets)} installer(s) in {output_dir}")


if __name__ == "__main__":
    main()
