# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Download a model file and verify its SHA256."""

import hashlib
import http.client
import urllib.request
from pathlib import Path
from typing import NamedTuple

from gemlift.model.manifest import ModelManifest

CHUNK = 1024 * 1024
TIMEOUT_S = 60


class FetchError(Exception):
    """The model could not be downloaded or is not the file the manifest names."""


class FetchResult(NamedTuple):
    path: Path
    downloaded: bool
    """False when a verified copy was already there."""


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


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
    """Put the verified model at <models_dir>/<name>/<file>. An unverified file never gets that name."""
    source = manifest.source
    target = model_path(manifest, models_dir)
    if target.is_file() and file_sha256(target) == source.sha256:
        return FetchResult(target, downloaded=False)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(source.url, timeout=TIMEOUT_S) as response, partial.open("wb") as out:
            while chunk := response.read(CHUNK):
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest() != source.sha256:
            raise FetchError(f"SHA256 mismatch for {source.url}: expected {source.sha256}, got {digest.hexdigest()}")
        partial.replace(target)
    except (OSError, http.client.HTTPException) as exc:
        raise FetchError(f"cannot fetch {source.url}: {exc}") from exc
    finally:
        partial.unlink(missing_ok=True)
    return FetchResult(target, downloaded=True)
