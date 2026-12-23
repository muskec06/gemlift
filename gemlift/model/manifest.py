# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Schema and loader for gemlift.yaml."""

from pathlib import Path, PurePosixPath
from typing import Literal
from urllib.parse import unquote, urlparse

from pydantic import Field, PositiveInt, field_validator, model_validator

from gemlift.board import BoardProfile, load_profile
from gemlift.schema import SchemaError, Strict, load_yaml

NAME_PATTERN = r"^[a-z0-9]+([._-][a-z0-9]+)*$"


class Source(Strict):
    url: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    license: str = Field(min_length=1)
    """SPDX id of the model file's license, or a short name if it has none."""

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        parts = urlparse(value)
        if parts.scheme not in ("https", "file") or (parts.scheme == "https" and not parts.netloc):
            raise ValueError("must be an https:// or file:// URL")
        if not _basename(value).endswith(".onnx"):
            raise ValueError("must point to a .onnx file")
        return value

    @property
    def filename(self) -> str:
        return _basename(self.url)


class ModelInput(Strict):
    name: str = Field(min_length=1)
    shape: tuple[PositiveInt, ...] = Field(min_length=1)
    dtype: Literal["float32", "uint8", "int8"]


class Preprocessing(Strict):
    """value = (pixel - mean) * scale, per channel, after resizing to the input shape."""

    mean: tuple[float, ...] = Field(min_length=1)
    scale: tuple[float, ...] = Field(min_length=1)
    color_order: Literal["RGB", "BGR"]
    resize: Literal["stretch", "letterbox"] = "stretch"
    pad_value: int = Field(default=114, ge=0, le=255)

    @model_validator(mode="after")
    def _same_length(self) -> "Preprocessing":
        if len(self.mean) != len(self.scale):
            raise ValueError(f"mean has {len(self.mean)} values but scale has {len(self.scale)}")
        return self


class Target(Strict):
    board: str
    sdk: str


class ModelManifest(Strict):
    name: str = Field(pattern=NAME_PATTERN)
    task: Literal["classification", "detection", "segmentation", "keypoint", "other"]
    format: Literal["onnx"]
    source: Source
    input: ModelInput
    preprocessing: Preprocessing
    target: Target
    calibration_set: str | None = None
    test_set: str | None = None
    """Both paths are relative to the manifest's folder."""


def load_manifest(path: Path) -> ModelManifest:
    """Validate the file, its target board and SDK, and the data set paths it names."""
    manifest = load_yaml(path, ModelManifest)
    problems = _target_problems(manifest.target)
    for field in ("calibration_set", "test_set"):
        value: str | None = getattr(manifest, field)
        if value is not None and not (path.parent / value).exists():
            problems.append(f"{field}: '{value}' does not exist")
    if problems:
        raise SchemaError(path, problems)
    return manifest


def missing_optional(manifest: ModelManifest) -> list[str]:
    """Optional parts that are absent, with what will not be possible without them."""
    notes: list[str] = []
    if manifest.calibration_set is None:
        notes.append("calibration_set: not set; needed before compiling for the accelerator")
    if manifest.test_set is None:
        notes.append("test_set: not set; accuracy cannot be measured")
    return notes


def _target_problems(target: Target) -> list[str]:
    try:
        board: BoardProfile = load_profile(target.board)
    except SchemaError as exc:
        return [f"target.board: {problem}" for problem in exc.problems]
    if target.sdk != board.reference_env.edgeai_sdk:
        return [f"target.sdk: '{target.sdk}' but {board.id} runs Edge AI SDK {board.reference_env.edgeai_sdk}"]
    return []


def _basename(url: str) -> str:
    # Split after unquoting, so an encoded slash cannot put a path in the file name.
    return PurePosixPath(unquote(urlparse(url).path)).name
