# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run a manifest's test set, on the board or on this PC, and score the outputs."""

import hashlib
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from gemlift.accuracy import LabelError, Labels, accuracy_measurements, evaluate, read_coco, read_yolo
from gemlift.backends import get_backend
from gemlift.board import load_profile
from gemlift.boxes import read_boxes
from gemlift.classes import Guess, best_classes, read_labels
from gemlift.model.fetch import label_text
from gemlift.model.images import digest, image_paths, label_file
from gemlift.model.manifest import ModelManifest, load_manifest
from gemlift.onboard.artifact import read_record
from gemlift.remote_run import input_tensors
from gemlift.report import Measurement
from gemlift.top import top_scores, true_classes


@dataclass(frozen=True)
class Test:
    record: "dict[str, Any]"
    manifest: ModelManifest
    images: list[Path]
    truth: "Labels | list[int]"
    """Boxes for a detection model, the class of each image for a classification model."""
    names: list[str]

    @property
    def input_id(self) -> str:
        """Changes with the images, and with the classes they are sorted into."""
        images = digest(self.images)
        if isinstance(self.truth, Labels):
            return images
        return hashlib.sha256(f"{images} {self.truth}".encode()).hexdigest()


def load_test(manifest_path: Path, folder: Path, models_dir: Path) -> Test:
    manifest, record = load_manifest(manifest_path), read_record(folder)
    if record["model_sha256"] != manifest.source.sha256:
        raise LabelError(f"{folder} was not made from the model of {manifest_path}")
    if manifest.test_set is None or not (manifest.detection or manifest.classification):
        raise LabelError(f"{manifest_path}: accuracy needs 'test_set' and 'detection' or 'classification'")
    source = manifest_path.parent / manifest.test_set
    images = image_paths(source, models_dir)
    if manifest.classification:
        text = label_text(manifest, models_dir)
        return Test(record, manifest, images, true_classes(images, source, text), read_labels(text))
    if source.is_dir():
        classes = len(manifest.detection.classes) if manifest.detection else 0
        return Test(record, manifest, images, read_yolo(source, images, classes), [])
    path, member = label_file(source, models_dir)
    return Test(record, manifest, images, read_coco(path, member, [image.name for image in images]), [])


def run_on_pc(
    folder: Path, images: list[Path], out: Path, place: Literal["cpu", "emulation"], vendor_dir: Path
) -> "dict[str, Any]":
    """What run_on_board returns, as far as a PC can say it."""
    record = read_record(folder)
    backend = get_backend(load_profile(record["board"]).accelerator.backend)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gemlift-") as inputs:
        for name, tensor in input_tensors(record, images):
            np.save(Path(inputs) / name, tensor)
        runtime = backend.predict(folder, record["input"]["name"], place, Path(inputs), out, vendor_dir)
    same = {name: record[name] for name in ("name", "key", "model_sha256")}
    return {**same, "board": None, "versions": {}, "runtime": runtime, "user": "", "ran_on": place}


def score_boxes_on_pc(manifest_path: Path, models_dir: Path, vendor_dir: Path, folder: Path) -> tuple[float, str]:
    """For `tune`: mAP of a detection model in emulation."""
    test = load_test(manifest_path, folder, models_dir)
    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        run_on_pc(folder, test.images, Path(work), "emulation", vendor_dir)
        value = score_outputs(test, Path(work))[0].value
    return value, f"mAP@0.5 {value} on {len(test.images)} images"


def image_outputs(out: Path, index: int) -> list[Any]:
    """The outputs for the image number `index`, as run_on_pc and run_on_board write them."""
    files = out.glob(f"{index:04d}-*.npy")
    return [np.load(path) for path in sorted(files, key=lambda path: int(path.stem.rpartition(".")[2]))]


def score_outputs(test: Test, out: Path) -> tuple[Measurement, ...]:
    outputs = (image_outputs(out, index) for index in range(len(test.images)))
    if isinstance(test.truth, Labels):
        result = _score_boxes(test, test.truth, outputs)
    else:
        result = _score_classes(test, test.truth, outputs)
    return accuracy_measurements(result, len(test.images))


def _score_boxes(test: Test, labels: Labels, outputs: "Iterable[list[Any]]") -> dict[str, float]:
    how = test.manifest.detection
    if how is None:
        raise ValueError("no section 'detection'")
    letterbox, shape = test.record["preprocessing"]["resize"] == "letterbox", test.record["input"]["shape"]
    found = {
        image.name: read_boxes(how.format, arrays, labels.sizes[image.name], shape, letterbox, how.nms_iou)
        for image, arrays in zip(test.images, outputs, strict=True)
    }
    return evaluate(found, labels.truths)


def _score_classes(test: Test, truths: list[int], outputs: "Iterable[list[Any]]") -> dict[str, float]:
    guesses: list[list[Guess]] = []
    for arrays in outputs:
        guesses.append(best_classes(arrays, True, test.names))
        if (count := int(arrays[0].size)) <= max(truths):
            raise LabelError(f"a folder stands for class {max(truths)}, the model knows 0 to {count - 1}")
    return top_scores(guesses, truths)
