# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run a manifest's test set, on the board or on this PC, and score the outputs."""

import hashlib
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from gemlift.accuracy import LabelError, Labels, accuracy_measurements, evaluate, read_coco, read_yolo
from gemlift.backends import get_backend
from gemlift.board import load_profile
from gemlift.classes import Guess, best_classes, read_labels
from gemlift.classmap import read_class_map
from gemlift.model.fetch import label_text
from gemlift.model.images import digest, image_paths, label_file
from gemlift.model.manifest import ModelManifest, load_manifest
from gemlift.onboard.artifact import read_record
from gemlift.regions import compare_regions, read_regions
from gemlift.remote_run import input_tensors
from gemlift.report import Measurement
from gemlift.tiles import WHOLE, Tiles, parse_tiles, read_tiles
from gemlift.top import top_scores, true_classes


@dataclass(frozen=True)
class Test:
    record: "dict[str, Any]"
    manifest: ModelManifest
    images: list[Path]
    truth: "Labels | list[int] | dict[str, Any]"
    """Boxes for a detection model, the class of each image for a classification model, maps for segmentation."""
    names: list[str]

    @property
    def tiles(self) -> Tiles:
        return tiles_of(self.manifest)

    @property
    def input_id(self) -> str:
        """Changes with the images, and with the classes they are sorted into."""
        images = digest(self.images)
        if self.tiles != WHOLE:
            images = hashlib.sha256(f"{images} tiles {self.tiles}".encode()).hexdigest()
        if not isinstance(self.truth, list):
            return images
        return hashlib.sha256(f"{images} {self.truth}".encode()).hexdigest()


def tiles_of(manifest: ModelManifest) -> Tiles:
    return manifest.detection.tiles if manifest.detection else WHOLE


def with_tiles(manifest: ModelManifest, tiles: "str | None") -> ModelManifest:
    """The manifest with other tiles, given as on the command line; None: as it is."""
    if tiles is None:
        return manifest
    if manifest.detection is None:
        raise ValueError(f"{manifest.name}: tiles are for detection models")
    detection = manifest.detection.model_copy(update={"tiles": parse_tiles(tiles)})
    return manifest.model_copy(update={"detection": detection})


def load_test(manifest_path: Path, folder: Path, models_dir: Path, tiles: "str | None" = None) -> Test:
    manifest, record = with_tiles(load_manifest(manifest_path), tiles), read_record(folder)
    if record["model_sha256"] != manifest.source.sha256:
        raise LabelError(f"{folder} was not made from the model of {manifest_path}")
    if manifest.test_set is None or not (manifest.detection or manifest.classification or manifest.segmentation):
        needed = "'detection', 'classification' or 'segmentation'"
        raise LabelError(f"{manifest_path}: accuracy needs 'test_set' and {needed}")
    source = manifest_path.parent / manifest.test_set
    images = image_paths(source, models_dir)
    if manifest.classification:
        text = label_text(manifest, models_dir)
        return Test(record, manifest, images, true_classes(images, source, text), read_labels(text))
    if source.is_dir():
        if manifest.segmentation or (manifest.detection and manifest.detection.points):
            raise LabelError(
                f"{source}: accuracy of points and of segmentation needs a list of images with COCO labels"
            )
        classes = len(manifest.detection.classes) if manifest.detection else 0
        return Test(record, manifest, images, read_yolo(source, images, classes), [])
    path, member = label_file(source, models_dir)
    if section := manifest.segmentation:
        regions = read_regions(path, member, [image.name for image in images], section.classes)
        return Test(record, manifest, images, regions, [])
    return Test(record, manifest, images, read_coco(path, member, [image.name for image in images]), [])


def run_on_pc(
    folder: Path,
    images: list[Path],
    out: Path,
    place: Literal["cpu", "emulation"],
    vendor_dir: Path,
    tiles: Tiles = WHOLE,
) -> "dict[str, Any]":
    """What run_on_board returns, as far as a PC can say it."""
    record = read_record(folder)
    backend = get_backend(load_profile(record["board"]).accelerator.backend)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gemlift-") as inputs:
        for name, tensor in input_tensors(record, images, tiles):
            np.save(Path(inputs) / name, tensor)
        runtime = backend.predict(folder, record["input"]["name"], place, Path(inputs), out, vendor_dir)
    same = {name: record[name] for name in ("name", "key", "model_sha256")}
    return {**same, "board": None, "versions": {}, "runtime": runtime, "user": "", "ran_on": place}


def score_on_pc(manifest_path: Path, models_dir: Path, vendor_dir: Path, folder: Path) -> tuple[float, str]:
    """For `tune`: the first metric of `accuracy` in emulation."""
    test = load_test(manifest_path, folder, models_dir)
    with tempfile.TemporaryDirectory(prefix="gemlift-") as work:
        run_on_pc(folder, test.images, Path(work), "emulation", vendor_dir, test.tiles)
        first = score_outputs(test, Path(work))[0]
    return first.value, f"{first.metric} {first.value} on {len(test.images)} images"


def tile_outputs(out: Path, index: int, tiles: Tiles) -> list[list[Any]]:
    """The outputs for each tile of the image number `index`."""
    count = tiles[0] * tiles[1]
    return [image_outputs(out, number) for number in range(index * count, (index + 1) * count)]


def image_outputs(out: Path, index: int) -> list[Any]:
    """The outputs for the input number `index`, as run_on_pc and run_on_board write them."""
    files = out.glob(f"{index:04d}-*.npy")
    return [np.load(path) for path in sorted(files, key=lambda path: int(path.stem.rpartition(".")[2]))]


def score_outputs(test: Test, out: Path) -> tuple[Measurement, ...]:
    outputs = (tile_outputs(out, index, test.tiles) for index in range(len(test.images)))
    if isinstance(test.truth, Labels):
        result = _score_boxes(test, test.truth, outputs)
    elif isinstance(test.truth, dict):
        result = _score_regions(test, test.truth, outputs)
    else:
        result = _score_classes(test, test.truth, outputs)
    return accuracy_measurements(result, len(test.images))


def _score_boxes(test: Test, labels: Labels, outputs: "Iterable[list[list[Any]]]") -> dict[str, float]:
    how = test.manifest.detection
    if how is None:
        raise ValueError("no section 'detection'")
    found = {
        image.name: read_tiles(how.format, arrays, labels.sizes[image.name], test.record, how.nms_iou, test.tiles)
        for image, arrays in zip(test.images, outputs, strict=True)
    }
    return evaluate(found, labels.truths, points=bool(how.points))


def _score_regions(test: Test, truths: "dict[str, Any]", outputs: "Iterable[list[list[Any]]]") -> dict[str, float]:
    section, how = test.manifest.segmentation, test.manifest.preprocessing
    if section is None:
        raise ValueError("no section 'segmentation'")

    def pairs() -> "Iterator[tuple[Any, Any]]":
        for image, (arrays,) in zip(test.images, outputs, strict=True):
            real = truths[image.name]
            size = real.shape[1], real.shape[0]
            yield read_class_map(arrays, size, test.manifest.input.shape, how.resize == "letterbox"), real

    return compare_regions(pairs(), len(section.classes))


def _score_classes(test: Test, truths: list[int], outputs: "Iterable[list[list[Any]]]") -> dict[str, float]:
    guesses: list[list[Guess]] = []
    for (arrays,) in outputs:
        guesses.append(best_classes(arrays, True, test.names))
        if (count := int(arrays[0].size)) <= max(truths):
            raise LabelError(f"a folder stands for class {max(truths)}, the model knows 0 to {count - 1}")
    return top_scores(guesses, truths)
