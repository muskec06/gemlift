# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import hashlib
from pathlib import Path
from typing import Any

import onnx
import pytest
from onnx import TensorProto, helper
from PIL import Image
from typer.testing import CliRunner

from gemlift.cli import app
from gemlift.model import load_manifest
from gemlift.model.create import default_name

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
ANSWERS = ["--task", "classification", "--pixels", "imagenet", "--license", "MIT"]


def model_file(folder: Path, shape: list[Any], opset: int = 17, dtype: int = TensorProto.FLOAT) -> Path:
    graph = helper.make_graph(
        [helper.make_node("Relu", ["photo"], ["y"])],
        "g",
        [helper.make_tensor_value_info("photo", dtype, shape)],
        [helper.make_tensor_value_info("y", dtype, [None] * 4)],
    )
    path = folder / "My Net_v2.onnx"
    onnx.save(helper.make_model(graph, opset_imports=[helper.make_opsetid("", opset)], ir_version=8), str(path))
    return path


def init(tmp_path: Path, model: Path, *more: str, text: str | None = None) -> tuple[int, str]:
    places = ["--folder", str(tmp_path / "new"), "--models-dir", str(tmp_path / "models")]
    result = CliRunner().invoke(app, ["model", "init", str(model), *places, *more], input=text)
    return result.exit_code, result.output


def test_writes_a_manifest_ready_to_compile(tmp_path: Path) -> None:
    (photos := tmp_path / "photos").mkdir()
    Image.new("RGB", (8, 8)).save(photos / "a.jpg")
    path = model_file(tmp_path, ["batch", 3, 32, 48])
    code, output = init(tmp_path, path, *ANSWERS, "--images", str(photos), "--test-images", str(photos))
    assert code == 0, output
    assert "input 'photo' [1, 3, 32, 48] float32" in output
    manifest = load_manifest(tmp_path / "new" / "gemlift.yaml")
    assert manifest.name == "my-net-v2"
    assert manifest.source.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest.preprocessing.mean == (123.675, 116.28, 103.53)
    assert manifest.calibration_set == "../photos"
    assert manifest.test_set == "../photos"
    assert (tmp_path / "models" / "my-net-v2" / "My Net_v2.onnx").is_file()
    code, output = init(tmp_path, path, *ANSWERS)
    assert (code, "exists" in output) == (1, True)


def test_labels(tmp_path: Path) -> None:
    (names := tmp_path / "names.txt").write_text("cat\ndog\n")
    path = model_file(tmp_path, [1, 3, 32, 32])
    assert "needs --labels-license" in init(tmp_path, path, *ANSWERS, "--labels", str(names))[1]
    code, output = init(tmp_path, path, *ANSWERS, "--labels", str(names), "--labels-license", "MIT")
    assert code == 0, output
    section = load_manifest(tmp_path / "new" / "gemlift.yaml").classification
    assert section and section.labels
    assert (section.output, section.labels.url) == ("logits", names.as_uri())
    assert (tmp_path / "models" / "my-net-v2" / "names.txt").is_file()


def test_like_another_model(tmp_path: Path) -> None:
    (names := tmp_path / "names.txt").write_text("nut\nscrew\n")
    path = model_file(tmp_path, [1, 3, 32, 32])
    like = ["--license", "MIT", "--like", str(EXAMPLES / "yolox-nano" / "gemlift.yaml")]
    assert "needs --labels" in init(tmp_path, path, *like)[1]
    assert "already says" in init(tmp_path, path, *like, "--task", "other")[1]
    code, output = init(tmp_path, path, *like, "--labels", str(names))
    assert code == 0, output
    manifest = load_manifest(tmp_path / "new" / "gemlift.yaml")
    example = load_manifest(EXAMPLES / "yolox-nano" / "gemlift.yaml")
    assert manifest.detection and example.detection
    assert manifest.detection.classes == ("nut", "screw")
    assert (manifest.detection.format, manifest.preprocessing) == ("yolox", example.preprocessing)
    assert (manifest.name, manifest.input.shape, manifest.test_set) == ("my-net-v2", (1, 3, 32, 32), None)


def test_like_a_classification_model(tmp_path: Path) -> None:
    (names := tmp_path / "names.txt").write_text("cat\ndog\n")
    path = model_file(tmp_path, [1, 3, 32, 32])
    like = ["--license", "MIT", "--like", str(EXAMPLES / "mobilenet-v2" / "gemlift.yaml"), "--labels", str(names)]
    assert "needs --labels-license" in init(tmp_path, path, *like)[1]
    code, output = init(tmp_path, path, *like, "--labels-license", "MIT")
    assert code == 0, output
    manifest = load_manifest(tmp_path / "new" / "gemlift.yaml")
    assert manifest.classification and manifest.classification.labels
    assert manifest.classification.labels.url == names.as_uri()
    assert manifest.compile.options == {"advanced_options:quantization_scale_type": 4}


def test_like_a_model_with_settings_of_its_own(tmp_path: Path) -> None:
    like = ["--license", "MIT", "--like", str(EXAMPLES / "yolox-nano-lite" / "gemlift.yaml")]
    assert "of that one model" in init(tmp_path, model_file(tmp_path, [1, 3, 32, 32]), *like)[1]


def test_asks_what_the_file_does_not_say(tmp_path: Path) -> None:
    path = model_file(tmp_path, [1, 1, "h", "w"])
    code, output = init(tmp_path, path, "--size", "48x32", text="other\n0..1\nMIT\n")
    assert code == 0, output
    assert "Pixel values the model was trained with" in output
    manifest = load_manifest(tmp_path / "new" / "gemlift.yaml")
    assert manifest.input.shape == (1, 1, 32, 48)
    assert manifest.preprocessing.scale == (0.003922,)


@pytest.mark.parametrize(
    ("model", "more", "message"),
    [
        ({"shape": [1, 3, "h", "w"]}, [], "choose one with --size"),
        ({"shape": [1, 3, 32, 32]}, ["--size", "64x64"], "--size does not fit"),
        ({"shape": [1, 3, 32, 32]}, ["--size", "big"], "WIDTHxHEIGHT"),
        ({"shape": [1, 224, 224, 3]}, [], "only images as [1, 1 or 3, height, width] fit"),
        ({"shape": [1, 1, 32, 32]}, [], "3 channels"),
        ({"shape": [1, 3, 32, 32], "dtype": TensorProto.FLOAT16}, [], "export in float32"),
        ({"shape": [1, 3, 32, 32], "opset": 21}, [], "opset_version=18"),
    ],
)
def test_refuses_and_leaves_nothing(tmp_path: Path, model: dict[str, Any], more: list[str], message: str) -> None:
    code, output = init(tmp_path, model_file(tmp_path, **model), *ANSWERS, *more)
    assert code == 1
    assert message in output
    assert not (tmp_path / "new" / "gemlift.yaml").exists()


def test_default_name() -> None:
    assert default_name("https://example.com/a/Yolo%20X.onnx?download=1") == "yolo-x"
    assert default_name("___.onnx") == "model"
