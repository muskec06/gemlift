# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path

import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper
from PIL import Image

from gemlift.accuracy import LabelError
from gemlift.apps import depth as app
from gemlift.depthmap import colors, levels, nearest_text, ninths, read_nearness
from gemlift.model.graph import read_graph
from gemlift.model.manifest import load_manifest
from gemlift.tasks import Labelled, task_of
from gemlift.tasks.depth import compare

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "midas-small" / "gemlift.yaml"
SHAPE = (1, 3, 60, 60)
SLOPE = np.repeat(np.linspace(1, 5, 60, dtype="float32")[:, None], 60, axis=1)
"""Larger further down."""


def test_near_and_far() -> None:
    near = levels(read_nearness([SLOPE[None]], "near", (120, 90), SHAPE, False))
    assert (near.shape, near[0, 0], near[-1, -1]) == ((90, 120), 0, 255)
    assert nearest_text(ninths(near)).startswith("nearest bottom")
    far = levels(read_nearness([SLOPE[None, None]], "far", (120, 90), SHAPE, False, grid=(12, 9)))
    assert (far.shape, far[0, 0], far[-1, -1]) == ((9, 12), 255, 0)
    assert nearest_text(ninths(levels(np.ones((3, 3))))) == "all equally near"
    # Letterbox: the image fills only the upper half of the input.
    half = levels(read_nearness([SLOPE[None]], "near", (120, 60), SHAPE, True))
    assert half[-1, 0] == 255
    with pytest.raises(ValueError, match="output is not"):
        read_nearness([np.zeros((1, 2, 60, 60))], "near", (120, 90), SHAPE, False)


def test_colors_get_brighter(tmp_path: Path) -> None:
    light = [sum(color) for color in colors()]
    assert len(light) == 256
    assert light == sorted(light)
    app.draw(np.array([[0, 255]], dtype="uint8"), tmp_path / "x.png")
    assert Image.open(tmp_path / "x.png").getpixel((1, 0)) == colors()[255]


def test_scale_and_shift_do_not_count() -> None:
    real = np.linspace(1, 9, 100)
    assert compare(3 / real + 7, real, "near") == pytest.approx((1, 0), abs=1e-9)
    assert compare(-(2 * real + 5), real, "far") == pytest.approx((1, 0), abs=1e-9)
    share, error = compare(np.zeros(100), real, "near")  # says nothing
    assert share < 0.4
    assert error > 0.3


def test_accuracy(tmp_path: Path) -> None:
    manifest = load_manifest(EXAMPLE)
    task = task_of(manifest)
    image = tmp_path / "room.png"
    Image.new("RGB", (60, 60)).save(image)
    with pytest.raises(LabelError, match=r"no room_depth\.npy"):
        task.read_labels(manifest, tmp_path, [image], tmp_path)
    real = 10 / SLOPE[:, :, None]
    real[:5] = 1000  # a wrong echo, which the mask leaves out
    np.save(tmp_path / "room_depth.npy", real)
    np.save(tmp_path / "room_depth_mask.npy", (real[:, :, 0] < 1000).astype("float32"))
    truth = task.read_labels(manifest, tmp_path, [image], tmp_path)
    result = task.score(Labelled({}, manifest, [image], truth), [[[SLOPE[None]]]])
    assert result == pytest.approx({"delta_1": 1, "abs_rel": 0}, abs=1e-5)
    assert task.answer(manifest, {}, [], [[SLOPE[None]]], image, 0, None).startswith("nearest bottom")
    np.save(tmp_path / "room_depth.npy", np.zeros((60, 60)))
    with pytest.raises(LabelError, match="some above 0"):
        task.score(Labelled({}, manifest, [image], truth), [[[SLOPE[None]]]])


def test_an_output_without_a_type(tmp_path: Path) -> None:
    source = helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 2])
    graph = helper.make_graph([helper.make_node("Relu", ["x"], ["y"])], "g", [source], [onnx.ValueInfoProto(name="y")])
    onnx.save(helper.make_model(graph), str(tmp_path / "model.onnx"))
    assert len(read_graph(tmp_path / "model.onnx").nodes) == 1
