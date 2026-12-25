# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""What gemlift needs to know about one kind of model. One module per kind in this package."""

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, NamedTuple, Protocol

from gemlift.model.manifest import LabelFile, ModelManifest

Outputs = list[list[Any]]
"""The model's outputs for one image, per tile."""


@dataclass(frozen=True)
class Labelled:
    """A test set with what is on its images."""

    record: "dict[str, Any]"
    """Of the compiled model."""
    manifest: ModelManifest
    images: list[Path]
    truth: Any
    """As the task's read_labels gives it."""


class Application(NamedTuple):
    module: str
    """In gemlift/apps."""
    does: str
    settings: dict[str, Any]
    files: tuple[str, ...] = ()
    """More files of gemlift it needs on the board."""
    video: bool = True


class Task(Protocol):
    @property
    def section(self) -> str:
        """Name of the manifest section that says how to read the outputs."""
        ...

    def class_names(self, manifest: ModelManifest, models_dir: Path) -> list[str]: ...

    def answer(
        self,
        manifest: ModelManifest,
        record: "dict[str, Any]",
        names: list[str],
        outputs: Outputs,
        image: Path,
        min_score: float,
        drawing: "Path | None",
    ) -> str:
        """One line for one image. `drawing`: where to save a copy with what was found, if this kind can be drawn."""
        ...

    def read_labels(self, manifest: ModelManifest, source: Path, images: list[Path], models_dir: Path) -> Any:
        """Of the test set `source`, a folder or a list of images. LabelError if it does not fit this kind of model."""
        ...

    def score(self, test: Labelled, outputs: Iterable[Outputs]) -> dict[str, float]:
        """Metric -> value, the one that `tune` compares first."""
        ...

    def application(self, manifest: ModelManifest, models_dir: Path) -> Application: ...

    def output_kind(self, manifest: ModelManifest) -> Literal["boxes_points", "class_map"] | None:
        """For the backend's comparison with the CPU; None: it sees by the outputs what they are."""
        ...

    def label_source(self, manifest: ModelManifest) -> LabelFile | None:
        """A downloaded file with the names of the classes, to be named in the package."""
        ...
