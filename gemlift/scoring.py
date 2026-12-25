# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Run a manifest's test set, on the board or on this PC, and score the outputs."""

import hashlib
import tempfile
from pathlib import Path
from typing import Any, Literal

import numpy as np

from gemlift.accuracy import LabelError, accuracy_measurements
from gemlift.backends import get_backend
from gemlift.board import load_profile
from gemlift.model.images import digest, image_paths
from gemlift.model.manifest import ModelManifest, load_manifest
from gemlift.onboard.artifact import read_record
from gemlift.remote_run import input_tensors
from gemlift.report import Measurement
from gemlift.tasks import Labelled, task_of
from gemlift.tiles import WHOLE, Tiles, parse_tiles


class Test(Labelled):
    @property
    def tiles(self) -> Tiles:
        return tiles_of(self.manifest)

    @property
    def input_id(self) -> str:
        """Changes with the images, and with the classes they are sorted into."""
        images = digest(self.images)
        if self.tiles != WHOLE:
            images = hashlib.sha256(f"{images} tiles {self.tiles}".encode()).hexdigest()
        truth: Any = self.truth
        if isinstance(truth, list):
            images = hashlib.sha256(f"{images} {truth}".encode()).hexdigest()
        return images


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
    task = task_of(manifest)
    if manifest.test_set is None:
        raise LabelError(f"{manifest_path}: accuracy needs 'test_set'")
    source = manifest_path.parent / manifest.test_set
    images = image_paths(source, models_dir)
    return Test(record, manifest, images, task.read_labels(manifest, source, images, models_dir))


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
    return accuracy_measurements(task_of(test.manifest).score(test, outputs), len(test.images))
