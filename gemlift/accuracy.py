# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Accuracy of a detection model against a labelled image set.

`evaluate` follows the COCO rules (pycocotools, bbox, all areas, 100 boxes per
image and class, more if an image has more objects); tests/test_accuracy.py holds values computed with pycocotools.
"""

import json
import zipfile
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from gemlift.boxes import Box, Found, overlaps
from gemlift.preprocess import open_upright
from gemlift.report import Measurement

IOU_LEVELS = tuple(round(0.5 + 0.05 * step, 2) for step in range(10))
RECALL_POINTS = np.linspace(0, 1, 101)
MAX_BOXES = 100
MAX_BOXES_CROWDED = 1000
"""COCO's limit would make a full score impossible where an image has more objects than that."""
MAX_PEOPLE = 20
"""COCO's limit per image for people with joints."""
JOINT_SIGMAS = (26, 25, 25, 35, 35, 79, 79, 72, 72, 62, 62, 107, 107, 87, 87, 89, 89)
"""COCO's 17 joints in COCO's order: how far apart people place each one, in thousandths of the person's size."""


class LabelError(Exception):
    """The label file does not fit the images."""


class Truth(NamedTuple):
    box: Box
    crowd: bool
    """A group drawn as one box: finding it is neither right nor wrong."""
    points: tuple[tuple[float, float, int], ...] = ()
    """x, y and COCO's 0 not labelled, 1 hidden, 2 visible."""
    area: float = 0

    @property
    def without_points(self) -> bool:
        return self.crowd or not any(seen for _, _, seen in self.points)


class Labels(NamedTuple):
    truths: dict[str, list[Truth]]
    """By image file name."""
    sizes: dict[str, tuple[int, int]]
    """Width, height."""


def read_coco(path: Path, member: str | None, images: Sequence[str]) -> Labels:
    """COCO instances JSON, or `member` of a zip. Class n is the n-th category by id, as detection models count."""
    if member is None:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    else:
        with zipfile.ZipFile(path) as archive:
            data = json.loads(archive.read(member))
    label = {category: index for index, category in enumerate(sorted(c["id"] for c in data["categories"]))}
    wanted = set(images)
    entries = {entry["id"]: entry for entry in data["images"] if entry["file_name"] in wanted}
    if missing := sorted(wanted - {entry["file_name"] for entry in entries.values()}):
        raise LabelError(f"{path}: no entry for {len(missing)} images, first: {missing[0]}")
    truths: dict[str, list[Truth]] = {name: [] for name in images}
    for note in data["annotations"]:
        if note["image_id"] in entries:
            x, y, width, height = note["bbox"]
            box = Box(x, y, x + width, y + height, label[note["category_id"]])
            points = tuple(zip(*[iter(note.get("keypoints", ()))] * 3, strict=True))
            truth = Truth(box, bool(note.get("iscrowd", 0)), points, note.get("area", 0))
            truths[entries[note["image_id"]]["file_name"]].append(truth)
    return Labels(truths, {e["file_name"]: (e["width"], e["height"]) for e in entries.values()})


def read_yolo(source: Path, images: Sequence[Path], classes: int) -> Labels:
    """One text file per image, `class x y width height` per line: center and size as shares of the image.

    Looked for next to the image, in the folders of `source`, and under
    `labels/` where the image is under `images/`. An image without a file has no
    objects, as usual for this format. `classes`: how many there are, 0 if unknown.
    """
    folders = [source, *sorted(path for path in source.iterdir() if path.is_dir())]
    truths: dict[str, list[Truth]] = {}
    sizes: dict[str, tuple[int, int]] = {}
    found = 0
    for image in images:
        if image.name in truths:
            raise LabelError(f"{source}: two images are called {image.name}")
        places = [image.parent, _labels_twin(image.parent), *folders]
        files = [file for place in places if (file := place / f"{image.stem}.txt").is_file()]
        width, height = sizes[image.name] = open_upright(str(image)).size
        lines = files[0].read_text(encoding="utf-8").splitlines() if files else []
        truths[image.name] = [_yolo_box(files[0], line, width, height, classes) for line in lines if line.strip()]
        found += bool(files)
    if not found:
        raise LabelError(f"{source}: no labels; needs a text file with the same name for each image")
    return Labels(truths, sizes)


def _labels_twin(folder: Path) -> Path:
    """a/images/val -> a/labels/val; the same folder if no part is called images."""
    parts = list(folder.parts)
    if "images" in parts:
        parts[len(parts) - 1 - parts[::-1].index("images")] = "labels"
    return Path(*parts)


def _yolo_box(file: Path, line: str, width: int, height: int, classes: int) -> Truth:
    try:
        label, x, y, w, h = (float(value) for value in line.split())
    except ValueError as exc:
        raise LabelError(f"{file}: '{line[:60]}' is not 'class x y width height'") from exc
    if not all(0 <= value <= 1 for value in (x, y, w, h)):
        raise LabelError(f"{file}: '{line[:60]}': values must be shares of the image, 0 to 1")
    if label < 0 or label != int(label) or (classes and label >= classes):
        raise LabelError(
            f"{file}: class {line.split()[0]}, the model has 0 to {classes - 1}"
            if classes
            else f"{file}: class {line.split()[0]}"
        )
    box = Box((x - w / 2) * width, (y - h / 2) * height, (x + w / 2) * width, (y + h / 2) * height, int(label))
    return Truth(box, crowd=False)


def evaluate(
    found: Mapping[str, Sequence[Found]], truths: Mapping[str, Sequence[Truth]], points: bool = False
) -> dict[str, float]:
    """map_50 and map_50_95: mean over classes that occur in `truths`. Both mappings have the same images.

    `points`: judge joints instead of boxes, by COCO's object keypoint similarity
    (pycocotools, keypoints, all areas): pose_map_50 and pose_map_50_95.
    """
    if set(found) != set(truths):
        raise LabelError("found and labelled images differ")
    images = sorted(truths)
    classes = sorted({truth.box.label for name in images for truth in truths[name] if not _ignored(truth, points)})
    if not classes:
        raise LabelError("no labelled objects in these images")
    precision = np.array([_class_precision(label, images, found, truths, points) for label in classes])
    name = "pose_map" if points else "map"
    return {f"{name}_50": float(precision[:, 0].mean()), f"{name}_50_95": float(precision.mean())}


def _ignored(truth: Truth, points: bool) -> bool:
    return truth.without_points if points else truth.crowd


def _class_precision(
    label: int,
    images: Sequence[str],
    found: Mapping[str, Sequence[Found]],
    truths: Mapping[str, Sequence[Truth]],
    points: bool,
) -> list[float]:
    """Average precision of one class per IoU level."""
    most = max(sum(item.box.label == label and not item.crowd for item in truths[name]) for name in images)
    limit = MAX_PEOPLE if points else MAX_BOXES if most <= MAX_BOXES else MAX_BOXES_CROWDED
    scores: list[float] = []
    hits: dict[float, list[bool | None]] = defaultdict(list)
    objects = 0
    for name in images:
        mine = sorted((item for item in found[name] if item.box.label == label), key=lambda item: -item.score)
        mine = mine[:limit]
        real = sorted(
            (item for item in truths[name] if item.box.label == label), key=lambda item: _ignored(item, points)
        )
        ignored, crowd = [_ignored(item, points) for item in real], [item.crowd for item in real]
        objects += ignored.count(False)
        scores += [item.score for item in mine]
        matrix = _joints_alike(mine, real) if points else overlaps([m.box for m in mine], [r.box for r in real], crowd)
        for level in IOU_LEVELS:
            hits[level] += _match(matrix, ignored, crowd, level)
    order: list[int] = np.argsort(-np.array(scores), kind="stable").tolist()
    return [_average_precision([hits[level][index] for index in order], objects) for level in IOU_LEVELS]


def _joints_alike(found: Sequence[Found], real: Sequence[Truth]) -> Any:
    """COCO's similarity, 0 to 1: how near the joints are, for the size of the person and the kind of joint."""
    matrix = np.zeros((len(found), len(real)))
    spread = (2 * np.array(JOINT_SIGMAS) / 1000) ** 2
    for column, truth in enumerate(real):
        for row, item in enumerate(found):
            if len(item.points) != len(JOINT_SIGMAS) or len(truth.points) != len(JOINT_SIGMAS):
                raise LabelError("accuracy of points: only for COCO's 17 joints of a person")
            mine, labelled = np.array(item.points)[:, :2], np.array(truth.points, dtype="float64")
            seen = labelled[:, 2] > 0
            if seen.any():
                off = mine - labelled[:, :2]
            else:  # as pycocotools: how far outside of three times the box
                x1, y1, x2, y2 = truth.box[:4]
                low, high = np.array([2 * x1 - x2, 2 * y1 - y2]), np.array([2 * x2 - x1, 2 * y2 - y1])
                off, seen = np.maximum(0, low - mine) + np.maximum(0, mine - high), np.ones_like(seen)
            error = (off**2).sum(axis=1) / spread / (truth.area + np.spacing(1)) / 2
            matrix[row, column] = np.exp(-error[seen]).mean()
    return matrix


def _match(matrix: Any, ignored: Sequence[bool], crowd: Sequence[bool], level: float) -> list[bool | None]:
    """Per box, best first: right, wrong, or None if it does not count (inside a crowd, no joints labelled)."""
    taken: set[int] = set()
    result: list[bool | None] = []
    for row in matrix:
        best, best_overlap = -1, min(level, 1 - 1e-10)
        for index, overlap in enumerate(row):
            if index in taken and not crowd[index]:
                continue
            if best >= 0 and not ignored[best] and ignored[index]:
                break  # these come last and never beat a real object
            if overlap >= best_overlap:
                best, best_overlap = index, overlap
        if best >= 0:
            taken.add(best)
        result.append(None if best >= 0 and ignored[best] else best >= 0)
    return result


def _average_precision(hits: Sequence[bool | None], objects: int) -> float:
    """Precision at 101 recall points, each the best at that recall or higher."""
    counted = np.array([hit for hit in hits if hit is not None], dtype="float64")
    if not counted.size:
        return 0.0
    right = np.cumsum(counted)
    precision = right / np.arange(1, counted.size + 1)
    precision = np.maximum.accumulate(precision[::-1])[::-1]
    at = np.searchsorted(right / objects, RECALL_POINTS, side="left")
    return float(np.append(precision, 0.0)[at].mean())


def accuracy_measurements(result: Mapping[str, float], images: int) -> tuple[Measurement, ...]:
    return tuple(
        Measurement(metric=name, value=round(value, 4), unit="ratio", samples=images) for name, value in result.items()
    )
