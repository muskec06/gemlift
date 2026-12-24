# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""What a compiled model says about images, in words. Reads outputs as the packaged applications do."""

from pathlib import Path
from typing import Any

from gemlift.apps import classify, detect, segment
from gemlift.classes import best_classes, read_labels
from gemlift.classmap import read_class_map, shares
from gemlift.model.fetch import label_text
from gemlift.model.manifest import ModelManifest
from gemlift.onboard.artifact import ArtifactError, read_record
from gemlift.preprocess import open_upright
from gemlift.tiles import read_tiles


def check(manifest: ModelManifest, folder: Path) -> "dict[str, Any]":
    """The artifact's record, if the manifest fits it and says how to read the outputs."""
    record = read_record(folder)
    if record["model_sha256"] != manifest.source.sha256:
        raise ArtifactError(f"{folder} was not made from the model of this manifest")
    if not (manifest.detection or manifest.classification or manifest.segmentation):
        raise ArtifactError(f"{manifest.name}: needs the section 'detection', 'classification' or 'segmentation'")
    return record


def class_names(manifest: ModelManifest, models_dir: Path) -> list[str]:
    if section := manifest.detection or manifest.segmentation:
        return list(section.classes)
    return read_labels(label_text(manifest, models_dir))


def answer(
    manifest: ModelManifest,
    record: "dict[str, Any]",
    names: list[str],
    outputs: list[list[Any]],
    image: Path,
    min_score: float,
    drawing: "Path | None" = None,
) -> str:
    """One line for one image, from the outputs per tile. `drawing`: a copy with what was found, not for classes."""
    if manifest.classification:
        return classify.answer_text(best_classes(outputs[0], manifest.classification.output == "logits", names))
    size = open_upright(str(image)).size
    if manifest.segmentation:
        letterbox = manifest.preprocessing.resize == "letterbox"
        classes = read_class_map(outputs[0], size, manifest.input.shape, letterbox)
        if drawing is not None:
            segment.draw(image, classes, names, drawing)
        return segment.answer_text(shares(classes, names))
    how = manifest.detection
    if how is None:
        raise ValueError("needs the section 'detection', 'classification' or 'segmentation'")
    found = read_tiles(how.format, outputs, size, record, how.nms_iou, how.tiles, min_score)
    if drawing is not None:
        detect.draw(image, found, how.model_dump(mode="json"), drawing)
    return detect.answer_text(found, names)
