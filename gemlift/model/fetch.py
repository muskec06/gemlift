# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Download a model file and verify its SHA256."""

from pathlib import Path
from typing import NamedTuple

from gemlift.download import FetchError, download, file_sha256
from gemlift.model.manifest import ModelManifest, RemoteFile


class FetchResult(NamedTuple):
    path: Path
    downloaded: bool
    """False when a verified copy was already there."""


def fetched_file(manifest: ModelManifest, file: RemoteFile, models_dir: Path) -> Path:
    """Path of the verified local copy; FetchError if it is absent or not the right file."""
    path = models_dir / manifest.name / file.filename
    if not path.is_file():
        raise FetchError(f"{path} not found; run 'gemlift model fetch' first")
    if file_sha256(path) != file.sha256:
        raise FetchError(f"{path} does not match the manifest's SHA256; run 'gemlift model fetch' again")
    return path


def fetched_model(manifest: ModelManifest, models_dir: Path) -> Path:
    return fetched_file(manifest, manifest.source, models_dir)


def fetch_model(manifest: ModelManifest, models_dir: Path) -> list[FetchResult]:
    """Put the verified model, then the files its compile needs, into <models_dir>/<name>/."""
    results: list[FetchResult] = []
    for file in manifest.files:
        target = models_dir / manifest.name / file.filename
        present = target.is_file() and file_sha256(target) == file.sha256
        if not present:
            download(file.url, target, file.sha256)
        results.append(FetchResult(target, downloaded=not present))
    return results


def label_text(manifest: ModelManifest, models_dir: Path) -> str:
    """Content of a classification model's label file; "" if it has none."""
    labels = manifest.classification.labels if manifest.classification else None
    return fetched_file(manifest, labels, models_dir).read_text(encoding="utf-8") if labels else ""
