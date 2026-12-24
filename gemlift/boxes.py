# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Boxes from the outputs of a detection model. Used on the PC and on the board: needs only numpy."""

from collections.abc import Iterable, Sequence
from typing import Any, NamedTuple

import numpy as np

LOWEST_SCORE = 0.01
"""Rows below are not looked at: there are thousands, nearly all empty."""


class Box(NamedTuple):
    """Corners in pixels of the original image."""

    x1: float
    y1: float
    x2: float
    y2: float
    label: int


class Point(NamedTuple):
    """In pixels of the original image."""

    x: float
    y: float
    score: float


class Found(NamedTuple):
    box: Box
    score: float
    points: tuple[Point, ...] = ()
    """Such as the joints of a person, in the model's order."""


def read_boxes(
    layout: str,
    outputs: Sequence[Any],
    size: tuple[int, int],
    shape: Sequence[int],
    letterbox: bool,
    nms_iou: float,
    min_score: float = 0,
) -> list[Found]:
    """Boxes in pixels of the original image, best first.

    `layout` is the manifest's detection.format. Overlapping boxes are
    suppressed here for every layout: the accelerator may have done it already,
    then it changes little.
    """
    readers = {"yolox": lambda: _yolox(outputs, shape), "boxes_points": lambda: _boxes_points(outputs)}
    rows = readers.get(layout, lambda: _boxes_labels(outputs))()
    scale_x, scale_y = shape[3] / size[0], shape[2] / size[1]
    if letterbox:
        scale_x = scale_y = min(scale_x, scale_y)
    found = [
        Found(
            Box(x1 / scale_x, y1 / scale_y, x2 / scale_x, y2 / scale_y, int(label)),
            score,
            tuple(Point(x / scale_x, y / scale_y, sure) for x, y, sure in zip(*[iter(points)] * 3, strict=True)),
        )
        for x1, y1, x2, y2, score, label, *points in rows
        if score >= min_score  # before suppress(): a worse box never removes a better one
    ]
    return suppress(found, nms_iou)


def _boxes_labels(outputs: Sequence[Any]) -> list[list[float]]:
    """From "boxes [n, x1 y1 x2 y2 score], labels [n]" in input pixels."""
    if len(outputs) == 2 and outputs[0].ndim == 3 and len(outputs[0]) == 1:
        outputs = [outputs[0][0], outputs[1]]  # some exporters keep the batch
    if len(outputs) != 2 or outputs[0].ndim != 2 or outputs[0].shape[1] != 5 or outputs[1].size != len(outputs[0]):
        raise ValueError(f"outputs are not boxes [n, 5] and labels [n]: {[list(o.shape) for o in outputs]}")
    rows = zip(outputs[0].tolist(), outputs[1].ravel().tolist(), strict=True)
    return [[*row, label] for row, label in rows if row[4] > 0 and label >= 0]  # unused rows are filled with -1


def _boxes_points(outputs: Sequence[Any]) -> list[list[float]]:
    """From "[1, 1, n, x1 y1 x2 y2 score label and x y score per point]" in input pixels, with or without the ones."""
    columns = outputs[0].shape[-1] if len(outputs) == 1 and outputs[0].ndim >= 2 else 0
    if columns < 9 or columns % 3 or outputs[0].size != columns * outputs[0].shape[-2]:
        raise ValueError(f"output is not boxes with points [n, 6 + 3 per point]: {[list(o.shape) for o in outputs]}")
    rows = outputs[0].reshape(-1, columns).tolist()
    return [row for row in rows if row[4] > 0 and row[5] >= 0]


def _yolox(outputs: Sequence[Any], shape: Sequence[int]) -> list[list[float]]:
    """From "[1, n, center size objectness classes]", one row per cell of grids with steps of 8, 16, 32 (and 64) pixels.

    Objectness and class scores are probabilities already. The best class of a
    row counts, as in the YOLOX authors' own reading.
    """
    height, width = shape[2:]
    for steps in ((8, 16, 32), (8, 16, 32, 64)):
        cells = [(x, y, step) for step in steps for y in range(height // step) for x in range(width // step)]
        if len(outputs) == 1 and outputs[0].ndim == 3 and outputs[0].shape[:2] == (1, len(cells)):
            break
    else:
        raise ValueError(f"outputs are not YOLOX rows for {width} x {height}: {[list(o.shape) for o in outputs]}")
    rows, grid = np.asarray(outputs[0][0], dtype="float64"), np.array(cells, dtype="float64")
    if rows.shape[1] < 6:
        raise ValueError(f"YOLOX rows need 5 + classes values, got {rows.shape[1]}")
    labels = rows[:, 5:].argmax(axis=1)
    scores = rows[:, 4] * rows[:, 5:].max(axis=1)
    keep = scores >= LOWEST_SCORE
    rows, grid, step = rows[keep], grid[keep], grid[keep, 2:]
    center, half = (rows[:, :2] + grid[:, :2]) * step, np.exp(rows[:, 2:4]) * step / 2
    return np.column_stack([center - half, center + half, scores[keep], labels[keep]]).tolist()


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
