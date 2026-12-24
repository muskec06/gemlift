# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import json
from pathlib import Path

import numpy
import pytest

from gemlift.accuracy import LabelError
from gemlift.classmap import palette, read_class_map, shares
from gemlift.regions import IGNORED, compare_regions, filled, read_regions

SQUARE = [1, 1, 4, 1, 4, 3, 1, 3]


def test_classes_and_scores_give_the_same_map() -> None:
    numbers = numpy.arange(4 * 4).reshape(1, 1, 4, 4) % 3
    scores = numpy.concatenate([numbers == n for n in range(3)], axis=1).astype("float32")
    for output in (numbers, scores):
        found = read_class_map([output], (4, 4), [1, 3, 4, 4], False)
        assert (found.dtype, found.tolist()) == ("uint8", numbers[0, 0].tolist())
    with pytest.raises(ValueError, match="output is not"):
        read_class_map([numbers[0]], (4, 4), [1, 3, 4, 4], False)


def test_map_in_image_pixels() -> None:
    # A 200 x 100 image fills the upper half of the input; the output has a quarter of its size.
    output = numpy.full((1, 1, 20, 20), 9)
    output[0, 0, :10, :10], output[0, 0, :10, 10:] = 1, 2
    for grid, (width, height) in ((None, (200, 100)), ((20, 10), (20, 10))):
        found = read_class_map([output], (200, 100), [1, 3, 80, 80], True, grid)
        assert found.shape == (height, width)
        assert set(found[:, : width // 2].ravel()) == {1}
        assert set(found[:, width // 2 :].ravel()) == {2}


def test_shares_and_colors() -> None:
    classes = numpy.array([[0, 2], [2, 1]], dtype="uint8")
    assert list(shares(classes, ["background", "cat", "dog"]).items()) == [("dog", 0.5), ("cat", 0.25)]
    with pytest.raises(ValueError, match="gives class 2, the manifest names 2"):
        shares(classes, ["background", "cat"])
    colors = palette(21)
    assert colors[0] == (0, 0, 0)
    assert len(set(colors)) == 21


def test_outline_to_pixels() -> None:
    assert filled(SQUARE, (4, 5)).astype(int).tolist() == [[0] * 5, [0, 1, 1, 1, 0], [0, 1, 1, 1, 0], [0] * 5]
    assert filled([-5, -5, 20, -5, 20, 20, -5, 20], (4, 5)).all()  # larger than the image
    assert not filled([1, 1, 3, 1, 1, 1], (4, 5)).any()


def test_coco_outlines(tmp_path: Path) -> None:
    def note(category: int, outline: list[int], crowd: int = 0) -> dict[str, object]:
        return {"image_id": 7, "category_id": category, "segmentation": [outline], "iscrowd": crowd}

    everything = [0, 0, 5, 0, 5, 4, 0, 4]
    data = {
        "categories": [{"id": 3, "name": "cat"}, {"id": 1, "name": "dog"}, {"id": 2, "name": "kite"}],
        "images": [{"id": 7, "file_name": "a.jpg", "height": 4, "width": 5}],
        "annotations": [
            note(3, SQUARE),
            note(1, [3, 1, 5, 1, 5, 2, 3, 2]),
            note(2, everything),
            note(1, everything, crowd=1),
        ],
    }
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(data))
    regions = read_regions(path, None, ["a.jpg"], ["background", "cat", "dog"])
    assert regions["a.jpg"].tolist() == [[0] * 5, [0, 1, 1, IGNORED, 2], [0, 1, 1, 1, 0], [0] * 5]
    with pytest.raises(LabelError, match="no class horse"):
        read_regions(path, None, ["a.jpg"], ["background", "horse"])
    with pytest.raises(LabelError, match=r"no labels for b\.jpg"):
        read_regions(path, None, ["b.jpg"], ["background", "cat"])


def test_mean_iou() -> None:
    real = numpy.array([[0, 0, 1, 1], [0, 0, IGNORED, 1]], dtype="uint8")
    found = numpy.array([[0, 0, 1, 0], [0, 2, 1, 1]], dtype="uint8")
    result = compare_regions([(found, real)], 3)
    # Background 3 of 5, class 1 two of 3; class 2 is not labelled and counts only as an error of the others.
    assert result == {"miou": pytest.approx((3 / 5 + 2 / 3) / 2), "pixel_accuracy": pytest.approx(5 / 7)}
    with pytest.raises(LabelError, match="no labelled pixels"):
        compare_regions([(found, numpy.full_like(real, IGNORED))], 3)
