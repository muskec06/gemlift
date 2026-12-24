# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import hashlib
from pathlib import Path
from typing import Any

import numpy
import pytest
from PIL import Image

from gemlift.download import FetchError
from gemlift.model.images import ImageList, digest, fetch_images, image_paths, label_file
from gemlift.model.manifest import load_manifest
from gemlift.preprocess import load_image, normalize
from gemlift.schema import SchemaError, load_yaml

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted(path.parent.name for path in (ROOT / "examples").glob("*/gemlift.yaml"))
PLAIN: dict[str, Any] = {
    "color_order": "RGB",
    "resize": "letterbox",
    "pad_value": 114,
    "mean": [0.0, 0.0, 0.0],
    "scale": [1.0, 1.0, 1.0],
}


@pytest.fixture
def wide(tmp_path: Path) -> str:
    path = tmp_path / "wide.png"
    Image.new("RGB", (8, 4), (10, 20, 30)).save(path)
    return str(path)


def spec(dtype: str = "float32", channels: int = 3) -> dict[str, Any]:
    return {"shape": [1, channels, 4, 4], "dtype": dtype}


def test_letterbox_keeps_the_ratio(wide: str) -> None:
    tensor = load_image(wide, spec(), PLAIN)
    assert (tensor.shape, tensor.dtype) == ((1, 3, 4, 4), numpy.float32)
    assert tensor[0, :, 0, 0].tolist() == [10, 20, 30]  # image on top
    assert tensor[0, :, 3, 3].tolist() == [114, 114, 114]  # padding below


def test_stretch_color_order_and_normalization(wide: str) -> None:
    settings = {**PLAIN, "resize": "stretch", "color_order": "BGR", "mean": [30.0, 0.0, 0.0], "scale": [1.0, 0.5, 2.0]}
    tensor = load_image(wide, spec(), settings)
    assert tensor[0, :, 3, 3].tolist() == [0, 10, 20]


def test_integer_and_gray_inputs(wide: str) -> None:
    assert load_image(wide, spec("uint8"), PLAIN)[0, :, 0, 0].tolist() == [10, 20, 30]
    assert load_image(wide, spec("uint8", 1), PLAIN).shape == (1, 1, 4, 4)
    pixels = numpy.array([[[[0, 255]]]])
    assert normalize(pixels, "int8", [0.0], [1.0]).ravel().tolist() == [-128, 127]


def image_list(folder: Path, sha256: str, name: str = "a.png") -> Path:
    path = folder / "set.yaml"
    path.write_text(f"name: s\nlicense_note: test\nfiles:\n- url: {(folder / name).as_uri()}\n  sha256: '{sha256}'\n")
    return path


def test_downloaded_list(tmp_path: Path) -> None:
    (tmp_path / "a.png").write_bytes(b"image")
    source = image_list(tmp_path, hashlib.sha256(b"image").hexdigest())
    models = tmp_path / "models"
    with pytest.raises(FetchError, match="missing or damaged"):
        image_paths(source, models)
    assert fetch_images(source, models) == (1, 1)
    assert fetch_images(source, models) == (1, 0)
    (path,) = image_paths(source, models)
    path.write_bytes(b"damaged")
    with pytest.raises(FetchError, match="missing or damaged"):
        image_paths(source, models)
    with pytest.raises(FetchError):
        fetch_images(image_list(tmp_path, "0" * 64), models)
    with pytest.raises(SchemaError, match="not an image file"):
        fetch_images(image_list(tmp_path, "0" * 64, "a.txt"), models)


def test_labels_come_with_the_list(tmp_path: Path) -> None:
    for name in ("a.png", "labels.json"):
        (tmp_path / name).write_text(name)
    source, models = image_list(tmp_path, hashlib.sha256(b"a.png").hexdigest()), tmp_path / "models"
    with pytest.raises(FetchError, match="has no labels"):
        label_file(source, models)
    sha256 = hashlib.sha256(b"labels.json").hexdigest()
    labels = f"labels:\n  url: {(tmp_path / 'labels.json').as_uri()}\n  sha256: '{sha256}'\n"
    source.write_text(source.read_text() + labels)
    with pytest.raises(FetchError, match="missing or damaged"):
        label_file(source, models)
    assert fetch_images(source, models) == (1, 2)
    path, member = label_file(source, models)
    assert (path.read_text(), member) == ("labels.json", None)


def test_test_set_is_apart_from_calibration() -> None:
    sets = [
        load_yaml(ROOT / "examples" / "datasets" / f"coco-{name}.yaml", ImageList) for name in ("calibration", "test")
    ]
    assert not {file.sha256 for file in sets[0].files} & {file.sha256 for file in sets[1].files}


def test_folder_order_and_digest(tmp_path: Path) -> None:
    for name in ("b.png", "a.JPG", "notes.txt"):
        (tmp_path / name).write_text(name)
    paths = image_paths(tmp_path, tmp_path)
    assert [path.name for path in paths] == ["a.JPG", "b.png"]
    assert digest(paths) != digest(paths[::-1])


@pytest.mark.parametrize("name", EXAMPLES)
def test_examples_name_a_set(name: str) -> None:
    path = ROOT / "examples" / name / "gemlift.yaml"
    manifest = load_manifest(path)
    assert manifest.calibration_set
    assert (path.parent / manifest.calibration_set).is_file()


def test_photo_stored_sideways(tmp_path: Path) -> None:
    upright = Image.new("RGB", (4, 2), (9, 9, 9))
    upright.putpixel((0, 0), (200, 0, 0))
    upright.save(tmp_path / "upright.png")
    note = Image.Exif()
    note[274] = 6  # "turn right to view"
    upright.transpose(Image.Transpose.ROTATE_90).save(tmp_path / "sideways.png", exif=note)
    one, two = (load_image(str(tmp_path / f"{name}.png"), spec(), PLAIN) for name in ("upright", "sideways"))
    assert (one == two).all()


def test_two_ways_of_making_an_image_smaller(tmp_path: Path) -> None:
    row = Image.new("L", (4, 1))
    row.putdata([0, 100, 200, 40])
    row.save(tmp_path / "row.png")
    spec: dict[str, Any] = {"shape": [1, 1, 1, 2], "dtype": "uint8"}
    how: dict[str, Any] = {"mean": [0], "scale": [1], "color_order": "RGB", "resize": "stretch"}
    # OpenCV's cv2.resize with INTER_LINEAR gives 50, 120: the middle between two neighbours.
    plain = load_image(str(tmp_path / "row.png"), spec, {**how, "antialias": False})
    assert plain.ravel().tolist() == [50, 120]
    assert load_image(str(tmp_path / "row.png"), spec, how).ravel().tolist() != [50, 120]
