# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""What a compiled model says about images, in words. Reads outputs as the packaged applications do."""

from pathlib import Path
from typing import Any

import numpy as np

from gemlift.apps import classify, detect
from gemlift.boxes import read_boxes_labels
from gemlift.classes import best_classes, read_labels
from gemlift.model.fetch import fetched_file
from gemlift.model.manifest import ModelManifest
from gemlift.onboard.artifact import ArtifactError, read_record
from gemlift.preprocess import open_upright


def check(manifest: ModelManifest, folder: Path) -> "dict[str, Any]":
    """The artifact's record, if the manifest fits it and says how to read the outputs."""
    record = read_record(folder)
    if record["model_sha256"] != manifest.source.sha256:
        raise ArtifactError(f"{folder} was not made from the model of this manifest")
    if manifest.detection is None and manifest.classification is None:
        raise ArtifactError(f"{manifest.name}: needs the section 'detection' or 'classification'")
    return record


def image_outputs(out: Path, index: int) -> list[Any]:
    """The outputs for the image number `index`, as run_on_pc and run_on_board write them."""
    files = out.glob(f"{index:04d}-*.npy")
    return [np.load(path) for path in sorted(files, key=lambda path: int(path.stem.rpartition(".")[2]))]


def class_names(manifest: ModelManifest, models_dir: Path) -> list[str]:
    if manifest.detection:
        return list(manifest.detection.classes)
    if manifest.classification and (labels := manifest.classification.labels):
        return read_labels(fetched_file(manifest, labels, models_dir).read_text(encoding="utf-8"))
    return []


def answer(
    manifest: ModelManifest,
    record: "dict[str, Any]",
    names: list[str],
    outputs: list[Any],
    image: Path,
    min_score: float,
    drawing: "Path | None" = None,
) -> str:
    """One line for one image; for detection also a copy with boxes at `drawing`."""
    if manifest.classification:
        return classify.answer_text(best_classes(outputs, manifest.classification.output == "logits", names))
    if manifest.detection is None:
        raise ValueError("no section 'detection' or 'classification'")
    letterbox = record["preprocessing"]["resize"] == "letterbox"
    size = open_upright(str(image)).size
    found = read_boxes_labels(outputs, size, record["input"]["shape"], letterbox, manifest.detection.nms_iou)
    found = [item for item in found if item.score >= min_score]
    if drawing is not None:
        detect.draw(image, found, names, drawing)
    return detect.answer_text(found, names)
