# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Accuracy of a detection model against a labelled image set.

`evaluate` follows the COCO rules (pycocotools, bbox, all areas, 100 boxes per
image and class); tests/test_accuracy.py holds values computed with pycocotools.
"""

import json
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from gemlift.report import Measurement

IOU_LEVELS = tuple(round(0.5 + 0.05 * step, 2) for step in range(10))
RECALL_POINTS = np.linspace(0, 1, 101)
MAX_BOXES = 100


class LabelError(Exception):
    """The label file does not fit the images."""


class Box(NamedTuple):
    """Corners in pixels of the original image."""

    x1: float
    y1: float
    x2: float
    y2: float
    label: int


class Found(NamedTuple):
    box: Box
    score: float


class Truth(NamedTuple):
    box: Box
    crowd: bool
    """A group drawn as one box: finding it is neither right nor wrong."""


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
            truths[entries[note["image_id"]]["file_name"]].append(Truth(box, bool(note.get("iscrowd", 0))))
    return Labels(truths, {e["file_name"]: (e["width"], e["height"]) for e in entries.values()})


def read_boxes_labels(
    outputs: Sequence[Any], size: tuple[int, int], shape: Sequence[int], letterbox: bool, nms_iou: float
) -> list[Found]:
    """Outputs "boxes [n, x1 y1 x2 y2 score], labels [n]" in input pixels, back in pixels of the original image.

    The accelerator suppresses overlapping boxes, the plain model may not, so it
    is done here for both; on boxes already suppressed it changes little.
    """
    if len(outputs) != 2 or outputs[0].ndim != 2 or outputs[0].shape[1] != 5 or outputs[1].size != len(outputs[0]):
        raise LabelError(f"outputs are not boxes [n, 5] and labels [n]: {[list(o.shape) for o in outputs]}")
    scale_x, scale_y = shape[3] / size[0], shape[2] / size[1]
    if letterbox:
        scale_x = scale_y = min(scale_x, scale_y)
    found: list[Found] = []
    for (x1, y1, x2, y2, score), label in zip(outputs[0].tolist(), outputs[1].ravel().tolist(), strict=True):
        if score > 0 and label >= 0:  # the accelerator fills unused rows with -1
            found.append(Found(Box(x1 / scale_x, y1 / scale_y, x2 / scale_x, y2 / scale_y, int(label)), score))
    return suppress(found, nms_iou)


def suppress(found: Iterable[Found], iou: float) -> list[Found]:
    """Per class, keep the best box and drop those overlapping it more than `iou`."""
    kept: list[Found] = []
    for candidate in sorted(found, key=lambda item: -item.score):
        same = [other.box for other in kept if other.box.label == candidate.box.label]
        if not same or overlaps([candidate.box], same, [False] * len(same)).max() <= iou:
            kept.append(candidate)
    return kept


def overlaps(boxes: Sequence[Box], others: Sequence[Box], crowd: Sequence[bool]) -> Any:
    """IoU matrix; against a crowd box, the share of the box that lies inside it."""
    a = np.array([box[:4] for box in boxes], dtype="float64").reshape(-1, 1, 4)
    b = np.array([box[:4] for box in others], dtype="float64").reshape(1, -1, 4)
    sides = np.minimum(a[..., 2:], b[..., 2:]) - np.maximum(a[..., :2], b[..., :2])
    shared = np.prod(np.clip(sides, 0, None), axis=-1)
    area_a, area_b = (np.prod(m[..., 2:] - m[..., :2], axis=-1) for m in (a, b))
    union = np.where(np.array(crowd, dtype=bool), area_a, area_a + area_b - shared)
    return np.divide(shared, union, out=np.zeros_like(shared), where=union > 0)


def evaluate(found: Mapping[str, Sequence[Found]], truths: Mapping[str, Sequence[Truth]]) -> dict[str, float]:
    """map_50 and map_50_95: mean over classes that occur in `truths`. Both mappings have the same images."""
    if set(found) != set(truths):
        raise LabelError("found and labelled images differ")
    images = sorted(truths)
    classes = sorted({truth.box.label for name in images for truth in truths[name] if not truth.crowd})
    if not classes:
        raise LabelError("no labelled objects in these images")
    precision = np.array([_class_precision(label, images, found, truths) for label in classes])
    return {"map_50": float(precision[:, 0].mean()), "map_50_95": float(precision.mean())}


def _class_precision(
    label: int, images: Sequence[str], found: Mapping[str, Sequence[Found]], truths: Mapping[str, Sequence[Truth]]
) -> list[float]:
    """Average precision of one class per IoU level."""
    scores: list[float] = []
    hits: dict[float, list[bool | None]] = defaultdict(list)
    objects = 0
    for name in images:
        mine = sorted((item for item in found[name] if item.box.label == label), key=lambda item: -item.score)
        mine = mine[:MAX_BOXES]
        real = sorted((item for item in truths[name] if item.box.label == label), key=lambda item: item.crowd)
        objects += sum(not item.crowd for item in real)
        scores += [item.score for item in mine]
        matrix = overlaps([m.box for m in mine], [r.box for r in real], [r.crowd for r in real])
        for level in IOU_LEVELS:
            hits[level] += _match(matrix, [r.crowd for r in real], level)
    order: list[int] = np.argsort(-np.array(scores), kind="stable").tolist()
    return [_average_precision([hits[level][index] for index in order], objects) for level in IOU_LEVELS]


def _match(matrix: Any, crowd: Sequence[bool], level: float) -> list[bool | None]:
    """Per box, best first: right, wrong, or None if it does not count (inside a crowd)."""
    taken: set[int] = set()
    result: list[bool | None] = []
    for row in matrix:
        best, best_overlap = -1, min(level, 1 - 1e-10)
        for index, overlap in enumerate(row):
            if index in taken and not crowd[index]:
                continue
            if best >= 0 and not crowd[best] and crowd[index]:
                break  # crowds come last and never beat a real object
            if overlap >= best_overlap:
                best, best_overlap = index, overlap
        if best >= 0:
            taken.add(best)
        result.append(None if best >= 0 and crowd[best] else best >= 0)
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
