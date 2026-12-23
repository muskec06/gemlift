# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Download a model file and verify its SHA256."""

from pathlib import Path
from typing import NamedTuple

from gemlift.download import FetchError, download, file_sha256
from gemlift.model.manifest import ModelManifest


class FetchResult(NamedTuple):
    path: Path
    downloaded: bool
    """False when a verified copy was already there."""


def model_path(manifest: ModelManifest, models_dir: Path) -> Path:
    return models_dir / manifest.name / manifest.source.filename


def fetched_model(manifest: ModelManifest, models_dir: Path) -> Path:
    """Path of the verified local copy; FetchError if it is absent or not the right file."""
    path = model_path(manifest, models_dir)
    if not path.is_file():
        raise FetchError(f"{path} not found; run 'gemlift model fetch' first")
    if file_sha256(path) != manifest.source.sha256:
        raise FetchError(f"{path} does not match the manifest's SHA256; run 'gemlift model fetch' again")
    return path


def fetch_model(manifest: ModelManifest, models_dir: Path) -> FetchResult:
    """Put the verified model at <models_dir>/<name>/<file>."""
    source = manifest.source
    target = model_path(manifest, models_dir)
    if target.is_file() and file_sha256(target) == source.sha256:
        return FetchResult(target, downloaded=False)
    download(source.url, target, source.sha256)
    return FetchResult(target, downloaded=True)
