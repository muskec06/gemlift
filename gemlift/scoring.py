# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run a manifest's test set, on the board or on this PC, and score the outputs."""

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from gemlift.accuracy import LabelError, Labels, accuracy_measurements, evaluate, read_coco
from gemlift.backends import get_backend
from gemlift.board import load_profile
from gemlift.boxes import Found, read_boxes_labels
from gemlift.model.images import image_paths, label_file
from gemlift.model.manifest import DetectionOutput, load_manifest
from gemlift.onboard.artifact import read_record
from gemlift.remote_run import input_tensors
from gemlift.report import Measurement


@dataclass(frozen=True)
class Test:
    record: "dict[str, Any]"
    detection: DetectionOutput
    images: list[Path]
    labels: Labels


def load_test(manifest_path: Path, folder: Path, models_dir: Path) -> Test:
    manifest, record = load_manifest(manifest_path), read_record(folder)
    if record["model_sha256"] != manifest.source.sha256:
        raise LabelError(f"{folder} was not made from the model of {manifest_path}")
    if manifest.test_set is None or manifest.detection is None:
        raise LabelError(f"{manifest_path}: accuracy needs the sections 'test_set' and 'detection'")
    images = image_paths(manifest_path.parent / manifest.test_set, models_dir)
    path, member = label_file(manifest_path.parent / manifest.test_set, models_dir)
    return Test(record, manifest.detection, images, read_coco(path, member, [image.name for image in images]))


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


def score_outputs(test: Test, out: Path) -> tuple[Measurement, ...]:
    letterbox = test.record["preprocessing"]["resize"] == "letterbox"
    shape = test.record["input"]["shape"]
    found: dict[str, list[Found]] = {}
    for index, image in enumerate(test.images):
        outputs = [np.load(out / f"{index:04d}-{image.stem}.{number}.npy") for number in range(2)]
        size = test.labels.sizes[image.name]
        found[image.name] = read_boxes_labels(outputs, size, shape, letterbox, test.detection.nms_iou)
    return accuracy_measurements(evaluate(found, test.labels.truths), len(test.images))
