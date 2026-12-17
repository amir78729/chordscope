"""Pinned local HTDemucs asset metadata and explicit installation helpers."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import urllib.request
from pathlib import Path
from urllib.error import URLError

from app.storage import model_root

MODEL_ID = "htdemucs_6s"
MODEL_IDENTITY = "htdemucs_6s-5c90dfd2"
ASSET_NAME = "5c90dfd2.safetensors"
ASSET_URL = "https://huggingface.co/adefossez/HTDemucs-6s/resolve/3c5ee475be622df764938de97e4281a7b07ffa58/5c90dfd2.safetensors"
ASSET_SHA256 = "d2a1745f0744721f6b8ca5bf469b67c651ea5ed1b52998cab033b2158609d411"
CONVERTED_SHA256 = "2b58deb4906282442220c1e1f6481a603f006bf2de596b70e5ba7132ed105544"
ASSET_SHA256S = frozenset({ASSET_SHA256, CONVERTED_SHA256})
ASSET_BYTES = 54885744
LEGACY_URL = "https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/5c90dfd2-34c22ccb.th"
LEGACY_SHA256 = "34c22ccb381c6f9fdbf324f04e1e2fe21aaaf293f5ded163a162697ff9a02ddd"
LEGACY_BYTES = 54996327


def asset_dir(root: Path | None = None) -> Path:
    return (root or model_root()) / MODEL_ID


def asset_manifest(root: Path | None = None) -> dict | None:
    path = asset_dir(root) / "asset-manifest.json"
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def verify_asset(root: Path | None = None) -> Path | None:
    path = asset_dir(root) / ASSET_NAME
    if not path.is_file() or path.stat().st_size != ASSET_BYTES:
        return None
    digest = hashlib.file_digest(path.open("rb"), "sha256").hexdigest()
    return path if digest in ASSET_SHA256S else None


def install(root: Path | None = None) -> Path:
    target_dir = asset_dir(root)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / ASSET_NAME
    temporary = target.with_suffix(".download")
    try:
        with (
            urllib.request.urlopen(ASSET_URL, timeout=60) as response,
            temporary.open("wb") as output,
        ):
            shutil.copyfileobj(response, output)
    except (OSError, URLError) as exc:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(
            "Model download failed before validation; retry setup when online."
        ) from exc
    with temporary.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if temporary.stat().st_size != ASSET_BYTES or digest not in ASSET_SHA256S:
        temporary.unlink(missing_ok=True)
        raise RuntimeError("Downloaded model asset failed checksum verification.")
    temporary.replace(target)
    _write_manifest(target_dir, ASSET_URL, digest)
    return target


def _write_manifest(target_dir: Path, url: str, digest: str) -> None:
    (target_dir / "asset-manifest.json").write_text(
        json.dumps(
            {
                "model": MODEL_ID,
                "url": url,
                "sha256": digest,
                "license": "unclear",
            },
            indent=2,
        )
    )


def install_from_legacy(root: Path | None = None) -> Path:
    """Fallback for networks that cannot reach the HuggingFace CDN."""
    from fractions import Fraction

    import torch
    from safetensors.torch import save_file

    target_dir = asset_dir(root)
    target_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = target_dir / "htdemucs_6s.th"
    try:
        with (
            urllib.request.urlopen(LEGACY_URL, timeout=120) as response,
            checkpoint.open("wb") as output,
        ):
            shutil.copyfileobj(response, output)
    except (OSError, URLError) as exc:
        checkpoint.unlink(missing_ok=True)
        raise RuntimeError(
            "Model download failed before validation; retry setup when online."
        ) from exc
    with checkpoint.open("rb") as handle:
        legacy_digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if checkpoint.stat().st_size != LEGACY_BYTES or legacy_digest != LEGACY_SHA256:
        checkpoint.unlink(missing_ok=True)
        raise RuntimeError("Downloaded model asset failed checksum verification.")

    def encode(value: object) -> object:
        if isinstance(value, Fraction):
            return {
                "_type": "fraction",
                "numerator": value.numerator,
                "denominator": value.denominator,
            }
        if isinstance(value, dict):
            return {key: encode(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [encode(item) for item in value]
        return value

    package = torch.load(checkpoint, map_location="cpu", weights_only=False)
    metadata = {
        "klass": f"{package['klass'].__module__}.{package['klass'].__name__}",
        "args": json.dumps(encode(list(package["args"]))),
        "kwargs": json.dumps(encode(package["kwargs"])),
    }
    temporary = target_dir / "5c90dfd2.safetensors.tmp"
    save_file(package["state"], str(temporary), metadata=metadata)
    checkpoint.unlink(missing_ok=True)
    with temporary.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if temporary.stat().st_size != ASSET_BYTES or digest not in ASSET_SHA256S:
        temporary.unlink(missing_ok=True)
        raise RuntimeError("Converted model asset failed checksum verification.")
    target = target_dir / ASSET_NAME
    temporary.replace(target)
    _write_manifest(target_dir, ASSET_URL, digest)
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["install"])
    parser.add_argument("--model", choices=[MODEL_ID], required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = install(args.data_root / "models")
    except RuntimeError:
        result = install_from_legacy(args.data_root / "models")
    print(result)


if __name__ == "__main__":
    main()
