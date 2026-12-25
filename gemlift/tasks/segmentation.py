# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""A class for each pixel."""

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, Literal

from gemlift.accuracy import LabelError
from gemlift.apps import segment
from gemlift.classmap import read_class_map, shares
from gemlift.model.images import label_file
from gemlift.model.manifest import ModelManifest, SegmentationOutput
from gemlift.preprocess import open_upright
from gemlift.regions import compare_regions, read_regions
from gemlift.tasks.base import Application, Labelled, Outputs


class Segmentation:
    section = "segmentation"

    def class_names(self, manifest: ModelManifest, models_dir: Path) -> list[str]:
        return list(_how(manifest).classes)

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
        classes = _class_map(manifest, outputs, open_upright(str(image)).size)
        if drawing is not None:
            segment.draw(image, classes, names, drawing)
        return segment.answer_text(shares(classes, names))

    def read_labels(
        self, manifest: ModelManifest, source: Path, images: list[Path], models_dir: Path
    ) -> "dict[str, Any]":
        if source.is_dir():
            raise LabelError(f"{source}: accuracy of segmentation needs a list of images with COCO labels")
        path, member = label_file(source, models_dir)
        return read_regions(path, member, [image.name for image in images], _how(manifest).classes)

    def score(self, test: Labelled, outputs: Iterable[Outputs]) -> dict[str, float]:
        def pairs() -> "Iterator[tuple[Any, Any]]":
            for image, arrays in zip(test.images, outputs, strict=True):
                real = test.truth[image.name]
                yield _class_map(test.manifest, arrays, (real.shape[1], real.shape[0])), real

        return compare_regions(pairs(), len(_how(test.manifest).classes))

    def application(self, manifest: ModelManifest, models_dir: Path) -> Application:
        does = "Says what each pixel of images belongs to"
        return Application("segment", does, _how(manifest).model_dump(mode="json"), ("classmap.py",))

    def output_kind(self, manifest: ModelManifest) -> Literal["class_map"]:
        return "class_map"

    def label_source(self, manifest: ModelManifest) -> None:
        return None


def _how(manifest: ModelManifest) -> SegmentationOutput:
    if manifest.segmentation is None:
        raise ValueError(f"{manifest.name}: no section 'segmentation'")
    return manifest.segmentation


def _class_map(manifest: ModelManifest, outputs: Outputs, size: tuple[int, int]) -> Any:
    return read_class_map(outputs[0], size, manifest.input.shape, manifest.preprocessing.resize == "letterbox")
