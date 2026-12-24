# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Image sets: a folder of the user's own images, or a YAML list of images to download."""

import hashlib
from pathlib import Path

from pydantic import Field, model_validator

from gemlift.download import FetchError, download, file_sha256
from gemlift.model.manifest import NAME_PATTERN, RemoteFile
from gemlift.schema import Strict, load_yaml

SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp"}


class LabelFile(RemoteFile):
    """COCO instances JSON."""

    member: str | None = None
    """Name inside the file, if it is a zip."""


class ImageList(Strict):
    name: str = Field(pattern=NAME_PATTERN)
    license_note: str
    labels: LabelFile | None = None
    files: tuple[RemoteFile, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _distinct(self) -> "ImageList":
        names = [file.filename for file in self.files]
        if len(set(names)) < len(names):
            raise ValueError("files must have different file names")
        if wrong := [name for name in names if Path(name).suffix.lower() not in SUFFIXES]:
            raise ValueError(f"not an image file: {', '.join(wrong)}")
        return self


def fetch_images(source: Path, models_dir: Path) -> tuple[int, int]:
    """(images, files downloaded, labels included). Nothing to download for a folder."""
    if source.is_dir():
        return len(image_paths(source, models_dir)), 0
    images = load_yaml(source, ImageList)
    count = 0
    for file in (*images.files, *([images.labels] if images.labels else [])):
        target = _target(images, file, models_dir)
        if not target.is_file() or file_sha256(target) != file.sha256:
            download(file.url, target, file.sha256)
            count += 1
    return len(images.files), count


def image_paths(source: Path, models_dir: Path) -> list[Path]:
    """Images in file name order (folder, then the folders in it, one per class) or list order (YAML, verified)."""
    if source.is_dir():
        folders = sorted(path for path in source.iterdir() if path.is_dir() and not path.name.startswith("."))
        found = [path for folder in (source, *folders) for path in _images_in(folder)]
        if not found:
            raise FetchError(f"{source}: no images ({', '.join(sorted(SUFFIXES))})")
        return found
    images = load_yaml(source, ImageList)
    paths = [_target(images, file, models_dir) for file in images.files]
    for path, file in zip(paths, images.files, strict=True):
        if not path.is_file() or file_sha256(path) != file.sha256:
            raise FetchError(f"{path} missing or damaged; run 'gemlift model fetch' first")
    return paths


def _images_in(folder: Path) -> list[Path]:
    return sorted(path for path in folder.iterdir() if path.suffix.lower() in SUFFIXES)


def label_file(source: Path, models_dir: Path) -> tuple[Path, str | None]:
    """The verified label file of a YAML list, and the member to read if it is a zip."""
    images = load_yaml(source, ImageList) if source.is_file() else None
    if images is None or images.labels is None:
        raise FetchError(f"{source}: has no labels")
    path = _target(images, images.labels, models_dir)
    if not path.is_file() or file_sha256(path) != images.labels.sha256:
        raise FetchError(f"{path} missing or damaged; run 'gemlift model fetch' first")
    return path, images.labels.member


def digest(paths: list[Path]) -> str:
    """SHA256 over the images' contents in order; file names do not matter."""
    return hashlib.sha256("".join(file_sha256(path) for path in paths).encode()).hexdigest()


def _target(images: ImageList, file: RemoteFile, models_dir: Path) -> Path:
    return models_dir / "datasets" / images.name / file.filename
