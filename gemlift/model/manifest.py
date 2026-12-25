# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Schema and loader for gemlift.yaml."""

from pathlib import Path, PurePosixPath
from typing import Annotated, Literal
from urllib.parse import unquote, urlparse

from pydantic import Field, PositiveInt, field_validator, model_validator

from gemlift.board import BoardProfile, load_profile
from gemlift.schema import SchemaError, Strict, load_yaml

NAME_PATTERN = r"^[a-z0-9]+([._-][a-z0-9]+)*$"


class RemoteFile(Strict):
    url: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        parts = urlparse(value)
        if parts.scheme not in ("https", "file") or (parts.scheme == "https" and not parts.netloc):
            raise ValueError("must be an https:// or file:// URL")
        if not _basename(value):
            raise ValueError("must point to a file")
        return value

    @property
    def filename(self) -> str:
        return _basename(self.url)


class Source(RemoteFile):
    license: str = Field(min_length=1)
    """SPDX id of the model file's license, or a short name if it has none."""

    @field_validator("url")
    @classmethod
    def _check_onnx(cls, value: str) -> str:
        if not _basename(value).endswith(".onnx"):
            raise ValueError("must point to a .onnx file")
        return value


class CompileSettings(Strict):
    """Extra settings for the board's compiler, passed on as they are. Names are the vendor's."""

    options: dict[str, str | int | float] = Field(default_factory=dict[str, str | int | float])
    files: dict[str, RemoteFile] = Field(default_factory=dict[str, RemoteFile])
    """Option name -> a file the option points to."""
    cpu_from: tuple[str, ...] = ()
    """Names of nodes that stay on the CPU, with all nodes that use their results."""
    outputs: tuple[str, ...] = ()
    """Tensors inside the model to give out in place of its own outputs; what only those needed is left out."""


TileCount = Annotated[int, Field(ge=1, le=8)]


class BoxLimits(Strict):
    """What the accelerator's own step for boxes keeps. Set them to what the plain model does, or the two differ."""

    min_score: float = Field(gt=0, lt=1)
    candidates: int = Field(gt=0)
    """Best boxes looked at, before overlapping ones are dropped."""


class DetectionOutput(Strict):
    """How to read the outputs of a detection model."""

    format: Literal["boxes_labels", "yolox", "boxes_points"]
    """boxes_labels: two outputs, boxes [n, x1 y1 x2 y2 score] in input pixels and labels [n].
    yolox: the output of the YOLOX authors' models, [1, n, 5 + classes], not decoded.
    boxes_points: one output [n, x1 y1 x2 y2 score label, then x y score per point], in input pixels.
    """
    nms_iou: float = Field(gt=0, le=1)
    """Boxes of one class that overlap more than this count as one."""
    tiles: tuple[TileCount, TileCount] = (1, 1)
    """Columns and rows the image is cut into, each run on its own: finds smaller objects, takes longer."""
    accelerator: BoxLimits | None = None
    """For models whose boxes the accelerator picks out itself; without it the vendor file's limits hold."""
    classes: tuple[str, ...] = ()
    """Name of each label, in order."""
    points: tuple[str, ...] = ()
    """For boxes_points: name of each point, in order."""
    lines: tuple[tuple[str, str], ...] = ()
    """Points to join in drawings, by name."""

    @model_validator(mode="after")
    def _points_fit(self) -> "DetectionOutput":
        if (self.format == "boxes_points") != bool(self.points):
            raise ValueError("points: needed for format boxes_points, and only there")
        if unknown := sorted({name for line in self.lines for name in line} - set(self.points)):
            raise ValueError(f"lines: not in points: {', '.join(unknown)}")
        return self


class LabelFile(RemoteFile):
    """Text file with one class per line, in the order of the model's output."""

    license: str = Field(min_length=1)


class ClassificationOutput(Strict):
    """How to read the output of a classification model: one score per class."""

    output: Literal["logits", "probabilities"]
    """Logits: the model does not end in a softmax."""
    labels: LabelFile | None = None


class SegmentationOutput(Strict):
    """A class for each pixel. One output: the classes [1, 1, h, w], or a score per class [1, n, h, w]."""

    classes: tuple[str, ...] = Field(min_length=2)
    """Name of each class, in order. The first one is the background."""


class DepthOutput(Strict):
    """How near each pixel is, without a unit. One output: [1, h, w] or [1, 1, h, w]."""

    larger: Literal["near", "far"]
    """What a larger number means. near: the model gives 1 / distance, as MiDaS does."""


class AnomalyOutput(Strict):
    """Images are compared with photos of good parts. The outputs are feature maps, see compile.outputs."""

    false_alarms: float = Field(default=0.1, gt=0, lt=0.5)
    """Share of the good photos that may lie beyond the limit. Less finds fewer odd ones."""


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
    antialias: bool = True
    """How images are made smaller. True: as Pillow and torchvision do. False: as OpenCV does, for models trained so."""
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
    task: Literal["classification", "detection", "segmentation", "keypoint", "depth", "anomaly", "other"]
    format: Literal["onnx"]
    source: Source
    input: ModelInput
    preprocessing: Preprocessing
    target: Target
    compile: CompileSettings = CompileSettings()
    detection: DetectionOutput | None = None
    classification: ClassificationOutput | None = None
    segmentation: SegmentationOutput | None = None
    depth: DepthOutput | None = None
    anomaly: AnomalyOutput | None = None
    calibration_set: str | None = None
    test_set: str | None = None
    """Folder of images, or a YAML list of images to download. Relative to the manifest's folder."""

    @model_validator(mode="after")
    def _distinct(self) -> "ModelManifest":
        names = [file.filename for file in self.files]
        if len(set(names)) < len(names):
            raise ValueError("source, labels and compile.files must have different file names")
        fits = "keypoint" if self.detection and self.detection.points else "detection"
        for section, task in (
            ("detection", fits),
            ("classification", "classification"),
            ("segmentation", "segmentation"),
            ("depth", "depth"),
            ("anomaly", "anomaly"),
        ):
            if getattr(self, section) and self.task != task:
                raise ValueError(f"{section}: only for models with task: {task}")
        shape = self.input.shape
        if (self.calibration_set or self.test_set) and (len(shape) != 4 or shape[0] != 1 or shape[1] not in (1, 3)):
            raise ValueError("calibration_set and test_set need input.shape [1, 1 or 3, height, width]")
        if both := sorted(set(self.compile.options) & set(self.compile.files)):
            raise ValueError(f"in both compile.options and compile.files: {', '.join(both)}")
        return self

    @property
    def files(self) -> list[RemoteFile]:
        """All files to download for the model itself."""
        labels = self.classification.labels if self.classification else None
        return [self.source, *self.compile.files.values(), *([labels] if labels else [])]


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
