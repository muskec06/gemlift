# SPDX-License-Identifier: Apache-2.0 AND MIT
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
# Sizes of the tiles and joining at the seams: from gemscout,
# Copyright (c) 2026 gemscout, MIT License, see apps/LICENSE.gemscout.
"""Look at an image in overlapping tiles, so that small objects stay large enough for the model.

Used on the PC and on the board: needs only numpy and, to cut, a Pillow image.
"""

import re
from collections.abc import Iterator, Sequence
from typing import Any

import numpy as np

from gemlift.boxes import Box, Found, Point, overlaps, read_boxes, suppress

OVERLAP = 0.05
"""Share of a tile that its neighbour sees too."""
SEAM_IOU = 0.5
"""Boxes of two tiles that agree so much are one object."""
MOST = 8
WHOLE = 1, 1

Tiles = tuple[int, int]
"""Columns, rows."""
Region = tuple[int, int, int, int]


def parse_tiles(text: str) -> Tiles:
    """2x1 -> (2, 1)"""
    match = re.fullmatch(r"([1-9]\d?)x([1-9]\d?)", text)
    if match is None or max(int(match[1]), int(match[2])) > MOST:
        raise ValueError(f"tiles are COLUMNSxROWS such as 2x1, at most {MOST}x{MOST}: '{text}'")
    return int(match[1]), int(match[2])


def regions(size: "tuple[int, int]", tiles: Tiles) -> "list[Region]":
    """Corners of the tiles in pixels, row by row."""
    across, down = (_spans(length, count) for length, count in zip(size, tiles, strict=True))
    return [(x1, y1, x2, y2) for y1, y2 in down for x1, x2 in across]


def _spans(length: int, count: int) -> "list[tuple[int, int]]":
    share = min(length, max(1, round(length / (count - (count - 1) * OVERLAP))))
    starts = [round(index * (length - share) / (count - 1)) for index in range(count)] if count > 1 else [0]
    return [(start, start + share) for start in starts]


def cut(image: Any, tiles: Tiles) -> "Iterator[Any]":
    if tiles == WHOLE:
        yield image
        return
    for region in regions(image.size, tiles):
        yield image.crop(region)


def read_tiles(
    layout: str,
    outputs: "Sequence[Sequence[Any]]",
    size: "tuple[int, int]",
    record: "dict[str, Any]",
    nms_iou: float,
    tiles: Tiles = WHOLE,
    min_score: float = 0,
) -> "list[Found]":
    """Boxes in pixels of the whole image, best first. `outputs`: the model's outputs per tile, as cut() gives them."""
    places = regions(size, tiles)
    if len(outputs) != len(places):
        raise ValueError(f"{len(outputs)} outputs for {len(places)} tiles")
    letterbox, shape = record["preprocessing"]["resize"] == "letterbox", record["input"]["shape"]
    found: list[list[Found]] = []
    for (x1, y1, x2, y2), output in zip(places, outputs, strict=True):
        boxes = read_boxes(layout, output, (x2 - x1, y2 - y1), shape, letterbox, nms_iou, min_score)
        found.append([_moved(item, x1, y1, x2, y2) for item in boxes] if len(places) > 1 else boxes)
    if len(places) == 1:
        return found[0]
    columns = tiles[0]
    rows: list[tuple[list[Found], Region]] = []
    for start in range(0, len(places), columns):
        stop = start + columns
        rows.append(_join_all(list(zip(found[start:stop], places[start:stop], strict=True)), 0))
    return suppress(_join_all(rows, 1)[0], min(nms_iou, SEAM_IOU))


def _moved(item: Found, x1: int, y1: int, x2: int, y2: int) -> Found:
    """From the tile into the image; what sticks out of the tile is cut off."""
    box, width, height = item.box, x2 - x1, y2 - y1
    left, right = (min(max(x, 0), width) + x1 for x in (box.x1, box.x2))
    top, bottom = (min(max(y, 0), height) + y1 for y in (box.y1, box.y2))
    points = tuple(Point(point.x + x1, point.y + y1, point.score) for point in item.points)
    return Found(Box(left, top, right, bottom, box.label), item.score, points)


def _join_all(parts: "list[tuple[list[Found], Region]]", axis: int) -> "tuple[list[Found], Region]":
    found, place = parts[0]
    for more, region in parts[1:]:
        found = _join(found, place, more, region, axis)
        place = (*place[:2], *region[2:])
    return found, place


def _join(a: "list[Found]", place_a: Region, b: "list[Found]", place_b: Region, axis: int) -> "list[Found]":
    """Objects on the seam were seen by both neighbours, often only a part each, so plain suppression keeps both.

    Compared is what lies in the strip both see. At least one box must end at
    its own tile's inner edge. Both cut: the box around both. One cut: the whole one.
    """
    low, high = place_b[axis], place_a[axis + 2]
    margin = 0.01 * (place_a[axis + 2] - place_a[axis])  # how near the edge counts as cut
    in_a = [index for index, item in enumerate(a) if item.box[axis + 2] > low]
    in_b = [index for index, item in enumerate(b) if item.box[axis] < high]
    if not in_a or not in_b:
        return a + b
    strips_a = [_replaced(a[index].box, axis, max(a[index].box[axis], low)) for index in in_a]
    strips_b = [_replaced(b[index].box, axis + 2, min(b[index].box[axis + 2], high)) for index in in_b]
    iou = overlaps(strips_a, strips_b, [False] * len(strips_b))
    pairs: list[tuple[float, int, int]] = []
    matches: list[list[int]] = np.argwhere(iou >= SEAM_IOU).tolist()
    for row, column in matches:
        i, j = in_a[row], in_b[column]
        cut_a, cut_b = a[i].box[axis + 2] >= high - margin, b[j].box[axis] <= low + margin
        if a[i].box.label == b[j].box.label and (cut_a or cut_b):
            pairs.append((-float(iou[row, column]), i, j))
    joined = list(a)
    used: set[int] = set()
    taken: set[int] = set()
    for _, i, j in sorted(pairs):  # best match first, each box once
        if i in taken or j in used:
            continue
        taken.add(i)
        used.add(j)
        x, y = a[i].box, b[j].box
        points = a[i].points
        cut_a, cut_b = x[axis + 2] >= high - margin, y[axis] <= low + margin
        if cut_a and cut_b:
            x = Box(min(x.x1, y.x1), min(x.y1, y.y1), max(x.x2, y.x2), max(x.y2, y.y2), x.label)
            both = zip(a[i].points, b[j].points, strict=True)
            points = tuple(max(pair, key=lambda point: point.score) for pair in both)
        elif cut_a:
            x, points = y, b[j].points
        joined[i] = Found(x, max(a[i].score, b[j].score), points)
    return joined + [item for index, item in enumerate(b) if index not in used]


def _replaced(box: Box, corner: int, value: float) -> Box:
    x1, y1, x2, y2 = (value if index == corner else old for index, old in enumerate(box[:4]))
    return Box(x1, y1, x2, y2, box.label)
