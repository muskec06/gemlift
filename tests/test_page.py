# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Mustafa Keceli, Serra Keceli, Talha Keceli
import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from typer.testing import CliRunner

from gemlift.cli import app
from gemlift.onboard.artifact import write_record
from gemlift.page import ANSWERS, model_page
from gemlift.report import Measurement, Report, write_report


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    folder = tmp_path / "abc"
    folder.mkdir()
    node = {"name": "Slice_1", "op": "Slice", "reason": "stride <2> not supported"}
    result: dict[str, Any] = {"nodes": 5, "offloaded": 4, "subgraphs": 2, "cpu_nodes": [node]}
    result |= {"emulated_inputs": 1, "emulation": [], "detections": None}
    record: dict[str, Any] = {"name": "net", "key": "abc", "board": "t3-gem-o1", "sdk": "11.0", "result": result}
    record["source"] = {"url": "https://example.com/net.onnx", "sha256": "f" * 64, "license": "MIT"}
    record["input"] = {"name": "x", "shape": [1, 3, 8, 8], "dtype": "float32"}
    record |= {"calibration": "random:3", "toolchain": {"backend": "tidl", "release": "1", "options": {"bits": 8}}}
    write_record(folder, record)
    return folder


def measured(out: Path, run: str, value: float, key: str = "abc", board: str | None = None) -> None:
    (out / run).mkdir(parents=True)
    values = (Measurement(metric="top_1", value=value, unit="ratio", samples=9),)
    place: Any = "accelerator" if board else "emulation"
    same: dict[str, Any] = {"model": "net", "model_sha256": "f", "versions": {}, "runtime": "", "user": ""}
    report = Report(
        **same, artifact_key=key, board=board, ran_on=place, commit=None, input="random", measurements=values
    )
    write_report(report, out / run)


def test_nothing_measured(tmp_path: Path, folder: Path) -> None:
    page = model_page(folder, tmp_path / "out")
    assert "4 of 5 nodes are for the accelerator, in 2 part(s)" in page
    assert "stride &lt;2&gt; not supported" in page
    assert "Not measured on a board" in page
    assert "http" not in page  # nothing to load, no links


def test_newest_results_of_this_model(tmp_path: Path, folder: Path) -> None:
    out = tmp_path / "out"
    measured(out, "net-1", 0.11)
    measured(out, "net-2", 0.22)
    measured(out, "net-3", 0.33, key="other")
    page = model_page(folder, out)
    assert "0.22" in page and "0.11" not in page and "0.33" not in page
    assert "PC, emulation of the accelerator" in page
    assert "Not measured on a board" in page
    measured(out, "net-4", 0.44, board="t3-gem-o1")
    page = model_page(folder, out)
    assert "Not measured on a board" not in page
    assert page.index("T3 Gemstone O1, accelerator") < page.index("PC, emulation")


def test_command_with_answers(tmp_path: Path, folder: Path) -> None:
    Image.new("RGB", (900, 600)).save(tmp_path / "a.png")
    run = {"key": "abc", "ran_on": "cpu", "board": None}
    entries = [{"image": "a<b>.png", "answer": "tench 0.90", "picture": str(tmp_path / "a.png")}]
    entries.append({"image": "gone.png", "answer": "x", "picture": str(tmp_path / "gone.png")})
    (tmp_path / "out" / "net-1").mkdir(parents=True)
    (tmp_path / "out" / "net-1" / ANSWERS).write_text(json.dumps({**run, "answers": entries}))
    done = CliRunner().invoke(app, ["page", str(folder), "--out", str(tmp_path / "out")])
    assert done.exit_code == 0, done.output
    page = (tmp_path / "out" / "net-abc.html").read_text()
    assert "Answers: PC, cpu" in page
    assert "a&lt;b&gt;.png: tench 0.90" in page
    assert page.count("data:image/jpeg;base64,") == 1
    assert "gone.png: x (picture not found)" in page
    assert page == model_page(folder, tmp_path / "out")
