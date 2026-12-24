# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from itertools import pairwise
from typing import Any

import numpy
import pytest
from PIL import Image

from gemlift.boxes import Found
from gemlift.tiles import Tiles, cut, parse_tiles, read_tiles, regions

SIZE = 390, 200
RECORD: dict[str, Any] = {"preprocessing": {"resize": "letterbox"}, "input": {"shape": [1, 3, 200, 200]}}


def outputs(*rows: list[float]) -> list[Any]:
    table = numpy.array(rows, dtype="float32").reshape(-1, 6)
    return [table[:, :5], table[:, 5]]


def read(tiles: Tiles, *per_tile: list[Any]) -> list[Found]:
    return read_tiles("boxes_labels", per_tile, SIZE, RECORD, 0.65, tiles)


def corners(found: list[Found]) -> list[tuple[int, ...]]:
    return [tuple(round(value) for value in item.box[:4]) for item in found]


def test_regions_cover_the_image_and_overlap() -> None:
    assert regions(SIZE, (2, 1)) == [(0, 0, 200, 200), (190, 0, 390, 200)]
    assert regions((100, 100), (1, 1)) == [(0, 0, 100, 100)]
    places = regions((1280, 720), (3, 2))
    assert len(places) == 6
    assert places[0][:2] == (0, 0) and places[-1][2:] == (1280, 720)
    assert all(left[2] > right[0] for left, right in pairwise(places[:3]))
    assert [part.size for part in cut(Image.new("RGB", SIZE), (2, 1))] == [(200, 200), (200, 200)]


def test_boxes_move_into_the_image() -> None:
    found = read((2, 1), outputs([10, 10, 50, 50, 0.9, 0]), outputs([100, 10, 150, 50, 0.8, 0]))
    assert corners(found) == [(10, 10, 50, 50), (290, 10, 340, 50)]


def test_an_object_on_the_seam_is_one() -> None:
    # A car from 150 to 260: the left tile sees it up to 200, the right one from 190 on.
    both_cut = read((2, 1), outputs([150, 50, 200, 90, 0.7, 2]), outputs([0, 50, 70, 90, 0.9, 2]))
    assert corners(both_cut) == [(150, 50, 260, 90)]
    assert both_cut[0].score == pytest.approx(0.9)
    # From 192 to 240: only the left tile cuts it.
    one_cut = read((2, 1), outputs([192, 50, 200, 90, 0.9, 2]), outputs([2, 50, 50, 90, 0.6, 2]))
    assert corners(one_cut) == [(192, 50, 240, 90)]
    # Another class, or another height, is another object.
    assert len(read((2, 1), outputs([150, 50, 200, 90, 0.7, 2]), outputs([0, 50, 70, 90, 0.9, 3]))) == 2
    assert len(read((2, 1), outputs([150, 50, 200, 90, 0.7, 2]), outputs([0, 100, 70, 140, 0.9, 2]))) == 2


def test_an_object_in_all_four_tiles() -> None:
    size, (x, y) = (390, 390), (190, 190)
    record = {**RECORD, "input": {"shape": [1, 3, 200, 200]}}
    tiles = [
        outputs([100, 100, 200, 200, 0.5, 1]),
        outputs([0, 100, 110, 200, 0.6, 1]),
        outputs([100, 0, 200, 110, 0.7, 1]),
        outputs([0, 0, 110, 110, 0.8, 1]),
    ]
    found = read_tiles("boxes_labels", tiles, size, record, 0.65, (2, 2))
    assert corners(found) == [(100, 100, x + 110, y + 110)]


def test_one_tile_changes_nothing() -> None:
    assert corners(read((1, 1), outputs([10, 10, 50, 50, 0.9, 0]))) == [(20, 20, 98, 98)]
    with pytest.raises(ValueError, match="1 outputs for 2 tiles"):
        read((2, 1), outputs([10, 10, 50, 50, 0.9, 0]))


def test_tiles_as_text() -> None:
    assert parse_tiles("3x2") == (3, 2)
    for wrong in ("0x1", "2", "9x1", "2x1x1", "2X1"):
        with pytest.raises(ValueError, match="COLUMNSxROWS"):
            parse_tiles(wrong)


def test_points_move_and_join_with_their_boxes() -> None:
    def side(*box: float) -> list[Any]:
        """A person with two points: at the left end of the box and at the right one, sure where the box ends inside."""
        x1, x2 = box[0], box[2]
        row = [*box, 0.9, 0, x1, 50, 0.9 if x1 > 0 else 0.2, x2, 50, 0.9 if x2 < 200 else 0.2]
        return [numpy.array([row], dtype="float32")]

    # On the seam, cut by both tiles: the surer point of each pair.
    (one,) = read_tiles("boxes_points", [side(150, 0, 200, 100), side(0, 0, 60, 100)], SIZE, RECORD, 0.65, (2, 1))
    assert [round(value) for value in one.box[:4]] == [150, 0, 250, 100]
    assert [(round(point.x), round(point.score, 1)) for point in one.points] == [(150, 0.9), (250, 0.9)]
    # Whole in the second tile only.
    (one,) = read_tiles("boxes_points", [side(192, 0, 200, 100), side(2, 0, 40, 100)], SIZE, RECORD, 0.65, (2, 1))
    assert [round(point.x) for point in one.points] == [192, 230]
