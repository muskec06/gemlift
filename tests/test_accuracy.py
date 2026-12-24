# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import json
import random
import zipfile
from pathlib import Path

import numpy
import pytest
from PIL import Image

from gemlift.accuracy import LabelError, Truth, evaluate, read_coco, read_yolo
from gemlift.boxes import Box, Found, Point, read_boxes

# pycocotools 2.x (COCOeval, bbox) on the data of made_up().
REF_50 = 0.5390539053905391
REF_50_95 = 0.3796607994132746


def made_up() -> tuple[dict[str, list[Found]], dict[str, list[Truth]]]:
    """Twelve images with near misses, wrong labels, equal scores, crowds, and one without objects."""
    source = random.Random(3)
    found: dict[str, list[Found]] = {}
    truths: dict[str, list[Truth]] = {}
    for number in range(12):
        name = f"{number:02d}.jpg"
        found[name], truths[name] = [], []
        for _ in range(number % 5):
            x, y, width, height = (source.uniform(5, 90) for _ in range(4))
            label = source.randrange(3)
            truths[name].append(Truth(Box(x, y, x + width, y + height, label), source.random() < 0.2))
            for _ in range(source.randrange(4)):
                shift = [source.gauss(0, 0.07) * size for size in (width, height, width, height)]
                other = label if source.random() < 0.8 else source.randrange(3)
                box = Box(x + shift[0], y + shift[1], x + width + shift[2], y + height + shift[3], other)
                found[name].append(Found(box, round(source.random(), 1)))
    return found, truths


def test_same_values_as_pycocotools() -> None:
    result = evaluate(*made_up())
    assert result == {"map_50": pytest.approx(REF_50, abs=1e-9), "map_50_95": pytest.approx(REF_50_95, abs=1e-9)}


def test_perfect_and_nothing_found() -> None:
    truths = {"a": [Truth(Box(0, 0, 10, 10, 1), False)], "b": []}
    perfect: dict[str, list[Found]] = {"a": [Found(truths["a"][0].box, 0.9)], "b": []}
    assert evaluate(perfect, truths) == {"map_50": 1.0, "map_50_95": 1.0}
    assert evaluate({"a": [], "b": []}, truths)["map_50"] == 0.0
    with pytest.raises(LabelError, match="images differ"):
        evaluate({"a": []}, truths)


def test_outputs_back_in_image_pixels() -> None:
    boxes = numpy.array([[0, 0, 40, 20, 0.9], [1, 0, 40, 20, 0.8], [0, 0, 40, 20, 0.7], [-1, -1, -1, -1, 0]])
    labels = numpy.array([2, 2, 3, -1])
    # A 200 x 100 image in an 80 x 80 input: letterbox shrinks by 0.4 on both axes.
    found = read_boxes("boxes_labels", [boxes, labels], (200, 100), [1, 3, 80, 80], True, 0.45)
    assert [(item.box.label, item.score) for item in found] == [(2, 0.9), (3, 0.7)]
    assert found[0].box[:4] == pytest.approx((0, 0, 100, 50))
    with_batch = read_boxes("boxes_labels", [boxes[None], labels[None]], (200, 100), [1, 3, 80, 80], True, 0.45)
    assert with_batch == found
    stretched = read_boxes("boxes_labels", [boxes, labels], (200, 100), [1, 3, 80, 80], False, 0.45)
    assert stretched[0].box[:4] == pytest.approx((0, 0, 100, 25))
    with pytest.raises(ValueError, match="not boxes"):
        read_boxes("boxes_labels", [boxes], (200, 100), [1, 3, 80, 80], True, 0.45)


def test_yolox_rows() -> None:
    # 64 x 32 input: grids of 8 x 4, 4 x 2 and 2 x 1 cells. The last row is the cell x=1, y=0 with step 32.
    rows = numpy.zeros((1, 42, 7), dtype="float32")
    rows[0, 41] = [0.5, 0.5, 0, numpy.log(0.5), 0.8, 0.1, 0.5]
    rows[0, 33] = [0, 0, 0, 0, 0.1, 0.05, 0]  # score 0.005: too low
    (found,) = read_boxes("yolox", [rows], (128, 64), [1, 3, 32, 64], True, 0.45)
    assert (found.box.label, found.score) == (1, pytest.approx(0.4))
    assert found.box[:4] == pytest.approx((64, 16, 128, 48))
    with pytest.raises(ValueError, match="not YOLOX rows for 64 x 32"):
        read_boxes("yolox", [rows[:, 1:]], (128, 64), [1, 3, 32, 64], True, 0.45)


def test_coco_labels(tmp_path: Path) -> None:
    images = [{"id": 7, "file_name": "a.jpg", "width": 20, "height": 10}, {"id": 8, "file_name": "b.jpg"}]
    notes = [{"image_id": 7, "category_id": 90, "bbox": [1, 2, 3, 4], "iscrowd": 1}, {"image_id": 8}]
    data = {"images": images, "annotations": notes, "categories": [{"id": 90}, {"id": 3}]}
    path = tmp_path / "labels.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("x/labels.json", json.dumps(data))
    labels = read_coco(path, "x/labels.json", ["a.jpg"])
    assert labels.truths == {"a.jpg": [Truth(Box(1, 2, 4, 6, 1), True)]}  # category 90 is the second one: class 1
    assert labels.sizes == {"a.jpg": (20, 10)}
    with pytest.raises(LabelError, match=r"no entry for 1 images, first: c\.jpg"):
        read_coco(path, "x/labels.json", ["a.jpg", "c.jpg"])


def test_yolo_labels(tmp_path: Path) -> None:
    def put(place: str) -> Path:
        (path := tmp_path / place).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (200, 100)).save(path)
        return path

    def label(place: str, text: str) -> None:
        (tmp_path / place).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / place).write_text(text)

    beside, folders, twin = put("a/one.png"), put("b/photos/two.png"), put("c/images/val/three.png")
    label("a/one.txt", "1 0.5 0.5 0.5 0.2\n\n")
    label("b/marks/two.txt", "0 0.1 0.1 0.2 0.2\n")
    label("c/labels/val/three.txt", "0 0.1 0.1 0.2 0.2\n")
    labels = read_yolo(tmp_path / "a", [beside, put("a/empty.png")], 2)
    assert labels.sizes["one.png"] == (200, 100)
    assert labels.truths["one.png"][0].box == pytest.approx((50, 40, 150, 60, 1))
    assert labels.truths["empty.png"] == []
    assert len(read_yolo(tmp_path / "b", [folders], 0).truths["two.png"]) == 1
    assert len(read_yolo(tmp_path / "c" / "images" / "val", [twin], 0).truths["three.png"]) == 1
    for text, message in (
        ("2 0.5 0.5 0.5 0.5", "class 2, the model has 0 to 1"),
        ("0 50 50 10 10", "shares of the image"),
        ("0 0.1 0.1 0.2 0.2 0.3 0.3", "is not 'class x y width height'"),
    ):
        label("a/one.txt", text)
        with pytest.raises(LabelError, match=message):
            read_yolo(tmp_path / "a", [beside], 2)
    with pytest.raises(LabelError, match="no labels"):
        read_yolo(tmp_path / "b" / "photos", [folders], 2)


def test_more_objects_than_coco_looks_at() -> None:
    boxes = [Box(20 * index, 0, 20 * index + 10, 10, 0) for index in range(150)]
    truths = {"crowd.jpg": [Truth(box, crowd=False) for box in boxes]}
    assert evaluate({"crowd.jpg": [Found(box, 0.9) for box in boxes]}, truths)["map_50"] == pytest.approx(1)


# pycocotools 2.x (COCOeval, keypoints) on the data of made_up_people().
POSE_50 = 0.409713129649984
POSE_50_95 = 0.2514911731536505


def made_up_people() -> tuple[dict[str, list[Found]], dict[str, list[Truth]]]:
    """Fourteen images with shifted, doubled and missed people, crowds, people without labelled joints, a full one."""
    source = random.Random(5)
    found: dict[str, list[Found]] = {}
    truths: dict[str, list[Truth]] = {}
    for number in range(14):
        name = f"{number:02d}.jpg"
        found[name], truths[name] = [], []
        for _ in range(25 if number == 13 else number % 5):
            x, y, width, height = (source.uniform(20, 200) for _ in range(4))
            seen = [0 if source.random() < 0.3 else source.randrange(1, 3) for _ in range(17)]
            kind = source.random()
            if kind < 0.3:
                seen = [0] * 17
            spots = [(x + source.random() * width, y + source.random() * height, s) for s in seen]
            box = Box(x, y, x + width, y + height, 0)
            truths[name].append(Truth(box, kind < 0.1, tuple(spots), width * height * 0.6))
            for _ in range(source.randrange(3)):
                blur = source.choice([0.01, 0.04, 0.1]) * height
                points = tuple(
                    Point(px + source.gauss(0, blur), py + source.gauss(0, blur), 0.9) for px, py, _ in spots
                )
                found[name].append(Found(box, round(source.random(), 1), points))
    return found, truths


def test_same_values_for_joints_as_pycocotools() -> None:
    result = evaluate(*made_up_people(), points=True)
    assert result == {
        "pose_map_50": pytest.approx(POSE_50, abs=1e-9),
        "pose_map_50_95": pytest.approx(POSE_50_95, abs=1e-9),
    }
    other = {"a": [Found(Box(0, 0, 1, 1, 0), 1.0, (Point(0, 0, 1),))]}
    with pytest.raises(LabelError, match="17 joints"):
        evaluate(other, {"a": [Truth(Box(0, 0, 1, 1, 0), False, ((0, 0, 2),), 1)]}, points=True)


def test_boxes_with_points_back_in_image_pixels() -> None:
    row = [10, 20, 30, 40, 0.9, 0, 12, 24, 0.8, 28, 36, 0.1]
    output = numpy.array([[[row, [0] * 12]]], dtype="float32")
    (item,) = read_boxes("boxes_points", [output], (200, 100), [1, 3, 80, 80], True, 0.45)
    assert item.box == (pytest.approx(25), pytest.approx(50), pytest.approx(75), pytest.approx(100), 0)
    assert [tuple(point) for point in item.points] == [pytest.approx((30, 60, 0.8)), pytest.approx((70, 90, 0.1))]
    with pytest.raises(ValueError, match="not boxes with points"):
        read_boxes("boxes_points", [output[..., :11]], (200, 100), [1, 3, 80, 80], True, 0.45)
