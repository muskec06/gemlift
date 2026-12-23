# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
from pathlib import Path

import pytest

from gemlift.onboard.artifact import RECORD, ArtifactError, make_key, read_record, write_record

TARGET = {"name": "m", "key": "k", "board": "t3-gem-o1", "sdk": "11.0"}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "m" / "k"
    (path / "tidl").mkdir(parents=True)
    (path / "model.onnx").write_bytes(b"model")
    (path / "tidl" / "net.bin").write_bytes(b"net")
    write_record(path, {**TARGET, "options": {"tensor_bits": 8}})
    return path


def test_key_depends_on_content_not_order() -> None:
    key = make_key({"a": 1, "b": {"x": 1, "y": 2}})
    assert key == make_key({"b": {"y": 2, "x": 1}, "a": 1})
    assert key != make_key({"a": 1, "b": {"x": 1, "y": 3}})
    assert len(key) == 16


def test_round_trip(folder: Path) -> None:
    record = read_record(folder, board="t3-gem-o1", sdk="11.0")
    assert record["options"] == {"tensor_bits": 8}
    assert list(record["files"]) == ["model.onnx", "tidl/net.bin"]
    before = (folder / RECORD).read_bytes()
    write_record(folder, {**TARGET, "options": {"tensor_bits": 8}})
    assert (folder / RECORD).read_bytes() == before
    assert [path.name for path in folder.parent.iterdir()] == ["k"]


@pytest.mark.parametrize(
    ("target", "message"),
    [({"board": "other"}, "made for board t3-gem-o1, this is other"), ({"sdk": "11.2"}, "made for sdk 11.0")],
)
def test_other_target_is_refused(folder: Path, target: dict[str, str], message: str) -> None:
    with pytest.raises(ArtifactError, match=message):
        read_record(folder, **target)


def test_changes_are_found(folder: Path) -> None:
    (folder / "model.onnx").write_bytes(b"other")
    (folder / "tidl" / "net.bin").unlink()
    (folder / "extra").touch()
    with pytest.raises(ArtifactError, match=r"tidl/net\.bin missing, extra not listed, model\.onnx changed"):
        read_record(folder)


@pytest.mark.parametrize("text", ["", "[]", "{}", '{"format": 99, "files": {}}', '{"format": 1}'])
def test_bad_record(folder: Path, text: str) -> None:
    (folder / RECORD).write_text(text)
    with pytest.raises(ArtifactError):
        read_record(folder)


def test_unfinished_folder(folder: Path) -> None:
    (folder / RECORD).unlink()
    with pytest.raises(ArtifactError, match="not a finished artifact"):
        read_record(folder)


def test_record_needs_its_target(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="needs 'sdk'"):
        write_record(tmp_path, {key: value for key, value in TARGET.items() if key != "sdk"})
    assert not list(tmp_path.iterdir())
