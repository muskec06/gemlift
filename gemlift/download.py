# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Download with SHA256 verification. An unverified file never gets its final name."""

import hashlib
import http.client
import urllib.request
from pathlib import Path

CHUNK = 1024 * 1024
TIMEOUT_S = 60


class FetchError(Exception):
    """The file could not be downloaded or is not the expected one."""


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, target: Path, sha256: str | None) -> str:
    """Download to `target` and return the file's SHA256. `sha256=None` accepts any content."""
    partial = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as response, partial.open("wb") as out:
            while chunk := response.read(CHUNK):
                digest.update(chunk)
                out.write(chunk)
        actual = digest.hexdigest()
        if sha256 is not None and actual != sha256:
            raise FetchError(f"SHA256 mismatch for {url}: expected {sha256}, got {actual}")
        partial.replace(target)
    except (OSError, http.client.HTTPException) as exc:
        raise FetchError(f"cannot fetch {url}: {exc}") from exc
    finally:
        partial.unlink(missing_ok=True)
    return actual
