# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Boxes from the outputs of a detection model. Used on the PC and on the board: needs only numpy."""

from collections.abc import Iterable, Sequence
from typing import Any, NamedTuple

import numpy as np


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


def read_boxes_labels(
    outputs: Sequence[Any], size: tuple[int, int], shape: Sequence[int], letterbox: bool, nms_iou: float
) -> list[Found]:
    """Outputs "boxes [n, x1 y1 x2 y2 score], labels [n]" in input pixels, back in pixels of the original image.

    The accelerator suppresses overlapping boxes, the plain model may not, so it
    is done here for both; on boxes already suppressed it changes little.
    """
    if len(outputs) != 2 or outputs[0].ndim != 2 or outputs[0].shape[1] != 5 or outputs[1].size != len(outputs[0]):
        raise ValueError(f"outputs are not boxes [n, 5] and labels [n]: {[list(o.shape) for o in outputs]}")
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
