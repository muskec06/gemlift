# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import hashlib
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from gemlift.cli import app
from gemlift.model import FetchError, fetch_model, load_manifest
from gemlift.schema import SchemaError

runner = CliRunner()
ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "yolox-nano" / "gemlift.yaml"
CONTENT = b"dummy model"


def write_manifest(folder: Path, **changes: Any) -> Path:
    """Example manifest pointing at a local dummy file; dotted keys as section__field, None deletes."""
    source = folder / "remote" / "dummy.onnx"
    source.parent.mkdir(exist_ok=True)
    source.write_bytes(CONTENT)
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    del data["calibration_set"], data["test_set"]
    data["source"] |= {"url": source.as_uri(), "sha256": hashlib.sha256(CONTENT).hexdigest()}
    for key, value in changes.items():
        *sections, field = key.split("__")
        node = data
        for section in sections:
            node = node[section]
        if value is None:
            del node[field]
        else:
            node[field] = value
    path = folder / "gemlift.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("name", sorted(path.parent.name for path in (ROOT / "examples").glob("*/gemlift.yaml")))
def test_example_passes_check(name: str) -> None:
    result = runner.invoke(app, ["model", "check", str(ROOT / "examples" / name / "gemlift.yaml")])
    assert result.exit_code == 0
    assert result.output.endswith(f"{name}: manifest OK\n")


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"source__sha256": None}, "source.sha256: Field required"),
        ({"source__license": None}, "source.license: Field required"),
        ({"source__sha256": "abc"}, "source.sha256: "),
        ({"source__url": "http://example.com/a.onnx"}, "https:// or file://"),
        ({"source__url": "https://example.com/a.zip"}, ".onnx file"),
        ({"format": "tflite"}, "format: "),
        ({"input__shape": [1, 0]}, "input.shape.1: "),
        ({"preprocessing__mean": [0]}, "mean has 1 values but scale has 3"),
        ({"target__board": "nope"}, "target.board: id: unknown board 'nope'"),
        ({"target__sdk": "11.2"}, "target.sdk: '11.2' but t3-gem-o1 runs Edge AI SDK 11.0"),
        ({"test_set": "missing"}, "test_set: 'missing' does not exist"),
        ({"typo": 1}, "typo: Extra inputs"),
    ],
)
def test_check_reports_problem(tmp_path: Path, changes: dict[str, Any], problem: str) -> None:
    result = runner.invoke(app, ["model", "check", str(write_manifest(tmp_path, **changes))])
    assert result.exit_code == 1
    assert problem in result.output


def test_all_problems_are_reported_at_once(tmp_path: Path) -> None:
    with pytest.raises(SchemaError) as info:
        load_manifest(write_manifest(tmp_path, source__license=None, task=None))
    assert len(info.value.problems) == 2


def test_encoded_slash_stays_inside_models_dir(tmp_path: Path) -> None:
    path = write_manifest(tmp_path, source__url="https://example.com/..%2F..%2Fevil.onnx")
    assert load_manifest(path).source.filename == "evil.onnx"


def test_fetch_then_reuse(tmp_path: Path) -> None:
    manifest = write_manifest(tmp_path)
    models = tmp_path / "models"
    first = runner.invoke(app, ["model", "fetch", str(manifest), "--models-dir", str(models)])
    assert first.exit_code == 0
    target = models / "yolox-nano" / "dummy.onnx"
    assert target.read_bytes() == CONTENT
    (tmp_path / "remote" / "dummy.onnx").unlink()  # a second download would fail
    assert not fetch_model(load_manifest(manifest), models)[0].downloaded


def test_fetch_replaces_damaged_copy(tmp_path: Path) -> None:
    manifest = load_manifest(write_manifest(tmp_path))
    target = fetch_model(manifest, tmp_path / "models")[0].path
    target.write_bytes(b"damaged")
    assert fetch_model(manifest, tmp_path / "models")[0].downloaded
    assert target.read_bytes() == CONTENT


def test_fetch_refuses_mismatch(tmp_path: Path) -> None:
    manifest = write_manifest(tmp_path, source__sha256="0" * 64)
    result = runner.invoke(app, ["model", "fetch", str(manifest), "--models-dir", str(tmp_path / "models")])
    assert result.exit_code == 1
    assert "SHA256 mismatch" in result.output
    assert not [p for p in (tmp_path / "models").rglob("*") if p.is_file()]


def test_fetch_missing_source(tmp_path: Path) -> None:
    manifest = load_manifest(write_manifest(tmp_path, source__url=(tmp_path / "gone.onnx").as_uri()))
    with pytest.raises(FetchError, match="cannot fetch"):
        fetch_model(manifest, tmp_path / "models")


def test_compile_files_are_fetched_too(tmp_path: Path) -> None:
    extra = tmp_path / "extra.txt"
    extra.write_bytes(b"extra")
    entry = {"url": extra.as_uri(), "sha256": hashlib.sha256(b"extra").hexdigest()}
    manifest = load_manifest(write_manifest(tmp_path, compile={"files": {"opt": entry}}))
    results = fetch_model(manifest, tmp_path / "models")
    assert [result.path.name for result in results] == ["dummy.onnx", "extra.txt"]


@pytest.mark.parametrize(
    ("option", "filename", "problem"),
    [
        ("other", "dummy.onnx", "different file names"),
        ("opt", "a.txt", "in both compile.options and .*: opt"),
    ],
)
def test_ambiguous_compile_settings(tmp_path: Path, option: str, filename: str, problem: str) -> None:
    entry = {"url": f"https://example.com/{filename}", "sha256": "0" * 64}
    settings = {"options": {option: 1}, "files": {"opt": entry}}
    with pytest.raises(SchemaError, match=problem):
        load_manifest(write_manifest(tmp_path, compile=settings))
