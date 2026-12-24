# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""Accuracy of a segmentation model against the outlines in COCO labels."""

import json
import zipfile
from collections.abc import Iterable, Sequence
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from gemlift.accuracy import LabelError
from gemlift.classmap import BACKGROUND

IGNORED = 255
"""Pixels that belong to two objects; as in torchvision, whose rules for COCO these are."""


def read_regions(path: Path, member: str | None, images: Sequence[str], classes: Sequence[str]) -> dict[str, Any]:
    """The class of each pixel by image file name. What the model does not know is background; groups are left out."""
    if member is None:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    else:
        with zipfile.ZipFile(path) as archive:
            data = json.loads(archive.read(member))
    ids = {entry["name"]: entry["id"] for entry in data["categories"]}
    if unknown := [name for name in classes[1:] if name not in ids]:
        raise LabelError(f"{path}: has no class {', '.join(unknown)}")
    label = {ids[name]: number for number, name in enumerate(classes) if number != BACKGROUND}
    wanted = set(images)
    entries = {entry["id"]: entry for entry in data["images"] if entry["file_name"] in wanted}
    if missing := wanted - {entry["file_name"] for entry in entries.values()}:
        raise LabelError(f"{path}: no labels for {', '.join(sorted(missing))}")
    maps = {i: np.full((entry["height"], entry["width"]), BACKGROUND, "uint8") for i, entry in entries.items()}
    for note in data["annotations"]:
        if note["image_id"] in maps and note["category_id"] in label and not note.get("iscrowd"):
            pixels = maps[note["image_id"]]
            inside = np.zeros(pixels.shape, dtype=bool)
            for outline in note["segmentation"]:
                inside |= filled(outline, pixels.shape)
            taken = pixels != BACKGROUND
            pixels[inside & ~taken] = label[note["category_id"]]
            pixels[inside & taken] = IGNORED
    return {entries[i]["file_name"]: pixels for i, pixels in maps.items()}


def filled(outline: Sequence[float], shape: tuple[int, int]) -> Any:
    """Pixels whose middle is inside of the outline x, y, x, y, ..."""
    corners = list(zip(outline[::2], outline[1::2], strict=True))
    height, width = shape
    flips = np.zeros((height, width + 1), dtype=bool)
    for (x1, y1), (x2, y2) in pairwise([*corners, corners[0]]):
        first, last = (min(max(int(np.ceil(y - 0.5)), 0), height) for y in sorted((y1, y2)))
        rows = np.arange(first, last)
        if len(rows):  # each row crosses this side once; right of it, inside and outside change places
            x = x1 + (rows + 0.5 - y1) * (x2 - x1) / (y2 - y1)
            flips[rows, np.clip(np.ceil(x - 0.5), 0, width).astype("int64")] ^= True
    return np.logical_xor.accumulate(flips, axis=1)[:, :-1]


def compare_regions(pairs: Iterable[tuple[Any, Any]], classes: int) -> dict[str, float]:
    """From (found, labelled) maps: the mean IoU over the classes that are labelled, and the share of right pixels."""
    table = np.zeros((256, 256), dtype="int64")
    for found, real in pairs:
        table += np.bincount(real.ravel().astype("int64") * 256 + found.ravel(), minlength=256 * 256).reshape(256, 256)
    table = table[:classes]  # without the ignored pixels
    right, labelled = np.diag(table), table.sum(axis=1)
    if not labelled.sum():
        raise LabelError("no labelled pixels in these images")
    there = labelled > 0
    union = labelled + table.sum(axis=0)[:classes] - right
    return {"miou": float((right[there] / union[there]).mean()), "pixel_accuracy": float(right.sum() / labelled.sum())}
