# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from gemlift.accuracy import LabelError
from gemlift.download import file_sha256
from gemlift.model.manifest import load_manifest
from gemlift.onboard.artifact import write_record
from gemlift.scoring import Test as LabelledTest
from gemlift.scoring import load_test, score_outputs
from gemlift.top import folder_classes

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "mobilenet-v2" / "gemlift.yaml"
LABELS = "n01 x\nn01440764 tench, Tinca tinca\nn02012849 crane\nn03126707 crane\n5\n"


def test_folder_names() -> None:
    names = ["n01440764", "tench", "tench, Tinca tinca", "3", "5"]
    assert list(folder_classes(names, LABELS).values()) == [1, 1, 1, 3, 4]
    assert folder_classes(["007"], "") == {"007": 7}
    with pytest.raises(LabelError, match=r"classes \[2, 3\] have this name"):
        folder_classes(["crane"], LABELS)
    with pytest.raises(LabelError, match="'dog': no class"):
        folder_classes(["dog"], LABELS)


@pytest.fixture
def manifest(tmp_path: Path) -> Path:
    """Three classes: cat, dog, fox. Test set: two cats, one fox."""
    (tmp_path / "models" / "mobilenet-v2").mkdir(parents=True)
    names = tmp_path / "models" / "mobilenet-v2" / "names.txt"
    names.write_text("cat\ndog\nfox\n")
    section = f"classification:\n  output: logits\n  labels: {{url: '{names.as_uri()}', "
    section += f"sha256: {file_sha256(names)}, license: MIT}}\ntest_set: photos\n"
    lines = EXAMPLE.read_text().split("classification:")[0].splitlines()
    path = tmp_path / "gemlift.yaml"
    path.write_text("\n".join(line for line in lines if "_set:" not in line) + "\n" + section)
    for place in ("cat/1.png", "cat/2.png", "fox/1.png"):
        (tmp_path / "photos" / place).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (8, 8)).save(tmp_path / "photos" / place)
    (tmp_path / "artifact").mkdir()
    record = {"name": "mobilenet-v2", "key": "abc", "board": "t3-gem-o1", "sdk": "11.0"}
    write_record(tmp_path / "artifact", {**record, "model_sha256": load_manifest(path).source.sha256})
    return path


def load(manifest: Path) -> LabelledTest:
    return load_test(manifest, manifest.parent / "artifact", manifest.parent / "models")


def test_top_scores(tmp_path: Path, manifest: Path) -> None:
    test = load(manifest)
    assert test.truth == [0, 0, 2]
    for index, scores in enumerate(([3, 1, 2], [1, 3, 2], [1, 2, 3])):
        np.save(tmp_path / f"{index:04d}-x.0.npy", np.array([scores], dtype="float32"))
    assert [(m.metric, m.value, m.samples) for m in score_outputs(test, tmp_path)] == [
        ("top_1", 0.6667, 3),
        ("top_5", 1.0, 3),
    ]


def test_sorting_differently_is_another_input(tmp_path: Path, manifest: Path) -> None:
    before = load(manifest).input_id
    (tmp_path / "photos" / "cat").rename(tmp_path / "photos" / "dog")
    assert load(manifest).input_id != before


def test_a_class_the_model_does_not_have(tmp_path: Path, manifest: Path) -> None:
    (tmp_path / "photos" / "fox").rename(tmp_path / "photos" / "9")
    for index in range(3):
        np.save(tmp_path / f"{index:04d}-x.0.npy", np.zeros((1, 3)))
    with pytest.raises(LabelError, match="class 9, the model knows 0 to 2"):
        score_outputs(load(manifest), tmp_path)


def test_images_without_class_folders(tmp_path: Path, manifest: Path) -> None:
    Image.new("RGB", (8, 8)).save(tmp_path / "photos" / "loose.png")
    with pytest.raises(LabelError, match="one folder per class"):
        load(manifest)
