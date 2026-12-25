# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
"""The training scripts, as far as they work without PyTorch."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

TRAINING = Path(__file__).resolve().parent.parent / "training"


def script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, TRAINING / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def photos(folder: Path, name: str, count: int, start: str = "") -> None:
    (folder / name / "more").mkdir(parents=True)
    for number in range(count):
        place = folder / name / "more" if number % 2 else folder / name
        (place / f"{number}.JPG").write_text(f"{start}{name}{number}")


def test_photos_are_learned_or_tested_never_both(tmp_path: Path) -> None:
    classify = script("classify")
    photos(tmp_path, "cat", 20)
    photos(tmp_path, "dog", 12)
    (tmp_path / "cat" / "again.jpg").write_text("cat3")  # a copy
    classes = classify.find_photos(tmp_path)
    assert {name: len(found) for name, found in classes.items()} == {"cat": 20, "dog": 12}
    learn, test = classify.split(classes, 0.2)
    assert (learn, test) == classify.split(classes, 0.2)
    assert [len(test[name]) for name in ("cat", "dog")] == [4, 2]
    for name in classes:
        assert sorted(learn[name] + test[name]) == sorted(classes[name])


def test_what_cannot_be_learned(tmp_path: Path) -> None:
    classify = script("classify")
    photos(tmp_path, "cat", 20)
    with pytest.raises(SystemExit, match="two folders or more"):
        classify.find_photos(tmp_path)
    photos(tmp_path, "dog", 9)
    with pytest.raises(SystemExit, match="'dog' has 9 photos, needs 10"):
        classify.find_photos(tmp_path)
    (tmp_path / "dog" / "x.jpg").write_text("cat3")
    with pytest.raises(SystemExit, match="the same photo in two classes"):
        classify.find_photos(tmp_path)


def test_labels_of_objects(tmp_path: Path) -> None:
    detect = script("detect")
    for folder in ("images", "labels"):
        (tmp_path / folder / "a").mkdir(parents=True)
    for number in range(20):
        (tmp_path / "images" / "a" / f"{number}.jpg").write_text(str(number))
        (tmp_path / "labels" / "a" / f"{number}.txt").write_text("1 0.5 0.5 0.2 0.1\n\n" if number else "")
    found = detect.find_photos(tmp_path, 2)
    assert len(found) == 20
    assert found[tmp_path / "images" / "a" / "1.jpg"] == [(1, 0.5, 0.5, 0.2, 0.1)]
    assert found[tmp_path / "images" / "a" / "0.jpg"] == []
    learn, test = detect.split(found, 0.2)
    assert (len(learn), len(test), set(learn) & set(test)) == (16, 4, set())
    with pytest.raises(SystemExit, match=r"class 1, but --classes names 0 to 0"):
        detect.find_photos(tmp_path, 1)
    (tmp_path / "images" / "new.jpg").write_text("new")
    with pytest.raises(SystemExit, match="no label file"):
        detect.find_photos(tmp_path, 2)


@pytest.mark.parametrize("line", ["1 0.5 0.5 0.2", "1 208 208 80 40", "x 0.5 0.5 0.2 0.1", "1 0.5 0.5 0 0.1"])
def test_wrong_labels_name_the_line(tmp_path: Path, line: str) -> None:
    (file := tmp_path / "a.txt").write_text(f"0 0.5 0.5 1 1\n{line}\n")
    with pytest.raises(SystemExit, match=r"a\.txt:2"):
        script("detect").read_boxes(file, 2)
