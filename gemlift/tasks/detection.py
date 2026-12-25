# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Boxes around objects, also with points such as a person's joints."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any, Literal

from gemlift.accuracy import LabelError, Labels, evaluate, read_coco, read_yolo
from gemlift.apps import detect
from gemlift.model.images import label_file
from gemlift.model.manifest import DetectionOutput, ModelManifest
from gemlift.preprocess import open_upright
from gemlift.tasks.base import Application, Labelled, Outputs
from gemlift.tiles import read_tiles

FILES = ("classes.py", "apps/second.py")


class Detection:
    section = "detection"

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
        how, size = _how(manifest), open_upright(str(image)).size
        found = read_tiles(how.format, outputs, size, record, how.nms_iou, how.tiles, min_score)
        if drawing is not None:
            detect.draw(image, found, how.model_dump(mode="json"), drawing)
        return detect.answer_text(found, names)

    def read_labels(self, manifest: ModelManifest, source: Path, images: list[Path], models_dir: Path) -> Labels:
        how = _how(manifest)
        if source.is_dir():
            if how.points:
                raise LabelError(f"{source}: accuracy of points needs a list of images with COCO labels")
            return read_yolo(source, images, len(how.classes))
        path, member = label_file(source, models_dir)
        return read_coco(path, member, [image.name for image in images])

    def score(self, test: Labelled, outputs: Iterable[Outputs]) -> dict[str, float]:
        how, labels = _how(test.manifest), test.truth
        found = {
            image.name: read_tiles(how.format, arrays, labels.sizes[image.name], test.record, how.nms_iou, how.tiles)
            for image, arrays in zip(test.images, outputs, strict=True)
        }
        return evaluate(found, labels.truths, points=bool(how.points))

    def application(self, manifest: ModelManifest, models_dir: Path) -> Application:
        return Application("detect", "Finds objects in images", _how(manifest).model_dump(mode="json"), FILES)

    def output_kind(self, manifest: ModelManifest) -> Literal["boxes_points"] | None:
        return "boxes_points" if _how(manifest).points else None

    def label_source(self, manifest: ModelManifest) -> None:
        return None


def _how(manifest: ModelManifest) -> DetectionOutput:
    if manifest.detection is None:
        raise ValueError(f"{manifest.name}: no section 'detection'")
    return manifest.detection
