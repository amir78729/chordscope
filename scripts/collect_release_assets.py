"""Collect installable Tauri bundles and checksums for a GitHub release."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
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
        if (
            path.is_file()
            and path.suffix.lower() in INSTALLER_SUFFIXES
            and not (sys.platform == "darwin" and path.suffix.lower() == ".dmg")
        ):
            destination = output_dir / f"{prefix}-{path.name}"
            shutil.copy2(path, destination)
            assets.append(destination)

    for app in bundle_dir.rglob("*.app"):
        if not app.is_dir():
            continue
        with tempfile.TemporaryDirectory() as temporary:
            unsigned_app = Path(temporary) / app.name
            shutil.copytree(app, unsigned_app)
            if sys.platform == "darwin":
                _remove_macos_signatures(unsigned_app)
            destination = output_dir / f"{prefix}-{app.stem}.app.zip"
            subprocess.run(
                [
                    "ditto",
                    "-c",
                    "-k",
                    "--sequesterRsrc",
                    "--keepParent",
                    str(unsigned_app),
                    str(destination),
                ],
                check=True,
            )
        assets.append(destination)

    if not assets:
        raise SystemExit(f"No installable bundles found under {bundle_dir}")

    checksums = output_dir / f"{prefix}-SHA256SUMS.txt"
    with checksums.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(
            "".join(
                f"{hashlib.sha256(asset.read_bytes()).hexdigest()}  {asset.name}\n"
                for asset in sorted(assets)
            )
        )
    print(f"Collected {len(assets)} installer(s) in {output_dir}")


def _remove_macos_signatures(app: Path) -> None:
    for path in sorted(app.rglob("*"), reverse=True):
        if path.is_dir() and path.name == "_CodeSignature":
            shutil.rmtree(path, ignore_errors=True)
        elif path.is_file():
            file_type = subprocess.run(
                ["file", "-b", str(path)], capture_output=True, text=True, check=True
            ).stdout
            if "Mach-O" in file_type:
                subprocess.run(["codesign", "--remove-signature", str(path)], check=False)
    subprocess.run(["codesign", "--remove-signature", str(app)], check=False)
    subprocess.run(["xattr", "-cr", str(app)], check=True)


if __name__ == "__main__":
    main()
