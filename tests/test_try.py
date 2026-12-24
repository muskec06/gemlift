# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image
from typer.testing import CliRunner

from gemlift import cli
from gemlift.model.manifest import load_manifest
from gemlift.onboard.artifact import write_record

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, outputs: "list[Any]", *more: str
) -> tuple[int, str]:
    """`gemlift try` on a folder with two images; the model gives `outputs` for both."""
    text = (EXAMPLES / name / "gemlift.yaml").read_text().split("  labels:")
    path = tmp_path / name / "gemlift.yaml"
    path.parent.mkdir(exist_ok=True)
    if not (tmp_path / "datasets").exists():
        shutil.copytree(EXAMPLES / "datasets", tmp_path / "datasets")
    path.write_text(text[0] + ("compile:" + text[1].split("\ncompile:")[1] if text[1:] else ""))
    manifest = load_manifest(path)
    folder = tmp_path / "artifact"
    folder.mkdir(exist_ok=True)
    record = {"name": name, "key": "abc", "board": "t3-gem-o1", "sdk": "11.0", "model_sha256": manifest.source.sha256}
    record |= {part: getattr(manifest, part).model_dump(mode="json") for part in ("input", "preprocessing")}
    write_record(folder, record)
    photos = tmp_path / "photos"
    photos.mkdir(exist_ok=True)
    for photo in ("a.png", "b.png"):
        Image.new("RGB", (832, 416)).save(photos / photo)

    def fake(_: Path, images: "list[Path]", out: Path, place: str, *_more: object) -> "dict[str, Any]":
        out.mkdir(parents=True, exist_ok=True)
        for index, image in enumerate(images):
            for number, output in enumerate(outputs):
                np.save(out / f"{index:04d}-{image.stem}.{number}.npy", output)
        return {"ran_on": place, "board": None}

    monkeypatch.setattr(cli, "run_on_pc", fake)
    command = ["try", str(path), str(folder), "--image", str(photos)]
    done = CliRunner().invoke(cli.app, [*command, "--out", str(tmp_path / "out"), *more])
    return done.exit_code, done.output


def test_objects(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    outputs = [np.array([[0, 0, 104, 104, 0.9], [200, 0, 300, 90, 0.2]]), np.array([0, 79])]
    code, text = attempt(tmp_path, monkeypatch, "yolox-nano-lite", outputs, "--draw")
    assert code == 0, text
    assert text.startswith("ran on: emulation, on this PC\na.png: person 0.90\nb.png: person 0.90\noutputs: ")
    drawings = sorted(path.name for path in (tmp_path / "out").rglob("*.boxes.png"))
    assert drawings == ["0000-a.boxes.png", "0001-b.boxes.png"]
    code, text = attempt(tmp_path, monkeypatch, "yolox-nano-lite", outputs, "--min-score", "0.95")
    assert "a.png: nothing\n" in text


def test_classes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scores = np.zeros((1, 1000), dtype="float32")
    scores[0, 7] = 50
    code, text = attempt(tmp_path, monkeypatch, "mobilenet-v2", [scores], "--on", "cpu")
    assert code == 0, text
    assert text.startswith("ran on: cpu, on this PC\na.png: class 7 1.00, class 0 0.00")


def test_outputs_that_do_not_fit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, text = attempt(tmp_path, monkeypatch, "mobilenet-v2", [np.zeros((1, 3, 8, 8))])
    assert code == 1
    assert "expected one output with one score per class, got [[1, 3, 8, 8]]" in text


def test_joints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    joints = [value for number in range(17) for value in (20 + 5 * number, 50, 0.9 if number < 7 else 0.1)]
    row = np.array([[[[0, 0, 208, 208, 0.9, 0, *joints]]]], dtype="float32")
    code, text = attempt(tmp_path, monkeypatch, "yolox-pose-tiny-lite", [row], "--draw")
    assert code == 0, text
    assert "\na.png: person 0.90\n" in text
    image = Image.open(next((tmp_path / "out").rglob("0000-a.boxes.png")))
    # Joints 5 and 6, the shoulders, at twice the input's 45 and 50; joint 7 is unsure and not drawn.
    assert [image.getpixel((x, 100)) for x in (90, 95, 110, 125)] == [
        (255, 255, 0),
        (0, 200, 255),
        (0, 0, 0),
        (0, 0, 0),
    ]


def test_regions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    classes = np.zeros((1, 1, 512, 512), dtype="int64")
    classes[..., :256] = 15
    code, text = attempt(tmp_path, monkeypatch, "deeplabv3plus-mobilenetv2", [classes], "--draw")
    assert code == 0, text
    assert "\na.png: person 50.0%\n" in text
    image = Image.open(next((tmp_path / "out").rglob("0000-a.boxes.png")))
    assert image.getpixel((400, 400)) != (0, 0, 0)
    assert image.getpixel((500, 400)) == (0, 0, 0)
